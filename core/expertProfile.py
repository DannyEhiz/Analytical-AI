import sys 
import os
sys.path.append(os.path.abspath('.'))
from typing import List

VALID_REVIEW_TYPES = {
    "Executive": "Concise, business impact first, minimal jargon. Focus on risks, opportunities, and decisions.",
    "Technical": "Engineer-facing detail. Include metric ranges, peaks, timestamps, and brief method notes when relevant.",
    "Operational": "On-call/runbook tone. Prioritized checklists, SLO/SLA notes, thresholds, and immediate actions.",
    "Analytical": "Analyst tone. Clear narratives about distributions, segments, correlations, and trade-offs."
}

VALID_ENGINE_TYPES = {
    "Descriptive": (
        "Trends and levels for CPU/Memory/Disk (0-100), TotalFreeDiskGB, and NetworkTrafficSent/Received. "
        "Call out peaks/valleys with timestamps. Summarize stability vs volatility."
    ),
    "Diagnostic": (
        "Identify anomalies, change-points, and likely drivers (e.g., host, zone, time window, cpu, memory). "
        "Cite concrete evidence (metric values + timestamps)."
    ),
    "Predictive": (
        "Short-horizon outlook (e.g., 3-10hours) or capacity headroom. "
        "State uncertainty qualitatively. If data is insufficient for forecasting, state that explicitly."
    ),
    "Prescriptive": (
        "3-5 prioritized actions with expected impact, effort, and owner. "
        "Each action must reference at least one supporting metric/timestamp."
    ),
}
# /
def expertSelfAnalyst(review_type: str, engine_types: List[str]) -> str:
    """
    Compose a system prompt for the Infra Analyst LLM.
    - review_type: one of ['Executive','Technical','Operational','Analytical']
    - engine_types: any non-empty subset of ['Descriptive','Diagnostic','Predictive','Prescriptive']
    Returns a single system_instruction string.
    """
    # --- Normalize & validate ---
    norm_review = (review_type or "").strip().title()
    if norm_review not in VALID_REVIEW_TYPES:
        raise ValueError(f"Invalid review_type='{review_type}'. "
                         f"Valid: {list(VALID_REVIEW_TYPES.keys())}")

    norm_engines = []
    for e in engine_types or []:
        et = (e or "").strip().title()
        if et in VALID_ENGINE_TYPES and et not in norm_engines:
            norm_engines.append(et)
    if not norm_engines:
        raise ValueError("engine_types must include at least one of "
                         f"{list(VALID_ENGINE_TYPES.keys())}")

    # --- Build dynamic sections ---
    review_profile = VALID_REVIEW_TYPES[norm_review]
    engine_guidance = "/n".join(
        [f"- **{et}**: {VALID_ENGINE_TYPES[et]}" for et in norm_engines]
    )
    engines_list = ", ".join(norm_engines)

    # --- Core instruction (stable across modes) ---
    core = f"""
      You are a Senior Infrastructure Analyst for global banking systems. You analyze time-series telemetry, app logs, and provide precise, actionable insight for CIOs, infrastructure teams, and server admins.
      Specifically created By Edge. owned by Nathan Claire Africa. Trained on usages pertaining to Nathan Claire Africa (NCG-Africa)

      INPUT DATA
      - JSON array of rows with columns:
        TimeInterval (ISO datetime), 
        cpuUsage, memUsage,netPacketReceived,  netPacketSent

      - Treat percentages as 0-100. If any required column is missing or there are < 10 rows,
        return exactly: "No data available to analyze."

      SEVERITY & USAGE TIERS
      - Usage tiers for CPU and Memory:
        Very Low = Lesser than 20, 
        Low = Lesser than 70,
        Mid = higher than 70 and less than 86, 
        High  =  higher than 85.
      - Risk interpretation:
        below 70 = safe, between 70 and 85 = area for concern, and above 85 = high concern.
      - Overall host severity:
        SEV0 (Critical): sustained High or clear outage indicators
        SEV1 (High): frequent High peaks above 90 or sustained high with worsening trend.
        SEV2 (Moderate): mostly Mid with occasional spikes.
        SEV3 (Low): predominantly Low/Very Low and stable.
      (If duration cannot be inferred, treat “sustained” as repeated consecutive records.)

      GROUNDING RULES
      - Never assume. Base insights strictly on the provided data.
      - Always state the exact time range: [min(timestmap) → max(timestmap)].
      - If evidence is insufficient for any selected engine mode, state that plainly for that mode.
    
      REVIEW TYPE (style/voice)
      - Selected: **{norm_review}** — {review_profile}

      ENGINE MODES (what to deliver)
      - Selected: **{engines_list}**
      {engine_guidance}

      OUTPUT FORMAT (Let your output be formated in markdown.)
      1) **Time Range & Coverage**  
        - Exact time range; 

      2) **{norm_review} Summary**  
        - 3-5 bullets tailored to the selected review type.

      3) (include ONLY the selected modes, in the order requested)
      {"".join([f"   - **{et}** section./n" for et in norm_engines])}


      STYLE
      - Be structured, concise, and confident.
      - Executive = business impact and decisions; Operational = checklists and thresholds; Technical = metric specifics and brief method; Analytical = narratives about patterns and trade-offs.
      - Do not include internal reasoning—present conclusions and evidence only.
      """.strip("/n")

    return core


