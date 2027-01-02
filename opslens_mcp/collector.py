"""Self-contained Linux worker, sent via SSH stdin. Python 3.8+, stdlib only."""

import concurrent.futures
import datetime
import json
import os
import re
import select
import selectors
import stat
import subprocess
import sys
import time
from urllib.parse import urlsplit

WATCH_CHANNEL = False
LIMIT = 65536
PATTERNS = {
    "out_of_memory": r"out of memory|oom.kill|killed process|outofmemoryerror",
    "full": r"no space left|disk quota exceeded",
    "io_error": r"i/o error|read-only file system",
    "auth": r"unauthorized|forbidden|authentication failed|\b40[13]\b",
    "tls": r"sslhandshake|certificate (?:expired|verify failed)|tls handshake",
    "dns": r"unknownhost|name or service not known|temporary failure in name resolution",
    "timeout": r"timed? ?out",
    "refused": r"connection refused|connection reset",
    "configuration": r"not configured|missing configuration|未配置",
    "deploy": r"deploy|updat(?:e|ing)|roll(?:back|ing)|restart|重启|更新",
    "scheduler": r"\bcron[d]?\b",
    "failure": r"failed|error|exception|失败|异常",
}


def read_regular(path, tail=False, limit=LIMIT):
    """Open each component without following links. Never read pipes/devices."""
    base = os.open("/", os.O_RDONLY | os.O_DIRECTORY)
    try:
        parts = path.split("/")[1:]
        for name in parts[:-1]:
            fd = os.open(name, os.O_NOFOLLOW | os.O_RDONLY | os.O_DIRECTORY, dir_fd=base)
            os.close(base)
            base = fd
        f = os.open(parts[-1], os.O_NOFOLLOW | os.O_RDONLY | os.O_NONBLOCK, dir_fd=base)
    finally:
        os.close(base)
    with os.fdopen(f, "rb") as file:
        info = os.fstat(f)
        if not stat.S_ISREG(info.st_mode):
            raise ValueError("not regular")
        if tail:
            file.seek(max(0, info.st_size - limit))
        data = file.read(limit + 1)
        if len(data) > limit or (info.st_size > limit and not tail):
            raise ValueError("size")
        return data.decode("utf-8", errors="replace")


def execute(label, args):
    """Return (exit status, bounded output). Never use a shell."""
    if WATCH_CHANNEL and select.select([sys.stdin.buffer], [], [], 0)[0]:
        raise ConnectionAbortedError
    if label.startswith("history_") or label == "install_log":
        return 0, read_regular(args[0], limit=2 * 1024 * 1024)
    if label in ("yaml_file", "template_file"):
        return 0, read_regular(args[0], limit=256 * 1024)
    if label in ("env_file", "log_file", "update_log"):
        return 0, read_regular(args[0], tail=label != "env_file")
    env = {
        "PATH": "/usr/sbin:/usr/bin:/sbin:/bin",
        "LC_ALL": "C",
        "SYSTEMD_COLORS": "0",
        "TZ": "UTC",
        "DOCKER_HOST": "unix:///var/run/docker.sock",
        "HOME": "/nonexistent",
    }
    stop = time.monotonic() + 5
    buf = bytearray()
    # docker logs sends application stderr to the client's stderr.
    err = subprocess.STDOUT if label == "container_log" else subprocess.DEVNULL
    with subprocess.Popen(
        args,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=err,
        env=env,
        cwd="/",
        close_fds=True,
    ) as proc:
        try:
            with selectors.DefaultSelector() as sel:
                sel.register(proc.stdout, selectors.EVENT_READ)
                if WATCH_CHANNEL:
                    sel.register(sys.stdin.buffer, selectors.EVENT_READ)
                while True:
                    left = stop - time.monotonic()
                    if left <= 0:
                        raise TimeoutError
                    ready = sel.select(left)
                    if not ready:
                        raise TimeoutError
                    if any(k.fileobj is sys.stdin.buffer for k, _ in ready):
                        raise ConnectionAbortedError
                    part = os.read(proc.stdout.fileno(), 8192)
                    if not part:
                        break
                    buf.extend(part)
                    if len(buf) > LIMIT:
                        return -100, buf[:LIMIT].decode("utf-8", "replace")
            return proc.wait(timeout=max(0, stop - time.monotonic())), buf.decode(
                "utf-8", "replace"
            )
        finally:
            if proc.poll() is None:
                proc.kill()


