"""Niche-aware evidence-template outline generation.

This creates a starting structure only; it does not claim the research is complete.
"""
from __future__ import annotations

from database import ResearchDB
from analyzer import analyze


OUTLINES = {
    "tax_finance": [
        ("Introduction and scope", "Define the reader's situation, jurisdiction, scope and limits of this guide."),
        ("Rules, institutions and key terms", "Explain the governing framework, responsible authorities and essential terminology using primary sources."),
        ("Eligibility, registration and preparation", "Cover who the rules apply to, prerequisites, records and preparation."),
        ("Core procedures", "Explain the main filing, reporting, payment or compliance workflows step by step."),
        ("Special cases and calculations", "Cover relevant exceptions, categories, examples and calculations with dated authoritative evidence."),
        ("Corrections, disputes and troubleshooting", "Explain amendments, objections, appeals, common errors and resolution routes."),
        ("Deadlines, penalties and good practice", "Document time-sensitive obligations, consequences and practical record-keeping."),
        ("Checklists and official references", "Provide action checklists, unresolved questions and links to primary authorities."),
    ],
    "technology": [
        ("Introduction and use cases", "Define the technology, intended reader, practical outcomes and limitations."),
        ("Concepts and architecture", "Explain components, terminology, how the system works and important trade-offs."),
        ("Setup and prerequisites", "Cover supported environments, prerequisites, installation and safe configuration."),
        ("Core workflows and examples", "Teach the main tasks step by step with reproducible examples."),
        ("Applied projects and integrations", "Show realistic applications, integrations and decision points."),
        ("Security, privacy and troubleshooting", "Cover threat models, safe practices, failure modes and diagnostics."),
        ("Performance, maintenance and future changes", "Explain optimization, maintenance, version compatibility and evolving standards."),
        ("Reference, glossary and further learning", "Provide a concise reference, glossary, exercises and authoritative documentation."),
    ],
    "agriculture": [
        ("Introduction and farm context", "Define the production goal, agroecological context, scale and intended reader."),
        ("Climate, soil and site assessment", "Explain local conditions, soil requirements, water and site selection using credible agronomic sources."),
        ("Inputs, breeds or varieties", "Compare suitable seed, breeds, tools and inputs with evidence and local availability caveats."),
        ("Establishment and production cycle", "Describe land preparation, planting or stocking, routine management and timing."),
        ("Nutrition, irrigation and husbandry", "Cover water, nutrients, feeding, welfare and routine care as relevant."),
        ("Pests, diseases and risk management", "Explain prevention, monitoring and evidence-based integrated management; flag expert-only decisions."),
        ("Harvest, storage and marketing", "Cover maturity, harvesting, post-harvest handling, quality and market pathways."),
        ("Farm records and practical calendar", "Provide seasonal checklists, record templates, cost factors and locally verified references."),
    ],
    "health": [
        ("Scope, audience and safety note", "Define the health topic, intended educational use and situations requiring professional care."),
        ("Evidence and basic concepts", "Explain relevant biology, terminology and what high-quality evidence currently supports."),
        ("Risk factors and prevention", "Summarize established risk factors and prevention guidance from authoritative health bodies."),
        ("Recognizing concerns and seeking care", "Explain general signs, appropriate care pathways and urgent escalation without self-diagnosis."),
        ("Assessment and treatment overview", "Describe standard professional assessment and evidence-based options at a non-prescriptive level."),
        ("Living with the condition or topic", "Cover practical support, communication, accessibility and day-to-day considerations."),
        ("Myths, uncertainty and emerging evidence", "Separate established findings from uncertainty and avoid overstating preliminary research."),
        ("Reliable resources and questions for clinicians", "Provide source dates, reputable resources and questions readers can discuss with qualified professionals."),
    ],
    "education": [
        ("Learning goals and how to use this guide", "Define learner level, outcomes, prerequisites and a suggested learning path."),
        ("Foundations and prerequisite knowledge", "Teach essential concepts and vocabulary with clear explanations."),
        ("Core lesson sequence", "Organize the main subject into progressive lessons with worked examples."),
        ("Practice and worked solutions", "Provide exercises, model answers and explanations of reasoning."),
        ("Common misconceptions and difficult topics", "Identify likely misunderstandings and strategies to address them."),
        ("Projects and real-world application", "Connect concepts to practical tasks and authentic examples."),
        ("Revision and assessment", "Provide review plans, self-checks and assessment criteria."),
        ("Glossary and further learning", "Summarize key terms and point to reliable next steps."),
    ],
    "business": [
        ("Opportunity and business model", "Define the customer problem, value proposition and business model."),
        ("Market and customer research", "Explain market sizing, customer discovery, competitors and evidence quality."),
        ("Offer, pricing and positioning", "Develop the offer, differentiation, pricing assumptions and validation tests."),
        ("Operations and delivery", "Cover workflows, suppliers, tools, service quality and operational controls."),
        ("Marketing and customer acquisition", "Compare channels, messaging, sales process and measurable experiments."),
        ("Finance, records and legal basics", "Explain budgeting, cash flow, record keeping and jurisdiction-specific compliance checks."),
        ("Growth, risks and resilience", "Cover scaling decisions, risks, metrics and contingency planning."),
        ("Launch plan and working templates", "Provide a staged action plan, practical templates and reference sources."),
    ],
    "career": [
        ("Career landscape and target roles", "Explain the field, role types, entry routes and realistic expectations."),
        ("Skills and learning roadmap", "Map foundational, technical and transferable skills to credible learning resources."),
        ("Tools, workflows and standards", "Introduce common tools, professional practices and quality expectations."),
        ("Portfolio and practical experience", "Show how to build demonstrable projects and document experience honestly."),
        ("Finding and evaluating opportunities", "Cover job discovery, applications, clients and scam awareness."),
        ("Communication and professional delivery", "Explain collaboration, client communication, deadlines and feedback."),
        ("Income, progression and risks", "Discuss compensation models, progression and common pitfalls without promising outcomes."),
        ("Action plan and resource directory", "Provide a realistic staged plan, checklists and verified resources."),
    ],
    "travel": [
        ("Trip overview and planning assumptions", "Define destination, traveller profile, trip length, season and constraints."),
        ("Entry requirements and local context", "Cover current official entry rules, local laws, language, currency and customs."),
        ("When to go and how to get there", "Compare seasons, transport routes and booking considerations."),
        ("Where to stay and getting around", "Explain areas, accommodation types, local transport and accessibility."),
        ("Experiences and suggested itineraries", "Organize attractions and activities with realistic geographic groupings."),
        ("Safety, health and accessibility", "Summarize official advisories, health preparation and accessibility considerations."),
        ("Budgeting, food and practical logistics", "Cover cost categories, payments, connectivity and everyday logistics."),
        ("Checklists and current official links", "Provide preparation checklists and date-stamped official references."),
    ],
}

