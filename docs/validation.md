# 0.2.0 验证记录

## 可复核的范围

- Windows 主机，Python 3.12。32 个测试中通过 28 个，按平台跳过 4 个。包括标准 MCP 客户端启动、全部工具调用、回环 SSH 公钥校验、进程复用、异常响应隔离及重建。
- 隔离的 x86_64 Alpine Linux 3.22 虚拟机，内核 6.12.123，Python 3.12.16。执行 `test_core.py` 的 24 项和 `test_docker_cli.py` 的 1 项，均通过。其中包含 Windows 跳过的 4 项。跨平台合计覆盖全部 32 个不同用例。
- Docker CLI 28.3.3 对临时 Unix socket 发出真实 inspect 请求。服务端由测试样本模拟，验证 CLI 模板、容器身份、端口差异和输出过滤。没有连接真实 Docker 或 Swarm 集群。
- 另外用 Windows MCP 客户端经 stdio、AsyncSSH 和 Dropbear 连接隔离虚拟机中的非特权用户。同一会话依次请求 10 个工具，共 11 次调用。冷启动后 10 次均复用了采集进程。主机没有 systemd、lsblk、last 和 crontab，且压力指标不可用。相关检查正确返回 `partial`，保留其他成功项。未验证这些组件在完整生产部署中的实际输出。

## 耗时对照

同一套 QEMU 软件模拟环境，2 个虚拟 CPU，768 MiB 内存。比较开发过程中两个实现，执行顺序一致，优化前后均支持合并查询。每项各测一次。时间取 MCP 返回的 `elapsed_ms`，包含 SSH 交互和采集，不含 AI 推理。模拟环境的解释器启动成本较高，这些数字不适合推算其他服务器的耗时。

| 调用 | 每次启动采集器 | 会话内复用采集器 |
|---|---:|---:|
| 首次 `overview`，含 SSH 登录 | 5016 ms | 5031 ms |
| `config_compare` 同时查变更 | 4984 ms | 609 ms |
| `config_compare` 单独比对 | 4578 ms | 250 ms |
| `containers` | 4625 ms | 344 ms |
| `network` | 4328 ms | 78 ms |
| `performance`，含两秒采样 | 6500 ms | 2047 ms |

首次登录仍要启动解释器。复用进程主要减少连续排查时的等待。含变更的比对在两次测试中都缺少 journal，端口差异、文件修改时间、部署状态和更新日志均成功返回。

## 自行复测

在安装了依赖的虚拟环境中按 [贡献指南](../CONTRIBUTING.md) 运行全套测试。在 Linux 上可只运行以下两组，使用 Python 3.11+ 和可执行的 Docker CLI。

```sh
python3 -m unittest discover -s tests -p test_core.py -v
python3 -m unittest discover -s tests -p test_docker_cli.py -v
```

测真实延迟时，使用已授权的测试节点。在同一 MCP 会话中先后调用 `overview`、`config_compare(include_changes=true)` 和 `config_compare`，分别记录 `worker_reused`、`status`、`elapsed_ms`。重复数次，分开比较冷启动和热调用。CLI 的 `check` 每次新建进程，无法测量会话复用。
