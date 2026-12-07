# Agent 驱动的 staged 流程

## 接口与路径

用 `scripts/agent_ops.py` 调用 Horizon 的 `HorizonPipelineService`。操作名与参数直接来自 service 方法签名；`--describe` 读取当前安装版本的真实签名，不维护第二份 schema。

```bash
uv run python skills/horizon-agent-analysis/scripts/agent_ops.py inject_analysis --describe
uv run python skills/horizon-agent-analysis/scripts/agent_ops.py fetch_items --params '{"hours":24,"sources":["rss","github"]}'
```

参数也可放在 UTF-8 JSON 文件里：`--params-file /absolute/params.json`。checkout 默认从 `HORIZON_PATH` 或脚本所在目录向上发现，也可用 `--horizon-path` 指定。默认 run store 是 `<checkout>/data/mcp-runs`，`--runs-root` 可覆盖；后续调用必须使用同一个 store。

配置路径规则：

- 有 `data/config.json` 时可以省略 `config_path`。
- 使用 `data/config.github.json` 等模板时，每个需要配置的调用都要显式传 `config_path`。
- 带 `run_id` 的调用若未指定 `config_path`，helper 会从 run meta 自动恢复；显式值优先。

## 逐步执行

| 步骤 | helper 操作 | 需要检查的结果 |
|---|---|---|
| 1. 配置检查 | `validate_config` | `missing_env`、`warnings`、`unknown_sources`；env 缺失不妨碍本路径 |
| 2. 抓取 | `fetch_items` | `run_id`、`fetched`、`fetch_status`、`fetch_report` |
| 3. 读原始条目 | `get_run_stage` | `count`、`truncated`；为 true 时调大 `max_items` |
| 4. 注入分析 | `inject_analysis` | `injected`、`profiles`、`score_distribution`、`artifact` |
| 5. 过滤 | `filter_items` | `kept`、分组计数；必须传 `topic_dedup=false` |
| 6. 渲染 | `generate_summary` | `summary_path`、`items_used`；随后用 `get_run_summary` 读全文 |

第 3 步之后、第 4 步之前，由 agent 在自己的上下文里按 profile 规则完成分析，产出 [analysis-contract.md](analysis-contract.md) 定义的 JSON 数组。把这个数组写入 `--params-file` 的 `results` 字段，避免 shell 转义问题。

```json
{
  "run_id": "RUN_ID",
  "results": [],
  "source_stage": "raw",
  "config_path": "data/config.github.json"
}
```

```bash
uv run python skills/horizon-agent-analysis/scripts/agent_ops.py inject_analysis --params-file /absolute/inject-params.json
uv run python skills/horizon-agent-analysis/scripts/agent_ops.py filter_items --params '{"run_id":"RUN_ID","topic_dedup":false}'
uv run python skills/horizon-agent-analysis/scripts/agent_ops.py generate_summary --params '{"run_id":"RUN_ID","language":"zh","source_stage":"filtered"}'
```

MCP 等价工具：`hz_validate_config`、`hz_fetch_items`、`hz_get_run_stage`、`hz_inject_analysis`、`hz_filter_items`、`hz_generate_summary`、`hz_get_run_summary`。MCP server 没有 helper 的 meta 恢复能力，调用时显式传 `config_path`。

## 为什么这条路径不调用模型

| 阶段 | 调用内容 | 模型 |
|---|---|---|
| `inject_analysis` | 写入 agent 提供的 score/reason/summary/artifacts | 无 |
| `filter_items(topic_dedup=false)` | 阈值过滤 + 均衡配额 | 无 |
| `generate_summary` | 模板渲染 | 无 |

不要调用 `run_pipeline`、`score_items`、`enrich_items`，也不要把 `topic_dedup` 设为 true。语义话题去重与背景增强都需要 Horizon 配置模型。

## 失败与恢复

| 情况 | 处理 |
|---|---|
| 注入返回 `HZ_INVALID_ANALYSIS` | 按 `details.fields[].index` 修正结果；raw 阶段未变，可整批重试 |
| 未知 id / 重复 id | 重新读取 raw，确认 `truncated` 为 false，再按唯一 id 生成结果 |
| 超过 1000 条 | 分批注入；每批都从同一个 raw 阶段读取 |
| 过滤后没有条目 | 检查阈值、`score_distribution` 与分组配额；降低分数不能绕过阈值，只能重新注入更合理的分数 |
| 摘要缺少分组标题 | 检查条目的 `profile` 与 `digest.profile_order`，以及注入时的 `profiles` 返回值 |
| 需要重做分析 | 从 raw 重新注入；写 scored 会自动删除 filtered / enriched / summary |

`ok: true` 只表示调用成功。必须读取完整 Markdown、分组标题和原始链接后再向用户交付。抓取阶段的部分失败要单独报告，不能用注入成功掩盖。

## 多语言

- 未注入 artifact：所有语言都复用 `analysis.summary` 原文。
- 注入 `artifacts[zh]`：中文正文使用该 artifact 的标题与区块；其他语言若没有对应 artifact 仍回退到 summary。
- 语言代码必须与 artifact 内的 `language` 完全一致，否则整批校验失败。
