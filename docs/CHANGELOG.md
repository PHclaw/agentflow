# 更新日志与路线图

> 本页由 README 拆分而来，内容与代码同步维护。返回 [README](../README.md)。

## 未发布 — 对话记录

- 支持按标题、消息内容和 Agent 名搜索全部历史对话，按匹配结果分页。
- 支持在「对话记录」页删除自己的会话（带二次确认），同时清理该会话的反馈。

## 未发布 — PiAgent 工作区 TTL 兜底清理

- 新增超期工作区残留清理：应用进程启动后每天自动清理超过 `PIAGENT_WORKSPACE_TTL_DAYS`（默认 7 天）的中间目录产物与 `.tmp/.part/.bak` 等临时文件，不依赖 Celery worker；设为 `0` 或负值关闭。
- 同时注册 Celery Beat 任务 `cleanup-pi-workspace-ttl`，供启用 Celery 的部署使用。

## 未发布 — 对话反馈

- 对话点赞、点踩可修改、取消并在刷新后恢复。使用迁移的部署需执行 `alembic upgrade head` 创建反馈表。

## 未发布 — 模型配置：新增 AI API (aiapi.network) 预设

- 「设置 → 模型配置」新增可选厂商 `aiapi-network`（OpenAI 兼容端点 `https://api.aiapi.network/v1`），附三个建议模型；默认厂商与已有配置不变。

## 未发布 — 模型配置：新增 MartLLM 预设

- 「设置 → 模型配置」新增可选厂商 `martllm`（OpenAI 兼容端点 `https://api.martllm.com/v1`），附三个建议模型；切换到 MartLLM 时需填写它自己的密钥，不沿用旧厂商的密钥。默认厂商与已有配置不变。

## 未发布 — 知识库检索测试

- 支持在同一批候选中对比重排前后的片段排名，上传小型问答集评估 Recall@K 和文本命中率，导出 JSON 明细。

## 未发布 — 群聊：工作模式产物版本化

- 工作模式生成的附件落库时快照到群文件目录（同名自动加序号），`meta.files` 指向独立不可变副本，旧消息点下载可准确拿到当时的原件，不再被同名新文件覆盖。
- 快照失败时回退到原工作区路径，不影响主流程；前端无需改动。
- 删群后若群文件目录清理失败，后端记录群 ID 和异常信息，删群请求仍返回成功。

## v2.0.3 — 安全修复与群聊工作模式完善

- **安全**：修复 ERP 连接器可读取平台自身 SQLite 数据库及 `dsn_override` 绕过只读事务的问题（默认禁用本地 SQLite 连接器 `ALLOW_SQLITE_CONNECTORS=False`，校验路径与 URL scheme，按实际驱动强制只读）。感谢 Ugur Celik (ucsurf) 负责任披露。
- **群聊工作模式**：PiAgent 正文实时累积到气泡；按群和成员复用会话并限制重复历史；报错后不再保存成功回复或扣减额度；长任务进度、取消与产物清理。
- **PiAgent**：自定义模型走官方 SDK（凭据来自「模型配置」）；子进程非零退出与 stderr 写满不再误判成功；运行后清理 `build/frames` 中间产物（`PIAGENT_PRUNE_INTERMEDIATE_DIRS`）。
- **额度**：使用自己在「模型配置」里配置的 API 时不计聊天次数；平台默认接口仍按套餐限制。
- **界面**：模型配置页改厂商卡片并附本地 logo。
- **文档**：补全 `docs/API.md` 群聊、取消、SSE 事件与 PiAgent 端点。

## 2026-12-26 — 群聊：PiAgent 正文实时累积到气泡

- **界面**：群聊 PiAgent 的 `text` 事件实时累积到 pending 气泡正文，长任务期间可见回复逐步增长；顶部进度条阶段/耗时保留。
- **收尾**：`agent_done.content` 作为权威最终文本，避免重复拼接或截断；流式正文有 20000 字上限防止 DOM 性能问题。
- **测试**：新增流式累积与最终文本解析单测，并用模拟 SSE 流做浏览器验证。

## 2026-12-26 — PiAgent 子进程

