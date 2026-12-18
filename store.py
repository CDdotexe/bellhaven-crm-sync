"""Where proposals and decisions are kept (one SQLite file).

Each proposal has a key (what it is about) and a fingerprint (the facts
behind it). A proposal with the same key and fingerprint is never added
twice, whatever was decided, so a second run with no new facts proposes
nothing. A rejected proposal only comes back if its facts change.

Status: pending, approved, rejected, failed (approved but the write did
not finish; Retry finishes it), stale (the account changed after the
proposal was made), superseded (the latest run no longer makes it).
"""
import json
import os
import sqlite3
from datetime import datetime



class Store:
    def __init__(self, path):
        if os.path.dirname(path):
            os.makedirs(os.path.dirname(path), exist_ok=True)
        self.db = sqlite3.connect(path)
        self.db.row_factory = sqlite3.Row
        self.db.execute("""CREATE TABLE IF NOT EXISTS proposals (
            id INTEGER PRIMARY KEY, key TEXT, fingerprint TEXT, kind TEXT, title TEXT,
            payload TEXT, status TEXT, created_at TEXT, decided_at TEXT, result TEXT,
            progress TEXT,
            UNIQUE (key, fingerprint))""")
        self.db.commit()

    def sync(self, proposals):
        """Take the proposals from a run. Returns how many were new."""
        now, added = datetime.now().isoformat(timespec="seconds"), 0
        current = set()
        for p in proposals:
            current.add((p["key"], p["fingerprint"]))
            row = self.db.execute("SELECT id, status FROM proposals WHERE key=? AND fingerprint=?",
                                  (p["key"], p["fingerprint"])).fetchone()
            if row is None:
                self.db.execute(
                    "INSERT INTO proposals (key, fingerprint, kind, title, payload, status, created_at)"
                    " VALUES (?,?,?,?,?,'pending',?)",
                    (p["key"], p["fingerprint"], p["kind"], p["title"], json.dumps(p), now))
                added += 1
            elif row["status"] in ("pending", "stale", "superseded"):
                # Same facts as before: keep one row, refresh its evidence
                # and account snapshot, and make it reviewable again. A
                # superseded row was never decided, so if the facts come
                # back, so does the proposal.
                if row["status"] == "superseded":
                    added += 1
                self.db.execute("UPDATE proposals SET payload=?, status='pending' WHERE id=?",
                                (json.dumps(p), row["id"]))
            # approved / rejected / failed with the same facts: leave alone.

        # A pending or stale proposal the latest run no longer makes is out
        # of date. A failed one is never hidden: it stays until it is
        # finished or rejected, because a write may be half done.
        for row in self.db.execute("SELECT id, key, fingerprint, status FROM proposals").fetchall():
            if row["status"] in ("pending", "stale") and (row["key"], row["fingerprint"]) not in current:
                self.db.execute("UPDATE proposals SET status='superseded' WHERE id=?", (row["id"],))
        self.db.commit()
        return added

    def _row(self, row):
        d = dict(row)
        d["payload"] = json.loads(d["payload"])
        d["result"] = json.loads(d["result"]) if d["result"] else None
        d["progress"] = json.loads(d["progress"]) if d["progress"] else None
        return d

    def list(self, status=None, kind=None):
        sql, args = "SELECT * FROM proposals WHERE 1=1", []
        if status:
            sql += " AND status IN (%s)" % ",".join("?" * len(status))
            args += list(status)
        if kind:
            sql += " AND kind=?"
            args.append(kind)
        rows = [self._row(r) for r in self.db.execute(sql, args)]
        # Building by building, with a survivor above the copies that point at it.
        return sorted(rows, key=lambda r: (r["payload"]["sort"], r["id"]))

    def get(self, proposal_id):
        row = self.db.execute("SELECT * FROM proposals WHERE id=?", (proposal_id,)).fetchone()
        return self._row(row) if row else None

    def decide(self, proposal_id, status, result=None):
        self.db.execute("UPDATE proposals SET status=?, decided_at=?, result=? WHERE id=?",
                        (status, datetime.now().isoformat(timespec="seconds"),
                         json.dumps(result) if result else None, proposal_id))
        self.db.commit()

    def save_progress(self, proposal_id, progress):
        """Remember ids of accounts created or linked, in case a retry is needed."""
        self.db.execute("UPDATE proposals SET progress=? WHERE id=?",
                        (json.dumps(progress), proposal_id))
        self.db.commit()

    def reopen(self, proposal_id):
        """Undo a rejection."""
        self.db.execute("UPDATE proposals SET status='pending', decided_at=NULL, result=NULL "
                        "WHERE id=? AND status='rejected'", (proposal_id,))
        self.db.commit()

    def counts(self):
        return dict(self.db.execute("SELECT status, COUNT(*) FROM proposals GROUP BY status").fetchall())
