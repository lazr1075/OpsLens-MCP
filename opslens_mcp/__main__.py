import argparse
import asyncio
import json
import os
import sys
from pathlib import Path

from .clients import doctor, generate
from .engine import Engine
from .panel import DEFAULT_PORTS
from .settings import TOOLS
from .switches import TOOLS as SWITCH_TOOLS
from .switches import VENDORS


async def preview(switch):
    engine = Engine(preview=True, switch=switch)
    try:
        engine.start()
        engine.preview = False
        for tool in (
            ("overview", "health", "interfaces", "optical", "incident")
            if switch
            else ("overview", "network", "containers", "config_compare", "incident")
        ):
            await engine.call(tool)
        engine.preview = True
        print("OpsLens MCP · WorkBuddy sidebar preview (synthetic data only)", flush=True)
        print(engine.panel.url, flush=True)
        await asyncio.Event().wait()
    finally:
        await engine.close()


def main():
    parser = argparse.ArgumentParser(
        prog="opslens", description="OpsLens MCP - read-only Linux and switch diagnostics"
    )
    commands = parser.add_subparsers(dest="cmd", required=True)
    commands.add_parser("doctor", help="identify loaded Python package and verify wheel files")
    sample = commands.add_parser("preview", help="local console with synthetic data")
    sample.add_argument("--no-browser", action="store_true", help=argparse.SUPPRESS)
    tools = commands.add_parser("tools", help="list the MCP tools")
    demo = commands.add_parser("demo", help="offline synthetic incident, no dependencies")
    demo.add_argument("tool", choices=sorted(set(TOOLS) | set(SWITCH_TOOLS)), nargs="?")
    for p in (tools, sample, demo):
        p.add_argument("--switch", choices=VENDORS)
    demo.add_argument("--case", type=Path)
    demo.add_argument(
        "--include-changes",
        action="store_true",
        help="With config_compare, include deployment evidence",
    )
    for name in ("serve", "check", "client-config"):
        cmd = commands.add_parser(name)
        if name == "check":
            cmd.add_argument(
                "tool",
                choices=sorted(set(TOOLS) | set(SWITCH_TOOLS)),
                nargs="?",
                default="overview",
            )
            cmd.add_argument("--config", type=Path, required=True)
            cmd.add_argument(
                "--include-changes",
                action="store_true",
                help="With config_compare, include deployment evidence",
            )
        else:
            cmd.add_argument("--switch", choices=VENDORS, help="Switch simulator, requires --demo")
            cmd.add_argument("--client", choices=tuple(DEFAULT_PORTS))
            cmd.add_argument("--panel-port", type=int, help="local port (0 selects a random port)")
            cmd.add_argument("--panel", type=Path, help="private local launcher .html")
            cmd.add_argument(
                "--workbuddy",
                action="store_true",
                help="enable the read-only viewer for WorkBuddy present_files",
            )
            cmd.add_argument(
                "--confirm", action="store_true", help="require operator approval for every batch"
            )
            group = cmd.add_mutually_exclusive_group(required=True)
            group.add_argument("--config", type=Path)
            group.add_argument("--demo", action="store_true")
        cmd.add_argument("--case", type=Path)
        cmd.add_argument("--audit", type=Path)
    for p in (demo, commands.choices["check"]):
        p.add_argument("--port", help="Exact mapped switch port")
        p.add_argument("--sample-seconds", type=int)
    args = parser.parse_args()
    if args.cmd == "demo" and not args.tool:
        args.tool = "incident" if args.switch else "config_compare"
    if args.cmd == "doctor":
        report = doctor()
        print(json.dumps(report, indent=2))
        if report["installation"] != "verified":
            sys.exit(1)
        return
    if args.cmd == "preview":
        try:
            asyncio.run(preview(args.switch))
        except KeyboardInterrupt:
            pass
        return
    panel = getattr(args, "panel", None)
    confirm = getattr(args, "confirm", False)
    workbuddy = getattr(args, "workbuddy", False)
    client = getattr(args, "client", None)
    if workbuddy and client not in (None, "workbuddy"):
        parser.error("--workbuddy cannot be combined with a different client")
    if workbuddy:
        client = args.client = "workbuddy"
    if client == "workbuddy" and not panel:
        parser.error("--workbuddy requires --panel")
    if confirm and not panel:
        parser.error("--confirm requires --panel")
    if panel and panel.suffix.lower() != ".html":
        parser.error("--panel expects an .html path")
    port = getattr(args, "panel_port", None)
    if port is not None and not panel:
        parser.error("--panel-port requires --panel")
    if port is None and panel and client:
        try:
            legacy = os.environ.get("LINUX_DIAG_PANEL_PORT", DEFAULT_PORTS[client])
            port = int(os.environ.get("OPSLENS_PANEL_PORT", legacy))
        except ValueError:
            parser.error("OPSLENS_PANEL_PORT or LINUX_DIAG_PANEL_PORT expects a port in 0..65535")
    if port is not None and not 0 <= port <= 65535:
        parser.error("--panel-port must be in 0..65535")
    if args.cmd == "tools":
        for name, description in (SWITCH_TOOLS if args.switch else TOOLS).items():
            print(f"{name:18}{description}")
        return
    try:
        config = getattr(args, "config", None)
        audit = getattr(args, "audit", None)
        if audit and audit.suffix != ".jsonl":
            parser.error("Audit path must end in .jsonl")
        engine = Engine(
            config,
            audit,
            panel=panel,
            confirm=confirm,
            client=client,
            panel_port=port or 0,
            switch=getattr(args, "switch", None),
            case=args.case,
        )
    except (ValueError, OSError, TypeError) as exc:
        parser.error(
            "Check TOML settings and local key files. "
            + (str(exc) if type(exc) is ValueError else type(exc).__name__)
        )
    if args.cmd == "client-config":
        print(generate(args))
        return
    if args.cmd == "serve":
        from .server import build

        build(engine).run(transport="stdio")
        return

    if args.include_changes and args.tool != "config_compare":
        parser.error("--include-changes requires config_compare")

    async def run():
        try:
            if engine.switch:
                return await engine.call(
                    args.tool, port=args.port, sample_seconds=args.sample_seconds
                )
            if args.port is not None or args.sample_seconds is not None:
                raise ValueError("Switch only arguments")
            return await engine.call(args.tool, include_changes=args.include_changes)
        finally:
            await engine.close()

    try:
        result = asyncio.run(run())
    except (RuntimeError, OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2))
    if result["status"] != "ok":
        sys.exit(2)


if __name__ == "__main__":
    main()
