"""Private single-user Streamlit interface for the research/e-book engine."""
from __future__ import annotations
import os,json,hmac,uuid,base64
from pathlib import Path
import streamlit as st
from database import ResearchDB
from researcher import research_project
from writer import create_outline,draft_chapters
from analyzer import analyze
from verifier import verify
from publisher import publish
from research_plan import build_plan,completeness_report
from cleanup import cleanup
from research_gate import assess
from ai_providers import DEFAULT_TASK_ROUTES,DEFAULT_OPENROUTER_POOL

st.set_page_config(page_title="Yobrix AI",page_icon="✨",layout="wide")

st.markdown("""
<style>
:root {
  --yb-bg: #070914;
  --yb-glass: rgba(18, 25, 48, .62);
  --yb-line: rgba(151, 190, 255, .16);
  --yb-cyan: #39e7ff;
  --yb-violet: #a855f7;
}
.stApp {
  background:
    radial-gradient(ellipse at 12% 0%, rgba(0, 194, 255, .16), transparent 34%),
    radial-gradient(ellipse at 88% 12%, rgba(139, 61, 255, .16), transparent 32%),
    radial-gradient(ellipse at 50% 100%, rgba(0, 91, 180, .12), transparent 42%),
    linear-gradient(145deg, #050711 0%, #0a1020 48%, #080817 100%);
  color: #edf4ff;
}
[data-testid="stHeader"] { background: rgba(5, 8, 20, .48); backdrop-filter: blur(18px); }
[data-testid="stAppViewContainer"] > .main .block-container {
  max-width: 1320px; padding-top: 2.1rem; padding-bottom: 4rem;
}
[data-testid="stSidebar"] {
  background: linear-gradient(180deg, rgba(14, 22, 43, .88), rgba(8, 12, 28, .94));
  border-right: 1px solid var(--yb-line);
  backdrop-filter: blur(24px);
}
[data-testid="stSidebar"] > div:first-child { background: transparent; }
h1, h2, h3 { letter-spacing: -.035em; color: #f4f8ff; }
h1 { font-weight: 780; text-shadow: 0 0 34px rgba(40, 190, 255, .18); }
p, label, .stCaption { color: #bdc9df; }
[data-testid="stMarkdownContainer"] a { color: #55ddff; }
[data-testid="stImage"] img {
  filter: drop-shadow(0 0 22px rgba(0, 188, 255, .18));
  border-radius: 18px;
}
div[data-testid="stVerticalBlockBorderWrapper"],
div[data-testid="stExpander"],
div[data-testid="stForm"],
div[data-testid="stMetric"],
div[data-testid="stDataFrame"],
div[data-testid="stFileUploader"] {
  background: linear-gradient(145deg, rgba(29, 42, 72, .58), rgba(12, 18, 37, .58));
  border: 1px solid var(--yb-line);
  border-radius: 20px;
  box-shadow: 0 14px 42px rgba(0, 0, 0, .22), inset 0 1px 0 rgba(255,255,255,.045);
  backdrop-filter: blur(22px);
}
div[data-testid="stExpander"] { overflow: hidden; }
div[data-testid="stTabs"] [data-baseweb="tab-list"] {
  gap: 8px; background: rgba(14, 21, 41, .58); padding: 7px;
  border: 1px solid var(--yb-line); border-radius: 18px;
}
div[data-testid="stTabs"] button[role="tab"] {
  border-radius: 13px; color: #aebbd3; padding: 9px 16px;
}
div[data-testid="stTabs"] button[role="tab"][aria-selected="true"] {
  color: white; background: linear-gradient(110deg, rgba(0, 190, 255, .22), rgba(153, 70, 255, .22));
  box-shadow: inset 0 0 0 1px rgba(98, 207, 255, .22);
}
.stButton > button, .stFormSubmitButton > button, [data-testid="stDownloadButton"] > button {
  border: 1px solid rgba(79, 205, 255, .38);
  border-radius: 14px; color: #f7fbff;
  background: linear-gradient(110deg, rgba(0, 174, 225, .26), rgba(130, 69, 230, .27));
  box-shadow: 0 8px 26px rgba(0, 155, 255, .12), inset 0 1px 0 rgba(255,255,255,.12);
  transition: transform .18s ease, box-shadow .18s ease, border-color .18s ease;
}
.stButton > button:hover, .stFormSubmitButton > button:hover, [data-testid="stDownloadButton"] > button:hover {
  transform: translateY(-1px); border-color: rgba(79, 220, 255, .72);
  box-shadow: 0 12px 32px rgba(0, 155, 255, .2);
}
input, textarea, [data-baseweb="select"] > div {
  background: rgba(7, 13, 29, .72) !important;
  border-color: rgba(139, 171, 220, .22) !important;
  border-radius: 13px !important; color: #eff6ff !important;
}
[data-testid="stMetricValue"] { color: #75eaff; text-shadow: 0 0 18px rgba(0, 210, 255, .2); }
[data-testid="stAlert"] { border-radius: 16px; backdrop-filter: blur(16px); }
hr { border-color: rgba(143, 180, 235, .14); }
[data-testid="stStatusWidget"] { background: rgba(15, 23, 42, .8); }
footer { visibility: hidden; }
@media (max-width: 700px) {
  [data-testid="stAppViewContainer"] > .main .block-container { padding: 1rem .8rem 3rem; }
  h1 { font-size: 1.8rem; }
  div[data-testid="stTabs"] [data-baseweb="tab-list"] { overflow-x: auto; }
}
</style>
""", unsafe_allow_html=True)

