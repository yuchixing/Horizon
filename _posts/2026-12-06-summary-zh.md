---
layout: default
title: "Horizon Summary: 2026-12-06 (ZH)"
date: 2026-12-06
lang: zh
---

{% raw %}
> 从 32 条内容中筛选出 9 条重要资讯。

---

**科技新闻**
1. [OpenSSH 添加了对复合 ML-DSA 87 / ECDSA p384 的支持](#item-tech-news-1) ⭐️ 8.0/10
2. [Anthropic 和 OpenAI 发表联合声明关于最近的密码学进展](#item-tech-news-2) ⭐️ 8.0/10
3. [代理记忆的苦涩教训](#item-tech-news-3) ⭐️ 8.0/10
4. [Claude 控制 100 美元无人机](#item-tech-news-4) ⭐️ 8.0/10
5. [密码学传闻变得更加具体](#item-tech-news-5) ⭐️ 8.0/10
6. [P-256 加密算法可能存在漏洞](#item-tech-news-6) ⭐️ 8.0/10
7. [盖亚任务发布了银河系及更远区域的 200 亿颗星星图](#item-tech-news-7) ⭐️ 8.0/10
8. [英特尔确认多代酷睿处理器存在超线程硬件缺陷](#item-tech-news-8) ⭐️ 8.0/10
9. [谷歌搜索控制台新增 AI 点击数据和来源选择过程](#item-tech-news-9) ⭐️ 7.0/10

---

## 科技新闻

<a id="item-tech-news-1"></a>
### [OpenSSH 添加了对复合 ML-DSA 87 / ECDSA p384 的支持](https://github.com/openssh/openssh-portable/commit/fc6f265302adcbf88c5b4273e9cc9f4e5f81ab94) ⭐️ 8.0/10

OpenSSH 已添加对复合 ML-DSA 87 / ECDSA p384 的支持，这是一项重要的密码学发展，具有潜在的长期益处。该支持的添加可能为安全认证和加密带来长期益处。该支持已在 OpenSSH 的代码库中实现，具体 commit 为 fc6f265302adcbf88c5b4273e9cc9f4e5f81ab94。

hackernews · weeha · 12月6日 05:37 · [社区讨论](https://news.ycombinator.com/item?id=50781297)

**「背景」** OpenSSH 添加了对复合 ML-DSA 87 / ECDSA p384 的支持，这是一项重要的密码学发展。复合签名结合了 ML-DSA 和 ECDSA 两种方案，服务器或客户端只有在两部分都通过验证时才会接受该签名。这种复合签名方案可以提供更强的安全性和长期的潜在益处。

**「影响」** 该支持的添加可能为使用 OpenSSH 的用户带来更高的安全性和更强的加密能力，尤其是那些需要长期安全保证的用户。同时，Yubikey 也在其 PQC Beta Program 中添加了对 ML-DSA 的支持，这可能会进一步提高 SSH 认证的安全性。

**「社区讨论」** 社区成员对该支持的添加持欢迎态度，但也对同时进行的多项项目变化可能带来的风险表示担忧。同时，有人指出，Apple 的安全隔离区已经支持这些原语，可以使用硬件保护来防止数据泄露。

<details><summary>参考链接</summary>
<ul>
<li><a href="https://tproger.ru/news/openssh-dobavil-eksperimentalnye-kompozitnye-klyuchi-ssh-mldsa87">OpenSSH добавил экспериментальные композитные ключи...</a></li>
<li><a href="https://dzen.ru/a/axUkgKzEcQ_7E4EV">Открыли квантовую защиту для SSH-композиты ssh-mldsa 87 - p 384</a></li>
<li><a href="https://ftp.sjtu.edu.cn/pub/internet-drafts/draft-sun-ssh-composite-sigs-03.txt">ftp.sjtu.edu.cn/pub/internet-drafts/draft-sun-ssh- composite -sigs-03.txt</a></li>

</ul>
</details>

**标签**: `#cryptography`, `#OpenSSH`, `#security`

---

<a id="item-tech-news-2"></a>
### [Anthropic 和 OpenAI 发表联合声明关于最近的密码学进展](https://www.anthropic.com/news/joint-statement-cryptography) ⭐️ 8.0/10

Anthropic 和 OpenAI 发表联合声明，称他们的研究人员在测试未发布的模型时，分别发现了保护互联网的部分加密存在数学弱点。这些弱点一直存在，不影响 NIST 后量子标准，对公众不构成迫在眉睫的威胁。两家公司支持政府加速迁移到后量子密码学的呼吁，并将自身系统迁移到后量子密码的时间提前至 2027 年上半年。

hackernews · aghuang · 12月5日 17:22 · [社区讨论](https://news.ycombinator.com/item?id=50775641)

**「背景」** 近期，密码学领域的研究人员发现了一些加密算法的弱点，包括椭圆曲线加密。这些弱点可能会影响互联网的安全性，两家公司的联合声明表明他们正在采取措施应对这一问题。

**「影响」** 这一发现可能会影响使用椭圆曲线加密的系统的安全性，两家公司的声明表明他们将加速迁移到后量子密码学，以确保系统的安全性。同时，社区也在讨论这一发现的影响和如何应对。

**「社区讨论」** 社区成员对这一发现的影响和两家公司的声明进行了讨论，一些人认为这一发现可能会影响互联网的安全性，而另一些人则认为两家公司的声明是必要的，以确保系统的安全性。同时，也有一些人对两家公司的保密政策进行了批评，认为这可能会阻碍研究人员的工作。

**标签**: `#cryptography`, `#elliptic curve`, `#AI security`

---

<a id="item-tech-news-3"></a>
### [代理记忆的苦涩教训](https://hatchery.build/blog/the-bitter-lesson-for-agent-memory) ⭐️ 8.0/10

一篇关于代理记忆的苦涩教训的文章引发了人们对机器学习系统中信息保存和有效记忆设计的重要性的讨论。该文章指出，代理记忆的设计应注重减少未来不确定性，作者和专家们在评论中分享了他们的见解和经验。

hackernews · tosh · 12月6日 00:06 · [社区讨论](https://news.ycombinator.com/item?id=50779419)

**「背景」** 机器学习系统中的代理记忆是指代理如何存储和检索信息，以便在未来做出更好的决策。有效的记忆设计是实现代理记忆的关键。

**「影响」** 该文章对代理记忆的讨论可能会影响机器学习系统的设计，特别是在信息保存和记忆设计方面，开发者可能需要重新考虑他们的设计方法，以便更好地减少未来不确定性。

**「社区讨论」** 评论者们分享了他们的见解和经验，例如不要丢弃信息直到绝对必要，代理记忆的设计应注重减少未来不确定性，开发者需要考虑记忆设计的复杂性和 temporality 以及 scope 等因素。

**标签**: `#Artificial Intelligence`, `#Machine Learning`, `#Agent Memory`

---

<a id="item-tech-news-4"></a>
### [Claude 控制 100 美元无人机](https://oleksgorpynich.com/blog/claude-drone) ⭐️ 8.0/10

研究人员使用 Claude 语言模型控制一架 100 美元的无人机，展示了 AI 在自主导航方面的潜力。该实验引发了关于其影响和与过去的 DARPA 挑战和行业发展的比较的有趣讨论。Claude 语言模型能够控制低成本无人机完成复杂的导航任务，凸显了 AI 在自主领域的发展。

hackernews · oleksg · 12月5日 23:13 · [社区讨论](https://news.ycombinator.com/item?id=50778976)

**「背景」** Horizon 的 2026 年 1 月 21 日摘要报道了一项研究，展示了大型语言模型（LLM）与无人机命令和控制的集成，这是一种利用和开发现代人工智能行业与无人机技术的范式。同时，2026 年 5 月 17 日的报道讨论了 Claude AI 模型控制无人机的能力、风险和英国法规。这些研究为理解人工智能在无人机控制和导航中的潜力提供了背景。

**「对用户的影响」** Claude 控制的 100 美元无人机展示了 AI 在自主导航方面的潜力，引发了关于其影响和与过去的 DARPA 挑战和行业发展的比较的有趣讨论。例如，社区成员 defrost 指出，这项技术可以让小型无人机扫描碎石、进入建筑物，并执行其他难以完成的任务。同时，pj\_mukh 认为，这项技术可能会颠覆传统的 1000 万美元的自主导航初创公司，因为现在可以通过将视频流连接到 Claude 来实现复杂的导航任务。

**「社区讨论」** 社区成员对该实验表示赞赏，并将其与过去的 DARPA 挑战和行业发展进行比较。一些成员指出，使用 Claude 语言模型控制无人机的方法可能比传统的自主导航方法更有效、更低成本。然而，也有一些成员对该方法的局限性和潜在风险提出了质疑，例如控制循环的速度和模型的准确性。

<details><summary>参考链接</summary>
<ul>
<li><a href="https://arxiv.org/html/2601.15486v1">A Universal Large Language Model - Drone Command and Control ...</a></li>
<li><a href="https://arxiv.org/abs/2601.15486">[2601.15486] A Universal Large Language Model -- Drone ... Can AI Models Like Claude Control Drones? Capabilities, Risks ... AI Drone Control: Can Claude Follow You? Drone-Bench ... Claude Flies a $100 Drone in Hobbyist Proof of Concept Build a Drone Flight Controller Using AI MCP + Claude ... 2026-1_Gesture-Drone-Control/CLAUDE.md at master - GitHub</a></li>
<li><a href="https://joshthompson.co.uk/ai/claude-drone-control-capabilities-risks-uk-regulations-2025/">Can AI Models Like Claude Control Drones? Capabilities, Risks ...</a></li>
<li><a href="https://medium.com/@nahmed3536/artificial-intelligence-and-its-applications-b1250039db47">Artificial Intelligence and its Applications | by Ahmed | Medium</a></li>
<li><a href="https://www.csis.org/analysis/ukraines-future-vision-and-current-capabilities-waging-ai-enabled-autonomous-warfare">Ukraine’s Future Vision and Current Capabilities for Waging...</a></li>
<li><a href="https://www.softserveinc.com/uk-ua/blog/ai-navigation-autonomous-mobile-robots">AI -powered navigation for autonomous mobile robots | SoftServe</a></li>

</ul>
</details>

**标签**: `#artificial intelligence`, `#autonomy`, `#drone navigation`, `#language models`

---

<a id="item-tech-news-5"></a>
### [密码学传闻变得更加具体](https://www.johndcook.com/blog/2026/12/05/dlp-attack/) ⭐️ 8.0/10

Hacker News 上的社区讨论探讨了潜在的密码学漏洞和密钥大小考虑的影响。讨论围绕最近的密码学进展，特别是关于椭圆曲线密码学潜在漏洞的传闻及其对安全和密钥大小的影响。社区成员讨论了使用较大密钥大小的可行性和潜在的性能影响。

hackernews · christophetd · 12月5日 20:59 · [社区讨论](https://news.ycombinator.com/item?id=50777765)

**「椭圆曲线密码学背景」** 椭圆曲线密码学（ECC）是一种用于提高开放通信网络安全性和验证身份的密码学技术。它被广泛用于各种领域，包括社交媒体、云计算和物联网行业。最近，关于椭圆曲线密码学潜在漏洞的传闻引发了人们的关注，特别是关于其对安全性和密钥大小的影响。 Horizon 的 2023 年 2 月 1 日的报告曾讨论过椭圆曲线密码学的应用和挑战，而 2026 年 12 月 5 日的报告则提到了 OpenAI 和 Anthropic 关于最近密码学研究的联合声明。

**「社区讨论」** 社区成员 \[echoangle\] 提问为什么不使用更大的密钥大小，\[dathinab\] 猜测 256 位密钥的椭圆曲线密码学可能被降级到约 80 位的安全级别，但这可能需要更高的预计算和状态处理成本。\[dundarious\] 提到最近的一篇研究似乎排除了 NSA 在创建 ECDSA 曲线时存在任何不法行为的可能性。

<details><summary>参考链接</summary>
<ul>
<li><a href="https://www.sciencedirect.com/science/article/pii/S1574013722000648">Elliptic Curve Cryptography; Applications, challenges, recent ...</a></li>
<li><a href="https://techcrunch.com/2026/12/05/openai-and-anthropic-say-newfound-cryptography-vulnerabilities-arent-an-immediate-threat/">OpenAI and Anthropic say newfound cryptography ... - TechCrunch</a></li>

</ul>
</details>

**标签**: `#cryptography`, `#elliptic curve cryptography`, `#security`, `#software engineering`

---

<a id="item-tech-news-6"></a>
### [P-256 加密算法可能存在漏洞](https://www.int08h.com/post/how-cooked-are-your-keys/) ⭐️ 8.0/10

P-256 是一种广泛使用的椭圆曲线加密算法，但最近的潜在突破可能已经损害了其安全性，引发了社区关于其影响的辩论。这种算法被广泛用于 HTTPS 和其他加密协议中。如果 P-256 的安全性被破坏，可能会对大量的加密数据造成影响。目前尚不清楚具体的漏洞是什么，但社区正在讨论其可能的影响。

hackernews · int08h · 12月5日 17:37 · [社区讨论](https://news.ycombinator.com/item?id=50775795)

**「背景」** Horizon 的 2026 年 12 月 5 日日报曾报道 NSA 正在敦促快速转向后量子密码学。历史上，椭圆曲线密码学（ECC）一直对破坏 RSA 的技术具有抵抗力，ECC 可以使用比 RSA 小得多的密钥大小来实现相同的安全级别。现在，ECC P-256 算法的潜在漏洞可能会对加密数据的安全性产生重大影响。

**「影响」** 如果 P-256 的安全性被破坏，可能会导致大量的加密数据被解密，包括通过 HTTPS 传输的数据。用户可能需要更换加密算法或更新其安全设置以确保数据的安全性。例如，使用 eSIM 的用户可能需要关注其 eUICC 芯片的安全性，因为它们使用了 ECC P-256 算法。

**「社区讨论」** 社区成员正在讨论 P-256 的潜在漏洞和其可能的影响。有些人认为，如果 P-384 仍然安全，而 NSA 仍然推荐 RSA 2k 用于传统应用，这可能是一个小的突破。其他人则认为，任何加密数据在未来都可能被解密，因此用户应该更换加密算法或更新其安全设置。

<details><summary>参考链接</summary>
<ul>
<li><a href="https://www.schneier.com/blog/archives/2026/12/nsa-urging-transition-to-post-quantum-cryptography.html">NSA Urging Rapid Transition to Post-Quantum... - Schneier on Security</a></li>
<li><a href="https://news.ycombinator.com/item?id=50775795">Yes, P - 256 is probably cooked | Hacker News</a></li>

</ul>
</details>

**标签**: `#cryptography`, `#elliptical curve cryptography`, `#security`, `#NSA`

---

<a id="item-tech-news-7"></a>
### [盖亚任务发布了银河系及更远区域的 200 亿颗星星图](https://www.esa.int/articles/about-us/directorates/science/gaia/gaia-unveils-two-billion-star-map-of-our-galaxy-and-beyond) ⭐️ 8.0/10

欧洲航天局的盖亚任务发布了一个包含 200 亿颗星星的银河系地图，包括发现距离地球最近的黑洞。该地图包括了银河系及更远区域的星星。其中，发现的 Gaia BH1 黑洞距离地球 650 光年。该任务的数据还将用于其他应用，例如创建星图。

hackernews · rexbee · 12月6日 02:14 · [社区讨论](https://news.ycombinator.com/item?id=50780204)

**「背景」** 盖亚任务是欧洲航天局的一项天文学项目，旨在创建银河系的精确 3D 地图。该任务已经运行了多年，并发布了多个数据集。这个最新的数据集是迄今为止最大的一个，包含了 200 亿颗星星的信息。

**「影响」** 该数据集的发布将对天文学研究产生重大影响，特别是在研究银河系结构和演化方面。同时，开发者也可以使用这些数据创建新的应用，例如星图。

**「社区讨论」** 社区成员对该数据集的发布表示兴趣，一些开发者已经开始使用这些数据创建新的应用。例如，teskooano.space 的开发者计划使用 Gaia 数据创建一个新的星图。同时，也有一些人对数据集的局限性提出疑问，例如为什么在如此庞大的数据库中，只发现了少数几个外星球。

**标签**: `#astronomy`, `#space exploration`, `#data visualization`

---

<a id="item-tech-news-8"></a>
### [英特尔确认多代酷睿处理器存在超线程硬件缺陷](https://www.notebookcheck.net/Intel-finds-Hyper-Threading-bug-affecting-multiple-Core-CPU-generations-but-has-no-fix-for-it.1468434.0.html) ⭐️ 8.0/10

英特尔确认旗下多代酷睿处理器存在超线程硬件缺陷，包括第 12 代、第 13/14 代酷睿，以及初代酷睿 Ultra 和部分酷睿 Ultra 200U 系列处理器。该问题在特定微架构条件下可能导致同一物理核心上的一个逻辑线程延迟另一逻辑线程的指令执行。目前，英特尔尚未提供修复方案。

telegram · zaihuapd · 12月5日 11:23

**「背景」** 英特尔的超线程技术允许一个物理核心同时执行多个线程，从而提高处理器的性能。然而，硬件缺陷可能导致该技术无法正常工作，影响系统的整体性能。

**「影响」** 该硬件缺陷可能影响使用英特尔多代酷睿处理器的系统性能，特别是在需要高并发执行的应用场景中。用户可能需要等待英特尔提供修复方案或寻找其他解决方法。

**标签**: `#Intel`, `#Hyper-Threading`, `#Hardware Defect`, `#CPU`

---

<a id="item-tech-news-9"></a>
### [谷歌搜索控制台新增 AI 点击数据和来源选择过程](https://www.searchenginejournal.com/seo-pulse-google-ai-click-data-how-it-picks-sources/600184/) ⭐️ 7.0/10

谷歌搜索控制台现已显示来自 AI 功能的点击数据和点击率，包括 AI 概述和 AI 模式。同时，谷歌还发布了新文档，解释了其 AI 搜索功能如何选择和链接来源。这些变化为 SEO 和技术专业人员提供了有价值的见解。谷歌的搜索控制台报告现在包括来自 AI 功能的点击和点击率数据，用户可以通过搜索控制台跟踪其页面在 Discover 的当前 AI 功能中的表现。

rss · Search Engine Journal · 12月5日 13:00

**「背景」** 谷歌一直在改进其搜索功能，包括引入 AI 驱动的功能。最近，谷歌发布了新的文档，解释了其 AI 搜索功能如何选择和链接来源，这为 SEO 和技术专业人员提供了更好的理解和优化的机会。

**「影响」** 这些变化将使 SEO 和技术专业人员能够更好地了解其页面在谷歌搜索中的表现，特别是在 AI 驱动的功能中。他们可以利用这些见解来优化其内容和提高点击率。

**标签**: `#Artificial Intelligence`, `#Search Engine Optimization`, `#Technology Industry`

---
{% endraw %}
