import ast
import datetime
import io
import json
import os
from typing import Any

from dotenv import load_dotenv
import streamlit as st

from legal_kb import LEGAL_KB, get_law_by_id
from prompts import SAMPLE_CLAUSE, SAMPLE_REQUESTS, SAMPLE_SUBMISSION
from services import AuditTimeoutError, run_ai_audit
from validators import clean_text

load_dotenv()

MAX_UPLOAD_CHARS = 4000

st.set_page_config(
    page_title="ArbGuard AI v2.0",
    page_icon="⚖️",
    layout="wide",
)


def inject_targeted_styles() -> None:
  active_idx = st.session_state.get("active_history_idx", 0)
  nth = active_idx + 1
  st.markdown(
      f"""
      <style>
      .arb-clean-text {{
          font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
          font-size: 0.88rem;
          line-height: 1.48;
      }}

      /* Remove vertical gaps inside the session history list container */
      .st-key-hist_list_box [data-testid="stVerticalBlock"] {{
          gap: 2px !important;
      }}

      .st-key-hist_list_box [data-testid="stElementContainer"] {{
          margin-bottom: 0 !important;
      }}

      .st-key-hist_list_box button,
      .st-key-hist_list_box button > div,
      .st-key-hist_list_box button [data-testid="stMarkdownContainer"] {{
          width: 100% !important;
          display: flex !important;
          justify-content: flex-start !important;
          align-items: center !important;
          text-align: left !important;
      }}

      .st-key-hist_list_box button {{
          font-size: 0.83rem !important;
          font-weight: 400 !important;
          line-height: 1.25 !important;
          min-height: 1.8rem !important;
          height: 1.8rem !important;
          padding: 3px 6px !important;
          margin: 0 !important;
          border: none !important;
          border-radius: 6px !important;
          background: transparent !important;
          color: rgba(243, 244, 246, 0.85) !important;
      }}

      .st-key-hist_list_box button p {{
          width: 100% !important;
          text-align: left !important;
          white-space: nowrap !important;
          overflow: hidden !important;
          text-overflow: ellipsis !important;
          font-size: 0.83rem !important;
          font-weight: 400 !important;
          margin: 0 !important;
      }}

      .st-key-hist_list_box button:hover {{
          background: rgba(255, 255, 255, 0.06) !important;
      }}

      /* Highlight active item by background fill only */
      .st-key-hist_list_box [data-testid="stElementContainer"]:nth-child({nth}) button {{
          background: rgba(255, 255, 255, 0.13) !important;
          color: #ffffff !important;
      }}

      .hist-snapshot-box {{
          user-select: text;
          -webkit-user-select: text;
          padding: 7px 9px;
          border-radius: 6px;
          background: rgba(255, 255, 255, 0.04);
          border: 1px solid rgba(255, 255, 255, 0.08);
          font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
          font-size: 0.8rem;
          font-weight: 400;
          line-height: 1.42;
          max-height: 145px;
          overflow-y: auto;
          white-space: pre-wrap;
          word-break: break-word;
          margin: 6px 0 8px 0;
      }}

      .kb-detail-card {{
          padding: 8px 10px;
          border-radius: 8px;
          background: rgba(255, 255, 255, 0.03);
          border: 1px solid rgba(255, 255, 255, 0.08);
          font-size: 0.83rem;
          line-height: 1.48;
          margin-top: 6px;
          margin-bottom: 8px;
      }}

      .redfern-field {{
          font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
          font-size: 0.86rem;
          line-height: 1.48;
          margin-bottom: 6px;
      }}

      .redfern-label {{
          font-weight: 600;
      }}
      </style>
      """,
      unsafe_allow_html=True,
  )


def init_state() -> None:
  defaults: dict[str, Any] = {
      "clause_text_area": "",
      "cite_text_area": "",
      "redfern_text_area": "",
      "clause_res": None,
      "cite_res": None,
      "redfern_res": None,
      "session_history": [],
      "active_history_idx": 0,
      "show_history_details": False,
      "selected_kb_id": LEGAL_KB[0]["id"] if LEGAL_KB else "",
  }
  for key, val in defaults.items():
    if key not in st.session_state:
      st.session_state[key] = val


