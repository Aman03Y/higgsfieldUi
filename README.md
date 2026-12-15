# Freefield Studio

A manifest-driven creative AI studio UI on top of **ComfyUI**, powered by **Bun** (TypeScript HTTP server, CLI, and test runner) and **uv** (Python gateway, model manager, and workflow tooling).

Every creative app is defined declaratively as a folder in `apps/<id>/` containing an `app.json` manifest and a `workflow.api.json` ComfyUI API graph. Forms, validation, model packs, VRAM sizing, and execution pipelines are generated directly from those manifests with zero per-app UI code.

---

## Architecture

```text
Browser (web/)
  │  HTTP + Range media streaming
  ▼
Bun Studio Server (:3000, server/server.ts)
  │  Catalog (/api/apps), Config (/api/config), History, Guard, Comfy SDK
  ▼
Python Gateway (:8000, tools/gateway.py)
  │  Bearer auth, GPU VRAM unload between apps (/free), HF model downloads
  ▼
comfy-api-proxy (:8189) ──▶ ComfyUI (:8188)
```

---

## Features

- **120 Manifest-Driven Apps** across image, video, audio, and utility workflows (`119` ready, `1` draft), validated against [schema/app.schema.json](schema/app.schema.json).
- **Dynamic Studio UI** ([web/](web/)) with Explore, App Store, Studio Workspaces, Library History, and VRAM Map (`#/vram`) views.
- **Lite Quantized Variants** via [packs/variants.json](packs/variants.json) (`?variant=lite`) and GPU tier estimation via [schema/vram-map.json](schema/vram-map.json).
- **Live Execution & Media Streaming** with progress tracking, live preview frames, cancellation, and HTTP byte-range streaming for video/audio outputs.
- **Built-in Security & Quotas** ([server/guard.ts](server/guard.ts)) supporting optional passcode protection, per-visitor isolation, origin/DNS-rebinding checks, upload caps, and daily/concurrent run limits.
- **Environment & Config Introspection** via `.env` and `GET /api/config`.

---

## Prerequisites

