import json
import time
from google import genai
from google.genai import types
from prompts import PROMPTS
from validators import ValidationError, validate_audit_result


def _call_gemini(
    client: genai.Client, task_key: str, user_text: str, extra_hint: str = ""
) -> dict:
  prompt_text = (
      user_text
      if not extra_hint
      else f"{user_text}\n\n[Formatting Retry Note: {extra_hint}]"
  )
  response = client.models.generate_content(
      model="gemini-3.5-flash-lite",
      contents=prompt_text,
      config=types.GenerateContentConfig(
          system_instruction=PROMPTS[task_key],
          response_mime_type="application/json",
          temperature=0.1,
      ),
  )
  parsed = json.loads(response.text)
  return validate_audit_result(task_key, parsed)


def run_ai_audit(
    task_key: str, user_text: str, api_key: str, max_retries: int = 1
) -> dict:
  client = genai.Client(api_key=api_key)
  last_err: Exception | None = None

  for attempt in range(max_retries + 2):
    hint = (
        f"Previous output failed validation ({last_err}). Return strictly"
        " valid JSON matching all required keys and allowed enum values."
        if attempt > 0 and last_err
        else ""
    )
    try:
      return _call_gemini(client, task_key, user_text, extra_hint=hint)
    except Exception as err:
      err_str = str(err)
      is_transient = (
          "503" in err_str
          or "UNAVAILABLE" in err_str
          or "429" in err_str
      )
      if (
          isinstance(err, (json.JSONDecodeError, ValidationError, RuntimeError))
          or is_transient
      ):
        last_err = err
        if attempt < max_retries + 1:
          time.sleep(1.5 * (attempt + 1))
          continue
      raise

  raise ValidationError(f"Validation failed after retry: {last_err}")