- 子进程以非零状态退出或读取失败时返回错误，避免把部分输出当成完整回复。大量标准错误输出也不会再堵塞标准输出读取。

## 2026-12-24 — 额度：用户自己的接口不限聊天次数

- **额度**：当对话使用「设置 → 模型配置」里用户自己的数据库生效配置时，不再做聊天次数校验与扣减；用平台默认接口（`.env`）时仍按套餐限制。
- **范围**：覆盖单聊、多 Agent 对话、工具对话、群聊与 PiAgent 工作模式；仅针对消息额度，`AGENTS` 创建额度不变。

## 2026-12-24 — PiAgent：自定义模型走官方 SDK

- **分流**：Agent 显式指定了自定义模型（`model_config.model` 非空且非默认）时，工作模式走 `@earendil-works/pi-coding-agent` 官方 SDK；留空则沿用原 `pi` CLI（读 `.env` 默认配置）。
- **凭证**：SDK 路径把「设置 → 模型配置」当前生效配置的 `base_url` / `api_key` 动态注入，解决了工作模式读不到网页配置的问题。
- **兼容**：SDK 桥接输出与 CLI 一致的 JSON-lines 事件，复用现有解析器、产物收集、超时终止与取消逻辑，调用方与前端零改动。
- **测试**：新增分流与 SDK 配置构造单测，并用本地 mock OpenAI 端点做端到端验证。

## 2026-12-23 — 群聊：加载更早消息

- **界面**：群聊消息流支持「加载更早消息」，按 `before_id` 每次向前翻 100 条，保留当前滚动位置。
- **交互**：搜索状态下隐藏分页入口，避免把搜索结果和全量历史混在一起。
- **测试**：新增 `groups.messages` 的 `before_id` 参数单测。

## 2026-12-23 — 群聊：长任务进度展示与取消

- **界面**：群聊长任务新增进度面板（已用时间 / 当前阶段 / 最近工具调用）与取消按钮，发送按钮在处理中切换为「取消」。
- **接口**：新增 `POST /api/v1/groups/{id}/cancel`，取消时落一条系统消息并记录 `cancelled` 标记；子进程由 PiAgent 的 `finally` 终止（配合 #147）。
- **测试**：新增取消接口与权限回归用例。

## 2026-12-21 — 文档：域名、HTTPS 与备案说明

- **文档**：部署指南新增域名与 HTTPS 路径，区分中国大陆备案、香港/海外 Cloudflare、临时 IP Demo 三种方案。
- **配置**：补充 `PUBLIC_BASE_URL` / `CORS_ORIGINS` 示例、Cloudflare Tunnel 方案和部署后验证清单。
- **README**：中英文 Demo 入口同步标注“临时 IP Demo”，并链接到部署指南。

## 2026-12-21 — 官方宣传片升级

- **品牌**：将群聊 + PiAgent 生成的 20 秒白底 SaaS 产品演示片设为 README 顶部官方宣传片。
- **素材**：新宣传片与封面图发布到 GitHub Release `assets-2026-12-18`；旧 1 分钟完整录屏保留为次级链接。

## 2026-12-19 — 群聊滚动摘要

- 群聊保留最近 100 条、最多 30000 字的消息。移出窗口的消息累计到 20 条或 4000 字时，使用首位群成员的模型增量整理事实、数字、结论、分工、待解决问题和用户要求记住的内容。
- 每次请求至多更新一次摘要。模型超时或输出异常时保留可用历史，编辑或撤回已归纳的消息后清除旧摘要。无需修改前端或迁移数据库。

## 2026-12-18 — PiAgent：产物附件过滤与视频预览

- **修复**：PiAgent 扫描工作区时跳过 `build/` / `frames/` / `ref_frames/` 等中间目录，视频生成不再把逐帧 PNG 当成附件回传。
- **界面**：群聊消息中的 MP4 / WebM / MOV 附件支持内联播放，不再只有下载入口。

## 2026-12-18 — 修复：群聊追问丢失上下文

- **修复**：群聊调用 Agent 前会带上本群最近消息（默认 100 条 / 30000 字上限），后续追问不再像新话题；长群聊中隔十几条消息仍能记住前面的关键信息。
- **测试**：新增回归用例验证第二轮提示词包含第一轮消息内容。

