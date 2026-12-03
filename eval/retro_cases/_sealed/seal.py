"""One-shot author-side registration from the reviewed shortlist and local metadata."""
import hashlib
import json
import re
import xml.etree.ElementTree as ET
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT.parents[1] / ".retro-cache"
TEMPLATE = 'TITLE_ABS:"{a_model}" AND SRC:MED AND OPEN_ACCESS:Y AND PUB_TYPE:"journal article" AND NOT (PUB_TYPE:review OR PUB_TYPE:editorial OR PUB_TYPE:comment OR PUB_TYPE:letter) AND FIRST_PDATE:[1000-01-01 TO {cutoff}]'
LIMIT = "八案中七案涉及铁死亡，且检索式 E1–E4 以 ferroptosis / necroptosis / parthanatos 作为标题条件，E3/E4 另以作者自述首报措辞为筛选条件。本验证集不支持关于跨机制通用性或系统准确率的任何结论。"

# Contexts describe the experimental setting. Only a.model is used for retrieval.
CASES = [
("joint",("human","kidney","renal carcinoma cells","clear cell renal cell carcinoma"),("mouse","knee cartilage","chondrocytes","osteoarthritis"),"core","强","30962421","2019-04-08",[["HIF-2α","increases","ferroptosis susceptibility"]],[["D-mannose","reduces","HIF-2α-dependent injury"]],["Epas1","HIF2A","EPAS1"]),
("spine",("human","breast","breast cancer cells","breast cancer"),("human and rat","intervertebral disc","nucleus pulposus cells","intervertebral disc degeneration"),"core_chain","中强","33497611","2021-01-25",[["G3BP1","tethers","TSC complex at lysosomes"],["lysosomal TSC complex","inhibits","mTORC1"]],[["G3BP1","supports","lysophagy under compression"]],["G3BPs","TSC2","rapamycin"]),
("bone",("human and mouse","lung","airway epithelial cells","chronic obstructive pulmonary disease"),("rat","bone marrow","mesenchymal stromal cells","smoke-associated bone loss"),"usable","中","31316058","2019-07-17",[["cigarette smoke","promotes","NCOA4-mediated ferritinophagy"],["NCOA4-mediated ferritinophagy","promotes","ferroptosis"]],[["AMPK","modulates","bone marrow cell response"]],["NCOA4","Fer-1"]),
("bone",("mouse","heart","cardiomyocytes","cardiomyopathy"),("mouse","bone","osteocytes","diabetic osteoporosis"),"contested_probe","中","30692261","2019-01-28",[["HO-1","promotes","ferroptosis"]],[["NRF2 and c-JUN","regulate","Hmox1 transcription"]],["Hmox1","ZnPP"]),
("neuroscience",("human","multiple tumour origins","cancer cells","cancer"),("rat","spinal cord and adrenal-derived cell line","neurons and PC12 cells","spinal cord injury"),"status_probe","强","33981038","2021-05-12",[["DHODH","suppresses","ferroptosis"]],[["P53-ALOX15 signaling","modulates","neuronal lipid oxidation"]],["teriflunomide","FSP1"]),
("immunology",("mouse","myeloid compartment","dendritic cells and macrophages","myeloid cells"),("mouse","myeloid compartment","neutrophils","inflammatory stimulation"),"partial_migration","强","24882010","2014-05-29",[["XIAP","restrains","IL-1β release"]],[["XIAP loss with TNFα and caspase inhibition","permits","RIPK3/MLKL-dependent necroptosis"]],["Xiap","IL-1beta","interleukin-1 beta","TNFα","MLKL","RIPK3"]),
("endocrinology",("mouse","embryonic connective tissue","fibroblasts","mouse embryonic fibroblasts"),("human","adrenal cortex","adrenocortical cell lines","adrenocortical carcinoma"),"usable","强","27842066",None,[["GPX4","limits","lethal phospholipid peroxidation"]],[["active steroidogenesis","increases","ferroptosis susceptibility"]],["RSL3","ketoconazole","metyrapone"]),
("neuroscience",("human","tumour cell models","transformed cells","cancer cells"),("mouse","embryonic cerebral cortex","primary cortical neurons","inhalational anesthesia exposure"),"low_difficulty","弱","22632970","2012-05-01",[["ferrostatin-1","suppresses","iron-dependent oxidative cell death"]],[["isoflurane exposure","reduces","GPX4"]],["Fer-1","erastin","ferroptosis"])]
def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def save(path, value):
    with path.open("x", encoding="utf-8") as out:
        print(json.dumps(value,ensure_ascii=False,indent=2),file=out)

