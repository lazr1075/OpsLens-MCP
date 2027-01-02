"""Compare local MCP discovery metadata. Never calls a diagnostic tool or SSH."""

import argparse
import json
import os
import subprocess
import tempfile
from pathlib import Path


def compact(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


def discover(python, args, root):
    protocol = "2025-06-18"
    frames = [
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": protocol,
                "capabilities": {},
                "clientInfo": {"name": "tool-catalog-comparison", "version": "1.0"},
            },
        },
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
    ]
    # Keep the subprocess independent of caller credentials and MCP settings.
    env = {
        k: v
        for k, v in os.environ.items()
        if k.upper()
        in {
            "PATH",
            "WINDIR",
            "SYSTEMROOT",
            "COMSPEC",
            "PATHEXT",
            "SYSTEMDRIVE",
            "LANG",
            "LC_ALL",
            "TEMP",
            "TMP",
            "TMPDIR",
        }
    }
    env.update(
        HOME=str(root),
        USERPROFILE=str(root),
        LINUX_MCP_TOOLSET="fixed",
        LINUX_MCP_LOG_DIR=str(root / "logs"),
        LINUX_MCP_TRANSPORT="stdio",
    )
    proc = subprocess.run(
        [str(python), "-I", "-B", "-X", "utf8", "-m", *args],
        input=b"".join(compact(obj) + b"\n" for obj in frames),
        capture_output=True,
        cwd=root,
        timeout=45,
        env=env,
    )
    messages = [json.loads(line) for line in proc.stdout.splitlines() if line.strip()]
    replies = {msg["id"]: msg.get("result", {}) for msg in messages if "id" in msg}
    if proc.returncode or "tools" not in replies.get(2, {}):
        reason = proc.stderr.decode(errors="replace").strip().splitlines()[-2:]
        raise RuntimeError(f"Discovery failed for {args[0]}: {reason}")
    if replies[1]["protocolVersion"] != protocol or replies[2].get("nextCursor"):
        raise RuntimeError("Protocol mismatch or paginated result")
    tools = replies[2]["tools"]
    common = [
        {key: item.get(key) for key in ("name", "description", "inputSchema")} for item in tools
    ]
    return {
        "count": len(tools),
        "full_tools_bytes": len(compact(tools)),
        "name_description_input_bytes": len(compact(common)),
        "names": sorted(item["name"] for item in tools),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--legacy-python", type=Path, required=True)
    parser.add_argument("--new-python", type=Path, required=True)
    options = parser.parse_args()
    baseline = options.legacy_python.absolute()
    new = options.new_python.absolute()
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        demo = ["opslens_mcp", "serve", "--demo"]
        panel = ["--panel", str(root / "panel.html"), "--panel-port", "0"]
        results = {
            "legacy_fixed": discover(baseline, ["linux_mcp_server"], root),
            "diagnostics": discover(new, demo, root),
            "workbuddy": discover(new, [*demo, *panel, "--workbuddy"], root),
            "codex": discover(new, [*demo, *panel, "--client", "codex"], root),
            "deepseek": discover(new, [*demo, *panel, "--client", "deepseek"], root),
        }
    print(json.dumps(results, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
