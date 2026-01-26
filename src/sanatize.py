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



def _parse_json_maybe(x: Any) -> Any:
    if isinstance(x, str) and x.strip():
        try:
            return json.loads(x)
        except json.JSONDecodeError:
            return None
    return x

def _normalize_person_affected(value: Any) -> str:
    """Convert person_affected to a clean comma-separated string.

    Handles: list, string (possibly nested/escaped), or None.
    """
    if value is None:
        return ""

    # If it's already a list, join it
    if isinstance(value, list):
        # Recursively normalize each item in case of nested lists
        items = []
        for item in value:
            normalized = _normalize_person_affected(item)
            if normalized:
                items.append(normalized)
        return ", ".join(items)

    # If it's a string, check if it looks like a stringified list
    if isinstance(value, str):
        value = value.strip()
        if not value:
            return ""

        # Try to parse as JSON if it looks like a list
        if value.startswith("[") and value.endswith("]"):
            try:
                parsed = json.loads(value)
                if isinstance(parsed, list):
                    return _normalize_person_affected(parsed)
            except json.JSONDecodeError:
                pass

        # Try to unescape and parse nested strings
        if "\\'" in value or '\\"' in value:
            try:
                # Try multiple levels of unescaping
                unescaped = value.replace("\\'", "'").replace('\\"', '"')
                if unescaped.startswith("["):
                    parsed = json.loads(unescaped)
                    if isinstance(parsed, list):
                        return _normalize_person_affected(parsed)
            except (json.JSONDecodeError, ValueError):
                pass

        return value

    return str(value).strip()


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
            "person_affected": _normalize_person_affected(row.get("person_affected")),
        }


        if any(clean.values()):
            out.append(clean)

    return out

def sanatize_safety_rating(x: Any) -> dict:
    """Sanitize multi-domain safety rating output.

    Handles output from SafetyRatingDetermination which includes metadata
    about the standard used and a list of assessments.

    Supports: ASIL, SIL, DAL, PL, Medical classification, RAC
    """
    x = _parse_json_maybe(x)

    # Default structure
    result = {
        "standard": "",
        "standard_code": "",
        "domain": "",
        "assessment_key": "sil_assessment",
        "rating_field": "sil",
        "assessments": []
    }

    if not isinstance(x, dict):
        # Legacy format: plain list (assume ASIL)
        if isinstance(x, list):
            result["standard"] = "ISO 26262"
            result["standard_code"] = "ASIL"
            result["domain"] = "automotive"
            result["assessments"] = _sanatize_rating_items(x, "asil")
        return result

    # Extract metadata
    result["standard"] = str(x.get("standard", "") or "").strip()
    result["standard_code"] = str(x.get("standard_code", "") or "").strip()
    result["domain"] = str(x.get("domain", "") or "").strip()
    result["assessment_key"] = str(x.get("assessment_key", "sil_assessment") or "sil_assessment").strip()
    result["rating_field"] = str(x.get("rating_field", "sil") or "sil").strip()

    # Extract assessments from the appropriate key
    assessment_key = result["assessment_key"]
    rating_field = result["rating_field"]

    # Check for already-sanitized data first (has "assessments" key)
    # Then fall back to original format (has dynamic assessment_key like "sil_assessment")
    items = x.get("assessments") or x.get(assessment_key, [])

    if not isinstance(items, list):
        items = []

    result["assessments"] = _sanatize_rating_items(items, rating_field)

    return result


def _sanatize_rating_items(items: list, rating_field: str) -> list[dict]:
    """Sanitize individual rating assessment items."""
    out = []
    for row in items:
        if not isinstance(row, dict):
            continue

        # Common fields
        clean = {
            "hazard_id": str(row.get("hazard_id", "") or "").strip(),
            "hazard_description": str(row.get("hazard_description", "") or "").strip(),
            "reasoning": str(row.get("reasoning", "") or "").strip(),
        }

        # Rating value (dynamic field name)
        # Check for already-sanitized "rating" key first, then try domain-specific field
        clean["rating"] = str(row.get("rating") or row.get(rating_field, "") or "").strip()

        # Domain-specific parameters (preserve all that exist)
        param_fields = [
            "severity", "exposure", "controllability",  # ASIL
            "consequence", "frequency", "possibility", "probability",  # SIL (also PL uses severity/frequency/possibility)
            "failure_condition",  # DAL
            "harm_severity", "software_contribution",  # Medical
            "risk_level",  # Military (MIL-STD-882E) - derived from RAC
        ]
        for field in param_fields:
            if field in row:
                clean[field] = str(row.get(field, "") or "").strip()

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

