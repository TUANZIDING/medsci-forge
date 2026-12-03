# 迁移清单

VeriBench 快照 75b16df。下表逐文件静态读取源码、顶层定义和静态导入。外部依赖列含可选 Python 导入；外部程序、动态导入及服务要在迁移时复核。测试路径相对于 tests/，对应关系来自实际 import，未追踪间接测试。此清单未执行供体代码。

| src 下模块 | 目标层 | 处理 | 源码职责或入口与选择理由 | 外部依赖 | 现有直接测试 |
|---|---|---|---|---|---|
| src/__init__.py | — | 弃用 | Keep interpreter and renderer caches outside scientific workspaces.；导入包时无需改变全局缓存 | 无静态第三方导入 | 未定位直接引用 |
| src/kosmos_cycle.py | cli | 重写 | fixture_response, initial_branches, validate_batch, explore, publish, run_single_cycle, dry_run；替换旧流程状态机 | httpx, pandas | test_kosmos_cycle.py, test_lit_expansion.py, test_lit_worker.py, test_mcp_server.py |
| src/mcp_server.py | mcp | 重写 | VeriBench（验台） local stdio tools for isolated medical research workspaces.；宿主仅调用内核 | mcp | test_doi_verification.py, test_lit_expansion.py, test_lit_sources.py, test_logic_blueprint.py, test_mcp_server.py, test_nsfc_rigor.py, test_pre_exp_ingestion.py, test_proposal_auditor.py, test_story_and_style_guard.py, test_visualization.py, 结构化验收v11.py |
| src/schemas.py | l1_ledger | 重写 | normalize_doi, evidence_identifiers, Contract, Provenance, Claim, PmidCheckResult, DoiCheckResult, DoiReport, ValidationReport, Scores, TaggedEvidence；替换旧文件引用和回执格式 | pydantic, typing_extensions | test_discovery_rigor.py, test_doi_verification.py, test_kosmos_cycle.py, test_logic_blueprint.py, test_nsfc_rigor.py, test_peer_review.py, test_proposal_auditor.py, test_proposal_renderer.py, test_story_and_style_guard.py, test_user_anchor.py, test_verify_claims.py, test_wetlab_designer.py, 结构化验收v11.py |
| src/visualization/ai_figure_adapter.py | l5_proposal | 改造后迁 | Explicit opt-in extension point. The native renderer makes no model requests.；对接新版标书与图件输入 | dotenv | test_visualization.py |
| src/visualization/bio_icons.py | l5_proposal | 改造后迁 | Local, editable SVG icons. Custom icons use the same passive primitive subset.；对接新版标书与图件输入 | 无静态第三方导入 | test_visualization.py |
| src/visualization/cohorts.py | l5_proposal | 改造后迁 | Paired volcano and individual-expression panels bound to archived cohort evidence.；对接新版标书与图件输入 | matplotlib, numpy, pandas, scipy, statsmodels | test_proposal_auditor.py, test_visualization.py |
| src/visualization/drawio_exporter.py | l5_proposal | 改造后迁 | Translate figure coordinates into movable mxGraph groups, labels and connectors.；对接新版标书与图件输入 | 无静态第三方导入 | test_visualization.py |
| src/visualization/heatmap_plot.py | l5_proposal | 改造后迁 | Sample-annotated heatmap for an explicitly selected expression matrix.；对接新版标书与图件输入 | marsilea, matplotlib, numpy, pandas | test_visualization.py |
| src/visualization/mechanism_diagram.py | l5_proposal | 改造后迁 | Compose anatomical microenvironments with independently editable causal overlays.；对接新版标书与图件输入 | 无静态第三方导入 | test_visualization.py |
| src/visualization/mermaid_gantt.py | l5_proposal | 改造后迁 | Relative-month schedules and participant flow, with editable Mermaid sources.；对接新版标书与图件输入 | matplotlib | test_visualization.py |
| src/visualization/omics_plots.py | l5_proposal | 改造后迁 | Render all panels from the same contrast tables used by the report.；对接新版标书与图件输入 | matplotlib, numpy, pandas, scipy, sklearn | test_dual_discovery.py |
| src/visualization/outlines.py | l5_proposal | 改造后迁 | Outline native SVG labels using the same installed CJK fallback chain as the plotter.；对接新版标书与图件输入 | matplotlib | test_visualization.py |
| src/visualization/pre_exp_panels.py | l5_proposal | 改造后迁 | Compose registered experimental images and individual observations without image enhancement.；对接新版标书与图件输入 | PIL, matplotlib, numpy, resvg_py | 未定位直接引用 |
| src/visualization/restyle_adapter.py | l5_proposal | 改造后迁 | Opt-in image edits of the unlabelled anatomy layer, preserving local annotations.；对接新版标书与图件输入 | PIL, dotenv, httpx, numpy, resvg_py | test_visualization.py |
| src/visualization/roadmap_diagram.py | l5_proposal | 改造后迁 | Four-column experimental roadmap with editable, addressable stages and junctions.；对接新版标书与图件输入 | 无静态第三方导入 | test_visualization.py |
| src/visualization/routing.py | l5_proposal | 改造后迁 | Select evidence-backed companion figures for an open proposal draft.；对接新版标书与图件输入 | 无静态第三方导入 | test_logic_blueprint.py, test_proposal_auditor.py, test_visualization.py |
| src/visualization/style.py | l5_proposal | 改造后迁 | Publication palettes, portable fonts and width-aware bilingual typography.；对接新版标书与图件输入 | matplotlib | test_visualization.py |
| src/visualization/style_tokens.py | l5_proposal | 改造后迁 | Shared publication typography, palettes and figure routing.；对接新版标书与图件输入 | 无静态第三方导入 | 未定位直接引用 |
| src/visualization/underlay_compositor.py | l5_proposal | 改造后迁 | Replace the anatomy layer while preserving all authored vector annotations.；对接新版标书与图件输入 | PIL | test_visualization.py |
| src/visualization/visual_critic.py | eval | 改造后迁 | Deterministic figure inspection, local rasterization and audited publication.；绑定评价输入及来源 | PIL, matplotlib, numpy, resvg_py | test_dual_discovery.py, test_logic_blueprint.py, test_proposal_auditor.py, test_visualization.py |
| src/visualization/volcano_plot.py | l5_proposal | 改造后迁 | Editable differential-expression figures and their evidence-linked captions.；对接新版标书与图件输入 | adjustText, matplotlib, numpy, pandas | test_proposal_auditor.py, test_visualization.py |
| src/workers/biomni_adapter.py | l0_adapters | 改造后迁 | is_biomni_available, BiomniUnavailable, BiomniAdapter；统一返回来源或输入契约 | 无静态第三方导入 | test_data_worker.py, test_kosmos_cycle.py |
| src/workers/causal_omics.py | l2_mechanism | 改造后迁 | Rank receiver footprints and source-backed donor hypotheses on observed contrasts.；逐边追踪来源，剥离领域常量 | httpx, numpy, pandas, scipy, statsmodels | test_dual_discovery.py |
| src/workers/cohorts.py | l0_adapters | 改造后迁 | Find candidate GEO series for a separate, sample-level replication analysis.；统一返回来源或输入契约 | httpx, pandas | test_discovery_rigor.py, test_pathway_activity.py |
| src/workers/contracts/overlayv1.py | l1_ledger | 改造后迁 | Detached, reproducible attestations for frozen non-diagnostic cohort overviews.；替换旧文件引用和回执格式 | PIL, langgraph, numpy, pandas, resvg_py | test_dual_discovery.py, test_proposal_auditor.py |
| src/workers/contracts/v1.py | l1_ledger | 改造后迁 | Validated statistical inputs, tested universes and diagnostic receipts.；替换旧文件引用和回执格式 | numpy, pandas | properties/统计契约v1.py, test_dual_discovery.py, test_proposal_auditor.py |
| src/workers/data_worker.py | l0_adapters | 改造后迁 | snapshot_renderer, screening_notes, DataWorker, matrix_run, geo_sample_metadata, geo_family_metadata；统一返回来源或输入契约 | GEOparse, numpy, pandas | test_data_worker.py, test_pathway_activity.py, test_proposal_auditor.py, 结构化验收v11.py |
| src/workers/editorial_guard.py | l1_ledger | 改造后迁 | Classify notices *about* this work, preserving relation direction.；替换旧文件引用和回执格式 | 无静态第三方导入 | test_lit_cache_editorial_xlsx.py |
| src/workers/fulltext_reader.py | l0_adapters | 第 1 阶段已迁 JATS 身份校对与段落定位 | Locate a paper by identifier and save attributable Methods/Results excerpts.；统一返回来源或输入契约 | httpx, lxml, pypdf；Europe PMC、OpenAlex、NCBI BioC 与 PMC ID Converter | test_fulltext_reader.py |
| src/workers/gene_hpa_checker.py | l0_adapters | 改造后迁 | Resolve gene identity before looking up human tissue-level measurements.；统一返回来源或输入契约 | httpx；Human Protein Atlas、MyGene | test_gene_hpa_checker.py |
| src/workers/lit_cache.py | l0_adapters | 第 1 阶段已迁成功响应 TTL 缓存 | Short-lived cache of successful public provider responses.；统一返回来源或输入契约 | 无静态第三方导入 | test_lit_cache_editorial_xlsx.py |
| src/workers/lit_exporter.py | l5_proposal | 改造后迁 | export_verified；导出前按账本校验引用 | openpyxl | test_lit_cache_editorial_xlsx.py |
| src/workers/lit_worker.py | l0_adapters | 改造后迁 | text_of, articles, LitWorker, topic_concepts, word_set, literature_score, requests_for, PubMedSession, article_cache, expand_literature_pool, evidence；统一返回来源或输入契约 | dotenv, httpx, paperqa；NCBI E-utilities | test_doi_verification.py, test_lit_cache_editorial_xlsx.py, test_lit_expansion.py, test_lit_sources.py, test_lit_worker.py |
| src/workers/localrecords.py | l1_ledger | 改造后迁 | Match user-supplied literature and grant exports locally; no network lookups.；替换旧文件引用和回执格式 | 无静态第三方导入 | test_novelty_checker.py |
| src/workers/multi_source_lit.py | l0_adapters | 改造后迁 | Concurrent literature discovery; identifier verification is performed before admission.；统一返回来源或输入契约 | httpx；Europe PMC、OpenAlex、Crossref、Clarivate WoS、Elsevier Embase/Scopus | test_multi_source_lit.py, test_novelty_checker.py |
| src/workers/novelty_checker.py | l3_hypothesis | 改造后迁 | All-period prior-art searches. Provider counts are never added across indexes.；接入候选集合及证据契约 | httpx；Europe PMC、OpenAlex | test_discovery_rigor.py, test_novelty_checker.py |
| src/workers/omics_discovery.py | eval | 改造后迁 | Run-local discovery on one independent subject per column of a feature matrix.；绑定评价输入及来源 | anndata, gseapy, httpx, numpy, pandas, pydeseq2, scipy, sklearn, statsmodels | properties/统计契约v1.py, test_discovery_rigor.py, test_dual_discovery.py, test_proposal_auditor.py |
| src/workers/pathway_activity.py | l2_mechanism | 改造后迁 | Small human transcriptional footprints for within-cohort exploratory comparisons.；逐边追踪来源，剥离领域常量 | numpy, scipy, statsmodels | test_pathway_activity.py |
| src/workers/pathway_translation.py | l2_mechanism | 改造后迁 | Curated directed interactions and disease-specific human target evidence.；逐边追踪来源，剥离领域常量 | httpx；OmniPath、Open Targets | test_discovery_rigor.py, test_pathway_translation.py |
| src/workers/proteomics_parser.py | l0_adapters | 改造后迁 | Convert vendor protein-group exports to a gene by independent-sample matrix.；统一返回来源或输入契约 | numpy, pandas | test_dual_discovery.py |
| src/workers/supp_table_extractor.py | l0_adapters | 改造后迁 | Extract tabular supplement data with sheet/page provenance.；统一返回来源或输入契约 | docling, docx, openpyxl, pdfplumber | test_dual_discovery.py |
| src/workflow/constraint_profiles.py | l4_wetlab | 改造后迁 | Shared laboratory questionnaire, validated presets and scoped persistence.；按领域加载实验约束 | 无静态第三方导入 | test_constraint_profiles.py |
| src/workflow/discovery.py | l3_hypothesis | 改造后迁 | Validate candidate evidence against the current run, before sealing Gate 1.；接入候选集合及证据契约 | 无静态第三方导入 | test_dual_discovery.py |
| src/workflow/docx_exporter.py | l5_proposal | 改造后迁 | inline_parts, plain_text, publication_blocks, canonical_word_binding, export_docx, audit_figure_layout, read_word, export_pair, verify_clean；导出前按账本校验引用 | docx | test_docx_exporter.py, test_doi_verification.py, test_logic_blueprint.py, test_proposal_auditor.py, test_proposal_renderer.py, test_visualization.py |
| src/workflow/graph.py | cli | 重写 | init_node, kosmos_loop_node, ready, hypothesis_synthesis_node, current_hash, strict_peer, require_approval, wetlab_design_loop_node, stopped, proposal；替换旧流程状态机 | langgraph, langsmith | conftest.py, test_discovery_rigor.py, test_dual_discovery.py, test_lit_expansion.py, test_logic_blueprint.py, test_peer_review.py, test_proposal_auditor.py, test_story_and_style_guard.py, test_visualization.py, test_workflow_graph.py, 结构化验收v11.py |
| src/workflow/hypothesis_builder.py | l3_hypothesis | 改造后迁 | evidence, build, selected, draft_menu, novelty_markdown；接入候选集合及证据契约 | 无静态第三方导入 | test_discovery_rigor.py, test_dual_discovery.py, test_novelty_checker.py |
| src/workflow/know_how_loader.py | l4_wetlab | 改造后迁 | Select feasibility notes from the current study's disease and model vocabulary.；按领域加载实验约束 | 无静态第三方导入 | test_know_how_and_rigor.py |
| src/workflow/lessons.py | policy | 改造后迁 | read_lessons, append_lesson；改为显式输入的审查策略 | 无静态第三方导入 | test_run_manager.py, test_workflow_graph.py |
| src/workflow/lit_sources.py | l0_adapters | 改造后迁 | Literature source preferences, local credentials and institutional export readers.；统一返回来源或输入契约 | Bio, dotenv, pybtex | test_lit_expansion.py, test_lit_sources.py |
| src/workflow/logic_blueprint.py | l5_proposal | 改造后迁 | Validate and bind a scientific argument to the approved run.；导出前按账本校验引用 | 无静态第三方导入 | test_logic_blueprint.py, test_peer_review.py, test_proposal_auditor.py, test_proposal_renderer.py, test_story_and_style_guard.py, test_visualization.py |
| src/workflow/peer_review.py | policy | 改造后迁 | Bind independent panel decisions to the reviewed manuscript and its audit.；改为显式输入的审查策略 | 无静态第三方导入 | test_logic_blueprint.py, test_peer_review.py, test_proposal_auditor.py |
| src/workflow/preliminary.py | l1_ledger | 改造后迁 | Archive applicant-owned observations and prepare a reproducible, run-local readout.；替换旧文件引用和回执格式 | numpy, openpyxl, scipy | test_pre_exp_ingestion.py, test_proposal_renderer.py |
| src/workflow/proposal_auditor.py | eval | 改造后迁 | Audit the authored Chinese prose, independently of repeated tables and generated notes.；绑定评价输入及来源 | PIL | test_logic_blueprint.py, test_peer_review.py, test_proposal_auditor.py, test_proposal_cleanliness.py, test_proposal_renderer.py, test_visualization.py |
| src/workflow/proposal_bridge.py | l5_proposal | 改造后迁 | audit_files, generate, academic_audit, ProposalAuditFailure, normalize_citations, submit_sections；导出前按账本校验引用 | httpx | test_doi_verification.py, test_logic_blueprint.py, test_proposal_auditor.py, test_proposal_renderer.py, test_workflow_graph.py |
| src/workflow/proposal_renderer.py | l5_proposal | 改造后迁 | Build both academic outlines from the same reviewed evidence and protocol.；导出前按账本校验引用 | 无静态第三方导入 | test_proposal_auditor.py, test_proposal_cleanliness.py, test_proposal_renderer.py, 结构化验收v11.py |
| src/workflow/receipts/v1.py | l1_ledger | 改造后迁 | Bind section checks to the exact source and submission bytes used in review.；替换旧文件引用和回执格式 | 无静态第三方导入 | test_proposal_auditor.py |
| src/workflow/reporting.py | l3_hypothesis | 改造后迁 | Researcher-facing labels and Markdown for discovery review.；接入候选集合及证据契约 | 无静态第三方导入 | test_discovery_rigor.py, test_wetlab_designer.py |
| src/workflow/run_manager.py | cli | 重写 | Provision independent research workspaces without copying evidence or approvals.；替换旧流程状态机 | 无静态第三方导入 | test_constraint_profiles.py, test_run_manager.py |
| src/workflow/snapshots.py | l1_ledger | 改造后迁 | Archive the mutable Gate 3 package and verify immutable evidence on restoration.；替换旧文件引用和回执格式 | 无静态第三方导入 | test_logic_blueprint.py, test_peer_review.py, test_proposal_auditor.py |
| src/workflow/state.py | cli | 重写 | WorkflowState, digest, review_hash, sync, initial；替换旧流程状态机 | typing_extensions | test_discovery_rigor.py, test_docx_exporter.py, test_doi_verification.py, test_dual_discovery.py, test_logic_blueprint.py, test_nsfc_rigor.py, test_peer_review.py, test_proposal_auditor.py, test_proposal_renderer.py, test_story_and_style_guard.py, test_visualization.py, test_wetlab_designer.py, test_workflow_graph.py, 结构化验收v11.py |
| src/workflow/styleguide.py | l5_proposal | 改造后迁 | Local rhetorical profiling and exact Chinese text reuse detection.；导出前按账本校验引用 | 无静态第三方导入 | test_proposal_auditor.py, test_story_and_style_guard.py |
| src/workflow/user_anchor.py | l1_ledger | 改造后迁 | Run-local registration and evidence checks; unpublished observations stay private.；替换旧文件引用和回执格式 | 无静态第三方导入 | test_discovery_rigor.py, test_pre_exp_ingestion.py, test_proposal_auditor.py, test_proposal_renderer.py, test_user_anchor.py |
| src/workflow/wetlab_designer.py | l4_wetlab | 改造后迁 | CircuitOpen, input_field, design, render, generate, animal_models_prohibited, validate_design, MediationGap, mediation_conditions, allocation_summary,；按领域加载实验约束 | 无静态第三方导入 | test_discovery_rigor.py, test_know_how_and_rigor.py, test_nsfc_rigor.py, test_peer_review.py, test_wetlab_designer.py, test_workflow_graph.py, 结构化验收v11.py |
| src/world_model.py | l1_ledger | 重写 | load_json, atomic_text, save_json, locked, branches, WorldModelStore；替换旧文件引用和回执格式 | 无静态第三方导入 | test_data_worker.py, test_discovery_rigor.py, test_docx_exporter.py, test_doi_verification.py, test_dual_discovery.py, test_fulltext_reader.py, test_install_codex.py, test_kosmos_cycle.py, test_lit_expansion.py, test_lit_sources.py, test_logic_blueprint.py, test_mcp_server.py, test_novelty_checker.py, test_peer_review.py, test_pre_exp_ingestion.py, test_proposal_auditor.py, test_proposal_renderer.py, test_run_manager.py, test_run_workflow_cli.py, test_story_and_style_guard.py, test_user_anchor.py, test_visualization.py, test_wetlab_designer.py, test_workflow_graph.py, test_world_model.py, 结构化验收v11.py |

