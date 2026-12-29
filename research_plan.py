"""Research-question planning and transparent completeness checks."""
from __future__ import annotations
import json, re
from ai_providers import complete, complete_for_task

BASE_INSTRUCTIONS = """Create a rigorous research plan for a practical nonfiction guide.
Return JSON only with keys: scope, audience_assumptions, questions, source_strategy,
time_sensitive_topics, visual_evidence_needed, completion_criteria.
Questions must be specific, answerable, non-duplicative and grouped by chapter/theme.
Include legal/official, technical, practical, historical/contextual and exception cases
where relevant. Do not claim research has been performed. Never invent sources."""

def build_plan(topic, audience, purpose, provider=None, api_key=None, model=None, provider_configs=None, allow_fallback=True, task_routes=None):
    prompt=f"Topic: {topic}\nAudience: {audience}\nPurpose: {purpose}\nBuild the research plan."
    if provider and api_key:
        raw=(complete_for_task("research_planning",provider_configs,prompt,preferred_provider=provider,model_overrides={provider:model or ""},task_routes=task_routes,system=BASE_INSTRUCTIONS,allow_fallback=allow_fallback)[0] if provider_configs else complete(provider,api_key,prompt,model,BASE_INSTRUCTIONS))
        try: return json.loads(raw)
        except json.JSONDecodeError:
            match=re.search(r"\{.*\}",raw,re.S)
            if not match: raise ValueError("AI did not return valid JSON. Retry or edit the plan manually.")
            return json.loads(match.group())
    from writer import classify_niche
    niche = classify_niche(topic, purpose)
    profiles = {
      "tax_finance": {
        "questions": ["Which current laws, regulations and official tax authority instructions govern this topic in the relevant jurisdiction?",
          "Who is required to comply, register or file, and what exemptions or thresholds apply?",
          "What are the current step-by-step procedures, forms, records and payment processes?",
          "What deadlines, rates, penalties, correction routes and appeal processes apply, and when were they last verified?",
          "Which common cases and edge cases need worked examples, and what official evidence supports each?"],
        "sources": ["Tax authority and government portals", "Current legislation and official gazettes", "Official forms, manuals and notices", "Independent professional guidance for interpretation"]
      },
      "technology": {
        "questions": ["What are the architecture, concepts, terminology and prerequisites?",
          "What do the current official documentation and standards specify?",
          "How can a beginner set up and complete core workflows using reproducible examples?",
          "What security advisories, privacy risks, compatibility limits and failure modes are documented?",
          "Which versions, dependencies and best practices have changed recently?"],
        "sources": ["Official product documentation and release notes", "Standards bodies and technical specifications", "Security advisories and vulnerability databases", "Maintained repositories and reproducible technical articles"]
      },
      "agriculture": {
        "questions": ["Which climate, soil, water and local conditions determine suitability?",
          "Which varieties, breeds, inputs and production systems are supported by local evidence?",
          "What are the production-cycle steps, timing, nutrition and husbandry requirements?",
          "What locally relevant pests, diseases and risks occur, and what integrated prevention guidance is supported?",
          "What harvest, storage, market, cost and seasonal factors should farmers verify locally?"],
        "sources": ["National agriculture and extension agencies", "Agricultural universities and research institutes", "FAO and other intergovernmental technical guidance", "Peer-reviewed agronomy and veterinary research"]
      },
      "health": {
        "questions": ["What does high-quality evidence establish about the topic, and what remains uncertain?",
          "What prevention, risk factors and public-health recommendations do authoritative bodies publish?",
          "What symptoms or concerns warrant professional assessment or urgent care?",
          "What standard assessment and treatment options are described in current clinical guidance?",
          "What common misinformation, limitations and population-specific considerations should be clearly explained?"],
        "sources": ["National health ministries and public-health agencies", "WHO and recognized clinical guideline bodies", "Systematic reviews and peer-reviewed research", "Professional medical associations; avoid relying on anecdotal claims"]
      },
      "education": {
        "questions": ["What prior knowledge, curriculum outcomes and learner level does the topic require?",
          "Which core concepts and misconceptions should be taught in a progressive sequence?",
          "What worked examples, exercises and assessment methods demonstrate mastery?",
          "Which authoritative syllabi, textbooks or institutional resources support the content?",
          "How can learners apply, revise and self-assess the knowledge?"],
        "sources": ["Official curriculum and examination bodies", "Universities and educational institutions", "Peer-reviewed learning research", "Open educational resources with clear licensing"]
      },
      "business": {
        "questions": ["What customer problem, target market and business model are supported by evidence?",
          "How can demand, competitors and customer needs be researched and validated?",
          "Which pricing, operations, marketing and sales approaches are appropriate, and under what assumptions?",
          "What legal, tax, financial and consumer obligations apply in the chosen jurisdiction?",
          "Which risks, metrics and practical experiments help test viability without promising outcomes?"],
        "sources": ["Government business and regulator portals", "Public market and statistical datasets", "Industry reports and credible trade bodies", "Case studies clearly distinguished from generalizable evidence"]
      },
      "career": {
        "questions": ["Which roles, entry routes and baseline skills are actually requested by employers or clients?",
          "Which learning resources and credentials are recognized and current?",
          "What practical portfolio work demonstrates competence?",
          "How can applicants find legitimate opportunities and recognize scams?",
          "What professional standards, contracts, compensation models and progression paths should be understood?"],
        "sources": ["Employer role descriptions and occupational databases", "Official professional bodies and certification providers", "Recognized training institutions", "Government labour statistics and legitimate job platforms"]
      },
      "travel": {
        "questions": ["What current official entry, visa, health and local-law requirements apply?",
          "What seasonal, transport and geographic factors shape a practical itinerary?",
          "Which attractions, accommodation areas and local services are reliable and accessible?",
          "What safety advisories, accessibility considerations and emergency contacts should travellers know?",
          "What budget, payment, connectivity and local transport details need date-stamped verification?"],
        "sources": ["Government immigration and tourism portals", "Official travel advisories and public-health agencies", "Transport operators and local authorities", "Reputable destination sources, cross-checked for current details"]
      }
    }
    profile = profiles.get(niche, {
      "questions": [f"What are the foundations, terminology and context of {topic}?",
        f"What do authoritative primary sources say about {topic}?",
        f"What are the practical steps, methods and examples for {topic}?",
        f"What exceptions, limitations, risks and common mistakes apply to {topic}?",
        f"What has changed recently, and what unresolved questions remain?"],
      "sources": ["Primary and official sources", "Peer-reviewed or specialist evidence where relevant", "Independent practical sources", "Current public datasets and reports"]
    })
    topic_text = f"{topic} {purpose}".lower()
    if niche == "technology" and re.search(r"\b(build|make|construct|assemble|manufacture|repair)\b", topic_text):
        profile = {
            "questions": [
                f"What are the scientific principles and major subsystems involved in {topic}?",
                "What tools, materials, components and prerequisite skills are normally required, and which tasks require qualified professionals?",
                "How are the major subsystems designed and integrated at a high level?",
                "What electrical, thermal, mechanical, chemical or other safety hazards apply, and what safe learning alternatives exist?",
                "What standards, testing procedures, calibration and quality checks are used by reputable manufacturers or technical institutions?",
                "What common faults, diagnostic methods, maintenance requirements and environmental considerations are documented?"
            ],
            "sources": ["Official engineering standards and safety guidance", "Manufacturer technical documentation", "Engineering textbooks and university resources", "Recognized technical training and safety institutions"]
        }
    if niche == "tax_finance" and any(term in topic_text for term in ("kra", "itax", "tax pin", "pin registration")):
        profile = {
            "questions": [
                "What are the current official KRA PIN registration categories and eligibility rules for individuals and non-individuals?",
                "Which identity, contact, business or supporting details are officially required for each applicant category?",
                "What is the current step-by-step workflow on the official KRA iTax portal, including account creation or login and the correct registration service?",
                "How does an applicant submit the registration, handle validation errors and confirm successful completion?",
                "How is the PIN certificate accessed, downloaded or retrieved, and what should an applicant do if it is unavailable?",
                "What official fees, processing times, exceptions and special cases are currently documented?",
                "What post-registration obligations, profile updates and common mistakes should a new PIN holder understand?"
            ],
            "sources": ["Official Kenya Revenue Authority registration pages and iTax guides", "KRA FAQs and current official notices", "Kenyan tax legislation and official government guidance", "Reputable Kenyan tax-practice explainers used only for context"]
        }
    if niche == "education" and any(term in topic_text for term in ("swim", "swimming")):
        profile = {
            "questions": [
                "What water-safety knowledge, supervision and environment should beginners understand before entering the water?",
                "What prerequisites, accessibility considerations and confidence-building activities support a safe beginner learning path?",
                "How are floating, breathing, body position and basic movement taught progressively by qualified instructors?",
                "Which beginner swimming skills and stroke foundations should be introduced in a supervised progression?",
                "What common beginner difficulties, pool rules, fatigue signs and stop conditions should learners recognize?",
                "Which recognized swimming, lifeguard and public-health organizations provide current safety guidance?"
            ],
            "sources": ["Recognized swimming federations and instructor associations", "Lifeguard and water-safety organizations", "Public-health and drowning-prevention agencies", "Accessible instructional resources from qualified coaches"]
        }
    questions = [{"theme": f"Research area {i+1}", "question": q} for i, q in enumerate(profile["questions"])]
    return {
      "scope": topic, "niche": niche, "audience_assumptions": audience or "General readers",
      "questions": questions,
      "source_strategy": profile["sources"] + ["Cross-check important claims independently", "Record publication and access dates", "Respect robots.txt, access restrictions and copyright"],
      "time_sensitive_topics": ["Fees and prices where relevant", "Deadlines and eligibility where relevant", "Version, policy or procedure changes", "Safety or regulatory updates"],
      "visual_evidence_needed": ["Genuine user-provided screenshots where needed", "Clearly labelled illustrative diagrams", "Charts only from sourced data"],
      "completion_criteria": ["Every research question has evidence or an explicit unresolved-gap note", "Important claims have traceable source references", "Conflicts are documented and not silently resolved", "Time-sensitive facts have recent authoritative verification"]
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