def _get_default_api_key() -> str:
  env_key = os.getenv("GEMINI_API_KEY", "").strip()
  if env_key:
    return env_key
  try:
    secret_key = st.secrets.get("GEMINI_API_KEY", "")
    return str(secret_key).strip() if secret_key else ""
  except Exception:
    return ""


def _extract_uploaded_text(uploaded_file: Any) -> tuple[str, str | None]:
  if uploaded_file is None:
    return "", None

  name = str(getattr(uploaded_file, "name", "") or "").lower()
  raw_bytes = uploaded_file.getvalue()

  if name.endswith(".txt"):
    for enc in ("utf-8", "utf-8-sig", "gbk", "cp1252", "latin-1"):
      try:
        return raw_bytes.decode(enc), None
      except UnicodeDecodeError:
        continue
    return raw_bytes.decode("utf-8", errors="replace"), None

  if name.endswith(".pdf"):
    try:
      from pypdf import PdfReader  # type: ignore

      reader = PdfReader(io.BytesIO(raw_bytes))
      pages = [page.extract_text() or "" for page in reader.pages]
      text = "\n".join(p.strip() for p in pages if p.strip())
      if not text.strip():
        return "", "No extractable text found in PDF."
      return text, None
    except ImportError:
      return (
          "",
          "PDF upload requires `pypdf`. Run `pip install pypdf` in your"
          " `.venv`.",
      )
    except Exception as exc:
      return "", f"Failed to read PDF: {exc}"

  if name.endswith(".docx"):
    try:
      import docx  # type: ignore

      doc = docx.Document(io.BytesIO(raw_bytes))
      parts = [
          p.text.strip() for p in doc.paragraphs if p.text and p.text.strip()
      ]
      text = "\n".join(parts)
      if not text.strip():
        return "", "No extractable text found in DOCX."
      return text, None
    except ImportError:
      return (
          "",
          "DOCX upload requires `python-docx`. Run `pip install python-docx`"
          " in your `.venv`.",
      )
    except Exception as exc:
      return "", f"Failed to read DOCX: {exc}"

  return "", "Unsupported file type. Please upload `.txt`, `.pdf`, or `.docx`."


def render_file_uploader_into_state(
    label: str,
    uploader_key: str,
    target_area_key: str,
    loaded_sig_key: str,
) -> None:
  uploaded = st.file_uploader(
      label,
      type=["txt", "pdf", "docx"],
      key=uploader_key,
  )
  if uploaded is None:
    st.session_state.pop(loaded_sig_key, None)
    st.session_state.pop(f"{loaded_sig_key}_truncated", None)
    return

  sig = f"{uploaded.name}:{uploaded.size}"
  if st.session_state.get(loaded_sig_key) != sig:
    extracted, err = _extract_uploaded_text(uploaded)
    if err:
      st.warning(err)
      return

    cleaned = clean_text(extracted)
    truncated = len(cleaned) > MAX_UPLOAD_CHARS
    if truncated:
      cleaned = cleaned[:MAX_UPLOAD_CHARS]

    st.session_state[target_area_key] = cleaned
    st.session_state[loaded_sig_key] = sig
    st.session_state[f"{loaded_sig_key}_truncated"] = truncated

  if st.session_state.get(f"{loaded_sig_key}_truncated"):
    st.info(
        f"Loaded `{uploaded.name}` and truncated to {MAX_UPLOAD_CHARS}"
        " characters to prevent 504 timeouts."
    )
  else:
    st.caption(f"Loaded `{uploaded.name}` into input box.")


def _format_meta_value(val: Any) -> str:
  if val is None:
    return ""
  if isinstance(val, (list, tuple, set)):
    items = [clean_text(str(x)).strip(" \"'[]") for x in val if str(x).strip()]
    return ", ".join(x for x in items if x)

  text = clean_text(str(val)).strip()
  if text.startswith("[") and text.endswith("]"):
    try:
      parsed = ast.literal_eval(text)
      if isinstance(parsed, (list, tuple, set)):
        items = [
            clean_text(str(x)).strip(" \"'[]") for x in parsed if str(x).strip()
        ]
        return ", ".join(x for x in items if x)
    except Exception:
      pass
    text = text.strip("[]")

  text = text.replace("UNVERIFIED_MANUAL_CHECK", "Manual Check Required")
  if "_" in text and text.isupper():
    text = text.replace("_", " ").title()
  return text.strip()