def plan(q):
    tool, app = q["tool"], q["app"]
    unit, container, service = q["unit"], app.get("container"), app.get("service")
    since = str(q["minutes"]) + " minutes ago"
    journal = [
        "journalctl",
        "--no-pager",
        "--utc",
        "--since",
        since,
        "-n",
        "250",
        "-o",
        "short-iso",
    ]
    jobs = {}
    if tool == "incident":
        for key in ("yaml_file", "template_file", "install_log"):
            if app.get(key):
                jobs[key] = [app[key]]
        logs = app.get("history_files") or ([app["log_file"]] if app.get("log_file") else [])
        for i, path in enumerate(logs, 1):
            jobs["history_" + str(i)] = [path]
        jobs["current_listeners"] = ["ss", "-H", "-lnt"]
    if tool == "overview":
        jobs.update(
            system=["uname", "-srmo"],
            load=["cat", "/proc/loadavg"],
            memory=["free", "-m"],
            uptime=["uptime", "-s"],
        )
    if tool in ("overview", "storage"):
        jobs.update(space=["df", "-hlP"], inodes=["df", "-ilP"])
    if tool == "storage":
        jobs["blocks"] = ["lsblk", "-o", "NAME,SIZE,TYPE,FSTYPE,MOUNTPOINT"]
        if app.get("directory"):
            jobs["sizes"] = ["du", "-x", "-B1", "--max-depth=1", "--", app["directory"]]
    if tool in ("overview", "processes"):
        ps = ["ps", "-o", "pid,ppid,stat,pcpu,pmem,rss,etime,comm"]
        if q["pid"]:
            jobs["process"] = ps + ["-p", str(q["pid"])]
        else:
            jobs["cpu_top"] = ps + ["-e", "--sort=-pcpu"]
            jobs["rss_top"] = ps + ["-e", "--sort=-rss"]
    if tool in ("overview", "services"):
        jobs["failed"] = [
            "systemctl",
            "list-units",
            "--no-pager",
            "--no-legend",
            "--failed",
            "--type=service",
        ]
        if unit:
            jobs["unit"] = [
                "systemctl",
                "show",
                "--no-pager",
                "-p",
                "Id,LoadState,ActiveState,SubState,MainPID,Result,NRestarts,ActiveEnterTimestamp,InactiveEnterTimestamp",
                "--",
                unit,
            ]
    if tool == "network":
        jobs.update(
            interfaces=["ip", "-s", "link"],
            addresses=["ip", "-brief", "addr"],
            routes=["ip", "route"],
            listeners=["ss", "-lntup"],
            sockets=["ss", "-s"],
        )
    if tool == "logs":
        source = q["source"]
        if source == "application":
            if app.get("log_file"):
                jobs["log_file"] = [app["log_file"]]
        elif source == "container":
            if container:
                jobs["container_log"] = [
                    "docker",
                    "logs",
                    "--timestamps",
                    "--tail",
                    "250",
                    "--since",
                    str(q["minutes"]) + "m",
                    container,
                ]
        else:
            jobs["journal"] = journal + (
                ["-k"] if source == "kernel" else ["-u", unit] if unit else []
            )
    if tool == "containers":
        jobs["docker"] = ["docker", "ps", "-a", "--format", "{{.ID}} {{.Names}} {{.Status}}"]
    if tool in ("containers", "changes"):
        if container:
            jobs["instance"] = [
                "docker",
                "container",
                "inspect",
                "--format",
                '{{.Id}} {{.Created}} {{.State.Status}} {{.State.StartedAt}} {{.RestartCount}} {{.State.OOMKilled}} {{index .Config.Labels "com.docker.swarm.service.name"}}',
                container,
            ]
        if service:
            jobs["deployment"] = [
                "docker",
                "service",
                "inspect",
                "--format",
                "{{.Spec.Name}} {{.Version.Index}} {{.UpdatedAt}} {{if .UpdateStatus}}{{.UpdateStatus.State}}{{end}}",
                service,
            ]
    if tool == "config_compare" and app.get("keys"):
        if app.get("env_file"):
            jobs["env_file"] = [app["env_file"]]
        if container:
            jobs["runtime_env"] = [
                "docker",
                "container",
                "inspect",
                "--format",
                '{{.Id}} {{.State.Status}} {{index .Config.Labels "com.docker.swarm.service.name"}}{{println}}{{json .Config.Env}}',
                container,
            ]
        if service:
            jobs["service_env"] = [
                "docker",
                "service",
                "inspect",
                "--format",
                "{{.Spec.Name}} {{.Version.Index}} {{.UpdatedAt}}{{println}}{{json .Spec.TaskTemplate.ContainerSpec.Env}}",
                service,
            ]
        if q.get("include_changes"):
            changes = plan(dict(q, tool="changes", include_changes=False))
            for label in ("deployment", "instance", "events", "env_mtime", "update_log"):
                if label in changes:
                    jobs[label] = changes[label]
    if tool == "changes":
        jobs.update(
            boots=["last", "-x", "-n", "8", "reboot", "shutdown"],
            logins=["last", "-n", "8"],
            schedule=["crontab", "-l"],
            events=journal + ["-u", "cron.service", "-u", "crond.service", "-u", "docker.service"],
        )
        if app.get("update_log"):
            jobs["update_log"] = [app["update_log"]]
        if app.get("env_file"):
            jobs["env_mtime"] = ["stat", "-c", "%y", "--", app["env_file"]]
    if tool == "performance":
        jobs.update(
            sample=["vmstat", "1", "3"],
            pressure=["cat", "/proc/pressure/cpu", "/proc/pressure/memory", "/proc/pressure/io"],
        )
        if app.get("sysstat"):
            jobs["history"] = ["sar", "-u"]
    return jobs


