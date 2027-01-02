import ast
import json
import os
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from opslens_mcp import collector as c
from opslens_mcp import demo, settings
from opslens_mcp.engine import Engine
from opslens_mcp.transport import LOADER, SOURCE, WORKER, payload

ROOT = Path(__file__).resolve().parents[1]


def compare(override):
    return c.collect(
        settings.request("config_compare", demo.APP),
        lambda name, args: (0, override.get(name, demo.SAMPLES[name])),
    )


class CollectorTests(unittest.TestCase):
    def test_worker_has_38_syntax(self):
        ast.parse(WORKER, feature_version=(3, 8))

    def test_synthetic_suite(self):
        with patch("subprocess.Popen", side_effect=AssertionError("external process")):
            for tool in settings.TOOLS:
                result = demo.demo(settings.request(tool, demo.APP))
                self.assertEqual(result["status"], "ok", tool)
                self.assertTrue(result["checks"], tool)
                json.dumps(result)

    def test_batch_parallel_but_bounded(self):
        lock = threading.Lock()
        active = peak = 0

        def run(label, args):
            nonlocal active, peak
            with lock:
                active += 1
                peak = max(peak, active)
            time.sleep(0.04)
            with lock:
                active -= 1
            return 0, "demo"

        result = c.collect(settings.request("overview", {}), run)
        self.assertGreaterEqual(len(result["checks"]), 8)
        self.assertGreater(peak, 1)
        self.assertLessEqual(peak, 4)

    def test_missing_port_no_value_leak(self):
        report = compare({})
        d = report["diff"]["SERVER_ADDRESS"]
        self.assertEqual(d["comparison"], "different")
        self.assertEqual(d["sources"]["env_file"]["port"], 8008)
        self.assertEqual(d["sources"]["service_env"]["port"], 8008)
        self.assertEqual(
            d["sources"]["runtime_env"], {"state": "set", "port_status": "not_explicit"}
        )
        self.assertNotIn("hub.example", json.dumps(report))

    def test_compare_with_changes(self):
        q = settings.request("config_compare", demo.APP, include_changes=True, minutes=15)
        jobs = c.plan(q)
        self.assertIn("15 minutes ago", jobs["events"])
        self.assertNotIn("logins", jobs)
        self.assertNotIn("schedule", jobs)
        report = demo.demo(q)
        self.assertEqual(report["status"], "ok")
        self.assertIn("paused", report["checks"]["deployment"]["data"])
        pairs = report["diff"]["SERVER_ADDRESS"]["pairs"]
        self.assertEqual(pairs["env_file_vs_service_env"], "equal")
        self.assertEqual(pairs["service_env_vs_runtime_env"], "different")

    def test_rolling_update_during_collection(self):
        q = settings.request("config_compare", demo.APP, include_changes=True)
        for label, source in [("deployment", "service_env"), ("instance", "runtime_env")]:
            with patch.dict(demo.SAMPLES, {label: "new-id 99 running"}):
                result = demo.demo(q)
                self.assertEqual(result["status"], "partial")
                self.assertEqual(result["checks"][source]["state"], "changed_during_collection")
                self.assertNotIn(source, result["diff"]["SERVER_ADDRESS"]["sources"])

    def test_history_and_secrets(self):
        incident = demo.demo(settings.request("incident", demo.APP))
        self.assertEqual(incident["evidence"]["type_error_count"], 2)
        self.assertEqual(incident["evidence"]["port_types"][0]["line"], 31)
        self.assertEqual(incident["evidence"]["listening_now"], [8008])
        self.assertEqual(incident["evidence"]["attribution"], "unknown")
        self.assertEqual(c.port_lines('port: "3306"')["ports"][0]["quoted"], True)
        self.assertNotIn(
            "private",
            json.dumps(
                c.incident_events("ERROR: line 31: cannot unmarshal !!str private into int")
            ),
        )
        self.assertFalse(c.port_lines("password: private")["ports"])

    def test_empty_journal(self):
        self.assertEqual(c.signatures("-- No entries --\n")["sample_lines"], 0)

    def test_ports(self):
        self.assertEqual(c.describe("https://[2001:db8::10]:443")["port"], 443)
        self.assertEqual(c.describe("hub:bad")["port_status"], "unparsed")
        self.assertEqual(c.describe("https://")["port_status"], "unparsed")
        self.assertEqual(c.describe("host")["port_status"], "not_explicit")

    def test_wrong_task_and_stopped(self):
        for meta, reason in [
            ("id running other", "wrong_service"),
            ("id exited demo-stack_backend", "not_running"),
        ]:
            result = compare({"runtime_env": meta + "\n[]"})
            self.assertEqual(result["status"], "partial")
            self.assertEqual(result["checks"]["runtime_env"]["state"], reason)
            self.assertNotIn("runtime_env", result["diff"]["SERVER_ADDRESS"]["sources"])

    def test_missing_empty_and_equal(self):
        for sources, expected in [
            ([{}, {}], "all_unset"),
            ([{}, {"K": ""}], "different"),
            ([{"K": "a"}, {"K": "a"}], "equal"),
            ([{}], "insufficient"),
        ]:
            self.assertEqual(
                c.compare(dict(enumerate(sources)), ["K"])["K"]["comparison"], expected
            )

    def test_ambiguous_env(self):
        for bad in ("K=a\nK=b", "K=$NAME", "K='abc", "K=x # comment"):
            with self.assertRaises(ValueError):
                c.parse_env("env_file", bad, ["K"])
        self.assertEqual(
            c.parse_env("env_file", "export K='a=b'\nTOKEN=private", ["K"]), {"K": "a=b"}
        )

    def test_errors_do_not_leak(self):
        def runner(label, args):
            if label == "env_file":
                raise PermissionError("test-password")
            if label == "runtime_env":
                raise TimeoutError
            return 1, "test-password"

        report = c.collect(settings.request("config_compare", demo.APP), runner)
        self.assertEqual(report["status"], "insufficient")
        self.assertNotIn("test-password", json.dumps(report))
        self.assertEqual(report["checks"]["runtime_env"]["state"], "timeout")
        self.assertEqual(report["checks"]["env_file"]["state"], "denied")

    def test_unconfigured(self):
        for tool, kw, status in [
            ("config_compare", {}, "insufficient"),
            ("logs", {"source": "application"}, "not_configured"),
            ("logs", {"source": "container"}, "not_configured"),
        ]:
            self.assertEqual(c.collect(settings.request(tool, {}, **kw))["status"], status)

    def test_log_summary_never_echoes_text(self):
        for source in ("journal", "container", "application", "kernel"):
            q = settings.request("logs", demo.APP, source=source)
            raw = "2026-05-01T00:00:00Z Connection refused TOKEN=private\n未配置"
            report = c.collect(q, lambda name, args, raw=raw: (0, raw))
            self.assertNotIn("private", json.dumps(report))
            data = next(iter(report["checks"].values()))["data"]
            self.assertEqual(data["signatures"]["refused"]["first"], "2026-05-01T00:00:00Z")
            self.assertEqual(data["signatures"]["configuration"]["count"], 1)

    def test_plan_limits(self):
        p = c.plan(settings.request("logs", {}, unit="backend.service", minutes=12))
        self.assertIn("12 minutes ago", p["journal"])
        self.assertEqual(p["journal"][-1], "backend.service")
        self.assertNotIn("sizes", c.plan(settings.request("storage", {})))
        self.assertNotIn("history", c.plan(settings.request("performance", {})))
        self.assertEqual(c.plan(settings.request("processes", {}, pid=42))["process"][-1], "42")

    def test_input_rejected(self):
        for params in [
            {"pid": 0},
            {"pid": True},
            {"unit": "--help"},
            {"unit": "a;id"},
            {"unit": "x\n"},
            {"source": "other"},
            {"minutes": 1441},
            {"minutes": 0},
        ]:
            with self.assertRaises(ValueError):
                settings.request("logs", {}, **params)
        with self.assertRaises(ValueError):
            settings.request("shell", {})

    def test_package_integrity_and_handshake(self):
        import subprocess

        proc = subprocess.Popen(
            [sys.executable, "-I", "-S", "-u", "-c", LOADER],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
        )
        with proc:
            proc.stdin.write(SOURCE)
            proc.stdin.flush()
            self.assertEqual(proc.stdout.readline().strip(), b"READY")
            for _ in range(2):
                proc.stdin.write(payload(settings.request("config_compare", {})))
                proc.stdin.flush()
                self.assertEqual(json.loads(proc.stdout.readline())["status"], "insufficient")
            proc.stdin.close()
            self.assertEqual(proc.wait(timeout=5), 0)
        bad = subprocess.run(
            [sys.executable, "-I", "-S", "-u", "-c", LOADER],
            input=b" " + SOURCE[1:],
            capture_output=True,
            timeout=5,
        )
        self.assertNotEqual(bad.returncode, 0)
        self.assertNotIn(b"READY", bad.stdout)

    def test_ssh_stdin_payload(self):
        import subprocess

        result = subprocess.run(
            [sys.executable, "-I", "-S", "-u", "-c", WORKER],
            input=payload(settings.request("config_compare", {})),
            capture_output=True,
            check=True,
            timeout=5,
        )
        self.assertEqual(json.loads(result.stdout)["status"], "insufficient")

    def test_load_config_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "testkey").touch()
            file = folder / "node.toml"

            def trial(app):
                file.write_text(
                    '[ssh]\nhost="example.invalid"\nusername="diag"\nknown_hosts="testkey"\nclient_key="testkey"\n[app]\n'
                    + app,
                    encoding="utf-8",
                )
                return settings.load(file)

            ssh, app = trial('env_file="/opt/test/backend.env"\nkeys=["SERVER_ADDRESS"]')
            self.assertEqual(app["env_file"], "/opt/test/backend.env")
            self.assertTrue(Path(ssh["client_key"]).is_absolute())
            for invalid in [
                'directory="/"',
                'env_file="/etc/../bad"',
                'env_file="C:/bad"',
                'keys=["PASSWORD"]',
                'keys=["TOKEN"]',
                'service="-a"',
                'cmd="exec"',
                'container="b x"',
            ]:
                with self.assertRaises(ValueError):
                    trial(invalid)
            example = (ROOT / "examples/node.example.toml").read_text(encoding="utf-8")
            file.write_text(
                example.replace("~/.ssh/known_hosts", "testkey")
                .replace("~/.ssh/diagnostics_ed25519", "testkey")
                .replace("# unit =", "unit ="),
                encoding="utf-8",
            )
            self.assertEqual(settings.load(file)[1]["unit"], "backend.service")

    def test_invalid_hosts(self):
        for h in ["user@foo", "a;id", "bad host", "-option", "127.0.0.1:2222", ""]:
            self.assertFalse(settings.valid_host(h))
        self.assertTrue(settings.valid_host("::1"))