def _strip_internal_fields(result: dict[str, Any]) -> dict[str, Any]:
  return {k: v for k, v in result.items() if not k.startswith("_")}


def _build_clause_markdown(res: dict[str, Any]) -> str:
  lines = [
      "# ArbGuard AI — ClauseShield Audit Report",
      f"- **Risk Level:** {_format_meta_value(res.get('risk_level', 'N/A'))}",
  ]
  gen_at = clean_text(res.get("_generated_at", ""))
  if gen_at:
    lines.append(f"- **Generated At:** {gen_at}")
  model_used = _format_meta_value(res.get("model_used", ""))
  if model_used:
    lines.append(f"- **Model:** {model_used}")

  elements = res.get("elements") or {}
  if elements:
    lines.extend(["", "## Extracted Elements"])
    for k, v in elements.items():
      lines.append(f"- **{clean_text(str(k))}:** {_format_meta_value(v)}")

  issues = res.get("issues") or []
  if issues:
    lines.extend(["", "## Identified Issues"])
    for idx, issue in enumerate(issues, start=1):
      title = clean_text(issue.get("title", f"Issue {idx}"))
      lines.append(f"### {idx}. {title}")
      exp = clean_text(issue.get("explanation", ""))
      if exp:
        lines.append(exp)
      basis = _format_meta_value(issue.get("basis_type", ""))
      auth = _format_meta_value(issue.get("authorities", ""))
      if basis or auth:
        lines.append(f"- *Basis:* {basis} | *Authorities:* {auth}")

  revised = clean_text(res.get("revised_clause", ""))
  if revised:
    lines.extend(["", "## Suggested Enforceable Revision", "", revised])

  return "\n".join(lines).strip() + "\n"


def _build_redfern_markdown(res: dict[str, Any]) -> str:
  lines = [
      "# ArbGuard AI — Redfern Schedule Report",
      f"- **Risk Level:** {_format_meta_value(res.get('risk_level', 'N/A'))}",
  ]
  gen_at = clean_text(res.get("_generated_at", ""))
  if gen_at:
    lines.append(f"- **Generated At:** {gen_at}")
  model_used = _format_meta_value(res.get("model_used", ""))
  if model_used:
    lines.append(f"- **Model:** {model_used}")

  rows = res.get("schedule") or []
  for idx, r in enumerate(rows, start=1):
    req_no = _pick_first_non_empty(r, ["req_no", "request_no", "id"]) or str(idx)
    ruling = (
        _pick_first_non_empty(r, ["recommended_ruling", "ruling", "decision"])
        or "PENDING REVIEW"
    )
    docs = _pick_first_non_empty(
        r,
        [
            "requested_docs",
            "documents",
            "requested_documents",
            "document_request",
        ],
    )
    rel = _pick_first_non_empty(
        r, ["relevance_materiality", "relevance", "materiality"]
    )
    prop = _pick_first_non_empty(
        r,
        [
            "proportionality_burden_check",
            "proportionality_burden",
            "proportionality",
            "burden",
        ],
    )
    basis = _pick_first_non_empty(
        r, ["rule_basis", "legal_basis", "iba_rules", "authority"]
    )

    lines.extend(["", f"## Request #{req_no} — {ruling}"])
    if docs:
      lines.append(f"- **Requested Documents:** {docs}")
    if rel:
      lines.append(f"- **Relevance & Materiality:** {rel}")
    if prop:
      lines.append(f"- **Proportionality & Burden:** {prop}")
    if basis:
      lines.append(f"- **Legal Basis:** {basis}")
    lines.append(f"- **Recommended Ruling:** {ruling}")

  advice = clean_text(res.get("timetable_advice", ""))
  if advice:
    lines.extend(["", "## Procedural Timetable Guidance", "", advice])

  return "\n".join(lines).strip() + "\n"


def _store_audit_result(state_key: str, result: dict[str, Any]) -> None:
  enriched = dict(result)
  enriched["_generated_at"] = datetime.datetime.now().strftime(
      "%Y-%m-%d %H:%M:%S"
  )
  st.session_state[state_key] = enriched