def render_yobrix_brand():
    assets=Path(__file__).parent/"assets"
    # Prefer the owner's exact PNG logo; keep the vector fallback until it is uploaded.
    png_logo=assets/"yobrix_logo.png"
    svg_logo=assets/"yobrix_logo.svg"
    if png_logo.is_file():
        st.image(str(png_logo),width=360)
        st.caption("RESEARCH  •  CREATE  •  INNOVATE")
    elif svg_logo.is_file():
        encoded=base64.b64encode(svg_logo.read_bytes()).decode("ascii")
        st.markdown(
            f'<div style="display:flex;align-items:center;gap:18px;padding:4px 0 18px;">'
            f'<img src="data:image/svg+xml;base64,{encoded}" style="width:min(100%,390px);height:auto;" alt="Yobrix AI">'
            f'<div style="color:#9ca3af;font-size:13px;letter-spacing:2px;">RESEARCH&nbsp; • &nbsp;CREATE&nbsp; • &nbsp;INNOVATE</div></div>',
            unsafe_allow_html=True)
    else:
        st.markdown("# ✨ YOBRIX AI")
        st.caption("Research · Create · Innovate")
render_yobrix_brand()
try:
    password=os.getenv("APP_PASSWORD") or st.secrets["APP_PASSWORD"]
except Exception:
    password=os.getenv("APP_PASSWORD","")
if not password:
    st.error("Access is locked. Configure APP_PASSWORD in the hosting environment/secrets before running this app.")
    st.stop()
if not st.session_state.get("authenticated",False):
    with st.form("login"):
        supplied=st.text_input("Private workspace password",type="password")
        login=st.form_submit_button("Unlock workspace")
    if login and hmac.compare_digest(supplied,password):
        st.session_state["authenticated"]=True
        st.rerun()
    elif login: st.error("Incorrect password.")
    st.stop()

def load_ai_settings():
    path=Path(os.getenv("AI_CONFIG_PATH",str(Path.home()/".config"/"ebook_studio"/"providers.json")))
    try:
        data=json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data,dict) else {}
    except (FileNotFoundError,json.JSONDecodeError,OSError):
        return {}

def _write_ai_settings(stored: dict) -> None:
    path=Path(os.getenv("AI_CONFIG_PATH",str(Path.home()/".config"/"ebook_studio"/"providers.json")))
    path.parent.mkdir(parents=True,exist_ok=True)
    try: os.chmod(path.parent,0o700)
    except OSError: pass
    temporary=path.with_suffix(".tmp")
    temporary.write_text(json.dumps(stored,ensure_ascii=False,indent=2),encoding="utf-8")
    try: os.chmod(temporary,0o600)
    except OSError: pass
    temporary.replace(path)
    try: os.chmod(path,0o600)
    except OSError: pass

def save_ai_setting(provider_name: str, api_key: str, model_id: str) -> None:
    stored=load_ai_settings()
    stored[provider_name]={"api_key":api_key.strip(),"model":model_id.strip()}
    _write_ai_settings(stored)

def save_task_routes(routes: dict) -> None:
    stored=load_ai_settings()
    stored["_task_routes"]={key:str(value).strip() for key,value in routes.items()}
    _write_ai_settings(stored)

_saved_ai_settings=load_ai_settings()