- **[Bun](https://bun.sh)** (`>= 1.x`) — JavaScript/TypeScript runtime, package manager, and test runner
- **[uv](https://docs.astral.sh/uv/)** — Python environment and dependency manager (`Python >= 3.12`)
- **Optional (for GPU inference):** An NVIDIA GPU with PyTorch installed in your target Python environment for local ComfyUI execution

---

## Quick Start

### 1. Install dependencies

```sh
bun install
uv sync
```

### 2. Configure environment variables

Copy [`.env.example`](.env.example) to `.env` if one does not exist (Bun loads `.env` automatically via `--env-file=.env`), then generate a shared gateway token:

```sh
uv run python tools/setup_token.py
```

### 3. Start the Web UI

```sh
bun run serve
```

Open **`http://127.0.0.1:3000`** in your browser. Use `bun run dev` for watch mode during development.

---

## Local ComfyUI Backend (Optional)

To provision ComfyUI, custom nodes, `comfy-api-proxy`, and open-weight model packs on your own GPU:

```sh
# 1. Clone ComfyUI at the pinned commit, install custom nodes & comfy-api-proxy
uv run python tools/local_backend.py setup D:/freefield-comfy

# 2. Download one or more model packs (see packs/index.json)
uv run python tools/local_backend.py download D:/freefield-comfy image-flux3

# 3. Start ComfyUI (:8188), comfy-api-proxy (:8189), gateway (:8000), and Studio UI (:3000)
uv run python tools/local_backend.py serve D:/freefield-comfy --studio
```

> Pass ComfyUI flags after `--`, for example: `uv run python tools/local_backend.py serve D:/freefield-comfy --studio -- --lowvram`.

---

## Configuration & Environment Variables

All environment variables are documented in [`.env.example`](.env.example). Active non-secret configuration is exposed at runtime via `GET /api/config`.

### Studio Server

| Variable | Default | Description |
|---|---|---|
| `FREEFIELD_HOST` | `127.0.0.1` | Bind address for the Bun HTTP server |
| `PORT` | `3000` | Listening port for the studio server |
| `COMFY_BASE_URL` | `http://127.0.0.1:8000` | URL of the Python gateway / Comfy API backend |
| `FREEFIELD_TOKEN` | — | Bearer token shared with `tools/gateway.py` |
| `FREEFIELD_BACKEND_NAME` | `local` | Always-on backend label (enables Models panel & lite variants) |
| `FREEFIELD_DRAFTS` | `0` | Set `1` to allow running `draft` status apps |
| `FREEFIELD_LITE` | `1` | Set `1` to enable lite quantized model variants |
| `FREEFIELD_OUT` | `out` | Directory for run history, `flags.json`, and `limits.json` |

### Security & Rate Limits

| Variable | Default | Description |
|---|---|---|
| `FREEFIELD_ALLOWED_HOSTS` | — | Comma-separated extra `Host` headers allowed when bound to loopback |
| `FREEFIELD_PASSCODE` | — | Optional passcode protecting the web UI (`?key=...` or login gate) |
| `FREEFIELD_MAX_RUNS_PER_DAY` | — | Optional UTC daily run limit across all users |
| `FREEFIELD_MAX_ACTIVE` | — | Optional maximum concurrent active runs |
| `FREEFIELD_MAX_UPLOAD_MB` | `0` | Upload size cap in MB (`0` = unlimited locally, `100` when hosted) |
| `FREEFIELD_SHARED_HISTORY` | `0` | Set `1` to share run history across visitors when passcode is enabled |

### Python Gateway & Hugging Face

| Variable | Default | Description |
|---|---|---|
| `COMFYUI_URL` | `http://127.0.0.1:8188` | Upstream ComfyUI server URL |
| `PROXY_URL` | `http://127.0.0.1:8189` | Upstream `comfy-api-proxy` URL |
| `GATEWAY_PORT` | `8000` | Listening port for `tools/gateway.py` |
| `FREEFIELD_ALLOW_OPEN` | `0` | Set `1` to bypass bearer token authentication on the gateway |
| `FREEFIELD_MODELS` | — | Models directory for downloads, status, and missing-pack detection |
| `FREEFIELD_COMFY_DIR` | — | Local ComfyUI root directory |
| `FREEFIELD_PUBLIC_URL` | — | Public URL override for rewritten proxy links |
| `FREEFIELD_HF_TOKEN_FILE` | — | Path to persist a Hugging Face token saved from the UI |
| `HF_TOKEN` | — | Hugging Face read token for gated model repositories |
| `HF_HOME` | — | Custom Hugging Face cache/home directory |
| `HF_ENDPOINT` | `https://huggingface.co` | Hugging Face Hub base URL |

### Optional UI Flags

| Variable | Default | Description |
|---|---|---|
| `FREEFIELD_DESKTOP_ICON` | `0` | Set `1` to enable the desktop shortcut prompt |
| `FREEFIELD_DATA` | — | Directory storing desktop icon state |
| `FREEFIELD_GPU_PROBLEM` | — | Optional JSON warning displayed in the GPU status popover |

---

## HTTP API Reference

| Method & Path | Description |
|---|---|
| `GET /api/config` | Active non-secret server configuration and boolean token/passcode status |
| `GET /api/apps` | Full app catalog, inputs, outputs, VRAM tiers, lite info, and examples |
| `GET /api/apps/:id/workflow` | Download the app's ComfyUI API workflow JSON |
| `POST /api/apps/:id/run` | Submit a run (`multipart/form-data`, optional `?variant=lite`) |
| `GET /api/history` | List recorded runs (`?app=<id>` optional) |
| `GET /api/history/:id` | Single run status, timings, and live progress |
| `GET /api/history/:id/files/:file` | Stream run input/output media with `Range` support |
| `GET /api/history/:id/preview` | Latest live preview image frame |
| `POST /api/history/:id/cancel` | Cancel an active run |
| `DELETE /api/history/:id` | Delete a run and its artifacts |
| `GET /api/gpu` | Backend warmth and active run count (`?device=1` includes VRAM stats) |
| `POST /api/gpu/wake` | Probe/wake the configured backend |
| `GET /api/models` | Pack status, missing files, active downloads, and token source |
| `POST /api/models/download` | Queue model pack downloads (`{ "packs": [...] }`) |
| `PUT /api/models/token` | Save a Hugging Face token on the backend |
| `DELETE /api/models/token` | Remove saved Hugging Face token |
| `GET /api/models/licenses` | Check gated repo license access (`?repos=a,b`) |
| `GET /api/flags` / `POST /api/flags` | Read or toggle quality marks on examples |

---

## Scripts, CLI & Testing

### Bun Commands

| Command | Description |
|---|---|
| `bun run serve` | Start the production HTTP server (`server/server.ts`) |
| `bun run dev` | Start the HTTP server in watch mode |
| `bun run validate` | Validate all `apps/*/app.json` manifests and workflow bindings |
| `bun run apps` | Print all apps with status, section, and pack |
| `bun run app -- <id>` | Execute an app directly from the CLI (`--set`, `--file`, `--preset`, `--lite`, `--draft`) |
| `bun run typecheck` | Run TypeScript type checking (`tsc --noEmit`) |
| `bun test` | Run the full Bun test suite (`test/*.test.ts`) |

### Python / uv Commands

| Command | Description |
|---|---|
| `uv run python tools/doctor.py` | Pre-flight check for Bun, uv, Hugging Face access, and `.env` |
| `uv run python tools/import_workflow.py <wf.json> --id <id>` | Import a ComfyUI UI or API workflow into `apps/<id>/` |
| `uv run python tools/comfy_validate.py` | Validate workflows against a live ComfyUI instance |
| `uv run python test/gateway_test.py` | Test gateway proxy link rewriting and auth |
| `uv run python test/downloads_test.py` | Test model pack download state and token validation |
| `uv run python test/import_workflow_test.py` | Test workflow import and manifest validation |

---

## Project Structure

```text
.
├── apps/          # App manifests (app.json) and ComfyUI API graphs (workflow.api.json)
├── packs/         # Model pack definitions (packs/*.json) and lite variants (variants.json)
├── schema/        # JSON Schema (app.schema.json) and VRAM tier map (vram-map.json)
├── server/        # Bun HTTP/API server, runner, registry, history, guard, and CLI
├── web/           # Frontend Studio UI (index.html, app.css, js/, examples/, fonts/)
├── tools/         # Python backend, gateway, HF client, workflow importer, and doctor
├── test/          # Bun and Python automated tests
├── out/           # Runtime outputs, run history, flags.json, and limits.json
├── .env.example   # Environment variable reference
├── package.json   # Bun scripts and JS dependencies
├── pyproject.toml # uv Python project and dependencies
└── tsconfig.json  # TypeScript configuration
```