def context(values):
    return dict(zip(("species","tissue","cell","model"),values,strict=True))

def year_before(day):
    from calendar import monthrange
    year = day.year - 1
    return day.replace(year=year, day=min(day.day, monthrange(year, day.month)[1]))

def main():
    shortlist=ROOT/"_sealed/candidates.md"
    blocks=re.split(r"(?m)^## \d{2}　",shortlist.read_text())[1:]
    assert len(blocks)==len(CASES)==8
    if any((ROOT/f"{i:02}").exists() for i in range(1,9)):
        raise SystemExit("Existing registration: refusing to reseal")
    articles={}
    for path in CACHE.glob("*.raw"):
        try: meta=ET.parse(path).find(".//article-meta")
        except ET.ParseError: continue
        if meta is not None:
            for e in meta.findall("article-id"):
                if (e.text or "").startswith("PMC"): articles[e.text]=meta
    hashes={}
    for i,(block,row) in enumerate(zip(blocks,CASES,strict=True),1):
        domain,a,b,label,strength,ref,prior,edges,novel,aliases=row
        pmid,doi,pmc=re.search(r"\[PMID (\d+)\].*?\[DOI (.*?)\].*?\[开放获取全文 (PMC\d+)\]",block).groups()
        published=date.fromisoformat(re.search(r" · (\d{4}-\d\d-\d\d) ·",block)[1])
        received=None
        for d in articles[pmc].findall(".//date[@date-type='received']"):
            received=date(*(int(d.findtext(k)) for k in ("year","month","day")))
        cutoff=year_before(published)
        if received: cutoff=min(cutoff,received-timedelta(days=1))
        if prior is None:
            r=json.loads((CACHE/"prior07v1.json").read_text())["resultList"]["result"][0]
            assert r["id"]==ref and r["doi"]=="10.1038/nchembio.2238"
            prior=r["firstPublicationDate"]
        assert date.fromisoformat(prior)<=cutoff
        folder=ROOT/f"{i:02}"
        folder.mkdir()
        save(folder/"input.json",dict(domain=domain,A=context(a),B=context(b),cutoff=str(cutoff),journal_tier_asserted_by="author",journal_tier=None,difficulty=label,intervention_strength=strength))
        save(folder/"answer.json",dict(pmid=pmid,doi=doi,first_electronic_publication=str(published),received=str(received) if received else None,received_source="Europe PMC JATS history if available",migrated_edges=edges,b_novel_edges=novel,aliases=aliases,b_intervention=re.search(r"\*\*B 中干预与读出\*\*　([^\n]+)",block)[1],match_rule="All migrated directed edges in the specified B context; B-novel edges annotation only.",priority_claim_basis="author_text",a_prior_refs=[dict(pmid=ref,first_publication=prior)]))
        save(folder/"corpus_query.json",dict(template=TEMPLATE,parameters={"a_model":"A.model","cutoff":"cutoff"},sort=["citedByCount DESC","numeric PMID ASC"],limit=60,minimum_distinct_edges=8))
        for f in sorted(folder.iterdir()): hashes[str(f.relative_to(ROOT))]=digest(f)
    save(ROOT/"manifest.json",dict(files=hashes,shortlist={"path":"_sealed/candidates.md","commit":"d474cdd","sha256":digest(shortlist)},limitation=LIMIT,amendment_policy="Append dated notes only; retain all eight original registrations.",citation_counts="Current citation counts may reflect later citations. Record retrieval date, counts and frozen PMID order."))
if __name__=="__main__": main()