## 2026-12-18 — PiAgent：支持视频产物回传

- **功能**：PiAgent 工作区新增的 `.mp4` / `.webm` / `.mov` 等视频文件会作为附件回传并保留，不再被当作过程垃圾清理。
- **群聊文件**：群文件上传白名单支持 `.mp4` / `.webm` / `.mov` / `.m4v`，可在群聊里上传参考视频供工作模式分析。
- **测试**：新增视频产物识别与群文件视频上传用例。

## 2026-12-18 — 前端：落地页首屏重设计

- **界面**：参考 APIMart 风格新增顶部公告条；导航保留白色毛玻璃，落地页首屏改为深色电影感 Hero。
- **交互**：首屏右侧新增“AgentFlow 能力中心”面板，可在群聊协作、工作流、知识库之间切换，展示对应能力与入口。
- **适配**：移动端能力面板改为单列堆叠，修复小屏横向溢出。

## 2026-12-18 — 前端：登录/注册页两栏布局

- **界面**：桌面端登录页和注册页统一改为左右两栏：左侧品牌介绍、核心能力与宣传片入口，右侧表单；移动端自动隐藏左栏。
- **复用**：抽出 `AuthShell` 共用外壳，登录/注册保持一致的品牌视觉与响应式行为。
- **性能**：左侧使用轻量产品预览而非自动播放视频，宣传片通过按钮跳转 GitHub Release；矮视口下自动隐藏预览卡。
- **品牌**：浏览器标签页 Favicon 改为 AgentFlow 品牌 AF 图标。

## 2026-12-17 — 测试：群聊核心 CRUD 与 SSE 回归覆盖

- **测试**：新增群聊 CRUD、成员越权校验、用户隔离测试。
- **测试**：覆盖群聊 SSE 事件顺序、回复分片聚合、消息历史落库。
- **测试**：覆盖群文件上传/下载、跨群与跨用户隔离、非法扩展名拒绝。

## 2026-12-17 — 修复：群聊自动补人重复创建 Agent

- **修复**：自动补人优先复用账号下已有的同角色 `auto_created` Agent，不再为每个群重复创建同名成员。
- **修复**：自动创建的 Agent 被多个群复用时，从其中一个群移出不会删除它；删除群时只清理不再被引用的自动成员。
- **前端**：群设置新增“自动补人”开关，可彻底关闭现场补人。
- **展示**：自动补人创建的 `auto_created` Agent 从 Agent 列表、侧边栏和“拉入已有 Agent”候选中隐藏，群聊内部仍可正常使用。

## 2026-12-16 — 前端：用 ConfirmModal 替换原生确认弹窗

- **无障碍**：移出群成员、删除群聊、撤回消息、删除知识库文档改用项目内 `ConfirmModal`，补齐焦点管理与读屏语义。
- **一致性**：确认弹窗样式、Esc/遮罩行为与项目其它危险操作保持一致。

## 2026-12-16 SQLite database paths

- Resolve relative SQLite file paths from `backend/` so application startup and Alembic use the same database regardless of the working directory. Existing files are not moved; an absolute `DATABASE_URL` preserves a database stored elsewhere.

## 2026-12-15 — 前端：SelectDropdown 键盘操作与 ARIA 语义

- **无障碍**：`SelectDropdown` 触发器补 `aria-haspopup="listbox"`、`aria-expanded`，选项列表补 `role="listbox"` / `role="option"` 与 `aria-selected`。
- **键盘**：支持方向键移动、Home/End 跳到首尾、Enter/Space 选择、Escape 关闭并归还焦点；禁用项会被跳过。

## 2026-12-14 — 修复：群聊已读回执并发写入

- **修复**：SQLite 和 PostgreSQL 在单条及全部已读接口中按消息和用户跳过重复回执，保留首次已读时间，避免并发请求因唯一约束冲突返回 500。

## 2026-12-14 — 性能：知识库向量存储缓存容量限制

