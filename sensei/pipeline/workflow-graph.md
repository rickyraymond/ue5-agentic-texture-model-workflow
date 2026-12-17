# Seia workflow graph

Open [the workflow](workflow-graph.html) locally. The top switches preview the routes for direct Tripo, local files and scripted modelling. They never authorize a purchase or edit an environment.

## Switchable cards

The advanced view links each setting to its phase. Read [settings](settings.md) and [generated intake](generated-intake.md) for the actual controls.

| Card | Settings |
| --- | --- |
| Reference image | `reference_source`, `image_generator`, `style`, `provider` |
| Existing Blender scene | `reference_source` |
| Kit-first: modular kit | `goal`, `review_mode`, `library_reuse` |
| Review: the image | `review_mode` |
| Base layout | `coverage`, `small_glass` |
| Plan asset routes | `library_reuse`, `small_glass`, `use_3d_generation` |
| Review: the layout | `review_mode` |
| Shared library | `provider`, `library_reuse` |
| Prop references | `image_generator`, `batching`, `provider`, `use_3d_generation` |
| Tripo generation | `generator_default`, `generated_poly`, `batching`, `provider`, `use_3d_generation` |
| Local GLB | `generator_default`, `generated_poly`, `batching`, `provider`, `use_3d_generation` |
| Check geometry | `poly_mode`, `provider`, `use_3d_generation` |
| Tripo PBR | `generated_texture`, `provider`, `use_3d_generation` |
| Local PBR check | `generated_texture`, `interiors`, `provider`, `use_3d_generation` |
| Check generated models | `poly_mode`, `generated_poly`, `texture_tiers`, `use_3d_generation` |
| Repair | `regen_limit`, `use_3d_generation` |
| Scripted modelling | `use_3d_generation` |
| Baked PBR | `modelled_material`, `texture_tiers`, `interiors`, `provider` |
| Tileable materials | `surface_material`, `texture_tiers`, `tile_displacement`, `provider` |
| Procedural materials | `modelled_material`, `surface_material`, `small_glass`, `provider` |
| Review: the objects | `review_mode`, `library_reuse` |
| Light like the reference | `backdrop`, `renderer` |
| Compare with the reference | `review_image_format`, `review_plateau` |
| Review: the lit scene | `review_mode` |
| Final Blender render | `renderer`, `final_target` |
| Send to Unreal | `level_layout`, `ue_nanite` |
| Beyond the reference | `coverage` |

## Rebuild

Run `python sensei/scripts/build_workflow_graph.py` after editing either graph JSON file.
