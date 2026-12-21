import base64
import os
from dataclasses import dataclass

import streamlit as st
import streamlit.components.v1 as components
from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()

STYLE_PREFIX = (
    "Create a clean, flat vector architecture diagram as an editable layered SVG "
    "on a light neutral background (#FAFAFA). Group elements into logical layers "
    "(Background, Containers, Connectors, Nodes, Labels), use Google Sans/Roboto "
    "with short 2-4 word labels, and apply #1A73E8 for primary nodes, #E8F0FE for "
    "containers, #34A853 for output paths, and #202124 for text.\n\n"
    "Architecture notes:\n"
)


@dataclass
class SvgResult:
    interaction_id: str
    svg_text: str | None
    png_bytes: bytes | None


@st.cache_resource
def get_client() -> genai.Client:
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise ValueError(
            "GEMINI_API_KEY is not set. Add your paid-tier Gemini API key to .env."
        )
    # Layering and 2K/4K outputs can take 1-3+ minutes; use a >=300s timeout.
    # image_config (task="svg_layering") requires api_version="v1beta".
    return genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(api_version="v1beta", timeout=300_000),
    )


def _extract_result(interaction) -> SvgResult:
    svg_text, png_bytes = None, None
    for step in interaction.steps or []:
        if step.type != "model_output":
            continue
        for item in step.content or []:
            if item.type == "image" and item.data:
                raw = (
                    base64.b64decode(item.data)
                    if isinstance(item.data, str)
                    else item.data
                )
                mime = str(getattr(item, "mime_type", "")).lower()
                if "svg" in mime or raw.lstrip().startswith(b"<svg"):
                    svg_text = raw.decode("utf-8")
                else:
                    png_bytes = raw

    return SvgResult(
        interaction_id=interaction.id,
        svg_text=svg_text,
        png_bytes=png_bytes,
    )


def generate_svg(
    prompt: str,
    aspect_ratio: str = "16:9",
    thinking_level: str = "high",
    previous_interaction_id: str | None = None,
) -> SvgResult:
    """Generates or refines an editable layered SVG using Nano Banana 3."""
    kwargs = {
        "model": "gemini-nano-banana-3",
        "input": prompt,
        "generation_config": {
            "thinking_level": thinking_level,
            "image_config": {"task": "svg_layering"},
        },
        "response_format": {
            "type": "image",
            "aspect_ratio": aspect_ratio,
            "image_size": "2K",
        },
    }
    if previous_interaction_id:
        kwargs["previous_interaction_id"] = previous_interaction_id

    interaction = get_client().interactions.create(**kwargs)
    return _extract_result(interaction)


def main() -> None:
    st.set_page_config(page_title="Doc to SVG Studio", layout="wide")
    st.title("Doc to SVG Studio")
    st.caption("Powered by Nano Banana 3 (gemini-nano-banana-3) + Interactions API")

    with st.sidebar:
        aspect_ratio = st.selectbox("Aspect Ratio", ["16:9", "4:3", "3:4", "1:1"], index=0)
        thinking_level = st.selectbox(
            "Thinking Level", ["minimal", "medium", "high"], index=2
        )
        if st.button("Reset Session"):
            st.session_state.pop("result", None)
            st.rerun()

    col1, col2 = st.columns([1, 1.3])

    with col1:
        doc_input = st.text_area(
            "Enter technical docs or architecture notes to turn them into a layered .svg diagram. ",
            height=200,
            placeholder=(
                "e.g., User uploads PDF -> Cloud Run extracts text -> "
                "Pub/Sub triggers worker -> Embeddings stored in AlloyDB..."
            ),
        )
        if st.button("Generate layered SVG", type="primary") and doc_input.strip():
            with st.spinner("Generating layered SVG (1-3 minutes)..."):
                try:
                    st.session_state.result = generate_svg(
                        STYLE_PREFIX + doc_input.strip(),
                        aspect_ratio,
                        thinking_level,
                    )
                except Exception as exc:
                    st.error(f"Generation failed: {exc}")

        result: SvgResult | None = st.session_state.get("result")
        if result:
            edit_prompt = st.text_input(
                "2. Refine existing diagram (multi-turn)",
                placeholder=(
                    "e.g., Change the AlloyDB node fill to #FBBC04 and "
                    "rename 'Worker' to 'Ingest Worker'"
                ),
            )
            if st.button("Apply Edit") and edit_prompt.strip():
                with st.spinner("Refining diagram..."):
                    try:
                        updated = generate_svg(
                            edit_prompt.strip(),
                            aspect_ratio,
                            thinking_level,
                            previous_interaction_id=result.interaction_id,
                        )
                        # Report what the edit actually returned
                        if not updated.svg_text:
                            if updated.png_bytes:
                                st.warning("The edit returned a PNG but no SVG. Showing the PNG it returned.")
                                st.image(updated.png_bytes, caption="PNG returned by the edit")
                            else:
                                st.warning("The edit returned no image. Showing the previous version.")

                        st.session_state.result = SvgResult(
                            interaction_id=updated.interaction_id,
                            svg_text=updated.svg_text or result.svg_text,
                            png_bytes=updated.png_bytes or result.png_bytes,
                        )
                    except Exception as exc:
                        st.error(f"Refinement failed: {exc}")

    with col2:
        result = st.session_state.get("result")
        if result and result.svg_text:
            components.html(
                f'<div style="width:100%;overflow:auto;">{result.svg_text}</div>',
                height=520,
            )
            st.download_button(
                "Download .svg",
                data=result.svg_text,
                file_name="architecture-diagram.svg",
                mime="image/svg+xml",
            )
        elif result and result.png_bytes:
            st.warning("Model returned a composite PNG without an SVG layer part.")
            st.image(result.png_bytes, use_container_width=True)


if __name__ == "__main__":
    main()
