# 分析结果契约

注入工具只接受按条目 id 对齐的结构化结果。字段由 `src/models.py` 的 `AgentAnalysisResult` 强校验；`extra` 字段一律拒绝。

## 字段约束

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| `id` | string | 非空；必须存在于源阶段且批内唯一 | 取自 `get_run_stage(run_id, "raw")` 返回条目的 `id` |
| `score` | number | 0 ≤ score ≤ 10，不能是 NaN/Infinity | 与 profile 阈值直接比较 |
| `reason` | string | 非空 | 说明为什么是这个分数 |
| `summary` | string | 非空 | 无 artifact 时作为日报正文 |
| `tags` | string[] | 必填，元素为非空字符串；可为空数组 | 主题标签 |
| `artifacts` | object | 可选；键为语言代码，值为 artifact 对象 | 需要多语言正文时使用 |

artifact 对象约束：

| 字段 | 类型 | 约束 |
|---|---|---|
| `language` | string | 必须与 `artifacts` 的键一致 |
| `title` | string | 非空；渲染为条目标题 |
| `blocks` | array | 区块列表；每项含 `id`、`title`、`content`，`primary=true` 的区块作为首段正文 |
| `sources` | array | 来源列表；每项含 `id`、`title`、`url` |

不允许提交 `classification`、`processing`、`metadata` 等字段。分类由源条目的 `profile` 推导，方法固定为 `source_override`；条目没有 profile 时用配置中的 `processing.default_profile`。

## 最小示例

```json
[
  {
    "id": "rss:aeo-geo:1",
    "score": 8.5,
    "reason": "直接讨论生成式搜索引用机制，且给出可复现的观测数据",
    "summary": "该文给出 AI 答案引擎引用来源的实测方法。",
    "tags": ["GEO", "引用"]
  },
  {
    "id": "rss:seo:2",
    "score": 7.0,
    "reason": "聚焦索引与抓取预算，属于传统 SEO 范畴",
    "summary": "该文分析大规模站点的抓取预算分配。",
    "tags": ["SEO", "索引"]
  }
]
```

## 带多语言 artifact 的示例

```json
[
  {
    "id": "rss:aeo-geo:1",
    "score": 9.0,
    "reason": "高相关，含可迁移的 llms.txt 实践",
    "summary": "English analysis of llms.txt adoption.",
    "tags": ["AEO", "llms.txt"],
    "artifacts": {
      "zh": {
        "language": "zh",
        "title": "llms.txt 采用现状",
        "blocks": [
          {
            "id": "overview",
            "title": "概览",
            "content": "作者统计了公开站点对 llms.txt 的采用情况。",
            "primary": true
          }
        ],
        "sources": [
          {
            "id": "s1",
            "title": "原始文章",
            "url": "https://example.com/article"
          }
        ]
      }
    }
  }
]
```

生成中文摘要时，上面的 `zh` artifact 会替代 `summary` 成为正文；生成英文摘要时若没有 `en` artifact，则回退到 `summary` 原文，不会自动翻译。

## 评分对齐

1. 读取条目 `profile`，再读 `profiles/<profile>/match.md` 判断是否属于该 profile 的关注范围。
2. 按 `profiles/<profile>/analysis.md` 的维度打分；分数要能直接和 `data/config.json` 中 `processing.profile_settings.<profile>.threshold` 比较。
3. AEO/GEO 与 SEO 的边界：AI 答案引擎可见性、引用、llms.txt 归 `aeo-geo`；传统排名、抓取、索引、Core Web Vitals、外链归 `seo`。
4. 抽样复核：注入前至少检查分数最高与最低的两条，确认 reason 与分数一致。

## 错误码

| code | 含义 | 处理 |
|---|---|---|
| `HZ_INVALID_ANALYSIS` | 字段级校验失败，`details.fields` 给出 `index`、`loc`、`type` | 修正对应下标的字段后整批重试 |
| `HZ_UNKNOWN_ITEM_ID` | id 不在源阶段 | 重新读取 raw 阶段，检查 `truncated` |
| `HZ_DUPLICATE_ITEM_ID` | 同一 id 提交多次 | 去重后重试 |
| `HZ_DUPLICATE_SOURCE_ID` | 源阶段本身有重复 id | 重新抓取，不要手工改阶段文件 |
| `HZ_BATCH_TOO_LARGE` | 超过 1000 条 | 分批注入；每批仍从 raw 读取 |
| `HZ_INVALID_STAGE` | `target_stage` 不是 `scored` | 使用默认目标阶段 |
| `HZ_INVALID_INPUT` | `results` 不是数组，或源/目标阶段相同 | 修正调用参数 |
