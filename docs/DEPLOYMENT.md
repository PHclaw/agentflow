# 部署指南

> 返回 [README](../README.md) · 相关：[配置说明](CONFIGURATION.md) · [常见问题](FAQ.md)

两种方式：**Docker Compose（推荐）** 和 **裸机直跑**。先读「部署前必须改的配置」。

> 本文的命令都在 Docker Desktop 29.x / Compose v5 上实际跑通过：两个镜像构建成功、
> 容器起来后走过一遍完整用户流程（注册 → 收码 → 登录 → 技能广场 → 导入大技能包），
> 并验证过**容器彻底重建后数据仍在**。

---

## 0. 部署前必须改的配置

```bash
cp .env.example .env
```

⚠️ **文件必须放在项目根目录**，不是 `backend/.env`。两个原因：

- `docker compose` 只从项目根目录读 `.env`（用于 `${VAR}` 插值和 `env_file`）；
- 放错位置的话容器拿不到任何配置，`JWT_SECRET_KEY` 会退回内置的
  `change-me-in-production` —— 而**它不会报错**，看起来一切正常，实际上
  任何人都能伪造登录态。

至少改掉这几项：

| 项 | 为什么必须改 |
|:--|:--|
| `JWT_SECRET_KEY` | 默认值是公开的，不改＝任何人可伪造登录态。用 `python -c "import secrets;print(secrets.token_urlsafe(48))"` 生成 |
| `ADMIN_EMAILS` | 谁是管理员。留空则**没有人**能进管理后台 |
| `MAIL_*` | 不配则注册验证码发不出去（`REQUIRE_EMAIL_CODE=true` 时流程走不通） |
| `CORS_ORIGINS` | 换成你的实际域名。Docker 部署下前端 nginx 同源反代，通常可以不管 |
| `PUBLIC_BASE_URL` | 对外域名（协议 + 域名，不带路径）。邮件里的品牌标识只能靠绝对地址引用 |

**不要把 `.env` 提交进版本库**，也不要放进镜像 —— 根目录的 `.dockerignore` 已经把
`.env` / `*.key` / `*.db` 全部排除，但真正的责任在部署者。

**不要把 `DATABASE_URL` 留成空值**：空串会被当成一个真的连接串，SQLAlchemy 直接抛
`Could not parse SQLAlchemy URL` 让进程起不来。不需要改就把整行注释掉。

### Stripe 支付（可选）

不接支付可以整段跳过，计费模块未配置时不启用。需要时填这三组：

```env
STRIPE_SECRET_KEY=sk_live_...
STRIPE_WEBHOOK_SECRET=whsec_...
STRIPE_PRICE_PRO=price_xxx
STRIPE_PRICE_TEAM=price_yyy
```

Webhook 地址指向 `https://<你的域名>/api/v1/billing/webhook`，并确保反向代理把
该路径原样透传（不要缓存、不要改写 body）。

---

## 1. Docker Compose（推荐）

前置：Docker + Docker Compose v2。

```bash
# 1) 进项目根目录
cd agentflow

# 2) 准备环境变量（放根目录！）
cp .env.example .env
vi .env

# 3) 构建 + 启动（首次 5~15 分钟，主要是装 Python 依赖）
docker compose up -d --build

# 4) 看启动过程（迁移会自动执行，见下）
docker compose logs -f backend
```

访问入口：**前端 `http://服务器IP:3000`**。后端 8001 端口只为本地调试保留，
生产建议在 compose 里把 `ports:` 那段注释掉，只经前端 nginx 访问。

### 数据库迁移是自动的，不需要手工执行

容器入口脚本会先 `alembic upgrade head`、成功后再起 uvicorn，日志长这样：

```
[entrypoint] 数据库迁移完成，启动：uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers ...
Using SQLite database: /data/agentflow.db
Database initialized: File-based (persistent) -> /data/agentflow.db
Templates seeded
LLM config loaded: alias=.env source=env
Uvicorn running on http://0.0.0.0:8000
```

顺序不能反：应用启动时的 `init_db()` 用的是 `create_all`，它**只新建缺失的表、
不改已有表的列，而且不写 `alembic_version`**。新库若先被 `create_all` 建出来，
版本基线就是空的，之后 `alembic upgrade` 会因为「表已存在」失败，升级链再也接不上。

### 涉及哪些服务

