# Design

## Context

Horizon 的 staged pipeline 由 `HorizonPipelineService` 提供，`run_store` 固定使用 raw → scored → filtered → enriched 四阶段，写上游阶段会自动失效下游产物与摘要。当前 `hz_score_items`、`hz_enrich_items` 分别调用配置中的模型服务；`hz_generate_summary` 是纯模板渲染。外部 agent 若已完成分析，只能重新调用模型或绕开 Horizon，没有结构化写回入口。MCP server 与 skill helper 都直接调用同一个 service，因此新增一个 service 阶段方法即可同时服务两种入口。

## Goals / Non-Goals

**Goals:**

- 让 agent 产出的分析结果按条目 id 写回 staged run，并由现有过滤、均衡、渲染阶段消费。
- 保持批处理的原子性与结构校验，避免脏数据进入 run store。
- 提供一条不触发 Horizon 模型调用的本地编排路径。
- 以独立 skill 形式交付流程说明，不改动现有 `skills/horizon`。

**Non-Goals:**

- 不新增 AIProvider，不假设 WorkBuddy 暴露 OpenAI-compatible 端点。
- 不修改 `hz_run_pipeline`、配置 schema、GitHub Actions 或 CLI 日报的默认行为。
- 不改变语义话题去重、背景增强本身的实现，只提供绕开它们的调用方式。
- 不提供多用户并发写入或跨进程锁。

## Decisions

### 1. 注入目标固定为 scored 阶段

在 service 中新增 `inject_analysis`，把结果写入 `scored_items.json`，而不是新增 `agent` 阶段。理由：`STAGE_ORDER` 与下游失效逻辑已经围绕四阶段工作，写入 scored 后 `filter_items(source_stage="scored")` 可直接复用；新增阶段需要改 run store 常量和测试，收益不足。拒绝方案：让 agent 直接写 `raw` 阶段文件——会破坏阶段语义并绕过校验。

### 2. 薄结果模型 + 复用现有内容模型

新增 `AgentAnalysisResult`，字段为 `id`、`score`、`reason`、`summary`、`tags`、可选 `artifacts`；内部仍用 `ContentAnalysis` 与 `ContentArtifact` 校验。拒绝方案：接收完整 `ContentItem`——`ContentItem` 配置 `extra="forbid"`，且会把抓取元数据暴露给 agent 重写；拒绝方案：接收任意 JSON 字典——无法给出字段级错误。

### 3. 分类由条目 profile 路由推导

写回时从源阶段条目的 `profile` 生成 classification，方法固定为 `source_override`；条目没有 profile 时使用配置默认 profile。拒绝方案：允许 agent 提交 classification——会让注入结果绕过源配置的路由约束，并让分组标题不可预测。

### 4. 全批次先校验后写入

先完成 id 匹配、重复检查、字段校验和整条 `ContentItem` 的 Pydantic 校验，再一次性调用现有 `save_items`。未知 id、重复 id 或任一字段非法时返回字段级错误且不落盘。拒绝方案：逐条写入——部分成功后难以回滚，调用方也难以判断重试范围。批次大小上限设为 1000 条，超出直接拒绝。

### 5. MCP 工具与独立 helper 共用同一 service 方法

`src/mcp/server.py` 暴露 `hz_inject_analysis`；新 skill 自带 `scripts/agent_ops.py`，包装 fetch、get_run_stage、inject_analysis、filter、summary。两者都只调用 `HorizonPipelineService`，不复制业务逻辑。拒绝方案：修改现有 `skills/horizon`——用户要求独立交付，且现有 skill 明确声明打分与生成由配置模型完成。

### 6. AI-free 路径靠编排约定而非强制开关

skill 文档中明确规定：注入后使用 `filter_items(topic_dedup=false)`，不调用 `hz_enrich_items`，然后 `generate_summary(source_stage="filtered")`。服务层不新增模式开关，因为 `topic_dedup` 和阶段调用本身已可表达该路径；强制开关会让 service API 与现有工具语义分叉。

## Risks / Trade-offs

- [agent 分析结果只有结构校验，没有语义评审] → skill 必须要求按 profile 的 `match.md` / `analysis.md` 打分，并提供抽样检查步骤。
- [未提供 artifact 时多语言摘要复用同一段 summary] → skill 明确说明语言限制；需要真正本地化时由 agent 注入 `artifacts[lang]`。
- [调用方误用 `hz_run_pipeline` 会重新触发模型] → skill 明确禁止该路径；服务层不改 `hz_run_pipeline` 以保持兼容。
- [注入结果质量影响过滤与分组] → 写入 scored 后立即失效下游，调用方可在不重新抓取的前提下重注入并重新过滤。
- [skill 文档随仓库演进可能漂移] → 新 skill 自带参考文档与评测场景，helper 通过 `--describe` 读取当前 service 签名，不维护第二份参数 schema。
- [大批次注入占用内存或上下文] → 限制单次最多 1000 条；超出时调用方应分批 fetch/run。

## Migration Plan

这是纯增量变更，没有配置或数据迁移。上线顺序：

1. 合入 service 方法、模型、MCP 工具与测试。
2. 新增独立 skill 目录，并通过 `--describe` 验证 helper 与当前 service 签名一致。
3. 用无模型调用的 staged 流程做一次冒烟验证：fetch → 读 raw → 注入 → `filter(topic_dedup=false)` → summary。
4. 需要回滚时移除新增工具、模型、skill 与测试即可；既有 run 产物和 GitHub Actions 不受影响。

## Open Questions

（无）