KEYWORDS = {
    "tax_finance": ("tax", "kra", "itax", "accounting", "finance", "bookkeeping", "payroll", "vat", "returns", "investment"),
    "technology": ("software", "programming", "coding", "python", "ai", "artificial intelligence", "cybersecurity", "computer", "app", "cloud", "network", "electronics", "electronic", "television", "hardware", "circuit", "engineering", "robotics", "device", "manufacturing"),
    "agriculture": ("agriculture", "farming", "farm", "crop", "livestock", "poultry", "dairy", "irrigation", "soil"),
    "health": ("health", "medical", "wellness", "nutrition", "disease", "fitness", "mental health", "medicine"),
    "education": ("education", "study", "learning", "course", "exam", "school", "teaching", "curriculum", "swimming", "swim", "sport", "sports", "skill"),
    "business": ("business", "entrepreneur", "marketing", "startup", "sales", "ecommerce", "small business"),
    "career": ("career", "freelance", "job", "employment", "professional skills", "remote work"),
    "travel": ("travel", "tourism", "trip", "destination", "travel guide", "itinerary"),
}


def classify_niche(topic: str, purpose: str = "") -> str:
    text = f"{topic} {purpose}".lower()
    scores = {niche: sum(1 for term in terms if term in text) for niche, terms in KEYWORDS.items()}
    best = max(scores, key=scores.get)
    return best if scores[best] else "general"


