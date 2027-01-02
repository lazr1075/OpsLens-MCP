"""Keep the admission gate on the same asyncio loop as SSH and MCP."""

import asyncio
import shlex
import time
from collections import deque
from datetime import datetime, timezone

from . import demo, settings
from .collector import plan
from .control import Journal, Lease


def utc():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


class Engine:
    def __init__(
        self,
        config=None,
        audit=None,
        *,
        panel=None,
        confirm=False,
        preview=False,
        workbuddy=False,
        client=None,
        panel_port=0,
        switch=None,
        case=None,
    ):
        if (workbuddy or client == "workbuddy") and not panel:
            raise ValueError("WorkBuddy requires a private panel file")
        self.client = "workbuddy" if workbuddy else client
        self.workbuddy = self.client == "workbuddy"
        self.replay = bool(panel and self.client)
        self.panel_port = panel_port
        self.profile = str(config.resolve()) if config else "demo"
        self.switch = None
        if case and (case.suffix != ".opscase" or case.is_symlink() or not case.parent.is_dir()):
            raise ValueError("Use a private .opscase path")
        self.case = case
        self.backend = None
        self.lease = None
        if config:
            from .transport import SSH

            if switch:
                raise ValueError("--switch requires demo mode")
            ssh, self.app = settings.load(config)
            self.switch = ssh.pop("device", None)
            if self.switch:
                from .switches.session import SwitchSSH

                self.backend = SwitchSSH(ssh, self.switch)
            else:
                self.backend = SSH(ssh)
            self.alias = ssh.get("alias", "node")
            self.target = f"{ssh['username']}@{ssh['host']}:{ssh.get('port', 22)}"
            self.lease = Lease()
            self.mode = "ssh"
        else:
            self.alias = "demo"
            self.target = "demo-node · 192.0.2.10"
            self.app = demo.APP
            self.mode = "demo"
            if switch:
                from .switches import example

                self.switch = example(switch)
                self.app = {}
                self.alias = "demo-" + switch
                self.target = "demo-switch · 192.0.2.20"
        self.device = self.switch["vendor"] if self.switch else "linux"
        if self.switch:
            self.profile += ":switch:" + self.device + ":" + str(self.switch["ports"])
        if case:
            self.profile += ":case:" + str(case.absolute())
        self.audit = Journal(audit)
        self.panel_file = panel
        self.panel = None
        self.preview = preview
        self.confirm = confirm
        self.state = "ready"
        self.started = False
        self.running = None
        self.tasks = {}
        self.serial = asyncio.Lock()
        self.counter = 0
        self.total_ms = 0
        self.entries = deque(maxlen=100)
        self.history = []
        self.pending = None
        self.warning = None
        self.generation = 0

    def start(self):
        if self.started:
            return
        if self.lease:
            self.lease.acquire()
            if self.lease.stopped():
                self.state = "locked"
        if self.panel_file or self.preview:
            from .panel import Panel

            self.history = self.audit.history(self.alias, self.mode, self.device)
            self.panel = Panel(self, self.panel_file)
        self.started = True
        self.publish()

    def publish(self):
        if self.panel:
            conn = getattr(self.backend, "conn", None)
            self.panel.publish(
                dict(
                    device=self.device,
                    case_enabled=bool(self.case),
                    node=self.alias,
                    target=self.target,
                    mode=self.mode,
                    state=self.state,
                    connected=bool(conn and not conn.is_closed()),
                    confirm=self.confirm,
                    running=self.running,
                    waiting=self.pending[0] if self.pending else None,
                    rows=list(self.entries),
                    history=self.history,
                    audit=bool(self.audit.path),
                    warning=self.warning or self.audit.warning,
                    generation=self.generation,
                    count=self.counter,
                    total_ms=self.total_ms,
                )
            )

    def record(self, row):
        self.audit.append(dict(node=self.alias, device=self.device, mode=self.mode, **row))

    def cancel(self, all_tasks):
        for number, task in list(self.tasks.items()):
            if all_tasks or self.running != number:
                task.cancel()

    async def control(self, action, value=None):
        # No MCP tool exposes this method. The authenticated local panel is its sole route.
        if action == "stop":
            self.state = "locked"
            self.generation += 1
            self.cancel(True)
            if self.backend:
                self.backend.abort()
            if self.lease:
                try:
                    self.lease.set_stop(True)
                except OSError:
                    self.warning = "lock_write_failed"
        elif action == "unlock" and self.state == "locked" and value == self.generation:
            if self.tasks:
                return False
            if self.lease:
                self.lease.set_stop(False)
            self.warning = None
            self.state = "paused"
        elif action == "pause" and self.state == "ready":
            self.state = "paused"
            self.cancel(False)
        elif action == "resume" and self.state == "paused" and value == self.generation:
            self.state = "ready"
        elif action == "disconnect" and self.state != "locked":
            self.state = "paused"
            self.generation += 1
            self.cancel(True)
            if self.backend:
                self.backend.abort()
        elif action in ("approve", "deny") and self.state == "ready" and self.pending:
            number, future = self.pending
            if value != number or future.done():
                return False
            future.set_result(action == "approve")
        elif action == "policy" and self.state != "locked" and value in ("confirm", "auto"):
            self.confirm = value == "confirm"
        elif (
            action == "example" and self.mode == "demo" and self.state == "ready" and not self.tasks
        ):
            asyncio.create_task(
                self.call("incident")
                if self.switch
                else self.call("config_compare", include_changes=True)
            )
            return True
        else:
            return False
        self.record(
            dict(utc=utc(), tool="control", status=action, elapsed_ms=0, reason=str(value or ""))
        )
        self.publish()
        return True

    async def close(self):
        self.state = "closed"
        self.cancel(True)
        if self.tasks:
            await asyncio.gather(*list(self.tasks.values()), return_exceptions=True)
        try:
            if self.backend:
                await self.backend.close()
        finally:
            if self.panel:
                await asyncio.to_thread(self.panel.close)
            if self.lease:
                self.lease.close()
            if self.audit.writer:
                await asyncio.to_thread(self.audit.close)

    async def _execute(self, q, row):
        number = row["id"]
        async with self.serial:
            if self.state != "ready":
                return dict(status="blocked", reason=self.state)
            heavy = not self.switch and "sizes" in plan(q) and self.mode == "ssh"
            if self.confirm or heavy:
                if not self.panel:
                    return dict(status="blocked", reason="panel_required")
                row["status"] = "waiting"
                row["reason"] = "directory_scan" if heavy else "confirmation"
                future = asyncio.get_running_loop().create_future()
                self.pending = number, future
                self.publish()
                try:
                    if not await asyncio.wait_for(future, 60):
                        return dict(status="blocked", reason="denied")
                except TimeoutError:
                    return dict(status="blocked", reason="approval_timeout")
                finally:
                    self.pending = None
            if self.state != "ready":
                return dict(status="blocked", reason=self.state)
            row.pop("reason", None)
            row["status"] = "running"
            row["sample_utc"] = utc()
            self.running = number
            self.publish()
            try:
                if not self.backend:
                    if self.preview:
                        await asyncio.sleep(0.8)
                    if self.switch:
                        from .switches.demo import demo as simulate

                        return simulate(q)
                    return demo.demo(q)
                import asyncssh

                try:
                    return await self.backend.run(q)
                except (asyncssh.HostKeyNotVerifiable, asyncssh.PermissionDenied):
                    return dict(status="error", reason="host_key_or_public_key_rejected")
                except TimeoutError:
                    return dict(status="error", reason="timeout")
                except (asyncssh.Error, OSError, EOFError, ValueError, RuntimeError):
                    return dict(
                        status="error",
                        reason="switch_session_failed"
                        if self.switch
                        else "check_connection_key_or_remote_python",
                    )
            finally:
                self.running = None

    async def call(self, tool, **kwargs):
        if self.switch:
            from .switches import request

            q = request(self.switch, tool, **kwargs)
        else:
            q = settings.request(tool, self.app, **kwargs)
        self.start()
        start = time.perf_counter()
        self.counter += 1
        number = self.counter
        row = dict(id=number, utc=utc(), tool=tool, status="queued", probes={})
        if self.panel:
            row["commands"] = (
                q["commands"]
                if self.switch
                else {
                    k: ("读取 " + args[0] if args[0].startswith("/") else shlex.join(args))
                    for k, args in plan(q).items()
                }
            )
            if self.switch and "repeat" in q["commands"]:
                row["interval"] = q["interval"]
            self.entries.appendleft(row)
        cancelled = False
        if self.state != "ready" or len(self.tasks) >= 12:
            result = dict(status="blocked", reason=self.state if self.state != "ready" else "busy")
        else:
            task = asyncio.create_task(self._execute(q, row))
            self.tasks[number] = task
            self.publish()
            try:
                result = await task
            except asyncio.CancelledError:
                cancelled = bool(asyncio.current_task().cancelling())
                result = dict(status="blocked", reason="cancelled")
            finally:
                self.tasks.pop(number, None)
        result.update(
            node=self.alias,
            mode=self.mode,
            tool=tool,
            elapsed_ms=round((time.perf_counter() - start) * 1000),
        )
        result.update(device=self.device, observed_at=row.get("sample_utc"))
        if self.switch:
            result["mapped_ports"] = self.switch["ports"]
        if (
            self.case
            and tool in ("incident", "network", "optical", "traffic")
            and result.get("checks")
        ):
            from .case import exchange

            try:
                result["case"] = exchange(
                    self.case, result, self.device if self.switch else None, row["sample_utc"]
                )
            except (ValueError, OSError, RecursionError, TypeError):
                result["case"] = {"error": "case_unavailable"}
            row["case"] = result["case"]
        self.total_ms += result["elapsed_ms"]
        if self.audit.path or self.panel:
            probes = {
                n: {"state": v["state"], "ms": v["ms"]} for n, v in result.get("checks", {}).items()
            }
            meta = dict(
                utc=row["utc"],
                tool=tool,
                status=result["status"],
                elapsed_ms=result["elapsed_ms"],
                probes=probes,
                reason=result.get("reason", ""),
            )
            row.update(meta)
            if self.panel:
                row["changed"] = (
                    [
                        key
                        for key, entry in result.get("diff", {}).items()
                        if isinstance(entry, dict)
                        and entry.get("comparison") == "different"
                        and key in self.app.get("keys", [])
                    ]
                    if isinstance(result.get("diff"), dict)
                    else []
                )
                if self.switch or tool == "incident":
                    if "evidence" in result:
                        row["evidence"] = result["evidence"]
                row["reused"] = (
                    result.get("session_reused" if self.switch else "worker_reused") is True
                )
            self.record(meta)
            self.publish()
            if self.audit.warning:
                result["audit_warning"] = self.audit.warning
        if cancelled:
            raise asyncio.CancelledError
        return result
