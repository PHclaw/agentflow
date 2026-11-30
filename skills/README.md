# Skills（Model Lab 整合）

本目录来自 Model Lab `skills/`，由 AgentFlow 后端 `app.services.skill` 在启动时扫盘加载。

## 结构

```text
skills/<slug>/
  SKILL.md      # JSON frontmatter + Markdown 文档
  scripts/      # 可选可执行脚本（如 statistical-analyst）
```

## 已整合 Skill

全量清单（28 个顶层技能目录，按 id 排序；名称取自 `SKILL.md`，未声明 name 的按目录名展示）：

| id | 名称 |
|----|------|
| academic-search | 学术文献检索 |
| algorithmic-art | 算法生成艺术 |
| api-doc-writer | API 文档助手 |
| brainstorming | 头脑风暴 |
| brand-guidelines | 品牌规范应用 |
| canvas-design | 海报与视觉设计 |
| chart-visualization | chart-visualization |
| clinical-case-report | 临床病例报告 |
| contract-summary | 合同条款摘要 |
| doc-coauthoring | 文档协同撰写 |
| excel | Excel表格助手 |
| frontend-design | 前端界面设计 |
| frontend-slides-main | frontend-slides |
| html-ppt-skill-main | html-ppt |
| internal-comms | 企业内部沟通稿 |
| lit-review-notes | 文献速读笔记 |
| mcp-builder | MCP 服务构建器 |
| meeting-minutes | 会议纪要助手 |
| pdf | PDF处理助手 |
| ppt-generation | PPT助手 |
| ppt-master | PPT Master |
| skill-creator | 技能创建器 |
| statistical-analyst | 统计分析助手 |
| systematic-debugging | 系统化调试法 |
| test-driven-development | 测试驱动开发 |
| web-artifacts-builder | Web 制品构建器 |
| webapp-testing | Web 应用测试 |
| writing-plans | 任务计划撰写 |

> 实际可用数量以运行时扫描结果为准（服务启动时扫盘加载，`GET /api/v1/skills/plaza` 返回全量）。
> 嵌套在插件内的 `SKILL.md`（如 `skills/frontend-slides-main/plugins/...`）不计入顶层目录。

## API

- `GET /api/v1/skills/plaza` — Skill 广场列表
- `GET /api/v1/skills/{id}` — Skill 详情
- `POST /api/v1/skills/{id}/call` — 调用（JSON body: `variables`）
- `POST /api/v1/skills/{id}/call-with-files` — 带文件调用
- `POST /api/v1/skills/resolve` — 按任务文本选型

工具产出文件通过 `/static/generated/` 访问。