power_calc 位于 scripts/power_calc.py，非 src 模块。wetlab_designer.py:5、peer_review.py:171 调用；迁入 L4 前应审查独立实验单位与实际构型。

## Kosmos 规则映射

位置相对 09b1efc 的 versions/kosmos-lite-v2.0.3/SKILL.md，仅参考规则。

| 规则 | 行号 | 新系统落点与测试目标 | 本期 |
|---|---|---|---|
| 证据四状态独立 | 79、107、286 | EvidenceStatus 与 Claim；标识可解析不能推出原文支持 | 是，四轴与定位约束；六层审计未移植 |
| 阴性结果分类 | 82 | policy 阴性规则；区分测量失败、不可解释、不精确、有信息的阴性、反向、信号表型不一致及待定 | 否 |
| 新颖性措辞门 | 240–242 | policy 查新规则；零结果、限流及范围未经核实均不足以支持绝对措辞 | 否 |
| 参数 A/B/C | 152 | policy 参数来源；验证标准或文献、惯例或先导、设施待定的分级 | 否 |
| 审查轮次预算 | 35、268 | policy 审查预算；无新输入、超限及作者授权例外 | 否 |
| 作者批准与哈希绑定 | 50、160、417 | Receipt.matches、HumanDecision.matches；改变送审稿或推荐集后匹配失败 | 是，字节与集合绑定；身份与编排未实现 |