def render_result_timestamp(result: dict[str, Any]) -> None:
  gen_at = clean_text(result.get("_generated_at", ""))
  model_used = _format_meta_value(result.get("model_used", ""))
  parts: list[str] = []
  if gen_at:
    parts.append(f"Generated at: {gen_at}")
  if model_used:
    parts.append(f"Model: {model_used}")
  if parts:
    st.caption("  ·  ".join(parts))


def append_session_history(
    module_name: str, user_text: str, result: dict[str, Any]
) -> None:
  now = datetime.datetime.now()
  lines = [
      line.strip(" -•\t")
      for line in user_text.strip().splitlines()
      if line.strip()
  ]
  raw_title = lines[0] if lines else f"{module_name} Audit"
  title = raw_title[:32] + "..." if len(raw_title) > 32 else raw_title

  entry = {
      "title": title,
      "time": now.strftime("%H:%M:%S"),
      "datetime": now.strftime("%Y-%m-%d %H:%M:%S"),
      "module": module_name,
      "risk_level": str(result.get("risk_level", "N/A")).upper(),
      "input_text": user_text,
      "result": _strip_internal_fields(result),
  }
  st.session_state["session_history"].insert(0, entry)
  st.session_state["active_history_idx"] = 0
  st.session_state["show_history_details"] = False


def get_risk_palette(risk_level: str) -> tuple[str, str, str, str]:
  level = str(risk_level or "").strip().upper()
  if level == "HIGH":
    return (
        "#f87171",
        "rgba(220, 38, 38, 0.14)",
        "rgba(248, 113, 113, 0.45)",
        "HIGH RISK",
    )
  if level == "MEDIUM":
    return (
        "#fbbf24",
        "rgba(217, 119, 6, 0.14)",
        "rgba(251, 191, 36, 0.45)",
        "MEDIUM RISK",
    )
  if level == "LOW":
    return (
        "#4ade80",
        "rgba(22, 163, 74, 0.14)",
        "rgba(74, 222, 128, 0.45)",
        "LOW RISK",
    )
  return (
      "#9ca3af",
      "rgba(156, 163, 175, 0.12)",
      "rgba(156, 163, 175, 0.35)",
      level or "UNKNOWN",
  )


def render_risk_badge(risk_level: str) -> None:
  fg, bg, border, label = get_risk_palette(risk_level)
  st.markdown(
      f"""
      <div style="
          display: inline-block;
          padding: 4px 12px;
          border-radius: 999px;
          background-color: {bg};
          color: {fg};
          border: 1px solid {border};
          font-weight: 600;
          font-size: 0.78rem;
          letter-spacing: 0.03em;
          margin-bottom: 8px;
      ">{label}</div>
      """,
      unsafe_allow_html=True,
  )


def render_ruling_badge(ruling: str) -> str:
  r_upper = ruling.strip().upper()
  if any(k in r_upper for k in ("REJECT", "DENY", "REFUSE", "HIGH")):
    fg, bg, border = (
        "#f87171",
        "rgba(220, 38, 38, 0.14)",
        "rgba(248, 113, 113, 0.45)",
    )
  elif any(k in r_upper for k in ("GRANT", "ALLOW", "ACCEPT", "LOW")):
    fg, bg, border = (
        "#4ade80",
        "rgba(22, 163, 74, 0.14)",
        "rgba(74, 222, 128, 0.45)",
    )
  else:
    fg, bg, border = (
        "#fbbf24",
        "rgba(217, 119, 6, 0.14)",
        "rgba(251, 191, 36, 0.45)",
    )

  return (
      f'<span style="display:inline-block;padding:2px 8px;border-radius:999px;'
      f"background:{bg};color:{fg};border:1px solid {border};"
      f'font-size:0.75rem;font-weight:600;">{ruling}</span>'
  )


def render_matched_laws(result: dict[str, Any]) -> None:
  laws = result.get("matched_laws") or []
  if not laws:
    return
  with st.expander("Grounded Legal Knowledge Base Authorities", expanded=False):
    for law in laws:
      name = _format_meta_value(law.get("name", "Unknown Authority"))
      url = law.get("reference_url", "")
      if url:
        st.markdown(f"- **{name}** — [Open Reference]({url})")
      else:
        st.markdown(f"- **{name}**")


