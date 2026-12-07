# Spec Delta

## Purpose

让外部 agent 在自有上下文中完成内容分析后，将结构化结果按条目 id 写回 Horizon 的分阶段运行，并复用现有过滤、配额与渲染行为，避免重复调用已配置的模型服务。

## ADDED Requirements

### Requirement: 按条目 id 注入分析结果

系统 SHALL 提供名为 `hz_inject_analysis` 的工具，将外部 agent 提交的分析结果按条目 id 写入指定源阶段中已存在的条目。批次中每个 id MUST 在源阶段唯一存在；任一条目 id 未知或重复时，系统 MUST 拒绝整个批次且不修改任何阶段产物。

#### Scenario: 全部 id 匹配且唯一

- **WHEN** agent 提交的结果列表中每个 id 都对应源阶段中的一个条目，且没有重复 id
- **THEN** 系统将这些结果写入目标阶段，并返回注入条目数、源阶段、目标阶段和产物路径

#### Scenario: 存在未知或重复 id

- **WHEN** 结果列表中存在源阶段不存在的 id，或同一 id 出现多次
- **THEN** 系统拒绝整个批次、不写入目标阶段，并返回标识该问题的错误信息

### Requirement: 注入结果字段校验

每条注入结果 MUST 包含数值型 score（0 到 10，含边界）、非空 reason、非空 summary 和字符串数组 tags。可选的多语言 artifact MUST 包含语言标签、非空标题、区块列表和来源列表。校验失败时系统 MUST 返回字段级错误，而不是静默使用默认值。

#### Scenario: 字段合法

- **WHEN** 所有结果的 score、reason、summary、tags 以及可选 artifact 均满足约束
- **THEN** 系统接受该批次并将其写入目标阶段

#### Scenario: 分数越界或文本为空

- **WHEN** 任一结果的 score 小于 0、大于 10，或 reason/summary 为空字符串
- **THEN** 系统拒绝该批次并返回指明字段位置与错误类型的错误信息

### Requirement: 分类由条目来源路由推导

系统 MUST 从条目自身的 profile 路由推导注入结果的 classification，记为来源覆盖；agent MUST NOT 通过注入结果自行指定 classification 方法。未携带 profile 路由的条目 MUST 使用配置中的默认 profile。

#### Scenario: 条目已指定 profile

- **WHEN** 源阶段条目的 profile 为 `aeo-geo`，agent 注入了分析结果
- **THEN** 写入目标阶段的条目 classification 为 `aeo-geo`，方法为来源覆盖

#### Scenario: 条目未指定 profile

- **WHEN** 源阶段条目没有 profile 路由，agent 注入了分析结果
- **THEN** 写入目标阶段的条目 classification 使用配置的默认 profile

### Requirement: 写入目标阶段使下游产物失效

系统写入目标阶段后 MUST 使该阶段之后的过滤、增强和摘要产物失效，并 MUST NOT 修改源阶段内容。调用方 SHALL 能够保留源阶段并在校验失败后重试注入。

#### Scenario: 注入成功后继续过滤

- **WHEN** 注入结果写入 scored 阶段
- **THEN** 系统移除已有的 filtered、enriched 和 summary 产物，源阶段内容保持不变

#### Scenario: 校验失败后重试

- **WHEN** 批次因字段校验失败被拒绝，调用方修正后重新提交
- **THEN** 系统使用未被修改的源阶段完成重试，且不遗留前一次失败写入的产物

### Requirement: 无模型调用的编排路径可用

调用方 SHALL 能够在不调用 Horizon 配置模型服务的前提下完成生成：先注入分析结果，再以关闭话题去重的方式过滤，最后渲染摘要。该路径 MUST NOT 自动执行背景增强阶段。

#### Scenario: 关闭话题去重后过滤

- **WHEN** 调用方在注入完成后以 `topic_dedup=false` 执行过滤
- **THEN** 过滤阶段仅使用注入的分数和分类，不发起模型调用

#### Scenario: 跳过背景增强直接渲染

- **WHEN** 调用方不执行背景增强而直接生成摘要
- **THEN** 系统使用注入的分析结果渲染 Markdown，且不发起模型调用

### Requirement: 摘要渲染消费注入结果

摘要渲染 MUST 在存在对应语言的 artifact 时优先使用该 artifact，否则使用注入的 analysis.summary。分组标题 MUST 由注入后条目的 classification profile 决定，且 MUST 遵循配置的 profile 顺序。

#### Scenario: 未提供 artifact

- **WHEN** 注入结果只包含 score、reason、summary、tags，调用方生成中文摘要
- **THEN** 条目正文使用注入的 summary，分组标题使用 profile 显示名

#### Scenario: 提供多语言 artifact

- **WHEN** 注入结果包含目标语言的 artifact，调用方生成该语言摘要
- **THEN** 条目正文使用 artifact 的标题与区块内容，而不是 analysis.summary
