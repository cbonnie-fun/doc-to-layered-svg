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
    "System description:\n"
)

# Maximum size of the diagram preview, in pixels.
PREVIEW_HEIGHT = 450
PREVIEW_WIDTH = 700


@dataclass
class SvgResult:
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
        svg_text=svg_text,
        png_bytes=png_bytes,
    )


def generate_svg(
    prompt: str,
    aspect_ratio: str = "16:9",
    thinking_level: str = "high",
) -> SvgResult:
    """Generates an editable layered SVG using Nano Banana 3.

    SVG layering requests are single-turn: the API rejects
    previous_interaction_id when image_config.task is svg_layering.
    To revise a diagram, generate it again with an updated prompt.
    """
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

    interaction = get_client().interactions.create(**kwargs)
    return _extract_result(interaction)


def main() -> None:
    st.set_page_config(page_title="Doc to SVG Studio", layout="centered")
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

    doc_input = st.text_area(
        "Enter a system description or technical docs to generate a layered SVG diagram out of the content.",
        height=200,
        placeholder=(
            "e.g., User uploads PDF -> Cloud Run extracts text -> "
            "Pub/Sub triggers worker -> Embeddings stored in AlloyDB..."
        ),
    )
    if st.button("Generate diagram", type="primary") and doc_input.strip():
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
        st.caption(
            "To revise the diagram, edit the text above and generate again. "
            "For small changes, such as a color or a label, download the image "
            "and edit the .svg file directly."
        )

    if result and result.svg_text:
        # Scale the SVG to fit a fixed-height preview box. The SVG's viewBox
        # keeps its aspect ratio, so wide and tall diagrams both fit.
        components.html(
            "<style>html, body { margin: 0; height: 100%; }"
            "svg { display: block; width: 100%; height: 100%; }</style>"
            f"{result.svg_text}",
            height=PREVIEW_HEIGHT,
        )
        st.download_button(
            "Download image",
            data=result.svg_text,
            file_name="architecture-diagram.svg",
            mime="image/svg+xml",
        )
    elif result and result.png_bytes:
        st.warning("Model returned a composite PNG without an SVG layer part.")
        st.image(result.png_bytes, width=PREVIEW_WIDTH)
        st.download_button(
            "Download image",
            data=result.png_bytes,
            file_name="architecture-diagram.png",
            mime="image/png",
        )


if __name__ == "__main__":
    main()