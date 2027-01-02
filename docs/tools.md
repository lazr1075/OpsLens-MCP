# 工具与迁移对照

本页以 Linux 为例。交换机使用同一安装包和控制台，详见[交换机工具、配置和关联排障](switch.md)。

`python -m opslens_mcp tools` 列出 11 个 Linux 诊断工具。额外启用 `--workbuddy` 时，MCP 还会注册一个无参数的 `workbuddy_replay`。它仅生成当前进程的本机只读回放地址，不访问服务器、不增加诊断计数。详见[侧栏说明](workbuddy.md)。Codex 或 DeepSeek Harness 模式加 `--panel` 后，使用 `diagnostic_replay` 返回只读回放链接和最近十条检查摘要，见[三平台接入](clients.md)。每次调用使用客户端配置固定的主机。参数中不接受目标地址、命令、路径、凭据或脚本。省略参数时使用下表默认值。

| 工具 | MCP 参数 | 采集内容 |
|---|---|---|
| `incident` | 无 | 对照已授权的历史日志、安装告警、YAML 和模板中的 `port`、当前 TCP 监听。返回事件分类、行号和次数。[范围与示例](operator.md) |
| `overview` | 无 | 内核与架构、启动时间、负载、内存、本地磁盘与 inode、CPU 与 RSS 排名前十的进程、失败服务。若配置了单元也会检查其状态 |
| `processes` | `pid` 可选，1 至 4194304 | 默认按 CPU 和驻留内存列前十，指定 PID 时查看父进程、状态、运行时间等。不回传完整命令行 |
| `services` | `unit` 可选，默认取配置 | 失败单元列表及指定 systemd 单元的状态、PID、重启计数和时间 |
| `network` | 无 | 网卡计数、地址、路由、监听端口、套接字统计。仅查看本机状态 |
| `storage` | 无 | 本地文件系统、inode、块设备。配置 `directory` 后额外执行同一文件系统内的 `du` 并列出最大的 11 行，含目录总计 |
| `logs` | `source` 默认 `journal`，可选 `kernel`、`application`、`container`。另有 `unit`、`minutes` | 返回错误特征次数与可解析的首末时间。不回传原文。`unit` 仅用于 journal，默认取配置。内核日志取本次启动。容器需配置 `container` |
| `containers` | 无 | 本机 Docker 容器状态；配置目标后返回容器 ID、创建和启动时间、重启次数、OOM 标志、Swarm 服务和发布状态 |
| `config_compare` | `include_changes` 默认 `false`，`minutes` 默认 60 | 逐键比较 `env_file`、`service_env`、`runtime_env`。仅比较已成功采集的来源 |
| `changes` | `minutes` | 本机登录与重启记录、当前用户计划任务条数、cron 和 Docker 日志特征，映射后附加更新时间、文件修改时间和部署状态 |
| `performance` | 无 | `vmstat 1 3` 短采样、CPU/内存/I/O 压力。启用 `sysstat` 时读当日 `sar -u`，首行历史均值与采样值应分开解释 |

`minutes` 默认 60，范围 1 至 1440。journal、内核和容器最多请求最近 250 行。`changes` 中仅 journal 受时间窗口约束。`logs` 与 `changes` 的应用和更新日志文件按文件尾部 64 KiB 采样，不保证覆盖某一时间段。日志匹配为启发式，一行可能命中多个特征，同类首末时间按出现顺序记录。没有命中不能排除故障。

`config_compare(include_changes=true)` 同轮附带可用的实例状态、部署版本、更新日志、文件修改时间和 cron/Docker journal 摘要。`minutes` 只影响 journal，默认不读取登录记录和 crontab。若本次两次读取的实例 ID、运行状态或服务版本不匹配，标记 `changed_during_collection` 并将相应来源排除出比对。文件和日志仍非原子快照。

## 结果约定

- `mode` 为 `demo` 或 `ssh`。`node` 是本地别名。`observed_utc` 为采集完成时间。`status=ok` 表示采集完成，可能包含严重故障。
- `partial` 表示有失败或截断。`insufficient` 表示配置对比或历史证据不足。`blocked` 表示请求被控制策略阻止或取消。`not_configured` 表示没有配置相应来源。`error` 表示 SSH 或采集器失败。客户端还需处理 MCP 自身的参数错误。
- `checks` 保存各检查的 `state`、`ms` 及有限数据。`failed` 带退出码，`truncated` 数据可能不全。每个外部程序限时 5 秒，最多读取 64 KiB，常规文本只回传前 3000 字符。文件读取受操作系统 I/O 影响。单次 SSH 任务等待上限 30 秒，不包含前一轮排队。响应限制 256 KiB。
- `diff` 的 `comparison` 为 `different`、`equal`、`all_unset` 或 `insufficient`。`pairs` 逐对标注 `equal`、`different` 或 `both_unset`，未能读取的来源不参与配对。每个源区分 `set`、`empty`、`absent`。有值时 `port_status` 为 `explicit`、`not_explicit` 或 `unparsed`。没有显式端口不等于没有默认端口。比较为逐字符串比较，不执行 Compose 渲染。
- `runtime_env` 是容器创建配置中的 `Config.Env`。`identity` 含实例 ID、状态与 Swarm 标签。异常实例被排除。`service_env` 取服务模板。读取独立并发进行，不保证原子快照。滚动更新时复查 ID 和版本。应用最终配置需要应用侧证据。

## 从原有 23 个入口迁移

原安装包为 `linux-mcp-server 1.9.0` 的 fixed 工具集。这里按问题合并查询，新工具名和参数有变化。没有复用旧服务的虚拟环境、代理或历史数据。

| 原入口 | 数量 | 新位置与取舍 |
|---|---:|---|
| `get_system_information`、`get_cpu_information`、`get_memory_information`、`get_disk_usage` | 4 | `overview`、`performance`、`storage`。聚焦运行状态，省略发行版、CPU 型号和部分静态清单 |
| `get_hardware_information` | 1 | 仅保留架构和块设备。移除 PCI、USB 盘点 |
| `list_processes`、`get_process_info` | 2 | `processes`。默认前十，减少上下文和参数泄露 |
| `get_network_interfaces`、`get_network_connections`、`get_listening_ports` | 3 | `network`。保留监听和汇总，移除逐条远端连接清单 |
| `list_services`、`get_service_status` | 2 | `services`。默认聚焦失败单元及指定服务 |
| `get_service_logs`、`get_journal_logs`、`read_log_file` | 3 | `logs`。按来源合并，返回特征摘要 |
| `list_block_devices`、`list_directories`、`list_files`、`read_file` | 4 | `storage`、`config_compare`。保留限定目录占用和配置比对，取消任意文件浏览与全文读取 |
| `pcp_guide`、`pcp_list_metrics`、`pcp_query_metrics`、`pcp_performance_summary` | 4 | `performance` 使用 vmstat、PSI 和可选 sysstat。不提供 PCP 归档任意指标查询；依赖 PCP 的用户可保留原服务 |

新增容器、变更证据与历史故障检查。可选本机控制台显示检查计划、执行状态与耗时，JSONL 保存元数据。此次没有迁移任何私有历史记录。