def render_session_history_section() -> None:
  history = st.session_state["session_history"]
  st.sidebar.markdown("---")
  st.sidebar.subheader("Session History (Temp)")
  st.sidebar.caption("Clears automatically on page refresh.")

  if not history:
    st.sidebar.caption("No records in this session yet.")
    return

  active_idx = min(st.session_state["active_history_idx"], len(history) - 1)
  st.session_state["active_history_idx"] = active_idx

  with st.sidebar.container(key="hist_list_box"):
    for i, item in enumerate(history):
      title = item.get("title") or f"{item['module']} Audit"
      if st.button(
          title, key=f"hist_title_btn_{i}", use_container_width=True
      ):
        st.session_state["active_history_idx"] = i
        st.rerun()

  current = history[active_idx]
  fg, bg, border, label = get_risk_palette(current["risk_level"])

  st.sidebar.caption(
      f"Time: {current.get('datetime', current.get('time', ''))}"
  )

  st.sidebar.markdown(
      f'<div class="arb-clean-text" style="margin:2px 0 5px 0;">'
      f'Module: <b>{clean_text(current["module"])}</b> &nbsp;·&nbsp; '
      f'<span style="padding:2px 8px;border-radius:999px;background:{bg};'
      f'color:{fg};border:1px solid {border};font-weight:600;font-size:0.74rem;">{label}</span>'
      f"</div>",
      unsafe_allow_html=True,
  )

  st.sidebar.markdown(
      f'<div class="hist-snapshot-box">{clean_text(current["input_text"])}</div>',
      unsafe_allow_html=True,
  )

  res_obj = current.get("result") or {}
  if res_obj.get("timetable_advice"):
    st.sidebar.caption(clean_text(res_obj["timetable_advice"])[:200])

  if st.sidebar.button(
      "Clear History", key="btn_clear_history", use_container_width=True
  ):
    st.session_state["session_history"] = []
    st.rerun()


def render_sidebar() -> tuple[str, str | None]:
  with st.sidebar:
    st.header("Configuration & Guardrails")
    default_key = _get_default_api_key()
    api_key = st.text_input(
        "Gemini API Key",
        value=default_key,
        type="password",
        help="Enter your Gemini API key for this session.",
    )

    st.info(
        "**Data Privacy Notice:** Do NOT upload confidential client or case"
        " data. Use synthetic demo cases only."
    )

    st.markdown("---")
    st.subheader("Legal Knowledge Base")
    st.caption(
        "Select a law, rule, or authority to read its full scope and open"
        " reference links."
    )

    selected_law_id: str | None = None
    if LEGAL_KB:
      law_ids = [item["id"] for item in LEGAL_KB]
      current_idx = (
          law_ids.index(st.session_state["selected_kb_id"])
          if st.session_state["selected_kb_id"] in law_ids
          else 0
      )
      chosen_id = st.selectbox(
          "Choose Law / Rule / Authority",
          options=law_ids,
          index=current_idx,
          format_func=lambda lid: (
              get_law_by_id(lid)["name"] if get_law_by_id(lid) else lid
          ),
          key="kb_law_selector",
      )
      st.session_state["selected_kb_id"] = chosen_id
      selected_law_id = chosen_id

      law_obj = get_law_by_id(chosen_id)
      if law_obj:
        points_html = "".join(
            f'<div style="margin-top:5px;">• {clean_text(kp)}</div>'
            for kp in law_obj.get("key_points", [])
        )
        constraint_html = ""
        if law_obj.get("rule_constraints"):
          constraint_html = (
              '<div style="margin-top:6px;padding-top:6px;border-top:1px solid'
              ' rgba(255,255,255,0.08);">'
              f'<b>AI Check Focus:</b> {clean_text(law_obj["rule_constraints"])}'
              "</div>"
          )

        st.markdown(
            f'<div class="kb-detail-card">'
            f'<div><b>Authority:</b> {clean_text(law_obj.get("name", ""))}</div>'
            f'<div style="margin-top:2px;"><b>Category:</b> {clean_text(law_obj.get("category", "General"))}</div>'
            f'<div style="margin-top:5px;">{clean_text(law_obj.get("summary", ""))}</div>'
            f"{points_html}"
            f"{constraint_html}"
            f"</div>",
            unsafe_allow_html=True,
        )
        ref_url = law_obj.get("reference_url", "")
        if ref_url:
          st.link_button(
              f"Open {law_obj['name']} Reference",
              ref_url,
              use_container_width=True,
          )

    render_session_history_section()

    st.markdown("---")
    st.caption("Version: v2.0 (KB Grounding, Session History & UI Refinement)")

  return api_key.strip(), selected_law_id