st.markdown("<div style=\"font-size:11px;letter-spacing:3px;color:#61dfff;font-weight:700;margin-top:4px;\">PRIVATE INTELLIGENCE WORKSPACE</div>",unsafe_allow_html=True)
st.title("Yobrix AI")
st.caption("Research  ·  Think  ·  Create  ·  Innovate")
db_path=os.getenv("RESEARCH_DB_PATH","data/research_memory.sqlite3")
db=ResearchDB(db_path); db.init()
from research_jobs import start_worker
start_worker(db_path)
cleanup(older_than_hours=12)
with st.sidebar.expander("⚙️ Private Settings",expanded=False):
    st.subheader("Yobrix AI · Private Settings")
    st.caption("Provider keys and model IDs are saved privately on this server after a successful connection test.")
    provider_labels={"None (manual/basic)":"none","Gemini":"gemini","OpenAI":"openai","AIMLAPI":"aimlapi","OpenRouter":"openrouter"}
    provider_label=st.selectbox("Primary AI provider",list(provider_labels))
    provider=provider_labels[provider_label]
    provider_configs={}
    model_overrides={}
    for name,label in (("gemini","Gemini"),("openai","OpenAI"),("aimlapi","AIMLAPI"),("openrouter","OpenRouter")):
        with st.expander(label+" configuration",expanded=(name==provider)):
            saved_cfg=_saved_ai_settings.get(name,{})
            if not isinstance(saved_cfg,dict): saved_cfg={}
            st.session_state.setdefault("ai_key_"+name,str(saved_cfg.get("api_key","")))
            default_model=str(saved_cfg.get("model",""))
            if name=="openrouter" and not default_model:
                default_model="\n".join(DEFAULT_OPENROUTER_POOL)
            st.session_state.setdefault("ai_model_"+name,default_model)
            key=st.text_input(label+" API key",type="password",key="ai_key_"+name,
                              help="Saved privately on this server after a successful test. Never paste it into chat or GitHub.")
            placeholder={"gemini":"gemini-3.5-flash-lite","openai":"gpt-4.1-mini",
                         "aimlapi":"Exact model ID from AIMLAPI catalogue",
                         "openrouter":"Exact model ID from OpenRouter catalogue"}[name]
            if name=="openrouter":
                chosen_model=st.text_area(label+" model IDs (one per line; tried in order)",
                    key="ai_model_"+name,height=110,
                    placeholder="Paste exact OpenRouter model IDs, one per line")
                st.caption("Add several model IDs here. If one is unavailable or rate-limited, the next configured model is tried.")
            else:
                chosen_model=st.text_input(label+" model ID",key="ai_model_"+name,placeholder=placeholder)
            provider_configs[name]={"api_key":key,"model":chosen_model.strip()}
            model_overrides[name]=chosen_model.strip()
    api_key=provider_configs.get(provider,{}).get("api_key","")
    model=model_overrides.get(provider,"")
    st.subheader("Task-based model assignments")
    st.caption("Each task has its own ordered OpenRouter model pool. These are starting assignments; benchmark results should determine final rankings.")
    task_labels={
        "research_planning":"Research planning and complex reasoning",
        "chapter_drafting":"Book and chapter drafting",
        "quality_review":"Independent quality review",
        "fast_classification":"Fast classification and tagging",
        "visual_analysis":"Visual analysis (not yet connected to image uploads)",
    }
    task_routes={}
    for task,label in task_labels.items():
        defaults="\n".join(DEFAULT_TASK_ROUTES[task])
        saved_routes=_saved_ai_settings.get("_task_routes",{})
        initial=str(saved_routes.get(task,defaults)) if isinstance(saved_routes,dict) else defaults
        st.session_state.setdefault("task_route_"+task,initial)
        with st.expander(label,expanded=False):
            task_routes[task]=st.text_area("Model IDs, one per line",key="task_route_"+task,height=95)
    if st.button("Save task assignments"):
        save_task_routes(task_routes)
        _saved_ai_settings["_task_routes"]=dict(task_routes)
        st.success("Task assignments saved privately on this server.")
    st.caption("Visual model IDs are recorded for the planned vision integration, but screenshot image transmission is not implemented yet.")
    allow_fallback=st.checkbox("Automatically try another configured provider if this one fails",value=False)
    if st.button("Test AI connection"):
        from ai_providers import complete_with_fallback,AIUnavailable
        try:
            if provider=="none": raise AIUnavailable("Select a provider first.")
            with st.spinner("Testing the selected provider only..."):
                _,used,used_model=complete_with_fallback(provider_configs,provider,
                    "Reply with exactly: CONNECTION_OK",model_overrides=model_overrides,
                    allow_fallback=False)
            save_ai_setting(provider,provider_configs[provider]["api_key"],model_overrides[provider])
            _saved_ai_settings[provider]={"api_key":provider_configs[provider]["api_key"],"model":model_overrides[provider]}
            st.success(f"Connection successful and settings saved: {used} · {used_model}")
            st.caption("This provider key and model are saved privately on the server and reload on future visits. The test may consume quota or incur charges.")
        except AIUnavailable as exc: st.error(str(exc))
    st.caption("Check each provider's pricing, free credits and billing controls. The app cannot prevent provider-side charges.")
    st.divider()
    st.caption(f"Database: {db_path}")
    st.warning("A local SQLite file on ephemeral hosting can be lost after restart. Configure durable private storage before relying on it.")

