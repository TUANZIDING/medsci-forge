"""Generate the offline phase-2a transcript from records read back from SQLite."""
from pathlib import Path
from tempfile import TemporaryDirectory
from medsci_forge.l1_ledger.storagev1 import Ledger
from tests.l0_adapters.replayv1 import CASES, fixture, omnipathv1, MechanismEdge, EDGE, CONTEXT
from tests.policy.entityv1 import matching_example


def demonstration(directory):
    ledger = Ledger(directory / "demo.sqlite")
    lines = ["# 第 2a 阶段离线演示", "", "所有响应和实体映射均为合成 fixture。标识符仅用于格式回放。",
             "", "在项目根目录执行 `.venv/bin/python -m tests.interfaces.sourcesv1` 可重建以下 SQLite 回读结果。",
             "", "| 来源 | Source 数 | ResourceFact 数 | 入账的事实类型 |", "|---|---:|---:|---|"]
    for case in CASES:
        results = fixture(case)
        kinds = []
        for result in results:
            ledger.ingest(result)
            record = ledger.show(result.source.id)["record"]
            for fact in result.facts:
                stored = ledger.show(fact.id)["record"]
                assert stored["source"] == record["id"]
                kinds.append(stored["kind"])
        lines.append(f"| {record['identifier']} | {len(results)} | {len(kinds)} | {', '.join(sorted(set(kinds)))} |")
        if case[0] is omnipathv1:
            observation = omnipathv1.curated_claim(result,result.facts[0],CONTEXT)
            ledger.append(observation)
            assessment = MechanismEdge(**(EDGE | dict(subject="A",object="M",claims=[observation.id]))).assess(ledger)
    report, _ = matching_example(ledger)
    lines += ["", f"仅数据库整理证据时，边等级为 `{assessment.grade}`，待抽取队列有 {len(assessment.report()['primary_extraction_queue']['supporting'])} 个 PMID。",
              "OmniPath 生成的 curated Claim 引用 declared 片段，默认为 provisional；对原始响应执行 verify-passages 并通过后，才会去掉该片段的暂定标记。",
              "", f"同物种符号匹配后的等级为 `{report['grade']}`。异物种记录的排除原因为 `{report['excluded']['CLM-foreign']}`。"]
    return "\n".join(lines) + "\n"


def test_transcript(tmp_path):
    assert demonstration(tmp_path) == (Path(__file__).resolve().parents[2]/"docs/demo_phase2a.md").read_text()


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        print(demonstration(Path(directory)), end="")
