"""The review app. Local only.

    python app.py              review the real queue; Approve writes to the real CRM
    python app.py --rehearse   same screens on a fake copy of the CRM; nothing real is written

Approve is the only thing in this project that writes to the CRM.
"""
import os
import sys

from flask import Flask, redirect, render_template, request, url_for

import guide
import settings
import writer
from crm import Crm, load_env
from store import Store

KIND_LABELS = {"fix": "Fix", "chow": "Change of ownership", "new": "New account",
               "duplicate": "Duplicate", "dropped": "No longer listed"}
VIEWS = {"todo": ["pending", "failed", "stale"], "done": ["approved", "rejected"],
         "all": None}


def port_for(mode):
    return settings.APP_PORT if mode == "LIVE" else settings.REHEARSAL_PORT


def create_app(crm, store, mode="LIVE"):
    app = Flask(__name__)

    @app.get("/")
    def queue():
        kind = request.args.get("kind", "")
        view = request.args.get("view", "todo")
        rows = store.list(status=VIEWS.get(view), kind=kind or None)
        todo = store.list(status=VIEWS["todo"])
        by_kind = {k: sum(1 for r in todo if r["kind"] == k) for k in KIND_LABELS}
        return render_template("index.html", rows=rows, kind=kind, view=view, mode=mode,
                               labels=KIND_LABELS, by_kind=by_kind, todo=len(todo),
                               question=guide.question, steps=guide.steps,
                               suggest=guide.suggest, verify=guide.verify,
                               site_url=os.environ.get("SITE_URL", "").rstrip("/"), evidence_groups=guide.evidence_groups,
                               field_labels=guide.FIELD_LABELS,
                               counts=store.counts())

    def back():
        return redirect(url_for("queue", kind=request.form.get("kind", ""),
                                view=request.form.get("view", "todo")))

    @app.post("/approve/<int:proposal_id>")
    def approve(proposal_id):
        writer.approve(store, crm, proposal_id)
        return redirect(url_for("queue", view="all", _anchor=f"p{proposal_id}"))

    @app.post("/reject/<int:proposal_id>")
    def reject(proposal_id):
        row = store.get(proposal_id)
        if row and row["status"] in ("pending", "failed", "stale"):
            store.decide(proposal_id, "rejected")
        return back()

    @app.post("/reopen/<int:proposal_id>")
    def reopen(proposal_id):
        store.reopen(proposal_id)          # only affects a rejected proposal
        return redirect(url_for("queue", view="todo", _anchor=f"p{proposal_id}"))

    return app


if __name__ == "__main__":
    load_env()
    if "--rehearse" in sys.argv:
        # Copy the real data into a fake CRM and build a throwaway queue on it.
        from fake_crm import FakeCrm
        from run import run_once
        real = Crm.from_env()
        crm = FakeCrm(real.list_accounts(), real.list_contacts())
        store = Store(":memory:")
        print(run_once(os.environ["SITE_URL"], crm, store))
        mode = "REHEARSAL"
    else:
        crm, store, mode = Crm.from_env(), Store(settings.DB_PATH), "LIVE"
    print(f"Review app ({mode}): http://{settings.APP_HOST}:{port_for(mode)}")
    # One thread, so the single SQLite connection is used safely.
    create_app(crm, store, mode).run(host=settings.APP_HOST, port=port_for(mode), threaded=False)
