from __future__ import annotations
import json, sqlite3
from pathlib import Path
DEFAULT_DB = Path(__file__).parent / "data" / "research_memory.sqlite3"
SCHEMA = """
PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS projects(id INTEGER PRIMARY KEY AUTOINCREMENT,name TEXT NOT NULL,topic TEXT NOT NULL DEFAULT '',audience TEXT NOT NULL DEFAULT '',purpose TEXT NOT NULL DEFAULT '',status TEXT NOT NULL DEFAULT 'active',created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS sources(id INTEGER PRIMARY KEY AUTOINCREMENT,project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,title TEXT NOT NULL DEFAULT '',url TEXT NOT NULL,source_type TEXT NOT NULL DEFAULT 'website',notes TEXT NOT NULL DEFAULT '',status TEXT NOT NULL DEFAULT 'queued',summary TEXT NOT NULL DEFAULT '',excerpt TEXT NOT NULL DEFAULT '',content_hash TEXT NOT NULL DEFAULT '',error TEXT NOT NULL DEFAULT '',published_at TEXT,accessed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS findings(id INTEGER PRIMARY KEY AUTOINCREMENT,project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,source_id INTEGER REFERENCES sources(id) ON DELETE SET NULL,claim TEXT NOT NULL,detail TEXT NOT NULL DEFAULT '',source_url TEXT NOT NULL DEFAULT '',confidence TEXT NOT NULL DEFAULT 'low',evidence TEXT NOT NULL DEFAULT '',created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS tasks(id INTEGER PRIMARY KEY AUTOINCREMENT,project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,title TEXT NOT NULL,notes TEXT NOT NULL DEFAULT '',status TEXT NOT NULL DEFAULT 'pending',created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS chapters(id INTEGER PRIMARY KEY AUTOINCREMENT,project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,number INTEGER NOT NULL,title TEXT NOT NULL,objective TEXT NOT NULL DEFAULT '',body TEXT NOT NULL DEFAULT '',status TEXT NOT NULL DEFAULT 'planned',UNIQUE(project_id,number));
CREATE TABLE IF NOT EXISTS checkpoints(id INTEGER PRIMARY KEY AUTOINCREMENT,project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,stage TEXT NOT NULL DEFAULT 'general',message TEXT NOT NULL DEFAULT '',data_json TEXT NOT NULL DEFAULT '{}',note TEXT NOT NULL DEFAULT '',created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS visual_evidence(id INTEGER PRIMARY KEY AUTOINCREMENT,project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,filename TEXT NOT NULL,file_path TEXT NOT NULL,caption TEXT NOT NULL DEFAULT '',source_url TEXT NOT NULL DEFAULT '',created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS logs(id INTEGER PRIMARY KEY AUTOINCREMENT,project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,message TEXT NOT NULL,level TEXT NOT NULL DEFAULT 'info',created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS research_jobs(id INTEGER PRIMARY KEY AUTOINCREMENT,project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,kind TEXT NOT NULL DEFAULT 'research',status TEXT NOT NULL DEFAULT 'queued',payload_json TEXT NOT NULL DEFAULT '{}',result_json TEXT NOT NULL DEFAULT '{}',error TEXT NOT NULL DEFAULT '',created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,started_at TEXT,finished_at TEXT);
CREATE TABLE IF NOT EXISTS book_versions(id INTEGER PRIMARY KEY AUTOINCREMENT,project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,version_number INTEGER NOT NULL,formats_json TEXT NOT NULL DEFAULT '[]',source_count INTEGER NOT NULL DEFAULT 0,finding_count INTEGER NOT NULL DEFAULT 0,chapter_count INTEGER NOT NULL DEFAULT 0,verified_at TEXT,notes TEXT NOT NULL DEFAULT '',created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,UNIQUE(project_id,version_number));
"""
class ResearchDB:
 def __init__(self,path=DEFAULT_DB):
  self.path=Path(path); self.path.parent.mkdir(parents=True,exist_ok=True)
 def connect(self):
  c=sqlite3.connect(self.path,timeout=30); c.row_factory=sqlite3.Row; c.execute("PRAGMA foreign_keys=ON"); c.execute("PRAGMA journal_mode=WAL"); c.execute("PRAGMA synchronous=NORMAL"); return c
 def initialize(self):
  with self.connect() as c:
   c.executescript(SCHEMA)
   upgrades={"projects":{"audience":"TEXT NOT NULL DEFAULT ''","purpose":"TEXT NOT NULL DEFAULT ''","last_verified_at":"TEXT"},"sources":{"status":"TEXT NOT NULL DEFAULT 'queued'","summary":"TEXT NOT NULL DEFAULT ''","excerpt":"TEXT NOT NULL DEFAULT ''","content_hash":"TEXT NOT NULL DEFAULT ''","error":"TEXT NOT NULL DEFAULT ''","published_at":"TEXT","accessed_at":"TEXT"},"findings":{"source_id":"INTEGER REFERENCES sources(id) ON DELETE SET NULL","evidence":"TEXT NOT NULL DEFAULT ''","source_url":"TEXT NOT NULL DEFAULT ''"},"checkpoints":{"stage":"TEXT NOT NULL DEFAULT 'general'","message":"TEXT NOT NULL DEFAULT ''","data_json":"TEXT NOT NULL DEFAULT '{}'" }}
   for table,cols in upgrades.items():
    present={r["name"] for r in c.execute("PRAGMA table_info("+table+")")}
    for name,decl in cols.items():
     if name not in present: c.execute("ALTER TABLE "+table+" ADD COLUMN "+name+" "+decl)
   c.execute("UPDATE sources SET accessed_at=CURRENT_TIMESTAMP WHERE accessed_at IS NULL OR accessed_at=''")
 def init(self): self.initialize()
 def rows(self,sql,params=()):
  with self.connect() as c: return [dict(r) for r in c.execute(sql,params).fetchall()]
 def row(self,sql,params=()):
  with self.connect() as c:
   r=c.execute(sql,params).fetchone(); return dict(r) if r else None
 def execute(self,sql,params=()):
  with self.connect() as c: return c.execute(sql,params).lastrowid
 def create_project(self,name,topic="",audience="",purpose=""):
  with self.connect() as c:
   cur=c.execute("INSERT INTO projects(name,topic,audience,purpose) VALUES(?,?,?,?)",(name,topic,audience,purpose)); return int(cur.lastrowid)
 def list_projects(self): return self.rows("SELECT * FROM projects ORDER BY id DESC")
 def update_project(self,pid,name,topic,audience,purpose):
  with self.connect() as c:
   cur=c.execute("UPDATE projects SET name=?,topic=?,audience=?,purpose=?,updated_at=CURRENT_TIMESTAMP WHERE id=?",(name,topic,audience,purpose,pid))
   if cur.rowcount != 1: raise ValueError("Project "+str(pid)+" does not exist.")
 def delete_project(self,pid):
  # Foreign-key cascades remove only data owned by this project.
  with self.connect() as c:
   cur=c.execute("DELETE FROM projects WHERE id=?",(pid,))
   if cur.rowcount != 1: raise ValueError("Project "+str(pid)+" does not exist.")
 def project(self,pid):
  p=self.row("SELECT * FROM projects WHERE id=?",(pid,))
  if not p: raise ValueError("Project "+str(pid)+" does not exist.")
  return p
 def add_source(self,pid,title,url,source_type="website",notes=""):
  with self.connect() as c:
   cur=c.execute("INSERT INTO sources(project_id,title,url,source_type,notes) VALUES(?,?,?,?,?)",(pid,title,url,source_type,notes)); return int(cur.lastrowid)
 def add_finding(self,pid,claim,detail="",source_url="",confidence="low",source_id=None,evidence=""):
  with self.connect() as c:
   cur=c.execute("INSERT INTO findings(project_id,source_id,claim,detail,source_url,confidence,evidence) VALUES(?,?,?,?,?,?,?)",(pid,source_id,claim,detail,source_url,confidence,evidence)); return int(cur.lastrowid)
 def save_checkpoint(self,pid,*args,**kwargs):
  if len(args)>=2: stage,message=args[0],args[1]; data=args[2] if len(args)>2 else kwargs.get("data")
  elif len(args)==1: stage,message="general",args[0]; data=kwargs.get("data")
  else: stage=kwargs.get("stage","general"); message=kwargs.get("message",kwargs.get("note","")); data=kwargs.get("data")
  with self.connect() as c:
   cur=c.execute("INSERT INTO checkpoints(project_id,stage,message,note,data_json) VALUES(?,?,?,?,?)",(pid,str(stage),str(message),str(message),json.dumps(data or {},ensure_ascii=False,default=str))); return int(cur.lastrowid)
 def log(self,pid,message,level="info"): self.execute("INSERT INTO logs(project_id,message,level) VALUES(?,?,?)",(pid,message,level))
 def status(self,pid):
  self.project(pid)
  return {"sources_count":self.row("SELECT COUNT(*) n FROM sources WHERE project_id=?",(pid,))["n"],"findings_count":self.row("SELECT COUNT(*) n FROM findings WHERE project_id=?",(pid,))["n"],"checkpoints_count":self.row("SELECT COUNT(*) n FROM checkpoints WHERE project_id=?",(pid,))["n"]}
 def add_visual(self,pid,filename,file_path,caption="",source_url=""):
  with self.connect() as c:
   cur=c.execute("INSERT INTO visual_evidence(project_id,filename,file_path,caption,source_url) VALUES(?,?,?,?,?)",(pid,filename,file_path,caption,source_url)); return int(cur.lastrowid)
 def list_visuals(self,pid): return self.rows("SELECT * FROM visual_evidence WHERE project_id=? ORDER BY id DESC",(pid,))
 def add_task(self,pid,title,notes=""):
  with self.connect() as c:
   cur=c.execute("INSERT INTO tasks(project_id,title,notes) VALUES(?,?,?)",(pid,title,notes)); return int(cur.lastrowid)
 def enqueue_job(self,pid,kind="research",payload=None):
  with self.connect() as c:
   cur=c.execute("INSERT INTO research_jobs(project_id,kind,status,payload_json) VALUES(?,?,'queued',?)",(pid,kind,json.dumps(payload or {},ensure_ascii=False)))
   return int(cur.lastrowid)
 def list_jobs(self,pid,limit=20):
  return self.rows("SELECT * FROM research_jobs WHERE project_id=? ORDER BY id DESC LIMIT ?",(pid,limit))
 def job(self,job_id): return self.row("SELECT * FROM research_jobs WHERE id=?",(job_id,))
 def claim_job(self):
  with self.connect() as c:
   c.execute("BEGIN IMMEDIATE")
   item=c.execute("SELECT * FROM research_jobs WHERE status='queued' ORDER BY id LIMIT 1").fetchone()
   if not item:return None
   cur=c.execute("UPDATE research_jobs SET status='running',started_at=CURRENT_TIMESTAMP,updated_at=CURRENT_TIMESTAMP,error='' WHERE id=? AND status='queued'",(item["id"],))
   if cur.rowcount!=1:return None
   return dict(c.execute("SELECT * FROM research_jobs WHERE id=?",(item["id"],)).fetchone())
 def finish_job(self,job_id,result):
  with self.connect() as c:
   c.execute("UPDATE research_jobs SET status='completed',result_json=?,updated_at=CURRENT_TIMESTAMP,finished_at=CURRENT_TIMESTAMP WHERE id=?",(json.dumps(result or {},ensure_ascii=False,default=str),job_id))
 def fail_job(self,job_id,error):
  with self.connect() as c:
   c.execute("UPDATE research_jobs SET status='failed',error=?,updated_at=CURRENT_TIMESTAMP,finished_at=CURRENT_TIMESTAMP WHERE id=?",(str(error)[:2000],job_id))
 def recover_interrupted_jobs(self):
  with self.connect() as c:
   c.execute("UPDATE research_jobs SET status='queued',updated_at=CURRENT_TIMESTAMP WHERE status='running'")
 def record_verification(self,pid,notes="User-reviewed source quality, evidence, dates, conflicts and gaps"):
  self.project(pid)
  with self.connect() as c:
   c.execute("UPDATE projects SET last_verified_at=CURRENT_TIMESTAMP,updated_at=CURRENT_TIMESTAMP WHERE id=?",(pid,))
  self.save_checkpoint(pid,"research_verified",notes)
  return self.project(pid)["last_verified_at"]
 def record_version(self,pid,formats,notes="Temporary e-book export generated"):
  self.project(pid)
  status=self.status(pid)
  chapters=self.row("SELECT COUNT(*) n FROM chapters WHERE project_id=?",(pid,))["n"]
  with self.connect() as c:
   number=c.execute("SELECT COALESCE(MAX(version_number),0)+1 n FROM book_versions WHERE project_id=?",(pid,)).fetchone()["n"]
   cur=c.execute("INSERT INTO book_versions(project_id,version_number,formats_json,source_count,finding_count,chapter_count,verified_at,notes) VALUES(?,?,?,?,?,?,(SELECT last_verified_at FROM projects WHERE id=?),?)",
    (pid,number,json.dumps(list(formats)),status["sources_count"],status["findings_count"],chapters,pid,notes))
   return int(cur.lastrowid)
 def list_versions(self,pid):
  return self.rows("SELECT * FROM book_versions WHERE project_id=? ORDER BY version_number DESC",(pid,))
 def project_status(self,pid):
  p=self.project(pid); s=self.status(pid)
  p.update({"source_count":s["sources_count"],"finding_count":s["findings_count"],
            "task_count":self.row("SELECT COUNT(*) n FROM tasks WHERE project_id=?",(pid,))["n"],
            "checkpoint_count":s["checkpoints_count"]})
  p["latest_checkpoint"]=self.row("SELECT note,created_at FROM checkpoints WHERE project_id=? ORDER BY id DESC LIMIT 1",(pid,))
  return p
