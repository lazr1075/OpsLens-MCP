"""Host configuration and installation diagnostics. Never read any user's client settings."""

import base64
import hashlib
import json
import sys
from importlib import metadata
from pathlib import Path

from . import __version__

NAME = "opslens-mcp"


def doctor():
    package = Path(__file__).resolve().parent
    report = dict(version=__version__, python=sys.executable, package=str(package))
    try:
        dist = metadata.distribution(NAME)
    except metadata.PackageNotFoundError:
        return dict(report, installation="source-only")
    report["installed"] = dist.version
    if Path(dist.locate_file("opslens_mcp")).resolve() != package:
        return dict(report, installation="source-or-shadowed")
    checked = set()
    changed = []
    for file in dist.files or ():
        if (
            file.parent.as_posix() not in ("opslens_mcp", "opslens_mcp/switches")
            or file.hash is None
        ):
            continue
        if file.hash.mode != "sha256":
            continue
        path = Path(file.locate())
        checked.add(file.as_posix().removeprefix("opslens_mcp/"))
        if (
            not path.is_file()
            or base64.urlsafe_b64encode(hashlib.sha256(path.read_bytes()).digest())
            .rstrip(b"=")
            .decode()
            != file.hash.value
        ):
            changed.append(file.as_posix())
    required = {"panel.py", "console.js", "console.css", "console.html", "__main__.py"}
    required.update({"switches/" + n + ".py" for n in ("__init__", "session", "parse", "demo")})
    required.update(
        {
            "case.py",
            "settings.py",
            "engine.py",
            "server.py",
            "collector.py",
            "clients.py",
            "control.py",
            "transport.py",
            "demo.py",
            "__init__.py",
        }
    )
    ok = required <= checked and not changed and dist.version == __version__
    return dict(
        report, installation="verified" if ok else "modified-or-incomplete", changed=changed
    )


def generate(args):
    flags = ["--config", str(args.config.resolve())] if args.config else ["--demo"]
    if args.switch:
        flags += ["--switch", args.switch]
    if args.case:
        flags += ["--case", str(args.case.absolute())]
    if args.panel:
        flags += ["--panel", str(args.panel.absolute())]
    if args.client == "workbuddy":
        flags += ["--workbuddy"]
    elif args.client:
        flags += ["--client", args.client]
    if args.panel_port is not None:
        flags += ["--panel-port", str(args.panel_port)]
    if args.confirm:
        flags += ["--confirm"]
    if args.audit:
        flags += ["--audit", str(args.audit.resolve())]
    command = sys.executable
    argv = ["-I", "-X", "utf8", "-m", "opslens_mcp", "serve", *flags]
    if args.client == "codex":
        return (
            f"[mcp_servers.{NAME}]\n"
            f"command = {json.dumps(command, ensure_ascii=False)}\n"
            f"args = {json.dumps(argv, ensure_ascii=False)}\n"
            "startup_timeout_sec = 20\ntool_timeout_sec = 120"
        )
    entry = dict(command=command, args=argv)
    if args.client == "deepseek":
        # JSON flow values are valid YAML and preserve Windows paths exactly.
        row = dict(serverName=NAME, transport="stdio", **entry, toolCallTimeoutMs=120000)
        return (
            "- insert:\n"
            f"    - id: mcp-server-{NAME}\n"
            "      name: '@deepseek-ai/dsh-mcp-manager/server'\n"
            "      config: " + json.dumps(row, ensure_ascii=False)
        )
    if args.client == "workbuddy":
        entry["type"] = "stdio"
    return json.dumps({"mcpServers": {NAME: entry}}, indent=2, ensure_ascii=False)