- **性能**：向量存储按最近使用顺序缓存，默认每个后端进程保留 32 个知识库。淘汰只移除缓存引用，清空或删除知识库时同步移除对应条目。

## 2026-12-13 — 性能：管理员用户列表 total 改用 SQL 聚合

- **性能**：`/api/v1/admin/users` 的 `total` 改为 `COUNT(*)` 聚合，不再把筛选后的用户 ID 全量读入内存。

## 2026-12-12 — 前端：Dropdown 键盘操作与 ARIA 语义

- **无障碍**：`Dropdown` 触发器改为真正的 `<button type="button">`，增加 `aria-haspopup="menu"` / `aria-expanded`；打开后 `Escape` 关闭并把焦点还给触发器；`ArrowDown` / `ArrowUp` 在菜单项之间移动（跳过禁用项、首尾循环，触发器上可用方向键展开）；菜单与菜单项补 `role="menu"` / `role="menuitem"`。
- **兼容**：原有鼠标点击、选中、点击外部关闭行为不变。

## 2026-12-12 — 性能：知识库重建分批读取分块

- **性能**：`_rebuild_vector_store()` 按 `DocumentChunk.id` 游标分页，每批 200 条；查询只取 `content`、`chunk_metadata`、`chunk_index`，排除 `embedding`；每批调用 `add_texts`。语义保持先删除旧 collection 再分批重建，空知识库仍清理旧向量库。
- **测试**：新增 250 分块分批与 metadata、空知识库清理、重建前后检索结果一致的回归测试。

## 2026-12-12 — 性能：复用模型客户端连接池

- **性能**：`LLMService` 的 OpenAI / DeepSeek 客户端改为复用模块级 `AsyncOpenAI` 缓存；缓存 key 增加 `max_retries`，避免与适配器的自动重试实例混用。
- **性能**：ChatZOC 直连的 `httpx.AsyncClient` 按超时配置复用，不再每次请求新建连接池。
- **测试**：新增跨 `LLMService` 实例复用、DeepSeek 复用、ChatZOC httpx 复用与缓存清理测试。

## 2026-12-12 — 修复：内置 search / weather / browser 工具不再返回假结果

- **修复**：`backend/app/integrations/tools_memory.py` 里的 search / weather / browser 不再编造结果（曾返回「搜索结果：xxx」「晴，25°C」「浏览器操作：xxx」）。这些工具现在默认不出现在暴露给模型的 tool schema 里，直接调用只返回明确的 `TOOL_NOT_AVAILABLE` 失败结构，没有任何结果字段。
- **工具描述**：三个工具的 `description` 写明「尚未接入」，与实际行为一致；`calculator` 的描述补充了支持的运算符与非法表达式的返回约定。
- **可扩展**：新增 `register(available=...)` / `set_available()` / `is_available()`，将来接上真实实现时把工具重新暴露给模型即可。
- **测试**：新增 `backend/tests/test_tools_unavailable.py`，覆盖默认 schema 不暴露、执行返回明确失败、handler 不产出伪造文本、开关生效，以及 `_calculator_tool` 的 AST 白名单行为不受影响。

## 2026-12-11 — 测试：模型配置错误分类单元测试接入 CI

- **测试**：前端引入 Vitest，为 `describeModelConfigError` / `withModelConfigContext` 补单元测试（401/403、404、连接失败、登录态过期、422 `detail` 数组与字符串、空上下文占位、已有「端点：」不重复拼接）。
- **CI**：frontend job 在 typecheck 之后、build 之前新增 `npm test`；`CONTRIBUTING.md` 的提交前检查同步加上该命令。

## 2026-12-11 — 维护：清理 datetime.utcnow()

- **维护**：新增 `backend/app/core/timeutil.py` 的 `utcnow()`（naive UTC，保持现有数据库语义），替换生产代码与测试中的 22 处 `datetime.utcnow()`。
- **CI**：后端与文档 job 升级到 Python 3.13；pytest 对 `datetime.utcnow()` 的 DeprecationWarning 直接报错，防止回退。

## 2026-12-10 — 前端：表单控件关联 label 与错误提示

