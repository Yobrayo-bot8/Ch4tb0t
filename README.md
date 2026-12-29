# YOBRIX AI

YOBRIX AI is a private, single-user research and instructional-design workspace. It is designed to turn a natural-language brief, an incomplete manuscript or a practical learning goal into a researched, source-linked, visually supported ebook.

The intended interaction is conversational: describe the outcome in your own words, share the work already completed, ask what is missing, and attach screenshots or a manuscript when useful. The system should preserve project context and make the next useful step clear.

## Core workflow

1. **Understand the brief.** Accept complete natural-language requests and infer a sensible beginner-friendly audience and learning outcome. Preserve the original brief as project context.
2. **Plan the learning journey.** Use the configured research-planning model to create topic-specific research questions and an adaptive chapter structure. A deterministic subject-specific outline is the fallback when AI is unavailable.
3. **Research across source types.** Discover public web pages, official and government sources, Crossref metadata, accessible YouTube videos/transcripts, RSS feeds, public documents and bounded same-domain pages. Respect access restrictions and copyright.
4. **Show the research trail.** Save source titles, exact URLs, source types, publication/access dates, extraction status, summaries, excerpts, findings, connector errors and timestamped activity events. The workspace exposes the saved source library and specialist-model results.
5. **Collaborate across models.** Run evidence synthesis and independent quality critique in parallel against one shared evidence bundle. A third model adjudicates their agreement and disagreements against the original evidence. The adjudicator can request one bounded follow-up research pass. Model agreement is never treated as proof.
6. **Design the book.** Prepare a subject-specific learner journey and chapter objectives. For practical topics, progress from prerequisites and preparation to the workflow, expected results, exceptions, troubleshooting and next steps.
7. **Draft with evidence.** Draft chapters using saved evidence records and source markers. Unsupported details must be identified as research gaps rather than invented.
8. **Review and revise.** Run a whole-book editorial and evidence review. Up to three high-priority chapters can receive one bounded revision pass; revisions are checked for valid source markers and remain drafts.
9. **Handle visuals interactively.** Chapters can request exact screenshots using visual placeholders. Requests become persistent tasks. The user can upload screenshots, and a configured multimodal model can describe visible controls and suggest high-confidence numbered callouts. Ordered instructions can also produce illustrative process diagrams automatically.
10. **Publish and check.** Export PDF, DOCX, EPUB or Markdown. The PDF layout includes a cover, generated contents page, chapter hierarchy, numbered/bulleted procedures, Markdown tables, page headers/footers, page numbers, clickable inline citations, a source register, a topic index and matched visuals. Structural citation checks and conflict triage run before PDF export.

## Current implementation

- Password-gated Streamlit workspace and private SQLite project memory.
- Persistent research-job queue with retry/recovery of interrupted jobs.
- General web, official-source, Crossref, YouTube discovery/transcript, RSS, document extraction and bounded website crawling connectors.
- Source registry, findings, checkpoints, timestamped logs and visible source links.
- Multi-provider AI adapters for Gemini, OpenAI, AIMLAPI and OpenRouter.
- Task-specific model routes for research planning, chapter drafting, quality review and visual analysis. The configured model lists are candidates; availability, context limits and pricing can change.
- Parallel evidence synthesis and independent critique, followed by cross-model adjudication and one reviewer-directed research pass.
- AI-designed outlines with deterministic fallback.
- Evidence-bounded chapter drafting, whole-book QA and limited revision.
- Import of author manuscripts in PDF, DOCX, TXT and Markdown formats.
- Structured natural-language editing actions for adding/revising chapters, requesting screenshots and queuing focused research, with backups and citation validation.
- Screenshot upload, multimodal analysis when a compatible model is configured, optional numbered callouts and persistent screenshot requests.
- Automatic instructional flow diagrams generated from ordered steps in chapter drafts.
- Designed PDF, DOCX, EPUB and Markdown exports.
- Automated tests for manuscript ingestion, evidence gating, diagrams, screenshot requests, adaptive outline fallback and PDF rendering.

## Important boundaries and limitations

- Search results and extracted passages are candidate evidence, not automatically verified facts. Primary sources should be preferred for current laws, fees, official services, eligibility and procedures.
- A source marker proves only that a source record exists. Whole-book review and structural checks help identify unsupported claims, but human review against the original page is still necessary before publication.
- Real website screenshots are not fabricated. When a genuine interface image is needed, YOBRIX requests the exact site/page/screen for the user to capture. Uploaded screenshots can be analysed and annotated only when a configured vision-capable model accepts image input.
- Numbered process diagrams are illustrative diagrams generated from authored steps; they are not screenshots of real services or devices.
- PDF/DOCX/EPUB exports are research drafts until source freshness, permissions, screenshot accuracy and unresolved gaps have been checked.
- The research worker runs inside the Streamlit process. It is not an independent always-on service. If the host stops the process, active work pauses; saved records allow queued/interrupted jobs to be retried when the app starts again.
- SQLite, uploaded screenshots and generated files require durable private storage on the host. Ephemeral hosting can lose them after restart.
- Provider settings are stored outside the Git repository with owner-only file permissions, but API keys are not encrypted at rest. Protect the hosting account and server access.
- Free model availability, quotas, rate limits and provider billing can change. The app cannot guarantee unlimited free AI or prevent provider-side charges.
- Fast classification remains a reserved model route; live source extraction and summary generation still use deterministic connectors and parsing.

## Run locally

1. Use Python 3.11 or newer.
2. Install dependencies: `pip install -r requirements.txt`.
3. Install Tesseract OCR if local OCR fallback is required.
4. Set `APP_PASSWORD` to a long, unique password.
5. Run `streamlit run app.py`.

The default database path is `data/research_memory.sqlite3`. Set `RESEARCH_DB_PATH` to a durable private mounted volume on a host that supports persistent storage. Provider credentials are configured in the private settings panel and must never be committed to GitHub.

## Provider configuration

The app supports Gemini's native GenAI API and OpenAI-compatible Chat Completions gateways for OpenAI, AIMLAPI and OpenRouter. Enter exact model IDs from each provider's current catalogue. OpenRouter supports ordered model pools; a later model can be tried when an earlier candidate is unavailable or rate-limited. Separate task routes can be edited for planning, drafting, review and visual analysis. When a multimodal model is not available, the original screenshot is still saved and the app reports that model analysis was skipped.

A connection test is a real API request and may consume quota or incur charges. Check current pricing, free credits, rate limits and billing controls. Automatic fallback may use another configured provider's quota. Model output is assistance, not evidence.

## Research and copyright principles

Use public, accessible sources. Respect robots rules, site terms, rate limits, copyright and transcript availability. Do not bypass logins, paywalls, CAPTCHAs or other access controls. Record exact URLs and available dates, distinguish official requirements from commentary, preserve unresolved conflicts and label illustrative visuals clearly. Do not fabricate screenshots of real services or reproduce long copyrighted passages.

## Deployment readiness

Before relying on this as a long-running research workspace, confirm that the host provides:
- persistent private storage or a supported external database,
- a process that remains available long enough to run research jobs,
- outbound HTTPS access to selected public research endpoints,
- secure environment-variable/secrets configuration,
- sufficient memory, disk and execution time for document processing.

Never commit the SQLite database, uploaded screenshots, research content, API keys or generated books to GitHub.
