"""Synthetic incident. Never reads host settings or invokes any programs."""

from .collector import collect

APP = dict(
    yaml_file="/demo/client.yml",
    template_file="/demo/install.sh",
    install_log="/demo/install.log",
    history_files=["/demo/day-1.log", "/demo/day-2.log"],
    container="demo-backend",
    service="demo-stack_backend",
    unit="demo.service",
    env_file="/demo/backend.env",
    keys=["SERVER_ADDRESS"],
    log_file="/demo/app.log",
    update_log="/demo/update.log",
    sysstat=True,
    directory="/demo",
)

SAMPLES = {
    "yaml_file": "# generated\n" * 29 + "upstream:\n  port: 3306\n",
    "template_file": "  port: ${UPSTREAM_PORT:-3306}",
    "install_log": "2026-01-01 09:50:51 client 重启失败，正在恢复变更前配置",
    "history_1": "ERROR: 2026/01/01 09:50:52 yaml: unmarshal errors:\n  line 31: cannot unmarshal !!str `3306` into int",
    "history_2": "ERROR: 2026/01/02 13:54:02 yaml: unmarshal errors:\n  line 31: cannot unmarshal !!str `3306` into int\n2026/01/02 13:55:41 客户端配置加载完成: local_port=8008",
    "current_listeners": "LISTEN 0 128 127.0.0.1:8008 0.0.0.0:*",
    "env_file": "SERVER_ADDRESS=https://hub.example.invalid:8008",
    "runtime_env": 'demo-id running demo-stack_backend\n["SERVER_ADDRESS=https://hub.example.invalid"]',
    "service_env": 'demo-stack_backend 21 2026-01-02T14:50:00Z\n["SERVER_ADDRESS=https://hub.example.invalid:8008"]',
    "instance": "demo-id 2026-01-02T12:00:00Z running 2026-01-02T12:00:00Z 0 false demo-stack_backend",
    "deployment": "demo-stack_backend 21 2026-01-02T14:50:00Z paused",
    "docker": "demo-id demo-backend Up 3 hours",
    "system": "Linux demo-node x86_64",
    "load": "0.12 0.10 0.09 1/200 555",
    "memory": "Mem: 8192 MiB total, 6100 MiB available",
    "space": "/dev/demo 40G 10G 30G 25% /",
    "inodes": "/dev/demo 25% /",
    "uptime": "2026-01-02 11:00:00",
    "failed": "",
    "unit": "Id=demo.service\nActiveState=active",
    "cpu_top": "PID %CPU COMM\n123 2 demo",
    "rss_top": "PID RSS COMM\n123 8192 demo",
    "process": "123 demo",
    "interfaces": "2: eth0: <UP> state UP\n RX: bytes packets errors dropped missed mcast\n 32400 400 24 8 0 1\n TX: bytes packets errors dropped carrier collsns\n 11000 130 0 0 0 0",
    "addresses": "eth0 UP 192.0.2.10/24",
    "routes": "default via 192.0.2.1",
    "listeners": "tcp LISTEN 0 128 127.0.0.1:8080",
    "sockets": "TCP: 3",
    "blocks": "demo 40G disk ext4 /",
    "sizes": "1024 /demo\n512 /demo/log",
    "schedule": "0 3 * * * /demo/update",
    "events": "2026-01-02T14:50:00Z docker service update paused",
    "update_log": "2026-01-02T03:00:00Z update check",
    "logins": "demo-user 14:45",
    "boots": "reboot 11:00",
    "env_mtime": "2026-01-02 14:48:00 +0000",
    "pressure": "some avg10=0.00",
    "sample": "us sy id wa\n2 1 97 0",
    "history": "Average: all 2% user",
}


def demo(q):
    def runner(label, args):
        if label in ("journal", "container_log", "log_file"):
            return 0, "2026-01-02T14:54:01Z endpoint not configured"
        return 0, SAMPLES[label]

    result = collect(q, runner)
    result["observed_utc"] = "2026-01-02T14:55:00+00:00"
    return result
