# Environment pipeline

The phase-by-phase guide for any environment. The summary and routing rule are in [../WORKFLOW.md](../WORKFLOW.md). **The environment's reference image (`refs/reference.png`) is the target; every check compares it with a render from `cam_reference`.** Each phase ends with a saved, versioned `.blend` and an updated `manifest.md` / `log.md`.

**When the goal is a modular kit, not a matched scene** (⚙ `goal: kit-first`), the images are only guides and the phases below are replaced by [Kit-first](#kit-first-modular-assets-as-the-goal--goal-kit-first).

**User reviews (⚙ `review_mode`):** at every review point, send the renders. With `stop-all` (default), wait for approval before the next phase; with `never-stop` (test mode), continue and fold feedback in when it arrives. Effective settings: [settings.md](settings.md) plus the brief's overrides.

## Approval locks

Once a part of the scene passes its gate, it's **locked**: later work doesn't change it unless the user asks for that specific change. This stops approved work drifting through side effects, such as a chair fix that also dims the key light or nudges the exposure.

| Lock | Set when | Covers |
| --- | --- | --- |
| **Reference** | Phase 0: at once for the user's own picture; user approval for one the agent generated | `refs/reference.png` and the brief's target |
| **Camera** | Phase 1, layout matched | `cam_reference`: transform, lens, sensor, resolution and aspect |
| **Composition** | Phase 2b, user approval of the grey layout | The base structure, plus each asset type's target dimensions, count and blockout positions |
| **Assets** | Phase 4 asset pass, user approval (per asset type) | Each approved type's geometry, plus its materials if they were part of what was approved |
| **Materials** | Phase 7 dressed-scene gate | Every material, texture map and `appearance-brief.md` |
| **Dressing** | Phase 7 dressed-scene gate | Placement and density of everything in the scene |
| **Lighting** | Phase 8, user approval of the lit scene | Lights, world/sky, backdrop strengths, exposure, view transform and look, atmosphere, grade, and the render settings that change the look |

1. **Record each lock** in `brief.md` ("Locks"): date, `.blend` version and the comparison image that shows the approved state (its **evidence render**). Approved asset types are also marked `locked <date>` in the manifest's Notes. Locks carry across sessions.
2. **A request unlocks only what it names, and needs no confirmation round for that.** The user asking for the change *is* the unlock. "Fix the chair" opens the chair asset type, not the lighting, the camera or the other assets. Work that touches no locked part (naming, UV audits, intake, export copies, assets not yet approved) carries on as normal.
3. **If the right fix needs a locked part, say so before doing it.** For example, the chair only looks wrong because the key light is wrong. With `review_mode: stop-all`, ask and wait. With `never-stop`, make the change, log it and flag it at the next review point. Never work around a lock by changing something else to compensate, such as retuning a locked material to hide a lighting problem.
4. **Prove nothing else moved.** After any change made while locks are set, re-render the comparison from `cam_reference` and check it against the evidence render of each lock the change could affect (plus a close-up where the change is local). Any difference outside the requested change is drift: undo it.
   The per-object check (below) makes this measurable: run `compare_objects()` before and after, and any group that moved without being part of the request is drift.
5. **Log every change to a locked part** in `log.md` (which lock, what changed, why, who asked) with before/after images, then update that lock's version and evidence render in `brief.md`.
6. **Lighting changes after the lock reach Unreal.** Update the recorded lighting setup in `brief.md` and include the change in the next Unreal batch sync.

## Per-object check

Whole-frame numbers and single patches can agree with the reference while the picture still looks wrong (a chair's sampled patch can match to 2 levels and the frame average be close, while the curtains, keyboard and window trim are all clearly darker and warmer). So every comparison gate from the dressed scene on also judges **whole objects**:

1. **Groups:** list the main object groups in `environments/<id>/scripts/object_groups.json` (`{"group": ["object-name prefix", …]}`), one per asset type or surface that reads as one thing (each structural surface, each trim or frame, each soft furnishing, each prop type). Write it at the proxy blockout; extend it as assets arrive.
2. **Measure:** `compare_objects(label, render_path)` from [../scripts/blender/object_compare.py](../scripts/blender/object_compare.py). It renders a flat object-ID mask from `cam_reference`, lays it over the reference too (the camera is matched, so outlines line up within a few pixels; the mask is eroded so edges don't mix in the background), and compares each group's mean colour (ΔE), lightness range (10th/50th/90th percentile), chroma and hue. Flags: `differs`, `check`, `ok`. It writes `renders/compare/<label>_objects.md`, `.json`, `_objects_sheet.webp` (reference | scene crop per group, worst first) and `_idmask.png`.
3. **Read:** look at the crop sheet and **native-resolution crops** of each object (not only the reduced side-by-side: a downscaled view can make a mid-toned object in shade look much lighter than it is) and fill the table's **Read** column for every main object: what the reference shows → what ours shows, in plain words (shape, colour, brightness, material, size). Numbers flag; the read decides.
4. **Gate:** a mismatch in the read blocks the gate even when the numbers say `ok`. A `differs` flag the read explains (mask misaligned because the shapes differ, a deliberate change such as an unbranded screen) is noted with its reason, not fixed.
5. **Fix at the cause:** if many neutral-coloured objects (whites, greys, unpainted plaster or stone) shift the same way, the light or the grade is wrong: fix it there ([lighting.md](lighting.md)), and remove earlier per-material tints that were compensating for it. Only one object off means that object's material, model or placement.
6. **Log** the table's summary in `log.md` and keep the files in `renders/compare/`.

## Geometry checks

Inside-out boxes from a shared helper and Z-fighting between two members can both go unnoticed through several phases. Run both checks at **every gate from the base layout on** (base layout, proxy blockout, asset pass, dressed scene, expansions, final) and before any engine export, on the whole scene, not only what `cam_reference` sees:

1. **Normals:** `audit_normals.fix(modelled())` then `audit_normals.gate(modelled())`. The gate also runs `facing_surfaces()`: an open flat mesh (banner, sign, decal, cut-out board) whose faces point into the wall it hangs on fails, because Unreal culls it; flip it with `flip_plane()` or tag its material `two_sided`. The gate also runs `topology()` (adopted from EL4CTEO/blender-skills' asset QA): **degenerate faces, zero-length edges and non-manifold edges** (three or more faces on one edge) fail, because they have no reliable normal and break tangents in Unreal; `fix_topology()` dissolves the degenerate ones and deletes wire edges and loose vertices (listed, not blocking); non-manifold edges get a look by hand. `modelled()` takes every non-generated mesh. Generated and local texture work meshes get a back-face-culled render instead (`cull_previews(True)`, then look). Materials of the **alpha-card and single-plane class** ([material classes](#material-classes): foliage and flame cards, soot and decal planes, single-plane glass panes) keep culling off and carry `two_sided`; every other material keeps culling on.
2. **Coplanar faces:** `coplanar_check.check()`. Fix design overlaps by hand (trim the slab, end the member inside the other); then `resolve()` for flush joints (2 mm recess; thin parts skipped; instances of one mesh shifted) and `check()` again until **0 exposed**. Buried overlaps may stay. The check also compares **loose parts inside one mesh** (once per mesh datablock; generated meshes and camera-invisible helpers skipped): crossing strips or joined boards whose faces share a plane Z-fight like two objects and gate the same way, but `resolve()` leaves them to the builder (trim or recess one part there). **Back-to-back faces** inside one mesh (boxes glued face to face) are listed under `back_to_back`, never blocking: hidden, but wasted triangles.
3. **Material classes:** `material_class_check.gate()` ([details](#material-classes)). Read its warnings too.
   - **Wood grain:** `wood_grain_check.gate()`. Boards and grain run along the long side of each wooden piece (every loose part of a mesh with a tileable wood material; the direction the grain runs in the swatch is measured from the image, `image_grain_axis()`, and can be overridden with the material property `grain_image_axis`). Square pieces (longest under 1.15 × the next side) are skipped. The gate also fails on a **rotated tile Mapping node**, because Unreal's tile parents take Tiling and Offset only and would drop the turn. Fix in this order: `bake_mapping_rotation()` (moves the turn into the UVs; the Blender render stays the same), then `fix()` (re-projects the wood UV layer per piece along its own main axis, so diagonal braces and spokes follow their length). Where the reference really shows boards across a piece, set `grain_axis` and `grain_reason` on the object (listed as exempt). Builders that lay wood tiles end with both fixes, and the Unreal exporters refuse a rotated Mapping node.
4. **A check that checked nothing fails.** `audit_normals.gate()`, `coplanar_check.gate()`, `material_class_check.gate()` and `kit_check.gate()` raise, and `validate_placement()` returns `ok: False`, when they found nothing to check. Otherwise a normals gate that checks no meshes passes phase after phase while hundreds of meshes are inside out. Still read how many things a check covered: a count far below the scene's is the same fault. (`wood_grain_check` may check 0 pieces in a scene without tiled wood.)
5. Any new mesh helper (a box, lathe or loft builder) is audited on its first use, before anything is built with it.

A gate isn't passed while any of these checks hasn't run or fails. Builders that rebuild geometry end by running both.

## Review pass

How the agent reviews its own work, or a subagent's, before a user review point (background in [lessons.md](lessons.md)).

1. **Ask two questions, in two separate looks.** First: is it correct and complete against the reference and the manifest? Second: does it hold up enlarged, at native resolution and at about 4× on the main objects, from `cam_reference` and from the close-up and low-angle views? The second look finds what the first can't; in one large AI-built scene it found 103 problems in work the first look had passed.
2. **Go through the defects that keep coming back.** In that scene the same five accounted for most findings, and they apply to any scene:
   - **Identical copies:** repeats with the same rotation, colour and wear side by side.
   - **Glowing surfaces too bright:** screens, signs and lamps brighter than the reference shows them, or brighter than the brightest directly lit surface when the reference doesn't show that.
   - **Flat faces and opaque glass:** openings with no depth (windows and doors flush with the wall), glass that reads as a painted panel.
   - **Tone separation lost:** neighbouring surfaces that are distinct in the reference merging into one value.
   - **Ageing too even:** the same amount of dirt and wear everywhere, where the reference has it in corners, at the floor and where hands and feet go.
3. **Write each finding so it can be checked:** *Where* (object and view), *What* (what the reference shows against what ours shows), *Fix* (the change, at the cause), *Check* (a condition that can be tested, with a number where one exists: "the lamp shade's median lightness within 10 of the reference crop", "0 intersections reported").
4. **Say what was covered.** End the review with two lists: **Checked and found right**, and **Not checked** (with the reason). An empty findings list with no coverage lists isn't a pass.
5. **A report isn't evidence.** A subagent's or an earlier session's statement that something was built, placed or counted is checked against the scene before it is repeated (see the manifest reconciliation in [phase 7](#7-dress)).

### When reviews repeat (critic loops)

This applies to any loop of review, fix and render again: a critic agent, the agent's own rounds, lighting iterations (background in [lessons.md](lessons.md)). The critic stays independent and sees only the reference and the render. These rules are for the agent acting on what it says.

1. **A finding is advice, not an order.** Measure it on the frame before changing anything (crop pair, sample boxes, colour clusters; the critic lessons in [lessons.md](lessons.md)). Act on what measures; log the rest as *not confirmed*.
2. **Record every round** with `python sensei/scripts/review_ledger.py <env> round --label <label> --error <number> --change <key>:<+|->`. The error is the one number the environment tracks (lower is better, named once with `--metric`): the sample-box error, or the per-object check's. Each change gets a key (`oak_albedo.warmth`, `wall_tile.course_height`) and a direction, and the same property always uses the same key.
3. **Don't flip-flop: ask with an A/B.** Before a change, run `review_ledger.py <env> check --change <key>:<dir>`. If the change would undo an earlier one (same key, opposite direction), or two critics ask for opposite things, don't make it. Render the current state (A) and the change (B) from the same view, side by side, keep A, and send the pair to the user. With `never-stop`, carry on with the other findings in the meantime.
4. **Stop at the plateau** (⚙ `review_plateau`, default `5%/3`). When `check` reports `stop`, end the loop: write what still differs in `log.md`, send the latest comparison, and wait for the user's word before another round. This is "near enough" ([lighting.md](lighting.md)) as a rule the script checks.
5. **A locked part never changes on a critic's word**, only on the user's ([approval locks](#approval-locks)).

---

## 0. Reference & brief

1. Run seia.py init with the environment ID and project. Set active_environment in .claude/blender-bootstrap.json when using the launcher.
2. **Establish the reference image**, the single image the scene must match, in the environment's ⚙ `style` (default photoreal). Where it comes from is ⚙ `reference_source`:
   - If the user supplies one (a photo, concept art, or an image from any AI), use it.
   - If the starting point is an **existing Blender scene** with no original image (`reference_source: blender-scene`), a render of that scene is the reference: follow [0b](#0b-adopting-an-existing-blender-scene--reference_source-blender-scene) instead of the rest of this list.
   - Otherwise prepare a concept with an available image tool and obtain user approval before matching it.
   - Save it as `refs/reference.png` (keep the originals and alternatives as `refs/concept_*.png`).
3. Put any supporting images in `refs/`. In `refs/README.md`, give each one a role: **proportion/layout**, **construction**, **material**, **lighting/mood** or **prop**. The reference image always governs; supporting images only fill gaps.
4. Fill `brief.md` from the reference: what it shows, setting and story, real-world scale (footprint, heights) with stated assumptions, the main structure, the viewing distances visible in it, and anything the brief adds beyond the reference (extra cameras, lighting variants, export target), plus budgets.
5. **User review, only when the agent generated the image** (picking one of the concepts is that review): show it with the brief summary and log the feedback. **A picture the user brings is the target as is**: no review; send the brief summary and go on.

**Done when:** the reference image and brief are agreed. Set the **reference lock**.

## 0b. Adopting an existing Blender scene (⚙ `reference_source: blender-scene`)

For a scene that already exists in Blender (built elsewhere, by another pipeline or team, or by us without an original image). The scene itself is the target: a render of it becomes `refs/reference.png`, and everything downstream, including generations and the Unreal build, is matched to it. The rest of the pipeline still applies; this section says what changes.

1. **Never work in the source file.** Copy the `.blend` (and the textures it references) into `environments/<env-id>/`: the original goes to `source/` untouched, the working copy becomes `blend/<env-id>_v001.blend`. Check that every texture still resolves from the copy (`bpy.data.images`, relative paths). Record the source path, author and date in `brief.md` and `log.md`.
2. **Pick the reference camera.** The user names the camera (or confirms the scene's active camera). Run `setup_reference_camera()` and copy that camera's transform, lens, sensor, shift and clip values onto `cam_reference` (keep the source camera, renamed into `70_Cameras`), with the render resolution set to the source scene's.
3. **Render the reference.** Render `cam_reference` with the scene's own lighting and render settings as a Cycles final through the background render queue (`save_render_snapshot` → `render_queue.py --mode still`), not the live session. Save it as `refs/reference.png`. Any renders the scene came with go to `refs/` as supporting images. If the user wants more than one view to be matched, render each from its own camera as supporting references and list the cameras in the brief.
4. **Inventory instead of decomposing.** Walk the collections and list every object that renders from `cam_reference` or is in the set. Map the source collections to the standard ones (`00_Layout` … `90_Archive`) and record the mapping in `brief.md`. Group repeats by shared mesh data into asset types, as phase 2 does. Mark each type `adopted` in `manifest.md` with its source name, dims, poly count and material source (generated, procedural, image). Masters, test objects, spare cameras and hidden helpers go to `90_Archive` (excluded from render and export), not deleted.
5. **Fill `brief.md` from the scene,** not from estimates: the real dimensions and camera values come from the scene data. Note what the source got wrong compared with our rules (scale, names, normals, open set, missing PBR maps).
6. **User review** of the reference render, the camera and the brief, as for any reference. On approval, set the **reference** and **camera** locks. The **composition** lock is set too, with the reference render as its evidence: the existing layout is the composition.

**Then the phases run as audit and repair, not as a fresh build:**
- **1 Base layout:** keep the existing structure. Check real scale (unit scale 1.0, a door or counter at plausible height), outward normals (`audit_normals`) and the set closure (⚙ `coverage`); add plain closure only where light leaks.
- **2 Decompose:** done by the inventory above. Route only what's missing or broken: assets the user wants replaced, asset types that fail the asset pass, or objects the brief adds.
- **2b Proxy blockout:** skipped for adopted assets (their geometry is the proxy). New assets still get a proxy first.
- **4 Build assets** Review adopted meshes and preserve approved geometry, UVs and materials.
- **5 Materials** Keep valid PBR maps and record any necessary local bakes.
- **7 Dress:** confirm placement with `validate_placement` (0 unexplained issues) and the per-object check against the reference render. Nothing is re-dressed unless it fails.
- **8 Light:** the scene's own lighting is the starting point and is what produced the reference, so it matches by definition. Record it in `brief.md` (sources, colours, intensities, exposure) so phase 9 can rebuild it, then set the **lighting** lock. Change it only when the user asks.
- **9 Unreal:** unchanged. The final Blender render, normally the reference render itself, is the target the Unreal build is matched to.

**Done when:** the working copy, `refs/reference.png`, `cam_reference`, the inventory in `manifest.md` and the brief exist and the user has approved the reference render. The audit findings are logged in `log.md`.

## 1. Base layout & reference camera

1. Confirm the open file is this environment's (`bpy.data.filepath`). If the bootstrap created it, the collections, scale figure and camera already exist; otherwise run `sensei/scripts/blender/setup_scene.py`.
2. **Reference camera:** run `setup_reference_camera("refs/reference.png")` from [../scripts/blender/reference_compare.py](../scripts/blender/reference_compare.py). It creates `cam_reference` with the reference as its background image and sets the render resolution to the reference's aspect ratio. Estimate the lens and camera height from the reference (vanishing points, horizon line, the known size of familiar objects), and record the values and assumptions in `brief.md`.
3. Write the **base structure** with Blender Python scripts (Blender asset rules), at real dimensions, using only what the reference needs. For example:
   - **Interiors:** walls with thickness, floor (as boards or tiles where visible), ceiling, openings, built-ins.
   - **Exteriors:** ground/terrain base, roads and kerbs, building masses and facades, large structures.
   Build separate objects where materials or reuse differ. Use a kit (Blender kit) only when the user asks for a kit or modular building; otherwise repeating structure is script-modelled with linked duplicates.

   **Close the set** (⚙ `coverage`, default `reference-only`): continue the walls, floor and ceiling out of frame and close the room behind the camera (exteriors: ground plus the masses behind the camera that would shadow, bounce or reflect), at plausible sizes, in plain structure with the matching basic materials. No light should leak in or escape through gaps, and bounce, shadows and reflections should behave like a real space. Put no props or detail outside the view, except what reflections show. Record the closure's sizes and assumptions in `brief.md`. Filling the unseen side with real content (`reverse` / `full`) happens only when the user asks.
4. Line the main lines up with the reference through `cam_reference`: adjust the camera (lens, height, angle) and the layout until they match. Then set the **camera lock**.
5. Run the first comparison: `compare_to_reference(label="layout_001")` in neutral grey clay.
6. **Place a provisional key light**: read the key light's direction, height and rough colour from the reference (shadow direction, where highlights sit; the first line of the lighting read in [lighting.md](lighting.md#1-read-the-reference)), write it in `brief.md` as provisional, and add `light_key_provisional` to `60_Lighting`. Every in-place look at a material or asset before phase 8 uses it: the pilot, the dressing comparisons, close-ups. A surface approved in direct light and then left in shade by the final light was approved under the wrong conditions (in one project a test bench lit from 261° and a final sun at 192° swapped the sunlit and shaded walls). Phase 8 refines this light; it isn't locked until then. The Asset reviews keep their own studio lighting.
7. Keep the scripts reproducible: save each builder script to `environments/<env-id>/scripts/` so the layout can be regenerated with changed dimensions.

**Done when:** the grey-clay comparison matches the reference's composition, proportions and scale, and the [geometry checks](#geometry-checks) pass.

## 2. Decompose → manifest

1. **Parse the whole reference first:** list every object visible in it (plus anything the brief adds) before routing anything.
2. **Dedupe:** objects that repeat (the same chair, crate, lamp, tree…) become **one asset type** with a count. It's built or generated **once** and then instanced (linked duplicates); intentional variations are noted as variants of that type.
3. **Check the shared library** (⚙ `library_reuse`, see [../library/README.md](../../library/README.md)): reuse types that already exist (as is, or as a restyled variant) and mark them `library` in the manifest.
4. Route only the remaining types. A dense scene can easily need dozens to 100+ types.
5. Check library/index.json for approved masters before planning generation.

For each type: `id`, `name`, `route` (`library` / `model` / `generate` / `generate+repair` / `split` / `set-piece` / `kit` (only on request) / `hybrid-bake` / `material`), `count`, `dims`, `material roles`, `view distance`, `status`. Apply the routing rule in WORKFLOW.md: **simple, precise or repeated → model** (including shapes spun from a profile and objects built from simple jointed parts); **detail-dense moulded, soft or clutter → generate**, except fine, airy organic forms, which generators return as solid lumps; readable text and flat artwork are never generated as meshes; split mixed objects (a modelled container with a generated organic part). Judge how hard the shape is, not the object's category. Fall back both ways when a route doesn't work.

**Done when:** everything visible in the reference has a route; clutter piles are listed as single generated objects.

## 2b. Proxy blockout

Proportions and composition are cheap to fix while everything is a box, so block the whole scene out **before** building or generating anything.

1. For every instance of every asset type, `add_proxy(asset_id, dims, location, rot_z_deg)` from [../scripts/blender/proxies.py](../scripts/blender/proxies.py): a grey box of the asset's real-world size, bottom-centre on its support, where the reference shows it. Repeats share the `asset_id`.
2. Compare with the reference from `cam_reference` (`compare_to_reference("blockout_###")`) and adjust sizes and positions until the boxes read like the reference's composition. Check close-ups and a low angle too.
3. Run `validate_placement(check=("05_Proxies",))`: no floating or sunk boxes.
4. Copy the final sizes and counts (`proxy_summary()`) into `manifest.md`. These become each asset's **target dimensions** for modelling and generation.

**Done when:** the box comparison matches the reference, the proxies pass validation and the [geometry checks](#geometry-checks), and every asset type has target dimensions. **User review (the grey layout):** send the box comparison from `cam_reference` with a close-up and a low angle; the user checks framing, scale and where everything sits before anything is built. On approval, set the **composition lock** (the camera lock is confirmed with it).


## 3. Pilot

Take **one modelled prop and one generated prop** all the way through (build → materials → placed → lit with a provisional light). Pick the two from the riskiest classes this scene actually has (its main [material classes](#material-classes) and its main routes). Check that the pipeline holds end to end: generator choice, intake scale, shader approach, render settings, the [geometry checks](#geometry-checks). Fix the approach, not just the asset. Record findings in `log.md` and `lessons.md`.

**Done when:** both pilot assets look right lit in place from `cam_reference`, a close-up and a low angle.

## 4. Build assets

Start generation early. Jobs are asynchronous, so model while they run.

**4a. Modelled assets.** Compare silhouette and landmarks, then check topology and UVs.
1. Blender reference: the asset's reference is a crop of `refs/reference.png` when it shows the object well enough, otherwise a found or generated level side/front view saved under `refs/props/`. Record the landmark, section and reach ratios in the manifest entry.
2. Model silhouette, gaps and moving parts. Check normals, dimensions and placement against the reference.
3. Unwrap a clean atlas with Blender and inspect seam placement, padding and overlap.
4. Use asset_review.py for the review pack and record defects.

**4b. Prop references.** Supply a clean, well-lit whole-object image in refs/props/ or describe the asset in text. Keep the background neutral and inspect for cropping and extra objects. For adopted geometry, render an isolated view.

**4c. Generation and PBR.** Follow [generated intake](generated-intake.md). Plan each asset, verify the source and cost, and wait for approval. Tripo returns a GLB with native PBR. The local provider accepts existing PBR GLBs. Preserve the raw file, job receipt and credit ledger. Inspect topology and maps before continuing.

**4d. Intake & review:** follow [generated-intake.md](generated-intake.md). Review every generated asset **as PBR and as wireframe**, and **against its raw import** (`asset_review.raw_vs_final`): silhouette, missing or duplicated features, fused parts, mushy detail, material errors.

**4e. Repair** (instead of regenerating):
- *Geometry:* rebuild broken functional or detail parts (grilles, dials, buttons, screens, hinges) as modelled geometry, keeping the body's UVs and normals. Delete the mushy faces and fit modelled replacements.
- *Materials* Use local masks on the working copy and preserve the original GLB.
- If a structural problem can't be repaired, switch the asset to the model route and log why.

**User review** Send comparison images and wireframes for the asset pass before proceeding.

**Place into the blockout:** for each finished asset type, `replace_proxies(asset_id, master)` swaps every proxy for a linked duplicate (bottom-centre on bottom-centre, proxy rotation) and flags size mismatches against the target dimensions. A mismatch is a finding: fix the asset's scale or revisit the proxy, don't hide it.

**Publish to the library:** once approved, save each reusable asset into `library/` with its thumbnail and `index.json` entry (see [../library/README.md](../../library/README.md)).

## 5. Materials

Chosen per material and recorded in the manifest. Three routes plus one combination (⚙ `modelled_material`, `surface_material`):

| Route | Use it for | Notes |
| --- | --- | --- |
| **Baked PBR** | Modelled props | Preserve non-overlapping UVs and record the texture license. |
| **Tileable PBR** | Flat structure | Use real-scale UVs and check seams. |
| **Procedural Blender shaders** (agent-written node trees) | Only where they're the better tool: **near-uniform materials** (the transparent, emissive and plain-metal [classes](#material-classes), rubber, flat paint: a few values, an image adds nothing); **patterns with exact dimensions** (tile grids with a set grout width, stripes, markings aligned to geometry); **variation** per instance, from geometry (edge wear, dirt in crevices) or over time; very large surfaces that must never repeat. | Fast and free. Record which parts are **masks** (wear, grime, edge, breakup) for the Unreal export. Near-uniform materials rebuild in Unreal as constants. |
| **Tile + breakup** | Large surfaces | Use a low-frequency variation mask. |

Match the surface at its closest planned view.

Use seamless materials for floors, counters and walls. Mark tile materials with `__tile__` for displacement checks.

**When a surface looks stretched, black or missing, open its texture image first**, before touching the shader or the UVs. The image shows the cause: a failed atlas (mostly black, the rest smeared), a map set that belongs to another mesh, or an atlas repeated by a Mapping node so its empty part tiles across the surface. Then fix that cause: a failed atlas on flat structure is replaced by a tileable (above); on an object it is rerun per the texture skill.

Bake adopted tints into a copy of the swatch when required and verify it in the reference light.

Use the delivered maps for generated props and check every material slot.

### Material classes

Some materials behave the same way wherever they appear, so their rules attach to the **class**, not to a named object: the rules stay generic. Record each material's class in the manifest; a material in one of these classes follows its row in every phase (build, intake, review, lighting, Unreal). The evidence behind each row is in [lessons.md](lessons.md).

| Class | Members (examples) | Blender | Check | Unreal |
| --- | --- | --- | --- | --- |
| **Transparent** | Glass, clear plastic, clear liquids, glazing, lenses. **Temporary rule: small glass props (bottles, drinking glasses, cups, jars; under about 0.6 m) are not in this class; they are made solid** (see below) | Procedural. **Thin panes** (one plane or a thin slab): Transparent BSDF mixed with Fresnel-weighted Glossy, which reads right in EEVEE (its refraction only sees light probes) and in Cycles. **Solid objects:** Principled transmission with a Transparent BSDF mixed in for shadow rays, or it blocks sun and sky (Cycles renders no caustics). Lights placed outside openings: `visible_camera` and `visible_glossy` off. | Doesn't read as a painted panel (review pass); sunlight still passes. Generated assets: **glass baked opaque** is rebuilt as its own part with this shader. | Translucent and **one-sided** on closed meshes (two-sided translucency can't sort its own faces); clear at about 0.12 opacity; casts no shadow on a light inside it. |
| **Tinted transparent** | Coloured liquids, tinted or coloured glass | As above, with a transmission colour. | Colour judged in the lit comparison against the reference. | Translucency doesn't tint what's behind it: raise the opacity (about 0.85 for a dark liquid). |
| **Translucent** | Paper, thin fabric, frosted or opal glass, lamp shades | Translucent or partial transmission. Cycles blocks direct light through it, so a light inside a shade is scaled down (about 0.5) rather than the shade made clearer. | The glow matches the reference; nothing behind shows through unless the reference shows it. | Opaque stand-in for partial transmission T: base colour × (1 − T); the shade doesn't shadow its own light. |
| **Emissive** | Screens, signs, bulbs, flames and fire, glowing panels | Emissive material **plus a real light** where it lights its surroundings. Brightness from the reference; where the reference doesn't show it, no brighter than the brightest directly lit surface (review pass). | Generated assets: **screens painted into the texture** get an emissive material (with real content if visible). | Strength in **Blender units** (`mi_tools.set_emissive`; the level's `emissive_scale` converts), applied to every variant; the emitting mesh doesn't shadow its own light. |
| **Metal** | Exposed metal and painted hardware | Mask metal separately from paint. |
| **Alpha cards and single planes** | Foliage and flame cards, soot and grime planes, decals, single-plane panes | Two-sided, back-face culling off, tagged `two_sided` (`material_class_check.tag_two_sided()`); decals offset at least 1 mm from their surface. | Close-up and angled views show no card edges or stretching. | Two-sided material; a single translucent plane may stay two-sided (one plane has nothing to sort against itself). |
| **Readable text and flat artwork** | Signs, labels, posters, paintings, banners, screen content | Never generated as part of a mesh: text objects or decals; artwork from a crop of the reference (`generate_scene_image` with the crop as `subject`, then `image_material` `non_tiled`). | Generated assets: real brand names or garbled text are painted out of the texture **and** the normal map. | Plain textures. |

**Checked by script** ([../scripts/blender/material_class_check.py](../scripts/blender/material_class_check.py)), at every geometry-check gate and in the export gate:

- **Gate:** a transparent material (Principled transmission, Glass or Refraction BSDF) with no Transparent BSDF in its shader blocks light in Cycles. Fix the shader, or, when the look is approved and locked as it is (an adopted scene's own glass, glass in a scene whose lighting lock was set with it), `exempt(materials, reason)`: the reason appears in every report.
- **Gate, temporary rule `small_glass`** (to be retired; ⚙ `small_glass`): a render-visible object whose largest side is at most 0.6 m and that is thicker than a pane (6 mm) may not carry a transmissive material. Small props get an opaque material that suits them (glazed ceramic, stoneware, clay, wood, pewter): small glass needs heavy per-object work in Unreal to look right. Large glass and thin panes (windows, glazed doors, display cases, lantern panes) stay in the transparent class. `solidify_small_glass()` gives each flagged object an opaque copy of its glass material (`<name>_solid`, same hue; panes sharing the material keep the glass); pick a better material by hand where the object calls for one. A user who wants real glass on a prop: `exempt(materials, reason, check="small_glass")`. For generated props, describe them as glazed ceramic or stoneware in the reference-image prompt, so the generator doesn't paint glass into the texture.
- **Gate, images** (adopted from EL4CTEO/blender-skills' asset QA), for every image a render-visible material or the world uses: `missing_texture`, a file that's neither on disk nor packed (relink or regenerate it); `data_map_srgb`, an image that only feeds data (roughness, metallic, normal, bump, displacement, alpha, a Separate Color of a packed ORM, a mask through a Fac or a ramp) but is tagged as a colour space, which bends roughness, breaks normals and reaches Unreal with sRGB on. `fix_data_colorspace()` sets them Non-Color (per image, so every material sharing it changes; re-run the reference comparison); a locked look that relies on it: `exempt(images, reason, check="data_map_srgb")`. A colour map reused as a bump is left alone.
- **Warnings** (read, never blocking): back-face culling off without the `two_sided` tag, or the tag with culling on; a glowing material with no light within 1 m (fine for a sign; a lamp or fire that lights its surroundings needs a real light); an image tagged Non-Color driving Base Color or Emission directly (`color_map_noncolor`, washed out). Backdrops are skipped.
- Not checked by script: whether a material is in the right class at all, and every judgement call (brightness, colour). Those stay with the review pass.

A material outside these classes follows the routes above. When a run teaches something about a class, add it to that row (and the evidence to [lessons.md](lessons.md)), not as a note about one object.

Keep `appearance-brief.md` for the environment-wide palette, era, wear level and material roles, so procedural and generated materials agree.

Check source rights, albedo under neutral light, packed channels, normal direction and texel density. Review hidden faces and the closest camera angle.

**For Unreal later:** in each procedural shader, note which parts are masks (wear, grime, edge, breakup) so phase 9 can bake just those. seamless tileable materials export as their maps; only a colour fix layered on top (tagged `fix`) needs flattening, using a local Blender bake.

## 6. Compose (kits only)

Blender compose: build repeated architecture from kit instances through connector frames, measure residuals, and inspect joins from `cam_reference`. Run `kit_check.gate()` on the masters first. When the kit itself is the goal, not the scene, follow [Kit-first](#kit-first-modular-assets-as-the-goal--goal-kit-first) instead.

## 7. Dress

See [dressing.md](dressing.md). With ⚙ `coverage: reference-only`, dress only what the reference's view (and its reflections) shows; the out-of-frame closure stays plain. Most assets are already in place from the proxy blockout; this phase adds the rest and the life: **large assets first**, then medium, then small objects and clutter piles, then wear, decals and connections (cables, pipes). **After every pass, run `validate_placement()`** (exact floating and intersection checks) and the [geometry checks](#geometry-checks), and fix or tag every issue. Compare with the reference from `cam_reference` (`compare_to_reference(label="dress_###")`) until the layout and density match, and look at close-ups and a low angle. Run the [per-object check](#per-object-check) and fill its read column. **Reconcile the manifest with the scene** (in one AI-built scene, 13 signs were reported as built and never added, and a triangle count was reported as 68,138 when the scene held 654,693): for every asset type, count the instances actually in the scene (object data from the Blender session, by asset id) and compare with the manifest's count; list anything in the manifest but not the scene, and anything in the scene but not the manifest. Take triangle counts from the evaluated scene with every instance counted, not from a build script's own report. Fix or explain each difference before the review. Then do the [review pass](#review-pass). When the gate passes, set the **materials** and **dressing locks** and go on to lighting: the user sees the dressed scene lit, at the phase 8 review.

## 7b. Beyond the reference (⚙ coverage: reverse / full)

Only when the user asks for unseen areas. With `reference-only` (the default) none of this runs. Real photos of other angles beat generated views: they go in as additional observed references instead ([future-workflows.md](future-workflows.md) A).

**The rule: geometry first, concept on top.** A second AI image made independently never shows the same room. A view generated on the scene's own geometry does.

1. **Record the scope** in `brief.md` (Settings overrides: `coverage`, the user's words, which areas) and the new areas, cameras and frame rule in an *Expansion* section. Save a checkpoint `.blend`; the last reference-matched render stays the lock evidence.
2. **Build the new structure in clay first**, as a script in `scripts/`: openings, hearths, galleries, counters, whatever the areas need, plus proxies for large furniture so the concept fits them. Replace plain closure only where the new content needs it.
3. **Keep the reference view clean.** Every new object passes an **out-of-frame test** against `cam_reference` (for a level camera the frame edges are vertical planes, so it's a plan test; check vertices, after `view_layer.update()`). Nothing new may enter the frame. Generated working copies go to a parking spot outside the room straight after intake (`generated_intake` leaves them at the world origin, which may be where the camera stands).
4. **One camera per new area** (`cam_view_##`, in `70_Cameras`), with some overlap with the built room as a consistency check. Render each in grey clay (Workbench).
5. **One concept per view**, generated *on the clay render*: `edit_scene_image` with the clay render as source. For style, use a **crop of the reference** (materials, no composition) and any **already-approved view**, never the full reference image: given the whole reference, the image model tends to return the reference's composition instead of the clay layout. Start the prompt with what to keep ("render this exact clay image… keep its camera, framing and every wall and object"), then describe what goes in the empty places. Record requests in `log/`, accepted images in `refs/views/`.
6. **The clay decides structure; the concept decides furnishing and look.** Ignore invented structure (extra posts, changed floors, moved openings) and note it. With `stop-all`, each concept is shown to the user before building to it; with `never-stop`, it is sent and building continues.
7. **Build to the concepts** with the normal routes: decompose each concept into the manifest (an *Expansion* section), reuse existing assets as linked duplicates first, model what is simple, generate the rest (batch the references, then one `batch_submit`; respect reference validation and the regeneration limit). Then `validate_placement` to 0 unexplained issues and the [geometry checks](#geometry-checks) on the whole scene (the new cameras see what the reference camera never did).
8. **Re-check the reference view after every round.** Render `cam_reference` in Cycles and compare it with the lock evidence render (mean and per-third brightness plus a side-by-side). New geometry behind the camera can block stand-in fill lights (fix with Cycles shadow linking, keeping the original structure as blockers) and absorb bounce; new practicals (a hearth, lanterns) add light. Undo or compensate until the reference view is back to near the lock render, and log the numbers.
9. **Review each new view** like the lit scene: final renders from every `cam_view_##` next to its concept, plus close-ups and a low angle; per-object reads against the concept where useful (concepts are proposals, not measured references). User review at the dressed-scene review point.

## 8. Light to the reference

See [lighting.md](lighting.md). The agent owns this phase. First build the **backdrop** beyond the windows, if the reference shows a view through them (⚙ `backdrop`: near geometry, mid image cards, far emissive backplate; they don't light the room). Then write a lighting read of the reference (key source and direction, shadow quality, colour, contrast, exposure, practicals, and atmosphere **only if the reference shows it**). Refine the provisional key from phase 1 and build the rest from that read, then **compare the reference shot with the current scene** from `cam_reference` and adjust one thing at a time until they're near enough ([lighting.md](lighting.md) says when to stop). The materials and dressing locks are set by now: a mismatch that needs a material change is raised with the user, never hidden by retuning a material or the light. Final Cycles comparison and renders go to `renders/`. Extra cameras or lighting variants only if the brief asks for them. When the comparison matches, **user review (the lit scene)**: the lit comparison, the per-object sheet, close-ups and a low angle, before any final render or Unreal work. Changes go back to dressing or lighting (a request unlocks what it names). On approval, set the **lighting lock**, then render the finals.

## 9. Export to Unreal

Runs **after** the final Blender comparison and renders, which are the baseline the Unreal version is matched to.

**With ⚙ `final_target: unreal`** Unreal is the final truth and Blender the source, and this phase changes shape. Blender still models, unwraps and textures, and those changes go to Unreal as batched partial syncs, one way: nothing in Unreal is read back into Blender unless the user asks. There are **no Blender final renders** (Blender renders only as working previews while modelling) and Blender's lights stay provisional, enough to judge models and materials. Lighting, fog, grade and placement live in Unreal, and the user's hand edits there win (`user_edits.py`). Phase 8's lighting and every reference comparison and review render are done on **Unreal frames** (`render_ue.py`, `quick_shot.py`), not matched to a Blender render. Unreal-only choices (a Fab material, a light the user placed) are recorded in the environment's Unreal scripts so a rebuild keeps them. Full text: [settings.md](settings.md), [rules.md](rules.md#project-rules).

### Unreal pass: order and speed

Do the steps in this order. Each one exists because skipping it costs a re-import. The scripts come from `sensei/templates/environment/scripts/` (`export_ue.py`, `bake_ue.py`, `ue/build_assets.py`, `ue/build_level.py`, `ue/pilot.sh`, `ue/import_all.sh`) and arrive with every new environment copied from the template; set the Unreal project path in them.

| # | Step | How | Why |
|---|---|---|---|
| 1 | **Trace the materials** in Blender | `export_ue.prepare()` + `material_entry()`: flags every material Unreal can't rebuild from parameters (`procedural`, `approximated`) | The list of what needs baking is known before Unreal is involved |
| 2 | **Bake everything flagged**, with **Unreal closed** | `bake_ue.py` (one-object scenes, ~1 s per map; set the bake UV layer active) | Baking after the import means importing every baked map twice; with Unreal open the GPU runs out of memory and the bake slows from about a second to minutes per map |
| 3 | **Export** | `export_job.py` (headless): FBX per asset type + `manifest.json` (instances, materials, modifiers, lights, camera) | — |
| 4 | **Defer the heavy builds** | `python sensei/scripts/unreal/heavy_builds.py <project> defer`, then `bash sensei/scripts/unreal/restart_editor.sh <project>` (the setting is read at editor start) | Distance fields aren't built on every (re)import; they build once at step 9 |
| 4b | **Preflight** | `python sensei/scripts/unreal/preflight.py environments/<id>` (rule 4 below) | The copied scripts' gaps show up as a list, not one by one during the import |
| 5 | **Pilot** | `bash <env>/scripts/ue/pilot.sh`: one object per **risk class this scene has**: each [material class](#material-classes) present, each bake or projection type (baked into a new UV layer, box-projected, solidified sheet, tileable on a modelled mesh), each light type, and the densest mesh; ranked by what `cam_reference` shows; imported alone into `L_<Env>_Pilot` with the lights and a close-up camera each; writes `renders/ue/pilot_sheet.webp` | Typical late fixes (a rotated bake, inverted normals on solidified sheets, translucent sorting, emitters shadowing their own lights, tile UVs in the wrong layer) each show up on one of these objects in a few minutes instead of after the full import. **Look at the sheet and fix before step 6.** |
| 6 | **Bulk import** | `bash <env>/scripts/ue/import_all.sh` (refuses to start while distance fields are still on): textures, then meshes with Nanite **deferred** | Nanite isn't built for meshes that are still changing. A reimport into an existing mesh keeps its Nanite setting, so `defer` switches it off first |
| 7 | **Parents once** | `build_assets.py parents`: the shared set from `sensei/scripts/unreal/rs_parents.py`, built only when its `VERSION` changed (metadata tag `rs_parents_version`; 1.2 s when current). A rebuild redoes instances and slots by itself | Rebuilding a parent recompiles every shader permutation and detaches every instance (the whole scene can turn grey). Change a graph only by bumping `VERSION` |
| 8 | **Instances, slots, level** | `instances`, `assign`, then `build_level.py all` | Instances update in place (clear + reparent), never delete and recreate. A full run over a few hundred instances takes minutes, so after the first build re-run only what changed |
| 9 | **Finish the heavy builds** | `build_assets.py finish_builds` (Nanite on in one pass), then `heavy_builds.py <project> restore` + `restart_editor.sh` (distance fields build in the background) | Each mesh builds its heavy data once, after it has settled |
| 9a | **Prove displacement** | `python sensei/scripts/unreal/verify_displacement.py environments/<id>` after every sync that touches a displacing material: Nanite data built on its meshes, offsets within the parent's range, and a depth-off/on quick-shot pair that must change the image (writes `export/ue/displacement_check.json`, exits 1 on a fail). Then re-run the lighting comparison | Displaced stone can render flat for a whole sync cycle (meshes flagged Nanite with no Nanite data) without anyone noticing |
| 9b | **Check frames** | `python sensei/scripts/unreal/quick_shot.py <out.png> <camera>` (about 0.65 s a frame) for every structural check: did the asset sync, does displacement show, did a prop move. One unsettled frame: compare quick shots with quick shots | A movie render costs about 10 s (Lumen warm-up, temporal samples); keep it for the match against Blender |
| 10 | **Light and match** | `iterate.sh ue_### lights`, one value at a time; close-up and low-angle check cameras before calling it done | See steps 2–3 below |

**Two additions learned from another AI-built scene (see [lessons.md](lessons.md)); neither has been run in this workflow yet:**

- **Print the bake plan before step 2 runs.** A dry run lists every map to be baked with its resolution (from the asset's texture tier), the total pixel count, the disk size and the estimated time, and bakes nothing. Read it before starting: a wrong tier or a forgotten object shows up in the list, not after the bake. That scene's plan covered 902 meshes, 4.2 gigapixels and 2.9 GB, and ran in 24 minutes.
- **Rebuild parent materials with no level open** (step 7, when `VERSION` changes). There, scripted material edits with the level loaded used 47 GB of memory; run headless with no map loaded, the same edits were cheap. Try this the next time the parents need a rebuild, and record the result.

**Five rules for every Unreal run** (the mistakes behind them are in [lessons.md](lessons.md)):

1. **Cycles-only helper lights stay in Blender.** `export_ue.lights()` flags a light that lights only its receiver collection (a light-linking trick), one tagged `cycles_only`, and every sun after the strongest; `build_level.py` skips flagged lights unless `ue_lighting.json` lists them in `keep_helpers` (only with the user's agreement) and warns when the level ends up with more than one directional light.
2. **A check a script can make is made by the script, not remembered.** The headless export (`export_job.py`) refuses to run while `audit_normals`, `coplanar_check` or the `material_class_check` gate fails (`-- force` exports anyway and says why) and reorders each mesh's tile UV layer to the front itself. When a lesson produces a checkable rule, put the check in the tool that would break it.
3. **The pilot covers this scene's risks.** `build_assets.py pilot_select` takes one object per material route and material class the scene actually has (tileable on a modelled mesh, generated mesh, baked map, material the parents can't rebuild) on top of the inherited risk list, and records the light types; the pilot level carries every exported light. Look at each tile, and add a category before the import when the scene has a risk the list doesn't name.
4. **Preflight before reusing another environment's Unreal scripts.** After the export, run `python sensei/scripts/unreal/preflight.py environments/<id>`: it checks that the copied scripts handle every light type, the sky, light and shadow linking, volumes and material kinds in the manifest, that the engine is pinned (`ue_py.py` otherwise picks the newest), that `.gitignore` covers the project's caches, that the comparison reference exists, and lists leftover names of other environments. Fix every BLOCK before the pilot.
5. **Emissive values in Blender units, and every edit reaches the variants.** Environment steps set emission with `sensei/scripts/unreal/mi_tools.py set_emissive()` (strength in Blender units; the level's `emissive_scale` converts) and edit a material through `variants()`, which includes its per-mesh bake and near-clip variants.

**The user's edits in the Unreal level win.** The agent never edits the level by hand, but the user may, and a rebuild must not undo it. `sensei/scripts/unreal/user_edits.py`: `build_level.py` calls `collect_level()` before it clears anything (deleted actors and changed values since the last build go into `export/ue/user_overrides.json`), `apply_level()` after the rebuild (deletions repeated, values put back) and `snapshot_level()` last; `build_assets.py instances` keeps every material instance the user edited (`collect_mis` / `capture_mis` / `restore_mis`, baseline `export/ue/mi_state.json`). Builders only clear actors carrying their own tag; untagged actors are the user's. An entry leaves `user_overrides.json` only when the user says so. Take a baseline snapshot right after every build, so the next user edit can be told apart from the builder's own values.

**Partial sync: when a few assets change after the first build.** Don't rerun the full export. In Blender, `export_ue.update_assets([objects])` writes those FBX files again and patches only their manifest entries; in Unreal, `build_assets.py sync <mesh,mesh,…>` imports just those meshes and their textures and rebuilds their instances. A handful of meshes takes a few seconds. With ⚙ `asset_zoo: on` a new asset also lands in the level's asset zoo during the same sync (`zoo.py`, [rules.md](rules.md#project-rules)). Three rules go with it:

- **Reset the material slots before assigning.** A reimport over an existing mesh doesn't rename its slots when the FBX material changed: it keeps the old slot or adds the new one behind it, so the old material stays on the mesh. Set the slot list to the manifest's materials first (`sync` does this and logs `sync slots reset`).
- **The tileable's UV layer is first on the mesh** (index 0), because that's the channel Unreal's materials sample by default. Blender can't reorder UV layers: read them, remove them and write them back in the new order. A material shared by meshes with different layer orders can't rely on a per-material UV index.
- **Never reorder `bakes.json`:** bake variants are numbered by their position in it.

Collect Blender changes and sync them as one batch, then render `cam_reference` and the view the change was made for, and compare with the lock's evidence render.

**One GPU-heavy job at a time:** Cycles bakes or finals, Unreal imports and Movie Render Queue renders don't overlap. **Don't change the parent graphs mid-environment** unless a new option is needed; add switches, never rename them.

1. **Export** (`unreal-mcp` skills), following this material rule:
   - **PBR materials** Export validated maps and rebuild them with shared Unreal parents.
   - **Parents** build_assets.py selects the versioned M_RS_* family by material class. Check material_routes.json.
   - **Displacement** Use M_RS_OpaqueDisp, linear height, measured depth in cm, Nanite tessellation and verify_displacement.py.
   - **Normal maps** Flip green once at import for OpenGL normals. Use linear masks and sRGB base colour.
   - **Procedural Blender shaders:** **bake only the essential elements**, such as wear, grime and edge masks and any non-reproducible patterns, then **recreate the rest with Unreal material nodes** (base colours, roughness ranges, the transparent class), driven by the baked masks. A mask is data, not a look, so it is baked directly.
   - Review baked maps under reference lighting before the bulk import.
   - **Colours into Unreal Python by keyword:** `unreal.Color(r=…, g=…, b=…, a=…)` (sRGB bytes) or `unreal.LinearColor(r, g, b, a)`. Positional `unreal.Color(r, g, b, a)` swaps red and blue, because `FColor`'s field order is B, G, R, A (a warm light renders blue). Check a warm light's colour in the Unreal details panel after the first build.
   - **Area lights cast ray-traced shadows in Unreal** (`cast_raytraced_shadow = ENABLED`, DX12 with `r.RayTracing=True`): virtual shadow maps cap an area light's penumbra and leave dark blobs where Cycles blurs the shadow away. The level builder removes any light not in the export manifest and reports it.
   - **Carry Cycles light linking over.** A light with a receiver collection skips the objects that collection excludes; Unreal lights them unless the export records it. Export each light's collection and the objects it doesn't light, and put them on Unreal's lighting channels (linked lights channel 0, unlinked lights 0 + 1, excluded meshes channel 1 only); one set fits; with one set per light, give the objects a light must ignore a channel that light doesn't have. Shadow linking maps the same way.
   - **Bake every node-chain colour tweak** (Hue/Saturation, tints, masked fixes) to albedo before export; the exporter copies image maps only.
   - **No Unreal-only colour overrides to make the match work** until the Blender → Unreal values have been traced: an override hides a conversion bug.
   - Keep instancing for repeated assets (Unreal instances or packed level instances); keep real scale and names.
   - Recreate `cam_reference` in Unreal with the same transform, focal length and aspect ratio.
2. **Rebuild the lighting from the Blender setup:** use the lighting setup recorded in `brief.md` (sources, positions/directions, colours, intensities, exposure, atmosphere if any) as the starting point. Convert units deliberately (Blender W/m² and watts vs Unreal lux, candela and EV) and note any conversions.
3. **Match Unreal to the final Blender render:** render the Unreal `cam_reference` view and compare it side by side with the final Blender render (`renders/compare/final_render.png`), saving the result as `renders/compare/ue_###_side.webp`. Use the same check order as [lighting.md](lighting.md) (direction, shadow quality, contrast, colour, exposure, practicals, grade), changing one thing at a time, until Unreal matches Blender as closely as the engine allows. Log the remaining engine differences.
4. **glTF/FBX** (if wanted instead): apply modifiers on export copies only, bake procedural materials to maps, keep instances where supported.

---

## Kit-first: modular assets as the goal (⚙ `goal: kit-first`)

**The kit steps have run inside a match-reference scene; a whole kit-first environment is still untested, and the first one is the pilot.** With the default `goal: match-reference`, none of this runs.

In this mode the images only say roughly what the structure looks like and what it is based on. **The product is a library of modular parts that fit together**, and the work continues round after round. The agent still assembles an example that resembles the images, but the example is proof that the parts work, not the target.

Model kit parts in Blender and test the contract using kit_check.py.

### What changes against the normal pipeline

| Normal pipeline | Kit-first |
| --- | --- |
| One reference image is the target (`refs/reference.png`) | **Guide images** (`refs/guide_##.png`), one or several, each with a role. No image is matched. |
| `cam_reference`, comparison gates, per-object check | **None of them.** There is nothing to match. Review cameras are free (`cam_review_##`). |
| Locks: reference, camera, composition, assets, materials, dressing, lighting | Locks: **guide set**, **kit contract**, **each approved component**, **look** (below). |
| ⚙ `coverage`, `backdrop`, set closure | Don't apply. The example is a structure, not a closed set. |
| Phases 1, 2b, 7, 8 | Replaced by the rounds below. Phases 4a, 5, 6 and 9 run inside each round. |
| Routing table | **Kit parts are always modelled**, never generated (kit rule). Props are out of scope unless the user asks; then they go by the routing table as ordinary library assets, not as kit parts. |
| Deliverable: the lit scene | Deliverable: the kit in `library/kits/`, with its contract. |

What stays: real scale, outward normals, no coplanar overlaps, wood grain along the piece, material classes, texture tiers, Unreal-safe names, naming and collections (`10_Kit_Masters` for masters, `40_Assembly` for examples), checkpoints, Git, the review points, Seia configuration per environment.

### Two rules from the first kit

**Kits are not a default: a kit is built only when the user explicitly asks for a kit or modular building**, with `goal: kit-first` or inside a `match-reference` environment. The two rules hold for every kit that is asked for (full text in [rules.md](rules.md#project-rules), the evidence in [lessons.md](lessons.md)).

1. **Settle the light before tuning any part.** Clay assembly first, then the lighting, then the parts' shape and surface. A part that reads wrong is first measured in its own light, and what that light answers to is tested (a lamp or shade sheet shut and open), before its mesh or material changes.
2. **Variation is part of the family, from the start.** Three or four seeded variants per repeating family, on free faces and free ends only; mating faces stay exact; the seed is fixed per part. A building's own finishes and one-off features live in a list outside the kit.

### K0. Guide images and kit brief

1. Create `environments/<kit-id>/` from the template and write `goal: kit-first` under Settings overrides in `brief.md`.
2. Save each guide image with its role and source under refs/.
3. Fill the kit block of `brief.md`: what the kit builds, the module (grid or pitch) and storey height with the assumption behind them, the poly path, the target texel density, the one look in a sentence, and what the example assembly will be. Pick a module of 0.5 m, 1 m or a multiple, so parts also land on Unreal's grid snap sizes.
4. **User review:** the guide images with their roles, the primary direction and the kit block. On approval set the **guide set lock**.

### K1. Schedule, contract and backlog

1. Blender kit → *Decompose around reuse*: the component schedule (ID, purpose, dimensions, interfaces, observed or inferred). For each family that repeats in view, the schedule also names its **variants** (three or four: which are size variants with their own master, which are seeded wear on one master) and the faces they may touch.
2. **Sort the schedule into rounds** in `manifest.md` (Kit backlog). A round is one family of **10 to 20 parts** (the skill's limit for a reviewable family). A usual order, taken from what the images show and not from this list:
   - Round 1, the core run: straight modules in the needed lengths, corner, end, and the cover or post that hides the join.
   - Then openings (door, window, arch), then trims and transitions (skirting, cornice, caps), then floors, ceilings, stairs and upper storeys, then further families (roof, fence, railing), then finish variants.
3. Blender kit → *Establish the kit contract*: write the `Seia Kit` text, then build and measure **one representative connection** before anything else.

### K2. Build the round's masters

1. Blender kit → *Build masters and test reuse*, with Blender asset for each master and Blender reference for the representative one. Masters go in `10_Kit_Masters`, one root per component, connector empties under the root, names `<kit>_kit_<part>_v##`.
2. The skill's part checks and assembly tests (a repeated run, each corner and end, a second arrangement that shows other faces). The repeated run uses the family's variants mixed, and is looked at for sameness: a row of identical parts is a finding. After any master rebuild, one close look per family in the assembly.
3. Project checks on the masters: `kit_check.gate()` and the [geometry checks](#geometry-checks). Read how many components each one checked.
4. **User review = model approval:** clay previews of each part alone, dimensions, the measured fits and visible defects. Approval of one part doesn't cover a different one. On approval, mark each component `locked <date>` in the manifest; after round 1 also set the **kit contract lock**.

### K3. Example assembly in clay, and its light

1. Blender compose: assemble an example in `40_Assembly` **that resembles the primary guide image** (the same kind of structure, its proportions, the rhythm of its openings), from kit instances only, through the connectors. Also keep one arrangement that differs from the image, to show the parts aren't tied to it.
2. **The example may not contain a one-off mesh.** Where it needs a part the kit doesn't have, that part goes on the backlog and the gap stays visible until its round.
3. Checks: the compose skill's connection residuals and join inspection, `validate_placement` (0 unexplained issues), the geometry checks on the whole assembly, and the manifest reconciliation (instances per component counted in the scene).
4. **Light the clay assembly now, before any part's shape or surface is tuned** ([rule 1](#two-rules-from-the-first-kit)): plainly so the parts read; if a guide image has a lighting role, light after it by eye. There is no lighting gate and no lock. From here on the light stays as it is while parts are tuned, and a part that reads wrong is checked in its light first.

### K4. UVs and the look

1. Blender uv on every master (pack at the part's texture tier; the kit's texel density decides the map size, not the tier alone).
2. Apply the approved look to one representative part first.
   - Faces that **continue across a join** (wall, floor and ceiling fields): the tileable route on real-scale UVs with the contract's shared mapping frame, so the pattern runs through the join.
   - Parts with their own form get licensed or baked PBR maps.
3. On the user's approval of the first textured round, set the **look lock** (`appearance-brief.md`).
4. **User review:** renders of the textured example from a few review cameras (overview, a join close-up, a low angle), plus the round's part sheet. The [review pass](#review-pass) applies.

### K5. Publish

1. `library_publish.publish_kit(kit_id, entry, project_root)`: the whole kit as one library entry (`library/kits/<kit-id>/`: masters, connectors, contract, textures; an index entry of type `kit` listing every component). It refuses to run while `kit_check.gate()` fails. Republish after every approved round; the entry's `revision` follows the contract's.
2. `kit_check.write_kit_md()` mirrors the contract to the environment's `kit.md`.
3. Unreal, when wanted: each component as its own static mesh with the origin the contract gives it, then the example as a level of instances. Not done yet for any kit; the first export is a pilot and its findings go into [lessons.md](lessons.md).
4. Checkpoint: save the `.blend`, rewrite the log's Current state, commit.

### K6. The next round

Take the next round from the backlog and go back to K2. Each round must fit the locked contract: same module, connector convention, tolerances, texel density and look. After each round, add to the backlog what the example showed was missing.

**When it stops:** when the backlog is empty or the user says so. With `review_mode: stop-all` the agent waits at each round's two reviews. With `never-stop` it runs through the backlog without waiting, sends both sets of renders each round, and stops when the backlog is empty; it then proposes further families instead of inventing them.

### Locks in kit-first

| Lock | Set when | Covers |
| --- | --- | --- |
| **Guide set** | K0, user approval | The guide images, their roles and the primary direction |
| **Kit contract** | Round 1 model approval | Module, connector convention and interface types, tolerances, origins, texel density, join strategy. Changing it reopens every published part, so it changes only when the user asks. |
| **Components** | Each round's model approval | Each approved master's geometry (and its UVs once the UV report passes) |
| **Look** | First textured round approved | The appearance brief and the finishes |

---

## Tool toggles

Set provider in seia.json to tripo or local. When use_3d_generation is off, use the library, local assets and Blender modelling. Review preferences do not override the paid job approval step.

## Iterating with the user

The phases above are the default path for building an environment from scratch. **The user's instruction overrides them at any point** ([rules.md](rules.md#the-users-word-comes-first)). Back-and-forth requests during or after the build follow these steps instead of the phase order:

0. **The user's own changes are never touched.** Whatever the user changed by hand (in Unreal, Blender or a file) stays as they left it; no step below, and no script, reverts, overwrites or syncs it. If the request can't be done without touching one, ask first ([rules.md](rules.md#the-users-word-comes-first)). With ⚙ `level_layout: user` the Unreal level's arrangement is the user's and Blender's layout a rough draft: only assets go across.
1. **Do what was asked, at the scope asked.** "Darker wall", "swap the lamp", "regenerate the barrel shorter": change that thing. Don't restart a phase, rebuild proxies, re-run the pilot or rewrite the manifest beyond the row the change touches.
2. **The request unlocks what it names, without a confirmation round.** A user asking for a change to a locked part *is* the unlock. Ask first only when the right fix needs a *different* locked part than the one named ([Approval locks](#approval-locks), point 3).
3. **Run only the checks the change can affect.** Re-render from `cam_reference` plus a close-up of what changed. Run the geometry gates on changed or new objects, and the per-object check if materials or lighting moved. Undo drift outside the request. Full phase gates run again only at a phase checkpoint or before an engine export.
4. **Rule conflicts:** do the request, name the rule it sets aside in one line, and log it.
5. **Show the result and keep going.** Iteration requests don't wait on `review_mode: stop-all`. That setting governs the three phase review points, not each follow-up.
6. **Record:** a dated line in `log.md` (what was asked, what changed, evidence image), the manifest row if an asset's route or status changed, and the lock's evidence render in `brief.md` if a locked part changed. If the user said the change applies from now on, update the rules as well.

## Resuming work

A new session reads the effective settings (`sensei/pipeline/settings.md` plus the brief's overrides), runs `python sensei/scripts/check_state.py <env>` (on a fail, the *Current state* block is rewritten from the files first), reads `brief.md`, `manifest.md` and `log.md`, and confirms the open `.blend` (`bpy.data.filepath`, `get_objects_summary`). **If the user's message asks for something specific, do that first** ([Iterating with the user](#iterating-with-the-user)). Otherwise, continue from the first manifest item not `done`.