def render_clause_tab(api_key: str, selected_law_id: str | None) -> None:
  left, right = st.columns([1, 1.25])

  with left:
    st.subheader("Input Arbitration Clause")
    if st.button("Load Sample Pathological Clause", key="btn_s1"):
      st.session_state["clause_text_area"] = SAMPLE_CLAUSE
      st.rerun()

    render_file_uploader_into_state(
        label="Optional: Upload Clause File (.txt / .pdf / .docx)",
        uploader_key="clause_file_uploader",
        target_area_key="clause_text_area",
        loaded_sig_key="clause_loaded_file_sig",
    )

    clause_input = st.text_area(
        "Paste clause here:",
        height=180,
        key="clause_text_area",
    )

    if st.button("Run Clause Audit", type="primary", key="btn_run_clause"):
      if not api_key:
        st.warning("Please enter your Gemini API Key in the sidebar first.")
      elif not clause_input.strip():
        st.warning("Please enter an arbitration clause to audit.")
      else:
        try:
          with st.spinner("Auditing arbitration clause..."):
            res = run_ai_audit(
                task_key="clause",
                user_text=clause_input,
                api_key=api_key,
                selected_law_id=selected_law_id,
            )
          _store_audit_result("clause_res", res)
          append_session_history("ClauseShield", clause_input, res)
        except AuditTimeoutError:
          st.warning(
              "The AI service is temporarily unavailable (504/503). "
              "Your input has been preserved. Please try again shortly."
          )
        except Exception as exc:
          st.error(f"Audit error: {exc}")

  with right:
    st.subheader("Audit & Repair Output")
    res = st.session_state["clause_res"]
    if not res:
      st.info("Run a clause audit to see risk analysis and suggested revision.")
      return

    render_result_timestamp(res)
    render_risk_badge(res.get("risk_level", ""))
    render_matched_laws(res)

    st.markdown("**Extracted Clause Elements:**")
    st.json(res.get("elements", {}))

    for idx, issue in enumerate(res.get("issues", []), start=1):
      title = clean_text(issue.get("title", f"Issue {idx}"))
      with st.expander(f"⚠️ {title}", expanded=(idx == 1)):
        st.write(clean_text(issue.get("explanation", "")))
        basis = _format_meta_value(issue.get("basis_type", ""))
        auth = _format_meta_value(issue.get("authorities", ""))
        meta_parts = []
        if basis:
          meta_parts.append(f"Basis Type: {basis}")
        if auth:
          meta_parts.append(f"Authorities: {auth}")
        if meta_parts:
          st.caption("  |  ".join(meta_parts))

    st.markdown("### Suggested Enforceable Revision (Draft for Review)")
    revised_text = clean_text(res.get("revised_clause", ""))
    st.text_area(
        "Enforceable Clause Draft",
        value=revised_text,
        height=240,
        key="clause_revised_large_box",
    )

    exp_col1, exp_col2 = st.columns(2)
    with exp_col1:
      st.download_button(
          label="Export Clause Audit Report (JSON)",
          data=json.dumps(
              _strip_internal_fields(res), indent=2, ensure_ascii=False
          ),
          file_name="clause_audit_report.json",
          mime="application/json",
          use_container_width=True,
          key="btn_export_clause_json",
      )
    with exp_col2:
      st.download_button(
          label="Export Clause Audit Report (Markdown)",
          data=_build_clause_markdown(res),
          file_name="clause_audit_report.md",
          mime="text/markdown",
          use_container_width=True,
          key="btn_export_clause_md",
      )