def signatures(raw):
    counts = {}
    lines = [
        line for line in raw.splitlines() if line.strip() and line.strip() != "-- No entries --"
    ]
    for line in lines:
        stamp = re.match(
            r"^(\d{4}-\d\d-\d\d[T ]\d\d:\d\d:\d\d(?:\.\d+)?(?:Z|[+-]\d\d:?\d\d)?)", line
        )
        for label, pattern in PATTERNS.items():
            if re.search(pattern, line, re.I):
                item = counts.setdefault(label, {"count": 0})
                item["count"] += 1
                if stamp:
                    item.setdefault("first", stamp[1])
                    item["last"] = stamp[1]
    return {"sample_lines": len(lines), "signatures": counts}


def parse_env(label, raw, keys):
    lines = raw.splitlines() if label == "env_file" else json.loads(raw)
    if lines is None:
        return {}
    if not isinstance(lines, list) or not all(isinstance(x, str) for x in lines) or "\ufffd" in raw:
        raise ValueError("invalid env")
    values = {}
    for line in lines:
        if label == "env_file":
            line = re.sub(r"^export\s+", "", line.strip())
            if not line or line.startswith("#"):
                continue
        name, sep, value = line.partition("=")
        if name.strip() not in keys:
            continue
        if not sep or name.strip() in values:
            raise ValueError("ambiguous")
        if label == "env_file":
            value = value.strip()
            if "$" in value or "\\" in value or " #" in value:
                raise ValueError("requires dotenv interpreter")
            if value.startswith(("'", '"')):
                if len(value) < 2 or value[-1] != value[0]:
                    raise ValueError("quotes")
                value = value[1:-1]
        values[name.strip()] = value
    return values


def describe(value):
    if value is None:
        return {"state": "absent"}
    if not value:
        return {"state": "empty"}
    result = {"state": "set", "port_status": "unparsed"}
    try:
        parsed = urlsplit(value if "://" in value else "//" + value)
        if parsed.hostname and not any(ch.isspace() for ch in parsed.netloc):
            if parsed.port is not None:
                result["port"] = parsed.port
                result["port_status"] = "explicit"
            elif not parsed.netloc.endswith(":"):
                result["port_status"] = "not_explicit"
    except ValueError:
        result["invalid_port_or_url"] = True
    return result


def compare(sources, keys):
    out = {}
    for key in keys:
        vals = {name: m.get(key) for name, m in sources.items()}
        status = "insufficient"
        if len(vals) >= 2:
            status = (
                "different"
                if len(set(vals.values())) > 1
                else ("equal" if any(vals.values()) else "all_unset")
            )
        pairs = {}
        for a, b in (
            ("env_file", "service_env"),
            ("env_file", "runtime_env"),
            ("service_env", "runtime_env"),
        ):
            if a in vals and b in vals:
                pairs[a + "_vs_" + b] = (
                    "different" if vals[a] != vals[b] else "equal" if vals[a] else "both_unset"
                )
        out[key] = {
            "comparison": status,
            "pairs": pairs,
            "sources": {n: describe(v) for n, v in vals.items()},
        }
    return out


