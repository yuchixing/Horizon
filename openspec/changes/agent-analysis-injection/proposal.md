# Proposal

## Why

Horizon 的内容打分与背景增强目前只能由配置中的 AI provider 完成，外部 agent（如 WorkBuddy）无法把自己在对话中完成的分析结果写回流水线。结果是同一份抓取数据要么重复调用模型，要么无法利用 agent 已具备的上下文与工具能力。需要一个受校验的注入入口，让 agent 分析结果直接进入现有过滤、均衡和渲染阶段，而不改变原有 provider 与调度行为。

## What Changes

- 新增 `hz_inject_analysis` MCP 工具：接收按条目 id 对齐的分析结果（score、reason、summary、tags，以及可选的多语言 artifacts），写入 staged run 的 `scored` 阶段。
- 新增 `AgentAnalysisResult` 模型：约束 score 范围、文本非空、tags 类型与 artifact 结构；写回前对整条 `ContentItem` 做 Pydantic 校验。
- 新增独立 skill `skills/horizon-agent-analysis/`：规定 fetch → 读 raw → agent 分析 → inject → `filter_items(topic_dedup=false)` → `generate_summary` 的完整流程，并说明何时不调用 Horizon 原生 AI。
- 新增独立 helper `skills/horizon-agent-analysis/scripts/agent_ops.py`：包装 fetch、get_run_stage、inject_analysis、filter、summary 等 service 方法。
- 新增测试覆盖 id 缺失/重复、越界分数、空文本、下游失效、过滤复用与摘要渲染。
- 不修改 `hz_run_pipeline`、AIProvider 枚举、配置 schema 或现有 `skills/horizon`；无 breaking change。

## Capabilities

### New Capabilities

- `agent-analysis-injection`: 外部 agent 将分析结果按条目 id 注入 Horizon staged run，并由现有过滤、均衡与渲染阶段消费的能力。

### Modified Capabilities

（无）

## Impact

- `src/models.py`：新增注入结果数据模型。
- `src/mcp/service.py`：新增 `inject_analysis` 阶段方法，复用现有 run store 与序列化逻辑。
- `src/mcp/server.py`：暴露 `hz_inject_analysis` 工具。
- `skills/horizon-agent-analysis/`：新增独立 skill、参考文档、helper 与评测场景。
- `tests/test_mcp_inject_analysis.py`：新增服务层测试。
- 现有 GitHub Actions、CLI 日报、provider 列表与 `hz_run_pipeline` 行为保持不变。
