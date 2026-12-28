"""Research-question planning and transparent completeness checks."""
from __future__ import annotations
import json, re
from ai_providers import complete

BASE_INSTRUCTIONS = """Create a rigorous research plan for a practical nonfiction guide.
Return JSON only with keys: scope, audience_assumptions, questions, source_strategy,
time_sensitive_topics, visual_evidence_needed, completion_criteria.
Questions must be specific, answerable, non-duplicative and grouped by chapter/theme.
Include legal/official, technical, practical, historical/contextual and exception cases
where relevant. Do not claim research has been performed. Never invent sources."""

def build_plan(topic, audience, purpose, provider=None, api_key=None, model=None):
    prompt=f"Topic: {topic}\nAudience: {audience}\nPurpose: {purpose}\nBuild the research plan."
    if provider and api_key:
        raw=complete(provider,api_key,prompt,model,BASE_INSTRUCTIONS)
        try: return json.loads(raw)
        except json.JSONDecodeError:
            match=re.search(r"\{.*\}",raw,re.S)
            if not match: raise ValueError("AI did not return valid JSON. Retry or edit the plan manually.")
            return json.loads(match.group())
    return {
      "scope":topic, "audience_assumptions":audience or "General readers",
      "questions":[
        {"theme":"Foundations","question":f"What are the key concepts, definitions and background for {topic}?"},
        {"theme":"Official requirements","question":f"What do authoritative primary sources say about {topic}?"},
        {"theme":"Practical process","question":f"What are the current step-by-step procedures and prerequisites for {topic}?"},
        {"theme":"Exceptions and risks","question":f"What exceptions, limitations, common errors and risks apply to {topic}?"},
        {"theme":"Updates","question":f"What has changed recently, and how can readers verify current information about {topic}?"}
      ],
      "source_strategy":["Prioritize primary and official sources","Cross-check important claims with independent reliable sources","Record publication and access dates","Respect robots.txt, paywalls, logins and copyright"],
      "time_sensitive_topics":["Fees","Deadlines","Forms","Eligibility","Procedures"],
      "visual_evidence_needed":["Only genuine user-provided screenshots or clearly labelled illustrative diagrams"],
      "completion_criteria":["Every research question has evidence or an explicit unresolved-gap note","Important claims have traceable source references","Conflicts are documented and not silently resolved","Time-sensitive facts have recent authoritative verification"]
    }

def completeness_report(plan, findings, processed_sources):
    questions=plan.get("questions",[]) if isinstance(plan,dict) else []
    covered=[]
    for item in questions:
        q=item.get("question","") if isinstance(item,dict) else str(item)
        words={w.lower() for w in re.findall(r"[a-zA-Z]{4,}",q)}
        hits=[]
        for f in findings:
            text=(f.get("claim","")+" "+f.get("detail","")).lower()
            overlap=sum(1 for w in words if w in text)
            if overlap>=2: hits.append(f.get("id"))
        covered.append({"question":q,"evidence_matches":len(hits),"finding_ids":hits})
    return {"question_count":len(covered),"questions_with_matches":sum(x["evidence_matches"]>0 for x in covered),
            "questions_without_matches":[x["question"] for x in covered if not x["evidence_matches"]],
            "processed_source_count":processed_sources,
            "warning":"This is a heuristic triage report, not proof that a question is fully answered."}
