---
layout: default
title: "Horizon Summary: 2026-12-19 (ZH)"
date: 2026-12-19
lang: zh
---

{% raw %}
> 从 10 条内容中筛选出 4 条重要资讯。

---

**AEO / GEO**
1. [eGEOagents v2.5.2 发布](#item-aeo-geo-1) ⭐️ 7.0/10
2. [30 个主要网站的 llms.txt、robots.txt 和 AI 机器人 WAF 阻塞审计](#item-aeo-geo-2) ⭐️ 7.0/10
3. [谷歌、必应和 ChatGPT 的 AI 可见性计数方式不同](#item-aeo-geo-3) ⭐️ 7.0/10

**SEO**
1. [谷歌搜索结果现在要求在 30 条结果后登录](#item-seo-1) ⭐️ 7.0/10

---

## AEO / GEO

<a id="item-aeo-geo-1"></a>
### [eGEOagents v2.5.2 发布](https://github.com/mverab/eGEOagents/releases/tag/v2.5.2) ⭐️ 7.0/10

eGEOagents v2.5.2 版本发布，包括对引用缺口处理和干预验证的修复和改进。该版本修复了 \`egeo fix-gaps\` 中的 tracker 行缺失显式 \`cited\`/\`domain\_cited\` 值或携带错误/超时信号的问题，并改进了 \`egeo loop decide\` 中的干预验证逻辑。同时，当目标查询被提供时，它现在被传递给全页重写器（包括保真度修复尝试）并包含在提示中。

github · github-actions\[bot\] · 12月18日 05:58

**「背景」** eGEOagents 的前身版本中，citation gap 处理和 intervention 验证存在一些问题，新的 v2.5.2 版本对这些问题进行了修复和改进。例如，之前的版本中，\`egeo fix-gaps\` 命令可能会将缺少 \`cited\`/\`domain\_cited\` 值或携带错误/超时信号的跟踪器行视为引用缺口并触发重写，而现在这些行将被跳过并在 \`skipped\` 中报告。

**标签**: `#AEO`, `#GEO`, `#open-source tools`, `#citation optimization`

---

<a id="item-aeo-geo-2"></a>
### [30 个主要网站的 llms.txt、robots.txt 和 AI 机器人 WAF 阻塞审计](https://geoseotest.com/en/guides/ai-crawler-llms-txt-benchmark-2026) ⭐️ 7.0/10

最近对 30 个主要网站进行了审计，检查了他们对 llms.txt、robots.txt 和 AI 机器人 WAF 阻塞的实现情况。该审计提供了有关这些网站如何处理 AI 爬虫和 Web 应用程序防火墙（WAF）阻塞的具体细节。审计结果可能对搜索引擎优化（SEO）和人工智能（AI）领域的开发人员和研究人员具有参考价值。

hackernews · shandonghengji · 12月18日 02:12 · [社区讨论](https://news.ycombinator.com/item?id=50946037)

**「背景」** 在对 30 个主要网站进行审计之前，需要了解 llms.txt、robots.txt 和 AI bot WAF blocks 的作用。例如，robots.txt 是一个合作协议，礼貌地请求爬虫遵守，而 WAF 则是强制执行的安全措施。同时，llms.txt 可以被视为一个清晰的索引卡，减少 AI 代理或搜索工具检查域名时的摩擦。这些文件和措施的配置和使用对于网站的搜索引擎优化（SEO）和地理优化（GEO）至关重要。

<details><summary>参考链接</summary>
<ul>
<li><a href="https://dev.to/merlonix/robotstxt-for-ai-crawlers-why-blocking-gptbot-doesnt-remove-you-from-chatgpt-3opf">robots . txt for AI Crawlers: Why Blocking GPTBot... - DEV Community</a></li>
<li><a href="https://williamspurlock.com/blog/llms-txt-robots-txt-and-ai-crawlers-who-should-read-your-site/">AI Crawlers &amp; robots . txt : Who to Block in 2026 | William Spurlock</a></li>
<li><a href="https://vibefather.ai/learn/seo-og-and-geo">SEO, Open Graph Cards &amp; GEO ( llms . txt ) Guide · VibeFather</a></li>

</ul>
</details>

**标签**: `#AEO`, `#GEO`, `#llms.txt`, `#AI crawlers`, `#WAF blocks`

---

<a id="item-aeo-geo-3"></a>
### [谷歌、必应和 ChatGPT 的 AI 可见性计数方式不同](https://www.searchenginejournal.com/google-bing-chatgpt-count-ai-visibility-3-different-ways-none-show-the-prompt/600603/) ⭐️ 7.0/10

谷歌、必应和 ChatGPT 的 AI 可见性计数方式不同，导致建立单一的真实来源变得困难。谷歌搜索控制台计数展示在 AI 概述和 AI 模式中的链接的印象、点击和点击率，而必应网络主机工具则计数引用。ChatGPT 的商业中心仅计数直接引用网站的提及。这些不同的计数方式使得建立统一的仪表盘变得困难，需要对每个平台的计数方式有清晰的理解。

rss · Search Engine Journal · 12月18日 15:00

**「背景」** 谷歌搜索控制台于 12 月 1 日推出了 AI 点击数据，提供了新的指标，但这些指标的计数方式与必应和 ChatGPT 不同。这种差异使得营销团队难以建立统一的仪表盘。

**「影响」** 这种计数方式的差异对营销团队来说是一个挑战，因为他们需要建立统一的仪表盘来跟踪 AI 可见性。为了避免得出错误的结论，团队需要对每个平台的计数方式有清晰的理解，并将这些指标分开记录。

**标签**: `#AEO metrics`, `#GEO visibility`, `#AI click data`

---

## SEO

<a id="item-seo-1"></a>
### [谷歌搜索结果现在要求在 30 条结果后登录](https://www.seroundtable.com/google-search-login-30-results-42783.html) ⭐️ 7.0/10

谷歌搜索现在要求在显示 30 条结果后登录，如可靠来源报道。这种变化影响搜索结果的行为，具体指标是结果数量。这种变化适用于所有谷歌搜索用户。谷歌搜索的这一变化可能是为了改善用户体验或收集更多用户数据。

hackernews · sumanep · 12月18日 02:22 · [社区讨论](https://news.ycombinator.com/item?id=50946101)

**「背景」** 早先，Google Search 的结果页面没有特定的登录要求。然而，根据之前的报道，Google Search 已经开始要求用户在查看超过三页的搜索结果时登录。这种变化可能会影响 SEO 工具的查询跟踪以及用户的搜索体验。

**「影响」** 网站所有者和 SEO 团队应验证他们的搜索结果跟踪工具是否能够处理新的登录要求，因为这可能会影响跟踪超过 30 个搜索结果的查询。根据 tool-2-1 的报告，Google Search 现在需要用户登录到他们的 Google 账户才能查看超过三页的搜索结果，这可能会影响 SEO 工具的功能。

**「社区讨论」** 社区成员 ChrisArchitect 分享了相关讨论的链接，位于 https://news.ycombinator.com/item?id=50928360，供感兴趣的用户进一步探讨。

<details><summary>参考链接</summary>
<ul>
<li><a href="https://www.seroundtable.com/google-search-login-30-results-42783.html">Google Search Now Forcing Login After 30 Results</a></li>
<li><a href="https://www.androidauthority.com/google-search-require-login-3747502/">Google Search now forces you to log in after 3 pages of results ...</a></li>
<li><a href="https://www.seroundtable.com/google-search-login-30-results-42783.html">Google Search Now Forcing Login After 30 Results</a></li>

</ul>
</details>

**标签**: `#Google Search`, `#search results`, `#login requirement`

---
{% endraw %}