projects=db.rows("SELECT id,name,topic,status FROM projects ORDER BY id DESC")
tab_new,tab_work,tab_review,tab_publish=st.tabs(["New project","Research workspace","Evidence & quality","Export"])
with tab_new:
    st.subheader("Create a research project")
    with st.form("new_project"):
        name=st.text_input("Book/project title")
        topic=st.text_area("Topic",placeholder="Describe exactly what the book should investigate")
        audience=st.text_input("Intended reader")
        purpose=st.text_area("Purpose and desired depth")
        submitted=st.form_submit_button("Create project")
    if submitted:
        if not name.strip() or not topic.strip(): st.error("A title and topic are required.")
        else:
            new_pid=db.create_project(name.strip(),topic.strip(),audience.strip(),purpose.strip())
            st.success(f"Created project #{new_pid}. Select it in the Active project list after the page refreshes.")
            try:
                plan=build_plan(topic,audience,purpose,provider if provider!="none" else None,api_key or None,model or None,provider_configs,allow_fallback,task_routes)
                db.save_checkpoint(new_pid,"research_plan","Initial research plan created",plan)
                st.json(plan)
            except Exception as exc: st.error(f"Project created, but plan generation failed: {exc}")

if projects:
    labels={f"#{p['id']} · {p['name']}":p["id"] for p in projects}
    selected=st.selectbox("Active project",list(labels))
    pid=labels[selected]
else: pid=None

