import re
from typing import Any

ALLOWED_RISK_LEVELS = {"HIGH", "MEDIUM", "LOW"}
ALLOWED_CITE_STATUSES = {
    "SUSPICIOUS / HIGH RISK",
    "MISSTATED PRINCIPLE",
    "NEEDS MANUAL CHECK",
}
ALLOWED_RULINGS = {
    "GRANT",
    "DENY",
    "PARTIAL_GRANT",
    "GRANTED",
    "REJECTED",
}


class ValidationError(ValueError):
  """Raised when model output fails structural or domain validation."""


def clean_text(value: Any) -> str:
  text = str(value or "").strip()
  # 修复偶发的连续重复词或常见词缀重复（如 confidentialityity -> confidentiality）
  text = re.sub(r"([a-zA-Z]{4,})\1\b", r"\1", text, flags=re.IGNORECASE)
  text = re.sub(r"\b(\w+)(\s+\1\b)+", r"\1", text, flags=re.IGNORECASE)
  return re.sub(r"\s+", " ", text).strip()


def _require_dict(data: Any, label: str) -> dict[str, Any]:
  if not isinstance(data, dict):
    raise ValidationError(f"{label} must be a JSON object.")
  return data


def _require_non_empty_str(value: Any, field_name: str) -> str:
  cleaned = clean_text(value)
  if not cleaned:
    raise ValidationError(f"Missing or empty required string: '{field_name}'.")
  return cleaned


def _normalize_risk_level(value: Any) -> str:
  upper = clean_text(value).upper()
  if upper not in ALLOWED_RISK_LEVELS:
    raise ValidationError(f"Invalid risk_level: '{value}'.")
  return upper


def validate_clause_result(data: Any) -> dict[str, Any]:
  obj = _require_dict(data, "ClauseShield output")
  risk_level = _normalize_risk_level(obj.get("risk_level"))

  raw_elements = _require_dict(obj.get("elements"), "elements")
  element_keys = ["institution", "rules", "seat", "venue", "scope"]
  elements = {k: clean_text(raw_elements.get(k)) or "Not specified" for k in element_keys}

  raw_issues = obj.get("issues")
  if not isinstance(raw_issues, list):
    raise ValidationError("'issues' must be a list.")

  issues = []
  for idx, item in enumerate(raw_issues):
    if not isinstance(item, dict):
      raise ValidationError(f"issues[{idx}] must be an object.")
    title = _require_non_empty_str(item.get("title"), f"issues[{idx}].title")
    explanation = _require_non_empty_str(
        item.get("explanation"), f"issues[{idx}].explanation"
    )
    raw_auth = item.get("authorities")
    if not isinstance(raw_auth, list):
      raise ValidationError(f"issues[{idx}].authorities must be a list.")
    authorities = [clean_text(a) for a in raw_auth if clean_text(a)]
    if not authorities:
      authorities = ["Unverified Source - Manual Check Required"]

    basis_type = clean_text(item.get("basis_type")).upper()
    if basis_type not in {"RULE", "CASE", "UNVERIFIED_MANUAL_CHECK"}:
      basis_type = "UNVERIFIED_MANUAL_CHECK"

    issues.append({
        "title": title,
        "explanation": explanation,
        "authorities": authorities,
        "basis_type": basis_type,
    })

  revised_clause = _require_non_empty_str(
      obj.get("revised_clause"), "revised_clause"
  )

  return {
      "risk_level": risk_level,
      "elements": elements,
      "issues": issues,
      "revised_clause": revised_clause,
  }


def validate_cite_result(data: Any) -> dict[str, Any]:
  obj = _require_dict(data, "CiteVerify output")
  risk_level = _normalize_risk_level(obj.get("risk_level"))
  compliance_warning = clean_text(obj.get("compliance_warning")) or (
      "Mandatory human verification required against primary legal authorities"
      " (CIArb AI Guideline 2025)."
  )

  raw_cites = obj.get("citations")
  if not isinstance(raw_cites, list) or not raw_cites:
    raise ValidationError("'citations' must be a non-empty list.")

  citations = []
  for idx, item in enumerate(raw_cites):
    if not isinstance(item, dict):
      raise ValidationError(f"citations[{idx}] must be an object.")
    citation = _require_non_empty_str(
        item.get("citation"), f"citations[{idx}].citation"
    )
    status = clean_text(item.get("status")).upper()
    if status not in ALLOWED_CITE_STATUSES:
      status = "NEEDS MANUAL CHECK"
    reason = _require_non_empty_str(
        item.get("reason"), f"citations[{idx}].reason"
    )
    authority = (
        clean_text(item.get("authority"))
        or "Unverified Source - Manual Check Required"
    )
    verification_note = (
        clean_text(item.get("verification_note"))
        or "Verify primary case text and procedural posture manually."
    )

    citations.append({
        "citation": citation,
        "status": status,
        "reason": reason,
        "authority": authority,
        "verification_note": verification_note,
    })

  return {
      "risk_level": risk_level,
      "citations": citations,
      "compliance_warning": compliance_warning,
  }


def validate_redfern_result(data: Any) -> dict[str, Any]:
  obj = _require_dict(data, "RedfernAI output")
  risk_level = _normalize_risk_level(obj.get("risk_level"))
  timetable_advice = clean_text(obj.get("timetable_advice")) or (
      "Confirm document production deadlines and confidentiality protocol in"
      " Procedural Order."
  )

  raw_schedule = obj.get("schedule")
  if not isinstance(raw_schedule, list) or not raw_schedule:
    raise ValidationError("'schedule' must be a non-empty list.")

  schedule = []
  for idx, row in enumerate(raw_schedule):
    if not isinstance(row, dict):
      raise ValidationError(f"schedule[{idx}] must be an object.")
    req_no = clean_text(row.get("req_no")) or str(idx + 1)
    requested_docs = _require_non_empty_str(
        row.get("requested_docs"), f"schedule[{idx}].requested_docs"
    )
    relevance_materiality = _require_non_empty_str(
        row.get("relevance_materiality"),
        f"schedule[{idx}].relevance_materiality",
    )
    proportionality_burden_check = _require_non_empty_str(
        row.get("proportionality_burden_check"),
        f"schedule[{idx}].proportionality_burden_check",
    )
    ruling = clean_text(row.get("recommended_ruling")).upper()
    if ruling not in ALLOWED_RULINGS:
      raise ValidationError(
          f"schedule[{idx}].recommended_ruling invalid: '{row.get('recommended_ruling')}'."
      )
    rule_basis = (
        clean_text(row.get("rule_basis"))
        or "IBA Rules on the Taking of Evidence (2020) Arts. 3(3) & 9(2)."
    )

    schedule.append({
        "req_no": req_no,
        "requested_docs": requested_docs,
        "relevance_materiality": relevance_materiality,
        "proportionality_burden_check": proportionality_burden_check,
        "recommended_ruling": ruling,
        "rule_basis": rule_basis,
    })

  return {
      "risk_level": risk_level,
      "schedule": schedule,
      "timetable_advice": timetable_advice,
  }


VALIDATORS = {
    "clause": validate_clause_result,
    "cite": validate_cite_result,
    "redfern": validate_redfern_result,
}


def validate_audit_result(task_key: str, raw_data: Any) -> dict[str, Any]:
  validator = VALIDATORS.get(task_key)
  if not validator:
    raise ValidationError(f"Unknown task_key: '{task_key}'.")
  return validator(raw_data)