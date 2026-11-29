import os
import streamlit as st
from database.db_setup import init_db
from database.screenshots_db import purge_expired_screenshots
from core.pdf_processor import cleanup_expired_pdfs
from ui.auth_view import render_auth_view
from ui.dashboard import render_dashboard
from ui.doc_viewer import render_doc_viewer
from ui.ai_discussion_room import render_ai_discussion_room
from ui.try_it_sandbox import render_try_it_sandbox
from ui.error_bank_view import render_error_bank_view
from ui.screenshot_viewer import render_screenshot_viewer

st.set_page_config(
    page_title="Smart Document Learning System",
    page_icon="📚",
    layout="wide",
    initial_sidebar_state="expanded",
)


def _render_sidebar_quota_guard():
    """Import and render live multi-key & quota telemetry safely in the sidebar."""
    try:
        from ui.quota_banner import render_sidebar_quota_status

        render_sidebar_quota_status()
    except Exception as exc:
        st.caption(f"⚠️ Quota guard unavailable: {exc}")


def _render_sidebar_cheat_sheet(location_key: str = "sidebar"):
    """Import and render cheat-sheet export safely after page config."""
    try:
        from core.cheat_sheet_exporter import render_cheat_sheet_download

        render_cheat_sheet_download(location_key=location_key)
    except Exception as exc:
        st.caption(f"⚠️ Cheat-sheet exporter unavailable: {exc}")


def _render_command_interpreter():
    """Import and render the Ethical Hacking Command & Output Interpreter safely."""
    try:
        from ui.network_interpreter_view import render_network_interpreter_view

        render_network_interpreter_view()
    except Exception as exc:
        st.error(f"Command Interpreter unavailable: {exc}")


def _render_standalone_range_synthesizer():
    """Render full-width Multi-Page Flow & Industry Synthesis for any saved PDF."""
    st.header("🧭 Multi-Page Flow & Industry Synthesis")
    st.caption(
        "Organize how ideas connect across a full chapter or multi-page span (e.g., pages 1–100), "
        "understand their true meaning, and map them to real industry work."
    )
    try:
        from core.pdf_processor import list_saved_pdfs, get_pdf_pages
        from ui.range_synthesis_panel import render_range_synthesis_panel

        saved_pdfs = list_saved_pdfs()
        if not saved_pdfs:
            st.info("No PDFs in your library yet. Upload one in **📖 Document Library** first.")
            return

        selected_pdf = st.selectbox(
            "Select a document to synthesize:",
            saved_pdfs,
            key="standalone_synth_pdf",
        )
        pages = get_pdf_pages(selected_pdf)
        render_range_synthesis_panel(
            pages_input=pages,
            doc_title=selected_pdf,
            total_pages=max(1, len(pages)),
            key_prefix=f"standalone_synth_{selected_pdf}",
        )
    except Exception as exc:
        st.error(f"Multi-Page Synthesis unavailable: {exc}")


@st.cache_data
def get_css_content(file_path: str = os.path.join("assets", "styles.css")) -> str:
    if os.path.exists(file_path):
        with open(file_path, "r", encoding="utf-8") as f:
            return f"<style>{f.read()}</style>"
    return ""


@st.cache_resource
def bootstrap_database() -> bool:
    """Initialize Turso/SQLite tables and run retention cleanups once per startup."""
    init_db()
    cleanup_expired_pdfs()
    purge_expired_screenshots()
    try:
        from database.error_bank_db import purge_expired_errors

        purge_expired_errors()
    except Exception:
        pass
    return True


css_block = get_css_content()
if css_block:
    st.markdown(css_block, unsafe_allow_html=True)

bootstrap_database()

# Initialize auth session state
if "authenticated" not in st.session_state:
    st.session_state["authenticated"] = False

# Gatekeeper: Show Login screen if not authenticated
if not st.session_state["authenticated"]:
    render_auth_view()
    st.stop()

# Authenticated Sidebar Navigation
current_user = st.session_state.get("user", {}).get("username", "User")

with st.sidebar:
    st.title("📚 Smart Doc Learning")
    st.caption(f"👤 Signed in as **{current_user}**")
    st.markdown("---")

    page = st.radio(
        "Navigation",
        [
            "🏠 Dashboard",
            "📖 Document Library",
            "🧭 Page-Range Synthesis",
            "💬 AI Discussion Room",
            "⚡ Interactive Try-It Sandbox",
            "🛡️ Command Interpreter",
            "📉 Personal Error Bank",
            "🖼️ Screenshot Analysis",
        ],
    )

    st.markdown("---")
    _render_sidebar_quota_guard()

    st.markdown("---")
    _render_sidebar_cheat_sheet(location_key="sidebar")

    st.markdown("---")
    if st.button("🚪 Logout", use_container_width=True):
        st.session_state["authenticated"] = False
        st.session_state.pop("user", None)
        st.rerun()

# Page Routing
if page == "🏠 Dashboard":
    render_dashboard()
elif page == "📖 Document Library":
    render_doc_viewer()
elif page == "🧭 Page-Range Synthesis":
    _render_standalone_range_synthesizer()
elif page == "💬 AI Discussion Room":
    render_ai_discussion_room()
elif page == "⚡ Interactive Try-It Sandbox":
    render_try_it_sandbox()
elif page == "🛡️ Command Interpreter":
    _render_command_interpreter()
elif page == "📉 Personal Error Bank":
    render_error_bank_view()
elif page == "🖼️ Screenshot Analysis":
    render_screenshot_viewer()