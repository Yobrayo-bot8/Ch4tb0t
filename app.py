"""Private single-user Streamlit interface for the research/e-book engine."""
from __future__ import annotations
import os, json
from pathlib import Path
import streamlit as st
from database import ResearchDB
from researcher import research_project
from writer import create_outline, draft_chapters
from analyzer import analyze
from verifier import verify
from publisher import publish
from research_plan import build_plan, completeness_report
from ai_providers import AIUnavailable

st.set_page_config(page_title="Research-first E-book Studio", page_icon="📚", layout="wide")
st.title("📚 Research-first E-book Studio")
st.caption("Private single-user workspace · Evidence first, writing second")
db_path=os.getenv("RESEARCH_DB_PATH","data/research_memory.sqlite3")
db=ResearchDB(db_path); db.init()

with st.sidebar:
    st.subheader("AI provider")
    provider=st.selectbox("Provider",["None (manual/basic)","OpenAI","Gemini"])
    api_key=st.text_input("API key (session only)",type="password",help="Not saved in the project database. For deployment, environment secrets are preferable.")
    model=st.text_input("Model override (optional)",placeholder="Use provider default")
    st.caption("API usage may cost money. Free quotas and model availability depend on the provider and account.")
    st.divider()
    st.caption(f"Research database: {db_path}")
    st.warning("On ephemeral hosting, this database may be lost after a restart. Configure durable private storage before relying on it.")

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
            pid=db.create_project(name.strip(),topic.strip(),audience.strip(),purpose.strip())
            st.session_state["pid"]=pid
            st.success(f"Created project #{pid}.")
            try:
                plan=build_plan(topic,audience,purpose,
                    provider.lower() if provider!="None (manual/basic)" else None,
                    api_key or None,model or None)
                db.save_checkpoint(pid,"research_plan","Initial research plan created",plan)
                st.json(plan)
            except Exception as e: st.error(f"Project created, but plan generation failed: {e}")

if projects:
    labels={f"#{p['id']} · {p['name']}":p["id"] for p in projects}
    selected=st.selectbox("Active project",list(labels),index=0)
    pid=labels[selected]; st.session_state["pid"]=pid
else:
    pid=None

if pid:
    project=db.project(pid)
    with tab_work:
        st.subheader(project["name"])
        st.write(project["topic"])
        cp=db.row("SELECT data_json FROM checkpoints WHERE project_id=? AND stage='research_plan' ORDER BY id DESC LIMIT 1",(pid,))
        plan=json.loads(cp["data_json"]) if cp else build_plan(project["topic"],project["audience"],project["purpose"])
        st.markdown("**Research plan**")
        st.json(plan)
        st.markdown("**Research sources**")
        urls_text=st.text_area("Add known public URLs (one per line)",height=100)
        limit=st.slider("Discovery results per query",5,40,15,5)
        if st.button("Run / continue source research",type="primary"):
            with st.spinner("Discovering and extracting public sources. This can take time; keep this page open for this run."):
                try:
                    urls=[u.strip() for u in urls_text.splitlines() if u.strip()]
                    result=research_project(db,pid,project["topic"],urls or None,limit=limit)
                    st.success(f"Run finished: {result}")
                except Exception as e: st.error(f"Research run stopped: {e}")
        st.info("Current baseline research runs synchronously. Saved source records/checkpoints remain, but a true background worker and automatic retry queue are still future implementation work.")
        status=db.status(pid)
        c1,c2,c3=st.columns(3); c1.metric("Sources",status["sources_count"]); c2.metric("Findings",status["findings_count"]); c3.metric("Checkpoints",status["checkpoints_count"])
        st.dataframe(db.rows("SELECT id,title,url,status,error FROM sources WHERE project_id=? ORDER BY id DESC",(pid,)),use_container_width=True)
        if st.button("Create / refresh chapter outline"): 
            create_outline(db,pid); st.success("Outline saved.")
        chapters=db.rows("SELECT number,title,objective,status FROM chapters WHERE project_id=? ORDER BY number",(pid,))
        if chapters: st.dataframe(chapters,use_container_width=True)
        if st.button("Draft working chapters"):
            st.warning("This uses the current evidence-template writer, not full AI book drafting. Do not treat the output as publication-ready.")
            try: st.write(f"Drafted {draft_chapters(db,pid)} chapters.")
            except Exception as e: st.error(str(e))

    with tab_review:
        findings=db.rows("SELECT f.id,f.claim,f.detail,f.confidence,s.title source_title,s.url FROM findings f LEFT JOIN sources s ON s.id=f.source_id WHERE f.project_id=? ORDER BY f.id DESC",(pid,))
        report=analyze(db,pid)
        st.metric("Extracted findings",len(findings))
        st.subheader("Evidence findings"); st.dataframe(findings,use_container_width=True)
        st.subheader("Potential review flags"); st.json(report["review_flags"])
        st.subheader("Research coverage")
        st.json(completeness_report(plan,findings,report["source_count"]))
        st.caption("Coverage matching is a heuristic. Human and AI claim-level review still needs implementation and testing.")
        if provider!="None (manual/basic)" and api_key and st.button("AI critique of current evidence"):
            try:
                from ai_providers import complete
                compact=[{"id":f["id"],"claim":f["claim"],"detail":f["detail"],"source":f["url"]} for f in findings[:100]]
                prompt="Critically review this research evidence. Identify unsupported claims, missing topics, possible conflicts, stale facts and next research questions. Do not assert that sources were independently verified. Return structured headings.\n"+json.dumps({"plan":plan,"findings":compact},ensure_ascii=False)
                with st.spinner("Asking the selected model to critique evidence..."):
                    critique=complete(provider.lower(),api_key,prompt,model or None)
                st.markdown(critique)
                db.save_checkpoint(pid,"ai_evidence_critique","AI critique generated",{"provider":provider,"model":model,"critique":critique})
            except Exception as e: st.error(f"AI review failed: {e}")
        st.subheader("Verification")
        st.json(verify(db,pid))

    with tab_publish:
        st.warning("Do not publish until research gaps, conflicts, citations and current facts have been reviewed. The current writer is only a working-draft generator.")
        formats=st.multiselect("Formats",["pdf","docx","epub","md"],default=["pdf"])
        if st.button("Generate temporary export"):
            try:
                paths=publish(db,pid,formats)
                for path in paths:
                    p=Path(path)
                    st.download_button(f"Download {p.name}",p.read_bytes(),file_name=p.name)
                st.info("Exports are currently retained in the output folder until cleanup. Automatic deletion immediately after download is not implemented yet.")
            except Exception as e: st.error(f"Export failed: {e}")
else:
    st.info("Create a project to begin.")
