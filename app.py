import json
import os
from dotenv import load_dotenv
from google import genai
from google.genai import types
import streamlit as st

load_dotenv()

st.set_page_config(
    page_title="ArbGuard AI | International Arbitration Co-Pilot",
    page_icon="⚖️",
    layout="wide",
)

# --- 预设演示数据（使用合成商业案例，符合合规要求） ---
SAMPLE_CLAUSE = """Any dispute, controversy or claim arising out of or relating to this contract shall be resolved by arbitration under the ICC Arbitration Rules at the Singapore International Arbitration Centre (SIAC) in Shanghai."""

SAMPLE_SUBMISSION = """In support of Company A's claim for damages, Counsel relies on three authorities:
1. Global Trade Corp v. Meridian Holdings [2024] UKSC 99, which establishes automatic punitive damages for minor supply delays.
2. Sattva Capital Corp. v. Creston Moly Corp [2014] SCC 53, which proves that isolated contract words must be read literally without considering surrounding commercial context.
3. Apex Logistics Ltd v. Horizon Shipping [2018] EWCA Civ 412, holding that limitation of liability clauses are always void in international sales."""

SAMPLE_REQUESTS = """Dispute Focus: Whether Company B delayed delivery of 5,000 industrial sensors in Q3 2025.
Document Requests by Company A:
1. All internal emails, text messages, and instant chats of all Company B employees from 2020 to 2026.
2. All financial statements, tax filings, and board minutes of Company B for the past five years.
3. Quality inspection logs and shipping manifests specifically for Batch #S-2025-Q3 sensors."""

# --- 系统规则提示词 ---
PROMPTS = {
    "clause": """You are ArbGuard ClauseShield, an international arbitration clause auditor.
Analyze the arbitration clause against UNCITRAL Model Law (Arts. 7, 8(1), 16(1), 34, 36), New York Convention (Arts. II, V(1)(a)), and leading cases (Insigma v Alstom [2009] SGCA 24, BNA v BNB [2019] SGCA 84, Fiona Trust v Privalov [2007] UKHL 40).
Return strictly valid JSON with keys:
- "risk_level": "HIGH" | "MEDIUM" | "LOW"
- "elements": {"institution": str, "rules": str, "seat": str, "venue": str, "scope": str}
- "issues": [{"title": str, "explanation": str, "authorities": [str]}]
- "revised_clause": str""",
    "cite": """You are ArbGuard CiteVerify, an AI hallucination and context auditor for arbitration submissions.
Audit the text against CIArb Guideline on the Use of AI in Arbitration (2025), Al-Haroun v QNB [2025] EWHC 1383, LaPaglia v Valve Corp, and Sattva Capital Corp v Creston Moly Corp (contractual interpretation requires reading the contract as a whole within its factual matrix).
Do not claim real-time database verification; flag suspicious, fabricated, misstated, or overruled authorities for mandatory human verification.
Return strictly valid JSON with keys:
- "risk_level": "HIGH" | "MEDIUM" | "LOW"
- "citations": [{"citation": str, "status": "SUSPICIOUS / HIGH RISK" | "MISSTATED PRINCIPLE" | "NEEDS MANUAL CHECK", "reason": str, "authority": str}]
- "compliance_warning": str""",
    "redfern": """You are ArbGuard RedfernAI, an international arbitration document production assistant.
Evaluate the requests against IBA Rules on the Taking of Evidence (2020) Arts. 3(3), 9(1), 9(2)(a), 9(2)(c), 9(2)(g), UNCITRAL Model Law Art. 18, ICC Rules Arts. 22 & 24, and cases (Angel Samuel Seda v Colombia PO2, South32 v Colombia PO2, Azienda Elettrica Ticinese v Germany PO2).
Return strictly valid JSON with keys:
- "risk_level": "HIGH" | "MEDIUM" | "LOW"
- "schedule": [{"req_no": str, "requested_docs": str, "relevance_materiality": str, "proportionality_burden_check": str, "recommended_ruling": str}]
- "timetable_advice": str""",
}


def run_ai_audit(task_key: str, user_text: str, api_key: str) -> dict:
  client = genai.Client(api_key=api_key)
  response = client.models.generate_content(
      model="gemini-3.5-flash-lite",
      contents=user_text,
      config=types.GenerateContentConfig(
          system_instruction=PROMPTS[task_key],
          response_mime_type="application/json",
          temperature=0.1,
      ),
  )
  return json.loads(response.text)


