import json
from typing import Any

def sanatize_system(x: Any) -> dict:
    if not isinstance(x, dict):
        x = {}
    return {
        "name": str(x.get("name", "") or ""),
        "description": str(x.get("description", "") or ""),
        "components": [str(i) for i in (x.get("components") or []) if str(i).strip()],
        "actuators": [str(i) for i in (x.get("actuators") or []) if str(i).strip()],
        "environment": [str(i) for i in (x.get("environment") or []) if str(i).strip()],
        "people": [str(i) for i in (x.get("people") or []) if str(i).strip()],
    }



def sanatize_records_list(
    x: Any,
    required_keys: list[str],
    wrapper_keys: tuple[str, ...] = ("items", "hazards", "hazard_list", "asil_assessment", "records"),
    keep_extras: bool = False,
) -> list[dict]:
    x = _parse_json_maybe(x)

    # unwrap dict {"hazards":[...]} etc.
    if isinstance(x, dict):
        for k in wrapper_keys:
            v = x.get(k)
            if isinstance(v, list):
                x = v
                break

    if not isinstance(x, list):
        return []

    out = []
    for row in x:
        if not isinstance(row, dict):
            continue

        clean = {k: str(row.get(k, "") or "").strip() for k in required_keys}

        if keep_extras:
            for k, v in row.items():
                if k not in clean:
                    clean[k] = v

        # drop fully empty rows
        if any(clean.values()):
            out.append(clean)

    return out

def _parse_json_maybe(x: Any) -> Any:
    if isinstance(x, str) and x.strip():
        try:
            return json.loads(x)
        except json.JSONDecodeError:
            return None
    return x

def sanatize_hazards(x: Any) -> list[dict]:
    x = _parse_json_maybe(x)

    if isinstance(x, dict) and isinstance(x.get("hazard_list"), list):
        x = x["hazard_list"]

    if not isinstance(x, list):
        return []

    out = []
    for i, row in enumerate(x, start=1):
        if not isinstance(row, dict):
            continue

        hazard_id = str(row.get("hazard_id", "") or "").strip()
        if not hazard_id:
            hazard_id = f"HZ-{i:03d}"

        clean = {
            "hazard_id": hazard_id,
            "description": str(row.get("description", "") or "").strip(),
            "hazard_category": str(row.get("hazard_category", "") or "").strip(),
            "person_affected": str(row.get("person_affected", "") or "").strip(),
        }


        if any(clean.values()):
            out.append(clean)

    return out

def sanatize_asil(x: Any) -> list[dict]:
    x = _parse_json_maybe(x)


    if isinstance(x, dict):
        for k in ("asil_assessment", "items", "records"):
            v = x.get(k)
            if isinstance(v, list):
                x = v
                break

    if not isinstance(x, list):
        return []

    out = []
    for row in x:
        if not isinstance(row, dict):
            continue

        clean = {
            "hazard_id": str(row.get("hazard_id", "") or "").strip(),
            "hazard_description": str(row.get("hazard_description", "") or "").strip(),
            "severity": str(row.get("severity", "") or "").strip(),
            "exposure": str(row.get("exposure", "") or "").strip(),
            "controllability": str(row.get("controllability", "") or "").strip(),
            "asil": str(row.get("asil", "") or "").strip(),
            "reasoning": str(row.get("reasoning", "") or "").strip(),
        }

        if any(clean.values()):
            out.append(clean)

    return out



def sanatize_physical_impacts(x: Any) -> list[dict]:
    x = _parse_json_maybe(x)


    if isinstance(x, dict) and isinstance(x.get("physical_hazards"), list):
        x = x["physical_hazards"]

    if not isinstance(x, list):
        return []

    out: list[dict] = []
    for row in x:
        if not isinstance(row, dict):
            continue

        clean = {

            "hazard_id": str(row.get("hazard_id", "") or "").strip(),


            "hazard": str(row.get("hazard", "") or "").strip(),
            "harm_description": str(row.get("harm_description", "") or "").strip(),
            "physical_value": str(row.get("physical_value", "") or "").strip(),
            "impact_class": str(row.get("impact_class", "") or "").strip(),
        }

        if any(clean.values()):
            out.append(clean)

    return out

def sanatize_failures(x):

    if isinstance(x, str) and x.strip():
        try:
            x = json.loads(x)
        except json.JSONDecodeError:
            return []


    if isinstance(x, dict):
        x = x.get("failure") or x.get("failures") or x.get("items") or []

    if not isinstance(x, list):
        return []

    out = []
    for r in x:
        if not isinstance(r, dict):
            continue

        hz = r.get("hazard", {})
        if isinstance(hz, str):
            hz = {"description": hz}
        if not isinstance(hz, dict):
            hz = {}

        out.append({
            "actuator": (r.get("actuator") or "").strip(),
            "failure_mode": (r.get("failure_mode") or "").strip(),
            "failure_description": (r.get("failure_description") or "").strip(),


            "hazard_description": (hz.get("description") or "").strip(),
            "hazard_category": (hz.get("hazard_category") or "").strip(),
            "person_affected": (hz.get("person_affected") or "").strip(),
        })

    out = [r for r in out if r["actuator"] or r["failure_description"] or r["failure_mode"]]
    return out

