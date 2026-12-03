"""Fictional papers only. Run as python -m tests.interfaces.demov1 to print the transcript."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import subprocess
import sys

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
TIME = "2026-12-03T00:00:00Z"


def demonstration(work):
    db = work / "fixture.sqlite"
    data = work / "input.json"
    context = dict(species="甲", tissue="组织甲", cell_type="细胞甲", disease_or_model="模型甲")
    ctx = work / "context.json"
    ctx.write_text(json.dumps(context))
    transcript = []
    def cli(*args, payload=None):
        if payload is not None:
            data.write_text(json.dumps(payload, ensure_ascii=False))
            args = (*args, str(data))
        proc = subprocess.run([Path(sys.executable).with_name("medsci-forge"), "--db", db, *args],
                              check=True, capture_output=True, text=True)
        return json.loads(proc.stdout)

    def claim(name, paper, line, kind, subject, readout, direction, *, foreign=False, upstream=None):
        path, = FIXTURES.glob(paper + "*.txt")
        source = "SRC-" + sha256(path.read_bytes()).hexdigest()[:12]
        if source not in registered:
            cli("ledger", "add-source", payload=dict(id=source, kind="file", identifier=path.name,
                passages=[dict(source=source,locator=f"行 {n}",excerpt=line,access="fulltext")
                          for n,line in enumerate(path.read_text().splitlines()[1:],2)],
                acquired_at=TIME, acquisition_method="fictional fixture", content_hash=sha256(path.read_bytes()).hexdigest()))
            registered.add(source)
        text = path.read_text().splitlines()[line-1]
        cli("claim", "add", payload=dict(id="CLM-"+name, text=text, level="fact", sources=[source],
            passages=[dict(source=source, locator=f"行 {line}", excerpt=text, access="fulltext")],
            status=dict(supports="supported"), review=dict(mode="human", assessor="模拟审阅者 fixture",
                at=TIME, reason="逐行核对虚构文本的操纵、读出与背景"), evidence_type=kind,
            intervened_or_observed=subject, readout=readout, direction=direction, upstream=upstream, rescue_outcome="attenuated" if upstream else None,
            effect_comparison="upstream_effect_with_vs_without_mediator_intervention" if upstream else None,
            context=context | (dict(species="乙") if foreign else {})))
    registered = set()
    def record(title, expected, *args):
        result = cli(*args)
        assert result["grade"] == expected, result
        transcript.extend([f"## {title}", "", "```json", json.dumps(result, ensure_ascii=False, indent=2), "```", ""])
    assess = ("mediation", "assess", "A", "M", "Y", "--context", str(ctx))
    claim("AM", "平行", 2, "perturbation_loss", "A", "M", "decrease")
    claim("AY", "平行", 3, "perturbation_loss", "A", "Y", "decrease")
    record("两项平行读数", "parallel_readouts_only", *assess)
    claim("MY", "中间", 2, "perturbation_gain", "M", "Y", "increase")
    record("加入 M 干预", "partial_mediation_evidence", *assess)
    claim("foreign", "异背景", 2, "rescue_or_epistasis", "M", "Y", "decrease", foreign=True, upstream="A")
    record("只有异物种回复", "context_mismatch", *assess)
    claim("rescue", "同背景", 2, "rescue_or_epistasis", "M", "Y", "decrease", upstream="A")
    record("加入同背景回复", "mediation_supported", *assess)
    claim("opposite", "异背景", 3, "perturbation_gain", "M", "Y", "decrease")
    cli("edge", "add", payload=dict(id="EDGE-MY", subject="M", object="Y", relation="regulation",
        polarity="activation", context=context, claims=["CLM-MY", "CLM-opposite"], curated_by="fixture"))
    record("反向读数与原证据并存", "contested", "edge", "show", "EDGE-MY")
    record("反证传递到中介评估", "contested", *assess)
    return "# 第 1 阶段 CLI 演示\n\n全部输入均为虚构 fixture。异物种先入账，以隔离仅有异背景回复的情形。\n\n" + "\n".join(transcript)


def test_demo(tmp_path):
    assert demonstration(tmp_path) == (FIXTURES.parents[1] / "docs/demo_phase1.md").read_text()


if __name__ == "__main__":
    with TemporaryDirectory() as temp:
        print(demonstration(Path(temp)), end="")
