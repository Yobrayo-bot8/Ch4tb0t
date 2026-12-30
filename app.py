"""YOBRIX AI — private prompt-guided screenshot annotation studio."""
from __future__ import annotations

import hmac
import json
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path

import streamlit as st
from PIL import Image

from ai_providers import DEFAULT_TASK_ROUTES
from screenshot_studio import annotate_with_ai

st.set_page_config(page_title="YOBRIX AI · Screenshot Studio", page_icon="✦", layout="wide")

st.markdown("""
<style>
:root{--yb-gold:#d9c18e;--yb-line:rgba(210,190,150,.19);--yb-ink:#090d16}
.stApp{background:radial-gradient(ellipse at 8% 0%,rgba(25,90,112,.22),transparent 34%),radial-gradient(ellipse at 95% 8%,rgba(102,70,130,.2),transparent 32%),linear-gradient(145deg,#080b12,#111827 54%,#090d16)!important;color:#eef3fa}
[data-testid="stHeader"]{background:rgba(8,12,20,.5);backdrop-filter:blur(16px)}
[data-testid="stAppViewContainer"]>.main .block-container{max-width:1180px;padding-top:1.4rem;padding-bottom:4rem}
h1,h2,h3{letter-spacing:-.035em;color:#f5f1e9}
p,label,.stCaption{color:#b9c5d5}
.yb-hero{padding:27px 29px;margin:8px 0 22px;border:1px solid var(--yb-line);border-radius:25px;background:linear-gradient(115deg,rgba(17,29,43,.96),rgba(31,29,48,.92));box-shadow:0 20px 55px rgba(0,0,0,.25),inset 0 1px 0 rgba(255,255,255,.06)}
.yb-eyebrow{font-size:10px;letter-spacing:3px;color:var(--yb-gold);font-weight:800}
.yb-hero h1{font-size:clamp(1.7rem,3vw,2.4rem);margin:.45rem 0}
.yb-sub{color:#aab9ca;line-height:1.65;max-width:760px}
div[data-testid="stVerticalBlockBorderWrapper"],div[data-testid="stExpander"],div[data-testid="stFileUploader"]{border:1px solid var(--yb-line);border-radius:18px;background:linear-gradient(145deg,rgba(27,38,54,.62),rgba(14,20,32,.72));box-shadow:0 12px 34px rgba(0,0,0,.17)}
.stButton>button,.stDownloadButton>button{border:1px solid rgba(218,194,143,.38);border-radius:13px;background:linear-gradient(120deg,rgba(174,143,85,.28),rgba(69,104,124,.27));color:#f8f4ea;min-height:43px}
.stButton>button:hover,.stDownloadButton>button:hover{border-color:#d9c18e;color:white}
input,textarea,[data-baseweb="select"]>div{background:rgba(7,12,22,.8)!important;border-color:rgba(171,190,215,.2)!important;border-radius:12px!important;color:#f2f5f9!important}
[data-testid="stImage"] img{border-radius:13px;border:1px solid rgba(255,255,255,.1)}
/* Keep Streamlit upload controls neutral; the small remove-file control is not an upload error. */
[data-testid="stFileUploader"] button{background:rgba(120,140,165,.16)!important;color:#dce5f0!important;border:1px solid rgba(190,205,225,.22)!important}
[data-testid="stFileUploader"] [data-testid="stFileUploaderFile"]{background:rgba(35,48,65,.72)!important;border:1px solid rgba(190,205,225,.2)!important;border-radius:10px!important;color:#eef3fa!important}
[data-testid="stFileUploader"] [data-testid="stFileUploaderFile"] svg{color:#d9c18e!important;fill:currentColor!important}
.yb-step{font-size:10px;letter-spacing:2px;color:#d9c18e;font-weight:800;margin:8px 0}
.yb-foot{font-size:11px;color:#7e8da1;text-align:center;padding-top:25px}
@media(max-width:700px){[data-testid="stAppViewContainer"]>.main .block-container{padding:.8rem .65rem 2.5rem}.yb-hero{padding:20px 17px;border-radius:20px}}
</style>
""", unsafe_allow_html=True)