def select_outline(topic: str, purpose: str = ""):
    niche = classify_niche(topic, purpose)
    if niche == "general":
        outline = [
            ("Introduction and scope", "Define the topic, intended reader, outcomes and boundaries."),
            ("Foundations and key concepts", "Explain essential terms, context and underlying principles."),
            ("Preparation and prerequisites", "Cover requirements, resources, decisions and preparation."),
            ("Core methods and processes", "Explain the main approaches or workflows step by step."),
            ("Practical applications and examples", "Show realistic examples, use cases and decision points."),
            ("Challenges, exceptions and troubleshooting", "Discuss limitations, common mistakes, risks and solutions."),
            ("Evaluation and ongoing practice", "Explain how to assess results, maintain good practice and track changes."),
            ("Action plan and references", "Summarize next steps, checklists, glossary and reliable sources."),
        ]
    else:
        outline = OUTLINES[niche]
    return niche, outline


def create_outline(db: ResearchDB, pid: int):
    project = db.project(pid)
    niche, outline = select_outline(project.get("topic", ""), project.get("purpose", ""))
    for number, (title, objective) in enumerate(outline, 1):
        db.execute(
            "INSERT OR IGNORE INTO chapters(project_id,number,title,objective) VALUES(?,?,?,?)",
            (pid, number, title, objective),
        )
    db.save_checkpoint(pid, "outline", f"{niche} outline created", {"niche": niche})
    return db.rows("SELECT * FROM chapters WHERE project_id=? ORDER BY number", (pid,))


def draft_chapters(db: ResearchDB, pid: int):
    report = analyze(db, pid)
    findings = report["findings"]
    chapters = db.rows("SELECT * FROM chapters WHERE project_id=? ORDER BY number", (pid,))
    if not findings:
        raise RuntimeError("No extracted evidence yet. Research sources first.")
    for chapter in chapters:
        selected = findings[(chapter["number"] - 1)::max(1, len(chapters))]
        paragraphs = [
            f"## {chapter['title']}\n\n{chapter['objective']}\n\nWORKING DRAFT — evidence candidates below require editorial and factual review."
        ]
        for item in selected:
            sid = item["source_id"]
            paragraphs.append(f"### Evidence candidate\n{item['detail'] or item['claim']} [S{sid}]")
        if not selected:
            paragraphs.append("RESEARCH GAP: no evidence candidate has been assigned to this chapter.")
        body = "\n\n".join(paragraphs)
        db.execute("UPDATE chapters SET body=?,status='drafted' WHERE id=?", (body, chapter["id"]))
        db.save_checkpoint(pid, "drafting", f"Working draft created for chapter {chapter['number']}")
    return len(chapters)


