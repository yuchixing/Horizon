---
name: horizon-agent-analysis
description: 让外部 agent（WorkBuddy、Cursor 等）自己完成 Horizon 条目分析并注入结果，走不调用 Horizon 配置模型的 staged 流程。适用于用户要求「我自己来打分/分析」「不要调用 Horizon 的 AI provider」「把对话中已完成的分析写回日报」或需要离线验证分组与标题的场景。不适用于普通 Horizon 日报生成、只换模型后端或定时调度。
license: MIT
compatibility: 需要 shell 访问与一个 Horizon checkout；Python 3.11.5+ 及项目依赖由 uv 管理。抓取仍访问网络，但打分、过滤和渲染不需要模型凭据。Horizon MCP 可选，helper 与 MCP 共用同一 service。
---

# Horizon Agent 分析注入

由 agent 在自己的上下文中按 Horizon profile 规则分析条目，把结构化结果按条目 id 写回 staged run，再复用 Horizon 的过滤、均衡与 Markdown 渲染。这条路径**不调用 Horizon 配置的 AI provider**。

## 建立上下文

1. 从当前工作区、用户指定路径或 `HORIZON_PATH` 定位 Horizon checkout，它必须同时有 `pyproject.toml` 与 `src/mcp/service.py`。`scripts/` 与 `references/` 相对于本 skill，`profiles/`、`data/` 相对于 checkout。
2. 读取 `data/config.json`；若不存在，确认用户是否使用 `data/config.github.json` 这类模板，并在所有调用中显式传 `config_path`。不要把模板复制成正式配置除非用户明确要求。
3. 读取 `openspec` 无关；本 skill 只负责流程编排，不改业务代码。
4. 检查 `git status --short`，保留用户未提交的改动与配置中的 `${VAR}` 占位符。

## 何时使用

- 用户希望由当前 agent 按 profile 规则自己打分、写摘要或做多语言增强。
- 用户明确要求不调用 Horizon 的模型端点，或本地没有可用的 provider 凭据。
- 需要验证注入结果如何影响分组标题、配额与过滤阈值。

以下情况**不要**使用本 skill，改用 `horizon` skill 或 CLI：

- 只要求生成、读取、定时投递常规 Horizon 日报。
- 只想更换模型 provider 或 `base_url`。
- 需要背景增强（`hz_enrich_items`）或语义话题去重；这两步会调用模型。

## 固定流程

```
validate_config -> fetch_items -> get_run_stage(raw)
  -> agent 按 profile 规则分析（本上下文内完成）
  -> inject_analysis -> filter_items(topic_dedup=false) -> generate_summary
```

详细命令与恢复规则见 [pipeline](references/pipeline.md)。结果 JSON 字段、rubric 对齐与错误码见 [analysis-contract](references/analysis-contract.md)。

### 严格边界

| 禁止 | 原因 |
|---|---|
| `hz_run_pipeline` / `run_pipeline` | 固定包含 Horizon 原生 score 与 enrich，会调用模型 |
| `score_items` | 会用配置 provider 重新分析，覆盖 agent 结果 |
| `enrich_items` | 第二次模型调用；本路径直接渲染 filtered 阶段 |
| `filter_items(topic_dedup=true)` | `merge_topic_duplicates` 会再调一次模型 |
| 在注入结果里提交 `classification` | 分类必须由条目 profile 路由推导，模型外不可覆盖 |

## 执行要点

1. 用 helper 或 MCP 的 `hz_validate_config` 确认配置可读；`missing_env` 只代表环境变量检查，不影响本路径的模型调用次数。
2. `fetch_items` 返回 `run_id`。用 `get_run_stage(run_id, "raw")` 读取条目，注意 `truncated=true` 时只拿到样本，必须调大 `max_items` 或分批分析。
3. 按条目的 `profile` 读取对应 `profiles/<id>/match.md` 与 `analysis.md`，逐条产出 score（0–10）、reason、summary、tags。score 要能与 `processing.profile_settings` 里的阈值直接比较。
4. 结果数组按 id 严格对齐：id 必须来自 raw 阶段、不可重复、单次最多 1000 条。任一字段非法时整批拒绝，不会写入任何阶段。
5. 注入成功后检查返回的 `injected`、`profiles`、`score_distribution`，然后以 `topic_dedup=false` 过滤，最后从 `filtered` 阶段渲染摘要。
6. 读取生成的完整 Markdown 而不是只看 `preview`，向用户报告 run ID、条目数、分组标题、产物路径与任何抓取失败信息。

## 结果解读

- `ok: true` 只表示工具执行成功，不代表每条内容都已入选；继续看 `kept`、分组计数与 Markdown 正文。
- 未提供 artifact 时，摘要正文复用注入的 `analysis.summary`，不做翻译。需要真正的多语言正文时，在结果的 `artifacts[lang]` 中提供对应语言的标题与区块。
- 写入 scored 会自动删除 filtered / enriched / summary 产物并清理相关 meta。需要重打分时从 raw 重新注入，不要修改已落盘的 scored 文件。
- 注入失败后 raw 阶段保持不变，修正结果后可直接重试。

## MCP 等价方式

MCP server 暴露 `hz_inject_analysis(run_id, results, source_stage="raw", target_stage="scored", horizon_path=None, config_path=None)`，其余阶段使用已有的 `hz_fetch_items`、`hz_get_run_stage`、`hz_filter_items`、`hz_generate_summary`。通过 MCP 调用时必须传 `config_path`，否则工具会寻找 `data/config.json`。

## 与其他 skill 的关系

`horizon` skill 负责安装、选源、调 Profile、原生 AI 运行与调度；本 skill 只覆盖「agent 自己分析 + 注入结果」这一条路径。两者都复用 `HorizonPipelineService`，不复制业务逻辑。