if pid:
    project=db.project(pid)
    cp=db.row("SELECT data_json FROM checkpoints WHERE project_id=? AND stage='research_plan' ORDER BY id DESC LIMIT 1",(pid,))
    plan=json.loads(cp["data_json"]) if cp else build_plan(project["topic"],project["audience"],project["purpose"])
    with tab_work:
        st.subheader(project["name"]); st.write(project["topic"])
        st.markdown("**Research plan**"); st.json(plan)
        st.markdown("**Research sources**")
        urls_text=st.text_area("Known public URLs (one per line)",height=90)
        limit=st.slider("Search results per research question",5,30,15,5)
        max_rounds=st.slider("Research passes (bounded)",1,4,2)
        if st.button("Queue / continue research",type="primary"):
            urls=[u.strip() for u in urls_text.splitlines() if u.strip()]
            questions=plan.get("questions",[])
            queries=[f"{project['topic']} {q.get('question','')}" for q in questions if isinstance(q,dict)]
            job_id=db.enqueue_job(pid,"research",{"query":project["topic"],"urls":urls or None,
                "limit":limit,"queries":queries or None,"max_rounds":max_rounds})
            st.success(f"Research job #{job_id} queued. It runs in the background; source records and checkpoints are saved.")
        st.subheader("Research jobs")
        jobs=db.list_jobs(pid,10)
        if jobs:
            st.dataframe([{"job":j["id"],"status":j["status"],"created":j["created_at"],
                           "error":j["error"] or "",
                           "result":j["result_json"] if j["status"]=="completed" else ""} for j in jobs],
                         use_container_width=True)
        if st.button("Refresh job status"):
            st.rerun()
        st.info("Research runs in a background worker with persistent job records. If the app process restarts, interrupted jobs are re-queued; processed URLs and checkpoints are retained. The hosting process must remain alive for active work.")
        status=db.status(pid)
        c1,c2,c3=st.columns(3); c1.metric("Sources",status["sources_count"]); c2.metric("Findings",status["findings_count"]); c3.metric("Checkpoints",status["checkpoints_count"])
        st.dataframe(db.rows("SELECT id,title,url,status,error FROM sources WHERE project_id=? ORDER BY id DESC",(pid,)),use_container_width=True)
        gate_report=assess(db,pid,plan)
        human_approved=st.checkbox("I have personally reviewed the sources, evidence, dates, conflicts and remaining gaps.")
        if st.button("Record research verification date",disabled=not human_approved):
            verified_at=db.record_verification(pid)
            st.success(f"Research review recorded: {verified_at}. This records your review; it does not independently certify factual accuracy.")
        st.json(gate_report)
        if st.button("Create / refresh chapter outline",disabled=not (gate_report["candidate_ready"] and human_approved)):
            create_outline(db,pid)
            db.save_checkpoint(pid,"human_research_approval","User confirmed manual evidence review")
            st.success("Outline saved after the research gate and manual review confirmation.")
        chapters=db.rows("SELECT id,number,title,objective,status FROM chapters WHERE project_id=? ORDER BY number",(pid,))
        if chapters:
            st.dataframe(chapters,use_container_width=True)
            if st.button("Create basic evidence-template drafts"):
                st.warning("This is a placeholder draft generator, not full book writing.")
                try: st.write(f"Created {draft_chapters(db,pid)} working chapter drafts.")
                except Exception as exc: st.error(str(exc))
            if provider!="none" and any(c.get("api_key") for c in provider_configs.values()):
                chosen=st.selectbox("Chapter for AI-assisted drafting",[(c["id"],f"{c['number']}. {c['title']}") for c in chapters],format_func=lambda x:x[1])
                if st.button("Generate evidence-bounded AI chapter draft"):
                    try:
                        from ai_writer import draft_chapter_with_ai
                        with st.spinner("Drafting from stored evidence only..."):
                            draft=draft_chapter_with_ai(db,pid,chosen[0],provider,api_key,model or None,provider_configs,allow_fallback,task_routes)
                        st.markdown(draft)
                        st.warning("AI output is an unverified draft. Check every factual statement against its original source.")
                    except Exception as exc: st.error(f"AI drafting failed: {exc}")
                if st.button("Draft all chapters with AI (checkpointed)"):
                    try:
                        from ai_writer import draft_all_chapters_with_ai
                        with st.spinner("Drafting the book chapter by chapter and saving each checkpoint..."):
                            completed=draft_all_chapters_with_ai(db,pid,provider,api_key,model or None,provider_configs,allow_fallback,task_routes)
                        st.success(f"Drafted {len(completed)} chapters. Review all citations and research gaps before export.")
                        st.json(completed)
                    except Exception as exc: st.error(f"Full-book drafting stopped: {exc}")

    with tab_review:
        findings=db.rows("SELECT f.id,f.source_id,f.claim,f.detail,f.confidence,s.title source_title,s.url FROM findings f LEFT JOIN sources s ON s.id=f.source_id WHERE f.project_id=? ORDER BY f.id DESC",(pid,))
        report=analyze(db,pid)
        st.metric("Extracted evidence candidates",len(findings))
        st.subheader("Evidence findings"); st.dataframe(findings,use_container_width=True)
        st.subheader("Potential conflict flags"); st.json(report["review_flags"])
        st.subheader("Research coverage"); st.json(completeness_report(plan,findings,report["source_count"]))
        st.caption("Coverage matching is heuristic triage, not proof of completeness or accuracy.")
        if provider!="none" and any(c.get("api_key") for c in provider_configs.values()) and st.button("AI critique of evidence"):
            try:
                from ai_providers import complete_for_task
                compact=[{"id":f["id"],"claim":f["claim"],"detail":f["detail"],"source":f["url"]} for f in findings[:120]]
                prompt="Identify unsupported claims, gaps, conflicts, stale information and further research questions. Do not claim to have opened or verified the source URLs.\n"+json.dumps({"plan":plan,"findings":compact},ensure_ascii=False)
                with st.spinner("Reviewing evidence..."):
                    critique,used_provider,used_model=complete_for_task("quality_review",provider_configs,prompt,preferred_provider=provider,model_overrides=model_overrides,task_routes=task_routes,allow_fallback=allow_fallback)
                st.markdown(critique); db.save_checkpoint(pid,"ai_evidence_critique","AI critique generated",{"provider":used_provider,"model":used_model,"critique":critique})
            except Exception as exc: st.error(f"AI review failed: {exc}")
        st.divider()
        st.subheader("Visual evidence and screenshots")
        st.caption("Upload genuine screenshots you are allowed to use. The app keeps the image with this private research project; do not upload passwords, personal IDs or private account information.")
        uploaded=st.file_uploader("Add screenshots or reference images",type=["png","jpg","jpeg","webp"],accept_multiple_files=True)
        visual_caption=st.text_input("What does this screenshot show?")
        visual_url=st.text_input("Public page URL shown (optional)")
        if uploaded and st.button("Save visual evidence"):
            folder=Path("data")/"visual_evidence"/str(pid)
            folder.mkdir(parents=True,exist_ok=True)
            saved=0
            for item in uploaded:
                if item.size>8*1024*1024:
                    st.warning(item.name+" is over the 8 MB limit and was skipped.");continue
                suffix=Path(item.name).suffix.lower()
                filename=uuid.uuid4().hex+suffix
                target=folder/filename
                target.write_bytes(item.getvalue())
                db.add_visual(pid,item.name,str(target),visual_caption,visual_url)
                saved+=1
            st.success(f"Saved {saved} visual evidence file(s).")
        visuals=db.list_visuals(pid)
        for visual in visuals:
            file=Path(visual["file_path"])
            if file.exists():
                st.image(str(file),caption=(visual["caption"] or visual["filename"]),use_container_width=True)
                if visual["source_url"]:st.caption(visual["source_url"])
        if st.button("Read text from screenshots (OCR)"):
            try:
                from ocr import extract_image_text
                extracted=0
                for visual in visuals:
                    image_path=Path(visual["file_path"])
                    if not image_path.is_file():
                        continue
                    text=extract_image_text(image_path)
                    if len(text.strip())<20:
                        continue
                    marker="OCR screenshot: "+visual["filename"]
                    source_url=visual["source_url"] or ("uploaded-screenshot://"+str(visual["id"]))
                    exists=db.row("SELECT id FROM findings WHERE project_id=? AND source_url=? AND evidence LIKE '%OCR extracted%' LIMIT 1",(pid,source_url))
                    if exists:
                        continue
                    source_id=db.add_source(pid,marker,source_url,"user_screenshot",
                                            "User-provided screenshot; OCR text is unverified.")
                    import hashlib
                    digest=hashlib.sha256(text.encode("utf-8")).hexdigest()
                    db.execute("UPDATE sources SET status='processed',summary=?,excerpt=?,content_hash=? WHERE id=?",
                               (text[:2400],text[:12000],digest,source_id))
                    db.add_finding(pid,marker,text[:12000],source_url,
                                   "low",source_id,"OCR extracted from user-provided screenshot; manually verify text and context.")
                    extracted+=1
                st.success(f"Extracted text from {extracted} screenshot(s). OCR text is unverified and now appears in the evidence review.")
            except Exception as exc:
                st.error(f"OCR could not run: {exc}. The host needs the Tesseract OCR system package.")
        st.subheader("Illustrative diagrams")
        if st.button("Generate chapter roadmap diagram"):
            try:
                from visuals import generate_outline_roadmap
                chapter_rows=db.rows("SELECT number,title,objective FROM chapters WHERE project_id=? ORDER BY number",(pid,))
                if not chapter_rows:
                    st.warning("Create the chapter outline first.")
                else:
                    folder=Path("data")/"visual_evidence"/str(pid)
                    target=folder/"chapter-roadmap.png"
                    generate_outline_roadmap(chapter_rows,target)
                    db.add_visual(pid,"chapter-roadmap.png",str(target),"Illustrative chapter roadmap; not factual evidence","")
                    st.success("Roadmap diagram generated and added to the book's visual evidence.")
                    st.image(str(target),caption="Illustrative chapter roadmap",use_container_width=True)
            except Exception as exc:
                st.error(f"Diagram generation failed: {exc}")
        st.subheader("Structural verification"); st.json(verify(db,pid))

    with tab_publish:
        st.subheader("Version history")
        st.dataframe(db.list_versions(pid),use_container_width=True)
        st.caption("Only compact version metadata is retained; exported book files remain temporary.")
        st.warning("Only export after reviewing research gaps, conflicts, citations and current facts. Current QA does not prove factual accuracy.")
        formats=st.multiselect("Formats",["pdf","docx","epub","md"],default=["pdf"])
        if st.button("Generate temporary export"):
            try:
                paths=publish(db,pid,formats)
                for path in paths:
                    file=Path(path)
                    st.download_button(f"Download {file.name}",file.read_bytes(),file_name=file.name)
                st.info("Files remain in output/ until the cleanup task removes expired files. Immediate deletion after download is not implemented.")
            except Exception as exc: st.error(f"Export failed: {exc}")
else:
    st.info("Create a project to begin.")
