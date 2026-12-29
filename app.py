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
from visual_workflow import sync_visual_requests, attach_upload_to_request, capture_chat_visual_requests
from manuscript_ingest import ingest_manuscript
from diagram_generator import generate_chapter_diagrams
from book_qa import review_and_revise_book
from agent_actions import parse_agent_response, apply_agent_actions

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
/* Executive YOBRIX studio — intentional asymmetric conversation grid */
:root{
 --yb-gold:#d8bd82;--yb-gold-soft:rgba(216,189,130,.18);
 --yb-ice:#dce8f7;--yb-muted:#8292aa;
}
.stApp{
 background:
 radial-gradient(ellipse at 4% 4%,rgba(37,89,113,.22),transparent 35%),
 radial-gradient(ellipse at 96% 8%,rgba(111,82,137,.18),transparent 32%),
 linear-gradient(145deg,#080b12 0%,#101522 52%,#090d16 100%)!important;
}
[data-testid="stAppViewContainer"]>.main .block-container{max-width:1180px;padding-top:1.3rem!important}
.yb-speaker{display:flex;align-items:center;gap:9px;margin:0 0 11px;font-size:9px;font-weight:800;letter-spacing:1.9px}
.yb-speaker i{font-style:normal;color:#aab9ce;font-weight:500;letter-spacing:1.2px}
.yb-ai-label{color:var(--yb-gold)}
.yb-user-label{justify-content:flex-end;color:#a9c8dc}
.yb-avatar{width:25px;height:25px;display:inline-flex;align-items:center;justify-content:center;border-radius:9px;
 background:linear-gradient(145deg,#28354b,#151d2d);border:1px solid rgba(216,189,130,.35);color:#f1d9a4;font-size:12px}
[data-testid="stChatMessage"]{
 width:100%!important;max-width:100%!important;min-height:56px;
 margin:0 0 15px!important;padding:16px 17px!important;
 border:1px solid rgba(173,190,215,.14)!important;border-radius:17px!important;
 background:linear-gradient(145deg,rgba(28,37,54,.92),rgba(17,24,38,.96))!important;
 box-shadow:0 12px 34px rgba(0,0,0,.22),inset 0 1px 0 rgba(255,255,255,.045)!important;
}
.yb-ai-label~[data-testid="stChatMessage"]{border-left:2px solid rgba(216,189,130,.6)!important}
.yb-user-label~[data-testid="stChatMessage"]{border-right:2px solid rgba(112,177,199,.65)!important}
[data-testid="stChatMessage"] [data-testid="stMarkdownContainer"]{font-size:14px!important;line-height:1.78!important;color:#e5ebf4!important}
[data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] p{margin:0 0 .8rem!important}
[data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] h1{font-size:1.48rem!important;color:#f4e5c2!important}
[data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] h2{font-size:1.2rem!important;color:#d9bd84!important}
[data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] h3{font-size:1.05rem!important;color:#9bc8d8!important}
[data-testid="stChatInput"]{
 border:1px solid rgba(216,189,130,.32)!important;border-radius:19px!important;
 background:linear-gradient(145deg,rgba(24,31,45,.98),rgba(13,19,30,.98))!important;
 box-shadow:0 14px 38px rgba(0,0,0,.28),inset 0 1px 0 rgba(255,255,255,.06)!important;
 padding:5px!important;
}
[data-testid="stChatInput"] textarea{background:transparent!important;border:0!important;box-shadow:none!important;
 color:#f0f3f8!important;font-size:15px!important;line-height:1.6!important}
[data-testid="stChatInput"] textarea::placeholder{color:#8290a5!important}
[data-testid="stChatInputSubmitButton"],[data-testid="stChatInput"] button[aria-label*="Send"]{
 display:flex!important;visibility:visible!important;opacity:1!important;
 background:linear-gradient(145deg,#d9c18e,#a88b58)!important;color:#101722!important;
 border:1px solid rgba(255,239,199,.45)!important;border-radius:12px!important;
 box-shadow:0 5px 16px rgba(190,157,95,.2)!important;
}
[data-testid="stChatInputSubmitButton"] svg{fill:#101722!important;stroke:#101722!important}
[data-testid="stChatInput"] [data-testid="stFileUploader"]{background:transparent!important;border:0!important;box-shadow:none!important}
[data-testid="stChatInput"] button[aria-label*="Attach"],[data-testid="stChatInput"] button[aria-label*="file"]{
 color:#d9c18e!important;background:rgba(216,189,130,.1)!important;border:1px solid rgba(216,189,130,.24)!important}
[data-testid="stVerticalBlock"]>.stHorizontalBlock{align-items:flex-start}
@media(max-width:700px){
 [data-testid="stAppViewContainer"]>.main .block-container{padding:.8rem .55rem 2.4rem!important}
 [data-testid="stChatMessage"]{padding:12px!important}
 [data-testid="stChatMessage"] [data-testid="stMarkdownContainer"]{font-size:13.5px!important;line-height:1.7!important}
 .yb-speaker{font-size:8px}
}

@media (max-width: 700px) {
  [data-testid="stAppViewContainer"] > .main .block-container { padding: 1rem .8rem 3rem; }
  h1 { font-size: 1.8rem; }
  div[data-testid="stTabs"] [data-baseweb="tab-list"] { overflow-x: auto; }
}
</style>
""", unsafe_allow_html=True)

def render_yobrix_brand():
    # Use the exact logo file supplied by the owner. Do not substitute the old concept.
    png_logo=Path(__file__).parent/"assets"/"file_000000002248920e959888ace77dedcf.png"
    if png_logo.is_file():
        st.image(str(png_logo),width=230)
        st.caption("RESEARCH  •  CREATE  •  INNOVATE")
    else:
        st.warning("Yobrix logo not found. Check assets/file_000000002248920e959888ace77dedcf.png.")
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
    # Keep the selected provider across Streamlit reruns. Prefer a saved provider
    # on first load so chat does not silently fall back to basic replies.
    _provider_options=list(provider_labels)
    _saved_provider=next((name for name in ("openrouter","gemini","aimlapi","openai")
        if isinstance(_saved_ai_settings.get(name),dict)
        and str(_saved_ai_settings[name].get("api_key","")).strip()),"none")
    _default_provider_label=next((label for label,name in provider_labels.items()
        if name==_saved_provider),"None (manual/basic)")
    st.session_state.setdefault("yobrix_primary_provider",_default_provider_label)
    provider_label=st.selectbox("Primary AI provider",_provider_options,
        key="yobrix_primary_provider")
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
        "visual_analysis":"Screenshot understanding and visual callout analysis",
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
    st.caption("The visual-analysis route is used when screenshots are uploaded. Models that accept image inputs are required; unavailable models are skipped and the original image is still saved.")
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

# Conversational Yobrix workspace. The research engine and database remain the source of truth.
import re
from datetime import datetime
from ai_providers import complete_with_fallback, AIUnavailable

db.execute("""CREATE TABLE IF NOT EXISTS chat_messages(
 id INTEGER PRIMARY KEY AUTOINCREMENT, project_id INTEGER, role TEXT NOT NULL,
 content TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
)""")

all_projects=db.rows("SELECT id,name,topic,status FROM projects ORDER BY id DESC")
if "yobrix_messages" not in st.session_state:
    st.session_state.yobrix_messages=[]
if "yobrix_active_project" not in st.session_state:
    st.session_state.yobrix_active_project=all_projects[0]["id"] if all_projects else None
if "yobrix_wizard" not in st.session_state:
    st.session_state.yobrix_wizard=None
if "yobrix_exports" not in st.session_state:
    st.session_state.yobrix_exports=[]

def chat_save(role, content):
    st.session_state.yobrix_messages.append({"role":role,"content":content})
    if len(st.session_state.yobrix_messages)>100:
        st.session_state.yobrix_messages=st.session_state.yobrix_messages[-100:]
    active=st.session_state.get("yobrix_active_project")
    if active:
        db.execute("INSERT INTO chat_messages(project_id,role,content) VALUES(?,?,?)",
                   (active,role,str(content)[:20000]))

def assistant_reply(text):
    chat_save("assistant",text)

def current_project():
    active=st.session_state.get("yobrix_active_project")
    if not active: return None
    try: return db.project(int(active))
    except Exception: return None

def project_plan(project):
    row=db.row("SELECT data_json FROM checkpoints WHERE project_id=? AND stage='research_plan' ORDER BY id DESC LIMIT 1",(project["id"],))
    if row:
        try: return json.loads(row["data_json"])
        except Exception: pass
    plan=build_plan(project["topic"],project["audience"],project["purpose"],
        provider if provider!="none" else None,api_key or None,model or None,
        provider_configs,allow_fallback,task_routes)
    db.save_checkpoint(project["id"],"research_plan","Initial research plan created",plan)
    return plan

def queue_project_research(project):
    plan=project_plan(project)
    questions=plan.get("questions",[])
    queries=[f"{project['topic']} {q.get('question','')}" for q in questions if isinstance(q,dict)]
    job=db.enqueue_job(project["id"],"research",{"query":project["topic"],"limit":20,
        "queries":queries or None,"max_rounds":3})
    db.save_checkpoint(project["id"],"chat_research_started",
        "Research automatically queued from the Yobrix conversation",{"job_id":job})
    return job

def save_chat_uploads(files, caption="User-provided screenshot"):
    project=current_project()
    if not project: return "Start a project before attaching files so I can file them correctly."
    folder=Path("data")/"visual_evidence"/str(project["id"])
    folder.mkdir(parents=True,exist_ok=True)
    image_count=0
    analysed_image_count=0
    manuscript_results=[]
    skipped=[]
    for item in files or []:
        if item.size>15*1024*1024:
            skipped.append(item.name+" (over 15 MB)")
            continue
        suffix=Path(item.name).suffix.lower()
        if suffix in {".png",".jpg",".jpeg",".webp"}:
            target=folder/(uuid.uuid4().hex+suffix)
            image_bytes=item.getvalue()
            target.write_bytes(image_bytes)
            visual_caption=caption
            try:
                from ai_providers import complete_image_for_task
                mime={".png":"image/png",".jpg":"image/jpeg",".jpeg":"image/jpeg",".webp":"image/webp"}.get(suffix,"image/png")
                visual_prompt=(
                    "Inspect this screenshot for an instructional ebook. Return JSON only with keys: summary, "
                    "elements, notes. elements must be an array of up to four clearly visible controls or regions, "
                    "each with label, box [x,y,width,height] using normalized 0-to-1 coordinates from the top-left, "
                    "and confidence from 0 to 1. Only include a box when the target is clearly visible and confidence "
                    "is at least 0.75. Coordinates must tightly surround the visible target. Do not guess invisible "
                    "actions, page state or hidden information. Never repeat personal identifiers, account numbers, "
                    "email addresses, phone numbers, passwords or private values. The summary should explain the screen "
                    "without exposing private data. User context: "+str(caption)[:1200]
                )
                visual_result,visual_provider,visual_model=complete_image_for_task(
                    "visual_analysis",provider_configs,visual_prompt,image_bytes,mime,
                    preferred_provider=provider if provider!="none" else "openrouter",
                    task_routes=task_routes
                )
                from visual_workflow import annotate_screenshot
                try:
                    visual_payload=json.loads(visual_result)
                except (TypeError,json.JSONDecodeError):
                    visual_payload={}
                visual_summary=str(visual_payload.get("summary",visual_result))
                element_labels=[str(item.get("label","")) for item in visual_payload.get("elements",[]) if isinstance(item,dict)]
                annotated_target=target.with_name(target.stem+"-annotated.png")
                annotated=False
                try:
                    annotated=annotate_screenshot(str(target),visual_result,str(annotated_target))
                except Exception as annotation_error:
                    db.log(project["id"],f"Screenshot callout overlay skipped: {annotation_error}","warning")
                if annotated:
                    target=annotated_target
                    visual_summary+=" Numbered callouts mark the visible controls identified by the vision model; compare them with the original screen."
                visual_caption=(str(caption)+"\\nVisual analysis ("+visual_provider+" · "+visual_model+"): "
                    +visual_summary+"\\nVisible elements: "+", ".join(element_labels))[:4000]
                db.save_checkpoint(project["id"],"visual_analysis",
                    f"Uploaded screenshot analysed using {visual_provider} · {visual_model}",
                    {"filename":item.name,"provider":visual_provider,"model":visual_model,"analysis":visual_result})
                db.log(project["id"],f"Visual model analysed user screenshot {item.name} using {visual_provider} · {visual_model}.")
                analysed_image_count+=1
            except Exception as exc:
                db.log(project["id"],f"Screenshot saved without model visual analysis: {exc}","warning")
            attach_upload_to_request(db,project["id"],item.name,str(target),visual_caption)
            image_count+=1
        elif suffix in {".pdf",".docx",".txt",".md",".markdown"}:
            try:
                result=ingest_manuscript(db,project["id"],item.name,item.getvalue())
                manuscript_results.append(result)
            except Exception as exc:
                skipped.append(item.name+" ("+str(exc)[:180]+")")
        else:
            skipped.append(item.name+" (unsupported format)")
    parts=[]
    if image_count:
        parts.append(
            f"Saved **{image_count} screenshot/image(s)** and associated them with the most relevant outstanding visual request where possible. "
            + (f"Vision analysis completed for **{analysed_image_count}** image(s); numbered callouts were added where the model returned high-confidence visible targets."
               if analysed_image_count else "No configured vision model completed image analysis, so the original images were saved without AI annotations.")
        )
    if manuscript_results:
        sections=sum(len(item["sections"]) for item in manuscript_results)
        parts.append(f"Imported **{len(manuscript_results)} manuscript file(s)** with {sections} section(s). The text is now available for chapter-by-chapter review, gap detection and revision.")
    if skipped:
        parts.append("Not imported: "+", ".join(skipped[:6])+".")
    if not parts:
        return "I couldn't import any of those files. Use PNG/JPG/WEBP for screenshots or PDF/DOCX/TXT/MD for manuscript drafts."
    return " ".join(parts)+" Tell me what you want changed, or ask me to review the imported draft for missing sections, unsupported claims and visuals."

def handle_chat(user_text):
    text=user_text.strip()
    low=text.lower()
    # Normalise common voice/keyboard misspellings before routing commands.
    low=re.sub(r"\breasearch\b|\breserch\b|\breseach\b","research",low)
    low=re.sub(r"\bcontine\b|\bcontinoue\b","continue",low)
    wizard=st.session_state.get("yobrix_wizard")

    # Accept complete natural-language briefs without requiring the old wizard.
    # A full brief is stored verbatim as purpose so assumptions and constraints survive.
    create_intent = bool(re.search(
        r"^(?:(?:please|kindly)\s+)?(?:(?:can|could)\s+you\s+|help\s+me\s+|i\s+want\s+to\s+|i\s+need\s+|i['’]d\s+like\s+to\s+|let['’]s\s+)?(?:create|make|write|develop|prepare|produce|build)\b",
        low
    ))
    direct_book_intent = bool(re.search(
        r"^(?:i\s+want|i\s+need|i['’]d\s+like)\s+(?:an?\s+)?(?:ebook|e-book|book|guide|handbook|manual)\b",
        low
    ))
    started_intent = bool(re.search(
        r"^(?:i['’]ve\s+started|i\s+have\s+started)\s+(?:writing|drafting)\b", low
    )) and current_project() is None
    brief_intent = (create_intent or direct_book_intent or started_intent) and bool(
        re.search(r"\b(ebook|e-book|book|guide|handbook|manual)\b", low)
    )
    if brief_intent:
        topic_match = re.search(
            r"\b(?:guide|handbook|ebook|e-book|book)\s+(?:about|on|to|for)\s+(.+?)(?:[.!?]\s|$)",
            text, re.I
        )
        if not topic_match:
            topic_match = re.search(r"\babout\s+(.+?)(?:[.!?]\s|$)", text, re.I)
        extracted_topic = topic_match.group(1).strip(" .,:;!?") if topic_match else ""
        if extracted_topic:
            topic = extracted_topic[:220]
            name = f"Comprehensive Guide to {topic}"
            audience = "Complete beginners; refined from the brief where specified"
            pid = db.create_project(name, topic, audience, text)
            st.session_state.yobrix_active_project = pid
            st.session_state.yobrix_wizard = None
            chat_save("user", text)
            project = db.project(pid)
            try:
                job = queue_project_research(project)
                assistant_reply(
                    f"I've interpreted your brief and created **{name}**.\n\n"
                    f"- **Topic:** {topic}\n- **Audience:** {audience}\n"
                    f"- **Research job:** #{job}\n\n"
                    "Research will run first. Once usable sources are extracted, YOBRIX will automatically "
                    "run independent model synthesis and quality-review roles against the same saved evidence. "
                    "Their findings will be stored as review material; they do not replace source verification."
                )
            except Exception as exc:
                assistant_reply(f"Your brief is saved as **{name}**, but I couldn't queue research: {exc}.")
            return
        assistant_reply("I can start that book in one go. What is the exact topic or subject the guide should cover?")
        return

    # A detailed project brief should be accepted in one turn, even if an older
    # step-by-step wizard is still waiting for a title/topic answer.
    if wizard and len(text) > 220:
        bold_topics=re.findall(r"\*\*(.+?)\*\*", text)
        topic_match=re.search(r"(?:guide to|about|on)\s+([^.!?\n]+)", text, re.I)
        extracted_topic=(bold_topics[0].strip(" *") if bold_topics else
                         (topic_match.group(1).strip(" *") if topic_match else ""))
        if extracted_topic and any(term in low for term in ("ebook","e-book","book","guide","research")):
            topic=extracted_topic
            name=f"Beginner's Guide to {topic}"
            audience="Complete beginners and students"
            purpose=text
            pid=db.create_project(name,topic,audience,purpose)
            st.session_state.yobrix_active_project=pid
            st.session_state.yobrix_wizard=None
            chat_save("user", text)
            project=db.project(pid)
            try:
                job=queue_project_research(project)
                assistant_reply(f"I understood your full brief and created **{name}** without making you repeat its details.\\n\\n- **Topic:** {topic}\\n- **Audience:** {audience}\\n- **Research job:** #{job}\\n\\nI've queued the initial research plan. The activity feed should report real discoveries, extracted sources and connector errors; I won't label an empty pass as successful.")
            except Exception as exc:
                assistant_reply(f"Your brief has been saved as **{name}**, but the first research job could not be queued: {exc}. I have not claimed research has started.")
            return

    if wizard:
        field=wizard["step"]
        if field=="title":
            wizard["title"]=text
            wizard["step"]="topic"
            assistant_reply("Great. What should the book investigate? Give me the topic and the important areas you want covered.")
            return
        if field=="topic":
            wizard["topic"]=text
            wizard["step"]="audience"
            assistant_reply("Who is the intended reader? For example, complete beginners, Kenyan small-business owners, students, or professionals.")
            return
        if field=="audience":
            wizard["audience"]=text
            wizard["step"]="purpose"
            assistant_reply("What should readers be able to understand or do after reading it? You can also say **comprehensive beginner-to-advanced guide**.")
            return
        if field=="purpose":
            wizard["purpose"]=text
            name=wizard["title"]; topic=wizard["topic"]; audience=wizard["audience"]
            purpose=text
            pid=db.create_project(name,topic,audience,purpose)
            st.session_state.yobrix_active_project=pid
            st.session_state.yobrix_wizard=None
            chat_save("user", f"Project brief: {name}. Topic: {topic}. Audience: {audience}. Purpose: {purpose}.")
            project=db.project(pid)
            try:
                job=queue_project_research(project)
                assistant_reply(f"Your project **{name}** is created. I've prepared its research plan and queued the first research run (job #{job}). I'll research first, save the evidence and checkpoints, then prepare the chapter structure. You can keep chatting or attach screenshots with the **＋ Add screenshots** control. Research must finish and the evidence needs review before I treat the book as ready to write.")
            except Exception as exc:
                assistant_reply(f"Your project **{name}** is saved, but I couldn't start its research plan: {exc}. I haven't marked research as started.")
            return

    if any(x in low for x in ["new project","start a project","create a project","new ebook","new e-book","write a book about","make a book about"]):
        st.session_state.yobrix_wizard={"step":"title"}
        assistant_reply("Absolutely. Let's start a new book. **What title should appear on the ebook?** We can refine it later.")
        return

    project=current_project()
    if not project and any(x in low for x in ["research","draft","write","export","status","continue"]):
        assistant_reply("Let's create a project first. Tell me **'Start a new project'** and I'll guide you through the details.")
        return

    if project and re.match(
        r"^(?:status|progress|how far|what have you done|update me|running task|current task|what are you doing|what is happening|what's happening|where are we|how is it going)\\b",
        low
    ):
        status=db.status(project["id"])
        jobs=db.list_jobs(project["id"],5)
        latest=jobs[0] if jobs else None
        state="No research job has been queued yet."
        if latest:
            try: result=json.loads(latest.get("result_json") or "{}")
            except Exception: result={}
            state=f"Latest job **#{latest['id']}** is **{latest['status']}**"
            if result:
                state+=f" · {result.get('processed',0)} extracted, {result.get('failed',0)} failed, {result.get('candidates',0)} candidates"
            if latest.get("error"): state+=" · Error: "+str(latest["error"])[:500]
        assistant_reply(f"Here's the real saved progress on **{project['name']}**:\n\n- Sources in the database: **{status['sources_count']}**\n- Evidence findings: **{status['findings_count']}**\n- Checkpoints: **{status['checkpoints_count']}**\n- {state}\n\nA completed job with zero extracted sources is not a successful research result. I'll show connector errors rather than call that finished research.")
        return

    if project and re.match(
        r"^(?:research(?:\\s+this)?|continue research|run research|resume research|find sources|search for sources|keep researching|carry on researching)\\b",
        low
    ):
        try:
            job=queue_project_research(project)
            assistant_reply(f"Got it — I'm continuing **{project['name']}**. I've queued research job **#{job}** using the active project's topic and saved research plan. I'll report the actual sources found, extracted and any connector errors in the work activity panel.")
        except Exception as exc: assistant_reply(f"I couldn't queue research: {exc}")
        return

    if project and any(x in low for x in ["review my manuscript","review my draft","check my ebook","check the book","quality review","audit the book","review the ebook"]):
        try:
            with st.spinner("YOBRIX is checking the complete manuscript against its saved source evidence..."):
                qa=review_and_revise_book(db,project["id"])
            if qa.get("status")=="completed":
                visual_items=qa.get("visual_requests",[])
                if isinstance(visual_items,str): visual_items=[visual_items]
                if visual_items:
                    capture_chat_visual_requests(db,project["id"],
                        "\\n".join("[VISUAL: "+str(item)+"]" for item in visual_items[:8]))
                revised=qa.get("revised_chapters",[])
                gaps=qa.get("global_gaps",[])
                message=(f"**Whole-book review completed.**\\n\\n"
                    f"- **Readiness:** {qa.get('overall_readiness','Not stated')}\\n"
                    f"- **Independent reviewer:** {qa.get('reviewer','Configured model')}\\n"
                    f"- **Chapters revised once:** {len(revised)}\\n"
                    f"- **Priority gaps:** {len(gaps)}\\n\\n"
                    + ("\\n".join("- "+str(item) for item in gaps[:8]) if gaps else "No global gaps were returned by the reviewer.")
                    + "\\n\\nThe review is saved in the project activity. Revisions remain drafts and must be checked against the cited source pages.")
                assistant_reply(message)
            else:
                assistant_reply("I couldn't complete the whole-book review: "+str(qa.get("error") or qa.get("reason") or qa.get("status"))+". Your existing manuscript remains saved.")
        except Exception as exc:
            assistant_reply(f"Manuscript review stopped: {exc}. Your existing draft remains saved.")
        return

    if project and re.match(
        r"^(?:i have reviewed the sources|i reviewed the sources|sources are reviewed|reviewed the sources)\\b",
        low
    ):
        try:
            plan=project_plan(project); report=assess(db,project["id"],plan)
            if not report.get("candidate_ready"):
                assistant_reply("Thanks. The research gate still shows gaps, so I won't pretend the evidence is complete. We should run another research pass or explicitly document unresolved gaps before drafting.")
                return
            db.record_verification(project["id"],"User confirmed manual review of research sources, evidence, dates, conflicts and gaps.")
            create_outline(db,project["id"])
            assistant_reply("Thanks. I've recorded your review and created the chapter outline. Next, say **'Draft the ebook'** and I'll generate the chapters from the stored evidence, preserving source markers and noting gaps.")
        except Exception as exc: assistant_reply(f"I couldn't complete the outline step: {exc}")
        return

    if project and any(x in low for x in ["draft the ebook","write the ebook","draft the book","write the book","create the chapters"]):
        try:
            chapters=db.rows("SELECT id,number,title,status FROM chapters WHERE project_id=? ORDER BY number",(project["id"],))
            # A provisional outline may exist before source review. Never let its
            # existence bypass the explicit evidence-review checkpoint.
            if not project.get("last_verified_at"):
                plan=project_plan(project); report=assess(db,project["id"],plan)
                if not report.get("candidate_ready"):
                    assistant_reply("I won't start full drafting yet. The evidence gate still shows gaps: "
                        + str(report.get("checks",{})) + ". Continue research or document unresolved gaps first.")
                    return
                assistant_reply("The provisional chapter structure is ready, and the evidence has reached the review threshold. "
                    "Please inspect the saved sources, dates, official guidance, conflicts and gaps, then say "
                    "**'I have reviewed the sources'**. Model agreement is not a substitute for this check.")
                return
            if not chapters:
                plan=project_plan(project); report=assess(db,project["id"],plan)
                if not report.get("candidate_ready"):
                    assistant_reply("I don't have a research-ready outline yet. I'll need to continue research and then have you review the sources before full drafting. Say **'Continue research'** to run another pass.")
                    return
                assistant_reply("The research gate is ready for your review. Please inspect the sources and evidence, then tell me **'I have reviewed the sources'**. I won't silently skip that quality checkpoint.")
                return
            if provider=="none" or not any(c.get("api_key") for c in provider_configs.values()):
                assistant_reply("The project has an outline, but no AI provider is configured. Open **Private Settings** and connect a provider before asking me to draft.")
                return
            from ai_writer import draft_all_chapters_with_ai
            with st.spinner("Yobrix is drafting chapters from the saved evidence and checkpointing progress..."):
                completed=draft_all_chapters_with_ai(db,project["id"],provider,api_key,model or None,
                    provider_configs,allow_fallback,task_routes)
            qa=review_and_revise_book(db,project["id"])
            qa_visuals=qa.get("visual_requests",[]) if isinstance(qa,dict) else []
            if isinstance(qa_visuals,str):
                qa_visuals=[qa_visuals]
            if qa_visuals:
                capture_chat_visual_requests(
                    db,project["id"],
                    "\\n".join("[VISUAL: "+str(item)+"]" for item in qa_visuals[:8])
                )
            diagrams=generate_chapter_diagrams(db,project["id"])
            visual_requests=sync_visual_requests(db,project["id"])
            pending_visuals=[item for item in visual_requests if item.get("status")=="pending"]
            qa_summary=""
            if qa.get("status")=="completed":
                qa_summary=(
                    f"\\n\\n**Independent editorial review:** {qa.get('overall_readiness','Readiness not stated')}. "
                    f"Reviewer: {qa.get('reviewer','configured model')}. "
                    f"One-pass revisions applied to {len(qa.get('revised_chapters',[]))} chapter(s)."
                )
                gaps=qa.get("global_gaps",[])
                if gaps:
                    qa_summary+="\\n\\n**Priority gaps:**\\n"+ "\\n".join("- "+str(item) for item in gaps[:5])
            elif qa.get("status") in {"failed","unstructured"}:
                qa_summary="\\n\\nThe independent editorial review did not complete cleanly; the saved chapter drafts were retained."
            if pending_visuals:
                request_lines="\\n".join(
                    f"- **{item['title']}**\\n  {item.get('notes','')}"
                    for item in pending_visuals[:8]
                )
                assistant_reply(
                    f"Drafting saved **{len(completed)} chapter(s)**. I generated **{len(diagrams)} instructional flow diagram(s)** "
                    f"and identified **{len(pending_visuals)} outstanding screenshot request(s)**. "
                    "These are real visual placements, not fabricated website screenshots."
                    + qa_summary + "\\n\\n" + request_lines
                    + "\\n\\nFor a website screenshot, open the exact page, hide personal information, capture the relevant screen, "
                    "then attach it here with a short description. I'll associate it with the matching request and place it in the book."
                )
            else:
                assistant_reply(
                    f"Drafting saved **{len(completed)} chapter(s)**. Generated **{len(diagrams)} instructional flow diagram(s)**. "
                    "No outstanding screenshot requests remain."
                    + qa_summary
                    + "\\n\\nReview the saved source citations and unresolved gaps, then say **'Export PDF'** when ready."
                )
        except Exception as exc: assistant_reply(f"Drafting stopped: {exc}. Any completed chapter checkpoints remain saved.")
        return

    if project and any(x in low for x in ["export pdf","download pdf","make pdf","compile the ebook","export the ebook"]):
        try:
            chapters=db.rows("SELECT id,number,title,body,status FROM chapters WHERE project_id=? ORDER BY number",(project["id"],))
            if not chapters or not any((c.get("body") or "").strip() for c in chapters):
                assistant_reply("The book doesn't have drafted chapter content yet. Ask me to **Draft the ebook** first.")
                return
            generate_chapter_diagrams(db,project["id"])
            sync_visual_requests(db,project["id"])
            structural=verify(db,project["id"])
            analysis=analyze(db,project["id"])
            db.save_checkpoint(project["id"],"pre_export_quality_check",
                "Structural citation checks and finding-conflict triage were run before PDF export.",
                {"structural":structural,"analysis":{"finding_count":analysis.get("finding_count"),
                 "review_flags":analysis.get("review_flags",[])}})
            paths=publish(db,project["id"],["pdf"])
            st.session_state.yobrix_exports=paths
            warnings=list(structural.get("issues",[]))
            conflict_flags=analysis.get("review_flags",[])
            summary=("Structural checks passed." if not warnings else
                     "Structural checks flagged "+str(len(warnings))+" issue(s).")
            if conflict_flags:
                summary+=" The evidence analyzer also flagged "+str(len(conflict_flags))+" possible conflict(s) for manual review."
            warning_text="\\n\\n**Pre-export checks:**\\n"+ "\\n".join("- "+str(item) for item in warnings[:8]) if warnings else ""
            assistant_reply(
                "Your PDF has been compiled. Use the download link just below the conversation. "
                + summary + warning_text
                + "\\n\\nThis is an evidence-based learning draft, not a guarantee that every time-sensitive fact is current. "
                "Check the original linked sources and any remaining visual placeholders before sharing or publishing."
            )
        except Exception as exc: assistant_reply(f"I couldn't compile the PDF: {exc}")
        return

    if project and any(phrase in low for phrase in ["how do i attach", "how do i upload", "where do i upload", "where is the plus", "how to add a screenshot"]):
        assistant_reply("Use the **＋** control inside the chat composer to attach a PNG, JPG or WEBP screenshot, or a PDF/DOCX/TXT/Markdown manuscript. Hide passwords, personal IDs and private account details before uploading.")
        return

    if project:
        try:
            if provider!="none" and any(c.get("api_key") for c in provider_configs.values()):
                context={
                    "project":{k:project.get(k) for k in ("name","topic","audience","purpose","status")},
                    "status":db.status(project["id"]),
                    "latest_jobs":[{k:j.get(k) for k in ("kind","status","error","result_json")} for j in db.list_jobs(project["id"],3)],
                    "chapters":db.rows("SELECT number,title,objective,status,substr(body,1,5000) body FROM chapters WHERE project_id=? ORDER BY number",(project["id"],)),
                    "sources":db.rows("SELECT id,title,url,source_type,status,published_at,accessed_at,summary,substr(excerpt,1,1400) excerpt,error FROM sources WHERE project_id=? ORDER BY id DESC LIMIT 35",(project["id"],)),
                    "findings":db.rows("SELECT id,source_id,claim,detail,source_url,confidence,evidence FROM findings WHERE project_id=? ORDER BY id DESC LIMIT 100",(project["id"],)),
                    "pending_tasks":db.rows("SELECT id,title,notes,status FROM tasks WHERE project_id=? AND status='pending' ORDER BY id",(project["id"],)),
                    "visuals":db.rows("SELECT id,filename,caption,source_url FROM visual_evidence WHERE project_id=? ORDER BY id DESC LIMIT 25",(project["id"],)),
                    "latest_checkpoints":db.rows("SELECT stage,message,data_json,created_at FROM checkpoints WHERE project_id=? ORDER BY id DESC LIMIT 15",(project["id"],))
                }
                prompt=("You are YOBRIX AI: the user's collaborative research partner, nonfiction author, teacher, "
                    "instructional designer, visual-planning assistant and developmental editor. You are not a generic chatbot. "
                    "Understand rough natural-language requests, partial ideas, existing manuscripts and corrections. "
                    "When the user says they have started writing, inspect the supplied chapter drafts and saved research "
                    "before replying: identify what is already covered, what is missing, which claims lack evidence, what "
                    "should be moved or rewritten, and what visual would make a step understandable. Do not ask them to repeat "
                    "information already present in project context. "
                    "Design a real learning journey for the stated learner: prerequisites, concepts, tools/materials where "
                    "relevant, staged instructions, why each step matters, worked examples, practice, expected results, "
                    "troubleshooting, safety/limitations, checklists, recap and further learning. Adapt the structure to the "
                    "subject: a practical registration guide is not structured like a swimming course or a television-building guide. "
                    "For current procedures, search and extract from official primary sources, reputable independent sites, "
                    "documentation, reports and accessible public YouTube transcripts. Use the saved source records as the "
                    "only proof of what was actually researched. Link to useful source pages by their exact saved URLs; "
                    "identify source type and dates. Recommend further sites only as recommendations, never as sources already checked. "
                    "Separate sourced facts, dated guidance, examples, interpretations and unresolved gaps. Never invent "
                    "screenshots, page layouts, arrows, source URLs, citations, current fees or interface steps. "
                    "When a real interface screenshot is needed, describe the exact website, page, screen and visible control "
                    "the user should capture; tell them to hide private details. Use [VISUAL: exact website, page, screen and control to capture] "
                    "markers in draft content. When a user uploads an image, use any saved vision-analysis checkpoint and "
                    "connect the screenshot to the relevant chapter/request. For diagrams, describe the elements and flow clearly. "
                    "When reviewing a partial book, be specific and constructive: quote chapter titles or section names, "
                    "give exact additions and explain why they improve learning. Do not praise completeness without checking. "
                    "Do not claim an action, search, extraction, screenshot or export happened unless the application recorded it. "
                    "Ask only one essential question; otherwise make sensible assumptions and say what they are. Speak naturally, "
                    "warmly and collaboratively, but keep factual work rigorous. "
                    "Project context (saved evidence, drafts, sources, visual requests and checkpoints): "
                    + json.dumps(context,ensure_ascii=False,default=str) + "\\nUSER MESSAGE: " + text)
                prompt += (
                    "\n\nRESPONSE CONTRACT: Return one valid JSON object only, with keys 'reply' (natural, conversational text) "
                    "and 'actions' (an array). Do not wrap the JSON in Markdown fences. "
                    "If the user explicitly asks to add, rewrite, expand, correct or reorganise existing book content, "
                    "propose a revise_chapter action containing chapter_number and the COMPLETE revised chapter body. "
                    "If the user explicitly asks for a new chapter, propose add_chapter with title, objective and complete body. "
                    "If a missing factual detail needs fresh evidence, propose research_followup with one precise query. "
                    "If a real interface image is needed, propose request_visual with the exact site, page and visible screen to capture. "
                    "Allowed action types: revise_chapter, add_chapter, research_followup, request_visual. "
                    "Use only existing chapter numbers and processed source IDs in citations. Preserve all valid citations. "
                    "When the user supplies new information that has not been independently sourced, label that passage USER-PROVIDED; do not present it as independently verified. "
                    "Never invent a citation or claim a screenshot/research action occurred. "
                    "Do not make changes for ordinary questions or review-only requests; use an empty actions array. "
                    "If the user's instruction is ambiguous, ask one concise question in reply and use no action. "
                    "The application validates citations, backs up chapter text before edits, and records all applied actions."
                )
                raw_answer,_,_=complete_with_fallback(provider_configs,provider,prompt,
                    model_overrides=model_overrides,allow_fallback=allow_fallback)
                answer,actions=parse_agent_response(raw_answer)
                outcomes=apply_agent_actions(db,project,actions) if actions else []
                if outcomes:
                    answer += "\\n\\n**Project updates:**\\n" + "\\n".join("- "+item for item in outcomes)
                answer=capture_chat_visual_requests(db,project["id"],answer)
                assistant_reply(answer)
            else:
                configured=[name for name,cfg in provider_configs.items() if str(cfg.get("api_key","")).strip()]
                if provider=="none":
                    assistant_reply("I can manage saved project actions, but conversational AI is switched off. Open **Private Settings**, choose your connected provider (for example OpenRouter), and send your message again.")
                elif not configured:
                    assistant_reply("Your selected AI provider has no saved API key yet. Open **Private Settings**, add its key, test the connection, then send your message again. Never paste the key into this chat.")
                else:
                    assistant_reply("I couldn't start an AI conversation because the selected provider isn't configured correctly. Check its saved key and model in **Private Settings**, then test that provider's connection.")
        except Exception as exc:
            assistant_reply(f"I couldn't reach the configured AI provider just now: {exc}. Your project data remains saved.")
    else:
        assistant_reply("Hi, I'm Yobrix. Describe the ebook or learning outcome you want in your own words. I can work from a full brief, a partial draft or screenshots.")

st.markdown("""
<style>
/* Mobile-first conversation readability */
[data-testid="stChatMessage"]{
  border:1px solid rgba(130,170,235,.17)!important;
  border-radius:17px!important;
  padding:14px 15px!important;
  margin:10px 0 13px!important;
  background:linear-gradient(145deg,rgba(22,34,61,.88),rgba(12,19,39,.9))!important;
  box-shadow:0 8px 24px rgba(0,0,0,.16),inset 0 1px 0 rgba(255,255,255,.035)!important;
}
[data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-user"]){
  background:linear-gradient(145deg,rgba(20,43,65,.94),rgba(14,27,49,.94))!important;
  border-color:rgba(67,191,220,.22)!important;
}
[data-testid="stChatMessage"] [data-testid="stMarkdownContainer"]{
  font-size:15px!important;line-height:1.72!important;color:#e3ebfa!important;
}
[data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] p{margin-bottom:.75rem!important}
[data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] ul,
[data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] ol{padding-left:1.35rem!important}
[data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] h1{font-size:1.45rem!important}
[data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] h2{font-size:1.22rem!important}
[data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] h3{font-size:1.08rem!important}
[data-testid="stChatInput"]{border-radius:18px!important}
[data-testid="stChatInput"] [data-testid="stChatInputTextArea"]{font-size:15px!important;line-height:1.5!important}
@media(max-width:700px){
 [data-testid="stChatMessage"]{padding:12px!important;margin:8px 0 10px!important}
 [data-testid="stChatMessage"] [data-testid="stMarkdownContainer"]{font-size:14px!important;line-height:1.65!important}
}

/* Chat composer attachment control and more legible editorial message rhythm */
[data-testid="stChatInput"] [data-testid="stChatInputSubmitButton"]{
  background:linear-gradient(135deg,#1bbbd5,#8062ee)!important;
  border:1px solid rgba(125,220,255,.55)!important;border-radius:13px!important;
}
[data-testid="stChatInput"] [data-testid="stChatInputTextArea"]{
  min-height:54px!important;padding-top:13px!important;
}
[data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] h1,
[data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] h2,
[data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] h3{
  color:#8feaff!important;letter-spacing:-.02em;margin-top:1.1em;
}
[data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] code{
  color:#9ce8ff;background:rgba(71,130,180,.17);padding:2px 5px;border-radius:5px;
}
[data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] blockquote{
  border-left:3px solid #4bd5e9;padding-left:13px;color:#c7d8ed;
}

/* YOBRIX premium conversation workspace */
.yb-hero{position:relative;overflow:hidden;padding:25px 28px;margin:4px 0 20px;
border:1px solid rgba(126,190,255,.22);border-radius:26px;
background:linear-gradient(115deg,rgba(9,25,48,.94),rgba(24,24,54,.91) 58%,rgba(35,20,62,.9));
box-shadow:0 22px 60px rgba(0,0,0,.30),inset 0 1px 0 rgba(255,255,255,.09)}
.yb-hero:after{content:"";position:absolute;width:240px;height:240px;right:-75px;top:-125px;
border-radius:50%;background:rgba(45,190,255,.13);filter:blur(28px);pointer-events:none}
.yb-eyebrow{font-size:10px;letter-spacing:3px;color:#75eaff;font-weight:800}
.yb-hero h1{font-size:clamp(1.65rem,3vw,2.35rem);margin:.45rem 0 .4rem;line-height:1.12}
.yb-muted{color:#aabbd5;font-size:.94rem;max-width:690px;line-height:1.6}
.yb-section-label{font-size:.72rem;letter-spacing:1.8px;text-transform:uppercase;color:#82dff4;font-weight:800;margin:18px 0 8px}
.yb-project-strip{padding:13px 17px;border:1px solid rgba(130,178,235,.19);border-radius:17px;
background:linear-gradient(110deg,rgba(16,34,59,.83),rgba(24,22,48,.78));margin:12px 0 18px}
[data-testid="stChatMessage"]{padding:17px 19px;margin:13px auto;max-width:900px;
border:1px solid rgba(145,180,230,.16);border-radius:21px;
background:linear-gradient(145deg,rgba(20,34,59,.82),rgba(17,19,42,.78));
box-shadow:0 12px 34px rgba(0,0,0,.17),inset 0 1px 0 rgba(255,255,255,.045);
backdrop-filter:blur(18px)}
[data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-user"]){
background:linear-gradient(135deg,rgba(14,54,75,.82),rgba(20,34,59,.84));
border-color:rgba(58,205,226,.24);margin-left:9%;border-bottom-right-radius:8px}
[data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-assistant"]){
margin-right:5%;border-bottom-left-radius:8px}
[data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] p{line-height:1.72;font-size:.97rem;color:#e4ecfa}
[data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] li{line-height:1.65;margin:.25rem 0}
[data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] strong{color:#fff}
[data-testid="stChatInput"]{max-width:940px;margin:16px auto 0;border:1px solid rgba(77,205,244,.34);
border-radius:21px;background:rgba(8,16,34,.94);
box-shadow:0 14px 42px rgba(0,0,0,.32),0 0 0 4px rgba(56,189,248,.035)}
[data-testid="stChatInput"] textarea{font-size:1rem;line-height:1.5}
[data-testid="stChatInput"] button{border-radius:14px}
[data-testid="stFileUploader"]{border-radius:18px}
div[data-testid="stSelectbox"] [data-baseweb="select"]>div{min-height:46px}
@media(max-width:700px){
 .yb-hero{padding:20px 18px;border-radius:21px}
 [data-testid="stChatMessage"]{padding:13px 13px;margin:10px 0;max-width:100%}
 [data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-user"]){margin-left:4%}
 [data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-assistant"]){margin-right:2%}
 [data-testid="stChatInput"]{margin-top:12px}
}
</style>
""",unsafe_allow_html=True)

st.markdown('<div class="yb-hero"><div class="yb-eyebrow">YOBRIX AI  ·  PRIVATE RESEARCH STUDIO</div><h1>Let’s build something exceptional.</h1><div class="yb-muted">Your research partner for discovering reliable sources, organising evidence and producing carefully crafted ebooks. Just explain what you want in your own words.</div></div>',unsafe_allow_html=True)

# Project switcher: every ebook has its own isolated research and conversation workspace.
st.markdown('<div class="yb-section-label">WORKSPACE · YOUR EBOOK PROJECTS</div>',unsafe_allow_html=True)
switch_cols=st.columns([5,1.35],gap="small")
if all_projects:
    project_by_id={p["id"]:p for p in all_projects}
    project_ids=list(project_by_id)
    # Widget values may only be changed before their widget is instantiated.
    # Project create/delete actions queue a pending selection for this point.
    if "yobrix_pending_project_selector" in st.session_state:
        st.session_state.yobrix_project_selector=st.session_state.pop("yobrix_pending_project_selector")
    active=st.session_state.get("yobrix_active_project")
    if st.session_state.get("yobrix_project_selector") not in project_by_id:
        st.session_state.yobrix_project_selector=active if active in project_by_id else project_ids[0]
    with switch_cols[0]:
        selected_pid=st.selectbox("Choose an ebook project",project_ids,
            format_func=lambda pid: f"{project_by_id[pid]['name']}  ·  {project_by_id[pid]['status']}",
            label_visibility="collapsed",key="yobrix_project_selector")
    if selected_pid != st.session_state.get("yobrix_active_project"):
        st.session_state.yobrix_active_project=selected_pid
        st.session_state.yobrix_wizard=None
        st.rerun()
else:
    with switch_cols[0]:
        st.info("No ebook projects yet. Create your first project to begin.")

with switch_cols[1]:
    if st.button("＋ New project",use_container_width=True,key="yobrix_new_project_button"):
        st.session_state.yobrix_show_new_project=True

# Project management: edit metadata or deliberately remove one isolated project.
if all_projects:
    with st.expander("⚙️ Project management · edit or delete", expanded=False):
        manage_ids=[p["id"] for p in all_projects]
        manage_by_id={p["id"]:p for p in all_projects}
        if st.session_state.get("yobrix_manage_project") not in manage_ids:
            st.session_state.yobrix_manage_project=manage_ids[0]
        manage_pid=st.selectbox("Select a project to manage",manage_ids,
            format_func=lambda pid: manage_by_id[pid]["name"],
            key="yobrix_manage_project")
        managed=manage_by_id[manage_pid]
        with st.form(f"yobrix_edit_project_{manage_pid}"):
            edit_name=st.text_input("Project title",value=managed.get("name",""))
            edit_topic=st.text_input("Research topic",value=managed.get("topic",""))
            edit_audience=st.text_input("Intended readers",value=managed.get("audience",""))
            edit_purpose=st.text_area("Project brief",value=managed.get("purpose",""),height=100)
            save_edit=st.form_submit_button("Save project changes",use_container_width=True)
        if save_edit:
            if not edit_name.strip() or not edit_topic.strip():
                st.error("Project title and research topic cannot be empty.")
            else:
                db.update_project(manage_pid,edit_name.strip(),edit_topic.strip(),
                    edit_audience.strip(),edit_purpose.strip())
                st.success("Project details updated.")
                st.rerun()
        st.divider()
        st.markdown("**Delete a project**")
        st.caption("Deletion permanently removes this project's research, sources, evidence, chapters, files metadata, activity and chat. Other projects are not affected.")
        confirm_delete=st.checkbox(
            f"I understand that I am permanently deleting “{managed['name']}”.",
            key=f"yobrix_confirm_delete_{manage_pid}")
        latest_managed=db.list_jobs(manage_pid,1)
        running_managed=bool(latest_managed and latest_managed[0]["status"] in {"queued","running"})
        if running_managed:
            st.warning("This project has a queued or running research job. Wait for it to finish before deleting.")
        if st.button("Delete selected project permanently",type="secondary",
                     disabled=not confirm_delete or running_managed,
                     key=f"yobrix_delete_project_{manage_pid}",use_container_width=True):
            db.delete_project(manage_pid)
            remaining=db.list_projects()
            next_pid=remaining[0]["id"] if remaining else None
            st.session_state.yobrix_active_project=next_pid
            st.session_state.yobrix_pending_project_selector=next_pid
            st.session_state.yobrix_messages=[]
            st.session_state.yobrix_loaded_project=None
            st.session_state.yobrix_wizard=None
            st.session_state.yobrix_exports=[]
            st.success("Project deleted. Your other projects remain untouched.")
            st.rerun()

if st.session_state.get("yobrix_show_new_project",False):
    with st.container(border=True):
        st.markdown("**＋ Create a separate ebook project**")
        st.caption("Each project keeps its own brief, research, sources, chapters, files, activity and chat history.")
        with st.form("yobrix_create_project_form",clear_on_submit=False):
            new_title=st.text_input("Ebook title",placeholder="e.g. Practical Guide to Small Business Accounting")
            new_topic=st.text_input("Research topic",placeholder="What should this ebook investigate?")
            new_audience=st.text_input("Intended readers",placeholder="e.g. Kenyan beginners, students, professionals")
            new_purpose=st.text_area("Project brief and desired outcome",placeholder="Describe the scope, country, important questions, depth and what readers should learn.",height=115)
            create_cols=st.columns(2)
            submitted=create_cols[0].form_submit_button("Create project and begin",use_container_width=True)
            cancelled=create_cols[1].form_submit_button("Cancel",use_container_width=True)
        if cancelled:
            st.session_state.yobrix_show_new_project=False
            st.rerun()
        if submitted:
            if not new_title.strip() or not new_topic.strip():
                st.error("Add an ebook title and research topic before creating the project.")
            else:
                pid=db.create_project(new_title.strip(),new_topic.strip(),
                    new_audience.strip() or "General readers",
                    new_purpose.strip() or "Create a clear, well-researched nonfiction ebook.")
                st.session_state.yobrix_active_project=pid
                st.session_state.yobrix_pending_project_selector=pid
                st.session_state.yobrix_wizard=None
                st.session_state.yobrix_messages=[]
                st.session_state.yobrix_loaded_project=None
                st.session_state.yobrix_exports=[]
                st.session_state.yobrix_show_new_project=False
                chat_save("assistant",
                    f"Welcome to **{new_title.strip()}**. This is a separate project workspace. "
                    "Its research, sources, chapters, files and conversation will remain separate from your other ebooks.")
                try:
                    project=db.project(pid)
                    job=queue_project_research(project)
                    chat_save("assistant",f"I've saved your brief and queued its first research run (job #{job}). Your other projects have not been changed.")
                except Exception as exc:
                    chat_save("assistant",f"The project is saved, but I couldn't queue its first research run: {exc}")
                st.rerun()

project=current_project()
if project:
    status=db.status(project["id"])
    jobs=db.list_jobs(project["id"],1)
    latest=jobs[0] if jobs else None
    state=latest["status"] if latest else "not started"
    st.markdown(f'<div class="yb-project-strip"><div style="font-size:11px;letter-spacing:1.5px;color:#7ddff3;font-weight:800">ACTIVE EBOOK PROJECT</div><div style="font-size:1.06rem;font-weight:700;color:#f3f7ff;margin:4px 0">{project["name"]}</div><div style="font-size:.84rem;color:#a9bad3">{status["sources_count"]} sources&nbsp;&nbsp;·&nbsp;&nbsp;{status["findings_count"]} evidence notes&nbsp;&nbsp;·&nbsp;&nbsp;Research: {state}</div></div>',unsafe_allow_html=True)
else:
    st.markdown('<div class="yb-project-strip"><span style="color:#a9bad3">No active project yet.</span> Create a new ebook project to begin.</div>',unsafe_allow_html=True)

active_pid=st.session_state.get("yobrix_active_project")
if st.session_state.get("yobrix_loaded_project") != active_pid:
    if active_pid:
        saved_chat=db.rows("SELECT role,content FROM chat_messages WHERE project_id=? ORDER BY id ASC",(active_pid,))
        st.session_state.yobrix_messages=[{"role":m["role"],"content":m["content"]} for m in saved_chat[-100:]]
    else:
        st.session_state.yobrix_messages=[]
    st.session_state.yobrix_loaded_project=active_pid

if not st.session_state.yobrix_messages:
    st.session_state.yobrix_messages=[{"role":"assistant","content":"Hi, I'm **Yobrix**. 😎 Tell me the idea or outcome you want in your own words. You can send a complete brief, upload an existing manuscript, or add screenshots as we work."}]

for message in st.session_state.yobrix_messages:
    is_yobrix=message["role"]=="assistant"
    left,right=st.columns([1,1],gap="small")
    target=left if is_yobrix else right
    with target:
        with st.chat_message(message["role"], avatar="✨" if is_yobrix else "👤"):
            if is_yobrix:
                st.markdown('<div class="yb-speaker yb-ai-label"><span class="yb-avatar">✦</span><span>YOBRIX <i>INTELLIGENCE</i></span></div>',unsafe_allow_html=True)
            else:
                st.markdown('<div class="yb-speaker yb-user-label"><span>YOU</span><span class="yb-avatar">●</span></div>',unsafe_allow_html=True)
            st.markdown(message["content"])

# Live activity panel: real worker events and saved checkpoints, not simulated typing.
project_for_activity=current_project()
if project_for_activity:
    @st.fragment(run_every=4)
    def render_live_activity():
        pid=project_for_activity["id"]
        jobs=db.list_jobs(pid,3)
        latest=jobs[0] if jobs else None
        logs=db.rows("SELECT message,level,created_at FROM logs WHERE project_id=? ORDER BY id DESC LIMIT 40",(pid,))
        checkpoints=db.rows("SELECT stage,message,data_json,created_at FROM checkpoints WHERE project_id=? ORDER BY id DESC LIMIT 12",(pid,))
        active_job=latest and latest["status"] in {"queued","running"}
        with st.container(border=True):
            top=st.columns([3,1])
            top[0].markdown("**⚡ YOBRIX WORK ACTIVITY**")
            top[1].caption("LIVE · 4s refresh")
            if latest:
                state=latest["status"].upper()
                top[0].caption(f"Research job #{latest['id']} · {state}")
                if latest["status"]=="running":
                    st.info("The background worker is active. Follow the timestamped events below for actual completed steps; no estimated percentage is shown.")
                elif latest["status"]=="queued":
                    st.info("Research is queued and waiting for the background worker.")
                elif latest["status"]=="completed":
                    try: result=json.loads(latest.get("result_json") or "{}")
                    except Exception: result={}
                    collab=result.get("model_collaboration",{}) or {}
                    outline=result.get("outline",{}) or {}
                    roles=", ".join(collab.get("completed_roles",[])) or collab.get("status","not run")
                    st.success(
                        f"Research completed · {result.get('processed',0)} sources processed · "
                        f"{result.get('failed',0)} failed · model review: {roles} · "
                        f"outline: {outline.get('chapter_count',0)} chapters"
                    )
                elif latest["status"]=="failed":
                    st.error("Research job failed: "+str(latest.get("error") or "No error detail saved"))
            else:
                st.caption("No research job has been started for this project yet.")
            events=[]
            for item in logs:
                events.append(("log",item.get("created_at",""),item.get("message",""),item.get("level","info")))
            for item in checkpoints:
                events.append(("checkpoint",item.get("created_at",""),item.get("message",""),"info"))
            events.sort(key=lambda x:x[1])
            timeline_key=f"yobrix_timeline_open_{pid}"
            if timeline_key not in st.session_state:
                st.session_state[timeline_key]=bool(active_job)
            toggle_cols=st.columns([3,1])
            if toggle_cols[0].button(
                ("⌃ Hide timeline" if st.session_state[timeline_key] else "⌄ Show timeline"),
                key=f"yobrix_timeline_toggle_{pid}",use_container_width=True):
                st.session_state[timeline_key]=not st.session_state[timeline_key]
                st.rerun()
            if events:
                timeline_text="\n".join(
                    f"{when} · {kind.upper()} · {message}"
                    for kind,when,message,level in events[-40:])
                toggle_cols[1].caption("Copy-ready log")
                if st.session_state[timeline_key]:
                    st.caption("Use the copy icon on the activity log below to copy the visible timeline.")
                    for kind,when,message,level in events[-40:]:
                        icon="↳" if kind=="log" else "◇"
                        tone={"error":"#ff8585","warning":"#f4c56a"}.get(level,"#a9c7dd")
                        st.markdown(
                            f'<div style="display:flex;gap:10px;padding:9px 10px;margin:5px 0;'
                            f'border-left:2px solid {tone};background:rgba(16,27,48,.55);'
                            f'border-radius:0 10px 10px 0">'
                            f'<span style="color:{tone};font-weight:800">{icon}</span>'
                            f'<div><div style="font-size:10px;color:#8498b7;letter-spacing:.7px">{when} · {kind.upper()}</div>'
                            f'<div style="font-size:13px;line-height:1.55;color:#e0eafa">{message}</div></div></div>',
                            unsafe_allow_html=True)
                    st.code(timeline_text,language=None)
            elif st.session_state[timeline_key]:
                st.caption("No activity events have been recorded yet.")
            specialist = [item for item in checkpoints
                          if str(item.get("stage","")).startswith("model_collaboration_")
                          and item.get("stage") not in {"model_collaboration_started","model_collaboration_result"}]
            source_records=db.rows(
                "SELECT id,title,url,source_type,status,published_at,accessed_at,error FROM sources "
                "WHERE project_id=? ORDER BY id DESC LIMIT 60",(pid,))
            if source_records:
                with st.expander(f"🔎 Research library · {len(source_records)} latest source records", expanded=False):
                    for source in reversed(source_records):
                        label=source.get("title") or source.get("url") or "Untitled source"
                        st.markdown(
                            f"**[S{source['id']}] {label}** · {source.get('source_type','source')} · "
                            f"{source.get('status','unknown')}"
                        )
                        if source.get("url","").startswith(("http://","https://")):
                            st.markdown(source["url"])
                        if source.get("published_at"):
                            st.caption("Published: "+str(source["published_at"])+" · Accessed: "+str(source.get("accessed_at","")))
                        if source.get("error"):
                            st.caption("Extraction note: "+str(source["error"])[:350])
            pending_tasks=db.rows(
                "SELECT id,title,notes,status FROM tasks WHERE project_id=? AND status='pending' ORDER BY id",(pid,))
            visual_tasks=[item for item in pending_tasks if item.get("title","").startswith("Visual needed:")]
            if visual_tasks:
                with st.expander(f"📸 Visuals requested · {len(visual_tasks)} pending", expanded=True):
                    for item in visual_tasks:
                        st.markdown("**"+item["title"]+"**")
                        st.caption(item.get("notes",""))
            qa_checkpoints=[item for item in checkpoints if item.get("stage")=="book_quality_result"]
            if qa_checkpoints:
                with st.expander("📝 Whole-book editorial review", expanded=False):
                    try:
                        qa_data=json.loads(qa_checkpoints[0].get("data_json") or "{}")
                    except Exception:
                        qa_data={}
                    st.markdown("**Readiness:** "+str(qa_data.get("overall_readiness","Not stated")))
                    st.caption("Reviewer: "+str(qa_data.get("reviewer","Not recorded")))
                    for gap in qa_data.get("global_gaps",[])[:12]:
                        st.markdown("- "+str(gap))
                    for issue in qa_data.get("citation_problems",[])[:12]:
                        st.warning(str(issue))
                    for revision in qa_data.get("revised_chapters",[]):
                        st.caption(f"Chapter {revision.get('chapter_number')} revised once · {revision.get('provider')} · {revision.get('model')}")
            if specialist:
                with st.expander("🧠 Specialist model findings", expanded=False):
                    for item in reversed(specialist):
                        st.markdown("**" + str(item.get("message","Model task")) + "**")
                        try:
                            payload=json.loads(item.get("data_json") or "{}")
                        except Exception:
                            payload={}
                        output=str(payload.get("output","")).strip()
                        if output:
                            st.markdown(output)
                        else:
                            st.caption("No model output was saved for this task.")
            if active_job:
                st.caption("This panel updates while the worker runs. You can continue chatting while it works.")
    render_live_activity()

for path in st.session_state.yobrix_exports:
    file=Path(path)
    if file.is_file():
        st.download_button("⬇ Download finished PDF",file.read_bytes(),file_name=file.name,
                           mime="application/pdf",key="download_"+file.name)

chat_value=st.chat_input("Message Yobrix…",accept_file="multiple",
    file_type=["png","jpg","jpeg","webp","pdf","docx","txt","md"])
if chat_value:
    prompt=(chat_value.text or "").strip()
    attached=list(chat_value.files or [])
    had_project=current_project() is not None
    if prompt and had_project:
        chat_save("user",prompt)
    # If a combined first message creates a project, create it before filing its uploads.
    if prompt and attached and not had_project:
        handle_chat(prompt)
    if attached:
        upload_result=save_chat_uploads(attached,prompt or "User-provided screenshot or manuscript")
        assistant_reply(upload_result)
    if prompt and (had_project or not attached):
        handle_chat(prompt)
    elif attached and not prompt:
        assistant_reply("I've attached those files to the active project. Tell me what you want me to inspect, compare or add to the ebook.")
    st.rerun()