def render_cite_tab(api_key: str, selected_law_id: str | None) -> None:
  left, right = st.columns([1, 1.25])

  with left:
    st.subheader("Input Legal Submission / Draft Award")
    if st.button("Load Sample Hallucinated Draft", key="btn_s2"):
      st.session_state["cite_text_area"] = SAMPLE_SUBMISSION
      st.rerun()

    render_file_uploader_into_state(
        label="Optional: Upload Submission File (.txt / .pdf / .docx)",
        uploader_key="cite_file_uploader",
        target_area_key="cite_text_area",
        loaded_sig_key="cite_loaded_file_sig",
    )

    cite_input = st.text_area(
        "Paste legal text here:",
        height=180,
        key="cite_text_area",
    )

    if st.button("Run Hallucination Audit", type="primary", key="btn_run_cite"):
      if not api_key:
        st.warning("Please enter your Gemini API Key in the sidebar first.")
      elif not cite_input.strip():
        st.warning("Please enter legal submission or draft award text.")
      else:
        try:
          with st.spinner("Auditing citations and legal principles..."):
            res = run_ai_audit(
                task_key="cite",
                user_text=cite_input,
                api_key=api_key,
                selected_law_id=selected_law_id,
            )
          _store_audit_result("cite_res", res)
          append_session_history("CiteVerify", cite_input, res)
        except AuditTimeoutError:
          st.warning(
              "The AI service is temporarily unavailable (504/503). "
              "Your input has been preserved. Please try again shortly."
          )
        except Exception as exc:
          st.error(f"Audit error: {exc}")

  with right:
    st.subheader("Citation & Context Audit")
    res = st.session_state["cite_res"]
    if not res:
      st.info("Run a citation audit to inspect authority reliability.")
      return

    render_result_timestamp(res)
    render_risk_badge(res.get("risk_level", ""))
    render_matched_laws(res)

    warning = clean_text(res.get("compliance_warning", ""))
    if warning:
      st.warning(warning)

    for item in res.get("citations", []):
      cit = clean_text(item.get("citation", ""))
      status = _format_meta_value(item.get("status", ""))
      reason = clean_text(item.get("reason", ""))
      auth = _format_meta_value(item.get("authority", ""))
      note = _format_meta_value(item.get("verification_note", ""))

      with st.expander(f"{cit} — {status}", expanded=True):
        st.write(reason)
        meta_parts = []
        if auth:
          meta_parts.append(f"Legal Basis: {auth}")
        if note:
          meta_parts.append(f"Check Note: {note}")
        if meta_parts:
          st.caption("  |  ".join(meta_parts))

    st.markdown("---")
    verified = st.checkbox(
        "I confirm I have independently verified all authorities against primary"
        " legal sources (CIArb 2025 Guideline).",
        key="cite_human_verified",
    )
    st.download_button(
        label="Export Compliance Audit Log (JSON)",
        data=json.dumps(
            _strip_internal_fields(res), indent=2, ensure_ascii=False
        ),
        file_name="cite_audit_log.json",
        mime="application/json",
        disabled=not verified,
        key="btn_export_cite_json",
    )


def _pick_first_non_empty(row: dict[str, Any], keys: list[str]) -> str:
  for k in keys:
    val = _format_meta_value(row.get(k, ""))
    if val:
      return val
  return ""


