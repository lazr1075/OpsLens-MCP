# 在 WorkBuddy 右侧栏看诊断回放

适用于支持内置网页预览和 `present_files` 的本地 WorkBuddy 桌面任务。MCP 与 WorkBuddy 需要运行在同一台电脑上。运行中的网页由 [WorkBuddy 右侧边栏](https://wb.tencentbuddy.com/docs/workbuddy/From-Beginner-to-Expert-Guide/Function-Description/Right-Sidebar) 展示。MCP 自身不会启动默认浏览器或直接操纵桌面。

## 从旧版或手工补丁升级

已安装旧名 0.5.0 的用户也需要[切换启动入口](clients.md#从旧名称迁移)。新连接器标识为 `opslens-mcp`。

1. 先停止这个 MCP 连接器，保留私有节点配置、审计文件和旧包副本。确认连接器的 `command` 实际指向哪个 Python。路径中可能既有源码目录又有虚拟环境，直接改源码未必会影响已安装程序。
2. 从含新版 wheel 的目录运行以下命令。将示例解释器改成上一步的实际路径。仅限旧环境已装齐依赖的情况，全新环境请按下节安装。

```powershell
$py = 'C:\private\opslens-mcp\venv\Scripts\python.exe'
& $py -I -m pip install --no-index --no-deps --force-reinstall .\opslens_mcp-0.6.0-py3-none-any.whl
& $py -I -m pip check
& $py -I -m opslens_mcp doctor
```

3. 核对 `version` 为 `0.6.0`、`installation` 为 `verified`，`package` 指向对应环境的 `site-packages`。检测依据是安装清单中的摘要，不能替代发布包来源验证。若提示 `source-or-shadowed`，请核对解释器和当前工作目录。建议启动参数以 `-I -X utf8 -m opslens_mcp serve` 开头，保留后续 `--workbuddy --panel ... --audit ... --config ...` 等原参数。
4. 更新配套技能并重新连接。关闭早期版本的旧标签，首次必须通过 `workbuddy_replay` 打开完整只读链接。对照工具返回的版本和页脚版本。两者要一致。普通刷新、同配置重新启动应自动恢复。当前进程不会动态加载新装的代码。

## 从 0.3.0 升级

1. 在新目录安装本版。在客户端保留旧配置备份，停用旧连接器后再启用新版。单实例锁可能使同时启动的第二个连接器失败。
2. 现有 `node.local.toml` 不需要迁移。沿用原来的 `--config`、`--panel` 和 `--audit`，将命令改为新环境的 Python，并在 `serve` 参数中加入 `--workbuddy`。只在旧版完全退出后复用原审计文件。节点别名与模式相同才能回放过往记录。
3. 安装或更新 [配套技能](../skills/opslens-diagnostics/SKILL.md)。将 `skills/opslens-diagnostics` 目录作为技能导入，保留 `SKILL.md` 与 `agents`。不要把服务器程序、入口页、审计日志或私钥放进技能目录。
4. 重新连接 MCP，确认工具清单里有 `workbuddy_replay`。它只负责获取回放链接，另有 Linux 11 项或[交换机](switch.md) 10 项诊断工具。

## 全新安装与演示

Windows PowerShell，在解压后的源码根目录执行。以下示例假设父目录是已存在、仅你有权访问的本地目录。路径可自行替换。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install .
.\.venv\Scripts\opslens.exe client-config --demo --workbuddy --panel ../console.html --audit ../demo.jsonl
```

将最后一条命令输出的服务条目合并到 WorkBuddy 的 MCP 配置。程序会生成绝对路径。也可参考[示例 JSON](../examples/workbuddy.demo.json)手动填写。启动时不会访问生产服务器。

要跟着[部署后的使用动图](../README.md#部署后怎么用)体验逐批审批，请改用下面这条命令生成配置，替换上面的演示条目并重新连接。只启用一个演示条目。入口文件由连接器启动后生成，保留在本机私有目录。

```powershell
.\.venv\Scripts\opslens.exe client-config --demo --workbuddy --panel ../console.html --confirm
```

在本地任务中发送这句验收提示。

> 先调用 workbuddy_replay，把返回的 files 数组原样交给内置 present_files，在右侧栏打开诊断回放。确认 previewed 包含该地址后，仅在 mode 为 demo 时调用 incident。不要打开系统浏览器，不要读取控制台 HTML 文件。

成功时右栏标题为“OpsLens MCP · 诊断回放”。点击“故障回溯”可看到两次模拟类型错误。单独调用回放工具不会增加诊断记录。需要托管程序的模型执行 `present_files` 步骤，客户端版本、工具开关和模型行为会影响自动展示。若只返回地址，在 WorkBuddy 右上角展开侧栏，选择“打开浏览器”，在右栏地址框中输入本次只读链接即可。不要把本地网址发布到公共网络。

## 换成真实配置

按[单机配置说明](setup.md)准备 SSH 密钥、已核实的 known_hosts 和应用映射。停止演示服务，重新生成条目，随后重新连接。

```powershell
.\.venv\Scripts\opslens.exe client-config --config ../node.local.toml --workbuddy --panel ../console.html --audit ../ops.jsonl
```

| 需要做的事 | 在侧栏的操作 |
|---|---|
| 查看本轮和历史 | 选择“实时诊断”或“历史回放”。历史在进程启动时载入。启用 `--audit` 才会产生可跨会话回顾的记录 |
| 查看错误与检查计划 | 使用漏斗按钮筛选需关注的记录。点击记录，展开时间线或切换到“命令”。窄屏用“返回记录”回到列表 |
| 暂停、断开 SSH、急停或人工审批 | 本人点击“启用管控”，选择本次 `--panel` 生成的私有 HTML 入口文件。无需双击它，不要选择源码内的模板。文件仅在当前页读取，刷新回放页后需重新授权 |
| 每批都要批准 | 在启动参数中加 `--confirm`。先只打开回放并启用管控，再发起检查。待审批请求 60 秒后自动拒绝 |
| 连接器重启或回放离线 | 保持已打开的页面，等待 MCP 重新启动。遇到配对失效或切换节点，重新调用 `workbuddy_replay` 打开完整链接 |
| 只想试界面 | 双击 `preview.cmd` 或执行 `python -m opslens_mcp preview`。把终端中的**演示地址**粘贴进 WorkBuddy 右栏，无需安装 MCP。演示与真实会话互相独立 |

### 重连与排错

- 服务器默认监听 `127.0.0.1:37463`。端口被其他进程占用时，先停止旧连接器，也可另选固定的 `--panel-port`。演示和正式环境请分开端口、入口和日志文件。不要在正式实例运行时用同一端口启动演示。
- 首次访问通过完整链接建立配对。成功后，支持本地存储的侧栏可直接刷新 `/replay`。匿名打开这个地址只得到页面框架。对 `/state` 和 `/events` 的未授权请求返回 403 属于预期行为。配对文件位于入口旁，后缀为 `.html.replay.key`。请勿发送、手工编辑或提交。
- 事件流中断、临时 403 或长时间没有心跳时，页面会尝试重新连接。MCP 关闭期间直接刷新可能出现宿主的“连接被拒绝”，需等客户端启动 MCP 后重新打开。没有进程在监听时网页无法自行启动服务。
- 配对过期、WebView 禁止保存数据并已关闭、清除存储、切换目标或升级旧补丁后，用工具返回的新地址重新打开。浏览器禁用存储时，请保留完整链接。重启或刷新会撤销手动管控。历史记录需要启用 `--audit`。
- 若提示另一个 Linux 诊断会话占用，先停用其他客户端的真实诊断实例。端口互不冲突时，单主机锁依然生效。

回放链接含临时查看凭据，可能留在对话历史中，可读取主机标识、检查路径和部分诊断证据。只读链接不能批准操作。管控只约束本 MCP，若同时使用外部 SSH 工具，那些操作不会出现在本页。请勿授予智能体读取私有入口文件或操控审批页面的权限。[权限与数据说明](../SECURITY.md)

## 界面预览

下图取自合成数据的窄屏测试，不含真实主机资料。

| 浅色回放 | 深色详情 |
|---|---|
| ![窄屏回放](sidebar.png) | ![深色主题事件时间线](timeline.png) |
