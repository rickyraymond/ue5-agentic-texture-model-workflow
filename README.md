# Seia · Tripo environment workflow

Build and review Blender environments in Codex and prepare them for Unreal Engine 5. The same checkout can serve **Cultivar 2095**, **Superbound Academy** and **Blackline**. It keeps a separate credit budget for each environment and shares a local cache and approved asset library.

This fork uses Tripo directly for text or image to textured GLB. A local provider accepts existing licensed PBR models offline. Blender handles procedural and baked materials for modelled props and tileable surfaces. No Marso account, relay or Unreal plugin is required.

## Start in Codex

Clone this repository, open its root in Codex and follow [setup](sensei/pipeline/setup.md). Give the agent a reference image and a project name, or start with a free plan.

Keep project work separate from this public workflow. Each folder under `environments/` is ignored by Git so that references, briefs, handoff logs and generated art stay local. Back up those folders privately. Before pushing, check `git diff --cached` for project details, especially in the tracked `library/index.json`.

```powershell
python sensei/scripts/seia.py init greenhouse --project cultivar2095
python sensei/scripts/seia.py plan greenhouse --asset valve_v01 --prompt "worn brass greenhouse pressure valve"
python sensei/scripts/seia.py cost greenhouse
```

Each new environment starts with **zero spend permitted**. Set the provider, model, face limit, license evidence and cap in `environments/<id>/seia.json`. The approval hash binds each run to a reviewed plan. Estimates are checked before submission. The ledger records actual reported credits and holds unresolved requests. It cannot enforce a hard cap on the provider account or on other checkouts.

| Stage | Where to look |
| --- | --- |
| Review the scene and route assets | [Agent instructions](sensei/WORKFLOW.md) and [phase guide](sensei/pipeline/PIPELINE.md) |
| Plan, approve, recover or reuse a model | [Intake and cost controls](sensei/pipeline/generated-intake.md) |
| Inspect materials and import the model | [PBR validator](sensei/scripts/seia_pbr.py) and [Blender importer](sensei/scripts/blender/seia_import.py) |
| Prepare Unreal materials and Nanite | [Export guide](sensei/templates/environment/scripts/README.md) |
| Browse the workflow | Open [the self-contained graph](sensei/pipeline/workflow-graph.html) locally |
| Verify the checkout | `python -m unittest discover -s tests -v` and `python sensei/scripts/check_public.py --quiet` |

Tripo native PBR is not a drop-in replacement for proprietary material synthesis. The [comparison protocol](sensei/pipeline/generated-intake.md#comparing-materials) uses the same mesh, UVs, lighting and exposure for both samples. No paid quality comparison is included.

## Origin and license

Adapted from [UnrealSensei’s Sensei Environment Workflow](https://github.com/UnrealSensei/sensei-environment-workflow/tree/612009b5d1af768343bd15bdbdbe33f24f23d8ce) under the [MIT license](LICENSE). The sensei-upstream branch preserves the source snapshot. Git history was converted from SHA-1 to SHA-256 for this repository, so object IDs differ. No automatic upstream synchronization is configured.

The software license does not determine asset rights. Record the applicable [Tripo developer terms](https://developers.tripo3d.ai/en/terms), input permissions and any third-party license before publishing assets.