- **无障碍**：共享的 `Input`、`Textarea`、`Select` 用 `useId()` 生成 id，`label` 通过 `htmlFor` 关联控件：点击标签即可聚焦，读屏能读出字段名；出错时设置 `aria-invalid`，`aria-describedby` 指向错误提示（无错误时指向 hint）。调用方自己传的 `id` 和 `aria-describedby` 会保留；必填星号对读屏隐藏，必填状态仍由 `required` 表达。
- **注册页**：邮箱验证码输入框的标签和下方说明同样关联到输入框。视觉样式不变。

## 2026-12-10 — 前端：Modal 增加 dialog 语义与焦点管理

- **无障碍**：`Modal` 面板增加 `role="dialog"`、`aria-modal`、`aria-labelledby` / `aria-describedby`；`ConfirmModal` 的标题与消息同样关联。
- **焦点管理**：打开时焦点移入面板，Tab / Shift+Tab 在面板内循环，关闭后焦点回到触发按钮；原有 Esc 与遮罩关闭行为不变。

## 2026-12-10 — 修复：知识库重建读取错误 metadata 字段

- **修复**：`_rebuild_vector_store()` 改为读取 `DocumentChunk.chunk_metadata`，兼容 dict / JSON 字符串；此前读取 `c.metadata` 会拿到 SQLAlchemy 的 `MetaData` 对象，删除文档后重建向量库可能直接报错。
- **测试**：新增回归测试，验证 dict 与 JSON 字符串两种历史元数据都能正确传给 `add_texts`。

## 2026-12-09 — 前端：群聊空状态示例任务

- **体验**：群聊空状态新增 3 个示例任务按钮，点击后填入输入框并聚焦，不自动发送；群里已有消息后自动隐藏。

## 2026-12-08 — 文档：新增 Release 检查清单

- **文档**：新增 `docs/RELEASE_CHECKLIST.md`，覆盖 CHANGELOG、双语 README、GIF 体积预算、social preview 上传、Demo / 文档链接、Release notes 与发布后流量复盘；中英文 README 文档区已加入入口。

## 2026-12-07 — 前端：群聊弹窗支持 Esc 关闭

- **修复**：建群弹窗和群设置弹窗支持按 `Esc` 关闭；同时打开时只关闭最上层，且不会打断消息编辑和 @ 成员选择器的 Escape 行为。

## 2026-12-06 — CI：README 演示 GIF 体积预算

- **CI**：新增 `scripts/check_readme_gifs.py`，扫描中英文 README 的内联 GIF 引用，单个超过 800 KB 或合计超过 3 MB 时失败；CI 新增 Docs Checks job。
- **文档**：`docs/DEVELOPMENT.md` 补充体积检查命令与轻量预览 GIF 生成建议。

## 2026-12-05 — 群聊无障碍

- **修复**：为群聊的消息操作、引用、移除附件、删除群聊、表情回应和群设置图标添加可访问名称。辅助技术也可读取消息菜单的展开状态，以及回应和协作接力的选中状态。

## 2026-12-05 — 高并发：额度扣减改为原子更新

- **修复**：`entitlement.consume` / `release` 改用 SQL 层原子 `UPDATE`，避免并发请求读到同一旧值后互相覆盖导致扣减丢失或释放写回旧计数。
- **测试**：新增两个会话读取同一订阅后分别扣减/释放的回归测试，最终计数正确且释放不会低于 0。

## 2026-12-04 — 高并发：知识库列表消除 N+1

- **性能**：知识库列表用一次按 `kb_id` 分组的聚合查询取回文档数与分块数，替代逐库两次 count/sum；查询次数不再随知识库数量增长，响应结构保持不变。
- **测试**：新增回归测试断言多知识库场景下查询次数恒定且统计正确。
- **文档**：中英文 README 首屏新增「为什么选择 AgentFlow」优势表；功能演示改为两栏卡片突出群聊接力与 PPT 生成，并新增两张轻量预览 GIF；更新 social preview 素材文案为多 Agent 群聊定位。

## 2026-12-03 — 高并发：指标收集器改为固定窗口

