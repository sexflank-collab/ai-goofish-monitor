# iPhone PWA 使用说明

本项目提供可添加到 iPhone 主屏幕的「监控中心」PWA 入口，手机端连接同一套 FastAPI 服务。

## 部署要求

- 必须通过 HTTPS 域名访问（localhost 开发环境除外）。
- 服务端正常运行并能访问静态前端文件。
- 在 `.env` 中设置至少 12 位的 `WEB_PASSWORD`，不要使用默认密码。
- 在 `.env` 中设置至少 32 位随机字符串作为 `WEB_SESSION_SECRET`；多 worker 部署时所有 worker 必须使用相同值。
- 可使用 `python -c "import secrets; print(secrets.token_urlsafe(48))"` 生成会话密钥。
- 服务端 API、私有静态文件和 WebSocket 均要求有效的 HttpOnly 会话 Cookie；登录接口有失败次数限制。
- 登录配置不完整或使用弱口令时，服务会拒绝启动。升级后请先检查现有 `.env`，再重启容器。
- Service Worker 不缓存 `/api`、`/auth` 或 WebSocket 内容。

## 添加到 iPhone 主屏幕

1. 使用 iPhone 的 Safari 打开部署好的监控中心 HTTPS 地址。
2. 点 Safari 的“分享”按钮。
3. 选择“添加到主屏幕”。
4. 将名称保留为“监控中心”，点“添加”。

## 手机端导航

底部固定导航提供：首页、任务、商品、提醒。提醒页展示最近结果文件中的 AI 推荐和关键词命中汇总，并可跳转到对应结果。它不是逐条新商品推送，也没有已读/未读状态；ntfy、Bark、企业微信等推送渠道仍在系统设置中配置。账号管理、运行日志和高级设置可从顶部菜单打开。桌面端继续使用原有侧边栏。

## 当前边界

PWA 只改善手机访问、安装和导航体验，不会把 Playwright 采集任务迁移到 iPhone。采集仍由部署服务所在的电脑或服务器执行。Service Worker 只缓存应用外壳和静态构建资源，不缓存账号凭据、商品 API 响应或登录态。
