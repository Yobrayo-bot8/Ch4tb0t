# E-book Research Engine — Milestone 1

A private-use research memory and progress tracker. This starter milestone stores project metadata, source references, findings, tasks, and resumable checkpoints in a local SQLite database.

## What this milestone does
- Initialize a SQLite research database.
- Create and list research projects.
- Save source references and research findings.
- Track tasks and completion status.
- Save and inspect checkpoints so work can resume.

## Not included yet
Automated web research, PDF extraction, AI drafting, source comparison, visual generation, and e-book publishing are later milestones.

## Requirements
- Python 3.10 or newer
- No third-party packages for this milestone

## Quick start
```bash
python main.py init
python main.py create-project "KRA iTax Guide" --topic "A practical guide to KRA iTax in Kenya"
python main.py list-projects
```

Copy the project ID printed by the create command and replace PROJECT_ID:

```bash
python main.py add-source PROJECT_ID --title "KRA official website" --url "https://www.kra.go.ke/" --source-type website --notes "Official source; verify current iTax guidance here."
python main.py add-finding PROJECT_ID --claim "KRA administers taxes in Kenya." --detail "Verify against current official KRA material." --source-url "https://www.kra.go.ke/" --confidence medium
python main.py add-task PROJECT_ID --title "Map the iTax registration process" --notes "Identify official steps and supporting documents."
python main.py checkpoint PROJECT_ID --note "Milestone 1 checkpoint"
python main.py status PROJECT_ID
```

## Data and privacy
The SQLite database is created at `data/research_memory.sqlite3` and is excluded from Git. Do not commit private research notes, credentials, downloaded source files, or generated e-books to this repository.

## Planned direction
Later milestones add permitted-source discovery and extraction, evidence comparison, resumable research jobs, chapter drafting, verification, and temporary PDF/EPUB/DOCX production. Research notes and citations should persist; compiled e-books should be temporary outputs for the user to download.
