<p align="center">
  <img src="docs/images/banner.png" alt="AutoLogik: AI-assisted PLC programming" width="1200">
</p>

<h1 align="center">AutoLogik</h1>

<p align="center"><strong>AI-assisted PLC programming. Local, simple, exportable.</strong></p>
<p align="center">Describe the machine, review the proposed tags and logic with a live preview, then export to Studio 5000, TIA Portal or Machine Expert.</p>

<p align="center">
  <a href="https://github.com/Installation-04/AutoLogik/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/Installation-04/AutoLogik/actions/workflows/ci.yml/badge.svg"></a>
  <a href="https://github.com/Installation-04/AutoLogik/releases/latest"><img alt="Latest release" src="https://img.shields.io/github/v/release/Installation-04/AutoLogik?label=version&color=f5a524"></a>
  <a href="LICENSE"><img alt="License: AGPL-3.0" src="https://img.shields.io/badge/license-AGPL--3.0-f5a524"></a>
  <img alt="Windows" src="https://img.shields.io/badge/Windows-.exe-0078D6?logo=windows&logoColor=white">
</p>

<p align="center"><strong>English</strong> · <a href="README.fr.md">Français</a></p>

<p align="center">
  <a href="#install-autologik"><strong>Install AutoLogik</strong></a> ·
  <a href="#screenshots">Explore the app</a> ·
  <a href="docs/compatibility.md">Formats and compatibility</a> ·
  <a href="https://github.com/Installation-04/AutoLogik/releases">Downloads</a>
</p>

AutoLogik is a desktop tool for controls technicians. An AI model (a hosted API or a local model) drafts tags and logic in **ladder, FBD or structured text**; you check the graphical preview, run the built-in validation, and export files for **Rockwell, Siemens or Schneider** software. Everything is stored in a local database on your computer, with backup and restore.

> [!NOTE]
> **Pre-release software.** The exported files are written from the vendors' public documentation and **have not yet been imported into the real vendor software** (Studio 5000, TIA Portal, Machine Expert). Always import into a test project first. Generated logic must be reviewed, simulated and tested by a qualified person before any commissioning. See [Formats and compatibility](docs/compatibility.md).

## Install AutoLogik

