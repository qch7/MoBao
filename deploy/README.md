# 墨宝服务器部署（Docker Compose）

一台 Linux 服务器上用 Docker Compose 跑起完整链路：对话、上传解析、知识库、PPT / Word / 小游戏生成、预览与下载。

```
浏览器 ──HTTPS──▶ web (Nginx：前端静态文件 + 反向代理)
                    ├─ /api/、/outputs/ ──▶ api (FastAPI，单进程)
                    └─ /storage/avatars/ ──▶ minio（仅头像桶只读）
                  worker (生成任务：PPT Agent + Node 沙箱 + LibreOffice)
                  postgres (pgvector) · redis · minio
```

| 服务 | 说明 |
|---|---|
| `web` | Nginx：托管前端，反代后端；已配置 60 MB 上传、SSE 不缓冲、长超时、安全响应头 |
| `api` | 后端 API，启动时自动建表、执行迁移、加密历史明文 API Key |
| `worker` | 生成任务执行器，与 API 共用镜像；同时处理 `GENERATION_WORKER_CONCURRENCY` 个任务 |
| `postgres` | `pgvector/pgvector:pg17` |
| `redis` | 记忆缓存，带密码 |
| `minio` | 对象存储。官方已不发布 MinIO 镜像，这里从官方源码最后一个发布版编译；可换成已有存储 |

后端镜像已包含 Node.js 26（PPT 引擎沙箱需要 ≥ 25）、pptxgenjs 运行时、LibreOffice、中文字体（“微软雅黑”映射到思源黑体）与 ffmpeg；教材视觉检索所需的 PyTorch 默认不装（`INSTALL_TEXTBOOK_SEARCH=true` 开启）。

## 服务器要求

- Linux x86_64，Docker 24+ 与 Docker Compose v2
- 建议 4 核 8 GB 内存（最低 2 核 4 GB，此时把 `GENERATION_WORKER_CONCURRENCY` 设为 1），磁盘 40 GB 以上
- 能访问所用大模型的 API 地址；国内服务器构建镜像时建议开启 `.env` 末尾的镜像源

## 首次部署

```bash
git clone https://github.com/qch7/MoBao.git mo-bao
cd mo-bao/deploy
sh init-env.sh            # 生成 .env 并填入全部随机密钥
vi .env                   # 至少填写 LLM_API_KEY；按需配置 Embedding、搜索、入口端口
docker compose up -d --build
docker compose ps         # 全部为 running / healthy
```

首次构建需要 10–20 分钟（LibreOffice、编译 MinIO）。完成后：

```bash
curl -s http://127.0.0.1/api/health | python3 -m json.tool   # 各组件状态
docker compose logs api | grep -E "安全配置提醒|PPT 引擎"      # 确认没有安全提醒，agent 引擎可用
```

浏览器打开服务器地址，用 `admin` 和 `.env` 中的 `ADMIN_PASSWORD` 登录，在「知识库」上传系统资料，在「个人中心 → 模型配置」确认模型可用。

**请把 `deploy/.env` 备份到安全的地方**：里面的 `DATA_ENCRYPTION_KEY` 丢失后，用户保存的 API Key 无法解密；`JWT_SECRET_KEY` 变化会让所有人重新登录。

## HTTPS

语音输入、麦克风等浏览器能力只在 HTTPS 下可用，对公网开放必须启用。二选一：

**方式一：本容器终止 HTTPS**

```bash
# 例：certbot 申请证书（需先停掉占用 80 端口的服务）
docker compose stop web
sudo certbot certonly --standalone -d your.domain.com
mkdir -p certs
sudo cp /etc/letsencrypt/live/your.domain.com/fullchain.pem certs/
sudo cp /etc/letsencrypt/live/your.domain.com/privkey.pem certs/
sudo chmod 644 certs/*.pem
# .env 中设置 NGINX_CONF=https，然后
docker compose up -d web
```

证书续期后重新复制并执行 `docker compose restart web`。

**方式二：宿主机已有 Nginx / Caddy / 云负载均衡**

`.env` 中保持 `NGINX_CONF=http`，并把端口改成只监听本机，例如 `HTTP_PORT=127.0.0.1:8080`、`HTTPS_PORT=127.0.0.1:8443`（否则会与外层代理争用 80 / 443），由外层代理转发到 `127.0.0.1:8080`。
然后编辑 `nginx/snippets/real-ip.conf`，取消注释并填入外层代理的来源地址，否则登录限流会把所有用户当成同一个 IP。外层代理同样需要：上传体积 ≥ 60 MB、`/api/` 关闭缓冲（SSE）、读取超时 ≥ 3600 秒。

