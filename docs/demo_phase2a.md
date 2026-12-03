# 第 2a 阶段离线演示

所有响应和实体映射均为合成 fixture。标识符仅用于格式回放。

在项目根目录执行 `.venv/bin/python -m tests.interfaces.sourcesv1` 可重建以下 SQLite 回读结果。

| 来源 | Source 数 | ResourceFact 数 | 入账的事实类型 |
|---|---:|---:|---|
| PubMed | 6 | 12 | bibliography, literature_count |
| Europe PMC | 6 | 12 | bibliography, literature_count |
| OmniPath | 1 | 1 | curated_interaction |
| Open Targets | 1 | 4 | disease, orthology, target, target_disease_association |
| Human Protein Atlas | 1 | 1 | expression |

仅数据库整理证据时，边等级为 `asserted_only`，待抽取队列有 1 个 PMID。
OmniPath 生成的 curated Claim 引用 declared 片段，默认为 provisional；对原始响应执行 verify-passages 并通过后，才会去掉该片段的暂定标记。

同物种符号匹配后的等级为 `perturbation_supported`。异物种记录的排除原因为 `context_mismatch:species`。