- **性能**：`MetricsCollector` 改用 60 个一分钟聚合桶，写入 O(1)、内存有界，`get_metrics` 不再随总请求数线性增长；`APIMetrics` 输出结构保持不变。
- **文档**：新增智能体群聊演示 GIF / MP4（`assets/gifs/demo-group-chat.gif`、`assets/videos/demo-group-chat.mp4`），以及从零建群、在新群里真实发任务的逐功能宣传版（`assets/gifs/demo-group-chat-tour.gif`、`assets/videos/demo-group-chat-tour.mp4`）：覆盖自动指派、协作接力、真实流式回复、自动汇总 / 接力停止条件、群设置、引用 / 编辑 / 表情 / 已读、搜索、@、快速回答与工作模式（PiAgent 真实生成 `work-demo.md` 附件）；嵌入中英文 README 的群聊章节，`scripts/ui-record.mjs` 增加 `groups` 与 `groups-tour` 录制场景。

## 2026-12-02 — 高并发：bcrypt 调用 offload

- **性能**：登录、注册与改密接口把 bcrypt 校验/哈希放进线程池执行，避免 CPU 密集计算占住 FastAPI 事件循环。

## 2026-12-01 — 高并发：知识库同步调用 offload

- **性能**：知识库上传的 PDF / Word 文本提取、Chroma 向量写入 / 检索 / 持久化与索引重建统一放进 Starlette 线程池，避免同步解析和嵌入 API 调用占住 FastAPI 事件循环。

## 2026-11-28 — 模型配置错误提示

- **修复**：模型配置保存与连接测试失败时保留上游状态码和错误体，提示中带上端点与模型名；401/403（Key）、404（路径 / 模型名）、超时 / 拒绝连接分别给出可操作说明，不再只显示「请求失败」。

## 2026-11-26 — 安全修复与群聊体验

- **安全**：修复 `tools_memory._calculator_tool` 的 eval 注入（CWE-95）。
  LLM function-calling 传入的表达式此前会直达 `eval()`，提示注入可导致后端
  任意代码执行。现改用 AST 白名单求值（见 `app/core/safe_math.py`），
  同时加固 `workflow_runtime` 中的重复实现；新增 42 个回归测试。
  感谢 **Capri Security** 负责任披露。
- **群聊**：协作接力、自动补人、飞书式交互（编辑/撤回、表情、已读、搜索、
  @全体）、群成员管理、移动端布局与消息时间戳。
- **文档**：中英文 README 补齐智能体群聊章节。

## v2.1（未发布 · master）

**完整版回归与工程化收敛** —— 补齐此前从主线移除的模块，同时把 CI 与安全从「长期红」修到全绿。

#### 完整版能力

