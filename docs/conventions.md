# 模块演进
文件可以带版本后缀。同一模块只在原路径演进，禁止复制出 v2/v3 并行副本。历史由 Git 提交与标签保存。

## 证据与规则

输入的 MechanismEdge 只描述命题和引用。edge.assess(ledger).grade 是只读属性。所有等级均要求与对象匹配的原文定位、已记录的支持判定及非撤稿状态。review_or_secondary 单独出现只能输出 asserted_only。调用方提供的关系名称限制为 association、regulation、interaction。新 Claim 必须填 evidence_type；旧 Claim 保留原始字节供 ledger show，缺分类时不参与等级推导。应另登带定位和判定记录的新 Claim。

方向表示观察到的读出变化。功能缺失方向在比较正反证前反号。rescue_or_epistasis 的读出是有无中间节点干预时 A 对 Y 的效应差，须明确 upstream 和 effect_comparison。中介三条证据缺项、异背景、反证、支持分别报告。mediation_supported 表示满足本规则的证据组合，方法质量和研究设计仍需专业复核。

默认物种、组织、细胞和疾病/模型四项逐字段匹配，忽略大小写。edge show 和 mediation assess 允许 --rules 指向领域包的 JSON，形如 {"required":["species","disease_or_model"]}。覆盖只改变匹配维度。原文定位与判定归属由 Claim 契约独立强制。不同背景的回复只在目标背景缺该证据时导致 context_mismatch。

无效应的四类字段来自 kosmos-lite 09b1efc 的 versions/kosmos-lite-v2.0.3/SKILL.md 第 82 行。本阶段由整理者填写，有信息的阴性可以反对预期效应。测量失败、不可解释和不精确不充当反证。没有自动检查区间或质控。

## 复现

在项目根运行 .venv/bin/python -m tests.interfaces.demov1 可重印演示。运行 .venv/bin/medsci-forge --help 查看入口。source verify IDENTIFIER --offline 默认不读取缓存也不访问网络。--live 才请求提供方。source read-jats FILE IDENTIFIER 从本地 JATS 正文提取已匹配文献的 Methods/Results 段落。通过题录身份核对只登记 exists，无法获取响应时不创建代表原文的 Source。
