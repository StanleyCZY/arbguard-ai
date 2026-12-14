import json
import os
from dotenv import load_dotenv
from services import run_ai_audit

load_dotenv()


def evaluate(eval_path: str = "eval_set.json", report_path: str = "eval_report.json") -> dict:
  api_key = os.getenv("GEMINI_API_KEY", "").strip()
  if not api_key:
    raise RuntimeError("Missing GEMINI_API_KEY in environment or .env file.")

  with open(eval_path, "r", encoding="utf-8") as f:
    cases = json.load(f)

  total = len(cases)
  validation_passed = 0
  risk_exact_matches = 0

  # 针对“是否属于高风险（HIGH）”的二分类统计（聚焦严重风险漏报与误报）
  tp = 0  # 期望 HIGH，实际 HIGH
  fp = 0  # 期望非 HIGH，实际 HIGH（误报/过度报警）
  fn = 0  # 期望 HIGH，实际非 HIGH（漏报/风险遗漏）
  tn = 0  # 期望非 HIGH，实际非 HIGH

  details = []

  for case in cases:
    case_id = case["id"]
    task = case["task"]
    expected_risk = case["expected_risk"].upper()
    expected_high = bool(case["is_high_risk_expected"])

    try:
      result = run_ai_audit(task, case["input"], api_key)
      actual_risk = str(result.get("risk_level", "")).upper()
      passed_validation = actual_risk in {"HIGH", "MEDIUM", "LOW"}
      if passed_validation:
        validation_passed += 1

      actual_high = actual_risk == "HIGH"
      if actual_risk == expected_risk:
        risk_exact_matches += 1

      if expected_high and actual_high:
        tp += 1
        outcome = "TP"
      elif not expected_high and actual_high:
        fp += 1
        outcome = "FP (False Alarm)"
      elif expected_high and not actual_high:
        fn += 1
        outcome = "FN (Missed High Risk)"
      else:
        tn += 1
        outcome = "TN"

      details.append({
          "id": case_id,
          "task": task,
          "category": case["category"],
          "expected_risk": expected_risk,
          "actual_risk": actual_risk,
          "validation_passed": passed_validation,
          "exact_match": actual_risk == expected_risk,
          "outcome": outcome,
          "error": None,
      })
      print(
          f"[{case_id}] ({task}) expected={expected_risk} | actual={actual_risk}"
          f" | valid={passed_validation} | {outcome}"
      )

    except Exception as exc:
      if expected_high:
        fn += 1
      details.append({
          "id": case_id,
          "task": task,
          "category": case["category"],
          "expected_risk": expected_risk,
          "actual_risk": "ERROR",
          "validation_passed": False,
          "exact_match": False,
          "outcome": "ERROR",
          "error": str(exc),
      })
      print(f"[{case_id}] ({task}) ERROR: {exc}")

  validation_rate = (validation_passed / total) if total else 0.0
  exact_match_rate = (risk_exact_matches / total) if total else 0.0
  false_negative_rate = (fn / (tp + fn)) if (tp + fn) else 0.0
  false_positive_rate = (fp / (fp + tn)) if (fp + tn) else 0.0
  high_risk_precision = (tp / (tp + fp)) if (tp + fp) else 0.0
  high_risk_recall = (tp / (tp + fn)) if (tp + fn) else 0.0

  summary = {
      "total_cases": total,
      "validation_pass_rate": round(validation_rate, 4),
      "exact_risk_match_rate": round(exact_match_rate, 4),
      "high_risk_confusion": {"TP": tp, "FP": fp, "FN": fn, "TN": tn},
      "high_risk_precision": round(high_risk_precision, 4),
      "high_risk_recall": round(high_risk_recall, 4),
      "false_negative_rate_fnr": round(false_negative_rate, 4),
      "false_positive_rate_fpr": round(false_positive_rate, 4),
  }

  report = {"summary": summary, "details": details}
  with open(report_path, "w", encoding="utf-8") as f:
    json.dump(report, f, indent=2, ensure_ascii=False)

  print("\n=== v1.1 Micro-Evaluation Summary ===")
  print(f"Total Cases               : {total}")
  print(f"Validation Pass Rate      : {validation_rate:.1%} ({validation_passed}/{total})")
  print(f"Exact Risk Level Match    : {exact_match_rate:.1%} ({risk_exact_matches}/{total})")
  print(f"HIGH Risk Precision       : {high_risk_precision:.1%}")
  print(f"HIGH Risk Recall          : {high_risk_recall:.1%}")
  print(f"HIGH Risk False Negatives : {false_negative_rate:.1%} (FN={fn})")
  print(f"HIGH Risk False Positives : {false_positive_rate:.1%} (FP={fp})")
  print(f"\nSaved detailed report to {report_path}")

  return report


if __name__ == "__main__":
  evaluate()