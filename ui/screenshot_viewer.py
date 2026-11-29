import os
import re
import streamlit as st
from core.screenshot_analyzer import save_uploaded_screenshot, analyze_screenshot
from core.cheat_sheet_exporter import record_study_note, render_cheat_sheet_download
from database.documents_db import get_document_days_remaining
from database.screenshots_db import (
    save_screenshot_record,
    get_all_screenshots,
    delete_screenshot_record,
)
from ui.code_panel import render_code_panel
from ui.quota_banner import render_vision_quota_preflight

# Matches fenced code blocks even if spaces follow the language tag or the closing fence was truncated
CODE_BLOCK_PATTERN = re.compile(r"```([a-zA-Z0-9_+-]*)[ \t]*\r?\n(.*?)(?:```|$)", re.DOTALL)


def _extract_code_blocks(markdown_text: str) -> list[tuple[str, str]]:
    """Extract (language, code) pairs from fenced Markdown code blocks."""
    matches = CODE_BLOCK_PATTERN.findall(markdown_text or "")
    return [(lang.strip().lower() or "python", code.strip()) for lang, code in matches if code.strip()]


def _strip_code_blocks(markdown_text: str) -> str:
    """Remove fenced code blocks so prose analysis renders cleanly without duplicate code."""
    cleaned = CODE_BLOCK_PATTERN.sub("", markdown_text or "")
    return re.sub(r"\n{3,}", "\n\n", cleaned).strip()


@st.cache_data(ttl=120, show_spinner=False)
def _cached_get_all_screenshots():
    """Cache Turso screenshot history for 2 minutes so mode toggles don't re-query DB."""
    return get_all_screenshots()


def _render_vision_output(
    vision_output: str,
    view_mode: str,
    key_prefix: str,
    show_css_blocks: bool = True,
):
    """Render analysis prose, extracted code panels, or both based on active toggles."""
    analysis_prose = _strip_code_blocks(vision_output)
    code_blocks = _extract_code_blocks(vision_output)

    if not show_css_blocks:
        code_blocks = [(lang, snippet) for lang, snippet in code_blocks if lang != "css"]

    if view_mode in ("📋 Both", "🔍 Analysis Only"):
        if analysis_prose:
            st.markdown(analysis_prose)
        elif view_mode == "🔍 Analysis Only":
            st.info("No narrative analysis text was returned for this screenshot.")

    if view_mode in ("📋 Both", "💻 Code Only"):
        if code_blocks:
            for idx, (lang, snippet) in enumerate(code_blocks, start=1):
                label = "Extracted CSS Stylesheet" if lang == "css" else f"Extracted Starter Code #{idx}"
                render_code_panel(
                    code=snippet,
                    language=lang,
                    title=label,
                    key_prefix=f"{key_prefix}_{idx}",
                )
        else:
            st.info("No runnable code blocks were detected for the active filter.")