**Windows** — pick one from the [latest release](https://github.com/Installation-04/AutoLogik/releases/latest):

| File | For | Notes |
|---|---|---|
| `AutoLogik-Setup-x.y.z.exe` | Installer | Start-menu shortcut and uninstaller. Installs for your user without admin rights by default (or for all users if you choose). Your programs and settings are kept when you uninstall. |
| `AutoLogik-Portable-x.y.z.zip` | Portable | Unzip anywhere (USB stick included) and double-click `AutoLogik.exe`. Data is stored in a `data` folder next to the exe (thanks to `portable.txt`). |
| `AutoLogik.exe` | Bare exe | What the in-app updater downloads. Without `portable.txt` it stores data in `%APPDATA%\AutoLogik`. |

All files have a `.sha256` next to them. The app uses WebView2 (included with current Windows 10 and 11) and looks like a regular Windows 11 program: menu bar, command bar, status bar, light/dark theme following the system. The files are not code-signed, so SmartScreen may warn on first launch. A new release is published automatically for each change merged to `main`.

**Updates:** at startup, AutoLogik checks the public GitHub releases page (nothing of yours is sent; switch it off in Settings → About) and shows a banner when a newer version exists. In the Windows exe, *Update* downloads the new `AutoLogik.exe`, verifies its SHA-256 against the release's `.sha256` file, backs up your data, then restarts on the new version (the old exe is kept as `AutoLogik.exe.bak`). Elsewhere, it links to the release page.

**From source** (Windows, macOS, Linux):

```sh
pip install -r requirements.txt
cd frontend && npm ci && npm run build && cd ..
python -m uvicorn backend.main:app --port 8000      # then open http://localhost:8000
```

<details>
<summary>Desktop window, building the exe, data location</summary>

```sh
pip install -r requirements-desktop.txt && python desktop.py   # native window
python build_exe.py                                            # Windows: dist/AutoLogik.exe
```

Data lives in `%APPDATA%\AutoLogik` on Windows and `~/.local/share/autologik` elsewhere. Override with the `AUTOLOGIK_DATA_DIR` environment variable. There is no telemetry.

</details>

Then open **Settings → AI**, paste an API key (OpenAI, Anthropic, Gemini, OpenRouter...) or point it at a local **Ollama** / LM Studio server. With a local model nothing leaves your computer.

## What you can do

| For your project | In AutoLogik |
|---|---|
| Draft a program | Describe the machine in plain language. The assistant proposes tags and routines; nothing is written until you click *Apply*, and it can be undone. Generate a **whole program**, **one routine** or **one AOI**, merged into what you already have. |
| Read an existing program | Import an `.L5X`. The **Analysis** tab builds a tag cross-reference, flags orphan tags, double writers and latches that are never unlatched, and can run an AI review (general, explain, safety, optimization). |
| Start from a quote | Upload a **PDF** (with text), DOCX, XLSX or TXT. The assistant extracts the scope, an I/O estimate, the questions to ask the customer, and proposes tags to add. |
| Write logic | **Ladder**, **FBD** and **ST** editors with syntax colouring and a **live graphical preview**. |
| Reuse logic | Build your own **AOIs / function blocks** (parameters, locals, logic in ladder, FBD or ST), call them from routines, export one alone as `.L5X`. |
| Manage tags | Editable tag list, **import an I/O list** from CSV or Excel, **rename a tag everywhere** (list and code), CSV export. |
| Stay safe | Static validation (names, duplicates, types, instruction arguments, undeclared tags, double coils, unclosed ST blocks). Errors block the export. **Version history** with line-by-line comparison and restore; automatic snapshots before AI changes. **Ladder simulator** to test the logic before exporting. |
| Deliver | Export **L5X**, **SCL**, **PLCopen XML**, tag CSVs, JSON, or a **printable HTML documentation** (print it to PDF). |
| Keep control | Local SQLite database, folders with drag and drop, daily automatic backup, one-click restore. API keys are never included in backups. |

The target **software version** (Studio 5000, TIA Portal, Machine Expert) and the controller model are asked when you create a program. They are written into the exports and given to the AI as context.

## Supported vendors

| Vendor | Software | Export | Languages |
|---|---|---|---|
| Rockwell / Allen-Bradley | Studio 5000 | `.L5X` (program or single AOI), tag CSV | Ladder, FBD, ST, AOI |
| Siemens | TIA Portal | `.scl` external source (AOI becomes FB) | SCL (ladder and FBD converted) |
| Schneider Electric | Machine Expert | PLCopen XML (TC6 v2.01) | ST, native FBD, FB (ladder converted to ST) |

## Screenshots

### Logic with a live preview

Edit ladder, FBD or ST and see the rungs or blocks drawn next to the code. Validation runs as you type.

![Logic editor with ladder preview](docs/screenshots/01-logique.png)

### AI assistant

Pick the scope (whole program, one routine, one AOI), describe what you need, review the proposal and its validation issues, then apply it.

![AI assistant](docs/screenshots/05-assistant.png)

| FBD | Your own AOI |
|---|---|
| ![FBD sheet](docs/screenshots/08-fbd.png) | ![AOI editor](docs/screenshots/09-aoi.png) |

### Analyse an existing program

Cross-references, findings and an optional AI review, so you can understand a program you did not write.

![Analysis tab](docs/screenshots/10-analysis.png)

### Start from a customer quote

Upload the document, get a summary of the scope, questions for the customer and a proposed tag list.

![Quote analysis](docs/screenshots/11-quote.png)

### Structured requests for the AI

Attach a quote or spec (PDF, DOCX, XLSX, TXT) and click the wand: AutoLogik turns your free-form request, the documents, the target controller/version, the scope and the current program into a **structured brief** (objective, platform, scope, current program, documents, constraints, deliverable, points to confirm). You can read and edit it before sending. It does not call the AI and works without a key.

![Structured brief](docs/screenshots/17-structured-brief.png)

### Format references (your software version)

The exact file structure depends on the vendor software version, and we cannot check every version. Import a small **real export from your version** (an L5X from Studio 5000, a PLCopen XML from Machine Expert, an SCL source from TIA Portal) as a *format reference*. AutoLogik analyses it (header, schema/software revision, export options, element and attribute structure, sample elements), reuses the L5X header values in its exports, shows a **comparison** between what it generates and what your software wrote, and passes the summary to the AI as context. Only the analysis is stored, not the file. The reference does not make the exporter rewrite its own structure: differences are reported so you can test them, not silently fixed.

### Manual edits after the AI

Not happy with what the AI produced? Everything stays editable: the code editor, tags, AOI parameters, and in the ladder preview each rung can be moved, edited (with its comment), deleted, or added with the buttons on its header. The preview updates immediately; AI proposals can be undone.

![Manual rung editing](docs/screenshots/16-manual-edit.png)

### Ladder simulator

Works on ladder, FBD and structured text (ST/SCL, so Siemens and Schneider programs too), including your own AOIs / function blocks with their internal state. Force inputs, watch the power flow turn green, and see timers and counters advance (a simplified scan model, not a controller emulator — see [compatibility notes](docs/compatibility.md)).

![Ladder simulator](docs/screenshots/14-simulator.png)

**Test scenarios**: write `set` / `wait` / `expect` steps, run them against your ladder, and get pass/fail per check plus a timing diagram.

![Test scenario with timing diagram](docs/screenshots/15-scenario.png)

### Version history and I/O list import

| Version history | I/O list import |
|---|---|
| ![Version history with diff](docs/screenshots/12-versions.png) | ![I/O list import preview](docs/screenshots/13-io-import.png) |

### Tags, validation and export

| Tags | Validation | Export |
|---|---|---|
| ![Tags](docs/screenshots/02-tags.png) | ![Validation](docs/screenshots/03-validation.png) | ![Export](docs/screenshots/04-export.png) |

The interface is currently in French.

## AI providers

| Provider | Notes |
|---|---|
| Ollama | Local, `http://localhost:11434`, for example `ollama pull qwen2.5-coder` |
| OpenAI / Gemini / OpenRouter | API key, OpenAI-compatible API |
| Anthropic | API key, `/v1/messages` |
| OpenAI-compatible | LM Studio, vLLM, your own server |

The model produces a neutral JSON representation (tags, routines, AOIs). **Deterministic exporters** write the vendor files, which is far more reliable than asking a model to write proprietary XML. An invalid proposal is repaired automatically (up to two attempts). The API key is stored unencrypted in the local database and excluded from backups.

## Documentation and contributing

- **Formats and compatibility:** [what is validated, what is not, known limits](docs/compatibility.md)
- **Contribute:** [CONTRIBUTING.md](CONTRIBUTING.md). Reports of failed imports with a reference export are the most valuable.
- **Security:** [SECURITY.md](SECURITY.md)
- **Architecture:** `backend/` (FastAPI, SQLAlchemy on SQLite), `backend/plc/` (representation, parsers, validation, analysis, exporters), `backend/ai/` (providers, generation, review), `frontend/` (React, Vite, Tailwind), `desktop.py` and `build_exe.py` (window and PyInstaller exe). Tests: `pip install -r requirements-dev.txt && python -m pytest`.

Roadmap: validate the formats with real exports, native ladder for Siemens (LAD) and Schneider (LD), FBD import from L5X, API-key encryption with the Windows keychain, user-defined types and controller-scope tags.

## License

[GNU AGPL-3.0](LICENSE) (copyright 2026 AutoLogik contributors). You are free to use, study and modify AutoLogik, but any copy or modified version you distribute, or offer to users over a network, must stay under the same license with its complete source code available. Versions published before this change (v3.0.0 to v3.1.x) were released under the MIT license and remain available under it for those who received them. AutoLogik is not a substitute for the vendors' software or for a functional-safety validation; it comes with no warranty.
