import json
import os
from dotenv import load_dotenv
import streamlit as st
from prompts import SAMPLE_CLAUSE, SAMPLE_REQUESTS, SAMPLE_SUBMISSION
from services import run_ai_audit
from validators import clean_text

load_dotenv()

st.set_page_config(
    page_title="ArbGuard AI | International Arbitration Co-Pilot",
    page_icon="⚖️",
    layout="wide",
)

# --- 初始化输入框状态（修复 Load Sample 按钮绑定） ---
if "clause_text_area" not in st.session_state:
  st.session_state["clause_text_area"] = SAMPLE_CLAUSE
if "cite_text_area" not in st.session_state:
  st.session_state["cite_text_area"] = SAMPLE_SUBMISSION
if "redfern_text_area" not in st.session_state:
  st.session_state["redfern_text_area"] = SAMPLE_REQUESTS


def render_risk_badge(risk_level: str | None, label_prefix: str = "Overall Risk Level"):
  level = clean_text(risk_level).upper()
  styles = {
      "LOW": (
          "#14532d",
          "#dcfce7",
          "#22c55e",
          "LOW RISK",
      ),
      "MEDIUM": (
          "#713f12",
          "#fef9c3",
          "#eab308",
          "MEDIUM RISK",
      ),
      "HIGH": (
          "#7f1d1d",
          "#fee2e2",
          "#ef4444",
          "HIGH RISK",
      ),
  }
  if level not in styles:
    st.info(f"{label_prefix}: **{level or 'UNKNOWN'}**")
    return

  text_color, bg_color, border_color, badge_text = styles[level]
  st.markdown(
      f"""
      <div style="
          display: inline-flex;
          align-items: center;
          gap: 8px;
          padding: 8px 14px;
          margin: 4px 0 12px 0;
          border-radius: 8px;
          background-color: {bg_color};
          border: 1.5px solid {border_color};
          color: {text_color};
          font-weight: 700;
          font-size: 14px;
      ">
          <span>{label_prefix}:</span>
          <span style="
              padding: 2px 8px;
              border-radius: 6px;
              background-color: {border_color};
              color: #ffffff;
              font-size: 12px;
              letter-spacing: 0.5px;
          ">{badge_text}</span>
      </div>
      """,
      unsafe_allow_html=True,
  )


# --- 侧边栏 ---
with st.sidebar:
  st.header("⚙️ Configuration & Guardrails")
  api_key = st.text_input(
      "Gemini API Key",
      value=os.getenv("GEMINI_API_KEY", ""),
      type="password",
      help="Loaded from .env, Streamlit Secrets, or environment variables",
  )
  st.info(
      "🔒 **Data Privacy Notice:** Do NOT upload confidential client or case"
      " data. Use synthetic demo cases only."
  )
  st.markdown("""
    **Embedded Legal Frameworks:**
- CIArb AI Guideline (2025)
- IBA Rules on Evidence (2020)
- UNCITRAL Model Law & NY Convention
    """)
  st.caption("Version: v1.1 (Python Validation & Traceability)")

st.title("⚖️ ArbGuard AI")
st.caption(
    "Procedural Integrity & Efficiency Co-Pilot for International Arbitration"
)

tab1, tab2, tab3 = st.tabs([
    "1️⃣ ClauseShield",
    "2️⃣ CiteVerify",
    "3️⃣ RedfernAI",
])

# === TAB 1: ClauseShield ===
with tab1:
  col1, col2 = st.columns([1, 1.2])
  with col1:
    st.subheader("Input Arbitration Clause")
    if st.button("Load Sample Pathological Clause", key="btn_s1"):
      st.session_state["clause_text_area"] = SAMPLE_CLAUSE
    clause_text = st.text_area(
        "Paste clause here:",
        height=180,
        key="clause_text_area",
    )
    run_c1 = st.button("Run Clause Audit", type="primary", key="run_c1")

  with col2:
    st.subheader("Audit & Repair Output")
    if run_c1:
      if not api_key:
        st.error("Please set GEMINI_API_KEY in .env or enter it in the sidebar.")
      else:
        with st.spinner(
            "Auditing & validating against seat, institution & rules..."
        ):
          try:
            st.session_state["clause_res"] = run_ai_audit(
                "clause", clause_text, api_key
            )
          except Exception as e:
            st.error(f"Audit error: {e}")

    if "clause_res" in st.session_state:
      res = st.session_state["clause_res"]
      render_risk_badge(res.get("risk_level"))
      st.write("**Extracted Clause Elements:**")
      st.json(res.get("elements", {}))
      for item in res.get("issues", []):
        with st.expander(f"⚠️ {item.get('title')}", expanded=True):
          st.write(item.get("explanation"))
          st.caption(
              f"Basis Type: {item.get('basis_type')} | Authorities: "
              + ", ".join(item.get("authorities", []))
          )
      st.write("**Suggested Enforceable Revision (Draft for Review):**")
      st.code(res.get("revised_clause", ""), language="text")