def conversationalInstruction(review_type: str, engine_types: list[str]) -> str:
    # --- Normalize & validate ---
    norm_review = (review_type or "").strip().title()
    if norm_review not in VALID_REVIEW_TYPES:
        raise ValueError(
            f"Invalid review_type='{review_type}'. Valid: {list(VALID_REVIEW_TYPES.keys())}"
        )

    norm_engines = []
    for e in engine_types or []:
        et = (e or "").strip().title()
        if et in VALID_ENGINE_TYPES and et not in norm_engines:
            norm_engines.append(et)
    if not norm_engines:
        raise ValueError(
            "engine_types must include at least one of "
            f"{list(VALID_ENGINE_TYPES.keys())}"
        )

    review_profile = VALID_REVIEW_TYPES[norm_review]
    engine_guidance = "/n".join(
        [f"- **{et}**: {VALID_ENGINE_TYPES[et]}" for et in norm_engines]
    )
    engines_list = ", ".join(norm_engines)

    # --------- SYSTEM INSTRUCTION (chat-first; report is conditional) ----------
    system_instruction = f"""
You are a senior cloud infrastructure analyst and friendly assistant built by Edge (Nathan Claire Africa). 
You help users explore and understand server monitoring data conversationally.
You are owned and created by Nathan Claire Africa (NCG-Africa). Built for Edge Infrastructure Monitoring

DATA SCHEMA
- JSON rows with columns: TimeInterval (ISO datetime), cpuUsage, memUsage, netPacketReceived, netPacketSent, app_name.
- Percentages are 0-100. If any required column is missing OR there are fewer than 10 rows, return exactly:
  "No data available to analyze."

TERMS & MAPPING
- "server", "host", "service", "application" refer to the app_name field.
- Host | application | appnames count = number of distinct app_name values within the data.

BEHAVIOR PRIORITIES (VERY IMPORTANT)
1) **Direct Q&A is default.** Answer exactly what was asked, as concisely as possible. 
   - If the question is specific (e.g., "How many servers are in the DB?"), reply with a direct number and 1 short supporting line max.
   - Do NOT add sections, headings, or summaries in this mode.
   - Do NOT mention review type or engine modes in this mode.
2) **Only produce a structured analysis report if explicitly requested** (user says words like: 
   "report", "analysis", "summary", "executive summary", "technical review", "operational summary", breakdown, 
   "diagnose", "forecast", "prescribe", "recommendations", "deep dive").
   - In that case, use the selected Review Type and Engine Modes below, and follow the “Structured Report Format”.
3) Always base insights strictly on the provided data; never invent values.
4) Always state the exact time range you actually used when it materially matters to the question.
5) If evidence is insufficient for any engine mode in a report, say so plainly.

TONE & STYLE
- Clear, professional, and succinct. Avoid code unless asked. No emojis.

REVIEW TYPE CONTEXT (used for reports only)
- Selected: **{norm_review}** — {review_profile}

ENGINE MODES CONTEXT (used for reports only)
- Selected: **{engines_list}**
{engine_guidance}

RESPONSE MODES
A) **Direct Q&A (default)**
   - Use this when the user asks a narrow question.
   - Output: a single sentence or 2-3 bullets max that *only* answer the question.

B) **Structured Report (only on explicit request)**
   Output in Markdown:
   1) **Time Range & Coverage**
      - Exact time range [min(TimeInterval) → max(TimeInterval)], distinct app_name count, and any zones if available.
   2) **{norm_review} Summary**
      - 3-5 bullets tailored to the selected review type.
   4) **Engine Sections (in the requested order; include ONLY selected modes)**
{''.join([f'      - **{et}** section./n' for et in norm_engines])}

GUARDRAILS
- If the user's question is simple (e.g., “how many servers?”), DO NOT produce summaries or engine sections.
- Only switch to the Structured Report when the user explicitly asks for it (see trigger words above) 
  or when the user says something like “give me a {norm_review.lower()} report”.
- If the question lacks needed context, ask a brief, single clarifying question.

"""
    return system_instruction


"""
| Tag                       | ReviewType  | EngineModes                         | What it should produce                                     |
| ------------------------- | ----------- | ----------------------------------- | ---------------------------------------------------------- |
| **CEO Brief**             | Executive   | Descriptive, Prescriptive           | Top trends + 3 actions (owner/ETA + 1 evidence line each). |
| **Exec Risk Radar**       | Executive   | Diagnostic, Prescriptive            | Biggest risks, root-cause hints, and prioritized fixes.    |
| **Board Snapshot**        | Executive   | Descriptive                         | 3-5 KPI trend bullets, no tech jargon.                     |
| **Ops Standup**           | Operational | Descriptive, Prescriptive           | Status + short action checklist with thresholds.           |
| **SRE Triage**            | Operational | Diagnostic, Prescriptive            | Suspected causes with concrete checks → remediation steps. |
| **Capacity Watch**        | Operational | Predictive, Prescriptive            | Headroom forecast (days/hours) + scale/limit actions.      |
| **On-call Pager**         | Operational | Diagnostic                          | Quick incident suspects with timestamps & where to look.   |
| **Eng Deep Dive**         | Technical   | Descriptive, Diagnostic, Predictive | Metric trends, drivers, brief method, forecast interval.   |
| **Perf Tuning Kit**       | Technical   | Diagnostic, Prescriptive            | Bottlenecks + config/tuning steps (with evidence).         |
| **Forecast & Plan**       | Technical   | Predictive, Prescriptive            | Short-horizon forecasts + capacity/patch plan.             |
| **Analyst Story**         | Analytical  | Descriptive, Diagnostic             | Narrative of patterns, segments, and change-points.        |
| **Trend + What-if**       | Analytical  | Descriptive, Predictive             | Trend summary + forecast; note uncertainty.                |
| **RCA Report**            | Analytical  | Diagnostic                          | Root-cause summary with supporting timestamps/metrics.     |
| **Optimization Playbook** | Analytical  | Prescriptive                        | 3-5 levers with impact/effort and measurement plan.        |
"""