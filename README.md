# Architecture Shazam
> This project turns music into architectural visuals.
It ingests an audio snippet, extracts MIR features, uses an LLM to write a structured architect’s brief, then renders images (SDXL) and 3D. The research focus is repeatability: do we get coherent series across re-runs, and what reduces variance more - prompt freezing or more diffusion steps?


## Key Features
- End-to-end pipeline: Audio -> MIR features/metadata -> LLM brief -> SDXL image / 3D.
- Prompt mediation: Two-stage LLM (“verbose brief” -> compact SDXL prompt), with optional prompt freezing.
- Repeatability metrics: aHash/dHash/pHash + palette cosine -> Combined Repeatability Score (0–100).
- Reproducibility: Per-output sidecar JSON + structured logs capture exact prompts, seed, model, scheduler, inference settings, and device.
- Web UI: React SPA for uploading/searching previews, generating images/3D, and managing outputs.
- Portable backend: Flask API + SQLAlchemy (SQLite in dev, PostgreSQL in prod).


## Architecture (bird's-eye)
```
React SPA  ->  Flask API  ->  Services
                ├── Analysis (librosa, taggers)
                ├── LLM brief + prompt distillation
                ├── Image (SDXL via diffusers)
                └── 3D (Meshy service or Shap-E fallback)
Persistence: SQLAlchemy (SQLite/PostgreSQL)
Observability: structured logs + per-output sidecar JSON
```


## Research Questions
- RQ1 / H1: For a fixed (song, building type, LLM), do repeated runs produce similar visuals?
    - Findings: Yes — moderate repeatability, strongest in palette and massing.
- RQ2 / H2: What contributes more variance - prompting or the renderer?
    - Finding: Prompt freezing yields larger and more reliable gains than merely increasing denoising steps (with diminishing returns past mid-range steps).

## Quickstart
### Requirements
- Python 3.10+ (3.11 recommended)
- Node 20.19+ (for the SPA tooling)
- [Ollama](https://ollama.com/) with the `deepseek-r1:14b` model
- A CUDA-capable GPU is recommended for SDXL; GPU(MPS on silicon Mac)/CPU works but is slow.
- ACRCloud credentials are required for audio fingerprinting.
- Spotify credentials improve song search; iTunes is used as a fallback.
- A Meshy key enables hosted 3D generation; local Shap-E is the fallback.
- The first local run downloads SDXL, classifier, tokenizer, and Shap-E model assets.

### Setup
#### 1) Clone & set up backend

```bash
git clone https://github.com/mischamclaughlin/architecture_shazam.git

cd architecture_shazam/

python -m venv .venv
source .venv/bin/activate # Windows: .venv\Scripts\activate
pip install -r requirements-app.txt

ollama pull deepseek-r1:14b
```

#### 2) Create and initialise local configuration
```bash
cp .env.example .env
python -m flask db upgrade
```

Set a persistent random `SECRET_KEY` and add the service credentials you intend
to use:

- ACRCloud (required for fingerprinting): `ACRCLOUD_HOST`, `ACRCLOUD_KEY`, and
  `ACRCLOUD_SECRET`.
- Spotify (optional; iTunes fallback): `SPOTIPY_CLIENT_ID` and
  `SPOTIPY_CLIENT_SECRET`.
- Meshy (optional; local Shap-E fallback): `MESHY_API_KEY`.

Ollama, iTunes, and MusicBrainz do not require API keys for this project. SQLite
is the default; set `DATABASE_URL` for PostgreSQL or another SQLAlchemy database
and install its SQLAlchemy driver.

#### 3) Set up frontend
```bash
cd ./client

npm ci

npm run dev
npm run api # run in a different terminal to run flask
```
Open the printed local URL (set to http://localhost:8000/ but could be different depending on .flaskenv setup)

Only `client/package.json` owns browser dependencies; a root-level `npm install`
is not required.

### Checks

```bash
python -m unittest discover -s tests -v
cd client
npm run lint
npm run build
```

`requirements.txt` is retained as the original full research-environment
snapshot. Use the smaller `requirements-app.txt` for the application and
`requirements-test.txt` for backend checks.


## Configuration & Controls
- Fixed (by default):  
Scheduler = DPM-Solver++ · Guidance = 6.5 · Resolution = 1024×1024 · No negative prompt · Batch size = 1
- Manipulated:  
inference steps ∈ {10, 25, 50} · prompt freezing

- Tokenisation:  
Compact SDXL prompts are clamped to ≤77 tokens on both CLIP encoders to avoid silent truncation.


## Running the Experiments
*The report includes the full protocol and results; below is a practical outline.*

### Calibration (noise-only)
- Freeze the prompt; sweep steps {10, 25, 50}.
- Compute a simple composite noise index (Laplacian var, HF ratio, residual RMS).
- Rule: pick the smallest step count within a small tolerance of the minimum median noise (we used 25).

### H1 (Within-song repeatability)
- Cross songs × building types × LLMs; 10 trials per cell at steps=25.
- Score with aHash/dHash/pHash + palette cosine; combine to 0–100.

### H2 (Prompt vs. renderer)
- Fix LLM (deepseek-r1:14b) and building type (house).
- Compare frozen vs unfrozen prompts at steps {10, 25, 50}.
- Report per-song deltas and medians; inspect component trends (palette vs hashes).

## Metrics (at a glance)
- **aHash:** coarse luminance layout
- **dHash:** local gradients/edges
- **pHash:** DCT global structure (robust to minor shifts)
- **Palette cosine:** Score (0-100) is a weighted average of the four similarities.

*Weights can be adjusted; when a metric is disabled, weights renormalise.*

## LSEPI (Legal, Social, Ethical, Professional)
- Legal/ToS: Use short public previews for catalogue audio; do not store raw audio. Respect ACRCloud/Meshy terms and model licences.
- Privacy: Uploaded audio is held in a temporary file only while analysis runs,
  then deleted. Generated assets and their metadata remain until the owner
  deletes them.
- Bias/Transparency: Classifier/KB biases can propagate; we log tags sent to the LLM and clearly label AI-generated outputs.
- Reproducibility: Pinned dependencies and environment capture; single-host per condition.

*This is informational, not legal advice.*


## Tech Stack
- Frontend: React (SPA)
- Backend: Flask, SQLAlchemy (SQLite/PostgreSQL)
- Audio/MIR: librosa, ACRCloud, MusicBrainz/Wikipedia for metadata
- LLM: `deepseek-r1:14b` through a running local Ollama service; two-stage prompting
- Image: SDXL via Hugging Face diffusers
- 3D: Meshy service (primary) -> Shap-E fallback (local)
- Analysis: Python + notebooks/scripts; CSV outputs

## Acknowledgements
Hugging Face diffusers/transformers, librosa, MusicBrainz/Wikipedia, ACRCloud, Meshy, Shap-E, and SDXL-family research cited in the report.


## Contributions
**Closed** for now; may open later. Please avoid committing raw audio or secrets.


## License
This project is licensed under the [MIT License](LICENSE).

**Notes:** Third-party models, weights, and services (e.g., SDXL, Meshy, ACRCloud) have their own licenses/ToS; this repo’s MIT license does not grant rights to redistribute those assets.