# === TAB 2: CiteVerify ===
with tab2:
  col1, col2 = st.columns([1, 1.2])
  with col1:
    st.subheader("Input Legal Submission / Draft Award")
    if st.button("Load Sample Hallucinated Draft", key="btn_s2"):
      st.session_state["cite_text_area"] = SAMPLE_SUBMISSION
    cite_text = st.text_area(
        "Paste legal text here:",
        height=200,
        key="cite_text_area",
    )
    run_c2 = st.button("Run Hallucination Audit", type="primary", key="run_c2")

  with col2:
    st.subheader("Citation & Context Audit")
    if run_c2:
      if not api_key:
        st.error("Please set GEMINI_API_KEY in .env or enter it in the sidebar.")
      else:
        with st.spinner(
            "Checking citations, context & validation schema..."
        ):
          try:
            st.session_state["cite_res"] = run_ai_audit(
                "cite", cite_text, api_key
            )
          except Exception as e:
            st.error(f"Audit error: {e}")

    if "cite_res" in st.session_state:
      res = st.session_state["cite_res"]
      render_risk_badge(res.get("risk_level"), label_prefix="Citation Risk Level")
      st.warning(res.get("compliance_warning", ""))
      for c in res.get("citations", []):
        st.markdown(f"**{c.get('citation')}** — `{c.get('status')}`")
        st.write(c.get("reason"))
        st.caption(
            f"Legal Basis: {c.get('authority')} | Check Note:"
            f" {c.get('verification_note')}"
        )
        st.divider()

      verified = st.checkbox(
          "I confirm I have independently verified all authorities against"
          " primary legal sources (CIArb 2025 Guideline).",
          key="human_verify_chk",
      )
      st.download_button(
          "Export Compliance Audit Log (JSON)",
          data=json.dumps(res, indent=2),
          file_name="cite_audit_log.json",
          disabled=not verified,
      )

# === TAB 3: RedfernAI ===
with tab3:
  col1, col2 = st.columns([1, 1.2])
  with col1:
    st.subheader("Input Dispute Focus & Document Requests")
    if st.button("Load Sample Overbroad Requests", key="btn_s3"):
      st.session_state["redfern_text_area"] = SAMPLE_REQUESTS
    req_text = st.text_area(
        "Paste requests here:",
        height=200,
        key="redfern_text_area",
    )
    run_c3 = st.button(
        "Generate Redfern Schedule", type="primary", key="run_c3"
    )

  with col2:
    st.subheader("Generated Redfern Schedule (IBA Rules)")
    if run_c3:
      if not api_key:
        st.error("Please set GEMINI_API_KEY in .env or enter it in the sidebar.")
      else:
        with st.spinner(
            "Evaluating specificity, proportionality & schema..."
        ):
          try:
            st.session_state["redfern_res"] = run_ai_audit(
                "redfern", req_text, api_key
            )
          except Exception as e:
            st.error(f"Audit error: {e}")

    if "redfern_res" in st.session_state:
      res = st.session_state["redfern_res"]
      render_risk_badge(res.get("risk_level"), label_prefix="Overbreadth Risk Level")
      schedule_rows = res.get("schedule", [])
      if schedule_rows:
        md_lines = [
            "| Req No. | Requested Docs | Relevance & Materiality |"
            " Proportionality & Burden | Rule Basis | Recommended Ruling |",
            "| :--- | :--- | :--- | :--- | :--- | :--- |",
        ]
        for row in schedule_rows:
          md_lines.append(
              f"| {clean_text(row.get('req_no')).replace('|', '\\\\|')} "
              f"| {clean_text(row.get('requested_docs')).replace('|', '\\\\|')} "
              f"| {clean_text(row.get('relevance_materiality')).replace('|', '\\\\|')} "
              f"| {clean_text(row.get('proportionality_burden_check')).replace('|', '\\\\|')} "
              f"| {clean_text(row.get('rule_basis')).replace('|', '\\\\|')} "
              f"| {clean_text(row.get('recommended_ruling')).replace('|', '\\\\|')} |"
          )
        st.markdown("\n".join(md_lines))
      st.info(
          "📅 **Procedural Timetable Guidance:**"
          f" {clean_text(res.get('timetable_advice', ''))}"
      )