class AuditTests(unittest.IsolatedAsyncioTestCase):
    async def test_minimal_replay(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "session.jsonl"
            engine = Engine(audit=out)
            await engine.call("logs", unit="testprivate")
            await engine.call("config_compare")
            await engine.close()
            lines = out.read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(lines), 2)
            self.assertNotIn("SERVER_ADDRESS", lines[1])
            self.assertNotIn("testprivate", lines[0])
            self.assertIn("elapsed_ms", json.loads(lines[0]))


@unittest.skipUnless(sys.platform == "linux", "Linux worker integration")
class LinuxTests(unittest.TestCase):
    def test_actual_worker(self):
        import subprocess

        result = subprocess.run(
            [sys.executable, "-I", "-S", "-u", "-c", WORKER],
            input=payload(settings.request("overview", {})),
            capture_output=True,
            check=True,
            timeout=25,
        )
        checks = json.loads(result.stdout)["checks"]
        for label in ("memory", "load", "space", "cpu_top"):
            self.assertEqual(checks[label]["state"], "ok")

    def test_file_guard(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp).resolve()
            f = d / "backend.env"
            f.write_text("K=value")
            self.assertEqual(c.read_regular(str(f)), "K=value")
            (d / "link").symlink_to(f)
            with self.assertRaises(OSError):
                c.read_regular(str(d / "link"))
            os.mkfifo(d / "pipe")
            with self.assertRaises((ValueError, OSError)):
                c.read_regular(str(d / "pipe"))
            f.write_bytes(b"x" * 70000)
            with self.assertRaises(ValueError):
                c.read_regular(str(f))
            self.assertEqual(len(c.read_regular(str(f), tail=True)), c.LIMIT)

    def test_output_limit(self):
        rc, data = c.execute("test", [sys.executable, "-c", "print('a'*70000)"])
        self.assertEqual(rc, -100)
        self.assertEqual(len(data), c.LIMIT)
