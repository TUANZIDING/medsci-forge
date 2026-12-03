# Adapted from VeriBench 75b16df src/workers/lit_cache.py
"""Short-lived cache of successful public provider responses."""
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import time




class LiteratureCache:
    def __init__(self, path, ttl=7 * 86400):
        self.path = Path(path)
        self.ttl = ttl

    def query(self, provider, params, fetch, *, bypass_cache=False):
        key = sha256(json.dumps([provider, params], sort_keys=True).encode()).hexdigest()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.path, timeout=15)) as db:
            db.execute("CREATE TABLE IF NOT EXISTS responses (key TEXT PRIMARY KEY, fetched REAL, payload TEXT)")
            hit = db.execute("SELECT fetched,payload FROM responses WHERE key=?", (key,)).fetchone()
            if hit and not bypass_cache and time.time() - hit[0] < self.ttl:
                return json.loads(hit[1])
            payload = fetch()
            with db:
                db.execute("INSERT OR REPLACE INTO responses VALUES (?,?,?)",
                           (key, time.time(), json.dumps(payload, ensure_ascii=False)))
            return payload
