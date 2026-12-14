# Pearl 矿工百科

多页静态站。只需要 Python 3，没有其他依赖。

## 目录

| 路径 | 内容 |
|---|---|
| `content/zh.html` | 中文全部页面。每个 `<article class="pg" id="...">` 是一页 |
| `content/zh.ui.json` | 中文界面文字（导航、按钮、表头） |
| `data/data.json` | 每日数据：币价、全网算力、区块高度、区块奖励、Kryptex 费率 |
| `data/gpus.json` | 显卡算力和功耗表 |
| `config.json` | 域名、站名、赞助方、站长验证码、统计代码 |
| `static/` | 样式、脚本、图片。会被复制到 `dist/assets/` |
| `build.py` | 生成器，输出到 `dist/` |
| `scripts/update_data.py` | 取 Kryptex 和 BigONE 数据，写入 `data/data.json` |
| `.github/workflows/daily.yml` | 每天自动更新数据 |

## 本地预览

```
python3 build.py
python3 -m http.server 8000 --directory dist
```

打开 http://localhost:8000/

## 上线前要改的

1. `config.json` 的 `site_url` 改成正式域名。canonical、hreflang、sitemap 都用它。
2. `config.json` 的 `verification` 填 Google、Bing、Yandex 给的验证码。
3. `config.json` 的 `analytics` 填 Cloudflare Web Analytics 的 token 或 GA4 的 ID。
4. 赞助方 logo：把图片放到 `static/img/`，在 `config.json` 的 `sponsor.logo` 填 `assets/img/文件名`。

## 部署到 Cloudflare Pages

1. 把这个目录推到一个 GitHub 仓库。
2. Cloudflare Pages 新建项目，连接该仓库。
3. 构建命令 `python3 build.py`，输出目录 `dist`。
4. 绑定域名。

之后每次推送都会自动重新构建。`daily.yml` 每天更新 `data/data.json` 并提交，这次提交会触发 Cloudflare 重新构建，页面上的数字就更新了。

## 内容怎么写

- 每页的 `data-u` 是网址路径，`data-t` 是 SEO 标题，`data-n` 是导航里的名字，`data-s` 是所属栏目。
- 问答页 id 以 `faq-` 开头，网址自动是 `/faq/<id 去掉 faq->/`，`data-c` 是分类。
- 站内链接写 `href="#页面id"`，生成时会换成真实路径。
- 第一个 `<p class="lead">` 同时用作 meta description 和搜索摘要。
- 步骤标题用 `<h3>第 N 步：…</h3>`，三步以上会自动生成 HowTo 结构化数据。
- 图片放 `static/img/`，页面里写 `<img src="{{root}}assets/img/文件名" alt="说明">`。
- 可用的数据占位符：`{{date}} {{price}} {{yield}} {{usd_per_th}} {{nethash_eh}} {{height}} {{reward}} {{reward_usd}} {{blocks_day}} {{emission_wan}} {{solo1}} {{solo100}} {{d5090}} {{d4090}} {{d3080}} {{kfee_pps}} {{kfee_solo}}`
- 表格占位符：`<!--GPU_PROFIT-->` `<!--GPU_RANK-->` `<!--SOLO-->`

## 加一种语言

复制 `content/zh.html` 为 `content/en.html`，复制 `content/zh.ui.json` 为 `content/en.ui.json`，翻译内容，保持每页的 `id` 不变。在 `config.json` 的 `site_name` 和 `tagline` 里加上 `en`。重新构建后会自动生成 `/en/`、语言切换和 hreflang。

## 自动生成的文件

`sitemap.xml`、`robots.txt`、`llms.txt`、`llms-full.txt`、`404.html`、每页的 canonical、hreflang、Open Graph、BreadcrumbList、FAQPage、HowTo、TechArticle 结构化数据、站内搜索索引。

## 实时价格

页面加载后，`static/site.js` 会请求本站的 `/api/price`（由 `worker.js` 转发 BigONE 的 PEARL/USDT 行情，边缘缓存 15 秒），失败时改为直接请求 BigONE，再失败就保留 `data/data.json` 里的每日价格。页面打开期间每 30 秒刷新一次。所有带 `class="lp"` 的数字都会随价格重算。

## 报告（日报、周报、月报）

`scripts/update_data.py` 每天取数成功后，会把当天数据连同显卡表存成 `data/history/<日期>.json`，写入后不再改动。`build.py` 据此生成：

- `/reports/`：索引页，含全部日期的历史表、周报月报列表、值得注意的变化
- `/reports/daily/<日期>/`：当天的币价、算力、各显卡收益和回本电价
- `/reports/weekly/<年>-w<周>/`：一个自然周结束且有至少 3 天记录时生成
- `/reports/monthly/<年>-<月>/`：一个自然月结束且有至少 10 天记录时生成

页面文字是按数据套用的固定句式，各语言的句式在 `content/reports.json`。提示线（币价单次变动 10%、算力一周变动 10% 等）在 `build.py` 的 `find_events` 里。