## 使用已有的 MinIO / S3 兼容存储

`.env` 中清空 `COMPOSE_PROFILES`，并设置：

```env
COMPOSE_PROFILES=
MINIO_ENDPOINT=minio.example.com:9000
MINIO_SECURE=true
MINIO_ROOT_USER=访问密钥
MINIO_ROOT_PASSWORD=秘密密钥
MINIO_PUBLIC_BASE_URL=https://minio.example.com   # 浏览器访问头像的地址
```

后端会自动创建 `avatars`（公开只读）、`uploads`、`knowledge` 三个桶。

## 日常运维

```bash
docker compose logs -f api worker            # 查看日志（容器日志已限制大小并轮转）
docker compose restart worker                # 重启生成 Worker，执行中的任务会自动回收并继续
git pull && docker compose up -d --build     # 升级
```

**备份**（建议每天定时执行，并拷贝到其他机器）：

```bash
mkdir -p backups
docker compose exec -T postgres pg_dump -U mobao -Fc edu_agent > backups/db-$(date +%F).dump
for v in minio-data backend-data; do
  docker run --rm -v mobao_${v}:/data -v "$PWD/backups":/backup alpine \
    tar czf /backup/${v}-$(date +%F).tar.gz -C /data .
done
cp .env backups/env-$(date +%F)
```

`backend-data` 中是生成的课件文件，`minio-data` 中是上传资料、知识库文档和头像。

**恢复数据库**：

```bash
docker compose exec -T postgres pg_restore -U mobao -d edu_agent --clean --if-exists < backups/db-YYYY-MM-DD.dump
```

## 开放使用前的检查清单

- [ ] `.env` 已备份；`docker compose logs api` 中没有“安全配置提醒”
- [ ] 已启用 HTTPS，`ENABLE_API_DOCS=false`
- [ ] 是否开放注册（`ALLOW_REGISTRATION`）与每日生成次数（`GENERATION_DAILY_LIMIT_PER_USER`）、对话条数（`CHAT_DAILY_LIMIT_PER_USER`）符合预期；未配置自己 Key 的用户会使用服务器的 `LLM_API_KEY`，请在模型服务商处设置用量上限
- [ ] 云服务器安全组只开放 80 / 443；数据库、Redis、MinIO 不对外（compose 默认未映射这些端口，MinIO 控制台只绑定 127.0.0.1:9001）
- [ ] 用两个普通账号走一遍：注册 → 上传 PDF → 对话至教学意图完整 → 生成 PPT 与 Word → 预览 → 下载；并确认 A 账号看不到 B 的会话与文件

## 安全边界说明

- 生成 Worker 会执行模型编写的 pptxgenjs 脚本。脚本运行在 Node.js 权限模型中（只能读写本次工作目录、禁止子进程与网络），容器以非 root 运行、去掉全部 capability、限制内存与进程数。Node 官方说明权限模型不能抵御刻意构造的恶意代码，因此不要在同一台机器上存放与本服务无关的敏感数据。
- Worker 需要访问模型 API，所以没有禁止出站网络。如需进一步收紧，可在宿主机防火墙中只放行模型服务商的地址。
- 登录与注册限流计数保存在 API 进程内存中；本部署只运行一个 API 进程。如需多实例，请在网关层再做限流。

## 常见问题

| 现象 | 处理 |
|---|---|
| 构建很慢或下载失败 | 开启 `.env` 末尾的国内镜像源后重新 `docker compose build` |
| 启动日志显示 PPT 引擎 agent 不可用 | 查看原因；通常是模型未配置。引擎不可用时自动回退到模板 PPT |
| PPT 预览中文显示为方块 | 确认使用的是本镜像（已装思源字体），自定义字体需另行安装到镜像中 |
| 上传大文件返回 413 | 外层代理的上传体积限制过小（本容器已设 60 MB） |
| 对话回复卡住、最后一次性出现 | 外层代理对 `/api/` 开启了缓冲，需要关闭 |
| 头像不显示 | 使用外部存储时检查 `MINIO_PUBLIC_BASE_URL` 是否能被浏览器访问 |
