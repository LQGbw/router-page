# 部署与维护

本仓库用于保存当前系统源码及安装配置。以下约定来自已有部署，操作前应根据目标服务器逐项修改。不要把运行中的数据库和私密配置提交到 GitHub。

## 项目港

1. 将 `web/` 中的文件部署到静态站点目录（现有布局是 `/home/ubuntu/edge-proxy/sites/project-hub/`）。
2. 将 `server.py` 放到 `/home/ubuntu/project-hub/server.py`；首次部署时把 `projects.example.json` 复制为该目录下的 `data/projects.json`。已有清单必须保留。
3. 在 `server.py` 中配置项目清单路径、绑定地址和 PUT 请求允许的 Origin。模板 Origin 是 `https://192.0.2.10`，需要改为实际访问地址。
4. 安装 `deploy/project-hub.service`。它当前依赖 Docker 网桥地址 `172.21.0.1`；如果网桥不同，需要同步修改服务绑定和代理地址。
5. 在已有 HTTPS 站点中合并 `deploy/Caddyfile.fragment`，让已有登录保护覆盖整个 `/hub` 与 `/hub/*`，包括 API。使用已有入口证书和账号，切勿把真实密码或哈希提交到源码。
6. 先备份代理配置、验证配置，再重载；API 服务本身依赖代理的登录保护，不应直接公开。

项目港读取 `/hub/api/projects` 和 `/hub/api/monitoring`。项目清单修改带 revision；并发冲突返回 409。

`web/app.js` 中有开发时留下的示例默认项目，生产清单实际以服务器 API 为准。公开版本中的地址均为示例。

## Uptime Kuma

`deploy/compose.monitoring.yaml` 提供单个容器配置，数据持久化、仅本机绑定管理端口并限制内存和日志量。首次运行时确保外部 Docker 网络 `web` 已存在。

`monitoring/kuma-setup.cjs` 在 Kuma 容器内运行，使用它自带的 socket.io-client 初始化监控账号、检测项和内部状态页。先修改容器名、网桥地址、心词 Host 头和监控目标。内部账号在服务器随机生成，凭证只保存在持久化数据目录中。

该脚本使用 Kuma 内部 Socket.IO 协议，升级上游版本时必须重新验证。首次配置应等待 Kuma 完成数据库初始化。监控 ID 由初始化脚本保存到 `harbor-monitors.json`，供采集器使用。

Kuma 的内部状态页只供本机读取，不通过公共路由直接公开。默认检测周期 60 秒，页面每 30 秒刷新，数据库保留期设置为 30 天。

## Beszel

从官方发布页获取 v0.21.2 的 Linux amd64 Hub 和 Agent，核对官方 checksums 后解压到：

- `/home/ubuntu/project-doctor/downloads/beszel_linux_amd64/beszel`
- `/home/ubuntu/project-doctor/downloads/beszel-agent_linux_amd64/beszel-agent`

将 `monitoring/install-beszel.py` 放入 `/home/ubuntu/project-doctor/` 后，审阅路径和服务设置再执行。脚本会初始化本机 Hub、随机管理员凭证、监控系统记录、SSH 公钥和 Agent，创建开机启动服务。

Hub 监听 `127.0.0.1:8090`，Agent 监听 `127.0.0.1:45876`。关闭容器日志和 inspect 详情页面。Agent 通过 Docker 组读取容器指标；Docker 组具备管理能力，不能将其描述为强制只读权限。

## 拾页

`folio/observability.mjs` 在 Node HTTP 层增加健康检查及脱敏日志，适配当前使用 vinext 独立入口的生产运行包。它不是完整的拾页应用源码。

在 `server.js` 启动入口中，于启动 HTTP 服务前导入：

```js
import './observability.mjs';
```

生产数据目录默认 `/data`，可通过 `FOLIO_DATA_DIR` 配置。需要 `notes.json` 存在且有效。

- `/folio/api/health`：数据目录读写、文章 JSON 完整性、日志目录可写性；异常返回 503。
- `/folio/api/health/live`：进程存活检查。
- 日志：`/data/observability/events.jsonl`，按约 2 MB 轮转，保留当前及三个历史文件。

记录中不保存正文、请求参数、完整外链、密码或原始错误消息；只保留分类线索。服务本来的其他日志不受该模块控制。通过原来的代理登录保护访问健康接口。

`folio/install-folio.py` 是首次上线的迁移脚本，包含当时启动文件的固定校验值；已经执行过的环境会拒绝重跑。后续更新应审阅新入口，备份后接入模块。重新构建拾页运行包时，必须保留导入、模块及数据卷，再验证健康接口。

## 采集、诊断与演练

将 `monitoring/collector.py`、`canary.py`、`drill.py` 放到 `/home/ubuntu/project-doctor/`，安装相应 systemd 配置。

采集器读取内部 Kuma 状态页、Beszel REST、拾页健康接口和轮转日志，向项目港数据目录原子写入脱敏汇总。规则诊断不会执行修复命令。资源指标旧于 180 秒、探测旧于 240 秒时按未知处理；页面汇总旧于 120 秒时不再显示正常。

`drill.py` 是人工运行的隔离探针演练，需要 sudo 创建自动复原计时器。先确认 `state()` 中使用的监控 ID 与实际 `harbor-monitors.json` 的 drill 项相同，不能假定新环境一定为 6。它只修改演练开关，不关闭真实项目。

新项目需要增加 Kuma 检测项和采集器中的项目 ID 映射。普通页面检测不能替代业务检测。

## 验收与备份

初始部署已验证：五项真实检测正常；Beszel 指标可用；未登录的监控 API 和健康接口返回 401；登录后返回 200；隔离探针从 503 到恢复 200 的链路完整通过。上述结果属于初始验收，不代表当前实时状态。

维护时备份项目清单、Kuma 数据、Beszel 数据及服务配置到受保护的位置。GitHub 只保存代码；它不能替代生产数据备份。

上游文档：
- https://github.com/louislam/uptime-kuma
- https://beszel.dev/guide/getting-started
- https://beszel.dev/guide/rest-api
