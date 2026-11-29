import streamlit as st
from core.ai_client import AIClient


def render_sidebar_quota_status() -> dict:
    """Render live multi-key, model, and RPM/RPD quota status in the sidebar."""
    status = AIClient.get_quota_status()

    with st.sidebar:
        st.markdown("### 🛡️ AI Quota & Key Guard")

        total_keys = status.get("total_keys", 0)
        usable_keys = status.get("usable_keys", 0)
        active_key = status.get("active_key_num", 0)
        rpm_left = status.get("rpm_left", 0)
        rpm_limit = status.get("rpm_limit", 12)
        daily_left = status.get("daily_left", 0)
        daily_limit = status.get("daily_limit", 900)

        if total_keys == 0:
            st.error("No Gemini API keys configured in Secrets.")
            return status

        if usable_keys == 0 or status.get("daily_exhausted"):
            st.error(
                f"🛑 **0/{total_keys} keys usable today**\n\n"
                "Daily quota reached. Use **0-API tools** (PDF search, offline cheat-sheet, local quiz) "
                "until reset at **11:00 AM EAT**."
            )
            return status

        col_k, col_m = st.columns(2)
        with col_k:
            st.metric("Active Key", f"#{active_key} of {total_keys}", f"{usable_keys} usable")
        with col_m:
            st.metric("RPM Free", f"{rpm_left}/{rpm_limit}", "this min")

        daily_ratio = min(1.0, max(0.0, daily_left / max(1, daily_limit)))
        st.progress(daily_ratio, text=f"Daily budget: {daily_left}/{daily_limit} calls left")
        st.caption("Primary: `gemini-3.5-flash-lite` • Fallback: `gemini-3.8-flash`")

        if daily_left <= 15:
            st.warning(
                "⚠️ **Low daily budget:** Prefer **0-API features** or disable **Include CSS** "
                "to keep vision responses compact."
            )
        elif rpm_left <= 2:
            st.info(f"⏳ **Burst shield near cap:** Wait ~{status.get('rpm_reset_in', 15)}s before large vision calls.")

    return status


def render_vision_quota_preflight() -> bool:
    """Compact header status inside the Screenshot Analyzer before running a heavy vision call."""
    status = AIClient.get_quota_status()
    usable = status.get("usable_keys", 0)
    total = status.get("total_keys", 0)
    daily_left = status.get("daily_left", 0)
    rpm_left = status.get("rpm_left", 0)

    if usable == 0 or daily_left <= 0:
        st.warning(
            "🛑 **AI Quota Exhausted:** All configured keys have reached their daily limit. "
            "Browse **Past Visual Analyses** or download your **Offline Cheat-Sheet** below (0 API calls)."
        )
        return False

    st.caption(
        f"🟢 **Ready** • Next Key: **#{status.get('active_key_num', 1)}/{total}** ({usable} healthy) • "
        f"**{rpm_left}/{status.get('rpm_limit', 12)}** RPM free • "
        f"**{daily_left}** daily calls remaining (`gemini-3.5-flash-lite`)"
    )
    return True