| 服务 | 端口 | 说明 |
|:--|:--|:--|
| `frontend` | 3000 | nginx 托管静态产物，`/api` `/static` `/ws` 反代到后端 |
| `backend` | 8001→8000 | FastAPI（含迁移入口脚本） |
| `postgres` | 可选 | 只有 `--profile postgres` 才启动，见下 |
| `redis` | 可选 | 只有 `--profile redis` 才启动 |

没有 `celery-worker`：`app/celery_app.py` 在全项目里没有任何地方引用
（`.delay(` / `apply_async` / `shared_task` 都是 0 命中），原编排里的 worker 只是空转。

### 数据持久化

| 宿主目录 | 容器内 | 内容 |
|:--|:--|:--|
| `./data` | `/data` | **SQLite 数据库**（用户、Agent、对话、知识库记录） |
| `./skills` | `/repo/skills` | 技能（管理员在后台增删会直接写这里） |
| `./uploads` | `/repo/uploads` | 知识库原始文件、PiAgent 工作区 |
| `./static` | `/repo/static` | 头像、技能产物（Excel/PDF/PPT 下载） |
| `./config` | `/repo/config`（只读） | 静态模型目录 `models.json` |

**备份就是打包这五个目录**（`data/` 最关键）。

⚠️ compose 里的 `DATABASE_URL` 刻意**不用** `${DATABASE_URL}` 插值，而是读
`AGENTFLOW_DOCKER_DATABASE_URL`。因为 `.env` 是本地开发和 Docker 共用的一份，
而本地那份通常写着相对路径（`sqlite+aiosqlite:///./agentflow.db`）—— 插值会把
它原样带进容器，数据库落进容器可写层，接口全正常，直到 `docker compose down`
之后所有数据一起消失。

### 改了代码之后

```bash
docker compose up -d --build          # 有新迁移会自动执行，不用手工跑
docker compose logs --tail=50 backend
```

### 用 PostgreSQL（可选，未验证）

```bash
# 1) 放开 backend/requirements-docker.txt 末尾的 asyncpg / pgvector 注释
# 2) 在 .env 里加：
#    AGENTFLOW_DOCKER_DATABASE_URL=postgresql+asyncpg://agentflow:改密码@postgres:5432/agentflow
#    POSTGRES_PASSWORD=改密码
# 3) 启动时带上 profile
docker compose --profile postgres up -d --build
```

这条路径**没有经过验证**（默认的 SQLite 组合才是跑通的）。Redis 同理：
`docker compose --profile redis up -d`，并在 `.env` 里设
`AGENTFLOW_DOCKER_REDIS_URL=redis://redis:6379/0`。
单实例部署可以完全不启 Redis —— 验证码会退回进程内存，功能正常（启动日志会
显式警告，属于预期）。

### 构建时网络不通

Docker Hub 与 PyPI / npm 在国内都可能有连不上的情况，三个参数都可以覆盖。

`docker compose build` 的 `--build-arg` 会同时作用于两个镜像（求之不得：两者
都需要 `BASE_REGISTRY`）：

```bash
docker compose build --build-arg BASE_REGISTRY=docker.m.daocloud.io
docker compose up -d
```

pip 源和 npm 源是两个镜像各自用的参数，分别构建时才能分别指定：

```bash
docker build \
  --build-arg BASE_REGISTRY=docker.m.daocloud.io \
  --build-arg PIP_INDEX_URL=https://pypi.tuna.tsinghua.edu.cn/simple \
  -f backend/Dockerfile -t agentflow-backend:2.0.2 .

docker build \
  --build-arg BASE_REGISTRY=docker.m.daocloud.io \
  --build-arg NPM_REGISTRY=https://registry.npmmirror.com \
  -t agentflow-frontend:2.0.2 ./frontend
```

---

## 2. 域名与 HTTPS

先回答「要不要备案」：**看服务器地域，不看项目本身**。下面示例统一用
`demo.example.com`。

| 部署位置 | 中国大陆 ICP 备案 | 可用 HTTPS |
|:--|:--:|:--|
| 中国大陆服务器 + 自有域名 | 需要 | 备案通过后再启用域名访问 |
| 香港 / 海外服务器 + 自有域名 | 不需要中国大陆 ICP | Cloudflare 免费证书或 Let's Encrypt |
| 仅 IP 临时 Demo | 不涉及 | 只能 HTTP，或不受浏览器信任的自签名证书 |

> ICP 规则以接入商和当地管局要求为准；这里只给部署路径，不构成法律意见。

### 中国大陆服务器 + 域名

