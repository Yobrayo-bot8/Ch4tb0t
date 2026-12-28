# Research-first E-book Studio

A private, single-user Streamlit application for building research projects and producing draft e-books. The interface is Streamlit; this is not a public multi-user API platform.

## Current status — prototype, not publication-ready

The repository contains a baseline research/extraction/database/export engine and a first Streamlit interface. The current source discovery and extraction are basic. The chapter writer is a deterministic evidence-template writer, not a full AI book writer. Verification is structural, not a guarantee of factual accuracy. Research runs synchronously. Durable cloud storage and a background worker are not yet configured.

Do not describe generated books as thoroughly researched or publication-ready until the missing research, verification and persistence milestones are implemented and tested.

## Run locally

1. Install Python 3.11 or newer.
2. Create a virtual environment and install dependencies: `pip install -r requirements.txt`.
3. Start the interface: `streamlit run app.py`.

Set `APP_PASSWORD` before starting the app; the Streamlit interface blocks access until the password is configured. On local bash: `export APP_PASSWORD='choose-a-long-unique-password'`. For hosted deployment, add `APP_PASSWORD` as a private environment secret. The app stores project memory in `data/research_memory.sqlite3` by default. Set `RESEARCH_DB_PATH` to a durable private mounted volume before deployment. Never commit the database, source downloads, screenshots, API keys or exported books.

## AI providers

The interface supports optional Groq and Gemini API calls; paid OpenAI is not exposed in the app's zero-cost provider choices for research-plan generation and evidence critique. Enter a key for the current session or configure secrets/environment variables in the host. API calls may incur charges. Keys are not stored in the research database. Model output is assistance, not source evidence; verify claims against original sources.

## Deployment

Deploy this repository through Streamlit with `app.py` as the entry point. Important: the default local SQLite file on an ephemeral host is not durable. Do not rely on a deployment for long-term research until persistent private storage has been configured and tested. Keep the repository private where possible.

## Research principles

- Prioritize primary and official sources for authoritative requirements.
- Compare independent sources for important claims.
- Record source URLs, dates and evidence; flag contradictions and unresolved gaps.
- Respect access controls, robots rules, copyright, and available transcript access.
- Clearly distinguish verified facts, model suggestions, assumptions and unresolved questions.
- Use illustrative diagrams only when labelled; never fabricate screenshots of real services.

## Roadmap

- Multi-query research planning and source diversity controls.
- Persistent, resumable background job queue with retries and progress.
- Claim-level evidence ledger, contradiction detection and freshness checks.
- AI-assisted chapter drafting grounded in reviewed evidence, with provider fallback and cost controls.
- Screenshot upload/review and genuine visual evidence workflow.
- Strong QA gates, citation validation, versioning and change logs.
- Durable private database/object storage and automatic temporary-output expiry.
- End-to-end tests with a demanding real-world guide (initial test: KRA iTax).

## Security

Never commit API keys or user research data. The connected GitHub repository has previously been public; make it private in GitHub settings if possible.
