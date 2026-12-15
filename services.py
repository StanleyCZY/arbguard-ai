import json
import logging
import time
from typing import Any

from google import genai
from google.genai import types

from legal_kb import format_laws_for_prompt, retrieve_relevant_laws
from prompts import PROMPTS
from validators import ValidationError, validate_audit_result

PRIMARY_MODEL = "gemini-3.5-flash-lite"
FALLBACK_MODELS = ["gemini-3.5-flash", "gemini-3.8-flash"]
HTTP_TIMEOUT_MS = 30000

logger = logging.getLogger("arbguard")
if not logger.handlers:
  logging.basicConfig(level=logging.INFO, format="[%(levelname)s] %(message)s")


class EmptyResponseError(Exception):
  """Raised when a model returns an empty response payload."""


class AuditTimeoutError(RuntimeError):
  """Raised when upstream API times out or is unavailable after retries."""


def _is_429_quota(exc: Exception) -> bool:
  msg = str(exc).upper()
  return "429" in msg or "RESOURCE_EXHAUSTED" in msg


def _is_retriable_or_fallback_error(exc: Exception) -> bool:
  msg = str(exc).upper()
  return any(
      keyword in msg
      for keyword in (
          "503",
          "UNAVAILABLE",
          "504",
          "DEADLINE_EXCEEDED",
          "TIMEOUT",
          "TIMED OUT",
          "CONNECTIONERROR",
          "CONNECTERROR",
          "CONNECTION RESET",
          "CONNECTION REFUSED",
      )
  )


def _generate_and_validate(
    client: genai.Client,
    model_name: str,
    task_key: str,
    user_text: str,
    kb_context: str = "",
    extra_hint: str = "",
) -> dict[str, Any]:
  prompt_parts: list[str] = []
  if kb_context:
    prompt_parts.append(kb_context)
  prompt_parts.append(f"[User Input to Audit]\n{user_text}")
  if extra_hint:
    prompt_parts.append(extra_hint)

  prompt_text = "\n\n".join(prompt_parts)
  response = client.models.generate_content(
      model=model_name,
      contents=prompt_text,
      config=types.GenerateContentConfig(
          system_instruction=PROMPTS[task_key],
          response_mime_type="application/json",
          temperature=0.1,
      ),
  )

  raw_text = (response.text or "").strip()
  if not raw_text:
    raise EmptyResponseError(f"Empty response received from {model_name}.")

  parsed = json.loads(raw_text)
  return validate_audit_result(task_key, parsed)


def _call_with_model_fallback(
    client: genai.Client,
    task_key: str,
    user_text: str,
    kb_context: str = "",
    extra_hint: str = "",
) -> tuple[dict[str, Any], str]:
  """Try primary model first, then fallback models on 503/504, timeout, or connection errors."""
  models_to_try = [PRIMARY_MODEL] + [
      m for m in FALLBACK_MODELS if m != PRIMARY_MODEL
  ]
  last_exc: Exception | None = None

  for idx, model_name in enumerate(models_to_try):
    logger.info("Trying model %s...", model_name)
    try:
      result = _generate_and_validate(
          client=client,
          model_name=model_name,
          task_key=task_key,
          user_text=user_text,
          kb_context=kb_context,
          extra_hint=extra_hint,
      )
      return result, model_name
    except Exception as exc:
      last_exc = exc
      if _is_429_quota(exc):
        raise
      if _is_retriable_or_fallback_error(exc) and idx < len(models_to_try) - 1:
        logger.warning(
            "Model %s failed (%s). Switching to next model...",
            model_name,
            type(exc).__name__,
        )
        time.sleep(1.5 * (idx + 1))
        continue
      raise

  raise RuntimeError(f"All models failed: {last_exc}")


def run_ai_audit(
    task_key: str,
    user_text: str,
    api_key: str,
    selected_law_id: str | None = None,
    max_retries: int = 0,
) -> dict[str, Any]:
  if max_retries < 0:
    raise ValueError("max_retries cannot be negative.")
  if task_key not in PROMPTS:
    raise ValueError(f"Unsupported task_key: {task_key}")

  matched_laws = retrieve_relevant_laws(
      task_key=task_key,
      user_text=user_text,
      selected_law_id=selected_law_id,
      limit=3,
  )
  kb_context = format_laws_for_prompt(matched_laws)

  client = genai.Client(
      api_key=api_key,
      http_options=types.HttpOptions(timeout=HTTP_TIMEOUT_MS),
  )
  last_err: Exception | None = None

  for attempt in range(max_retries + 1):
    extra_hint = ""
    if attempt > 0 and isinstance(
        last_err, (json.JSONDecodeError, ValidationError)
    ):
      extra_hint = (
          f"[Formatting Retry Note: Previous output failed ({last_err}). "
          "Return strictly valid JSON matching all required keys and allowed"
          " enum values.]"
      )

    try:
      result, used_model = _call_with_model_fallback(
          client=client,
          task_key=task_key,
          user_text=user_text,
          kb_context=kb_context,
          extra_hint=extra_hint,
      )
      result["matched_laws"] = [
          {
              "id": law["id"],
              "name": law["name"],
              "reference_url": law.get("reference_url", ""),
          }
          for law in matched_laws
      ]
      result["model_used"] = used_model
      return result

    except (json.JSONDecodeError, ValidationError) as exc:
      last_err = exc
      if attempt < max_retries:
        time.sleep(1.5 * (attempt + 1))
        continue
      raise ValidationError(
          f"Audit output failed JSON/schema validation after {max_retries + 1}"
          f" attempts: {last_err}"
      ) from last_err

    except EmptyResponseError as exc:
      last_err = exc
      if attempt < max_retries:
        time.sleep(1.5 * (attempt + 1))
        continue
      raise RuntimeError(
          f"Model returned empty response after {max_retries + 1} attempts:"
          f" {last_err}"
      ) from last_err

    except Exception as exc:
      last_err = exc
      if _is_429_quota(exc):
        raise RuntimeError(
            "Gemini API quota or rate limit exceeded (429 RESOURCE_EXHAUSTED). "
            "Check your API key usage/billing limits and retry shortly."
        ) from exc
      if _is_retriable_or_fallback_error(exc):
        if attempt < max_retries:
          time.sleep(1.5 * (attempt + 1))
          continue
        raise AuditTimeoutError(
            f"Audit incomplete: upstream API timed out or was unavailable"
            f" after {attempt + 1} attempt(s) ({last_err}). No legal audit"
            " conclusion was generated; please retry shortly."
        ) from exc
      raise RuntimeError(
          f"Audit runtime/API error after {attempt + 1} attempt(s): {last_err}"
      ) from last_err

  raise RuntimeError(f"Unexpected audit failure: {last_err}")