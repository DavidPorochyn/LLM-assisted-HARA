
from __future__ import annotations

import json
import os
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _ensure_dir(path: str) -> None:
    d = os.path.dirname(path)
    if d:
        os.makedirs(d, exist_ok=True)


def log_event(
    *,
    event_type: str,
    project_id: str,
    step: str,
    payload: Dict[str, Any],
    session_id: Optional[str] = None,
    tool_version: str = "dev",
    log_path: str = "logs/events.jsonl",
) -> None:
    _ensure_dir(log_path)

    print("LOG PATH:", os.path.abspath(log_path))
    event = {
        "event_id": str(uuid.uuid4()),
        "ts": _now_iso(),
        "unix_ts": time.time(),
        "event_type": event_type,
        "project_id": project_id,
        "session_id": session_id,
        "step": step,
        "tool_version": tool_version,
        "payload": payload,
    }

    with open(log_path, "a", encoding="utf-8") as f:
        f.write(json.dumps(event, ensure_ascii=False) + "\n")


def compute_row_changes(
    before_rows: List[Dict[str, Any]],
    after_rows: List[Dict[str, Any]],
    id_field: str = "hazard_id",
) -> List[Dict[str, Any]]:

    before_by_id = {r.get(id_field): r for r in before_rows if r.get(id_field)}
    after_by_id = {r.get(id_field): r for r in after_rows if r.get(id_field)}

    changes: List[Dict[str, Any]] = []

    for rid, after in after_by_id.items():
        before = before_by_id.get(rid)
        if before is None:
            changes.append({"id": rid, "action": "add", "after": after})
            continue

        diff = {}
        for k, v in after.items():
            if before.get(k) != v:
                diff[k] = {"old": before.get(k), "new": v}

        if diff:
            changes.append({"id": rid, "action": "edit", "diff": diff})

    for rid in before_by_id.keys() - after_by_id.keys():
        changes.append({"id": rid, "action": "delete"})

    return changes
