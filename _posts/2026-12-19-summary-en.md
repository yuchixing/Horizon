---
layout: default
title: "Horizon Summary: 2026-12-19 (EN)"
date: 2026-12-19
lang: en
---

{% raw %}
> From 10 items, 4 important content pieces were selected

---

**AEO / GEO**
1. [eGEOagents v2.5.2 Released](#item-aeo-geo-1) ⭐️ 7.0/10
2. [Audit of 30 Major Websites for AI Crawler Blocks](#item-aeo-geo-2) ⭐️ 7.0/10
3. [Google, Bing, and ChatGPT Measure AI Visibility Differently](#item-aeo-geo-3) ⭐️ 7.0/10

**SEO**
1. [Google Search Requires Login After 30 Results](#item-seo-1) ⭐️ 7.0/10

---

## AEO / GEO

<a id="item-aeo-geo-1"></a>
### [eGEOagents v2.5.2 Released](https://github.com/mverab/eGEOagents/releases/tag/v2.5.2) ⭐️ 7.0/10

The eGEOagents v2.5.2 release includes fixes and improvements to citation gap handling and intervention verification, specifically updating the \`egeo fix-gaps\`, \`egeo loop decide\`, and \`egeo optimize\` tools. This release matters for teams managing AI-search visibility using open-source tools like eGEOagents. The changes are available as of version 2.5.2, released on December 18, 2026.

github · github-actions\[bot\] · Dec 18, 05:58

**「Prior eGEOagents development」** Horizon&\#x27;s earlier digests did not report on the development of eGEOagents, so there is no direct prior context for this v2.5.2 release. The changes in this version suggest that earlier versions of eGEOagents had different handling for citation gaps and intervention verification.

**「Impact on AI-Search Visibility」** One evidence-supported consequence for teams managing AI-search visibility is the need to verify that their citation gap handling and intervention verification processes are updated to match the new behavior in eGEOagents v2.5.2, specifically checking that tracker rows with missing or erroneous citation values are correctly skipped and reported.

**Tags**: `#AEO`, `#GEO`, `#open-source tools`, `#citation optimization`

---

<a id="item-aeo-geo-2"></a>
### [Audit of 30 Major Websites for AI Crawler Blocks](https://geoseotest.com/en/guides/ai-crawler-llms-txt-benchmark-2026) ⭐️ 7.0/10

An audit of 30 major websites was conducted to examine their implementation of llms.txt, robots.txt, and AI bot WAF blocks. The audit, published on December 18, 2026, provides insights into how these websites manage AI crawlers. The results of the audit are relevant to teams managing AI-search visibility, particularly those using AEO and GEO strategies.

hackernews · shandonghengji · Dec 18, 02:12 · [Discussion](https://news.ycombinator.com/item?id=50946037)

**「Prior developments in AI crawler management」** Horizon&\#x27;s earlier digests have not directly addressed the implementation of llms.txt, robots.txt, and AI bot WAF blocks. However, external guides have discussed the importance of configuring both robots.txt and WAFs to manage AI crawlers, as robots.txt is a cooperative protocol that well-behaved crawlers may choose to honor, while WAFs enforce connection drops regardless of robots.txt settings. Additionally, llms.txt has been described as a way to remove friction when AI agents inspect a domain, but its effectiveness depends on factors like clear content, crawlable HTML, and real mentions across the web.

<details><summary>References</summary>
<ul>
<li><a href="https://dev.to/merlonix/robotstxt-for-ai-crawlers-why-blocking-gptbot-doesnt-remove-you-from-chatgpt-3opf">robots . txt for AI Crawlers: Why Blocking GPTBot... - DEV Community</a></li>
<li><a href="https://williamspurlock.com/blog/llms-txt-robots-txt-and-ai-crawlers-who-should-read-your-site/">AI Crawlers &amp; robots . txt : Who to Block in 2026 | William Spurlock</a></li>
<li><a href="https://vibefather.ai/learn/seo-og-and-geo">SEO, Open Graph Cards &amp; GEO ( llms . txt ) Guide · VibeFather</a></li>

</ul>
</details>

**Tags**: `#AEO`, `#GEO`, `#llms.txt`, `#AI crawlers`, `#WAF blocks`

---

<a id="item-aeo-geo-3"></a>
### [Google, Bing, and ChatGPT Measure AI Visibility Differently](https://www.searchenginejournal.com/google-bing-chatgpt-count-ai-visibility-3-different-ways-none-show-the-prompt/600603/) ⭐️ 7.0/10

Google, Bing, and ChatGPT measure AI visibility in distinct ways, making it challenging to establish a single source of truth for AI-generated answer visibility. Google Search Console counts impressions, clicks, and CTR for links shown inside AI Overviews and AI Mode, while Bing Webmaster Tools counts citations, and ChatGPT&\#x27;s Business Hub counts mentions that directly reference a website. These differing metrics create difficulties for marketers trying to build a unified dashboard. Additionally, the data retention period for Google Search Console is limited to 16 months, and none of the platforms provide the actual prompt typed by the user, leading to a partial picture of AI visibility.

rss · Search Engine Journal · Dec 18, 15:00

**「Background」** The recent introduction of AI click data in Google Search Console has provided site owners with new metrics to analyze, but the conversation has shifted to the limitations of these reports. A comparison of the tools by search marketer Steve Wahl highlighted the differences in how Google, Bing, and ChatGPT measure AI visibility, creating an immediate headache for those trying to build a unified dashboard.

**「Impact」** The differing metrics used by Google, Bing, and ChatGPT to measure AI visibility can lead to distorted views of performance if not properly contextualized. To accurately track AI visibility, marketers should keep the metrics in separate columns with clear labels and consider exporting and storing their Search Console AI data to maintain a permanent archive. This will help prevent false conclusions about which AI engine is driving the most value and enable more accurate year-on-year comparisons.

**Tags**: `#AEO metrics`, `#GEO visibility`, `#AI click data`

---

## SEO

<a id="item-seo-1"></a>
### [Google Search Requires Login After 30 Results](https://www.seroundtable.com/google-search-login-30-results-42783.html) ⭐️ 7.0/10

Google Search now requires a login after displaying 30 results. This change affects the search pipeline for all users, and it has been reported by a reputable source. The rollout date of this change is not specified, but it has been confirmed to be in effect. Google has not made an official statement on this change.

hackernews · sumanep · Dec 18, 02:22 · [Discussion](https://news.ycombinator.com/item?id=50946101)

**「Prior search result behavior」** Horizon&\#x27;s earlier digests did not report a specific login requirement after a certain number of search results, but Google has been continually updating its search pipeline. The exact change now requires users to sign in after viewing 30 results, which is equivalent to three pages of search results, and this change affects desktop browsers but not mobile devices.

**「Verification Step for Site Owners」** Site owners and SEO teams should verify that their tracking tools can handle the new login requirement after 30 search results, as this change may affect the functionality of tools that track queries beyond page four.

**「Community Discussion」** A discussion on this change can be found at https://news.ycombinator.com/item?id=50928360, as shared by ChrisArchitect. The discussion provides additional insights and opinions from the community on this new login requirement.

<details><summary>References</summary>
<ul>
<li><a href="https://www.seroundtable.com/google-search-login-30-results-42783.html">Google Search Now Forcing Login After 30 Results</a></li>
<li><a href="https://www.androidauthority.com/google-search-require-login-3747502/">Google Search now forces you to log in after 3 pages of results ...</a></li>
<li><a href="https://www.seroundtable.com/google-search-login-30-results-42783.html">Google Search Now Forcing Login After 30 Results</a></li>

</ul>
</details>

**Tags**: `#Google Search`, `#search results`, `#login requirement`

---
{% endraw %}
