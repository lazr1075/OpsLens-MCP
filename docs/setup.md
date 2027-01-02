# 安装、配置与排错

本页以 Linux 为例。交换机使用同一安装包和控制台，详见[交换机工具、配置和关联排障](switch.md)。

先按 [README](../README.md) 在仓库根目录创建虚拟环境并安装。命令行下文简写为 `opslens`。若未激活虚拟环境，Windows 使用 `.\.venv\Scripts\opslens.exe`，Linux 和 macOS 使用 `.venv/bin/opslens`。使用 `python -m opslens_mcp` 也可调用同一命令行。更新代码后在同一个环境重新运行 `python -m pip install .`。

## 1. 客户端

WorkBuddy、Codex 和 DeepSeek Harness 请优先使用[各自的配置生成方式](clients.md)。下文为通用 stdio 示例。

```sh
opslens client-config --demo
```

支持 `mcpServers` 的客户端可以合并命令输出。若 `opslens` 在客户端 PATH 内，也可使用 [JSON 示例](../examples/client.demo.json)。手动启动 `opslens serve --demo` 后进程会等待标准输入的 MCP 消息。交互式试用请使用 `demo`。

TOML 客户端可将生成的 `command` 和 `args` 原样对应到服务表。下面假设可从 PATH 启动。

```toml
[mcp_servers.opslens-mcp]
command = "opslens"
args = ["serve", "--demo"]
```

真实环境将参数换成 `["serve", "--config", "/absolute/path/node.local.toml"]`。Windows 可使用 TOML 字面字符串，如 `'D:\ops\node.local.toml'`。每个服务进程固定一台主机和一组应用映射。本地同一用户目录和临时目录仅允许一个真实诊断实例。切换主机前先退出原实例，更新本地配置再重启。[WorkBuddy 右侧栏](workbuddy.md) 和[控制台](operator.md)给出了带审批和计时的配置。

支持目录式技能的 Codex 客户端可把 `skills/opslens-diagnostics/` 复制到 `$CODEX_HOME/skills/` 下，保留 `SKILL.md` 和 `agents/` 的层级。设置完成后在新会话尝试：

> 使用 $opslens-diagnostics 查看节点配置是否与运行实例一致，并说明还缺少哪些证据。

## 2. 远程主机

基础环境面向常见 GNU/Linux。需要 SSH 远程执行权限、`/usr/bin/python3` 3.8+ 及标准库。采集器通过 stdin 发送，在内存中执行，无需远端 pip。固定 PATH 为 `/usr/sbin:/usr/bin:/sbin:/bin`。部分检查依赖 procps、coreutils、util-linux、systemd、iproute2、Docker CLI、last、crontab 或 sysstat。缺少工具时查看单项状态。非 systemd 主机仍可使用资源和网络检查。

将 [示例文件](../examples/node.example.toml) 复制到仓库外，如 `../node.local.toml`。仅 SSH 表必填。主机密钥需通过管理员或可信渠道核实后写入 known_hosts，非默认端口按 `[host]:port` 匹配。客户端使用指定私钥文件，不读取 SSH 配置文件、agent 或密码提示。当前版本仅支持可非交互读取的私钥。不要为此移除现有密钥的口令，按组织规定使用专用身份。若组织只允许加密私钥或跳板机，本版本的连接方式可能不适用。

```toml
[ssh]
alias = "demo-backend"
host = "node.example.invalid"
username = "diagnostics"
port = 22
client_key = "~/.ssh/diagnostics_ed25519"
known_hosts = "~/.ssh/known_hosts"

[app]
unit = "backend.service"
container = "backend-1"
service = "stack_backend"
env_file = "/opt/example/backend.env"
keys = ["SERVER_ADDRESS"]
log_file = "/var/log/example/backend.log"
update_log = "/var/log/example/update-cron.log"
```

