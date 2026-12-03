"""Offline PubMed ESearch replay; ESummary titles may be resolved separately."""
import json
from .replayv1 import counts, literature, replay

URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"


def summaries(ids, body):
    rows = json.loads(body)["result"]
    for uid in rows["uids"]:
        entry = rows[uid]
        if uid not in ids or entry["uid"] != uid or not entry["title"]:
            raise ValueError("unexpected bibliographic record")
        yield "bibliography", dict(identifier=uid, title=entry["title"],
                                   journal=entry.get("fulljournalname",""), date=entry.get("pubdate",""))


def parse(query, raw):
    if "ids" in query:
        return list(summaries(query["ids"], raw))
    row = json.loads(raw)["esearchresult"]
    return counts(query, "PubMed", int(row["count"]), [dict(identifier=i) for i in row["idlist"]])


def fetch(query, transport, cache=None):
    if "ids" in query:
        ids = query["ids"]
        if not ids or not all(isinstance(i, str) and i.isascii() and i.isdigit() and int(i) > 0 for i in ids):
            raise ValueError("expected PubMed identifiers")
        return [replay("PubMed", URL.replace("esearch", "esummary"),
                       dict(db="pubmed", retmode="json", id=",".join(ids)), transport, parse, query, cache)]
    def parameters(term, start, end, category):
        design = 'review[pt]' if category == "review" else '(journal article[pt] NOT (review[pt] OR editorial[pt] OR comment[pt] OR letter[pt]))'
        return dict(db="pubmed", retmode="json", term=f"({term}) AND {design}",
                    datetype="pdat", mindate=start or "1000-01-01", maxdate=end)
    return literature(query, transport, cache, "PubMed", URL, parameters, parse)
