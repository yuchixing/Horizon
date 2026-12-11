---
layout: default
title: "Horizon Summary: 2026-12-11 (ZH)"
date: 2026-12-11
lang: zh
---

{% raw %}
> 从 18 条内容中筛选出 6 条重要资讯。

---

**AEO / GEO**
1. [Cloudflare 将为所有站点启用页面数据共享](#item-aeo-geo-1) ⭐️ 9.0/10
2. [Google Analytics 4 和 Search Console API 现在提供 AI 概述和 AI 模式报告](#item-aeo-geo-2) ⭐️ 8.0/10
3. [2024 年的 GEO 最佳实践已不再有效](#item-aeo-geo-3) ⭐️ 8.0/10
4. [Elmo v0.8.2 发布](#item-aeo-geo-4) ⭐️ 7.0/10
5. [Chewy 首季度 SEO 流量增长中单位，AI 推荐流量增长 790%](#item-aeo-geo-5) ⭐️ 7.0/10
6. [谷歌搜索质量评估指南更新：增加对旧页面和虚假日期的指导](#item-aeo-geo-6) ⭐️ 7.0/10

---

## AEO / GEO

<a id="item-aeo-geo-1"></a>
### [Cloudflare 将为所有站点启用页面数据共享](https://www.searchenginejournal.com/cloudflare-will-extend-page-data-sharing-for-ai-to-every-site/601028/) ⭐️ 9.0/10

Cloudflare 将从 2027 年 1 月 15 日起，为所有站点启用页面数据共享功能，允许参与的搜索和 AI 服务访问其客户的页面信息。该功能将默认启用，现有站点可以在 1 月 15 日之前选择退出。新的站点已经默认启用了此功能。Cloudflare 的页面数据共享功能将提供有关页面的信息，例如页面 URL、请求次数、HTTP 状态码等，但不包括页面内容。

rss · Search Engine Journal · 12月10日 16:00

**「背景」** Cloudflare 先前曾进行过一个试验，OpenAI 使用 Cloudflare 的页面数据共享功能发现并索引了数亿个以前未被发现的网页。该功能的扩展将使更多的站点能够被搜索和 AI 服务发现和索引。

**「影响」** Cloudflare 的页面数据共享功能可能会影响答案引擎如何选择和显示来源。站点所有者可以通过禁用此功能来控制其页面的可见性，但这可能会影响其页面被搜索和 AI 服务发现的机会。

**标签**: `#Cloudflare`, `#AI`, `#Page Insights`, `#Answer Engine Optimization`

---

<a id="item-aeo-geo-2"></a>
### [Google Analytics 4 和 Search Console API 现在提供 AI 概述和 AI 模式报告](https://www.searchenginejournal.com/google-ai-overview-ai-mode-clicks-ga4-search-console-api/601140/) ⭐️ 8.0/10

Google Analytics 4 和 Search Console API 现在提供一个名为“生成式 AI 报告”的新功能，显示来自 AI 概述和 AI 模式的展现次数、点击次数和点击率。该报告的数据来自链接的 Search Console 属性，提供了每个页面的展现次数、点击次数和点击率等指标。该报告的数据可以追溯到 2026 年 5 月 18 日。同时，Search Console API 也可以返回 AI 数据，包括展现次数、点击次数和点击率等指标。

rss · Search Engine Journal · 12月11日 08:00

**「背景」** 早在 2026 年 12 月 1 日，Search Console 就开始显示 AI 概述和 AI 模式的点击次数和点击率。现在，Google Analytics 4 和 Search Console API 也提供了类似的报告，方便团队跟踪和分析 AI 生成的答案性能。

**「影响」** 该报告的发布意味着团队可以在 Google Analytics 4 中直接查看 AI 生成的答案性能数据，无需单独访问 Search Console。这将使报告和分析变得更加方便和高效。同时，团队也可以通过 Search Console API 拉取 AI 数据，用于内部仪表盘或定时报警。

**标签**: `#AEO`, `#GEO`, `#Google Analytics`, `#Search Console API`

---

<a id="item-aeo-geo-3"></a>
### [2024 年的 GEO 最佳实践已不再有效](https://www.searchenginejournal.com/the-top-geo-tactics-from-2024-stopped-working-keyword-stuffing-now-beats-them/600423/) ⭐️ 8.0/10

研究发现，传统的生成引擎优化（GEO）策略已不再有效，而机械修复方法（如改善页面可读性和答案相关性）可以提高不同模型版本的引用率。研究人员测试了 949 个案例，发现大约四分之一的失败是由于技术问题，约三分之二是由于页面没有包含特定事实、名称、日期或位置。研究人员开发了一个系统来找出页面失败的原因并应用有针对性的修复，结果表明，机械修复方法可以提高引用率，但在实验室以外的环境中，收益较小，约为实验室结果的四分之一至一半。

rss · Search Engine Journal · 12月10日 16:00

**「背景」** 2024 年的一篇论文引入了生成引擎优化的概念，并提出了一系列优化策略，包括添加统计数据、引语和来源引用。然而，最近的研究表明，这些策略在新的模型版本中已不再有效。研究人员使用了一个新的模型（GPT-4.1-mini）来测试这些策略，并发现机械修复方法更有效。

**「影响」** 研究结果表明，团队应该重新评估其优化工作，并将重点放在机械修复方法上，例如改善页面可读性和答案相关性。团队可以通过比较未被引用页面与被引用页面来找出需要改进的地方，并应用有针对性的修复来提高引用率。

**标签**: `#GEO`, `#AEO`, `#AI citations`, `#optimization tactics`

---

<a id="item-aeo-geo-4"></a>
### [Elmo v0.8.2 发布](https://github.com/elmohq/elmo/releases/tag/v0.8.2) ⭐️ 7.0/10

Elmo v0.8.2 版本添加了直接的 Gemini 和 GLM API 提供者，并允许自定义 OpenAI 兼容端点。该版本通过 Google API 支持 Gemini 跟踪，并通过 Z.ai API 支持 GLM 跟踪。同时，OpenAI API 提供者可以发送请求到设置的 OpenAI 兼容端点。该更新适用于需要跟踪 AI 源的团队。

github · github-actions\[bot\] · 12月10日 19:33

**「背景」** Elmo 的前一版本为 v0.8.1，新版本 v0.8.2 添加了对 Gemini 和 GLM 的直接 API 支持，并允许自定义 OpenAI 兼容端点。这种变化表明 Elmo 正在不断扩展其对 AI 源的支持范围。

**「影响」** 对于管理 AI 搜索可见性的团队来说，Elmo v0.8.2 版本的更新可以帮助他们更好地跟踪和管理 AI 源。他们可以通过设置自定义 OpenAI 兼容端点来扩展 Elmo 的功能。

**标签**: `#AEO tools`, `#GEO tracking`, `#AI API integration`

---

<a id="item-aeo-geo-5"></a>
### [Chewy 首季度 SEO 流量增长中单位，AI 推荐流量增长 790%](https://www.searchenginejournal.com/chewy-seo-traffic-growth-ai-referrals/601127/) ⭐️ 7.0/10

Chewy 首季度 SEO 流量增长中单位，而 AI 推荐流量从小基数上增长了 790%。该公司 CEO Sumit Singh 在 12 月 9 日的财报电话会议上报告了这些数据。同时，Singh 还表示，AI 推荐流量的转化率比 SEO 流量高，但他拒绝提供具体的差异数字。这些数据涵盖了 Chewy 的第三季度，截止到 11 月 1 日。

rss · Search Engine Journal · 12月11日 06:30

**「背景」** Chewy 的 CEO Sumit Singh 在财报电话会议上提到了搜索和 AI 流量，表示公司相信“代理发现的转变”将以加速的速度带来需求。Singh 的言论表明，Chewy 正在看到健康和改善的整体流量趋势。

**「影响」** 对于零售 SEO 和分析团队来说，Chewy 的增长率数据为他们提供了一个基准，以便在领导层询问 AI 答案是否占据搜索流量时进行比较。同时，Singh 的言论也表明，AI 推荐流量的转化率可能高于 SEO 流量，这对电子商务公司的营销策略有重要影响。

**标签**: `#AEO`, `#GEO`, `#SEO`, `#AI referrals`, `#Earnings report`

---

<a id="item-aeo-geo-6"></a>
### [谷歌搜索质量评估指南更新：增加对旧页面和虚假日期的指导](https://www.searchenginejournal.com/googles-rater-guidelines-add-guidance-on-old-pages-fake-dates/601118/) ⭐️ 7.0/10

谷歌更新了搜索质量评估指南，新增了对旧页面和虚假日期的指导。新的指南要求评估员将具有虚假日期的页面（使旧内容看起来像新内容）评为低或最低。该更新可能会影响内容评估和 AI 生成答案的方式。更新的指南共 189 页，相比 2025 年 9 月版增加了 7 页。

rss · Search Engine Journal · 12月11日 05:05

**「背景」** 谷歌的搜索质量评估指南之前已经更新过，2025 年 9 月版扩展了 YMYL（你的生命）内容以覆盖选举和公民内容。新的更新增加了对旧页面和虚假日期的指导，帮助评估员更好地评估内容质量。

**「影响」** 该更新可能会影响网站刷新页面、重定日期或存档的方式。网站所有者需要确保页面的日期准确，并提供足够的上下文以避免让访客混淆过去的信息和当前的事实。评估员将根据新的指南评估页面质量，这可能会影响 AI 生成答案的方式。

**标签**: `#Google`, `#Search Quality Rater Guidelines`, `#AEO`, `#Content Evaluation`

---
{% endraw %}
