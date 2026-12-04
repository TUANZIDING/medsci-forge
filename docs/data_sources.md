# 数据来源、录制与复用边界

五个模块的入口均为 `fetch(query, transport, cache=None)`。传输函数接受地址和请求参数，返回带状态码、原始字节、采集时间和可选版本的 Response。适配器返回每次请求独立的 Result。调用方用 `Ledger.ingest(result)` 在同一事务写入 Source 与 ResourceFact。对同一个 Result 重试不会重复插入。原始字节由调用方保管，账本保存 SHA-256。

| 来源 | 请求、字段及范围 | 许可和入库决定 | 调用限制 |
|---|---|---|---|
| PubMed | ESearch 的 count、idlist；按标识回放 ESummary 可读 uid、title、fulljournalname 和 pubdate。按截止日分别检索全时段、十年、五年。综述使用 Review 标签，原创研究使用 Journal Article 排除综述、社论、评论及来信的近似筛选。 | 题录与出版商摘要的权利可能不同。本库只保留合成响应，不分发真实摘要。[NLM 数据使用说明](https://www.nlm.nih.gov/databases/download/pubmed_medline.html) | E-utilities 一般无 key 每秒 3 请求，有 key 通常每秒 10 请求。本版本每组构造六次检索，真实传输使用更保守的 0.5 秒间隔。[NCBI 使用指引](https://www.ncbi.nlm.nih.gov/books/NBK25497/) |
| Europe PMC | REST search 的 hitCount、result.id、title；用 FIRST_PDATE 和 PUB_TYPE 分开检索。开放全文通过 PMCID 和 fullTextXML 定位，使用 JATS 校验文献身份、提取结果及方法段。 | 开放获取文章逐篇适用版权人所列许可。仓库仅含合成 JATS，全文响应由调用方依据文章许可保管。[版权说明](https://europepmc.org/Copyright) | 演示仅回放首个结果页与总数，限流响应可稍后重试。未验证线上配额。[API](https://europepmc.org/RestfulWebService) |
| OmniPath | interactions 使用 commercial 许可过滤和指定整理资源。读取有向记录的 evidences.positive/negative，逐项绑定 resource、dataset、references。仅保留有 PMID 的有符号证据。 | 上游资源分别授权；请求中的许可筛选不代替再分发授权。仅入库合成 fixture。[许可与接口](https://omnipathdb.org/) | 每次一个资源和起点。429 不缓存，未实测速率上限。 |
| Open Targets | GraphQL search 查目标或疾病标识。按标识查询 approvedSymbol、疾病名、associatedTargets.rows.score，以及 homologues 的物种、类型和置信标记。 | 平台数据及其上游证据应按具体版本的许可和署名要求使用。仅存合成 GraphQL 响应。[平台许可](https://platform-docs.opentargets.org/licence) | 标识搜索首 25 项。HTTP 错误或 GraphQL errors 即使带部分 data 也按未核验处理。本地传输限定同一提供方两次请求至少相隔 0.5 秒。 |
| Human Protein Atlas | 读取官方下载并校验后的 UTF-8 TSV、来源文件和 SHA-256。读取 Gene 和 Tissue、nTPM，或 Gene 和 Cell type、按来源明确声明的 nCPM 或 nTPM，保留组织/细胞层级。 | HPA 下载数据应保留版本、来源及适用的署名要求；本库只存合成 TSV，不收录图像或原始下载包。[下载与许可](https://www.proteinatlas.org/about/download) | 离线文件读取，没有逐基因网络调用。内容哈希不符时整批未核验。 |

## 返回与限制

- `ok` 才可缓存。成功检索的零命中保留本次计数 0 和查询条件，并将来源标为 `unverified`。429、503、超时、格式错误同样标为 `unverified`，不入缓存。超时无响应体时记录空字节摘要和异常类型。
- 两个文献索引的数量分别保存。原创研究筛选依赖索引标签，仍需阅读方法判定研究设计。PubMed 的检索回包提供标识，Europe PMC 提供标识和题名；不推断未返回的摘要或题名。
- 数据库整理的证据默认只产生二手断言。报告保留待抽取 PMID，原始实验须另建经核对的 Claim。
- 真实响应均未提交。测试中的文献标识复用既有供体示例，只用于标识解析。所有统计、相互作用、表达量及实体映射均为合成数据。真实契约测试使用本地缓存，见工程线录制报告。

## 本地录制和回放

运行 `medsci-forge source fetch <adapter> <query.json> --live` 录制，省略 `--live` 时从本地缓存回放。缓存目录为 .l0-cache/。PubMed ESearch 和 ESummary 使用 eutils.ncbi.nlm.nih.gov，联系邮箱、工具名和可选 API key 只加入实际 HTTP 请求。Europe PMC 使用 www.ebi.ac.uk/europepmc/webservices/rest，OmniPath 使用 omnipathdb.org/interactions，Open Targets 通过 api.platform.opentargets.org 提交 GraphQL POST。HPA 表格只读本地文件，记录官网下载地址、实际下载日和 SHA-256。网络响应支持从 X-Data-Version 读取版本，缺失时保留空值。

Europe PMC、OmniPath 和 Open Targets 本次未核实官方规定的数值上限，使用每 0.5 秒最多一次的保守间隔。HTTP 429 和 5xx 最多尝试三次。HPA 本地读取不计网络请求。[Europe PMC](https://europepmc.org/RestfulWebService) · [OmniPath](https://omnipathdb.org/) · [Open Targets](https://platform-docs.opentargets.org/data-access/graphql-api) · [HPA](https://www.proteinatlas.org/about/download)

HPA v26.0 的组织 consensus 表使用 nTPM，单细胞类型表使用 nCPM。账本按原单位保存。下载包与解压表分别计算 SHA-256，下载日期和版本绑定到 Source.parameters。