| 模块 | 说明 |
|:-----|:-----|
| **17 个页面** | 落地页 / 控制台 / Agent 配置 / 工作流画布 / 对话 / 对话记录 / 知识库 / Skill 广场 / 模板市场 / 设置 / 管理后台等 |
| **28 个技能目录** | 在原有 8 个基础上补齐 PDF、PPT、学术检索、会议纪要、统计分析等场景，新增「API 文档助手」「合同条款摘要」 |
| **Android 客户端** | Capacitor 打包，随 [v2.0.2 Release](https://github.com/PHclaw/agentflow/releases/tag/v2.0.2) 提供正式签名 APK（在线版，界面由服务端下发） |

#### 依赖与构建

| 问题 | 处理 |
|:-----|:-----|
| `requirements.txt` 钉的版本互相冲突，pip 直接 `ResolutionImpossible` | 按实际运行环境重写，`pip install --dry-run` 验证 169 个包可解析 |
| 缺少 `lunar-python` / `psutil` / `pyyaml` / `lxml` 等运行时依赖 | 按 `app/` 下真实 import 逐一补齐 |
| PostCSS / Tailwind 配置用 ESM 写法，CI 的 Node 18 不识别 | 改为 CJS，Node 18 / 20 / 22 行为一致 |
| 前端 `setup-node` 找不到锁文件 | 指定 `cache-dependency-path: frontend/package-lock.json` |

#### 安全

| 项 | 说明 |
|:---|:-----|
| CodeQL 告警 471 → 0 | 查询包由 `security-and-quality` 改为 `security-extended`，排除 `skills/` 等 vendored 代码；剩余按规则逐条标注理由 |
| 异常信息不再回传客户端 | 新增 `app/core/errors.py`，异常原文只进日志，响应返回固定文案 + `trace_id` |
| 路径穿越统一返回 403 | 工作区文件解析先归一化反斜杠再校验，避免 `..\` 在 POSIX 上被当作普通文件名而返回 404 |
| 限流与缓存 key 换 `sha256` | 原用 `md5`，虽然不涉及安全存储，但换哈希成本为零 |

#### 文档

- **文档站**（GitHub Pages）：`docs/` 下 Markdown 自动渲染，补英文落地页 `en.html`
- **Wiki**：5 个页面（Home / 快速开始 / 模型配置 / 常见问题 / 架构说明）
- `.gitattributes` 统一换行（`skills/**` 标记 vendored，不计入语言统计）+ `.editorconfig`
- `.mailmap` 修正历史提交的作者归属
- `CONTRIBUTING.md` 补「第一次贡献从哪里开始」

#### 修复的真实缺陷

- `excel_engine.category_rollup_rows` 使用了未定义的 `df`，一旦调用即 `NameError`
- 合并时 `skills/` 下 11 个技能目录与 `workflow/nodes/index.ts` 被静默删除（「我方删除、对方未修改」不产生冲突）
- 邮件模板测试用整页文案计数判定页头，依赖 `MAIL_FROM_NAME` 环境变量，在 CI 上误报

---

## v2.0.1

**Skill 广场整合** — 将 Model Lab 预置 Skill 接入 AgentFlow，开箱即用专业场景助手。

#### 新增能力

| 模块 | 说明 |
|:-----|:-----|
| **Skill 广场 API** | `GET /api/v1/skills/plaza` 浏览预置 Skill；`POST /api/v1/skills/{id}/call` 调用 |
| **文件系统 Skill** | `skills/<slug>/SKILL.md` 扫盘加载，改配置即生效 |
| **编排运行时** | 规划 → 工具执行 → 模型回复（Excel / PDF / PPT 等带工具 Skill） |
| **静态产出** | 生成的 xlsx / png / pdf 等通过 `/static/generated/` 下载 |

#### 内置 Skill（8 个）

| Skill | 场景 |
|:------|:-----|
| `excel` | 表格分析、汇总、导出、出图 |
| `pdf` | 合并拆分、转 Word、抽表 |
| `ppt-generation` | 问卷与 PPT 生成 |
| `meeting-minutes` | 会议纪要整理 |
| `statistical-analyst` | 假设检验、置信区间等 |
| `academic-search` | 学术文献检索 |
| `lit-review-notes` | 文献速读笔记 |
| `clinical-case-report` | 临床病例报告 |

#### 配置补充

Skill 运行时支持 OpenAI 兼容网关，可在 `.env` 中配置 `CHATZOC_*` / `DASHSCOPE_API_KEY` / `MODEL_BASE_URL`（见 `.env.example`）。

---

## 版本路线图

| 版本 | 状态 | 内容 |
|:-----|:-----|:-----|
| **v1.0** | ✅ 已发布 | MVP：用户系统 + Agent 管理 + 工作流编辑器 + 对话 |
| **v1.1** | ✅ 已发布 | 知识库 RAG + 文档处理 + 向量检索 |
| **v1.2** | ✅ 已发布 | Stripe 订阅 + 定价方案 + 配额管理 |
| **v2.0** | ✅ 已发布 | 全新 UI + agent-* 生态整合 + 3 个适配器（`backend/app/integrations/`） |
| **v2.0.1** | ✅ 已发布 | Model Lab Skill 广场整合：8 个预置 Skill + 编排运行时 + REST API |
| **v2.0.2** | ✅ 已发布 | Android 客户端（正式签名 APK，在线版） |
| **v2.1** | 🚧 开发中 | 完整版回归（17 页面 / 27 技能）+ CI 与 CodeQL 治理；待补多 Agent 协作与插件市场 |
| **v3.0** | 📋 规划中 | 多租户企业版 + SSO + 审计日志 |