def sanatize_safety_goals(x: Any) -> list[dict]:
    """Sanitize safety goals output.

    Expected input structure:
    {"safety_goals": [{"hazard": {...}, "goal_description": "..."}, ...]}

    Returns a flat list of goals with hazard info included.
    """
    x = _parse_json_maybe(x)

    if isinstance(x, dict) and isinstance(x.get("safety_goals"), list):
        x = x["safety_goals"]

    if not isinstance(x, list):
        return []

    out = []
    for i, row in enumerate(x, start=1):
        if not isinstance(row, dict):
            continue

        # Extract hazard info (can be nested or flattened)
        hz = row.get("hazard", {})
        if isinstance(hz, str):
            hz = {"description": hz}
        if not isinstance(hz, dict):
            hz = {}

        hazard_desc = str(hz.get("description") or row.get("hazard_description") or "").strip()
        hazard_cat = str(hz.get("hazard_category") or row.get("hazard_category") or "").strip()
        person_aff = hz.get("person_affected") or row.get("person_affected") or []
        if isinstance(person_aff, list):
            person_aff = ", ".join(str(p) for p in person_aff)
        person_aff = str(person_aff).strip()

        goal_id = str(row.get("goal_id", "") or "").strip()
        if not goal_id:
            goal_id = f"SG-{i:03d}"

        clean = {
            "goal_id": goal_id,
            "goal_description": str(row.get("goal_description", "") or "").strip(),
            "hazard_description": hazard_desc,
            "hazard_category": hazard_cat,
            "person_affected": person_aff,
        }

        if clean["goal_description"]:
            out.append(clean)

    return out


def sanatize_safety_requirements(x: Any) -> list[dict]:
    """Sanitize safety requirements output.

    Expected input structure:
    {"safety_requirements": [{"description": "...", "safety_goal": [...], "allocation": [...]}, ...]}

    Returns a flat list of requirements.
    """
    x = _parse_json_maybe(x)

    if isinstance(x, dict) and isinstance(x.get("safety_requirements"), list):
        x = x["safety_requirements"]

    if not isinstance(x, list):
        return []

    out = []
    for i, row in enumerate(x, start=1):
        if not isinstance(row, dict):
            continue

        req_id = str(row.get("requirement_id", "") or "").strip()
        if not req_id:
            req_id = f"SR-{i:03d}"

        # Handle safety_goal as list or string
        safety_goal = row.get("safety_goal", [])
        if isinstance(safety_goal, list):
            safety_goal = "; ".join(str(g) for g in safety_goal)
        safety_goal = str(safety_goal).strip()

        # Handle allocation as list or string
        allocation = row.get("allocation", [])
        if isinstance(allocation, list):
            allocation = ", ".join(str(a) for a in allocation)
        allocation = str(allocation).strip()

        clean = {
            "requirement_id": req_id,
            "description": str(row.get("description", "") or "").strip(),
            "safety_goal": safety_goal,
            "allocation": allocation,
        }

        if clean["description"]:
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

        # Handle both nested hazard format and already-flattened format
        hz = r.get("hazard", {})
        if isinstance(hz, str):
            hz = {"description": hz}
        if not isinstance(hz, dict):
            hz = {}

        # Get hazard fields - prefer nested format, fall back to flattened
        hazard_desc = (hz.get("description") or r.get("hazard_description") or "").strip()
        hazard_cat = (hz.get("hazard_category") or r.get("hazard_category") or "").strip()
        person_aff = hz.get("person_affected") or r.get("person_affected") or ""
        if isinstance(person_aff, list):
            person_aff = ", ".join(str(p) for p in person_aff)
        person_aff = str(person_aff).strip()

        out.append({
            "actuator": (r.get("actuator") or "").strip(),
            "failure_mode": (r.get("failure_mode") or "").strip(),
            "failure_description": (r.get("failure_description") or "").strip(),
            "hazard_description": hazard_desc,
            "hazard_category": hazard_cat,
            "person_affected": person_aff,
        })

    out = [r for r in out if r["actuator"] or r["failure_description"] or r["failure_mode"]]
    return out

