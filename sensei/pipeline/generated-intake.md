# Generated-asset intake

## Before generating

Use Python 3.11+ with Pillow. Run from the root of the checkout or installed project. A single checkout shares the cache across all three games. Each environment ID has its own lifetime credit budget and one target project. Keep IDs unique across games.

```powershell
python sensei/scripts/seia.py init greenhouse --project cultivar2095
python sensei/scripts/seia.py init courtyard --project superbound-academy
python sensei/scripts/seia.py init night_market --project blackline
python sensei/scripts/seia.py plan greenhouse --asset valve_v01 --prompt "worn brass greenhouse pressure valve"
python sensei/scripts/seia.py cost greenhouse
```

The template creates a zero-credit cap. In the environment's `seia.json`, choose the provider, set the approved budget in whole Tripo credits, and record the source, applicable license terms and review status. For references, include the input owner and permission evidence. Keep commercial clearance pending until verified. License metadata documents the review and grants no rights.

- **tripo** accepts one prompt or one local PNG, JPEG or WebP. The CLI chooses the model when model is auto. Set face_limit to 10000 or 20000 for a lighter prop and inspect the actual model in the plan. The default is 40000. Explicit aliases are listed in [settings](settings.md). One paid operation produces a textured GLB. No extra conversion is purchased.
- **local** accepts an existing self-contained GLB. Replace the default source and terms with the actual author and license before intake. This also works offline.
- **Scripted modelling** uses Blender for reusable structural parts and exact mechanisms. Apply approved maps or bake procedural masks locally. Use seam-tested tileable textures for large surfaces. Native Tripo PBR covers generated models. It does not reproduce proprietary tile synthesis or mesh repainting.

Check the shared library first. Use an isolated, uncropped prop reference with neutral light if available. For image input replace the prompt option with `--image environments/greenhouse/refs/props/valve.png`. Use only files the user chose to send. Inspect the plan, including pending uploads, alias, dated model, steps, parameters, warnings, output location and estimated credits. Show these to the user. Wait for explicit approval before any paid run. A positive budget alone never authorizes a purchase.

```powershell
python sensei/scripts/seia.py run greenhouse --asset valve_v01 --prompt "worn brass greenhouse pressure valve" --approve <reviewed-plan-hash>
python sensei/scripts/seia.py validate environments/greenhouse/generated/valve_v01/model.glb
```

Use the approval value from the latest plan. It binds the inputs and cost to that plan. It is a change detector, not authentication. For local imports plan and run with `--glb path/to/file.glb`. Use a fresh versioned asset ID to protect earlier results. Identical requests with matching license metadata reuse a hash-checked GLB. Reusing an asset never grants permission to distribute it in another game.

## Spending and recovery

The local ledger in `.seia/ledger.json` reserves the estimated credits before calling the CLI. The rate table in seia.py covers standard single-candidate PBR jobs for the pinned CLI. Check pricing before authorizing work and update RATES when necessary. Unknown versions fail closed. A provider price change can exceed an estimate. This is a local submission limit, not a provider-side billing guarantee. Independent checkouts and jobs outside Seia have separate accounting.

Actual credits come from the final CLI receipt. Even an asset rejected by validation can be billed. If an operation times out, check Tripo history and usage before trying again. Do not resubmit an uncertain task. Use the job ID from `cost` to reconcile a pending charge only after confirming that the process has exited and verifying the amount. Include a support or task reference as evidence.

```powershell
python sensei/scripts/seia.py reconcile greenhouse --job <job-id> --credits <verified-amount> --evidence <task-reference>
```

Recover any completed GLB using the original task and import it through local with the original receipt linked. Reconciliation updates the accounting only. If interrupted while writing the ledger, verify no jobs are running before removing a stale empty `.seia/lock` directory. Back up the private ledger, cache and generated folders together. They are ignored by Git. Never put keys, signed download links or private account details in the library.

## After import

Read `generated/<asset>/record.json` and inspect the preview under raw. The gate requires triangle geometry, normals, UVs and decodable embedded RGB(A) maps for base colour, normal and packed roughness (green) / metallic (blue) on every used material. Rejecting a constant factor is deliberate for this full-map workflow. Inspect values, seams and artistic quality visually. The structural gate cannot judge them.

Save a working file under the environment's blend folder. In Blender's Python console, with the absolute project path substituted, run

```python
import sys
sys.path.insert(0, r"<project>/sensei/scripts/blender")
from seia_import import import_asset
report = import_asset("valve_v01", metres=0.18, axis="z")
print(report)
```

The importer verifies the receipt and hash, preserves a hidden source, scales a working copy in metres and externalizes the original and tier textures. Review intake.json, the UV report, the PBR and wireframe views, and asset_review.raw_vs_final. A fragmented or overlapping UV report blocks approval until repaired. For multi-object sources, stage the pieces manually in Blender and preserve their shared transforms. Repair local defects on a copy before considering another paid job.

Record the job ID, SHA-256, license evidence, review decision, route and credit total in manifest.md. Recheck rights before publishing approved masters. For the Unreal pilot, set scripts/ue_config.json, follow [the export steps](../templates/environment/scripts/README.md), verify base colour in sRGB, linear packed maps, and one green flip for OpenGL normal maps. Check the M_RS_* route and Nanite triangle data in Unreal. Glass, translucent meshes, decals and near-clip exceptions stay on classic rendering.

## When to model instead

Use Blender for precise dimensions, moving parts, simple profiles and repeated modules. A failed generation does not authorize a retry. Review the modelled fallback when repair time exceeds the value of another attempt.

## Comparing materials

For a fair comparison, use a licensed alternate material on a copy of the same mesh with identical UVs, texel density, camera, exposure and lights. Keep a neutral-light view and an in-scene close-up. Compare seams, baked shadows, roughness response, normal direction and repair minutes. Log actual credits and manual work with the screenshots. Leave the comparison open if no alternate sample is available.