@st.fragment
def _render_active_analyzer(saved_path: str, can_call_ai: bool = True):
    col_img, col_ctrl = st.columns([1, 1.2])

    with col_img:
        st.image(saved_path, caption=os.path.basename(saved_path), use_container_width=True)

    with col_ctrl:
        focus_prompt = st.text_area(
            "What should the AI focus on?",
            placeholder="e.g., Convert this wireframe into a clean Streamlit layout, or explain this network topology...",
            height=110,
            key="vision_focus_prompt",
        )

        target_mode = st.radio(
            "Output Mode:",
            ["📋 Both", "🔍 Analysis Only", "💻 Code Only"],
            horizontal=True,
            key="vision_output_mode",
        )

        col_stack, col_css = st.columns([1.2, 1])
        with col_stack:
            target_stack = st.selectbox(
                "Target Stack",
                ["Auto", "Streamlit", "HTML/CSS", "Python", "SQL", "JavaScript"],
                key="vision_target_stack",
            )
        with col_css:
            st.markdown("<div style='height: 28px'></div>", unsafe_allow_html=True)
            include_css = st.toggle(
                "🎨 Include CSS",
                value=False,
                key="vision_include_css",
                help="Toggle ON to generate and display a dedicated CSS stylesheet block.",
            )

        button_labels = {
            "📋 Both": "🔍 Analyze Image & Generate Code",
            "🔍 Analysis Only": "🔍 Analyze Image Architecture / Error",
            "💻 Code Only": "💻 Generate Starter Code from Image",
        }

        if st.button(
            button_labels[target_mode],
            type="primary",
            use_container_width=True,
            disabled=not can_call_ai,
        ):
            with st.spinner("Analyzing visual structure..."):
                analyzer_mode = "code" if target_mode == "💻 Code Only" else "analyze"
                prompt_text = focus_prompt.strip()
                if target_mode == "🔍 Analysis Only":
                    prompt_text = f"{prompt_text}\n\nFocus primarily on a thorough visual/architectural/error analysis.".strip()

                result = analyze_screenshot(
                    saved_path,
                    custom_prompt=prompt_text,
                    mode=analyzer_mode,
                    include_css=include_css,
                    target_stack=target_stack,
                )

                extracted_blocks = _extract_code_blocks(result)
                non_css_blocks = [(l, c) for l, c in extracted_blocks if l != "css"]
                primary_block = non_css_blocks[0] if non_css_blocks else (extracted_blocks[0] if extracted_blocks else ("python", ""))
                first_lang, first_code = primary_block
                analysis_prose = _strip_code_blocks(result)

                filename = os.path.basename(saved_path)
                save_screenshot_record(
                    filename=filename,
                    analysis=result,
                    starter_code=first_code,
                )
                _cached_get_all_screenshots.clear()
                st.session_state["last_vision_result"] = result

                note_title = focus_prompt.strip().splitlines()[0][:65] if focus_prompt.strip() else filename
                record_study_note(
                    source=f"Screenshot Analyzer ({filename})",
                    title=note_title,
                    explanation=analysis_prose,
                    code=first_code,
                    code_lang=first_lang,
                )

    if "last_vision_result" in st.session_state:
        vision_output = st.session_state["last_vision_result"]
        st.markdown("---")

        active_view = st.session_state.get("vision_output_mode", "📋 Both")
        show_css = st.session_state.get("vision_include_css", False)

        has_css_block = any(lang == "css" for lang, _ in _extract_code_blocks(vision_output))
        if has_css_block and not show_css:
            st.caption("🎨 A CSS stylesheet was also generated — turn **Include CSS** ON above to view it.")

        _render_vision_output(
            vision_output=vision_output,
            view_mode=active_view,
            key_prefix="vision_snippet",
            show_css_blocks=show_css or not has_css_block,
        )

        extracted_blocks = _extract_code_blocks(vision_output)
        if st.button("⚡ Load into Try-It Sandbox", use_container_width=True):
            st.session_state["last_highlighted_snippet"] = vision_output
            if extracted_blocks:
                non_css = [(l, c) for l, c in extracted_blocks if l != "css"]
                chosen_lang, chosen_code = non_css[0] if non_css else extracted_blocks[0]
                st.session_state["sandbox_prefill_lang"] = chosen_lang
                st.session_state["sandbox_prefill_code"] = chosen_code
            st.info("Code & context loaded! Open **⚡ Interactive Try-It Sandbox** in the sidebar to run or modify it.")


def render_screenshot_viewer():
    st.header("🖼️ Screenshot & Architecture Analyzer")
    st.caption(
        "Upload UI mockups, system architecture diagrams, or error screenshots to extract insights and starter code. "
        "Saved analyses auto-expire after **7 days** or can be deleted anytime."
    )

    can_call_ai = render_vision_quota_preflight()

    uploaded_img = st.file_uploader(
        "Upload a screenshot or diagram (PNG, JPG, WEBP)",
        type=["png", "jpg", "jpeg", "webp"],
    )

    if uploaded_img is not None:
        file_sig = f"{uploaded_img.name}_{uploaded_img.size}"
        if st.session_state.get("_saved_screenshot_sig") != file_sig:
            st.session_state["_saved_screenshot_path"] = save_uploaded_screenshot(uploaded_img)
            st.session_state["_saved_screenshot_sig"] = file_sig
        _render_active_analyzer(st.session_state["_saved_screenshot_path"], can_call_ai=can_call_ai)

    st.markdown("---")
    render_cheat_sheet_download(location_key="screenshot_viewer")

    st.markdown("---")
    st.subheader("🗂️ Past Visual Analyses")
    history = _cached_get_all_screenshots()
    if not history:
        st.info("No screenshots analyzed yet.")
    else:
        col_h_mode, col_h_css = st.columns([3, 1])
        with col_h_mode:
            history_view = st.radio(
                "History Display Filter:",
                ["📋 Both", "🔍 Analysis Only", "💻 Code Only"],
                horizontal=True,
                key="vision_history_mode",
            )
        with col_h_css:
            history_show_css = st.toggle(
                "🎨 Show CSS",
                value=True,
                key="vision_history_show_css",
            )

        for item in history:
            retention = get_document_days_remaining(
                expires_at=item.get("expires_at"),
                uploaded_at=item.get("created_at"),
                retention_days=7,
            )
            expander_title = (
                f"🖼️ {item['filename']} • {retention['badge']} "
                f"(expires {retention['expires_label']})"
            )
            with st.expander(expander_title):
                _render_vision_output(
                    vision_output=item["analysis"],
                    view_mode=history_view,
                    key_prefix=f"history_{item['id']}",
                    show_css_blocks=history_show_css,
                )

                col_del, _ = st.columns([1.2, 3.8])
                with col_del:
                    if st.button("🗑️ Delete Analysis", key=f"del_shot_{item['id']}", use_container_width=True):
                        delete_screenshot_record(
                            screenshot_id=item["id"],
                            filename=item.get("filename", ""),
                        )
                        _cached_get_all_screenshots.clear()
                        st.toast(f"Deleted {item['filename']}")
                        st.rerun()