## 领域隔离风险

- VeriBench 的 src/workers/causal_omics.py:18 固定 TP53 足迹，src/workers/pathway_activity.py:33 固定基因及系数，src/visualization/visual_critic.py:49 内置 C2C12、OVX 等模型词。应拆为有来源的配置。
- Kosmos 的 examples/demo-dex-atrophy/topic.json:2、7–8、28 固定肌萎缩、C2C12 和 FoxO 轴。scripts/pubmed-search-v1.7.2.py:5 含对应的示范查询。这些是示例，提取规则时不能带入全领域默认值。SKILL.md:35 的两轮上限属于流程预算。

第 1 阶段另外迁入 scripts/verify_pmid.py 的 ESummary 判定与 scripts/verify_doi.py 的 Crossref 身份校对，合入 l0_adapters/literaturev1.py。供体提交 75b16df。回放分别取自 tests/cassettes 和 tests/test_doi_verification.py。

2a 的离线适配器以 VeriBench 75b16df 的 src/workers/pathway_translation.py 为依据，分别实现 OmniPath 的有符号证据和 Open Targets 的标识及同源字段读取。Europe PMC 全文路径沿用 src/workers/fulltext_reader.py 的入口并复用现有 read_jats。PubMed 检索、HPA 的哈希锁定 TSV 读取和回放传输接口为新实现。
