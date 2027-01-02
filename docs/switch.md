# 从服务器网卡查到交换机端口

**v0.6.0 实验功能。** 先用合成数据练习，再由操作者选定一台已获授权的交换机。现有 Linux 配置可以直接沿用，无需增加 `[device]`。交换机走 SSH 交互终端，不向设备上传脚本，不需要在设备上安装 Python 或额外代理。

## 1 · 离线试跑

Python 3.11+，在源码根目录运行。演示中的两次采样使用合成时间，不代表真机速度。

```bash
python -m opslens_mcp tools --switch h3c
python -m opslens_mcp demo incident --switch h3c --sample-seconds 10
python -m opslens_mcp preview --switch h3c
```

将 `preview` 给出的私有地址复制到本机预览窗，按 Ctrl+C 退出。选择“故障回溯”，点选端口快照可查看已采集的信息，点选动作不下发命令。红色表示需要复核，灰色的空闲口本身可以完全正常。快照按回显顺序绘制，未还原物理机箱。

![窄屏深色回放示例](switch-sidebar.png)

## 2 · 接入智能体

先完成[虚拟环境安装](../README.md#安装与接入)，用该环境的 `opslens` 运行。下面三条选一条，生成配置片段，手动合并到客户端并重新连接。每次只启用一个实际诊断实例。选择只有自己可访问的入口文件位置。

```bash
opslens client-config --demo --switch h3c --workbuddy --panel ../demo-switch.html --confirm
opslens client-config --demo --switch h3c --client codex --panel ../demo-switch.html --confirm
opslens client-config --demo --switch h3c --client deepseek --panel ../demo-switch.html --confirm
```

- WorkBuddy 使用 [JSON 和内置侧栏](workbuddy.md)，调用 `workbuddy_replay` 后用 `present_files` 打开只读回放。需要审批时由本人在“启用管控”中选择本机生成的入口文件，切勿发送给模型。
- Codex 使用 TOML，DeepSeek Harness 使用 Cordis YAML。启用面板后通过 `diagnostic_replay` 取回链接和近期摘要。[客户端详细步骤](clients.md)
- 建议随客户端安装[配套技能](../skills/opslens-diagnostics/SKILL.md)。向智能体提问后核对别名、模式、端口和审批清单。未确认前不会执行待批检查。

> 请检查登记的 GigabitEthernet 1/0/8，采样 5 秒，核对 CRC 增量、收发光功率和闪断记录。区分现象、可能原因和缺失证据，告诉我如何人工修复和验收。

## 3 · 切换到授权真机

将[配置示例](../examples/switch.example.toml)复制到项目外的 `../switch.local.toml`。填入目标、专用只读用户名、经过独立核验的 known_hosts、专用私钥和端口。不要混入 Linux 的 `[app]`。示例地址仅供文档使用。真实配置使用 `--config` 取代演示参数 `--demo --switch h3c`。

| 设备系列 | vendor | ports 中单个名称的示例 | 命令核对参考 |
|---|---|---|---|
| 锐捷 RGOS | `ruijie` | `GigabitEthernet 0/8` | [锐捷维护指南](https://www-file.ruijie.com.cn/Fu/Article/beb75736-0d2a-45c2-a50c-293c5116c895/v7/20250213163438/PDF/00-pdf/%E9%94%90%E6%8D%B7%E6%95%B0%E6%8D%AE%E4%B8%AD%E5%BF%83%E4%BA%A4%E6%8D%A2%E6%9C%BA%E7%BB%B4%E6%8A%A4%E6%8C%87%E5%8D%97%28V1.1%29.pdf?response-content-type=application%2Foctet-stream#page=194) |
| 华三 Comware | `h3c` | `GigabitEthernet 1/0/8` | [H3C 命令参考](https://www.h3c.com/en/Support/Resource_Center/EN/Home/Public/00-Public/Technical_Documents/Reference_Guides/Command_References/H3C_CR-35328/03/202609/2929698_294551_0.htm) |
| 华为 VRP | `huawei` | `GigabitEthernet 0/0/8` | [华为光模块检查](https://info.support.huawei.com/network/ptmngsys/Web/tsrev_s/en/content/s/01_edesk_optical_interface_cannot_up/edesk_optical_interface_cannot_up_edesk002.html) |
| 思科 IOS / IOS XE | `cisco` | `GigabitEthernet1/0/8` | [Cisco Catalyst 命令参考](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-18/command_reference/b_1718_9300_cr.pdf#page=340) |

参考文档用于核对命令差异。四个配置均只在本机模拟会话中测试，具体型号、软件版本、授权等级和回显格式可能不同。选择与设备可接受的实际命令一致的端口写法。最多 96 个定向端口，名称须精确匹配，包括空格。`ports` 为空时仍可读概览与全局表。

```bash
opslens client-config --config ../switch.local.toml --workbuddy --panel ../switch.html --confirm
```

新配置生效后，先批准 `overview`，确认设备身份和命令可用性，再测一个已知接口。若使用 Codex 或 Harness，将 `--workbuddy` 换成相应的 `--client` 选项。建议始终保留 `--confirm`。命令行 `opslens check overview --config ../switch.local.toml` 会直接连真机，仅供操作者独立检查，不经过面板审批。

默认用可非交互读取的专用私钥。仅交换机允许在 `[ssh]` 中删除 `client_key`，设置 `auth = "password"`，从可信环境为启动进程提供 `OPSLENS_SSH_PASSWORD`。禁止把口令写入示例、聊天或生成的客户端配置。无交互式二次认证、自动提权、修改算法策略或跳过主机身份验证的选项。

## 4 · 十个工具与判断边界

| 工具 | 用途 |
|---|---|
| `overview` | 版本、CPU、内存、硬件和端口摘要 |
| `health` | 风扇、温度、电源等可识别传感器 |
| `interfaces` | 接口表，指定 `port` 时另查该口详细状态和累计计数 |
| `optical` | 读取单口光功率，优先对照设备回报的上下限 |
| `traffic` | 同一端口两次采样，计算可识别计数器的差值和速率 |
| `vlan` | VLAN 表、端口模式等摘要 |
| `stp` | 生成树角色和状态，阻塞本身不能证明环路 |
| `aggregation` | 聚合组与成员状态线索 |
| `logs` | 设备日志中的分类事件，保留设备顺序，不回传全文 |
| `incident` | 一批核对端口表、日志、光模块和两次采样 |

后三种定向检查 `optical`、`traffic`、`incident` 未指定 `port` 时选择首个登记端口。多个端口建议明确指定。后两项的 `sample_seconds` 为 1 至 10 的整数，默认 3。实际间隔看 `evidence.delta.seconds`。`reset_or_wrap` 表示读数回退或清零信息变化，需要重采。仅有累计错包或短时间零增量都不足以还原昨日故障。

`ok` 只代表各项返回了可解析的数据。查看每项 `checks` 与 `evidence`。`partial` 或 `insufficient` 说明存在证据缺口。无相关事件时回溯不能确认历史故障。`unsupported`、`unparsed`、`truncated` 分别提示拒绝或不支持、未识别、输出不完整。`unknown` 的光功率结论不可用统一经验值代替。日志时间和本机 UTC 采样时间须分别核对。

**解析限制**　主要识别常见英文单通道回显，端口表最多保留 128 项，事件最多 32 条。设备日志可能已轮转。要求常规 `<name>` 或 `name>`、`name#` 提示符。按固定[命令表](../opslens_mcp/switches/__init__.py)串行执行，同一连接复用终端。每条最多翻页 32 次、192 KiB、8 秒，整批上限 45 秒。交互提示异常或超限会终止会话。无任意 CLI 入口。遇到不兼容时请记录型号、版本、工具和已脱敏的小段样本，勿直接提交设备日志。

## 5 · 一个故障，两端证据

默认不保留跨设备指标。按故障在私有目录新建独立文件名。先在源码根目录模拟两次独立调用。

```bash
python -m opslens_mcp demo network --case ../demo.opscase
python -m opslens_mcp demo incident --switch h3c --case ../demo.opscase
```

实际使用时，在两份客户端配置生成命令中都加 `--case ../link-01.opscase`，确保指向同一个私有绝对路径。为两台设备设置不同的 `ssh.alias`。

1. 连接 Linux，调用 `network`，保留已识别的网卡累计错误和丢包值。停止该连接器释放单设备锁。
2. 操作者手动换为交换机配置，重连并调用 `incident`。核对 `case.previous` 中的别名、时间、接口。`optical` 和 `traffic` 也能保存可识别的光功率或 CRC 增量。
3. 核对布线和时间后再判断关联。`relationship=unverified` 表示没有自动确认拓扑。若接收功率低且同一采样期 CRC 持续增长，优先核对对端发光、链路损耗和跳线。由人工按变更流程逐项处理，记录原接法以便回退。修复后同样本窗口重测，确认功率回到设备范围、错误不再增长、业务恢复。

文件最多 64 KiB，读取最近 24 小时内另一类设备的最后一条摘要，不会自动清理。演示与真实数据不能混用。文件损坏、达到上限或不安全时可能出现 `case_unavailable`，请改用新的私有文件。`--audit` 单独保存检查元数据。[权限与数据边界](../SECURITY.md)
