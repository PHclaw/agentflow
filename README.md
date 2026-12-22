<div align="center">

<!-- 用 GIF 而非 SVG：GitHub 会净化 SVG 并剥离脚本与动画，GIF 无条件播放。演示素材位于 assets/ -->
<img src="assets/banner.gif" alt="AgentFlow — 零代码 AI Agent 平台" width="100%">

<br>

<p align="center">▶ <a href="https://github.com/PHclaw/agentflow/releases/download/assets-2026-12-18/agentflow-group-promo.mp4">观看 20 秒宣传片</a>（GitHub Release，2.0 MB）· <a href="https://github.com/PHclaw/agentflow/releases/download/assets-2026-12-16/agentflow-promo-720p.mp4">完整版录屏（旧版）</a></p>

[![Stars](https://img.shields.io/github/stars/PHclaw/agentflow?style=flat-square&logo=github&label=Stars&color=6366F1)](https://github.com/PHclaw/agentflow/stargazers)
[![Forks](https://img.shields.io/github/forks/PHclaw/agentflow?style=flat-square&label=Forks&color=00D9C0)](https://github.com/PHclaw/agentflow/forks)
[![Issues](https://img.shields.io/github/issues/PHclaw/agentflow?style=flat-square&label=Issues&color=F59E0B)](https://github.com/PHclaw/agentflow/issues)
[![License](https://img.shields.io/badge/License-Apache--2.0-blue?style=flat-square)](LICENSE)
[![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen?style=flat-square)](https://github.com/PHclaw/agentflow/pulls)

[![CI](https://img.shields.io/github/actions/workflow/status/PHclaw/agentflow/ci.yml?style=flat-square&label=CI)](.github/workflows/ci.yml)
[![Python](https://img.shields.io/badge/Python-3.11+-3776AB?style=flat-square&logo=python&logoColor=white)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.109-009688?style=flat-square&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![React](https://img.shields.io/badge/React-18-61DAFB?style=flat-square&logo=react&logoColor=white)](https://react.dev)
[![TypeScript](https://img.shields.io/badge/TypeScript-5.3-3178C6?style=flat-square&logo=typescript&logoColor=white)](https://typescriptlang.org)
[![Docker](https://img.shields.io/badge/Docker-compose-2496ED?style=flat-square&logo=docker&logoColor=white)](docker-compose.yml)

**拖拽式构建 AI Agent 工作流 · 无需一行代码 · 5 分钟上线**

开源零代码 AI Agent 平台：拖拽式工作流编辑器 + 多模型热切换 + 知识库 RAG + Skill 广场 + 一键部署。<br>
默认用 SQLite 起，单机就能跑；数据全部落在你自己的机器上。

<br>

<a href="http://159.75.21.251:3000/"><img src="https://img.shields.io/badge/%F0%9F%9A%80_%E5%9C%A8%E7%BA%BF%E4%BD%93%E9%AA%8C-159.75.21.251%3A3000-6366F1?style=for-the-badge&labelColor=4338CA" alt="在线体验 · 打开即用"></a>

<br>

<sub>无需安装 · 浏览器打开即可试用 · 注册即可创建自己的 Agent</sub>

> 当前 Demo 是裸 IP 临时环境（HTTP，无 HTTPS）；正式部署的域名、备案与 HTTPS 配置见 [部署指南](docs/DEPLOYMENT.md#2-域名与-https)。

<br>

<sub>当前为临时 IP Demo（HTTP）；正式域名与 HTTPS 配置见 [部署指南](docs/DEPLOYMENT.md)。</sub>

<br>

[功能演示](#-功能演示) · [快速开始](#-快速开始) · [核心特性](#-核心特性) · [内置技能](#-内置技能) · [文档](#-文档) · [常见问题](docs/FAQ.md)

[📖 文档站](https://phclaw.github.io/agentflow/) · [Wiki 入门](https://github.com/PHclaw/agentflow/wiki) · [💬 Discussions](https://github.com/PHclaw/agentflow/discussions)

[English](README.en.md) · [中文](README.md)

</div>

---

## 📖 目录

- [为什么选择 AgentFlow](#-为什么选择-agentflow)　·　[功能演示](#-功能演示)
- [界面一览](#️-界面一览)　·　[智能体群聊](#-智能体群聊多-agent-协作)
- [核心特性](#-核心特性)　·　[内置技能](#-内置技能)
- [快速开始](#-快速开始)　·　[关键配置](#️-关键配置)
- [技术架构](#️-技术架构)　·　[项目结构](#-项目结构)
- [与 Dify / Coze 的差异](#️-与-dify--coze-的差异)
- [路线图](#️-路线图)　·　[贡献](#-贡献)
- [免责声明](#️-免责声明)　·　[许可证](#-许可证)　·　[支持与联系](#-支持与联系)

---

## 🎯 为什么选择 AgentFlow

| 能力 | 解决什么 | 去看演示 |
|:--|:--|:--|
| 💬 **多 Agent 群聊** | 一个任务自动路由给最合适的成员，接力协作、冲突汇总，像真人同事一样补位 | [群聊接力](#-功能演示) |
| 🛠️ **工作模式** | PiAgent 真实读写工作区，交付 PPT / Excel / 图片等可下载附件，不是「假装生成」 | [一句话出 PPT](#-功能演示) |
| 📚 **知识库 RAG** | 上传即分块入库，提问按相关度召回，命中片段在界面直接标出 | [知识库检索](#️-界面一览) |
| 🐳 **私有化部署** | SQLite 单机就能跑，`docker compose` 一条命令；数据全部留在自己机器上 | [快速开始](#-快速开始) |

---

## 📽️ 功能演示

> 全部是真实录屏（headless 浏览器自动采集，未剪辑）。完整视频在 `assets/videos/`。

<h3 align="center">① 全流程走一遍</h3>

落地页 → 登录 → 模板广场选模板 → 建 Agent → 对话 → Skill 实战，一条片子看完产品能做什么。

<img src="assets/gifs/demo-product-tour.gif" alt="产品全流程" width="900">

<p align="center"><a href="assets/videos/demo-product-tour.mp4">▶ 完整录屏</a></p>

<table>
<tr>
<td width="50%" valign="top">

<h3 align="center">② 多 Agent 群聊接力</h3>

<p align="center"><img src="assets/gifs/preview-group-chat.gif" alt="智能体群聊接力预览" width="100%"></p>

<p align="center">一个任务，多个 Agent 接力；下一位看到整条链路，不是断章取义。</p>

<p align="center">
  <a href="assets/videos/demo-group-chat.mp4">▶ 功能演示</a> &nbsp;·&nbsp;
  <a href="assets/videos/demo-group-chat-tour.mp4">▶ 完整介绍</a>
</p>

</td>
<td width="50%" valign="top">

<h3 align="center">③ 一句话生成 PPT</h3>

<p align="center"><img src="assets/gifs/preview-ppt.gif" alt="对话生成 PPT 预览" width="100%"></p>

<p align="center">工作模式真实读写工作区，把 PPT / 图片作为可下载附件交回来。</p>

<p align="center">
  <a href="assets/videos/demo-ppt-generation.mp4">▶ 完整对话过程</a> &nbsp;·&nbsp;
  <a href="assets/videos/demo-ppt-result-preview.mp4">▶ 结果逐页预览</a>
</p>

</td>
</tr>
</table>

### 30 秒跑起来

```bash
git clone https://github.com/PHclaw/agentflow.git
cd agentflow
cp .env.example .env      # 至少填 JWT_SECRET_KEY
docker compose up -d --build
```

打开 `http://localhost:3000` 注册即可；进「设置 → 模型配置」填一个 OpenAI 兼容端点就能对话。详见 [快速开始](#-快速开始) 与 [部署指南](docs/DEPLOYMENT.md)。

<details>
<summary><b>展开看更多演示</b>：拖拽搭工作流 · 贴表出图 · 知识库检索 · 工具调用（4 段）</summary>

<h3 align="center">④ 拖拽搭建工作流</h3>

左侧节点面板点选即入画布，右侧实时编辑参数，保存后立即生效——全程不写代码。

<img src="assets/gifs/demo-workflow-canvas.gif" alt="拖拽搭建工作流" width="900">

<p align="center">
  <a href="assets/videos/demo-workflow-canvas.mp4">▶ 完整录屏</a> &nbsp;·&nbsp;
  <a href="assets/videos/demo-workflow-build.mp4">▶ 节点连线</a>
</p>

<h3 align="center">⑤ Skill 广场：贴一张表就出图</h3>

不用整理格式，带中文单位的随手记表格也能认；几十秒后图表直接显示在对话里，原始数据与脚本一并给出。

<img src="assets/gifs/demo-skill-plaza.gif" alt="Skill 广场出图" width="900">

<p align="center"><a href="assets/videos/demo-skill-plaza.mp4">▶ 完整录屏</a></p>

<h3 align="center">⑥ 知识库上传与语义检索</h3>

上传文档 → 自动分块入库 → 提问时按相关度召回，命中片段在界面直接标出。

<img src="assets/gifs/demo-knowledge-rag.gif" alt="知识库上传与检索" width="900">

<p align="center"><a href="assets/videos/demo-knowledge-rag.mp4">▶ 完整录屏</a></p>

<h3 align="center">⑦ 对话中的工具调用</h3>

Agent 执行时实时显示「正在调用工具」，同屏只保留当前这一条，回复生成完毕自动隐藏。

<img src="assets/gifs/demo-chat-tool-calls.gif" alt="对话中的工具调用" width="900">

<p align="center"><a href="assets/videos/demo-chat-tool-calls.mp4">▶ 完整录屏</a></p>

</details>

---

## 🖼️ 界面一览

<img src="assets/screens/05-workflow.png" alt="工作流编辑器">

**工作流编辑器** — 节点面板 / 拖拽画布 / 节点配置三栏布局，顶部显示节点与连接数，支持测试、撤销重做、导入导出。

<table>
<tr>
<td width="50%"><img src="assets/screens/01-landing.png" alt="落地页"><br><sub><b>落地页</b> — 无代码搭建的价值主张</sub></td>
<td width="50%"><img src="assets/screens/02-dashboard.png" alt="控制台"><br><sub><b>控制台</b> — 总 Agent 数、活跃对话、知识库、本月新增对话</sub></td>
</tr>
<tr>
<td width="50%"><img src="assets/screens/04-agent-create.png" alt="Agent 配置"><br><sub><b>Agent 配置</b> — 名称、提示词、模型，工作流与知识库分页配置</sub></td>
<td width="50%"><img src="assets/screens/06-chat.png" alt="对话页"><br><sub><b>对话页</b> — 流式回复 + 产物内联预览</sub></td>
</tr>
<tr>
<td width="50%"><img src="assets/screens/08-templates.png" alt="模板市场"><br><sub><b>模板市场</b> — 按分类挑，一键套用成 Agent</sub></td>
<td width="50%"><img src="assets/screens/09-skills.png" alt="Skill 广场"><br><sub><b>Skill 广场</b> — 技能扩展与安装入口</sub></td>
</tr>
<tr>
<td width="50%"><img src="assets/screens/10-knowledge.png" alt="知识库"><br><sub><b>知识库</b> — 上传、分块、语义检索</sub></td>
<td width="50%"><img src="assets/screens/07-conversations.png" alt="对话记录"><br><sub><b>对话记录</b> — 随时回到历史会话继续聊</sub></td>
</tr>
</table>

---

## ✨ 核心特性

- **🎨 拖拽式工作流编辑** — ReactFlow 画布，触发器 / LLM / 知识库 / 工具 / 条件分支 / 回复 六类节点自由组合，改完即生效
- **🤖 多模型热切换** — 在「设置 → 模型配置」里填端点与模型名即可，支持任意 **OpenAI 兼容**端点（含本地 Ollama），**改完不用重启**
- **📚 知识库 RAG** — 上传文档自动分块入库，向量检索召回结果带相关度；向量模型与对话模型**分开配置**
- **🧩 Skill 广场** — 内置 **28 个**技能（Excel / PPT / PDF / 学术检索 / 会议纪要 / 统计分析等），以「目录 + `SKILL.md`」形式扩展，管理员可在后台增删
- **📎 产物交付** — Agent 生成的文件回传为可下载附件；**图片类产物在对话里直接内联渲染**，不用先下载再看
- **🧰 模板市场** — 客服 / 销售 / HR / 财务等场景模板，一键套用即成为可用的 Agent
- **👤 用户体系** — JWT 认证、邮箱验证码注册、套餐额度、管理后台白名单，数据完全自托管
- **💬 智能体群聊** — 多 Agent 接力协作、自动补人、引用回复 / @ / 编辑撤回 / 表情 / 已读 / 搜索，带附件自动进工作模式读真实文件

**适合谁用**：想搭 AI 客服 / 销售助手但没有开发团队的企业；需要快速验证 Agent 场景的产品经理；想用低代码编排 LLM 工作流的开发者。

---

## 🚀 快速开始

### 环境要求

| 依赖 | 版本 | 说明 |
|:--|:--|:--|
| Python | 3.11+ | CI 基线版本；官方镜像用 3.13 |
| Node.js | 18+ | CI 基线版本；官方镜像用 20 |
| Docker | 20+ | 推荐，一条命令起全部 |

> **PostgreSQL 和 Redis 都不是必需的**。默认用 SQLite 文件，Redis 缺失时验证码自动退回进程内存——单机部署完全够用。

### 方式一：Docker（推荐）

```bash
git clone https://github.com/PHclaw/agentflow.git
cd agentflow
cp .env.example .env      # 至少填 JWT_SECRET_KEY
docker compose up -d --build
docker compose logs -f backend
```

打开 http://localhost:3000 即可。默认栈只有两个容器（backend + frontend/nginx），数据落在 `./data/agentflow.db`，`docker compose down` 不会丢。

需要 PostgreSQL + pgvector 时：

```bash
docker compose --profile postgres up -d
```

### 方式二：本地开发

```bash
# 后端
cd backend && python -m venv venv
.\venv\Scripts\Activate.ps1          # macOS / Linux: source venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8001

# 前端（另开一个终端）
cd frontend && npm install && npm run dev
```

前端 dev 跑在 http://localhost:5173 ，后端 http://localhost:8001 。

> 💡 **一键启动提示**：除了手动启动，你也可以直接使用 `scripts/dev-all.ps1` (Windows) 或 `scripts/dev-all.sh` (macOS/Linux) 脚本。它会自动检查依赖、检查端口占用，并同时拉起前后端服务。

### 方式三：SQLite 单机轻量模式

只想把后端跑起来、不想装 PostgreSQL 和 Redis：

```powershell
.\scripts\dev-backend.ps1
```

> 环境变量、模型配置等细节见 **[配置说明](docs/CONFIGURATION.md)**。

---

## ⚙️ 关键配置

完整清单见 [`.env.example`](.env.example)（每一项都写了注释）与 **[配置说明](docs/CONFIGURATION.md)**。最常改的几项：

| 变量 | 必填 | 说明 |
|:--|:--:|:--|
| `JWT_SECRET_KEY` | ✅ | 不填会退化成内置明文密钥，等于任何人可伪造 token。`openssl rand -hex 32` |
| `DATABASE_URL` | — | 留空＝SQLite；换 PostgreSQL 填 `postgresql+asyncpg://…` |
| `REDIS_URL` | — | 留空＝验证码走进程内存；多实例部署才需要 |
| `EMBEDDING_BASE_URL` | Docker 部署建议填 | 知识库向量模型。**官方镜像没装 sentence-transformers**，留空会走本地推理而失败 |
| `ADMIN_EMAILS` | — | 管理员邮箱白名单，登录即获得后台权限（只授予不回收） |
| `REQUIRE_EMAIL_CODE` | — | 生产保持 `true`；内网演示可设 `false` |
| `MAIL_ENABLED` | — | `false` 时不发信，验证码直接打印在后端日志 |
| `FREE_AGENTS` / `TEAM_AGENTS` 等 | — | 套餐额度，**只在这一处定义**，文案与判定共用 |

**三个容易踩的坑**（都在 `.env.example` 里写明了）：

1. **别把 `DATABASE_URL` 留成空串**。空值会被当成一个真实连接串，后端直接起不来——不需要改就把整行注释掉。
2. **Docker 部署务必填 `EMBEDDING_BASE_URL`**。镜像里没装 `sentence-transformers`（要加约 2GB），留空则知识库检索不可用。
3. **改完套餐额度要重新登录生效**；额度只在 `.env` 定义一份，避免"宣传 20 个、实际按 5 个判"。

---

## 🏗️ 技术架构

![AgentFlow 系统框架](assets/architecture.svg)

```
   React 18 + ReactFlow  ──►  FastAPI  ──►  SQLite（默认）
        前端 :5173 / :3000      后端 :8001      └ 可切 PostgreSQL + pgvector
                                              └ Redis（可选，验证码存储）
```

| 层 | 技术 |
|:--|:--|
| 前端 | React 18 · TypeScript 5.3 · Vite 5 · ReactFlow 11 · Tailwind CSS 3 · Zustand 4 · react-router 6 |
| 后端 | Python 3.11+ · FastAPI · SQLAlchemy 2.0（async）· Alembic · pydantic-settings |
| 存储 | SQLite（默认，`aiosqlite`）· PostgreSQL + pgvector（可选）· Redis（可选） |
| 模型 | 任意 OpenAI 兼容端点：OpenAI · Anthropic · DeepSeek · [OpenDesign Go](https://go.open-design.ai/?utm_source=affiliate&utm_medium=creator&utm_campaign=affiliate_evergreen&utm_content=aff_040&ref=be65d8d76ad44c309f12ed6a763aa59f) · 通义 · Ollama … |
| 检索 | 向量嵌入可独立配置，与对话模型解耦 |
| 部署 | Docker Compose（FastAPI + nginx）· 本地 venv / npm |
| CI | GitHub Actions：ruff + pytest / tsc + vite build |

系统架构、工作流节点类型、请求链路的完整说明见 **[架构说明](docs/ARCHITECTURE.md)**。

---

## 📁 项目结构

```
agentflow/
├── backend/            # FastAPI 应用
│   ├── app/
│   │   ├── api/        # REST 路由：auth / users / agents / templates / knowledge / chat / skills …
│   │   ├── core/       # 配置、安全、数据库
│   │   ├── models/     # SQLAlchemy 模型
│   │   └── services/   # 工作流引擎、技能执行、模型网关
│   └── tests/
├── frontend/           # React + Vite 应用
│   └── src/
│       ├── pages/      # 落地页 / 控制台 / Agent / 工作流 / 对话 / 技能 / 知识库 / 模板
│       ├── components/ # UI 组件库、布局、工作流节点
│       ├── stores/     # Zustand
│       └── services/   # API 客户端
├── skills/             # 28 个内置技能目录（含社区技能，许可见 THIRD_PARTY_NOTICES.md）
├── static/             # 运行时产物挂载点（头像 / 生成文件）
├── docs/               # 文档
├── assets/             # README 用的 banner / 截图 / GIF / 视频
├── config/             # 模型校验用的静态配置
├── docker-compose.yml
└── .env.example
```

---

## 🧩 内置技能

仓库自带 **28 个**技能目录，开箱即用；每个技能是一个含 `SKILL.md` 的文件夹，服务启动时扫描加载。

> **许可提示**：这些技能来自不同社区，许可证各不相同（Apache-2.0 / MIT / 无许可声明 / 保留所有权利），**不能整体按本仓库协议再分发**，各自归属与许可见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。若要把本项目用于商业分发，请先核对该清单，或删除不需要的技能目录。

常用的技能：

| 技能 | 做什么 |
|:--|:--|
| **Excel 表格助手** | 上传 Excel/CSV 或直接贴表格 → 图表、按类别汇总、导出 |
| **PPT 助手** | 确认用途与页数后生成 16:9 HTML 简报，可编辑 |
| **HTML 幻灯片** | 多风格静态 HTML 演示稿 |
| **前端幻灯片** | 从零生成或转换成动画丰富的 HTML 演示 |
| **PDF 处理助手** | 上传 PDF → 提取目录、要点、表格，或直接就文档提问 |
| **学术文献检索** | 按主题检索论文，给出年份、作者、引用与可点击的摘要表 |
| **文献速读笔记** | 把论文整理成「问题 / 方法 / 结果 / 局限 / 引用」笔记 |
| **会议纪要助手** | 原始会议记录 → 结论、决策与任务表（负责人 / 截止时间） |
| **临床病例报告** | 主诉与检查 → 结构化教学病例 |
| **统计分析助手** | 假设检验、样本量、置信区间，输出决策建议 |
| **图表可视化** | 按数据特征智能选型并生成图表 |
| **API 文档助手** | 把接口定义 / OpenAPI 整理成可交付文档：参数表、错误码表、curl 示例 |
| **合同条款摘要** | 上传合同 → 六类关键条款表格（主体 / 金额 / 付款 / 期限 / 违约 / 争议解决），逐条标出原文出处，缺项写「未找到」 |

自制技能没有上述限制，按 `SKILL.md` 格式加一个文件夹即可扩展。可选的 HTML-PPT 链路还会读取 `skills/html-ppt-skill-main/assets` 等资源，未安装时调用对应功能会报文件缺失，属预期行为。

---


## 💬 智能体群聊（多 Agent 协作）

把多个智能体拉进一个群，发一条任务，系统判断谁接、谁补、谁收尾。
这是 AgentFlow 与「单 Agent 对话」最不一样的能力。

演示见上方 [功能演示](#-功能演示) 的群聊卡片：<a href="assets/videos/demo-group-chat.mp4">完整录屏</a> · <a href="assets/videos/demo-group-chat-tour.mp4">完整功能介绍（宣传版）</a>

### 群聊怎么用

1. 侧边栏进入「群聊」，点「新建」，选几个 Agent 进群
2. 在群里发任务，界面会显示 **「XX 接下了这个任务 + 理由 + 置信度」**
3. 需要指定的话输入 `@` 选人，或引用某条消息让原发言人接着答
4. 点「群设置」可以增删成员、开协作接力、调自动补人上限

### 协作接力

默认「一人接活」。打开协作接力后，成员会像真人同事一样**依次补充**：

```
用户：给智能客服产品做一套上线方案（客户画像 + 竞品 + 文案 + 技术 + 合规）
🔀 合规风控顾问 → 技术顾问 → 产品上线策划
🔀 协作已形成闭环，接力停止
★ 群内协作汇总：指出两套时间轴没对齐、客户画像两版分层维度不同
```

- 三种交接语义严格区分：
  `HANDOFF`（我做不了，换人）、`NEXT`（我做完了，请他补）、
  `NEED_MEMBER`（群里没人能做，现招一个）
- 下一位拿到的是**整条链路上所有人的发言**，不是只有上一位
- 防乒乓：同一成员回环一次是合理补充，两次就停
- 结束时自动汇总，明确列出各段之间的冲突与还缺的输入
- 可在「群设置」里调接力人数上限（2–8）

### 自动补人

路由发现「现有成员都不具备所需能力」时，会按任务**现场创建一个 Agent**
并拉进群，例如「数据分析师」「合规风控顾问」。新成员继承群里已有的模型配置，
带 `auto_created` 标记；移出时会从账号里彻底删除，不留垃圾角色。
单群默认最多补 3 个，可在群设置里调到 8。

### 飞书式消息交互

| 功能 | 说明 |
|:--|:--|
| 引用回复 | hover 消息点「↩ 回复这条」，引用块展示原文，原发言人接着答 |
| @ 指定成员 | 输入 `@` 选择；另有「@全体成员」标记（只标注，不触发全员分别回复） |
| 消息编辑 / 撤回 | hover 出 `⋯` 菜单；编辑显示「已编辑」，撤回是软删除、保留引用链 |
| 表情回应 | 消息下方 `+ 表情`，已有回应聚合成 chip，再点一次取消 |
| 已读回执 | 进群自动标记已读，消息下方显示「N 人已读」 |
| 消息搜索 | 「搜索记录」输入即过滤历史消息 |
| 文件发送 | 上传后自动切「工作模式」，由能读写工作区的 PiAgent 真实读文件 |
| Markdown | 标题、列表、代码块、表格直接渲染，@ 名字高亮 |

### 两种执行模式

- **快速回答**（`llm`）：直接调大模型，快，适合纯文本问答
- **工作模式**（`pi`）：PiAgent 独立工作区，可读写文件、多轮工具调用、产出真实附件

带附件发消息会**自动切到工作模式**，避免模型「假装读了文件」。

---

## ⚖️ 与 Dify / Coze 的差异

|  | AgentFlow | Dify | Coze | WorkBuddy | Codex |
|:--|:--:|:--:|:--:|:--:|:--:|
| 定位 | 零代码 Agent 编排平台 | LLM 应用开发平台 | 对话 Bot 搭建平台 | 桌面办公智能体工作台 | 终端编程 Agent |
| 部署形态 | 自托管优先，**默认 SQLite 单机可跑** | 自托管 / 云 | 仅云 | 桌面客户端，安装即用 | 本地 CLI + 云端沙箱 |
| 数据归属 | 全部在你自己的库里 | 自托管时自主 | 在平台侧 | 本地执行，企业版统一管控 | 代码在本地，云端任务在沙箱 |
| 协议 | **Apache-2.0** | 开源（附加条款） | 闭源 | 闭源商业产品 | 开源（CLI，Apache-2.0） |
| 多模型热切换 | 界面里改，**不用重启** | 需改配置 | 平台绑定 | 混元为主，支持多模型混合接入 | OpenAI 系为主，可配端点 |
| Skill 扩展 | 加一个带 `SKILL.md` 的目录 | 插件市场 | 插件市场 | 内置技能 + 办公连接器 | MCP + 配置文件 |
| 产物交付 | ✅ 文件下载 + **图片内联预览** | 部分 | 部分 | 直接生成报告 / PPT / 表格 | 代码改动与命令执行结果 |

> WorkBuddy 与 Codex 分属桌面办公智能体、终端编程 Agent 品类，和前三者「可视化 Agent 编排平台」不是同一形态；列在此处用于说明定位差异，不作同类竞品优劣比较。

完整对比见 **[与 Dify / Coze 的差异](docs/COMPARISON.md)**。

---

## 🗺️ 路线图

- [x] 拖拽式工作流编辑器（六类节点）
- [x] 多模型热切换 + 任意 OpenAI 兼容端点
- [x] 知识库 RAG（向量模型独立配置）
- [x] Skill 广场与模板市场
- [x] 产物附件回传 + 图片内联预览
- [x] Docker Compose 一键部署（SQLite 默认）
- [x] 智能体群聊与飞书式交互（协作接力 / 自动补人 / 编辑撤回 / 已读 / 表情 / 搜索）
- [ ] pgvector 路径端到端验证
- [ ] 异步任务队列（当前编排里没有 worker 容器，`celery_app.py` 未被引用）
- [x] 英文 README — [README.en.md](README.en.md)
- [ ] 更多预置技能与模板

---

## 📚 文档

📖 **在线阅读**：<https://phclaw.github.io/agentflow/>　·　[Wiki（入门与常见问题）](https://github.com/PHclaw/agentflow/wiki)

| 文档 | 内容 |
|:--|:--|
| [配置说明](docs/CONFIGURATION.md) | 环境变量 · 模型配置热切换 · SQLite 轻量模式 |
| [架构说明](docs/ARCHITECTURE.md) | 系统架构 · 工作流节点类型 · 项目结构 |
| [部署指南](docs/DEPLOYMENT.md) | Docker · Nginx 反向代理 · 数据库备份 |
| [API 文档](docs/API.md) | REST 端点 · 认证 · 错误处理 |
| [开发指南](docs/DEVELOPMENT.md) | 测试 · 数据库迁移 · UI 诊断脚本 |
| [Release 检查清单](docs/RELEASE_CHECKLIST.md) | CHANGELOG · 演示素材 · Social preview · 发版验证 |
| [常见问题](docs/FAQ.md) | 模型 · RAG · 自托管 · 计费 |
| [更新日志](docs/CHANGELOG.md) | 版本变更记录与路线图 |
| [安全政策](SECURITY.md) | 漏洞报告流程 · 负责任披露致谢 |

### 🎬 社区演示

- [抖音演示：AgentFlow 多智能体平台（@橘猪十八）](https://v.douyin.com/0_Qpc1lVJdw/)

启动后可直接访问在线接口文档：http://localhost:8001/docs （Swagger）· http://localhost:8001/redoc

---

## 🤝 贡献

Issue → Fork → Branch → Develop → Test → PR → Review → Merge

- 提交前本地跑一遍 CI 的两件事：`cd backend && ruff check app/ && python -m pytest tests/ -v`、`cd frontend && npx tsc --noEmit && npm run build`
- 完整流程见 [CONTRIBUTING.md](CONTRIBUTING.md)；安全漏洞请按 [SECURITY.md](SECURITY.md) 私下报告

---

## ⚠️ 免责声明

> 本项目按 **Apache-2.0** 提供，允许包括商业用途在内的使用、修改与再分发；除许可证条款外不附加任何用途限制。

**使用与合规：**

- 仓库不含任何 API Key、邮箱授权码或用户数据，部署者需自行配置 `.env` 并妥善保管
- 使用者应自行评估项目的适用性与风险，并遵守所在地区的法律法规
- 使用爬虫、文档解析、数据分析等功能时，须自行遵守目标网站的 `robots.txt`、服务条款、数据保护法规及第三方内容授权

**爬虫功能免责：**

- 项目中的爬虫功能由使用者自行判断适用场景，并自行承担相应责任
- 使用者必须遵守目标网站的 robots.txt 协议和使用条款
- 使用者必须遵守相关法律法规，不得进行恶意爬取或数据滥用
- 因使用爬虫功能产生的任何法律后果由使用者自行承担

**数据使用免责：**

- 项目涉及的数据分析功能由使用者自行判断其适用性与合规义务
- 因使用本项目产生的法律后果由使用者自行承担
- 使用者应确保所分析数据的合法性和合规性

**技术免责：**

- 本项目按“现状”提供，不提供任何明示或暗示的保证
- 作者不对使用本项目造成的任何直接或间接损失承担责任
- 使用者应自行评估项目的适用性和风险

**责任限制：**

- 使用者在使用本项目前应充分了解相关法律法规
- 使用者应确保其使用行为符合当地法律法规要求
- 因违反法律法规使用本项目而产生的任何后果由使用者自行承担

漏洞报告方式见 [SECURITY.md](SECURITY.md)，请勿公开提交。

---

## 📄 许可证

本项目采用 **Apache License 2.0**，全文见 [LICENSE](LICENSE)。第三方技能与素材不随本仓库分发，其许可状态与归属见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。

---

## 🎉 支持与联系

### 获取帮助

| 渠道 | 地址 |
|:--|:--|
| 常见问题解答 | [docs/FAQ.md](docs/FAQ.md) |
| 在线体验 | [http://159.75.21.251:3000/](http://159.75.21.251:3000/)（裸 IP 临时演示，无 HTTPS；正式部署见[域名与 HTTPS](docs/DEPLOYMENT.md#2-域名与-https)） |
| 问题反馈 | [Issues 页面](https://github.com/PHclaw/agentflow/issues) |
| 功能建议 | [Discussions 页面](https://github.com/PHclaw/agentflow/discussions) |

### 联系方式

📧 邮箱：2730545346@qq.com

### 商务合作

- 企业定制开发
- 大数据服务
- 学术合作
- 技术培训

---

<div align="center">

**觉得有用？给个 ⭐ 吧**

[⭐ Star](https://github.com/PHclaw/agentflow) · [🍴 Fork](https://github.com/PHclaw/agentflow/fork) · [🐛 Issues](https://github.com/PHclaw/agentflow/issues)

**Star History**

<a href="https://www.star-history.com/?repos=phclaw%2Fagentflow&type=date&legend=top-left">
 <picture>
   <source media="(prefers-color-scheme: dark)" srcset="https://api.star-history.com/chart?repos=phclaw/agentflow&type=date&theme=dark&legend=top-left" />
   <source media="(prefers-color-scheme: light)" srcset="https://api.star-history.com/chart?repos=phclaw/agentflow&type=date&legend=top-left" />
   <img alt="Star History Chart" src="https://api.star-history.com/chart?repos=phclaw/agentflow&type=date&legend=top-left" />
 </picture>
</a>
</div>

