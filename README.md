# Yobrix AI

Yobrix AI is a private, single-user Streamlit workspace for researching topics, preserving research memory and producing temporary e-book exports. The dashboard uses the Yobrix AI neon technology identity and is the only intended user interface.

## Current implementation status

This is an evolving prototype, not a publication-ready research service.

Implemented in the repository:
- Password-gated Streamlit dashboard.
- SQLite project memory, source registry, findings, checkpoints, research jobs and compact version metadata.
- Multi-query discovery connectors for general web search, Crossref metadata, official-source search, YouTube discovery/transcripts, RSS feeds, public documents and bounded same-domain crawling.
- Public-page and document extraction with access/robots checks; PDF, text, CSV, XML, DOCX and XLSX extraction support.
- Bounded follow-up research passes and a background worker with a persistent SQLite job queue. Processed sources are skipped on retry; interrupted jobs are re-queued after the app process restarts.
- Niche-aware research plans and chapter outlines for tax/finance, technology, agriculture, health, education, business, career and travel.
- Extractive evidence candidates, heuristic conflict/coverage triage and a manual research-review gate.
- Multi-provider AI adapters for Gemini, OpenAI, AIMLAPI and OpenRouter; private server-side provider settings, model-ID overrides, connection testing and configurable fallback. Task-aware OpenRouter model pools route research planning, chapter drafting and evidence quality review to separate candidate lists, with ordered per-task model failover. Fast-classification and visual-analysis pools are configured as reserved roles; they are not yet connected to live source classification or image-upload inference.
- User screenshot uploads, OCR text extraction and a generated illustrative chapter-roadmap diagram.
- PDF, DOCX, EPUB and Markdown export; version metadata is retained while exported files are temporary.
- Automated unit tests and GitHub Actions checks.

## Important limitations

- Search snippets and extracted sentences are discovery/evidence candidates, not verified facts.
- The completeness gate and conflict flags are heuristic. The structural verifier checks chapter/source-marker structure; it does not establish factual accuracy or prove citations support each claim.
- OCR extracts text only. It does not understand the screenshot's visual meaning, confirm that a page is genuine, or prove that displayed information is current.
- The research worker runs inside the Streamlit process. It is not an independent always-on service. If the host stops the process, active work pauses; saved database records allow queued/interrupted jobs to be retried when the app starts again.
- A local SQLite database on ephemeral hosting can be lost. Durable private storage must be configured and tested before relying on long-running projects.
- The app's 12-hour output cleanup runs when the app starts/reruns. It is not an independent scheduled deletion service. Screenshot uploads are retained with the project until a retention/deletion workflow is added.
- Free AI quotas, provider availability and host limits can change. The app cannot guarantee unlimited free AI or enforce provider-side billing settings.
- Generated books must be reviewed against original sources before publication.

## Run locally

1. Use Python 3.11 or newer.
2. Install Python packages: `pip install -r requirements.txt`.
3. Install Tesseract OCR if screenshot OCR is needed.
4. Set `APP_PASSWORD` to a long unique password.
5. Run `streamlit run app.py`.

The default database path is `data/research_memory.sqlite3`. Set `RESEARCH_DB_PATH` to a durable private mounted volume on a host that supports persistent storage.

## AI providers

The dashboard supports Gemini (native Google GenAI API), OpenAI (OpenAI Chat Completions API), AIMLAPI and OpenRouter (OpenAI-compatible Chat Completions gateways). AIMLAPI and OpenRouter model IDs must be copied exactly from their current model catalogues; availability and compatibility can change. OpenRouter accepts multiple model IDs separated by newlines or commas and tries them in the listed order, allowing a backup model if an earlier model is unavailable or rate-limited. The app includes a connection test, per-provider model overrides, editable task-specific model pools and optional fallback across configured providers. Research planning, chapter drafting and evidence critique use their own task pools when OpenRouter is configured; if it is not configured, they use the selected provider. Fast classification and visual analysis are reserved model roles only: the current research pipeline still uses deterministic extraction for source summaries, and screenshot uploads are not yet sent to vision models. Fallback may use another provider's quota; disable it for strict provider selection.

Provider keys and model IDs entered in the sidebar are saved to a private server-side configuration file after a successful connection test; the file is outside the Git repository and uses owner-only file permissions. The values are not encrypted at rest, so protect the hosting account and server access. Never commit keys. A connection test is a real API request and may consume quota or incur charges according to the provider account. Check pricing, free credits, limits and billing controls first. The app cannot guarantee free usage or prevent provider-side charges. Model output is assistance, not evidence. Screenshot OCR remains separate; sending images to vision models is not yet implemented. The configured visual model list is therefore not active yet.

## Deployment readiness

Do not deploy this as a dependable long-running research workspace until the chosen host is confirmed to provide:
- a persistent private volume or supported external database,
- a process that remains available long enough to run research jobs,
- outbound HTTPS access to the selected public research endpoints,
- secrets/environment-variable configuration,
- enough memory, disk and execution time for document processing.

The free hosting path still needs to be validated against those requirements. Never commit the SQLite database, uploaded screenshots, research content, API keys or generated books to GitHub.

## Research and copyright principles

Use public, accessible sources. Respect robots rules, site terms, rate limits, copyright and transcript availability. Do not bypass logins, paywalls, CAPTCHAs or other access controls. Record URLs and available dates, distinguish official requirements from commentary, preserve unresolved conflicts and label illustrative visuals clearly. Do not fabricate screenshots of real services.

## Planned work

- Claim-level citation-support checks and stronger independent contradiction analysis.
- Research gap-driven query expansion and improved progress reporting.
- Explicit project data retention and screenshot deletion controls.
- Durable storage adapter and tested deployment on a genuinely free/no-card host.
- End-to-end KRA iTax research and editorial quality test.
- Wire the reserved fast-classification and visual-analysis model roles into the research and screenshot pipelines after dedicated interface tests.
- Further diagrams, charts and visual layouts grounded in sourced data.