def render_redfern_tab(api_key: str, selected_law_id: str | None) -> None:
  left, right = st.columns([1, 1.35])

  with left:
    st.subheader("Input Dispute Focus & Document Requests")
    if st.button("Load Sample Overbroad Requests", key="btn_s3"):
      st.session_state["redfern_text_area"] = SAMPLE_REQUESTS
      st.rerun()

    render_file_uploader_into_state(
        label="Optional: Upload Requests File (.txt / .pdf / .docx)",
        uploader_key="redfern_file_uploader",
        target_area_key="redfern_text_area",
        loaded_sig_key="redfern_loaded_file_sig",
    )

    redfern_input = st.text_area(
        "Paste dispute focus and document requests:",
        height=200,
        key="redfern_text_area",
    )

    if st.button(
        "Generate Redfern Schedule", type="primary", key="btn_run_redfern"
    ):
      if not api_key:
        st.warning("Please enter your Gemini API Key in the sidebar first.")
      elif not redfern_input.strip():
        st.warning("Please enter dispute focus and document requests.")
      else:
        try:
          with st.spinner("Generating Redfern Schedule..."):
            res = run_ai_audit(
                task_key="redfern",
                user_text=redfern_input,
                api_key=api_key,
                selected_law_id=selected_law_id,
            )
          _store_audit_result("redfern_res", res)
          append_session_history("RedfernAI", redfern_input, res)
        except AuditTimeoutError:
          st.warning(
              "The AI service is temporarily unavailable (504/503). "
              "Your input has been preserved. Please try again shortly."
          )
        except Exception as exc:
          st.error(f"Audit error: {exc}")

  with right:
    st.subheader("Generated Redfern Schedule (IBA Rules)")
    res = st.session_state["redfern_res"]
    if not res:
      st.info(
          "Run RedfernAI to generate a structured schedule and ruling guidance."
      )
      return

    render_result_timestamp(res)
    render_risk_badge(res.get("risk_level", ""))
    render_matched_laws(res)

    rows = res.get("schedule", [])
    for idx, r in enumerate(rows, start=1):
      req_no = _pick_first_non_empty(r, ["req_no", "request_no", "id"]) or str(idx)
      ruling = (
          _pick_first_non_empty(r, ["recommended_ruling", "ruling", "decision"])
          or "PENDING REVIEW"
      )
      docs = _pick_first_non_empty(
          r,
          [
              "requested_docs",
              "documents",
              "requested_documents",
              "document_request",
          ],
      )
      rel = _pick_first_non_empty(
          r, ["relevance_materiality", "relevance", "materiality"]
      )
      prop = _pick_first_non_empty(
          r,
          [
              "proportionality_burden_check",
              "proportionality_burden",
              "proportionality",
              "burden",
          ],
      )
      basis = _pick_first_non_empty(
          r, ["rule_basis", "legal_basis", "iba_rules", "authority"]
      )

      with st.expander(
          f"Request #{req_no}  ·  {ruling}",
          expanded=(idx == 1),
      ):
        if docs:
          st.markdown(
              f'<div class="redfern-field"><span class="redfern-label">Requested Documents:</span> {docs}</div>',
              unsafe_allow_html=True,
          )
        if rel:
          st.markdown(
              f'<div class="redfern-field"><span class="redfern-label">Relevance & Materiality:</span> {rel}</div>',
              unsafe_allow_html=True,
          )
        if prop:
          st.markdown(
              f'<div class="redfern-field"><span class="redfern-label">Proportionality & Burden:</span> {prop}</div>',
              unsafe_allow_html=True,
          )
        if basis:
          st.markdown(
              f'<div class="redfern-field"><span class="redfern-label">Legal Basis:</span> {basis}</div>',
              unsafe_allow_html=True,
          )
        st.markdown(
            f'<div class="redfern-field"><span class="redfern-label">Recommended Ruling:</span> {render_ruling_badge(ruling)}</div>',
            unsafe_allow_html=True,
        )

    advice = clean_text(res.get("timetable_advice", ""))
    if advice:
      st.info(f"**Procedural Timetable Guidance:** {advice}")

    exp_col1, exp_col2 = st.columns(2)
    with exp_col1:
      st.download_button(
          label="Export Redfern Schedule (JSON)",
          data=json.dumps(
              _strip_internal_fields(res), indent=2, ensure_ascii=False
          ),
          file_name="redfern_schedule.json",
          mime="application/json",
          use_container_width=True,
          key="btn_export_redfern_json",
      )
    with exp_col2:
      st.download_button(
          label="Export Redfern Schedule (Markdown)",
          data=_build_redfern_markdown(res),
          file_name="redfern_schedule.md",
          mime="text/markdown",
          use_container_width=True,
          key="btn_export_redfern_md",
      )


def main() -> None:
  inject_targeted_styles()
  init_state()
  api_key, selected_law_id = render_sidebar()

  st.title("⚖️ ArbGuard AI")
  st.caption(
      "Procedural Integrity & Efficiency Co-Pilot for International"
      " Arbitration (v2.0)"
  )

  tab1, tab2, tab3 = st.tabs([
      "1️⃣ ClauseShield",
      "2️⃣ CiteVerify",
      "3️⃣ RedfernAI",
  ])

  with tab1:
    render_clause_tab(api_key, selected_law_id)
  with tab2:
    render_cite_tab(api_key, selected_law_id)
  with tab3:
    render_redfern_tab(api_key, selected_law_id)


if __name__ == "__main__":
  main()