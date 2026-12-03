# 模块演进
文件可以带版本后缀。同一模块只在原路径演进，禁止复制出 v2/v3 并行副本。历史由 Git 提交与标签保存。

## 证据与规则

输入的 MechanismEdge 只描述命题和引用。edge.assess(ledger).grade 是只读属性。所有等级均要求与对象匹配的原文定位、已记录的支持判定及非撤稿状态。review_or_secondary 单独出现只能输出 asserted_only。调用方提供的关系名称限制为 association、regulation、interaction。新 Claim 必须填 evidence_type；旧 Claim 保留原始字节供 ledger show，缺分类时不参与等级推导。应另登带定位和判定记录的新 Claim。

方向表示观察到的读出变化。功能缺失方向在比较正反证前反号。rescue_or_epistasis 的读出是有无中间节点干预时 A 对 Y 的效应差，须明确 upstream 和 effect_comparison。中介三条证据缺项、异背景、反证、支持分别报告。mediation_supported 表示满足本规则的证据组合，方法质量和研究设计仍需专业复核。

默认物种、组织、细胞和疾病/模型四项逐字段匹配，忽略大小写。edge show 和 mediation assess 允许 --rules 指向领域包的 JSON，形如 {"required":["species","disease_or_model"]}。覆盖只改变匹配维度。原文定位与判定归属由 Claim 契约独立强制。不同背景的回复只在目标背景缺该证据时导致 context_mismatch。

无效应的四类字段来自 kosmos-lite 09b1efc 的 versions/kosmos-lite-v2.0.3/SKILL.md 第 82 行。本阶段由整理者填写，有信息的阴性可以反对预期效应。测量失败、不可解释和不精确不充当反证。没有自动检查区间或质控。

## 复现

在项目根运行 .venv/bin/python -m tests.interfaces.demov1 可重印演示。运行 .venv/bin/medsci-forge --help 查看入口。source verify IDENTIFIER --offline 默认不读取缓存也不访问网络。--live 才请求提供方。source read-jats FILE IDENTIFIER 从本地 JATS 正文提取已匹配文献的 Methods/Results 段落。通过题录身份核对只登记 exists，无法获取响应时不创建代表原文的 Source。

## 第 1.1 阶段修订

物种始终参与背景比较。登记 Claim 时逐条校对 Source 已登记的片段（含来源、位置、文本和访问类型）。Phase-1 历史材料可回看；缺来源登记或缺回复结局的旧观察不充当肯定证据。证据类型缺失的旧记录不自动重分类。纯函数可用于规则演算；对真实账本的结论应从同一只读快照载入 Claim、来源和状态事件。claim status-event FILE 追加 EVT 编号事件，同层按事件时间更新视图，时间相同按追加顺序。原始 Claim 哈希保持可复核。

边评估可返回 asserted_only（二手）、associated（相关）、perturbation_supported（单向）、bidirectionally_supported（双向）、direct（直接）、direct_unsigned（直接但不能确定极性）、contested（正反并存）、contradicted（只有反证）和 insufficient_evidence（不足）。中介另有 parallel_readouts_only、partial_mediation_evidence、mediation_supported、context_mismatch、direction_inconsistent。报告列出反证和排除理由；unverified_sources 标出已采用但尚待核验的来源。符号乘积不一致作为当前规则下的方向警示；复杂背景中的多路径效应仍须科学复核。

### 事件投影与原文出处（2a-2）

读取账本时，状态事件按带时区的事件时间排序，同一时刻按入账次序处理。每个来源的存在性和片段核对各自投影，原件哈希始终可复核。正文中的 EVT、SEV 引用必须已登记。

撤稿生效后，解除须由人工审阅事件给出理由，并在 supersedes 中指向该论断当前生效的撤稿事件。错误对象或错误层的引用在写入时拒绝。针对其他有效历史事件、自动审阅或空理由的解除尝试留存，其编号出现在 ignored_events。人工身份来自录入的审阅声明。

来源登记中的旧片段及手工片段按 declared 处理。JATS 导入从原文字节提取段落并标记 extracted。source verify-passages 先校验原始字节的 SHA-256，然后在 UTF-8 文本内合并空白并逐字匹配摘录。任一缺失片段均在核查事件中以完整片段和定位留存；仅引用该片段的相关论断受此失败影响。来源存在性与摘录出处独立；即使来源已解析，全部摘录尚待核对时仍标记 provisional 和 declared_passage。片段相符只证明文本出现，论断的内容支持仍由独立审阅决定。

每个手工片段须分别被所属来源的成功核对事件覆盖，报告按来源编号和定位列出所有待核片段。创建时已标 editorial=retracted 的 Claim 没有可供 supersedes 指向的初始撤稿事件，按设计不可撤销。

### 实体与背景（2a）

使用 ledger add-entity 登记物种、标准编号、符号及同义词。物种内索引允许大小写差异；别名歧义、未登记名称保留原始文字比较，报告列入 unresolved_entity。疾病或模型的双方均有本体编号时按编号比较，有一方缺少时按文字比较。物种差异始终进入背景排除。同源信息存为独立 ResourceFact，关系等级策略不读取它。
