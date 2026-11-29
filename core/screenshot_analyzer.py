import os
from pathlib import Path
from PIL import Image, UnidentifiedImageError
from core.ai_client import AIClient

SCREENSHOT_DIR = os.path.join("data", "screenshots")
ALLOWED_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp"}

ANALYZE_SYSTEM_PROMPT = """
You are a senior UI/UX engineer and system architect. Analyze the uploaded screenshot or diagram clearly and concisely:
1. **Visual & Structural Breakdown** — Key components, layout hierarchy, and data flow shown.
2. **Design & Architecture Patterns** — Patterns, strengths, and potential layout or architectural flaws.
3. **Starter Implementation Code** — Complete, working starter code to recreate or implement the UI/system (no `// ...` omissions or truncated blocks).
"""

CODE_SYSTEM_PROMPT = """
You are a senior software engineer. Generate complete, copy-paste-ready implementation code for the screenshot or diagram shown.
Rules:
- Write complete, runnable code with no truncated sections or `// rest of code here` placeholders.
- Match the layout structure, controls, and logic visible in the image.
"""


def _build_css_instruction(include_css: bool) -> str:
    if include_css:
        return (
            "\nCSS Toggle = ON: Include a dedicated, complete CSS stylesheet block (` ```css `) "
            "with clean spacing, layout, and responsive styling matching the visual design."
        )
    return (
        "\nCSS Toggle = OFF: Do NOT include a standalone CSS stylesheet or `<style>` block "
        "unless minimal layout alignment is strictly required."
    )


def _build_stack_instruction(target_stack: str) -> str:
    stack = (target_stack or "Auto").strip()
    if not stack or stack.lower() == "auto":
        return ""
    return f"\nTarget Stack: {stack}. Prioritize idiomatic {stack} code."


def save_uploaded_screenshot(uploaded_file) -> str:
    """Safely save an uploaded image to data/screenshots/ and return its path."""
    os.makedirs(SCREENSHOT_DIR, exist_ok=True)
    raw_name = Path(getattr(uploaded_file, "name", "screenshot.png")).name
    stem = Path(raw_name).stem or "screenshot"
    ext = Path(raw_name).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        ext = ".png"

    file_path = os.path.join(SCREENSHOT_DIR, f"{stem}{ext}")
    with open(file_path, "wb") as f:
        f.write(uploaded_file.getbuffer())
    return file_path


def analyze_screenshot(
    image_path: str,
    custom_prompt: str = "",
    mode: str = "analyze",
    include_css: bool = False,
    target_stack: str = "Auto",
) -> str:
    """
    Analyze a screenshot or generate code from it.
    - mode: "analyze" (breakdown + starter code) or "code" (focused full code generation)
    - include_css: toggle CSS block generation on/off
    - target_stack: optional stack hint (e.g., "Streamlit", "HTML/CSS", "Python", "SQL", "Auto")
    """
    if not image_path or not os.path.exists(image_path):
        return "⚠️ Screenshot file not found. Please upload an image first."

    try:
        normalized_mode = (mode or "analyze").strip().lower()
        is_code_mode = normalized_mode == "code"

        base_prompt = CODE_SYSTEM_PROMPT if is_code_mode else ANALYZE_SYSTEM_PROMPT
        system_instruction = (
            base_prompt
            + _build_stack_instruction(target_stack)
            + _build_css_instruction(include_css)
        )

        default_prompt = (
            "Generate complete, runnable code recreating the layout and functionality shown in this image."
            if is_code_mode
            else "Analyze this screenshot/diagram and provide the breakdown, architecture notes, and complete starter code."
        )
        prompt = custom_prompt.strip() or default_prompt
        token_budget = 3600 if is_code_mode else 2800

        ai = AIClient()
        with Image.open(image_path) as img:
            processed = img.convert("RGB")
            processed.thumbnail((1280, 1280), Image.Resampling.LANCZOS)
            try:
                result = ai.ask_with_image(
                    prompt,
                    processed,
                    system_instruction=system_instruction,
                    max_output_tokens=token_budget,
                )
            except TypeError:
                # Fallback if ask_with_image does not yet accept max_output_tokens
                result = ai.ask_with_image(
                    prompt,
                    processed,
                    system_instruction=system_instruction,
                )

        if not result or not result.strip():
            return "⚠️ No code or analysis was returned. Try a tighter crop or run again."
        return result
    except UnidentifiedImageError:
        return "⚠️ Invalid image format. Upload a PNG, JPG, JPEG, or WEBP screenshot."
    except Exception as e:
        return f"⚠️ Screenshot Analysis Error: {str(e)}"