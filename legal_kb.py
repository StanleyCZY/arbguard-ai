from typing import Any

LEGAL_KB: list[dict[str, Any]] = [
    {
        "id": "nyc_1958",
        "name": "New York Convention (1958)",
        "category": "Treaties & Conventions",
        "applicable_tasks": ["clause", "cite"],
        "summary": (
            "Governs recognition and enforcement of arbitration agreements and"
            " foreign arbitral awards across contracting states."
        ),
        "key_points": [
            (
                "Art. II: Courts shall refer parties to arbitration unless the"
                " agreement is null and void, inoperative, or incapable of being"
                " performed."
            ),
            (
                "Art. V: Sets exhaustive refusal grounds including invalid"
                " arbitration agreement, lack of due process, excess of"
                " authority, or public policy."
            ),
        ],
        "rule_constraints": (
            "Evaluate whether clause defects or procedural flaws risk refusal"
            " of recognition/enforcement under New York Convention Art. II or"
            " Art. V."
        ),
        "reference_url": "https://www.newyorkconvention.org/",
        "keywords": [
            "new york convention",
            "enforcement",
            "award",
            "article v",
            "article ii",
            "public policy",
            "seat",
        ],
    },
    {
        "id": "uncitral_ml",
        "name": "UNCITRAL Model Law on International Commercial Arbitration",
        "category": "Model Laws",
        "applicable_tasks": ["clause", "cite", "redfern"],
        "summary": (
            "Provides foundational statutory rules for international commercial"
            " arbitration, including competence-competence and separability."
        ),
        "key_points": [
            (
                "Art. 16(1): The arbitral tribunal may rule on its own"
                " jurisdiction; an arbitration clause is treated as independent"
                " of the main contract."
            ),
            (
                "Art. 18 & Art. 19: Equal treatment of parties, full opportunity"
                " to present a case, and party autonomy over procedure subject"
                " to tribunal control."
            ),
        ],
        "rule_constraints": (
            "Assess tribunal jurisdiction, separability, procedural fairness,"
            " and equal treatment under UNCITRAL Model Law principles where"
            " applicable."
        ),
        "reference_url": (
            "https://uncitral.un.org/en/texts/arbitration/modellaw/commercial_arbitration"
        ),
        "keywords": [
            "uncitral",
            "model law",
            "article 16",
            "article 18",
            "separability",
            "jurisdiction",
            "competence",
        ],
    },
    {
        "id": "iba_evidence_2020",
        "name": (
            "IBA Rules on the Taking of Evidence in International Arbitration"
            " (2020)"
        ),
        "category": "Procedural & Evidentiary Rules",
        "applicable_tasks": ["redfern"],
        "summary": (
            "Standardizes document production requests (Redfern Schedule),"
            " relevance/materiality tests, and evidentiary objections."
        ),
        "key_points": [
            (
                "Art. 3(3): Requests must identify specific documents or narrow"
                " categories, state relevance and materiality to the outcome,"
                " and address custody/control."
            ),
            (
                "Art. 9(2): Grounds for objection include lack of sufficient"
                " relevance/materiality, privilege/legal impediment,"
                " unreasonable burden, and commercial confidentiality."
            ),
        ],
        "rule_constraints": (
            "Evaluate every document request against IBA Rules Art. 3(3)"
            " specificity/relevance/materiality and Art. 9(2) proportionality,"
            " privilege, burden, and confidentiality."
        ),
        "reference_url": "https://www.ibanet.org/",
        "keywords": [
            "iba",
            "redfern",
            "document",
            "disclosure",
            "production",
            "privilege",
            "confidentiality",
            "burden",
        ],
    },
    {
        "id": "ciarb_ai_2025",
        "name": "CIArb Guideline on the Use of AI in Arbitration (2025)",
        "category": "Soft Law & Guidelines",
        "applicable_tasks": ["cite", "clause", "redfern"],
        "summary": (
            "Addresses human oversight, verification duties, and"
            " confidentiality when using AI tools in arbitration."
        ),
        "key_points": [
            (
                "AI outputs require independent human verification against"
                " authoritative sources and must not be treated as settled"
                " law."
            ),
            (
                "Confidential or privileged information must be safeguarded in"
                " accordance with applicable rules and tribunal directions."
            ),
        ],
        "rule_constraints": (
            "Flag unverified legal assertions for manual verification and"
            " highlight confidentiality/oversight risks under CIArb AI"
            " guidance."
        ),
        "reference_url": "https://www.ciarb.org/",
        "keywords": [
            "ciarb",
            "ai",
            "hallucination",
            "citation",
            "verification",
            "confidentiality",
        ],
    },
    {
        "id": "fiona_trust_2007",
        "name": "Fiona Trust & Holding Corp v Privalov [2007] UKHL 40",
        "category": "Leading Authorities",
        "applicable_tasks": ["cite", "clause"],
        "summary": (
            "Landmark authority on broad construction of arbitration clauses and"
            " separability against allegations of underlying contract fraud or"
            " bribery."
        ),
        "key_points": [
            (
                "Commercial parties are presumed to intend one-stop dispute"
                " resolution unless clear wording excludes specific claims."
            ),
            (
                "Allegations that the main contract was induced by fraud or"
                " bribery do not by themselves invalidate the arbitration clause"
                " unless aimed specifically at it."
            ),
        ],
        "rule_constraints": (
            "Check whether clause scope or fraud/separability arguments match"
            " or misstate Fiona Trust principles."
        ),
        "reference_url": "https://www.bailii.org/uk/cases/UKHL/2007/40.html",
        "keywords": [
            "fiona trust",
            "separability",
            "fraud",
            "bribery",
            "scope",
            "construction",
        ],
    },
    {
        "id": "sulamerica_2012",
        "name": "Sulamérica Cia Nacional de Seguros SA v Enesa [2012] EWCA Civ 638",
        "category": "Leading Authorities",
        "applicable_tasks": ["cite", "clause"],
        "summary": (
            "Key authority on governing law of the arbitration agreement,"
            " seat/law interplay, and anti-suit/interim relief context."
        ),
        "key_points": [
            (
                "Distinguishes the governing law of the substantive contract"
                " from the governing law of the arbitration agreement and the"
                " law of the seat."
            ),
            (
                "Highlights how choice of seat shapes supervisory court"
                " jurisdiction and procedural enforcement."
            ),
        ],
        "rule_constraints": (
            "Verify claims involving governing law of the arbitration"
            " agreement, seat selection, or interim/anti-suit relief against"
            " Sulamerica principles."
        ),
        "reference_url": "https://www.bailii.org/ew/cases/EWCA/Civ/2012/638.html",
        "keywords": [
            "sulamerica",
            "governing law",
            "seat",
            "interim",
            "anti-suit",
            "arbitration agreement",
        ],
    },
]


