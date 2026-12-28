import tempfile, unittest
from pathlib import Path
from database import ResearchDB
from writer import create_outline, draft_chapters, classify_niche, select_outline
from verifier import verify
from research_plan import build_plan


class EngineTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = ResearchDB(Path(self.tmp.name) / "db.sqlite")
        self.db.init()
        self.pid = self.db.create_project("Test guide", "Test topic")

    def tearDown(self):
        self.tmp.cleanup()

    def test_project_memory(self):
        sid = self.db.add_source(self.pid, "Example", "https://example.org")
        self.db.execute("UPDATE sources SET status='processed' WHERE id=?", (sid,))
        self.db.execute(
            "INSERT INTO findings(project_id,source_id,claim,detail) VALUES(?,?,?,?)",
            (self.pid, sid, "Test claim", "A sufficiently long evidence detail for this test."),
        )
        self.db.save_checkpoint(self.pid, "research", "saved")
        self.assertEqual(self.db.status(self.pid)["findings_count"], 1)

    def test_outline_draft_structural_verification(self):
        sid = self.db.add_source(self.pid, "Example", "https://example.org")
        self.db.execute("UPDATE sources SET status='processed' WHERE id=?", (sid,))
        self.db.execute(
            "INSERT INTO findings(project_id,source_id,claim,detail) VALUES(?,?,?,?)",
            (self.pid, sid, "Test claim", "A sufficiently long evidence detail for this test."),
        )
        self.assertEqual(len(create_outline(self.db, self.pid)), 8)
        self.assertEqual(draft_chapters(self.db, self.pid), 8)
        self.assertTrue(verify(self.db, self.pid)["passed"])
        self.assertIn("Structural checks only", verify(self.db, self.pid)["limitation"])

    def test_niche_classification(self):
        cases = {
            "KRA iTax guide": "tax_finance",
            "Python programming for beginners": "technology",
            "Poultry farming handbook": "agriculture",
            "Nutrition and wellness basics": "health",
            "KCSE biology study guide": "education",
            "Small business marketing": "business",
            "Freelancing career roadmap": "career",
            "Kenya travel guide": "travel",
        }
        for topic, expected in cases.items():
            with self.subTest(topic=topic):
                self.assertEqual(classify_niche(topic), expected)

    def test_export_formats_create_valid_files(self):
        import zipfile
        import publisher
        sid = self.db.add_source(self.pid, "Example", "https://example.org")
        self.db.execute("UPDATE sources SET status='processed' WHERE id=?", (sid,))
        self.db.execute(
            "INSERT INTO findings(project_id,source_id,claim,detail) VALUES(?,?,?,?)",
            (self.pid, sid, "Supported claim", "Evidence detail used in the sample chapter."),
        )
        chapters = create_outline(self.db, self.pid)
        self.db.execute("UPDATE chapters SET body=? WHERE id=?",
                        ("A sample paragraph with source marker [S1].", chapters[0]["id"]))
        with tempfile.TemporaryDirectory() as outdir:
            original = publisher.OUT
            publisher.OUT = Path(outdir)
            try:
                files = publisher.publish(self.db, self.pid, ["pdf", "docx", "epub", "md"])
                self.assertEqual(len(files), 4)
                for filename in files:
                    self.assertTrue(Path(filename).is_file())
                    self.assertGreater(Path(filename).stat().st_size, 50)
                epub = next(x for x in files if x.endswith(".epub"))
                with zipfile.ZipFile(epub) as archive:
                    self.assertEqual(archive.namelist()[0], "mimetype")
                    self.assertIn("OEBPS/nav.xhtml", archive.namelist())
                    self.assertIn("OEBPS/content.opf", archive.namelist())
                pdf = next(x for x in files if x.endswith(".pdf"))
                self.assertTrue(Path(pdf).read_bytes().startswith(b"%PDF"))
            finally:
                publisher.OUT = original

    def test_html_extractor_captures_published_date(self):
        from extractor import TextExtractor
        parser = TextExtractor()
        parser.feed('<html><head><title>Example</title><meta property="article:published_time" content="2026-10-15"></head><body><p>Readable article content.</p></body></html>')
        self.assertEqual(parser.published_at, "2026-10-15")
        self.assertEqual(" ".join(parser.title), "Example")

    def test_outline_roadmap_visual_is_generated(self):
        from visuals import generate_outline_roadmap
        chapters = [{"title": "Start here", "objective": "Understand the basics."},
                    {"title": "Apply the method", "objective": "Follow the practical process."}]
        with tempfile.TemporaryDirectory() as folder:
            target = generate_outline_roadmap(chapters, Path(folder) / "roadmap.png")
            self.assertTrue(target.is_file())
            from PIL import Image
            with Image.open(target) as image:
                self.assertEqual(image.format, "PNG")
                self.assertGreater(image.width, 1000)

    def test_research_plans_adapt_to_niche(self):
        tax = build_plan("KRA iTax guide", "Beginners", "Practical tax filing")
        health = build_plan("Nutrition and wellness", "General readers", "Evidence-based overview")
        self.assertEqual(tax["niche"], "tax_finance")
        self.assertEqual(health["niche"], "health")
        self.assertTrue(any("legislation" in x.lower() or "tax authority" in x.lower()
                            for x in tax["source_strategy"]))
        self.assertTrue(any("clinical" in x.lower() or "health" in x.lower()
                            for x in health["source_strategy"]))

    def test_verification_and_version_metadata(self):
        verified = self.db.record_verification(self.pid)
        self.assertTrue(verified)
        version_id = self.db.record_version(self.pid, ["pdf", "epub"])
        self.assertGreater(version_id, 0)
        versions = self.db.list_versions(self.pid)
        self.assertEqual(versions[0]["version_number"], 1)
        self.assertIn("pdf", versions[0]["formats_json"])
        self.assertEqual(versions[0]["verified_at"], verified)

    def test_research_loop_is_bounded_and_checkpoints_each_pass(self):
        from unittest.mock import patch
        from researcher import research_project
        results = [
            {"candidates": 4, "attempted": 3, "processed": 2, "failed": 1,
             "already_processed": 0, "connector_errors": []},
            {"candidates": 2, "attempted": 1, "processed": 0, "failed": 1,
             "already_processed": 1, "connector_errors": []},
        ]
        with patch("researcher._research_pass", side_effect=results) as mocked:
            total = research_project(self.db, self.pid, "sample topic",
                                     queries=["question one", "question two"], max_rounds=4)
        self.assertEqual(mocked.call_count, 2)
        self.assertEqual(total["rounds"], 2)
        self.assertEqual(total["processed"], 2)
        stages = [row["stage"] for row in self.db.rows(
            "SELECT stage FROM checkpoints WHERE project_id=? ORDER BY id", (self.pid,))]
        self.assertEqual(stages.count("research_round_started"), 2)
        self.assertEqual(stages.count("research_round_complete"), 2)

    def test_persistent_job_queue_and_recovery(self):
        job_id = self.db.enqueue_job(self.pid, payload={"query": "test"})
        claimed = self.db.claim_job()
        self.assertEqual(claimed["id"], job_id)
        self.assertEqual(claimed["status"], "running")
        self.db.recover_interrupted_jobs()
        self.assertEqual(self.db.job(job_id)["status"], "queued")
        claimed_again = self.db.claim_job()
        self.assertEqual(claimed_again["id"], job_id)
        self.db.finish_job(job_id, {"processed": 3})
        self.assertEqual(self.db.job(job_id)["status"], "completed")
        self.assertIn('"processed": 3', self.db.job(job_id)["result_json"])

    def test_outline_changes_by_niche_and_stays_eight_chapters(self):
        _, tech = select_outline("Python programming guide")
        _, farm = select_outline("Poultry farming handbook")
        _, tax = select_outline("KRA iTax guide")
        self.assertEqual(len(tech), 8)
        self.assertEqual(len(farm), 8)
        self.assertEqual(len(tax), 8)
        self.assertNotEqual(tech[1][0], farm[1][0])
        self.assertIn("soil", " ".join(x[1] for x in farm).lower())
        self.assertIn("primary sources", " ".join(x[1] for x in tax).lower())


if __name__ == "__main__":
    unittest.main()