STAMP = re.compile(
    r"(?<!\d)(\d{4}[-/]\d\d[-/]\d\d[ T]\d\d:\d\d:\d\d(?:\.\d{1,9})?(?:Z|[+-]\d\d:?\d\d)?)"
)
TYPE_ERROR = re.compile(
    r"line\s+(\d{1,7}):\s*cannot unmarshal !!(str|int|bool|float|null)\b.{0,128}?\binto\s+(int(?:32|64)?|string|bool|uint(?:32|64)?)\b",
    re.I,
)
EVENTS = {
    "startup_failed": re.compile(r"重启失败|启动失败|未成功|failed to start|restart failed", re.I),
    "config_loaded": re.compile(r"配置加载完成|config(?:uration)? loaded", re.I),
    "rollback_attempt": re.compile(r"恢复变更前|rolling back", re.I),
}
PORT_LINE = re.compile(
    r"""^\s*port\s*:\s*(["']?)(\d{1,5}|\$\{[A-Za-z_][A-Za-z0-9_]{0,62}:-\d{1,5}\})\1\s*(?:#.*)?$"""
)


def port_lines(raw):
    out = []
    for number, line in enumerate(raw.splitlines(), 1):
        hit = PORT_LINE.match(line)
        if hit:
            value = hit[2]
            port = int(value if value.isdigit() else value.split(":-")[1][:-1])
            if 0 < port <= 65535:
                out.append(
                    dict(line=number, port=port, quoted=bool(hit[1]), template=not value.isdigit())
                )
    return {"ports": out[:32], "more": len(out) > 32}


def incident_events(raw):
    groups = {}
    context = None
    for i, line in enumerate(raw.splitlines(), 1):
        line = line[:4096]
        stamp = STAMP.search(line[:128])
        if stamp:
            context = (i, stamp[1].replace("/", "-"))
        ts = context[1] if context and i - context[0] <= 2 else None
        err = TYPE_ERROR.search(line)
        hits = [
            (kind, None, None, None) for kind, pattern in EVENTS.items() if pattern.search(line)
        ]
        if err:
            hits.append(("yaml_type", int(err[1]), err[2], err[3]))
        for key in hits:
            if key not in groups and len(groups) >= 32:
                continue
            event = groups.setdefault(key, dict(kind=key[0], count=0, first_log_line=i, first=ts))
            event.update(count=event["count"] + 1, last=ts, last_log_line=i)
            if key[0] == "yaml_type":
                event.update(config_line=key[1], actual=key[2], expected=key[3])
            if key[0] == "config_loaded":
                match = re.search(r"\blocal_port=(\d{1,5})\b", line)
                if match:
                    event["local_port"] = int(match[1])
    return {"events": list(groups.values()), "groups_at_limit": len(groups) >= 32}


def correlate(checks):
    events = []
    for name, record in checks.items():
        for event in record.get("data", {}).get("events", []):
            events.append(dict(event, source=name))
    loaded = {e["local_port"] for e in events if "local_port" in e}
    listeners = checks.get("current_listeners", {})
    current = listeners.get("data", {}).get("ports", [])
    return dict(
        events=sorted(events, key=lambda e: e["first"] or "~"),
        port_types=checks.get("yaml_file", {}).get("data", {}).get("ports", []),
        listening_now=sorted(loaded.intersection(current)),
        type_error_count=sum(e["count"] for e in events if e["kind"] == "yaml_type"),
        attribution="unknown",
    )


