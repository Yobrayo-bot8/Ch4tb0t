import tempfile
import unittest
from pathlib import Path

from database import ResearchDB


class ResearchDBTests(unittest.TestCase):
    def test_records_and_resume_status(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = ResearchDB(Path(tmp) / "memory.sqlite3")
            db.initialize()
            project_id = db.create_project("KRA iTax Guide", "iTax in Kenya")
            db.add_source(project_id, "KRA", "https://www.kra.go.ke/")
            db.add_finding(project_id, "KRA administers taxes", confidence="high")
            db.add_task(project_id, "Map registration")
            db.save_checkpoint(project_id, "Research foundation saved")

            status = db.project_status(project_id)
            self.assertEqual(status["source_count"], 1)
            self.assertEqual(status["finding_count"], 1)
            self.assertEqual(status["task_count"], 1)
            self.assertEqual(status["checkpoint_count"], 1)
            self.assertEqual(
                status["latest_checkpoint"]["note"],
                "Research foundation saved",
            )


if __name__ == "__main__":
    unittest.main()