logo = Path(__file__).parent / "assets" / "file_000000002248920e959888ace77dedcf.png"
if logo.is_file():
    st.image(str(logo), width=205)

try:
    password = os.getenv("APP_PASSWORD") or st.secrets["APP_PASSWORD"]
except Exception:
    password = os.getenv("APP_PASSWORD", "")
if not password:
    st.error("Private access is locked. Configure APP_PASSWORD in the hosting environment.")
    st.stop()
if not st.session_state.get("authenticated", False):
    with st.form("yobrix_login"):
        supplied = st.text_input("Private workspace password", type="password")
        submitted = st.form_submit_button("Unlock YOBRIX AI", use_container_width=True)
    if submitted and hmac.compare_digest(supplied, password):
        st.session_state.authenticated = True
        st.rerun()
    elif submitted:
        st.error("Incorrect password.")
    st.stop()


def settings_path() -> Path:
    return Path(os.getenv("AI_CONFIG_PATH", str(Path.home() / ".config" / "ebook_studio" / "providers.json")))


def load_settings() -> dict:
    try:
        value = json.loads(settings_path().read_text(encoding="utf-8"))
        return value if isinstance(value, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def save_settings(value: dict) -> None:
    path = settings_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(path.parent, 0o700)
    except OSError:
        pass
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")
    try:
        os.chmod(temp, 0o600)
    except OSError:
        pass
    temp.replace(path)
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass


def history_path() -> Path:
    return Path(os.getenv("YOBRIX_DATA_DIR", "data/yobrix_annotation")) / "history.json"


def load_history() -> list[dict]:
    try:
        data = json.loads(history_path().read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except (OSError, json.JSONDecodeError):
        return []


def save_history(items: list[dict]) -> None:
    path = history_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(items[:30], ensure_ascii=False, indent=2), encoding="utf-8")
    temp.replace(path)


settings = load_settings()
provider_names = ["openrouter", "gemini", "openai", "aimlapi"]
configured = [name for name in provider_names if str((settings.get(name) or {}).get("api_key", "")).strip()]
default_provider = configured[0] if configured else "openrouter"

with st.sidebar:
    st.markdown("## ✦ YOBRIX AI")
    st.caption("Screenshot annotation engine")
    st.divider()
    st.markdown("### AI brain & model routing")
    st.caption("Connect the providers you already use. OpenRouter model IDs are tried in the order listed; Gemini/OpenAI/AIMLAPI can act as fallbacks when configured.")
    provider = st.selectbox("Preferred provider", provider_names, index=provider_names.index(default_provider))
    provider_cfg = settings.get(provider, {}) if isinstance(settings.get(provider, {}), dict) else {}
    key_value = st.text_input(f"{provider.upper()} API key", value=str(provider_cfg.get("api_key", "")), type="password")
    model_value = st.text_input("Provider model ID", value=str(provider_cfg.get("model", "")),
        placeholder="Use the exact model ID from your provider")
    default_route = "\n".join(DEFAULT_TASK_ROUTES.get("visual_analysis", []))
    saved_routes = settings.get("_task_routes", {}) if isinstance(settings.get("_task_routes", {}), dict) else {}
    route_value = st.text_area("Vision model order · one model ID per line",
        value=str(saved_routes.get("visual_analysis", default_route)), height=145,
        help="Use vision-capable models only. The first available model is tried first.")
    if st.button("Save AI configuration", use_container_width=True):
        updated = dict(settings)
        updated[provider] = {"api_key": key_value.strip(), "model": model_value.strip()}
        routes = dict(updated.get("_task_routes", {}))
        routes["visual_analysis"] = route_value.strip()
        updated["_task_routes"] = routes
        save_settings(updated)
        st.success("AI settings saved privately on this server.")
        st.rerun()
    st.caption("API keys are stored in a private server-side file with owner-only permissions. Provider usage may consume quota or incur charges.")
    st.divider()
    st.markdown("### Annotation principles")
    st.caption("Original screenshot retained · precise model-planned coordinates · lossless PNG output · no page reconstruction.")

st.markdown("""
<div class="yb-hero">
 <div class="yb-eyebrow">PRIVATE VISUAL WORKSPACE · YOBRIX AI</div>
 <h1>Screenshot Annotation Studio</h1>
 <div class="yb-sub">Upload one screenshot, describe exactly what to point at, circle, number or group, and let the visual AI prepare a clean instructional image. Your original screenshot is kept intact; annotations are added as a separate high-resolution overlay.</div>
</div>
""", unsafe_allow_html=True)

left, right = st.columns([1.05, .95], gap="large")
with left:
    st.markdown('<div class="yb-step">01 · SOURCE IMAGE</div>', unsafe_allow_html=True)
    uploaded = st.file_uploader("＋ Add screenshot", type=["png", "jpg", "jpeg", "webp"], accept_multiple_files=False,
        key="yobrix_source_image",
        help="Add one screenshot at a time. PNG, JPG and WEBP are supported.")
    if uploaded is not None:
        from io import BytesIO
        try:
            upload_bytes = uploaded.getvalue()
            if not upload_bytes:
                st.error("The browser selected a file, but no image data reached YOBRIX. Remove it and upload it again.")
            else:
                with Image.open(BytesIO(upload_bytes)) as check:
                    check.verify()
                with Image.open(BytesIO(upload_bytes)) as preview:
                    st.success("Screenshot received and validated.")
                    st.caption(f"Original · {preview.width:,} × {preview.height:,} pixels · {preview.format or 'image'} · {len(upload_bytes):,} bytes")
                    st.image(preview.copy(), caption="Original screenshot", use_container_width=True)
                st.warning("Before sending, hide passwords, PINs, identity numbers and other private details. The screenshot is sent to the selected AI provider for visual analysis.")
        except Exception as exc:
            st.error(f"Upload received, but YOBRIX could not read it as a supported image: {exc}")
    else:
        st.caption("No screenshot received yet. Choose a PNG, JPG or WEBP image above; its preview will appear here after upload.")

with right:
    st.markdown('<div class="yb-step">02 · YOUR INSTRUCTIONS</div>', unsafe_allow_html=True)
    instruction = st.text_area("Tell YOBRIX exactly what to annotate", height=250,
        placeholder=("Example:\n1. Draw a red arrow pointing to the New PIN Registration option and put a circled 1 beside it.\n2. Draw a hand-drawn red circle around the whole Employee's Profession section.\n3. Add a red arrow pointing to the Data privacy checkbox and label it 3.\n4. Keep all original text and layout unchanged."),
        help="Describe the exact target, mark style, order and numbering. Be explicit about what should be circled or grouped.")
    st.caption("You can request arrows, hand-drawn circles, circled or plain numbers, curly brackets, rectangles, highlights, underlines and freehand marks.")
    run = st.button("✦ Annotate screenshot", type="primary", use_container_width=True,
        disabled=not uploaded or not instruction.strip())

if run and uploaded and instruction.strip():
    raw = uploaded.getvalue()
    if len(raw) > 22 * 1024 * 1024:
        st.error("This screenshot is larger than 22 MB. Please use a smaller source image.")
    else:
        try:
            with Image.open(__import__("io").BytesIO(raw)) as check:
                check.verify()
            mime = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg", "webp": "image/webp"}[uploaded.name.rsplit(".", 1)[-1].lower()]
            with st.status("YOBRIX is inspecting the screenshot and planning the annotations…", expanded=True) as status:
                st.write("Reading the exact instruction and locating the requested controls.")
                st.write("Preparing annotation coordinates and mark styles with the configured vision model.")
                output, meta = annotate_with_ai(raw, mime, instruction, settings,
                    preferred_provider=provider, task_routes={"visual_analysis": route_value})
                st.write(f"Rendering {len(meta['actions'])} requested mark(s) over the original screenshot.")
                status.update(label="Annotation complete", state="complete", expanded=False)
            root = Path(os.getenv("YOBRIX_DATA_DIR", "data/yobrix_annotation"))
            input_dir, output_dir = root / "originals", root / "finished"
            input_dir.mkdir(parents=True, exist_ok=True)
            output_dir.mkdir(parents=True, exist_ok=True)
            token = uuid.uuid4().hex
            source_ext = uploaded.name.rsplit(".", 1)[-1].lower()
            source_path = input_dir / f"{token}.{source_ext}"
            output_path = output_dir / f"{token}-annotated.png"
            source_path.write_bytes(raw)
            output_path.write_bytes(output)
            history = load_history()
            item = {"id": token, "filename": uploaded.name, "instruction": instruction[:4000],
                    "source": str(source_path), "output": str(output_path),
                    "provider": meta["provider"], "model": meta["model"],
                    "dimensions": meta["source_dimensions"], "created_at": datetime.now(timezone.utc).isoformat(),
                    "actions": len(meta["actions"]), "notes": meta["notes"]}
            history.insert(0, item)
            save_history(history)
            st.session_state["yobrix_latest_annotation"] = item
            st.session_state["yobrix_latest_output"] = output
            st.session_state["yobrix_latest_meta"] = meta
        except Exception as exc:
            st.error(f"YOBRIX could not finish this annotation: {exc}")
            st.info("Check that a vision-capable model is configured and that the screenshot and instructions are clear. The original upload has not been changed.")

latest = st.session_state.get("yobrix_latest_annotation")
if latest and st.session_state.get("yobrix_latest_output"):
    st.divider()
    st.markdown('<div class="yb-step">03 · FINISHED ANNOTATION</div>', unsafe_allow_html=True)
    st.markdown(f"**{latest['filename']}** · {latest['dimensions'][0]:,} × {latest['dimensions'][1]:,} px · {latest['actions']} marks")
    before, after = st.columns(2, gap="medium")
    with before:
        st.markdown("**Original**")
        st.image(latest["source"], use_container_width=True)
    with after:
        st.markdown("**YOBRIX annotated**")
        st.image(st.session_state["yobrix_latest_output"], use_container_width=True)
    st.download_button("⬇ Download finished screenshot · PNG",
        data=st.session_state["yobrix_latest_output"],
        file_name=Path(latest["filename"]).stem + "-annotated.png",
        mime="image/png", use_container_width=True)
    meta = st.session_state.get("yobrix_latest_meta", {})
    with st.expander("Annotation details", expanded=False):
        st.caption(f"Vision model: {latest['provider']} · {latest['model']}")
        if meta.get("notes"):
            st.write(meta["notes"])
        st.json(meta.get("actions", []))

history = load_history()
if history:
    st.divider()
    st.markdown('<div class="yb-step">RECENT WORK · PRIVATE HISTORY</div>', unsafe_allow_html=True)
    for item in history[:8]:
        with st.expander(f"{item.get('filename','Screenshot')} · {item.get('created_at','')[:19].replace('T',' ')}", expanded=False):
            st.caption(f"{item.get('dimensions', ['?', '?'])[0]} × {item.get('dimensions', ['?', '?'])[1]} px · {item.get('actions', 0)} marks · {item.get('provider','')} · {item.get('model','')}")
            output_path = Path(item.get("output", ""))
            if output_path.is_file():
                st.image(str(output_path), use_container_width=True)
                st.download_button("Download this annotation", output_path.read_bytes(),
                    file_name=Path(item.get("filename", "screenshot")).stem + "-annotated.png",
                    mime="image/png", key="history_download_" + item["id"], use_container_width=True)
            else:
                st.warning("The saved output file is no longer present on this server.")

st.markdown('<div class="yb-foot">YOBRIX AI · PROMPT-GUIDED SCREENSHOT ANNOTATION</div>', unsafe_allow_html=True)
