"""The newsroom board: versioned artifacts the whole team reads and writes (a blackboard).

Every stage puts what it made on the board (brief v1, script v3, cut v2, ...). The executive producer
only ever sees compact summaries and ids, so its context stays small however long the run gets;
specialists read the full artifacts. Each version remembers which versions it was made from, so a
stale artifact (a voice track recorded from an older script) is detectable rather than silently used.
The board is persisted after every change to runs/<id>/board.json.
"""
import datetime
import json
import os


class Board:
    def __init__(self, path=None):
        self.path, self.items, self.log = path, {}, []

    @classmethod
    def load(cls, path):
        """A board as the last run left it (a resumed run continues from its artifacts)."""
        board = cls(path)
        if os.path.exists(path):
            with open(path) as f:
                data = json.load(f)
            board.items, board.log = data.get("items", {}), data.get("log", [])
        return board

    def put(self, kind, value, summary="", made_from=()):
        """Store a new version of `kind`; made_from lists the kinds it was built from (their current ids)."""
        versions = self.items.setdefault(kind, [])
        entry = {"id": f"{kind}@{len(versions) + 1}", "kind": kind, "version": len(versions) + 1,
                 "summary": summary, "made_from": {k: self.id(k) for k in made_from if self.id(k)},
                 "at": datetime.datetime.now().isoformat(timespec="seconds"), "value": value}
        versions.append(entry)
        self.save()
        return entry["id"]

    def get(self, kind, default=None):
        versions = self.items.get(kind)
        return versions[-1]["value"] if versions else default

    def id(self, kind):
        versions = self.items.get(kind)
        return versions[-1]["id"] if versions else None

    def find(self, artifact_id):
        kind, _, n = str(artifact_id).partition("@")
        versions = self.items.get(kind, [])
        if not versions:
            return None
        if not n:
            return versions[-1]
        return versions[int(n) - 1] if n.isdigit() and 0 < int(n) <= len(versions) else None

    def stale(self, kind):
        """Inputs of `kind`'s latest version that have since been replaced: {input kind: (used id, current id)}."""
        versions = self.items.get(kind)
        if not versions:
            return {}
        return {k: (used, self.id(k)) for k, used in versions[-1]["made_from"].items() if self.id(k) != used}

    def note(self, entry):
        self.log.append(entry)
        self.save()

    def summary(self):
        return [{"id": v[-1]["id"], "summary": v[-1]["summary"], "stale_inputs": sorted(self.stale(k))}
                for k, v in self.items.items()]

    def save(self):
        if not self.path:
            return
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        tmp = self.path + ".tmp"
        with open(tmp, "w") as f:
            json.dump({"items": self.items, "log": self.log}, f, indent=1, default=str)
        os.replace(tmp, self.path)
