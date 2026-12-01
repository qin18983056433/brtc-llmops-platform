# Windows 本地开发

前端使用 Vite，后端使用 Flask，异步任务使用 Celery。Windows 无需 Docker；当前本地配置连接虚拟机 `192.168.10.19` 的 PostgreSQL、Redis 和 Weaviate。

## 安装依赖

首次安装时，在项目根目录运行：

```powershell
python -m venv api/venv
api/venv/Scripts/python.exe -m pip install -r api/requirements-windows.txt
cd ui
npm.cmd ci
cd ..
```

## 本地配置

- `api/.env`：后端连接配置，已加入 Git 忽略规则。首次在其他电脑使用时，可复制 `.env.example` 后配置服务地址、连接凭据和模型密钥。
- `ui/.env.development.local`：本地覆盖 `VITE_API_PREFIX=http://127.0.0.1:5001`，不影响部署配置。
- PostgreSQL 使用虚拟机端口 `5432`，Redis 使用 `6379`，Weaviate 同时需要 HTTP `8080` 和 gRPC `50051`。
- 当前使用虚拟机现有 PostgreSQL 数据库和向量数据，测试操作会影响这些数据。需要完全隔离时应另建开发数据库和向量库。
- 本地 Redis 缓存使用 DB `10`，Celery broker/result 分别使用 DB `11`/`12`，与 Compose 默认的 DB `0`/`1` 分开。
- 本地启动不会自动执行数据库迁移。

## 启动

分别打开三个 PowerShell 终端，在项目根目录运行：

```powershell
# 终端 1：后端 API，支持代码热重载
powershell -ExecutionPolicy Bypass -File .\scripts\dev.ps1 api

# 终端 2：前端，支持热更新
powershell -ExecutionPolicy Bypass -File .\scripts\dev.ps1 ui

# 终端 3：异步任务（文档处理等功能需要）
powershell -ExecutionPolicy Bypass -File .\scripts\dev.ps1 worker
```

打开 <http://localhost:5172>，API 地址为 <http://127.0.0.1:5001>。GitHub OAuth 回调应配置为 `http://localhost:5172/auth/authorize/github`，并同步登记到对应的 GitHub OAuth App。各终端按 `Ctrl+C` 停止。Celery 使用 Windows 的 `solo` 模式，修改任务代码后需要重启 worker。

如果此前通过后台启动方式运行服务，并将启动进程 PID 记录在 `api/tmp/dev/`，可以使用下列命令停止这些进程：

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\stop-dev.ps1
```

此停止脚本仅处理 PID 文件中记录且匹配启动脚本的后台进程。`dev.ps1` 不会自动创建 PID 文件，交互式启动的服务仍使用 `Ctrl+C` 停止。

若只开发前端，也可以把 `ui/.env.development.local` 中的 API 地址改成 `http://192.168.10.19:5001`，此时仅启动 UI 即可。修改环境配置后需重启服务。

模型调用、对象存储和 OAuth 仍依赖对应的有效凭据与网络；能启动服务并不代表这些外部服务均可用。

新版本的接口迁移、配置项及已知限制请参阅项目根目录 README 的“兼容性审计与更新（2026-11-30）”。