def get_law_by_id(law_id: str) -> dict[str, Any] | None:
  for item in LEGAL_KB:
    if item["id"] == law_id:
      return item
  return None


def retrieve_relevant_laws(
    task_key: str,
    user_text: str,
    selected_law_id: str | None = None,
    limit: int = 3,
) -> list[dict[str, Any]]:
  """Retrieve relevant laws by task, keyword overlap, and optional user selection."""
  text_lower = (user_text or "").lower()
  scored: list[tuple[int, dict[str, Any]]] = []

  for item in LEGAL_KB:
    score = 0
    if task_key in item.get("applicable_tasks", []):
      score += 2
    if selected_law_id and item["id"] == selected_law_id:
      score += 4
    for kw in item.get("keywords", []):
      if kw.lower() in text_lower:
        score += 3
    if score > 0:
      scored.append((score, item))

  scored.sort(key=lambda pair: pair[0], reverse=True)
  if scored:
    return [item for _, item in scored[:limit]]

  fallback = [
      item for item in LEGAL_KB if task_key in item.get("applicable_tasks", [])
  ]
  return fallback[:limit] if fallback else LEGAL_KB[:limit]


def format_laws_for_prompt(laws: list[dict[str, Any]]) -> str:
  """Format matched laws into a grounding block injected into the model prompt."""
  if not laws:
    return ""

  lines = [
      "=== GROUNDING LEGAL KNOWLEDGE BASE ===",
      (
          "Base your legal reasoning, risk assessment, and drafting/ruling"
          " recommendations primarily on these authorities and rules where"
          " applicable. Do not invent citations or claim a legal source is"
          " verified unless grounded here or clearly marked for manual check."
      ),
  ]
  for law in laws:
    lines.append(f"- Authority: {law['name']} [{law['category']}]")
    lines.append(f"  Summary: {law['summary']}")
    for kp in law.get("key_points", []):
      lines.append(f"  Key Rule/Point: {kp}")
    if law.get("rule_constraints"):
      lines.append(f"  Mandatory Check: {law['rule_constraints']}")
  lines.append("=== END KNOWLEDGE BASE ===")
  return "\n".join(lines)