域名要解析到中国大陆服务器并对外提供 Web 服务时，先完成 ICP 备案：

1. 在阿里云 / 腾讯云 / 华为云的「ICP 备案」入口提交。
2. 准备备案主体资料：企业营业执照 + 法人身份，或个人身份证；再备域名证书、
   服务器实例与负责人核验（人脸核验、短信核验）。
3. 管局审核通常约 **1–3 周**，不同地区会有差异；备案期间继续用 IP 访问。
4. 换云厂商或新增接入时还要办「接入备案」，不是一次备案永久通用。

备案通过后，用云厂商的负载均衡 / CDN 终止 TLS，证书绑定
`demo.example.com`，回源到本机 `127.0.0.1:3000`。

### 香港 / 海外服务器 + 域名

无需中国大陆 ICP 备案（仍需遵守服务器所在地法规）。Cloudflare 免费套餐最省事：

1. **DNS**：加一条 `A` 记录，`demo.example.com` → 服务器公网 IP，代理状态开
   （橙色云）。
2. **SSL/TLS → Overview**：加密模式选 **Full (strict)**。
3. **SSL/TLS → Origin Server**：创建 Origin Certificate，域名填
   `demo.example.com`，把生成的 PEM / key 装到服务器（见下方 nginx 示例）。
4. **SSL/TLS → Edge Certificates**：Cloudflare 自动签发边缘证书；开启
   **Always Use HTTPS**。

只想临时演示也可先用 **Flexible**，Cloudflare 到源站走 HTTP，不用装源站证书；
但链路未加密，不要用于登录和生产数据。

### nginx 反代要不要改

Docker 推荐路径里**不用改** `frontend/nginx.conf`：容器里的 nginx 已经监听 3000，
并把 `/api`、`/static`、`/ws` 反代到后端。让外层 nginx / Cloudflare 在 443 终止
TLS，再把请求转到 `127.0.0.1:3000` 即可；后端 8001 端口保持不对外开放。

在服务器上装一层 nginx 终止 TLS 的最小示例：

```nginx
server {
    listen 80;
    server_name demo.example.com;
    return 301 https://$host$request_uri;
}

server {
    listen 443 ssl;
    server_name demo.example.com;

    ssl_certificate     /etc/ssl/cloudflare/demo.example.com.pem;
    ssl_certificate_key /etc/ssl/cloudflare/demo.example.com.key;

    client_max_body_size 300m;
    client_body_timeout 300s;

    location / {
        proxy_pass http://127.0.0.1:3000;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_buffering off;
        proxy_cache off;
        proxy_read_timeout 3600s;
        proxy_send_timeout 3600s;
    }
}
```

`proxy_buffering off` 保证 SSE 逐字输出；WebSocket 升级头必须透传；
`client_max_body_size` 不能小于内部 nginx 的 `300m`。

### `.env` 怎么填

```env
# 完整 origin：scheme + host（+ port），逗号分隔，不要写路径或结尾斜杠
CORS_ORIGINS=https://demo.example.com
PUBLIC_BASE_URL=https://demo.example.com
```

- `PUBLIC_BASE_URL` 填对外 HTTPS 域名，邮件中的品牌图片靠它拼绝对地址。
- Docker 部署下前端与 API 同源，`CORS_ORIGINS` 一般保留默认值即可；只有前端
  在另一个域名、或移动端 WebView 跨域访问时才需要显式设置。一旦设置就会
  **覆盖**默认值，必须把所有实际使用的 origin 都列上，否则登录会静默失败。
- **不要把 `.env`、`*.key`、证书私钥或密钥提交进仓库**；生产 `.env` 权限设
  `600`，证书单独放在 Web 服务可读、版本库之外。

### 仅 IP 临时 Demo

`http://159.75.21.251:3000` 这类裸 IP 可以直接试用，但：没有 HTTPS（浏览器和
微信等客户端会提示不安全）、信任度低、部分平台会拦截 HTTP 或混合内容，且无法
绑定可信证书。仅用于内部演示，正式对外请按上面的路径配域名和 HTTPS。

---

## 3. 裸机直跑（不用 Docker）

前置：Python 3.13（与 `requirements-docker.txt` 对齐）、Node 20+、
（可选）PostgreSQL + pgvector、Redis。

