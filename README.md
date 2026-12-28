# E-book Research & Production Engine

The complete source code for the first runnable release is in [release/ebook-ai-engine.tar.gz](release/ebook-ai-engine.tar.gz).

## Install
Download and extract the archive, then:
```bash
cd ebook-ai-engine
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python main.py init
```

The system includes project memory/checkpoints, public web and PDF extraction, optional search, evidence-linked findings, heuristic contradiction flags, chapter outline/drafting, citation checks, PDF/EPUB/DOCX/Markdown export, and temporary-output cleanup.

**Important:** This is a deterministic, source-grounded baseline—not an unlimited paid AI model. Automated conflict detection is only a review aid. Review every guide before publication. Do not commit the private SQLite research database, credentials, private material, downloaded sources, or generated books. This repository is public.
