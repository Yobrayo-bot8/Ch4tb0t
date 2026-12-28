import tempfile,unittest
from pathlib import Path
from database import ResearchDB
from writer import create_outline,draft_chapters
from verifier import verify
class EngineTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.db=ResearchDB(Path(self.tmp.name)/"db.sqlite"); self.db.init()
        self.pid=self.db.create_project("Test guide","Test topic")
    def tearDown(self):self.tmp.cleanup()
    def test_project_memory(self):
        sid=self.db.add_source(self.pid,"Example","https://example.org")
        self.db.execute("UPDATE sources SET status='processed' WHERE id=?",(sid,))
        self.db.execute("INSERT INTO findings(project_id,source_id,claim,detail) VALUES(?,?,?,?)",(self.pid,sid,"Test claim","A sufficiently long evidence detail for this test."))
        self.db.save_checkpoint(self.pid,"research","saved")
        self.assertEqual(self.db.status(self.pid)["findings_count"],1)
    def test_outline_draft_structural_verification(self):
        sid=self.db.add_source(self.pid,"Example","https://example.org")
        self.db.execute("UPDATE sources SET status='processed' WHERE id=?",(sid,))
        self.db.execute("INSERT INTO findings(project_id,source_id,claim,detail) VALUES(?,?,?,?)",(self.pid,sid,"Test claim","A sufficiently long evidence detail for this test."))
        self.assertEqual(len(create_outline(self.db,self.pid)),8)
        self.assertEqual(draft_chapters(self.db,self.pid),8)
        self.assertTrue(verify(self.db,self.pid)["passed"])
        self.assertIn("Structural checks only",verify(self.db,self.pid)["limitation"])
if __name__=="__main__":unittest.main()
