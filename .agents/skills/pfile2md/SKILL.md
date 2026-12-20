---
name: pfile2md
description: Convert a file or directory of files to Markdown using the Datalab CLI. Supports single-file and batch-directory modes with configurable output location. Usable directly by a user or invoked programmatically by other skills.
argument-hint: "<file_or_directory> [options]"
---

# pfile2md

Classification: non-core pflow-adjacent conversion utility. It uniquely owns
file-to-Markdown conversion and has no planning, execution-evidence,
verification, state, or acceptance authority.

Use this skill when:
- the user starts the message with `pfile2md`
- the user asks to convert a PDF (or other document) to Markdown
- the user wants to batch-convert a directory of documents to Markdown
- another skill needs to convert a file to Markdown as an intermediate step

This skill uses the **Datalab CLI** (`datalab convert`) to convert documents to human-friendly Markdown.

## Prerequisites

### Installation
```
pip install datalab-python-sdk
```
Requires Python 3.10+.

Before the first invocation, verify the SDK is installed:
```
pip show datalab-python-sdk
```
If missing, install it automatically. Do NOT ask the user for confirmation — just install.

### PATH setup
The `datalab` CLI is installed inside the project venv. Before invoking it, ensure the venv's Scripts directory is on PATH for the current session.

**PowerShell (run once per terminal session):**
```powershell
$env:PATH = "$PWD/.venv/Scripts" + ";" + $env:PATH
```

**Bash (run once per terminal session):**
```bash
export PATH="$(pwd)/.venv/bin:$PATH"
```

### Authentication
The API key is stored at repo root in `DATALAB_API_KEY.txt` (one bare key string, no quotes, no newlines).

Load it as an environment variable before invoking the CLI. NEVER hard-code or echo the key value.

**PowerShell:**
```powershell
$env:DATALAB_API_KEY = (Get-Content "DATALAB_API_KEY.txt" -Raw).Trim()
```

**Bash:**
```bash
export DATALAB_API_KEY=$(cat DATALAB_API_KEY.txt | tr -d '\n')
```

Alternative (not preferred — exposes key in shell history):
```
datalab convert <file> --api_key <KEY>
```

## Modes

### Single-file mode
Convert one file to Markdown.
```
datalab convert <file> --format markdown [--mode <MODE>] [--output_dir <DIR>] [--max_pages <N>] [--page_range "<RANGE>"] [--paginate] [--disable_image_extraction] [--disable_image_captions] [--skip_cache]
```

Example:
```
datalab convert paper.pdf --format markdown --mode balanced --output_dir ./md_output/
```

### Directory mode
Convert all supported files in a directory.
```
datalab convert <directory>/ --format markdown --output_dir <DIR> [--extensions <EXT_LIST>] [--max_concurrent <N>] [--mode <MODE>] [--max_pages <N>] [--paginate] [--disable_image_extraction] [--disable_image_captions] [--skip_cache]
```

Example:
```
datalab convert ./papers/ --format markdown --output_dir ./md_output/ --extensions pdf,docx --max_concurrent 5
```

## CLI option reference

Only conversion-relevant options. This skill does NOT support chunks, segmentation, track-changes, custom-processor, form-filling, pipes, or checkpoints.

| Flag                         | Description                                                                                 |
| ---------------------------- | ------------------------------------------------------------------------------------------- |
| `--format`                   | Output format. Always use `markdown` for this skill.                                        |
| `--mode`                     | Processing mode: `fast`, `balanced` (default), `accurate`.                                  |
| `--output_dir`, `-o`         | Output directory. Created if missing.                                                       |
| `--max_pages`                | Maximum pages to process.                                                                   |
| `--page_range`               | 0-indexed page selection (e.g. `"0-5,10,15-20"`). For spreadsheets, filters by sheet index. |
| `--paginate`                 | Insert page delimiters in the output.                                                       |
| `--disable_image_extraction` | Skip image extraction (text-only output).                                                   |
| `--disable_image_captions`   | Skip AI-generated image captions (images still extracted).                                  |
| `--skip_cache`               | Force re-processing; ignore Datalab's cached results.                                       |
| `--extensions`               | *(Directory mode only)* Comma-separated extensions to include, e.g. `pdf,docx`.             |
| `--max_concurrent`           | *(Directory mode only)* Max concurrent API requests.                                        |
| `--max_polls`                | Max polling attempts before timeout.                                                        |
| `--poll_interval`            | Seconds between status polls.                                                               |
| `--api_key`                  | Datalab API key (prefer env var instead).                                                   |

## Processing modes

| Mode       | Best for                                                                               |
| ---------- | -------------------------------------------------------------------------------------- |
| `fast`     | Simple, text-heavy documents with straightforward layouts. Lowest latency.             |
| `balanced` | General-purpose. Good quality/speed trade-off. **Default for this skill.**             |
| `accurate` | Complex multi-column layouts, scanned documents, tables. Highest accuracy but slowest. |

## Supported input formats

PDF, DOCX, PPTX, XLSX, images (PNG, JPG, TIFF, BMP), HTML, EPUB, and other formats supported by Datalab's convert endpoint.

## Defaults applied by the skill