```bash
# ---- 后端 ----
cd backend
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements-docker.txt

cp ../.env.example .env && vi .env   # 裸机跑时 .env 放在 backend/ 下

alembic upgrade head                 # 建表 / 升级
uvicorn app.main:app --host 0.0.0.0 --port 8001 --workers 2

# ---- 前端 ----
cd ../frontend
npm ci
npm run build                        # 产物在 dist/
# 用 nginx 托管 dist/，并把 /api /static /ws 反代到 8001 —— 参考 frontend/nginx.conf
```

**裸机部署的两个坑**：

1. `AGENTFLOW_REPO_ROOT` 必须指向包含 `skills/`、`config/`、`static/` 的那一层
   （默认按 `backend/` 的上级推导）。目录结构变了就要在 `.env` 里显式设置，
   否则技能广场一个技能都加载不到。
2. **多 worker 下不要用 SQLite**。`--workers 2` 配 SQLite 会锁库；要么用
   PostgreSQL，要么把 worker 数降到 1。

---

## 4. 部署后自检

```bash
# 前端能拿到页面
curl -sI http://localhost:3000 | head -1

# 后端活着（经 nginx 反代）
curl -s http://localhost:3000/api/v1/billing/plans | head -c 200

# 未鉴权接口应当被拒（401 而不是 404/502 —— 后者说明反代没配通）
curl -s -o /dev/null -w "%{http_code}\n" http://localhost:3000/api/v1/skills/plaza

# 数据库落在哪（必须是 /data/agentflow.db，不是 /app/…）
docker compose logs backend | grep "Using SQLite database"
```

再走一遍**真实用户流程**：注册 → 收验证码邮件 → 登录 → 建 Agent → 发消息。

`MAIL_ENABLED=false` 时不会真发信，验证码打印在后端日志里：

```bash
docker compose logs backend | grep -A3 "MAIL_ENABLED=false"
```

---

## 5. 常见问题

**构建时 `failed to resolve source metadata for docker.io/library/...`**
Docker Hub 连不上。用 `--build-arg BASE_REGISTRY=docker.m.daocloud.io`，或在
Docker Desktop 的 `daemon.json` 里配 `registry-mirrors`。

**前端页面白屏、控制台一堆 404**
`frontend/dist` 没构建出来（构建阶段 `tsc` 失败会直接中断 build），或 nginx 的
`try_files` 没生效。确认镜像里 `/usr/share/nginx/html/index.html` 存在。

**后端容器反复重启，日志写着 `error parsing value for field "XXX"`**
`.env` 里某个键的值类型不对。典型是 `CORS_ORIGINS` 这类列表字段 —— 逗号分隔和
JSON 数组两种写法都支持，但空值不行。

**注册时报 500**
看 `docker compose logs backend`。首次部署忘了迁移已经不可能（入口脚本会自动跑），
更可能是数据库目录不可写：`./data` 的属主/权限不对。

**邮件发不出去**
`MAIL_USE_SSL=true` 配 465；587/25 要改成 `false`（STARTTLS）。
QQ 邮箱 / 163 需要的是**授权码**而不是登录密码。

**管理后台入口看不到**
`ADMIN_EMAILS` 里要有当前登录账号的邮箱，且需要**重新登录**一次才会被授予角色。

**注册/发验证码报 422，说邮箱是「保留域名」**
`ADMIN_EMAILS` 与注册用的邮箱必须落在**真实存在的公共域名**上。
`admin@xxx.local`、`xxx.test`、`xxx.invalid` 这类保留 TLD 会被 email-validator
直接拒掉（422，提示 "special-use or reserved name"）—— 内网自测时很容易顺手
写成 `.local`，然后卡在「为什么注册不了」。

**上传大文件报 413**
nginx 的 `client_max_body_size` 太小。`frontend/nginx.conf` 里现在是 `300m`
（对应后端技能包上限 256MB），反代层如果还叠了云负载均衡，那边也要一起放开。

---

## 6. 安全清单（上生产前）

- [ ] `JWT_SECRET_KEY` 已换成随机值
- [ ] `DEBUG=false`（否则接口会把内部异常原文返回给调用方）
- [ ] `REQUIRE_EMAIL_CODE=true`
- [ ] 后端 8001 端口**不对公网开放**（compose 里默认映射了，生产请注释掉）
- [ ] PostgreSQL / Redis 不对公网开放（compose 默认就不映射它们的端口）
- [ ] `CORS_ORIGINS` 只含自己的域名
- [ ] 反向代理层（nginx / 云负载均衡）配了 HTTPS
- [ ] `.env` 权限收到 `600`
- [ ] 确认 `./data` 在备份计划里 —— 丢了它等于丢了所有用户和 Agent

