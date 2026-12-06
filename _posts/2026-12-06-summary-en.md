---
layout: default
title: "Horizon Summary: 2026-12-06 (EN)"
date: 2026-12-06
lang: en
---

{% raw %}
> From 32 items, 9 important content pieces were selected

---

**Technology News**
1. [OpenSSH Adds Composite ML-DSA 87 / ECDSA p384 Support](#item-tech-news-1) ⭐️ 8.0/10
2. [Anthropic and OpenAI Joint Statement on Cryptography Advances](#item-tech-news-2) ⭐️ 8.0/10
3. [The Bitter Lesson for Agent Memory](#item-tech-news-3) ⭐️ 8.0/10
4. [Claude Controls $100 Drone](#item-tech-news-4) ⭐️ 8.0/10
5. [Cryptography Rumors and Key Size Considerations](#item-tech-news-5) ⭐️ 8.0/10
6. [ECC P-256 Security Potentially Compromised](#item-tech-news-6) ⭐️ 8.0/10
7. [Gaia Unveils Two-Billion-Star Map](#item-tech-news-7) ⭐️ 8.0/10
8. [Intel Confirms Hyper-Threading Bug in Multiple Core CPU Generations](#item-tech-news-8) ⭐️ 8.0/10
9. [Google Reveals AI Click Data and Source Selection](#item-tech-news-9) ⭐️ 7.0/10

---

## Technology News

<a id="item-tech-news-1"></a>
### [OpenSSH Adds Composite ML-DSA 87 / ECDSA p384 Support](https://github.com/openssh/openssh-portable/commit/fc6f265302adcbf88c5b4273e9cc9f4e5f81ab94) ⭐️ 8.0/10

OpenSSH has added support for composite ML-DSA 87 / ECDSA p384, a significant cryptographic development with potential long-term benefits for secure authentication and encryption. This addition is now available in the OpenSSH codebase. The commit implementing this change is available on GitHub.

hackernews · weeha · Dec 6, 05:37 · [Discussion](https://news.ycombinator.com/item?id=50781297)

**「Background」** OpenSSH&\#x27;s addition of support for composite ML-DSA 87 / ECDSA p384 builds on earlier work combining post-quantum and traditional signature schemes, such as the draft on composite signatures that describes combining ML-DSA with elliptic curve signature schemes like ECDSA. Earlier reports established that composite signatures like ML-DSA 87 and ECDSA P-384 are designed to provide long-term security benefits by combining post-quantum and traditional cryptography.

**「Impact」** The addition of composite ML-DSA 87 / ECDSA p384 support in OpenSSH may lead to enhanced security for users relying on OpenSSH for secure authentication and encryption, potentially offering better protection against various threats.

**「Community Discussion」** Community members have expressed both optimism and caution regarding the addition of composite ML-DSA 87 / ECDSA p384 support, with some noting the historical precedent for distrusting new encryption technology and others highlighting potential benefits and related developments, such as Yubikey&\#x27;s PQC Beta Program.

<details><summary>References</summary>
<ul>
<li><a href="https://tproger.ru/news/openssh-dobavil-eksperimentalnye-kompozitnye-klyuchi-ssh-mldsa87">OpenSSH добавил экспериментальные композитные ключи...</a></li>
<li><a href="https://dzen.ru/a/axUkgKzEcQ_7E4EV">Открыли квантовую защиту для SSH-композиты ssh-mldsa 87 - p 384</a></li>
<li><a href="https://ftp.sjtu.edu.cn/pub/internet-drafts/draft-sun-ssh-composite-sigs-03.txt">ftp.sjtu.edu.cn/pub/internet-drafts/draft-sun-ssh- composite -sigs-03.txt</a></li>

</ul>
</details>

**Tags**: `#cryptography`, `#OpenSSH`, `#security`

---

<a id="item-tech-news-2"></a>
### [Anthropic and OpenAI Joint Statement on Cryptography Advances](https://www.anthropic.com/news/joint-statement-cryptography) ⭐️ 8.0/10

Anthropic and OpenAI have issued a joint statement announcing that their researchers have separately discovered weaknesses in some internet cryptography, specifically in the underlying mathematics of elliptic curve key security. These weaknesses have always existed and do not affect NIST&\#x27;s post-quantum standards, but the companies support accelerating the transition to post-quantum cryptography. The exact methods and timelines of the discoveries will not be publicly disclosed.

hackernews · aghuang · Dec 5, 17:22 · [Discussion](https://news.ycombinator.com/item?id=50775641)

**「Background」** The discovery of weaknesses in elliptic curve cryptography is significant because it is a widely used method for securing online communications. The US government has already called for a transition to post-quantum cryptography, which relies on different mathematical principles and is not affected by the discovered weaknesses.

**「Impact」** The discovery may impact the security of online communications, particularly those relying on elliptic curve cryptography, and could lead to a faster transition to post-quantum cryptography. Anthropic and OpenAI have already begun migrating their systems to post-quantum cryptography, with a planned completion date of the first half of 2027.

**「Community Discussion」** Some community members, such as bawolff, have expressed concerns about the secrecy surrounding the discoveries, arguing that it may hinder defenders&\#x27; ability to make informed risk management choices. Others, like GrantMoyer, have pointed out the potential contradictions in the companies&\#x27; statements regarding the restriction of access to the findings and the potential benefits of secrecy.

**Tags**: `#cryptography`, `#elliptic curve`, `#AI security`

---

<a id="item-tech-news-3"></a>
### [The Bitter Lesson for Agent Memory](https://hatchery.build/blog/the-bitter-lesson-for-agent-memory) ⭐️ 8.0/10

An essay on the bitter lesson for agent memory has sparked significant discussion on the importance of preserving information and effective memory design in machine learning systems. The discussion emphasizes the need to preserve information and not throw it away until absolutely necessary. The author of the essay frames memory as information that reduces uncertainty in the future, which is updated through interactions and experiences. The essay has generated insightful comments from experts, highlighting the complexity of memory design and the need for a principled approach.

hackernews · tosh · Dec 6, 00:06 · [Discussion](https://news.ycombinator.com/item?id=50779419)

**「Background」** The concept of agent memory is crucial in machine learning systems, as it enables agents to learn from experiences and make informed decisions. Effective memory design is essential to ensure that agents can preserve and utilize relevant information, reducing uncertainty and improving performance.

**「Impact」** The discussion on the bitter lesson for agent memory may lead to a re-evaluation of memory design principles in machine learning systems, with a focus on preserving information and reducing uncertainty. This could result in the development of more effective and efficient memory systems, ultimately improving the performance of machine learning models.

**「Community Discussion」** Commenters, including the author of the essay, have shared their insights and experiences on agent memory design, highlighting the importance of preserving information and avoiding unnecessary data transformation. For example, one commenter shared their approach to using a markdown file as a router to internals and goal description, which gets updated at every task boundary and on retrospectives.

**Tags**: `#Artificial Intelligence`, `#Machine Learning`, `#Agent Memory`

---

<a id="item-tech-news-4"></a>
### [Claude Controls $100 Drone](https://oleksgorpynich.com/blog/claude-drone) ⭐️ 8.0/10

A $100 drone was controlled by Claude, a language model, demonstrating the potential of AI in autonomy and navigation. The drone&\#x27;s control loop, although slower than ideal, showcases the ability of a widely available language model to achieve complex navigation tasks with a low-cost drone. This development has sparked discussions on the implications and comparisons to past DARPA challenges and industry developments.

hackernews · oleksg · Dec 5, 23:13 · [Discussion](https://news.ycombinator.com/item?id=50778976)

**「Background」** The concept of using language models like Claude to control drones is part of a growing field of physical AI, where large language models can be advantageous if trained at scale on general knowledge. Earlier developments, such as the SubT Subterranean Challenge in 2020, have explored the use of autonomous robots for navigation and exploration. Horizon&\#x27;s earlier digests have also reported on the potential of AI in autonomy and navigation, including the use of AI models for drone control.

**「Impact on Autonomy and Navigation」** The successful control of a $100 drone by Claude, a language model, demonstrates a significant development in autonomy and AI-powered drone control, which may lead to increased use of AI in navigation and autonomy, potentially disrupting the industry and sparking new developments in areas like object detection and autonomous mobile robots.

**「Community Discussion」** Commenters have drawn comparisons to past DARPA challenges, such as the SubT Subterranean Challenge, and noted the significant reduction in cost and complexity achieved by using a language model like Claude. Others have discussed the potential benefits and limitations of using specialized models in the short term, highlighting the trade-offs between generality and performance.

<details><summary>References</summary>
<ul>
<li><a href="https://arxiv.org/html/2601.15486v1">A Universal Large Language Model - Drone Command and Control ...</a></li>
<li><a href="https://arxiv.org/abs/2601.15486">[2601.15486] A Universal Large Language Model -- Drone ... Can AI Models Like Claude Control Drones? Capabilities, Risks ... AI Drone Control: Can Claude Follow You? Drone-Bench ... Claude Flies a $100 Drone in Hobbyist Proof of Concept Build a Drone Flight Controller Using AI MCP + Claude ... 2026-1_Gesture-Drone-Control/CLAUDE.md at master - GitHub</a></li>
<li><a href="https://joshthompson.co.uk/ai/claude-drone-control-capabilities-risks-uk-regulations-2025/">Can AI Models Like Claude Control Drones? Capabilities, Risks ...</a></li>
<li><a href="https://medium.com/@nahmed3536/artificial-intelligence-and-its-applications-b1250039db47">Artificial Intelligence and its Applications | by Ahmed | Medium</a></li>
<li><a href="https://www.csis.org/analysis/ukraines-future-vision-and-current-capabilities-waging-ai-enabled-autonomous-warfare">Ukraine’s Future Vision and Current Capabilities for Waging...</a></li>
<li><a href="https://www.softserveinc.com/uk-ua/blog/ai-navigation-autonomous-mobile-robots">AI -powered navigation for autonomous mobile robots | SoftServe</a></li>

</ul>
</details>

**Tags**: `#artificial intelligence`, `#autonomy`, `#drone navigation`, `#language models`

---

<a id="item-tech-news-5"></a>
### [Cryptography Rumors and Key Size Considerations](https://www.johndcook.com/blog/2026/12/05/dlp-attack/) ⭐️ 8.0/10

A community discussion on Hacker News explores the implications of potential cryptography vulnerabilities and key size considerations, specifically rumors about elliptic curve cryptography. The discussion includes questions about why key sizes are not increased for added security and the impact of key size on encryption and decryption speed. Some commenters also reference recent research and statements from companies like Anthropic and OpenAI.

hackernews · christophetd · Dec 5, 20:59 · [Discussion](https://news.ycombinator.com/item?id=50777765)

**「Elliptic Curve Cryptography Background」** Elliptic Curve Cryptography \(ECC\) is a cryptographic technique used to improve the security of open communication networks, and it has been a subject of recent research and discussion due to potential vulnerabilities. ECC is often used to generate public and private keys and to verify ownership of assets and authorize transactions, particularly in blockchain systems. Horizon&\#x27;s earlier digests have reported on the applications, challenges, and recent advancements in ECC, including its use in securing elliptic curve cryptocurrencies against quantum attacks.

**「Impact」** The potential vulnerabilities in elliptic curve cryptography could have significant implications for security, particularly for large wallets or high-value assets, with some experts suggesting that even small wallets may not be safe if large ones are vulnerable.

**「Community Discussion」** Commenters are discussing the potential risks and implications of the rumored vulnerabilities, with some referencing recent research and statements from companies, and others speculating about the potential impact on key sizes and security levels, such as reducing the security level of 256-bit key ECC to around 80 bits.

<details><summary>References</summary>
<ul>
<li><a href="https://www.sciencedirect.com/science/article/pii/S1574013722000648">Elliptic Curve Cryptography; Applications, challenges, recent ...</a></li>
<li><a href="https://techcrunch.com/2026/12/05/openai-and-anthropic-say-newfound-cryptography-vulnerabilities-arent-an-immediate-threat/">OpenAI and Anthropic say newfound cryptography ... - TechCrunch</a></li>
<li><a href="https://arxiv.org/abs/2603.28846">[2603.28846] Securing Elliptic Curve Cryptocurrencies against ... Elliptic Curve Cryptography; Applications, challenges, recent ... Advancements in Elliptic Curve Cryptography: A Review of ... Recent Trends in Elliptic Curve Cryptography for ... What are the concerns about encryption and what secrets are ...</a></li>

</ul>
</details>

**Tags**: `#cryptography`, `#elliptic curve cryptography`, `#security`, `#software engineering`

---

<a id="item-tech-news-6"></a>
### [ECC P-256 Security Potentially Compromised](https://www.int08h.com/post/how-cooked-are-your-keys/) ⭐️ 8.0/10

The security of ECC P-256, a widely used elliptical curve cryptography algorithm, may be compromised due to a potential breakthrough in cryptography. This has sparked a community debate about the implications for encrypted data. The algorithm is used in various applications, including HTTPS, with a dedicated root CA hardcoded into every single eUICC chip for eSIM registration.

hackernews · int08h · Dec 5, 17:37 · [Discussion](https://news.ycombinator.com/item?id=50775795)

**「Elliptical Curve Cryptography Background」** Elliptical Curve Cryptography \(ECC\) is a type of public-key cryptography that is based on the difficulty of the elliptic curve discrete logarithm problem. ECC P-256 is a widely used algorithm that has been considered secure due to its resistance to certain techniques that can be used to attack RSA. However, recent developments suggest that ECC P-256 may have been compromised, sparking a debate about the implications for the security of encrypted data.

**「Impact」** If the vulnerability is confirmed, encrypted data captured today could be plausibly decrypted in the foreseeable future, effectively making secrets relied on for encryption, such as API keys or usernames and passwords sent over HTTPS, plain text once the break is exploited.

**「Community Discussion」** Commenters are debating the implications of the potential vulnerability, with some expressing surprise that ECC P-256 may be compromised while RSA 2048 remains safe, and others discussing the potential consequences for encrypted data, including the need to swap to better encryption methods.

<details><summary>References</summary>
<ul>
<li><a href="https://www.schneier.com/blog/archives/2026/12/nsa-urging-transition-to-post-quantum-cryptography.html">NSA Urging Rapid Transition to Post-Quantum... - Schneier on Security</a></li>
<li><a href="https://news.ycombinator.com/item?id=50775795">Yes, P - 256 is probably cooked | Hacker News</a></li>

</ul>
</details>

**Tags**: `#cryptography`, `#elliptical curve cryptography`, `#security`, `#NSA`

---

<a id="item-tech-news-7"></a>
### [Gaia Unveils Two-Billion-Star Map](https://www.esa.int/articles/about-us/directorates/science/gaia/gaia-unveils-two-billion-star-map-of-our-galaxy-and-beyond) ⭐️ 8.0/10

The European Space Agency&\#x27;s Gaia mission has released a two-billion-star map of the galaxy, including the discovery of Gaia BH1, the closest known black hole to Earth, approximately 1,560 light-years away but later reported as 650 light-years away. This map is a significant development in astronomy. The mission has also sparked interesting community discussion and applications.

hackernews · rexbee · Dec 6, 02:14 · [Discussion](https://news.ycombinator.com/item?id=50780204)

**「Background」** The Gaia mission is an European Space Agency \(ESA\) space astrometry mission, which aims to create a highly accurate 3D map of the Milky Way galaxy. The mission has been releasing data periodically, with this two-billion-star map being one of its most significant releases.

**「Impact」** The release of this two-billion-star map will have a significant impact on the field of astronomy, enabling scientists to study the galaxy in unprecedented detail. It will also lead to the development of new applications, such as improved star maps and exoplanet detection.

**「Community Discussion」** Community members are discussing the implications of the Gaia mission&\#x27;s discoveries, including the closest known black hole to Earth. Some members are also using the Gaia data to develop new applications, such as a starmap that covers the initial 150 parsecs around Earth.

**Tags**: `#astronomy`, `#space exploration`, `#data visualization`

---

<a id="item-tech-news-8"></a>
### [Intel Confirms Hyper-Threading Bug in Multiple Core CPU Generations](https://www.notebookcheck.net/Intel-finds-Hyper-Threading-bug-affecting-multiple-Core-CPU-generations-but-has-no-fix-for-it.1468434.0.html) ⭐️ 8.0/10

Intel has confirmed a Hyper-Threading hardware bug affecting multiple generations of Core CPU processors, including 12th, 13th/14th gen Core and initial Core Ultra and some Core Ultra 200U series processors. The bug causes one logical thread to delay instruction execution of another on the same physical core under specific microarchitectural conditions when Hyper-Threading is enabled. Currently, there is no fix available for this issue.

telegram · zaihuapd · Dec 5, 11:23

**「Background」** Hyper-Threading is a technology used by Intel to improve CPU performance by allowing multiple threads to run on a single physical core. This bug affects the functionality of Hyper-Threading, leading to potential performance issues in certain conditions.

**「Impact」** The bug may cause performance issues for users of affected Intel Core processors, particularly in applications that rely heavily on multi-threading. However, the exact performance impact is not yet disclosed by Intel.

**Tags**: `#Intel`, `#Hyper-Threading`, `#Hardware Defect`, `#CPU`

---

<a id="item-tech-news-9"></a>
### [Google Reveals AI Click Data and Source Selection](https://www.searchenginejournal.com/seo-pulse-google-ai-click-data-how-it-picks-sources/600184/) ⭐️ 7.0/10

Google has updated its Search Console to display clicks and click-through rates from AI features, including AI Overviews and AI Mode, for sites worldwide. The update also includes a new page on how Google&\#x27;s AI search features choose and link sources, using a customized Gemini model integrated with Google&\#x27;s core web ranking and quality systems. Additionally, Google has merged its Preferred Sources and Discover Follows into a single feature called Favorites, which will apply across Top Stories, Discover, and AI features in Search.

rss · Search Engine Journal · Dec 5, 13:00

**「Background」** Google&\#x27;s Search Console previously only displayed impressions from AI features, but the new update provides more detailed insights into AI-driven clicks and source selection. This change is relevant to SEO and technology professionals who want to understand how Google&\#x27;s AI features are impacting their website&\#x27;s traffic and visibility.

**「Impact」** The update will allow website owners and SEO professionals to better understand how their content is performing in Google&\#x27;s AI features and make data-driven decisions to improve their online presence. For example, they can use the new Search Console data to study pages with high click-through rates and optimize their content accordingly.

**Tags**: `#Artificial Intelligence`, `#Search Engine Optimization`, `#Technology Industry`

---
{% endraw %}
