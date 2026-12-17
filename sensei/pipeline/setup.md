# Setup

## Using it with your agent

Open the repository root in Codex and follow [WORKFLOW.md](../WORKFLOW.md). Work in one checkout for a shared model cache, ledger and approved library. To install a separate copy use `python sensei/scripts/install.py <project-folder> --agents-md` from a checkout outside the destination. Inspect `--dry-run` first for an existing installation. Legacy files and custom startup hooks in an older install need individual review.

## Prerequisites

- Python 3.11 or newer, Pillow, Git and Git LFS for large assets. Use `python -m pip install Pillow` in the intended Python environment.
- For direct Tripo, use Node.js 20+ and the official tripo-cli 0.7.2. With user approval install via `npm install -g tripo-cli@0.7.2`. The wrapper uses the npm entry point on Windows to avoid passing prompts through a shell. On Unix use the tripo binary on PATH.
- The full upstream scene workflow targets Blender 5.2+ with the Blender MCP extension. A manual Python console import needs no MCP connection. The Windows bootstrap starts Blender on demand. Check which file is open first and preserve any unsaved work.
- For UE5 use Python Editor Script Plugin and Editor Scripting Utilities. Run Nanite builds in the full editor with the Static Mesh Editor subsystem. The upstream remote helpers need Python remote execution on a trusted local network. Configure the environment’s scripts/ue_config.json and use a disposable pilot map before touching a production level. See [export instructions](../templates/environment/scripts/README.md).

## Machine setup

From PowerShell on a Codex workstation

```powershell
$env:TRIPO_CLIENT_APP='codex'
$env:TRIPO_DISTRIBUTION_CHANNEL='codex_plugin'
tripo --version
tripo doctor
python -m unittest discover -s tests -v
```

The tests are in the source checkout only. The free planner and local GLB path work before sign-in. For live work use `tripo login --region ov --yes` for an international account and authorize the device in the browser. Check doctor again. Keep account credentials outside the repository. Use [generated intake](generated-intake.md) for approved submissions.
