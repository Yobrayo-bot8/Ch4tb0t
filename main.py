import argparse
import json
import sys

from database import ResearchDB


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="E-book research memory tracker")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("init", help="Initialize the research database")

    p = sub.add_parser("create-project", help="Create a research project")
    p.add_argument("name")
    p.add_argument("--topic", default="")

    sub.add_parser("list-projects", help="List saved projects")

    p = sub.add_parser("add-source", help="Save a source reference")
    p.add_argument("project_id", type=int)
    p.add_argument("--title", required=True)
    p.add_argument("--url", required=True)
    p.add_argument("--source-type", default="website")
    p.add_argument("--notes", default="")

    p = sub.add_parser("add-finding", help="Save a research finding")
    p.add_argument("project_id", type=int)
    p.add_argument("--claim", required=True)
    p.add_argument("--detail", default="")
    p.add_argument("--source-url", default="")
    p.add_argument("--confidence", choices=["low", "medium", "high"], default="medium")

    p = sub.add_parser("add-task", help="Add a project task")
    p.add_argument("project_id", type=int)
    p.add_argument("--title", required=True)
    p.add_argument("--notes", default="")

    p = sub.add_parser("checkpoint", help="Save a resumable progress checkpoint")
    p.add_argument("project_id", type=int)
    p.add_argument("--note", default="")

    p = sub.add_parser("status", help="Show project progress")
    p.add_argument("project_id", type=int)
    return parser


def main() -> int:
    args = build_parser().parse_args()
    db = ResearchDB()
    try:
        if args.command == "init":
            db.initialize()
            print(f"Database initialized: {db.path}")
        elif args.command == "create-project":
            db.initialize()
            project_id = db.create_project(args.name, args.topic)
            print(f"Project created. ID: {project_id}")
        elif args.command == "list-projects":
            db.initialize()
            print(json.dumps(db.list_projects(), indent=2))
        elif args.command == "add-source":
            item_id = db.add_source(args.project_id, args.title, args.url,
                                    args.source_type, args.notes)
            print(f"Source saved. ID: {item_id}")
        elif args.command == "add-finding":
            item_id = db.add_finding(args.project_id, args.claim, args.detail,
                                     args.source_url, args.confidence)
            print(f"Finding saved. ID: {item_id}")
        elif args.command == "add-task":
            item_id = db.add_task(args.project_id, args.title, args.notes)
            print(f"Task added. ID: {item_id}")
        elif args.command == "checkpoint":
            item_id = db.save_checkpoint(args.project_id, args.note)
            print(f"Checkpoint saved. ID: {item_id}")
        elif args.command == "status":
            print(json.dumps(db.project_status(args.project_id), indent=2, default=str))
        return 0
    except (ValueError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
