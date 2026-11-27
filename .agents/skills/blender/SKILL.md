---
name: blender
description: Headless Blender 3D geometry modeling, PBR material setup, Cycles GI/AO lightmap baking to JPG, multi-angle preview PNG inspection against real references, and clean glTF/GLB export for live Three.js rendering.
---

# Blender Modeling & Baking Pipeline for Three.js

## Core Principle
- **Blender is for geometry, UV mapping, procedural detail modeling, and lightmap/AO baking ONLY.**
- **Final rendering stays live in Three.js in the browser.** Never ship pre-rendered Blender stills in place of the live 3D scene.

## Standards & Workflow

### 1. Reference Study First
Before writing any modeling script, study multiple real-world photographs of the target object from different angles to capture authentic:
- Overall proportions (height/width/depth ratios in real-world meters)
- Turned profiles, mouldings, chamfers, bevels, and filigree relief
- Material contrast (polished vs. oxidized crevices, wood grain orientation, velvet nap, gold bullion thread, aged animal-skin parchment)

### 2. Headless Modeling Scripts (`blender --background --python`)
All models are built reproducibly via Python scripts under `scripts/blender/`:
- Start from a clean scene (`bpy.ops.wm.read_factory_settings(use_empty=True)`).
- Use real-world metric units (`1 unit = 1 meter`) with consistent origin placement (e.g., resting on `Z = 0` in Blender, exported with `+Y Up` for Three.js).
- Use smooth shading (`use_smooth = True`) with Auto Smooth (`use_auto_smooth = True`, angle ~30–40°) or Weighted Normal / Bevel modifiers so silhouettes look crisp and organic, never low-poly faceted.
- Ensure all normals are consistently outward (`bmesh.ops.recalc_face_normals`), no non-manifold holes, and clean UV unwraps (`smart_project` or cylindrical/planar UVs) on every mesh.
- Keep triangle counts balanced for smooth 60 FPS WebGL performance (~5k–45k triangles per hero asset, total scene budget < 200k triangles).

### 3. PBR Materials & Cycles Baking (GI/AO/Cavity to JPG)
- Author Principled BSDF materials (`Base Color`, `Metallic`, `Roughness`, `Normal`) so exported `.glb` files carry accurate PBR material parameters into Three.js.
- For high-detail metallic/wood/architectural pieces (bimah reading table, keter crown, tass breastplate, velvet mantle), bake Cycles Ambient Occlusion / Combined GI lightmaps on a dedicated UV channel (`UVMap` / `UV_Bake`) at 1024×1024 or 2048×2048 (`CYCLES`, CPU denoised, 32–64 samples) and save as compressed `.jpg` (quality 88–92) to bind as `aoMap` or `lightMap` in Three.js for rich contact shadows and recessed silver oxidation.
- Pack/embed or reference lightweight textures cleanly so assets load quickly over GitHub Pages.

### 4. Multi-Angle Preview Renders & Independent Visual Verification
Before accepting any exported `.glb`:
1. Render multi-angle studio preview PNGs (front, 3/4 hero, side, top/close-up) via headless Cycles into `/tmp/previews/<asset>_*.png`.
2. Inspect every preview render against real-world reference photos — ideally with an independent fresh-context verifier pass — checking proportions, silhouette, bevels, surface richness, and orientation.
3. Iterate on geometry/materials until every asset passes visual review.

### 5. glTF/GLB Export Settings
Export via `bpy.ops.export_scene.gltf`:
```python
bpy.ops.export_scene.gltf(
    filepath=out_path,
    export_format='GLB',
    use_selection=True,
    export_apply=True,
    export_yup=True,
    export_normals=True,
    export_tangents=True,
    export_materials='EXPORT',
    export_texcoords=True,
    export_draco_mesh_compression_enable=False,
)
```
Keep Draco disabled unless a matching decoder is bundled locally, ensuring zero external WASM dependency failures on static hosting.