- 替换示例域名和名称。客户端本地路径支持 `~` 或相对于 TOML 文件的路径。远程使用规范 POSIX 绝对路径，仅允许 ASCII 字母、数字及 `_./@+-`，不允许父目录跳转、根目录或尾部斜杠。配置文件和日志逐级拒绝软链接。
- `unit` 是 systemd 单元。`container` 是本机容器名或 ID。`service` 是 Swarm 服务名，需要在可查看服务定义的管理节点上执行。若容器在工作节点，当前单主机版本无法跨机器做原子比对。普通 Docker 或 Compose 用户请省略 `service`，比较文件和容器即可。
- `keys` 最多 12 个非敏感大写变量名。支持单行 `NAME=value`、简单引号和 `export`。不执行变量展开，复杂表达式、重复目标键和转义可能返回 `unreadable`。使用实际部署所用的文件，注意 Compose 插值和应用参数的优先级。
- 可选 `directory` 启用限定文件系统的目录占用检查，小心大型目录的扫描开销。可选 `sysstat = true` 启用 `sar -u`。不需要的项直接省略。
- 文件更新后重启 MCP 进程。容器替换后核对名字或 ID 是否仍匹配。配置不接受密码或关闭主机校验的选项。

## 3. 验证与记录

```sh
opslens check overview --config ../node.local.toml
opslens check config_compare --include-changes --config ../node.local.toml
opslens client-config --config ../node.local.toml --audit ../diagnostics.jsonl
```

`check` 使用默认工具参数。自定义日志窗口、单元或 PID 由 MCP 调用传入。`check` 返回码为 0 表示采集完整，2 表示参数错误、采集不完整或失败。发现配置不一致时，采集仍然可以成功。

会话第一次调用会建立 SSH 连接并启动临时 Python 采集器。后续调用返回的 `worker_reused` 表示是否复用该进程。每次仍实时采集，不缓存旧诊断结果。客户端在空闲 90 秒后会为下次调用重新启动采集器，远端进程等候请求 120 秒后自行退出。取消、超时或收到无效响应时会关闭当前通道，避免下一次读取旧结果。

启用审计后异步追加调用和控制事件，每行一个 JSON 对象。记录的 `elapsed_ms` 包含排队及可能的首次建连开销，不含 AI 推理。分项 `ms` 是远端执行耗时，并发项不能直接相加。比较同一 MCP 会话内连续几次 `overview` 可观察冷、热连接区别。每次单独调用 CLI 都会创建新进程。审计文件达到 2 MiB 后在下次写入时轮转，保留一份 `.jsonl.1`。目录须已存在且仅授权人员可访问。

| 现象 | 下一步 |
|---|---|
| `host_key_or_public_key_rejected` | 核实主机指纹、用户名、端口和授权公钥 |
| `check_connection_key_or_remote_python` | 检查网络、密钥可读性、远程解释器及登录脚本是否向 stdout 打印无关内容 |
| `timeout` | 检查 SSH 握手、主机负载和文件系统是否阻塞 |
| `missing`、`failed` 或 `denied` | 核对工具、路径与账号可见范围。命令非零退出时同时查看 `exit` |
| `changed_during_collection` | 实例、状态或部署版本在采集中不一致。待发布稳定后重新核对，已剔除此来源 |
| `wrong_service` 或 `not_running` | 对照当前容器 ID、Swarm 标签及状态，更新应用映射 |
| `not_configured`、`insufficient` | 核实可选路径和目标键，检查是否有至少两个来源读取成功 |
| `blocked` | 按提示查看控制台，暂停或拒绝后停止调用。真实递归目录扫描需要控制台审批。急停后需手动解锁和恢复 |
| `audit_warning` | 检查本地目录与写入权限，采集结果仍会返回 |

卸载可先移除客户端条目与复制的技能目录，再在对应虚拟环境执行 `python -m pip uninstall opslens-mcp`。本项目不会更改远程服务配置。
