# Tasks

## 1. 注入数据模型与服务阶段

- [x] 1.1 在 `src/models.py` 新增 `AgentAnalysisResult`，约束 id、score(0-10)、非空 reason/summary、字符串 tags 与可选 artifact；验证方式是新增模型校验测试，覆盖合法样例、越界分数和空文本均得到预期结果。
- [x] 1.2 在 `src/mcp/service.py` 实现 `inject_analysis`：源阶段 id 匹配与重复检查、批内全量校验、从条目 profile 推导 source_override classification、写入 scored 阶段、更新 meta；验证方式是 `tests/test_mcp_inject_analysis.py` 覆盖未知 id、重复 id、非法字段、下游失效与成功写回。
- [x] 1.3 在 service 层加入单次最多 1000 条注入结果的限制；验证方式是超限批次被拒绝且没有产生任何阶段文件。

## 2. MCP 工具暴露

- [x] 2.1 在 `src/mcp/server.py` 注册 `hz_inject_analysis`，参数与 service 签名一致；验证方式是用 MCP 客户端列出工具，确认工具数由 13 增至 14，并用 fixture run 完成一次调用。

## 3. 独立 agent skill

- [x] 3.1 创建 `skills/horizon-agent-analysis/SKILL.md`，写明触发条件、fetch → 读 raw → agent 分析 → inject → `filter(topic_dedup=false)` → summary 流程，以及禁止调用 `hz_run_pipeline` / `hz_enrich_items` 的边界；验证方式是前端元数据可解析且流程步骤覆盖 spec 中所有无模型调用场景。
- [x] 3.2 创建 `skills/horizon-agent-analysis/references/analysis-contract.md` 与 `references/pipeline.md`，给出结果 JSON 示例、rubric 对齐方法和失败恢复规则；验证方式是示例 JSON 能通过 `AgentAnalysisResult` 校验。
- [x] 3.3 创建 `skills/horizon-agent-analysis/scripts/agent_ops.py`，包装 fetch、get_run_stage、inject_analysis、filter、summary，沿用 `--params` / `--params-file` / `--describe` 风格；验证方式是 `--describe` 返回真实 service 签名，且一次 staged 调用在没有 AI 凭据时完成。
- [x] 3.4 创建 `skills/horizon-agent-analysis/evals/scenarios.json`，包含 agent 分析注入的触发场景与常规 Horizon 日报等不触发场景；验证方式是 JSON 可解析且两个列表均非空。

## 4. 集成验证

- [x] 4.1 运行 `uv run --extra dev --extra twitter pytest -q`，验证新增测试与既有测试全部通过。
- [x] 4.2 用无模型调用的 staged 流程做端到端冒烟：fetch → 读 raw → 注入分析结果 → `filter(topic_dedup=false)` → summary；验证方式是生成的 Markdown 含独立的 `## AEO / GEO` 与 `## SEO` 标题，且过程中没有 provider 调用。
- [x] 4.3 运行 `openspec validate agent-analysis-injection --strict`，验证工件完整且无格式错误。

## Workflow follow-up

- 归档 change 前先让维护者复核注入结果的可信边界与 skill 文档。
- 归档后按项目约定同步主 spec。