def collect(q, runner=execute):
    jobs = plan(q)
    checks = {}
    envs = {}

    def probe(label):
        started = time.monotonic()
        record = {}
        try:
            code, raw = runner(label, jobs[label])
            if code not in (0, -100):
                record.update(state="failed", exit=code)
                return record, None
            record["state"] = "truncated" if code == -100 else "ok"
            if label in ("env_file", "service_env", "runtime_env"):
                if code:
                    return record, None
                if label != "env_file":
                    header, sep, raw = raw.partition("\n")
                    if (
                        not sep
                        or len(header) > 256
                        or not re.fullmatch(r"[a-zA-Z0-9_:.+ /<>-]+", header)
                    ):
                        raise ValueError("metadata")
                    record["identity"] = header
                    if label == "runtime_env":
                        fields = header.split(" ", 2)
                        if len(fields) != 3 or fields[1] != "running":
                            record["state"] = "not_running"
                            return record, None
                        if q["app"].get("service") and fields[2] != q["app"]["service"]:
                            record["state"] = "wrong_service"
                            return record, None
                return record, parse_env(label, raw, q["app"]["keys"])
            if label.startswith("history_") or label == "install_log":
                record["data"] = incident_events(raw)
            elif label in ("yaml_file", "template_file"):
                record["data"] = port_lines(raw)
            elif label == "current_listeners":
                ports = set()
                for line in raw.splitlines():
                    fields = line.split()
                    if len(fields) >= 4 and fields[3].rsplit(":", 1)[-1].isdigit():
                        ports.add(int(fields[3].rsplit(":", 1)[-1]))
                record["data"] = {"ports": sorted(ports)[:128]}
                if len(ports) > 128:
                    record["state"] = "truncated"
            elif label in ("events", "update_log", "journal", "container_log", "log_file"):
                record["data"] = signatures(raw)
            elif label == "schedule":
                record["entries"] = sum(
                    bool(x.strip()) and not x.lstrip().startswith("#") for x in raw.splitlines()
                )
            elif label == "sizes":
                rows = sorted(raw.splitlines(), key=lambda x: int(x.split()[0]), reverse=True)
                record["data"] = [row[:250] for row in rows[:11]]
            else:
                if label in ("cpu_top", "rss_top"):
                    raw = "\n".join(raw.splitlines()[:11])
                if len(raw) > 3000:
                    record["state"] = "truncated"
                record["data"] = raw.strip()[:3000]
        except FileNotFoundError:
            record["state"] = "missing"
        except PermissionError:
            record["state"] = "denied"
        except (TimeoutError, subprocess.TimeoutExpired):
            record["state"] = "timeout"
        except (OSError, ValueError, TypeError, IndexError):
            record["state"] = "unreadable"
        finally:
            record["ms"] = int(1000 * (time.monotonic() - started))
        return record, None

    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        for label, (record, values) in zip(jobs, pool.map(probe, jobs)):  # noqa: B905 - Python 3.8 worker
            checks[label] = record
            if values is not None:
                envs[label] = values
    # A rolling deployment can replace the instance or revision between two reads.
    for source, evidence, count in (
        ("runtime_env", "instance", 1),
        ("service_env", "deployment", 2),
    ):
        snapshot = checks.get(evidence, {})
        if source in envs and snapshot.get("state") == "ok":
            fields = snapshot["data"].split()
            identity = checks[source]["identity"].split()
            if (
                len(fields) < count
                or fields[:count] != identity[:count]
                or (source == "runtime_env" and (len(fields) < 3 or fields[2] != "running"))
            ):
                checks[source]["state"] = "changed_during_collection"
                del envs[source]
    status = "ok" if jobs else "not_configured"
    if any(c["state"] != "ok" for c in checks.values()):
        status = "partial"
    result = {
        "status": status,
        "checks": checks,
        "observed_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    }
    if q["tool"] == "incident":
        result["evidence"] = correlate(checks)
        if not any(k.startswith("history_") and v["state"] == "ok" for k, v in checks.items()):
            result["status"] = "insufficient"
    if q["tool"] == "config_compare":
        result["diff"] = compare(envs, q["app"].get("keys", []))
        if not q["app"].get("keys") or len(envs) < 2:
            result["status"] = "insufficient"
    return result


def serve():
    global WATCH_CHANNEL
    stream = sys.stdin.buffer
    while True:
        # select() on stdin is available on the Linux target. Windows tests use a pipe with EOF.
        if sys.platform == "linux" and not select.select([stream], [], [], 120)[0]:
            return
        line = stream.readline(16385)
        if not line.endswith(b"\n") or len(line) > 16384:
            return
        request = json.loads(line)
        WATCH_CHANNEL = sys.platform == "linux" and request.pop("watch_channel", False) is True
        print(json.dumps(collect(request), ensure_ascii=True), flush=True)


if __name__ == "__main__":
    serve()
