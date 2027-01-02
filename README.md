# OpsLens MCP

**从 Linux 网卡到交换机端口，跟着证据查故障。**

OpsLens MCP 是面向 WorkBuddy、Codex 和 DeepSeek Harness 的只读 SSH 诊断服务。操作者选择一台设备，AI 按需取证，控制台展示每批检查，支持审批、暂停、断开和急停。修复由人确认和执行。

**v0.6.0 新增交换机模式（实验性）** · 锐捷 RGOS / 华三 Comware / 华为 VRP / 思科 IOS 系列。四种配置已在本机模拟设备上验证，尚未做真机兼容性认证。Linux 仍提供 11 项诊断，切到交换机后提供 10 项。启用回放时另有 1 个本地工具。没有新增运行时依赖。

[快速安装](#安装与接入) · [交换机配置与支持范围](docs/switch.md) · [三平台接入](docs/clients.md) · [权限边界](SECURITY.md)

## 服务器偶尔掉线，怎么判断是不是链路问题？

> 检查已登记的 8 号口，看看 CRC 还在增长吗？有闪断记录吗？光功率是否超过设备阈值？告诉我先核对什么、怎么修、如何验证。

![交换机诊断演示，从概览、审批到端口快照和上一台 Linux 设备的摘要](docs/switch.gif)

图中为合成数据，采样等待已缩短。10 秒内新增 58 个 CRC 错误，接收功率 −23.6 dBm，低于设备报告的 −20 dBm 下限。优先核对对端发光和链路损耗。仅凭这些指标还无法锁定哪一个部件损坏。

在源码根目录用 Python 3.11+ 即可离线体验，无需密钥或安装依赖。

```bash
python -m opslens_mcp demo incident --switch h3c --sample-seconds 10
python -m opslens_mcp preview --switch h3c
```

`preview` 输出本机私有地址，手动在本机打开，按 Ctrl+C 结束。真实排障请使用[交换机接入教程](docs/switch.md)。同一故障可选用 `--case`，先停止 Linux 连接器再切到交换机，保留少量链路指标供对照。

## Linux 诊断与版本对比

[使用动图](#部署后怎么用) · [离线演示](#离线演示) · [客户端接入](docs/clients.md) · [工具清单](docs/tools.md) · [权限边界](SECURITY.md) · [对比方法](docs/comparison.md)

**一次调用就能核对部署文件、Swarm 服务定义和容器创建环境。** 历史故障可以按时间回看，启用逐批确认后由你决定每批检查能否执行。

![24 秒对比演示。原版分项查文件和日志，0.5.0 一次标出三处配置中的端口差异，随后演示故障时间线、人工审批与工具定义体积。](docs/comparison.gif)

图中“原版”指原有 `linux-mcp-diagnostics` 部署使用的 `linux-mcp-server 1.9.0 fixed` 加外接回放。左侧按工具清单展示流程，右侧取自 0.5.0 合成案例。**80.3% 仅指工具定义字节数的降幅**，实际排障耗时需单独测量。[查看数据及各自适用场景](docs/comparison.md)

## 配置里明明有地址，为什么页面还在报错？

> 数据传输和任务接收异常，软件更新却正常。刚更新过服务，能帮我看看吗？

以仓库的合成样例为例。一次 `config_compare(include_changes=true)` 会对照已授权的环境变量和部署记录。下面是 `SERVER_ADDRESS` 这一个键的结果。

| 从哪里读取 | 键的状态 | 显式端口 |
|---|---|---|
| 部署文件 | 有值 | 8008 |
| Swarm 服务定义 | 有值，与文件一致 | 8008 |
| 运行容器的创建环境 | 有值，与前两者不同 | 未指定 |

**能确认配置存在差异。** 同一次检查还发现发布状态为 `paused`。下一步先核对任务版本、应用最终加载的地址和默认端口。确认影响后再决定如何修复。容器创建环境本身无法证明应用最终采用了哪个值。

如果服务已经恢复，`incident` 可从已映射的历史日志中寻找启动失败、特定 YAML 类型错误及加载成功的时间。只有当前端口在监听、缺少历史日志时，结果会标明证据不足。[查看完整案例](docs/incident.md) · [查看时间线](docs/timeline.png)

## 离线演示

在源码根目录使用 Python 3.11 或更高版本。以下命令只用标准库和合成数据，无需服务器、模型或 SSH 密钥。按本机环境将 `python` 换成 `python3` 或 `py -3.12`。

```sh
python -m opslens_mcp demo config_compare --include-changes
python -m opslens_mcp demo incident
python -m scripts.verify_examples
```

第三条命令核对配置漂移、历史启动失败、历史日志无权读取三个场景。最后一项应显示 `insufficient` 和 `unknown`。[场景及预期结果](docs/scenarios.md)

想试界面，运行 `python -m opslens_mcp preview`，Windows 也可双击 [preview.cmd](preview.cmd)。将终端输出的临时演示地址粘贴到本机内置浏览器，结束时按 Ctrl+C。这个地址含演示控制权限，请勿分享。

## 部署后怎么用

已接入 WorkBuddy 的用户可以按这段 **40 秒教程** 试一次。示例开启了 `--demo --workbuddy --panel ../console.html --confirm`，使用合成数据。[安装和生成配置](docs/workbuddy.md#全新安装与演示) · [Codex 与 DeepSeek Harness 接入](docs/clients.md)

![WorkBuddy 部署后使用教程。从右侧栏打开回放，确认目标，选择本机入口，批准六项检查，展开第 31 行类型报错的时间线，最后演示真实主机的提问方式。](docs/quickstart.gif)

**复制到 WorkBuddy 新任务中**

> 先调用 workbuddy_replay，将返回的 files 原样交给内置 present_files，在右侧栏打开诊断回放。确认 previewed 包含该链接且 mode 为 demo 后，调用 incident 回溯连接异常，列出证据、修复建议和验证方法。不要打开系统浏览器或读取控制台入口文件。

1. **核对目标。** 右栏显示 `demo` 和“故障回溯”。默认自动放行时直接看第 3 步。
2. **本人审批。** 选择“启用管控”，在本机选择本次 `--panel` 生成的私有入口。核对六项检查后点“仅批准这一次”，有疑问就拒绝。入口文件不要发给助手。
3. **核对证据。** 点“故障回溯”并展开“时间线”。模拟日志中有两次第 31 行类型错误，随后加载成功，当前 8008 正在监听。修复执行者未知。

回放面板取自本地演示服务。对话和选文件画面为操作示意。切换到[真实主机](#连接自己的主机)后，先确认目标别名并配置应用日志映射。

## 你能控制什么

- **固定目标。** 操作者在本机配置目标和允许读取的应用路径。模型不能通过工具参数切换主机、任意读取文件或提交 Shell 命令。
- **逐批确认。** 使用 `--panel` 和 `--confirm` 后，请求先显示检查清单。你可以批准这一次或拒绝。60 秒内未确认则拒绝。默认模式下常规检查自动放行。
- **中止诊断。** 暂停会拦截新请求，当前批次可以完成。断开 SSH 会取消当前请求并关闭连接。急停还会锁定本实例，解锁后仍需手动恢复。
- **查看记录。** 默认只保留会话内记录。开启 `--audit` 后可回看工具名、状态、耗时等元数据。历史记录不含命令原文或业务日志正文。

[完整控制台截图](docs/console.png) · [逐批审批截图](docs/confirm.png) · [控制台与计时](docs/operator.md) · [只读侧栏](docs/workbuddy.md)

控制台只约束本 MCP。请给 SSH 账号最小权限，并在宿主中单独限制其他 SSH、终端、浏览器控制和本机文件访问能力。诊断结果可能包含主机名、IP、账号和服务名称。接入云端模型前请核对[数据边界](SECURITY.md)。

## 安装与接入

仓库和安装包名为 `opslens-mcp`，命令为 `opslens`，也可使用 `python -m opslens_mcp`。从旧版升级请先看[改名迁移说明](docs/clients.md#从旧名称迁移)。

先建立独立虚拟环境并安装。以下示例运行在源码根目录，首次安装需要依赖包。`doctor` 应显示安装路径、版本及 `verified`。

**Windows PowerShell**

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install .
.\.venv\Scripts\python.exe -I -m opslens_mcp doctor
```

**Linux / macOS**

```sh
python3 -m venv .venv
.venv/bin/python -m pip install .
.venv/bin/python -I -m opslens_mcp doctor
```

按[三平台接入指南](docs/clients.md)生成配置，先选择 `--demo` 试用。以下为各客户端启用本机回放后的用法。

| 客户端 | 配置 | 怎样查看检查记录 |
|---|---|---|
| WorkBuddy | [JSON](examples/workbuddy.demo.json) | 模型调用 `workbuddy_replay`，再交给内置 `present_files` 显示右栏 |
| Codex | [TOML](examples/codex.demo.toml) | `diagnostic_replay` 返回最近十条检查摘要和本机只读链接 |
| DeepSeek Harness | [Cordis 补丁](examples/deepseek.cordis.patch.yml) | 同样使用 `diagnostic_replay`，通过现有 MCP 管理器注册 |

回放额外注册一个本地工具。服务不主动打开系统浏览器。配套 [Skill](skills/opslens-diagnostics/) 可选，用于指导助手选择检查、区分事实与假设、给出回退方案。

## 连接自己的主机

交换机请看[独立配置](docs/switch.md)。以下步骤适用于 Linux。

1. 将 [node.example.toml](examples/node.example.toml) 复制到仓库外的私有目录，按[配置说明](docs/setup.md)填写 SSH 主机、专用私钥、核实过的 `known_hosts` 和按需启用的应用映射。
2. 远端需有 `/usr/bin/python3` 3.8+ 及相应系统工具。采集器经 SSH 在内存中运行，无需远端安装 Python 包。单机 Swarm 比对要求当前主机同时可见服务和目标容器。
3. 在已激活的虚拟环境执行 `opslens check overview --config ../node.local.toml`。核实 `mode=ssh` 和目标别名。随后把配置生成命令中的 `--demo` 换成 `--config ../node.local.toml`，重新接入客户端。
4. 每次只启用一个真实诊断实例。切换客户端前先退出原实例。请勿把配置、控制入口、回放链接或配对密钥提交到仓库。

## 还可以查哪些问题

| 症状 | 建议先查 |
|---|---|
| 主机卡顿、内存或磁盘告警 | `overview`，再按需选 `processes`、`storage`、`performance` |
| 启动失败、容器反复重启 | `services`、`containers`、`logs` |
| 连接失败、端口不符 | `network`、`logs`，若有配置矛盾先用 `config_compare` |
| 历史故障已恢复 | `incident`，结合 `changes` 核对变更和覆盖时段 |

需要全文检索、硬件盘点或 PCP 归档查询时，请先看[覆盖范围与取舍](docs/comparison.md)。当前每次只连接一台设备，不执行修复或多机编排。

[更新计划](docs/roadmap.md) · [0.6.0 验证记录](docs/validation-06.md) · [测试与贡献](CONTRIBUTING.md) · [MIT 许可](LICENSE)
