"""Offline CLI for reviewing queued user feedback before retraining.

Usage (from repository root):
    python -m ml.common.review_feedback list
    python -m ml.common.review_feedback approve <feedback_id>
    python -m ml.common.review_feedback reject <feedback_id>
    python -m ml.common.review_feedback export --out datasets/feedback_approved.json

Models NEVER auto-retrain on user inputs. Only human-approved entries
exported by this tool should be considered for future training runs.
"""
from __future__ import annotations

import argparse
import json
import sys
import uuid
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "backend"))


def _with_app():
    from app import create_app
    app = create_app()
    return app


def main() -> None:
    parser = argparse.ArgumentParser(description="Review AgroSaaS model feedback queue")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list", help="List pending feedback entries")
    p_app = sub.add_parser("approve", help="Mark a feedback row approved")
    p_app.add_argument("feedback_id")
    p_rej = sub.add_parser("reject", help="Mark a feedback row rejected")
    p_rej.add_argument("feedback_id")
    p_exp = sub.add_parser("export", help="Export approved rows to JSON")
    p_exp.add_argument("--out", default="datasets/feedback_approved.json")
    args = parser.parse_args()

    from app.models import ModelFeedback, db
    app = _with_app()
    with app.app_context():
        if args.cmd == "list":
            rows = ModelFeedback.query.filter_by(status="pending").order_by(ModelFeedback.created_at.desc()).all()
            out = [{
                "id": str(r.id), "task": r.task,
                "predicted_value": r.predicted_value,
                "corrected_value": r.corrected_value,
                "was_helpful": r.was_helpful,
                "inputs": r.inputs, "notes": r.notes,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            } for r in rows]
            print(json.dumps(out, indent=2))
        elif args.cmd in ("approve", "reject"):
            row = db.session.get(ModelFeedback, uuid.UUID(args.feedback_id))
            if row is None:
                raise SystemExit(f"feedback not found: {args.feedback_id}")
            row.status = "approved" if args.cmd == "approve" else "rejected"
            db.session.commit()
            print(json.dumps({"id": str(row.id), "status": row.status}))
        elif args.cmd == "export":
            rows = ModelFeedback.query.filter_by(status="approved").order_by(ModelFeedback.created_at.asc()).all()
            payload = [{
                "id": str(r.id), "task": r.task,
                "predicted_value": r.predicted_value,
                "corrected_value": r.corrected_value,
                "inputs": r.inputs, "notes": r.notes,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            } for r in rows]
            out_path = Path(args.out)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(json.dumps(payload, indent=2))
            print(f"Exported {len(payload)} approved feedback rows -> {out_path}")


if __name__ == "__main__":
    main()
