# Wmind 官网

## GitHub Pages（当前部署方式）

使用分支根目录的标准 Pages/Jekyll 构建，不要恢复 `.nojekyll` 或直接将 Liquid 源文件作为网站发布。部署时 Pages 注入站点 URL；不需要在模板中填写域名。更换域名时在 Pages 设置中更新自定义域名并重新构建。未设置自定义域名时使用 Pages 默认地址。

`sitemap.xml` 为两种语言的六个正式页面生成绝对 URL。站点地图、robots、canonical、hreflang 和分享卡片使用相同的发布地址。GitHub Pages 提供静态文件，同一次部署不会按每个访问请求的 Host 重新生成 XML。

## 下载入口与收录范围

- 桌面和 Linux 服务端保留已发布资产的直接下载链接。Android 与桌面独立发版：仅在正式移动 Release 同时提供通用 APK、ARM64、ARMv7 和同版校验文件时显示下载按钮。静态 HTML 保留已核对的正式 Android 1.4.1 安装包（通用、ARM64、ARMv7）及校验清单直链；无 JavaScript、GitHub 限流、API 列表为空或没有更新的完整发布时继续使用这组已验证链接。动态发现更高且完整的正式移动版本才同步更新链接。
- `demo.wmind.net` 是独立主机。主站用可抓取的普通链接介绍演示，不把演示域名、编辑器状态或访客导图写进主站的 sitemap。将来若有需要独立收录的公开演示介绍页，应由演示域名维护自己的 sitemap。另见 [Google 跨站 sitemap 提交要求](https://developers.google.com/search/docs/crawling-indexing/sitemaps/build-sitemap#cross-submit)。

## 语言路由

- 首页、`/guide.html`、`/deploy.html` 是自动语言入口。按浏览器首选顺序匹配中、英文；无匹配、无法检测或禁用 JavaScript 时显示完整英文。
- `/en/` 和 `/zh/` 是明确指定语言的入口，不自动跳转。手动点击语言切换后，其他中立入口会记住此选择；禁用本地存储不影响手动切换。
- 自动和手动切换保留路径对应页面、查询参数和章节锚点。英文网页的唯一内容源在 `_layouts/en-*.html`，供英文和中立入口共用。中文版在 `zh/`。

## 可选：多个域名同时访问同一份部署

若实际使用 **Cloudflare Pages**，需要每个域名请求的 sitemap 都包含当前访问域名，可以将 `_optional/cloudflare-pages-worker.mjs` 复制为已构建产物根目录的 `_worker.js` 后再发布。它只改写 sitemap、robots 的返回内容，不会更改页面正文、GitHub 链接或主站 canonical。无需启动额外服务；此选项不会自动部署或修改现有 GitHub Pages 设置。若多个域名只是主站别名，优先重定向到一个主域名，避免提交重复页面。

## 本地验证

用 Jekyll 3.10 构建。普通本地 Jekyll 不提供 GitHub Pages 元数据，使用临时配置文件指定测试站点地址，例如：

```sh
printf 'url: "https://%s"\n' "$(cat CNAME)" > /tmp/wmind-site-url.yml
jekyll build --safe --config _config.yml,/tmp/wmind-site-url.yml
python3 tests/check-site.py _site "https://$(cat CNAME)"
node --test tests/edge.test.mjs
```

浏览器回归：安装 Python 的 Playwright 和 Chromium 后，执行 `python3 tests/check-browser.py _site`；可用环境变量 `CHROMIUM` 指定浏览器二进制文件。
