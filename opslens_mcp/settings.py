"""Trusted operator settings. The model never supplies paths or credentials."""

import ipaddress
import re
import tomllib
from pathlib import Path, PurePosixPath

NAME = r"[A-Za-z0-9][A-Za-z0-9_.-]{0,126}"
UNIT = r"[A-Za-z0-9][A-Za-z0-9_@.:-]{0,150}"
TOOLS = {
    "incident": "Reconstruct a past failure from approved history logs, installer warnings, YAML port types and current listeners in one call. Use first for recovered outages.",
    "overview": "Collect load, memory, capacity, inode, failed units and busiest processes together.",
    "processes": "Inspect CPU and memory leaders or one PID. No full arguments.",
    "services": "List failed systemd services or inspect one unit and its state transitions.",
    "network": "Check interface counters, routes, listeners and socket totals without network probes.",
    "storage": "Inspect filesystems, inodes and block devices plus optional approved directory sizes.",
    "logs": "Count classified error signatures without returning raw log text.",
    "containers": "List Docker container states and inspect the configured deployment.",
    "config_compare": "Compare approved endpoint keys across file, Swarm and container without values. Use include_changes for deployment evidence in one round.",
    "changes": "Correlate restart, deployment, login and scheduler evidence. Never infer who made a change.",
    "performance": "Collect short vmstat sample, pressure and optional today's sysstat history.",
}


def matches(pattern, value):
    return isinstance(value, str) and bool(re.fullmatch(pattern, value))


def valid_host(value):
    if not isinstance(value, str):
        return False
    try:
        ipaddress.ip_address(value)
        return "%" not in value
    except ValueError:
        return len(value) <= 253 and all(
            matches(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?", x) for x in value.split(".")
        )


def load(path):
    file = Path(path).expanduser().resolve()
    cfg = tomllib.loads(file.read_text(encoding="utf-8-sig"))
    ssh = cfg.get("ssh", {})
    app = cfg.get("app", {})
    if (
        set(cfg) - {"ssh", "app", "device"}
        or not isinstance(ssh, dict)
        or not isinstance(app, dict)
    ):
        raise ValueError("Expected [ssh] and optional [app] tables")
    device = cfg.get("device", {"type": "linux"})
    if not isinstance(device, dict) or device.get("type") not in ("linux", "switch"):
        raise ValueError("Expected device.type linux or switch")
    switch = device["type"] == "switch"
    if switch:
        from .switches import profile

        if device.keys() - {"type", "vendor", "ports"} or app:
            raise ValueError("Unexpected switch device option or Linux app")
        device = profile(device.get("vendor"), device.get("ports", []))
    elif set(device) != {"type"}:
        raise ValueError("Unexpected Linux device option")
    auth = ssh.pop("auth", "key")
    if auth != "key" and not (switch and auth == "password" and "client_key" not in ssh):
        raise ValueError("Expected SSH key or switch password authentication")
    if set(ssh) - {"host", "username", "port", "known_hosts", "client_key", "alias"}:
        raise ValueError("Unknown SSH option")
    if not valid_host(ssh.get("host")) or not matches(
        r"[a-zA-Z_][\w.-]{0,63}", ssh.get("username")
    ):
        raise ValueError("Invalid SSH host or username")
    if not matches(NAME, ssh.get("alias", "node")):
        raise ValueError("Invalid node alias")
    if type(ssh.get("port", 22)) is not int or not 1 <= ssh.get("port", 22) <= 65535:
        raise ValueError("Invalid SSH port")
    for key in ("known_hosts", "client_key") if auth == "key" else ("known_hosts",):
        if not isinstance(ssh.get(key), str):
            raise ValueError(f"Missing ssh.{key}")
        local = (file.parent / Path(ssh[key]).expanduser()).resolve()
        if not local.is_file():
            raise ValueError(f"File unavailable: ssh.{key}")
        ssh[key] = str(local)
    if switch:
        ssh["device"] = device
        ssh["auth"] = auth
    allowed = {
        "container",
        "service",
        "unit",
        "env_file",
        "yaml_file",
        "template_file",
        "install_log",
        "history_files",
        "log_file",
        "update_log",
        "directory",
        "keys",
        "sysstat",
    }
    if app.keys() - allowed:
        raise ValueError("Unknown application option")
    history = app.get("history_files", [])
    if (
        not isinstance(history, list)
        or len(history) > 4
        or not all(isinstance(x, str) for x in history)
        or len(set(history)) != len(history)
    ):
        raise ValueError("Expected up to four distinct history files")
    paths = {
        k: app[k]
        for k in (
            "env_file",
            "log_file",
            "directory",
            "update_log",
            "yaml_file",
            "template_file",
            "install_log",
        )
        if k in app
    }
    paths.update({f"history_{i}": p for i, p in enumerate(history)})
    for k, v in paths.items():
        if (
            not matches(r"/[A-Za-z0-9_./@+-]{1,255}", v)
            or ".." in v.split("/")
            or str(PurePosixPath(v)) != v
            or v.startswith("//")
            or v in ("/", "/.")
        ):
            raise ValueError(f"Invalid remote POSIX path: {k}")
    for k in ("container", "service", "unit"):
        if k in app and not matches(UNIT if k == "unit" else NAME, app[k]):
            raise ValueError(f"Invalid name: {k}")
    if type(app.get("sysstat", False)) is not bool:
        raise ValueError("Expected boolean sysstat")
    keys = app.get("keys", [])
    if (
        not isinstance(keys, list)
        or len(keys) > 12
        or any(
            not matches(r"[A-Z][A-Z0-9_]{0,62}", x)
            or re.search("SECRET|TOKEN|PASS|CREDENTIAL|KEY|COOKIE|AUTH", x)
            for x in keys
        )
    ):
        raise ValueError("Use at most 12 non-secret uppercase configuration keys")
    return ssh, app


def request(tool, app, *, pid=None, unit=None, source="journal", minutes=60, include_changes=False):
    if type(include_changes) is not bool or (include_changes and tool != "config_compare"):
        raise ValueError("include_changes requires config_compare")
    if tool not in TOOLS:
        raise ValueError("Unknown tool")
    if pid is not None and (type(pid) is not int or not 1 <= pid <= 4194304):
        raise ValueError("Invalid PID")
    if unit is not None and not matches(UNIT, unit):
        raise ValueError("Invalid systemd unit")
    if (
        source not in ("journal", "kernel", "application", "container")
        or type(minutes) is not int
        or not 1 <= minutes <= 1440
    ):
        raise ValueError("Invalid log selection")
    return dict(
        tool=tool,
        app=app,
        include_changes=include_changes,
        pid=pid,
        unit=unit or app.get("unit"),
        source=source,
        minutes=minutes,
    )
