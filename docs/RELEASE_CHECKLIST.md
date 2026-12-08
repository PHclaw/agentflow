# Release 检查清单

> 发版前按这里过一遍，避免漏掉文档、素材和 GitHub 设置页上的内容。

- [ ] 更新 `docs/CHANGELOG.md`，写清楚本次变更、兼容性和迁移说明。
- [ ] 确认 `README.md` / `README.en.md` 的新功能、演示 GIF、快速开始命令一致。
- [ ] 运行素材与代码检查：
      ```bash
      python scripts/check_readme_gifs.py
      git diff --check
      cd backend && pytest tests/ -q && cd ..
      cd frontend && npm run typecheck && npm run build
      ```
- [ ] 上传最新的 `assets/social/agentflow-social-1200x630.png`：GitHub 仓库 → Settings → General → Social preview → Upload。图片不会随 git 自动更新。
- [ ] 检查在线 Demo `http://159.75.21.251:3000`、文档站 <https://phclaw.github.io/agentflow/> 和 README 内链接可访问。
- [ ] 创建 Release： tag 用 `vX.Y.Z`，Release notes 里附演示视频或截图，并说明升级影响。
- [ ] 发布后 3–7 天看一次 [Traffic](https://github.com/PHclaw/agentflow/graphs/traffic) 与 Star 变化，记录有效的投稿/社区来源。

> 演示 GIF 体积预算：单个 ≤ 800 KB、合计 ≤ 3 MB；完整录屏放 MP4 链接，README 里只放短预览。生成方式见 [开发指南](DEVELOPMENT.md)。
