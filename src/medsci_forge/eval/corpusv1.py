"""Pure, answer-independent corpus queries and pre-cutoff ranking."""
from datetime import date

def query(context, cutoff):
    date.fromisoformat(cutoff)
    def term(text):
        if any(c in text for c in '"\\'):
            raise ValueError("Invalid context term")
        return f'TITLE_ABS:"{text}"'
    model = term(context["model"])
    cells = [term(c) for c in context["cell"].split(" and ")]
    terms = f"({model} AND ({' OR '.join(cells)}))"
    return (f"{terms} AND SRC:MED AND OPEN_ACCESS:Y AND PUB_TYPE:\"journal article\" "
            f"AND NOT (PUB_TYPE:review OR PUB_TYPE:editorial OR PUB_TYPE:comment OR PUB_TYPE:letter) "
            f"AND FIRST_PDATE:[1000-01-01 TO {cutoff}]")

def rank(rows, cutoff, mode, citations, limit=60):
    """citations maps each PMID to complete, deduplicated citing IDs and first dates."""
    end = date.fromisoformat(cutoff)
    eligible = {pmid: date.fromisoformat(published) for pmid, published in rows
                if date.fromisoformat(published) <= end}
    if mode == "recent":
        scores = {pmid: day.toordinal() for pmid, day in eligible.items()}
    elif mode == "historical":
        missing = eligible.keys() - citations.keys()
        if missing:
            raise ValueError("Missing citation records for PMID: " + ", ".join(sorted(missing)))
        scores = {pmid: sum(date.fromisoformat(day) <= end for day in citations[pmid].values())
                  for pmid in eligible}
    else:
        raise ValueError("Unknown corpus sort")
    return sorted(eligible, key=lambda pmid: (-scores[pmid], int(pmid)))[:limit]
