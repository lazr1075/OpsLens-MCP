"""Exercise the real Docker Go templates against a disposable Unix socket."""

import json
import shutil
import socketserver
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler
from pathlib import Path

from opslens_mcp import collector, settings


class Fixture(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def answer(self, body):
        self.send_response(200)
        self.send_header("Api-Version", "1.47")
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def do_HEAD(self):
        self.answer(b"OK")

    def do_GET(self):
        path = self.path.split("?")[0]
        if path.endswith("/_ping"):
            return self.answer(b"OK")
        if path.endswith("/containers/app/json"):
            item = {
                "Id": "a" * 64,
                "Name": "/app",
                "RestartCount": 0,
                "State": {
                    "Status": "running",
                    "Running": True,
                    "OOMKilled": False,
                    "StartedAt": "2026-01-02T12:00:00Z",
                },
                "Created": "2026-01-02T11:00:00Z",
                "Config": {
                    "Env": ["URL=https://private.invalid", "API_SECRET=never-send"],
                    "Labels": {"com.docker.swarm.service.name": "stack_app"},
                },
            }
        elif path.endswith("/services/stack_app"):
            item = {
                "ID": "test",
                "Version": {"Index": 21},
                "UpdatedAt": "2026-01-02T14:50:00Z",
                "Spec": {
                    "Name": "stack_app",
                    "TaskTemplate": {
                        "ContainerSpec": {"Env": ["URL=https://private.invalid:8008"]}
                    },
                },
                "UpdateStatus": {"State": "paused"},
            }
        elif path.endswith("/containers/json"):
            item = []
        else:
            self.send_error(404)
            return
        self.answer(json.dumps(item).encode())


@unittest.skipUnless(
    sys.platform == "linux" and shutil.which("docker"), "Linux Docker CLI required"
)
class DockerCLI(unittest.TestCase):
    def test_inspect_templates(self):
        with tempfile.TemporaryDirectory() as tmp:
            endpoint = str(Path(tmp) / "fixture.sock")
            env = Path(tmp) / "backend.env"
            env.write_text("URL=https://private.invalid:8008\n", encoding="utf-8")
            app = {
                "service": "stack_app",
                "container": "app",
                "env_file": str(env),
                "keys": ["URL"],
            }

            def run(label, args):
                if args[0] == "docker":
                    args = [shutil.which("docker"), "--host", "unix://" + endpoint, *args[1:]]
                return collector.execute(label, args)

            with socketserver.ThreadingUnixStreamServer(endpoint, Fixture) as server:
                thread = threading.Thread(target=server.serve_forever, daemon=True)
                thread.start()
                try:
                    result = collector.collect(settings.request("config_compare", app), run)
                    state = collector.collect(settings.request("containers", app), run)
                finally:
                    server.shutdown()
                    thread.join()
            self.assertEqual(result["status"], "ok", result)
            self.assertNotIn("private.invalid", json.dumps(result))
            self.assertNotIn("never-send", json.dumps(result))
            diff = result["diff"]["URL"]
            self.assertEqual(diff["comparison"], "different")
            self.assertEqual(diff["sources"]["runtime_env"]["port_status"], "not_explicit")
            self.assertEqual(diff["sources"]["service_env"]["port"], 8008)
            self.assertEqual(state["status"], "ok", state)
            self.assertIn("paused", state["checks"]["deployment"]["data"])
            self.assertIn("running", state["checks"]["instance"]["data"])