---

## 6. 域名、HTTPS 与备案

**结论先说**：是否需要备案取决于**服务器地域**，不是取决于 AgentFlow 本身。

| 部署方式 | 是否需要 ICP 备案 | 适合场景 | 说明 |
|:--|:--|:--|:--|
| 中国大陆服务器 + 域名 | **需要** | 正式国内站点 | 未备案域名通常无法绑定 80/443，云厂商会拦截 |
| 香港/海外服务器 + 域名 | 不需要 | 快速上线 Demo / 海外用户 | 配 Cloudflare DNS + 免费证书即可 HTTPS |
| 仅 IP 临时 Demo | 不需要 | 内测、临时演示 | 不能正常使用可信 HTTPS，链接分享也受限 |

### 6.1 中国大陆服务器：需要 ICP 备案

如果服务器在中国大陆，并且要让用户通过域名访问，需要先完成 ICP 备案：

1. 准备域名（`.com` / `.cn` 等）和服务器，两者通常在同一家云厂商备案最省事。
2. 在云厂商备案控制台提交主体信息：
   - 个人备案：个人身份信息
   - 企业备案：营业执照、法人信息、网站负责人信息
3. 网站名称不要带敏感词；项目描述写清楚用途即可。
4. 备案审核一般 **10–20 个工作日**，不同厂商与地区会有差异。
5. 备案通过后，再把域名解析到服务器 IP，并配置证书。
6. **不要**在备案完成前把未备案域名绑到 80/443；阿里云、腾讯云等都会拦截。

> 如果产品包含注册、团队协作或收费功能，长期使用建议用企业主体备案，避免个人备案的用途限制。

### 6.2 香港/海外服务器：不需要 ICP 备案

如果服务器在香港或海外，域名可以直接使用，不需要中国大陆 ICP 备案。推荐 Cloudflare：

```text
域名注册商 → 修改 NS 到 Cloudflare → 添加 A / AAAA / CNAME 记录 → 开启 SSL
```

两种常见方式：

**方式 A：普通 VPS + Cloudflare DNS**

```text
类型  名称      值
A     demo      <服务器公网 IP>
```

- Cloudflare SSL/TLS 模式建议用 `Full` 或 `Full (Strict)`。
- 用 `Full (Strict)` 时，源站也要准备有效证书（可用 Certbot 申请 Let's Encrypt）。
- 服务器安全组只开放必要端口；后端 8001 不建议对公网开放。

**方式 B：Cloudflare Tunnel（不暴露源站 IP）**

适合没有固定公网 IP、或不想开放入站端口的场景：

```bash
cloudflared tunnel create agentflow
cloudflared tunnel route dns agentflow demo.example.com
cloudflared tunnel run agentflow
```

这样域名走 Cloudflare 隧道到本机服务，源站不需要暴露公网端口。

### 6.3 仅 IP 临时 Demo

现在 README 里的 `http://159.75.21.251:3000` 属于临时 Demo：

- 不需要备案。
- 可以用，但**没有可信 HTTPS**（浏览器地址栏会显示不安全）。
- 微信、小红书、B站等平台可能拦截裸 IP 链接。
- 只适合开发验证和临时体验，不适合作为长期宣传入口。

### 6.4 域名相关环境变量

统一用 `demo.example.com` 作为示例。配置好域名和 HTTPS 后，在根目录 `.env` 中改：

```env
PUBLIC_BASE_URL=https://demo.example.com
CORS_ORIGINS=https://demo.example.com
```

说明：

- `PUBLIC_BASE_URL`：邮件里的 Logo、链接和绝对地址都靠它生成，必须带 `https://`。
- `CORS_ORIGINS`：浏览器允许访问的来源；域名、协议、端口都要一致。
- 如果前端和后端分属不同域名，把两个域名都写进 `CORS_ORIGINS`，逗号分隔。
- `frontend/nginx.conf` 已经把 `/api`、`/static`、`/ws` 反代到后端；同一域名下不需要改 nginx。
- 不要把 `.env` 提交进 Git；密钥只放在服务器上，权限建议 `600`。

### 6.5 部署后验证

```bash
curl -sI https://demo.example.com | head -1
curl -s https://demo.example.com/api/v1/billing/plans | head -c 200
```

确认：

```text
浏览器地址栏是 HTTPS 且证书有效
前端页面能打开
/api /static /ws 都走同一域名
邮件里的链接指向 https://demo.example.com
管理后台入口可用
```
