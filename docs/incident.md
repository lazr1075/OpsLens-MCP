# 案例：两条业务连接报错，更新正常

以下时间和名称为合成数据，统一使用 UTC。用户另行描述 14:56 状态变绿，样例只观察到 14:55。不要把演示输出当作真实主机的证据。

## 从矛盾开始

> 数据传输、任务接收异常。软件更新正常。backend.env 里有地址，为什么网页说未配置？

```sh
python -m opslens_mcp demo config_compare --include-changes
python -m opslens_mcp demo containers
python -m opslens_mcp demo logs
python -m opslens_mcp demo changes
```

1. 先看 `diff.SERVER_ADDRESS.pairs`。文件与服务值一致，运行容器与前两者都不同。文件与 Swarm 定义的端口都是 8008，容器里键有值，地址未显式指定端口。`comparison=different` 说明存在配置漂移。不能从本结果判断端口是否是唯一差异。
2. `runtime_env.identity` 标识正在运行的实例。它与 `containers` 的 `instance` 对应。实例 12:00 启动，文件修改时间为 14:48，当前服务版本 21 在 14:50 更新，状态为 `paused`。
3. 日志在 14:54 命中一次“未配置”特征。结合旧实例与暂停的发布，优先调查部署未完成及应用配置加载顺序。不要根据一条日志就认定根因。
4. `changes` 呈现变更相关证据。登录记录、计划任务条数和更新日志分别来自不同来源。它们无法证明 14:56 的操作者或具体操作。需要覆盖恢复时间的发布记录、管理工具审计、新旧任务 ID 与服务版本。若同事确认使用管理工具修复，标注为当事人说明。

## 给运维人员的建议

先保存当前发布版本、回退点和故障时间段的证据。核对应用最终加载的端点、端口默认值和服务更新暂停原因。若确认部署未完成，按已有发布流程在小范围恢复正确版本，关注实例切换期间的任务中断或重复提交。异常则回退至已知可用版本。助手不执行变更。

恢复后重新核对新实例 ID、变量差异以及实际任务接收和数据传输记录。状态灯变绿只说明页面当时的表现。若仍异常，再检查应用日志、依赖服务及网络证据。

## 只有截图时

先确认授权节点与实际业务实例的对应关系，再检查服务、容器及日志。不要自动把浏览器域名当作 SSH 目标。以下是可向 MCP 客户端发起的调用示例。

```json
[
  {"name":"containers","arguments":{}},
  {"name":"services","arguments":{"unit":"backend.service"}},
  {"name":"logs","arguments":{"source":"container","minutes":30}},
  {"name":"config_compare","arguments":{"include_changes":true,"minutes":120}},
  {"name":"changes","arguments":{"minutes":120}}
]
```

真实环境先核对配置文件映射。若应用日志不在 journal，选择已映射的 `application` 或 `container`。本工具不主动探测外部地址。