def create_adaptive_outline(db: ResearchDB, pid: int):
    """Ask the configured planning model to design a topic-specific learning journey.

    Falls back to the deterministic niche outline when no provider is configured or
    the model returns invalid structure. The source evidence remains the authority.
    """
    import json
    import os
    from pathlib import Path
    from ai_providers import complete_for_task, AIUnavailable

    project = db.project(pid)
    config_path = Path(os.getenv("AI_CONFIG_PATH", str(Path.home() / ".config" / "ebook_studio" / "providers.json")))
    try:
        settings = json.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        settings = {}
    configs = {name: value for name, value in settings.items()
               if name in {"openai", "gemini", "aimlapi", "openrouter"} and isinstance(value, dict)}
    if not any(str(value.get("api_key", "")).strip() for value in configs.values()):
        return create_outline(db, pid)
    existing_chapters = db.rows(
        "SELECT number,title,body,status FROM chapters WHERE project_id=? ORDER BY number", (pid,))
    if any(str(item.get("body", "")).strip() for item in existing_chapters):
        db.log(pid, "Preserved existing author-written chapter content; adaptive outline was not allowed to overwrite it.")
        return existing_chapters
    routes = settings.get("_task_routes", {}) if isinstance(settings.get("_task_routes", {}), dict) else {}
    sources = db.rows("SELECT id,title,url,source_type,published_at,summary FROM sources WHERE project_id=? AND status='processed' ORDER BY id LIMIT 35", (pid,))
    findings = db.rows("SELECT id,source_id,claim,detail FROM findings WHERE project_id=? ORDER BY id LIMIT 100", (pid,))
    prompt = (
        "Design a rigorous, engaging, progressive ebook table of contents for this exact project. "
        "Return JSON only: {\"chapters\":[{\"title\":\"...\",\"objective\":\"...\"}]}. "
        "Create 7-12 chapters in a meaningful learner journey, not a generic template. For practical "
        "procedures, move from prerequisites and preparation to the actual workflow, verification, "
        "exceptions, troubleshooting and next steps. For making/building topics, include tools/materials, "
        "safety, design, staged construction, testing and troubleshooting. For skill topics, scaffold "
        "from foundations to guided practice, worked examples and independent mastery. Include visual "
        "teaching opportunities in objectives when they genuinely help. Do not invent facts or imply "
        "the supplied source list is exhaustive.\nPROJECT:\n" +
        json.dumps({ "name": project["name"], "topic": project["topic"], "audience": project["audience"],
                     "purpose": project["purpose"], "sources": sources, "findings": findings[:80]},
                   ensure_ascii=False, default=str)
    )
    try:
        preferred = next((name for name in ("openrouter", "gemini", "openai", "aimlapi")
                          if str(configs.get(name, {}).get("api_key", "")).strip()), "openrouter")
        raw, used_provider, used_model = complete_for_task(
            "research_planning", configs, prompt, preferred_provider=preferred,
            model_overrides={name: str(value.get("model", "")) for name, value in configs.items()},
            task_routes=routes, system="You are YOBRIX's senior instructional designer. Return valid JSON only.",
            allow_fallback=True)
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError:
            match = re.search(r"\{.*\}", raw, re.S)
            if not match:
                raise ValueError("Model did not return a JSON chapter structure.")
            parsed = json.loads(match.group(0))
        chapters = parsed.get("chapters", []) if isinstance(parsed, dict) else []
        clean = []
        for item in chapters:
            if not isinstance(item, dict):
                continue
            title = str(item.get("title", "")).strip()[:180]
            objective = str(item.get("objective", "")).strip()[:1200]
            if title and objective:
                clean.append((title, objective))
        if not 5 <= len(clean) <= 14:
            raise ValueError("The generated outline must contain between 5 and 14 valid chapters.")
        db.execute("DELETE FROM chapters WHERE project_id=? AND body=''", (pid,))
        for number, (title, objective) in enumerate(clean, 1):
            db.execute("INSERT INTO chapters(project_id,number,title,objective) VALUES(?,?,?,?)",
                       (pid, number, title, objective))
        db.save_checkpoint(pid, "adaptive_outline",
                           f"AI-designed learning journey created by {used_provider} · {used_model}",
                           {"provider": used_provider, "model": used_model, "chapters": clean})
        db.log(pid, f"Adaptive learning outline created: {len(clean)} chapters using {used_provider} · {used_model}.")
        return db.rows("SELECT * FROM chapters WHERE project_id=? ORDER BY number", (pid,))
    except Exception as exc:
        db.log(pid, f"Adaptive outline unavailable; deterministic outline used instead: {exc}", "warning")
        return create_outline(db, pid)
