# MedSci Forge 第一阶段

```text
CLI ──► L1 账本 ◄── L0 五个来源适配器与录制回放
         │ 已登记的 Source、Claim
         ▼
        L2 机制边 ──► L3 候选、评分、反方意见、作者裁决
                        │
                        ▼
                    L4 实验设计 ──► L5 申请书
policy 共用规则       eval 回归评估       domain_packs 领域配置
MCP stdio 空壳（只提供握手、ping 和空工具列表）
```

L0 对 PubMed、Europe PMC、OmniPath、Open Targets 提供 HTTP 传输和本地回放，HPA 读取作者下载的表格。CLI 使用 Ledger.ingest 校验请求和原始字节，再写入来源与事实。线上契约的核验进度见工程线报告。L1 保存来源、定位片段、论断、记录指纹，并提供只追加存储与引用校验。L2 用带背景和极性的边表达关系。L3 声明候选及裁决契约。policy 已支持证据分级、方向和背景匹配。L4、L5 仍为扩展位置。当前可执行的不变量在契约和账本内。Codex 只转交输入与输出。

层间传递经验证的契约或登记编号。分值为 0–5 整数，五项独立。存储顺序为 Source → Claim → MechanismEdge → HypothesisCard；后两者通过 Python API 写入。推荐集交付前调用 Ledger.validate_recommendation；作者裁决通过 HumanDecision.matches 与完整集合比对。正文和评审接入时须逐段调用 check_text 并拒绝失败结果。

内部引用为 SRC-、CLM-、EDGE-、HYP- 加 ASCII 字母数字。外部文献标记采用 PMID 加数字、PubMed 文章链接或 DOI 字面量。PMCID、数据集、本地文件使用已登记的 SRC-ID 引用。普通数字不解释为 PMID。检查结果列出每类缺失引用，ok 表示在本账本内闭合，不代表内容经过科学核验。散列使用 SHA-256，原件取字节，契约取排序键的紧凑 UTF-8 JSON。SQLite 本地文件由操作者管理。

## 入口

在仓库根目录运行下列命令。添加操作读取相应契约的 UTF-8 JSON。show 返回记录与记录哈希。check-text 返回 0 表示引用闭合，1 表示缺失，2 表示用法或输入错误。

```sh
.venv/bin/medsci-forge --db study.sqlite ledger add-source source.json
.venv/bin/medsci-forge --db study.sqlite ledger add-claim claim.json
.venv/bin/medsci-forge --db study.sqlite ledger check-text draft.md
.venv/bin/medsci-forge --db study.sqlite ledger show CLM-example
.venv/bin/medsci-forge-mcp
```