# --- 侧边栏 ---
with st.sidebar:
  st.header("⚙️ Configuration & Guardrails")
  api_key = st.text_input(
      "Gemini API Key",
      value=os.getenv("GEMINI_API_KEY", ""),
      type="password",
      help="Loaded from .env or system environment variables",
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
      st.session_state["clause_input"] = SAMPLE_CLAUSE
    clause_text = st.text_area(
        "Paste clause here:",
        value=st.session_state.get("clause_input", SAMPLE_CLAUSE),
        height=180,
    )
    run_c1 = st.button("Run Clause Audit", type="primary", key="run_c1")

  with col2:
    st.subheader("Audit & Repair Output")
    if run_c1:
      if not api_key:
        st.error("Please set GEMINI_API_KEY in .env or enter it in the sidebar.")
      else:
        with st.spinner("Auditing against seat, institution & rules..."):
          try:
            res = run_ai_audit("clause", clause_text, api_key)
            st.error(f"Overall Risk Level: **{res.get('risk_level')}**")
            st.write("**Extracted Clause Elements:**")
            st.json(res.get("elements", {}))
            for item in res.get("issues", []):
              with st.expander(
                  f"⚠️ {item.get('title')}", expanded=True
              ):
                st.write(item.get("explanation"))
                st.caption(
                    "Authorities: " + ", ".join(item.get("authorities", []))
                )
            st.write("**Suggested Enforceable Revision (Draft for Review):**")
            st.code(res.get("revised_clause", ""), language="text")
          except Exception as e:
            st.error(f"Audit error: {e}")

# === TAB 2: CiteVerify ===
with tab2:
  col1, col2 = st.columns([1, 1.2])
  with col1:
    st.subheader("Input Legal Submission / Draft Award")
    if st.button("Load Sample Hallucinated Draft", key="btn_s2"):
      st.session_state["cite_input"] = SAMPLE_SUBMISSION
    cite_text = st.text_area(
        "Paste legal text here:",
        value=st.session_state.get("cite_input", SAMPLE_SUBMISSION),
        height=200,
    )
    run_c2 = st.button("Run Hallucination Audit", type="primary", key="run_c2")

  with col2:
    st.subheader("Citation & Context Audit")
    if run_c2:
      if not api_key:
        st.error("Please set GEMINI_API_KEY in .env or enter it in the sidebar.")
      else:
        with st.spinner(
            "Checking citations & contractual interpretation context..."
        ):
          try:
            st.session_state["cite_res"] = run_ai_audit(
                "cite", cite_text, api_key
            )
          except Exception as e:
            st.error(f"Audit error: {e}")

    if "cite_res" in st.session_state:
      res = st.session_state["cite_res"]
      st.warning(res.get("compliance_warning", ""))
      for c in res.get("citations", []):
        st.markdown(f"**{c.get('citation')}** — `{c.get('status')}`")
        st.write(c.get("reason"))
        st.caption(f"Legal Basis: {c.get('authority')}")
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
      st.session_state["redfern_input"] = SAMPLE_REQUESTS
    req_text = st.text_area(
        "Paste requests here:",
        value=st.session_state.get("redfern_input", SAMPLE_REQUESTS),
        height=200,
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
            with st.spinner("Evaluating specificity & proportionality..."):
                try:
                    res = run_ai_audit("redfern", req_text, api_key)
                    schedule_rows = res.get("schedule", [])
                    if schedule_rows:
                        md_lines = [
                            "| Req No. | Requested Docs | Relevance & Materiality |"
                            " Proportionality & Burden | Recommended Ruling |",
                            "| :--- | :--- | :--- | :--- | :--- |",
                        ]
                        for row in schedule_rows:

                            def clean_cell(val):
                                return str(val or "").replace("|", "\\|").replace(
                                    "\n",
                                    " "
                                )


                            md_lines.append(
                                f"| {clean_cell(row.get('req_no'))} "
                                f"| {clean_cell(row.get('requested_docs'))} "
                                f"| {clean_cell(row.get('relevance_materiality'))} "
                                f"| {clean_cell(row.get('proportionality_burden_check'))} "
                                f"| {clean_cell(row.get('recommended_ruling'))} |"
                            )
                        st.markdown("\n".join(md_lines))
                    st.info(
                        f"📅 **Procedural Timetable Guidance:** {res.get('timetable_advice', '')}"
                    )
                except Exception as e:
                    st.error(f"Audit error: {e}")