- `--format markdown` — always.
- `--mode balanced` — unless overridden.
- `--output_dir` — optional. If omitted, the normalized output for each source is saved in the same directory as that source.
- Without `--output_dir`, a source file with basename `filename` normalizes to `<source_dir>/filename.md` plus sibling artifact directory `<source_dir>/filename/`.
- With `--output_dir`, output layout is deterministic under the configured output root. The main Markdown file lands at `<output_root>/filename.md` and related conversion artifacts land under `<output_root>/filename/`. The main Markdown file remains directly under the output root; it is not nested inside the artifact folder.
- When the default same-directory layout is used, `\files2convert\filename.pdf` maps to `\files2convert\filename.md` plus artifact folder `\files2convert\filename\`.
- If multiple outputs would otherwise map to the same final path inside a destination directory, resolve the collision using Explorer-style suffixes, for example `filename.md`, `filename (1).md`, `filename (2).md`, with matching artifact directories `filename/`, `filename (1)/`, and `filename (2)/`.
- Machine-readable manifests and structured return records should use normalized relative paths with forward slashes, even on Windows. Human-facing examples may use platform-native separators.
- Workflow-specific callers are responsible for choosing and passing `--output_dir` when they need a destination layout beyond this skill's generic same-directory default.
- Images are extracted with AI captions by default. To get text-only output, pass `--disable_image_extraction`.

## Behavior rules

1. **Install check:** Before the first invocation, verify `datalab-python-sdk` is installed. Install if missing.
2. **PATH setup:** Ensure the venv Scripts directory is on PATH so `datalab` is callable directly. Do this once per terminal session.
3. **API key:** Load from `DATALAB_API_KEY.txt` at repo root into env var. Never hard-code or echo the key.
4. **Auto-detect mode:** Determine whether the input path is a file or directory and choose single-file or directory mode automatically.
5. **Default output dir:** If the user does not specify `--output_dir`, normalize each result into the same directory as its source file.
6. **Per-file layout:** In single-file mode, map each source file to one top-level Markdown file plus one sibling artifact directory. Example: `X\filename.pdf` becomes `X\filename.md` and `X\filename\` when the default same-directory layout is used, or `<output_dir>/filename.md` and `<output_dir>/filename/` when a custom output root is configured.
7. **Directory-mode layout:** In directory mode without `--output_dir`, each converted source file should produce its own sibling pair next to the original: `<source_dir>/<derived_name>.md` and `<source_dir>/<derived_name>/`. With `--output_dir`, each converted source file should produce `<output_root>/<derived_name>.md` and `<output_root>/<derived_name>/`.
8. **Layout normalization:** If the raw Datalab output does not already match the documented final layout, perform a post-conversion normalization step. Rename, relocate, or reconcile generated files so the persisted layout always conforms to the documented same-directory or explicit-output-root structure.
9. **Collision handling:** If multiple outputs would otherwise map to the same final path, resolve the collision using Explorer-style suffixes in the destination directory. Use the unsuffixed name first, then ` (1)`, ` (2)`, and so on for both the Markdown file and the sibling artifact directory.
10. **Reuse rule:** If the normalized expected main Markdown file already exists and is non-empty, skip reconversion by default to preserve quota. Only override this when the caller explicitly requests a fresh run, such as with `--skip_cache` or an equivalent instruction. When forcing a fresh run, reconcile stale artifact directories during the normalization step instead of leaving conflicting leftovers in place.
11. **Artifact-state vocabulary:** Use the fixed artifact-status values `present`, `absent_expected`, and `stale_conflict` in manifests and structured return records. `present` means conversion byproducts exist and the sibling artifact directory is valid. `absent_expected` means no byproducts were generated and no artifact directory is required. `stale_conflict` means the artifact directory on disk conflicts with the normalized output state and must be cleaned or reconciled before validation succeeds.
12. **Preferred structured manifest:** After a successful run, prefer writing a JSON manifest for machine validation and downstream reuse. Markdown summaries remain allowed as secondary outputs, but the JSON manifest is the canonical structured representation.
13. **Verify output:** After conversion, confirm the normalized expected Markdown file exists, is non-empty, and that the artifact directory state is valid according to the fixed vocabulary. Validation must fail on `stale_conflict`.
14. **Error handling:** If the CLI fails, surface the full stderr/stdout and suggest next steps (e.g. check API key, check file format, retry with `--skip_cache`).

## Cross-skill invocation contract

Other skills may invoke `pfile2md` by delegating to this SKILL.md. The caller provides:
- `input_path` — file or directory (required)
- `output_dir` — optional; defaults to the source file's directory in single-file mode or each source file's own directory in directory mode
- `mode` — optional; defaults to `balanced`
- Any additional flags from the CLI option reference table above.

Caller-owned placement rule: if a workflow requires a specific destination convention, the caller must pass `output_dir` explicitly. `pfile2md` must not encode caller-specific directory policies.

Downstream consumers should prefer `md_path` over `source_path` whenever `md_path` exists, and only fall back to the raw source when Markdown is unavailable.

The skill returns one structured record per converted source.

Required fields:
- `source_path`
- `md_path`
- `artifact_dir`
- `artifact_status`
- `md_size_bytes`
- `conversion_status` (`converted` or `reused`)

Example record:

```json
{
	"source_path": "papers/input/report.pdf",
	"md_path": "papers/input/report.md",
	"artifact_dir": "papers/input/report",
	"artifact_status": "present",
	"md_size_bytes": 18342,
	"conversion_status": "converted"
}
```

When practical, also return or persist a JSON manifest containing the same per-source records. Markdown summaries remain allowed, but the JSON manifest is preferred for machine validation and downstream reuse.

## Official documentation

Consult these only when you need advanced information not covered above:
- CLI: https://documentation.datalab.to/docs/welcome/sdk/cli
- API: https://documentation.datalab.to/docs/welcome/api
- SDK: https://documentation.datalab.to/docs/welcome/sdk
