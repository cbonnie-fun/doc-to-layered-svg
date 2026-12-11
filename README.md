# Doc to SVG Studio

The Doc to SVG Studio app turns raw technical documentation or architecture notes into **editable, layered SVG diagrams** (with intact `<g>` groups and live `<text>` elements) and lets you refine them iteratively via multi-turn edits. This app is powered by Nano Banana 3 (`gemini-nano-banana-3`) and the Gemini Interactions API.

![Doc to SVG Studio UI](assets/app-screenshot.png)

## Features

- **Paste plain-text notes to create a diagram:** Paste in technical documentation or architecture notes in Markdown and automatically generate vectors with clean styling, organized SVG layers (`Background`, `Containers`, `Connectors`, `Nodes`, `Labels`), and Google-inspired colors.
- **Generate editable SVGs with a backup preview:** Call Nano Banana 3 with `task="svg_layering"` to get a layered `.svg` file you can edit, plus a standard `.png` preview.
- **Refine specific details without starting over:** Pass `previous_interaction_id` on follow-up prompts to change a single label or color while keeping the rest of your layout intact.
- **Preview and download right from the browser:** Inspect the rendered diagram directly in Streamlit and export the `.svg` for Figma, Illustrator, or VS Code (with an automatic `.png` fallback if an SVG isn't returned).

## How it works

The app lives in a single [`app.py` file](app.py) with four steps:

1. **Builds the prompt:** When you click **Generate layered SVG**, the app prepends the `STYLE_PREFIX` constant to your pasted notes. This single prompt gives the model all the vector style, color, font, and `<g>` layer instructions it needs, without needing a separate step to format your notes into an image prompt.
2. **Generates the layered SVG:** The `generate_svg()` function sends your prompt to the `gemini-nano-banana-3` model using the `client.interactions.create()` method (configured for the `v1beta` API version). It passes `image_config={"task": "svg_layering"}` to request editable SVG layers, along with the aspect ratio and `thinking_level` setting you picked in the sidebar.
3. **Extracts and previews the result:** The `_extract_result()` helper function reads the model's response, decodes the returned `.svg` text and backup `.png` image, and saves them—along with the response's `interaction_id`—in Streamlit's `st.session_state` dictionary so the app can render the live SVG and provide a download button.
4. **Refines with follow-up edits:** When you submit an edit, the app calls `generate_svg()` again and passes the saved `interaction_id` via the `previous_interaction_id` parameter. That tells the Interactions API to modify only the specific labels, colors, or nodes you asked for instead of starting a new diagram from scratch.

## Quickstart

This quickstart walks you through setting up the project, running Doc to SVG Studio locally, and generating your first layered SVG diagram using the sample prompts below.

### Before you begin

1. Clone this repository:

   ```bash
   git clone https://github.com/cbonnie-fun/doc-to-layered-svg.git && cd doc-to-layered-svg
   ```

2. Set up a Python virtual environment with the required packages:

   ```bash
   python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt
   ```

3. Add your Gemini API key (note that it must have a paid tier):

   ```bash
   cp .env.example .env
   ```
   Open `.env` and replace the placeholder with your `GEMINI_API_KEY`.

4. Launch the Streamlit app locally:

   ```bash
   streamlit run app.py
   ```

### Use sample outputs

Each diagram below was generated directly from the architecture notes shown above it using `gemini-nano-banana-3` with `task="svg_layering"` and `thinking_level="high"`. Open any `.svg` file in Figma, Illustrator, or VS Code to inspect the editable `<g>` layers (`Background`, `Containers`, `Connectors`, `Nodes`) and live `<text>` elements.

To try one yourself, copy either set of **Input notes** below, paste them into the text box in the app, and click **Generate layered SVG**. Once the diagram appears on the right, you can download the `.svg` file or enter follow-up edits below the text box.

#### Diagram for document ingestion and vector search pipeline

<u>Input notes:</u>
> User uploads PDF -> Cloud Run service extracts text -> Pub/Sub triggers Ingest Worker -> Embeddings stored in AlloyDB -> Vector Search API serves client queries.

<u>Generated diagram:</u>
![PDF Vector Search Architecture](samples/pubsub-ingest-worker.svg)

- Editable layered SVG: [`samples/pubsub-ingest-worker.svg`](samples/pubsub-ingest-worker.svg) (19 `<g>` groups, 29 live `<text>` nodes)
- Composite PNG preview: [`samples/pubsub-ingest-worker.png`](samples/pubsub-ingest-worker.png)

#### Diagram for agentic RAG pipeline

<u>Input notes:</u>
> User Query -> Orchestrator Agent -> Parallel Retrieval (AlloyDB Vector Store + Cloud Search) -> Reranker -> Gemini Synthesis -> Grounded Response with Citations.

<u>Generated diagram:</u>
![Enterprise RAG Architecture](samples/agentic-rag-pipeline.svg)

- Editable layered SVG: [`samples/agentic-rag-pipeline.svg`](samples/agentic-rag-pipeline.svg) (19 `<g>` groups, 20 live `<text>` nodes)
- Composite PNG preview: [`samples/agentic-rag-pipeline.png`](samples/agentic-rag-pipeline.png)

## API "gotchas"

- **Paid-tier API key required:** You need a paid-tier Gemini API key to use `gemini-nano-banana-3`. Free tier keys return a `429 too_many_requests` error. Enable billing at [ai.dev/rate-limit](https://ai.dev/rate-limit).
- **`v1beta` API version required:** `generation_config.image_config` (`task="svg_layering"`) is only available in `v1beta`. `app.py` configures `types.HttpOptions(api_version="v1beta", timeout=300_000)`.
- **Long timeout required (`>= 300s`):** `svg_layering` at `2K` resolution can take 1–3+ minutes. `app.py` configures `timeout=300_000`.
- **Unsupported generation parameters:** Don't pass `max_output_tokens`, `temperature`, `top_p`, or `seed` — Nano Banana 3 rejects them with `400 INVALID_ARGUMENT`.
- **Thinking level:** `high` (default) produces cleaner labels on dense diagrams. Switch to `medium` in the sidebar for faster iteration while testing.
- **Switching to Vertex AI:** If you adapt `genai.Client` for Vertex AI (`enterprise=True`), you must set `location="global"`. Regional endpoints return `404 NOT_FOUND`.
