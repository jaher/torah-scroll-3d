"""Shared Blender 3.4 utilities for torah-scroll-3d headless modeling, Cycles AO baking, preview renders, and GLB export."""
import math
import os
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler

ASSETS_MODELS = "/workspace/assets/models"
ASSETS_TEXTURES = "/workspace/assets/textures"
PREVIEWS_DIR = "/tmp/previews"


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.scale_length = 1.0
    os.makedirs(ASSETS_MODELS, exist_ok=True)
    os.makedirs(ASSETS_TEXTURES, exist_ok=True)
    os.makedirs(PREVIEWS_DIR, exist_ok=True)
    return scene


def set_smooth(obj, angle_deg=35.0):
    if obj.type != 'MESH':
        return
    mesh = obj.data
    for p in mesh.polygons:
        p.use_smooth = True
    mesh.use_auto_smooth = True
    mesh.auto_smooth_angle = math.radians(angle_deg)


def recalc_normals(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()


def create_lathe(name, profile_rz, segments=64, cap_bottom=True, cap_top=True, material=None):
    """Create a smooth surface of revolution around the Z axis from [(r, z), ...] profile points."""
    bm = bmesh.new()
    rings = []
    for r, z in profile_rz:
        ring = []
        r_safe = max(r, 1e-5)
        for i in range(segments):
            ang = 2.0 * math.pi * i / segments
            v = bm.verts.new((r_safe * math.cos(ang), r_safe * math.sin(ang), z))
            ring.append(v)
        rings.append(ring)

    for j in range(len(rings) - 1):
        r0, r1 = rings[j], rings[j + 1]
        for i in range(segments):
            ni = (i + 1) % segments
            bm.faces.new((r0[i], r0[ni], r1[ni], r1[i]))

    if cap_bottom and profile_rz[0][0] > 1e-4:
        c = bm.verts.new((0.0, 0.0, profile_rz[0][1]))
        r0 = rings[0]
        for i in range(segments):
            ni = (i + 1) % segments
            bm.faces.new((c, r0[ni], r0[i]))

    if cap_top and profile_rz[-1][0] > 1e-4:
        c = bm.verts.new((0.0, 0.0, profile_rz[-1][1]))
        rt = rings[-1]
        for i in range(segments):
            ni = (i + 1) % segments
            bm.faces.new((c, rt[i], rt[ni]))

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    # Cylindrical UV unwrap
    uv_layer = bm.loops.layers.uv.new("UVMap")
    z_min = min(p[1] for p in profile_rz)
    z_max = max(p[1] for p in profile_rz)
    z_span = max(z_max - z_min, 1e-4)
    for f in bm.faces:
        for loop in f.loops:
            co = loop.vert.co
            u = (math.atan2(co.y, co.x) / (2.0 * math.pi)) + 0.5
            v = (co.z - z_min) / z_span
            loop[uv_layer].uv = (u, v)

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    set_smooth(obj, 38.0)
    if material:
        obj.data.materials.append(material)
    return obj


def make_pbr_mat(name, base_color=(0.8, 0.8, 0.8, 1.0), metallic=0.0, roughness=0.45,
                 coat=0.0, sheen=0.0, noise_scale=0.0, noise_bump=0.0,
                 color_var=0.0, image_path=None):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = base_color
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if "Clearcoat" in bsdf.inputs:
        bsdf.inputs["Clearcoat"].default_value = coat
    if "Sheen" in bsdf.inputs:
        bsdf.inputs["Sheen"].default_value = sheen

    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    if image_path and os.path.exists(image_path):
        tex = nt.nodes.new("ShaderNodeTexImage")
        img = bpy.data.images.load(image_path, check_existing=True)
        tex.image = img
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    elif noise_scale > 0.0:
        tc = nt.nodes.new("ShaderNodeTexCoord")
        noise = nt.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = noise_scale
        noise.inputs["Detail"].default_value = 6.0
        noise.inputs["Roughness"].default_value = 0.6
        nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])

        if color_var > 0.0:
            mix = nt.nodes.new("ShaderNodeMixRGB")
            mix.blend_type = 'MIX'
            mix.inputs["Color1"].default_value = (
                max(0.0, base_color[0] * (1.0 - color_var)),
                max(0.0, base_color[1] * (1.0 - color_var)),
                max(0.0, base_color[2] * (1.0 - color_var)),
                1.0,
            )
            mix.inputs["Color2"].default_value = (
                min(1.0, base_color[0] * (1.0 + color_var)),
                min(1.0, base_color[1] * (1.0 + color_var)),
                min(1.0, base_color[2] * (1.0 + color_var)),
                1.0,
            )
            nt.links.new(noise.outputs["Fac"], mix.inputs["Fac"])
            nt.links.new(mix.outputs["Color"], bsdf.inputs["Base Color"])

        if noise_bump > 0.0:
            bump = nt.nodes.new("ShaderNodeBump")
            bump.inputs["Strength"].default_value = noise_bump
            bump.inputs["Distance"].default_value = 0.002
            nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
            nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def smart_uv_unwrap(objs, island_margin=0.02):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        if o.type == 'MESH':
            o.select_set(True)
            bpy.context.view_layer.objects.active = o
            if not o.data.uv_layers:
                o.data.uv_layers.new(name="UVMap")
            bpy.ops.object.mode_set(mode='EDIT')
            bpy.ops.mesh.select_all(action='SELECT')
            bpy.ops.uv.smart_project(angle_limit=math.radians(66.0), island_margin=island_margin)
            bpy.ops.object.mode_set(mode='OBJECT')
            o.select_set(False)


def join_objects(objs, name):
    bpy.ops.object.select_all(action='DESELECT')
    mesh_objs = [o for o in objs if o.type == 'MESH']
    for o in mesh_objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = mesh_objs[0]
    if len(mesh_objs) > 1:
        bpy.ops.object.join()
    joined = bpy.context.active_object
    joined.name = name
    return joined


def bake_ao_jpg(obj, out_jpg_path, size=1024, samples=24):
    """Bake Cycles Ambient Occlusion onto a dedicated UV_AO channel and save to JPG."""
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = samples
    scene.cycles.use_denoising = False
    scene.cycles.use_adaptive_sampling = False
    scene.cycles.max_bounces = 2
    scene.render.bake.use_clear = True
    scene.render.bake.margin = 6

    # Ensure bright white World exists so Cycles AO rays measure true sky occlusion (never pitch black!)
    prev_world = scene.world
    ao_world = bpy.data.worlds.new("AO_Bake_World")
    ao_world.use_nodes = True
    bg = ao_world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
        bg.inputs["Strength"].default_value = 1.0
    ao_world.light_settings.distance = 0.35
    scene.world = ao_world

    # Triangulate any n-gons (>4 verts) so Cycles tangent space & glTF tangent export never abort!
    bm_tri = bmesh.new()
    bm_tri.from_mesh(obj.data)
    ngons = [f for f in bm_tri.faces if len(f.verts) > 4]
    if ngons:
        bmesh.ops.triangulate(bm_tri, faces=ngons)
        bm_tri.to_mesh(obj.data)
    bm_tri.free()
    obj.data.update()

    # Ensure clean non-overlapping UV channel for baking
    if "UV_AO" not in obj.data.uv_layers:
        uv_ao = obj.data.uv_layers.new(name="UV_AO")
    else:
        uv_ao = obj.data.uv_layers["UV_AO"]
    obj.data.uv_layers.active = uv_ao
    uv_ao.active_render = True

    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(66.0), island_margin=0.015)
    bpy.ops.object.mode_set(mode='OBJECT')

    img = bpy.data.images.new(name="AO_Bake", width=size, height=size)

    # Bake using Cycles ShaderNodeAmbientOcclusion -> Emission (type='EMIT') so metallic & rough surfaces
    # alike receive crisp, physically accurate Cycles raytraced crevice occlusion!
    orig_mats = list(obj.data.materials)
    orig_mat_indices = [p.material_index for p in obj.data.polygons]

    ao_mat = bpy.data.materials.new("TempAOBakeMat")
    ao_mat.use_nodes = True
    nt = ao_mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    emit = nt.nodes.new("ShaderNodeEmission")
    ao_node = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao_node.samples = samples
    ao_node.inputs["Distance"].default_value = 0.28
    nt.links.new(ao_node.outputs["AO"], emit.inputs["Color"])
    nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])

    tex_node = nt.nodes.new("ShaderNodeTexImage")
    tex_node.image = img
    tex_node.select = True
    nt.nodes.active = tex_node

    obj.data.materials.clear()
    obj.data.materials.append(ao_mat)
    for p in obj.data.polygons:
        p.material_index = 0

    bpy.ops.object.bake(type='EMIT')

    import numpy as np
    from PIL import Image as PILImage
    px = np.array(img.pixels[:], dtype=np.float32).reshape((size, size, 4))
    # Blender image row 0 is V=0; Three.js aoMap uses flipY=false (row 0 = V=0) -> save without flip!
    rgb = np.clip(px[:, :, :3] * 255.0, 0, 255).astype(np.uint8)
    PILImage.fromarray(rgb, 'RGB').save(out_jpg_path, quality=90)

    # Restore original materials and per-polygon material indices cleanly!
    obj.data.materials.clear()
    for m in orig_mats:
        obj.data.materials.append(m)
    for p, idx in zip(obj.data.polygons, orig_mat_indices):
        p.material_index = idx
    bpy.data.materials.remove(ao_mat)
    scene.world = prev_world
    bpy.data.worlds.remove(ao_world)

    # Restore primary UVMap as active for base textures, while keeping UV_AO as UV1 (uv2 in glTF/Three.js!)
    if "UVMap" in obj.data.uv_layers:
        obj.data.uv_layers.active = obj.data.uv_layers["UVMap"]
        obj.data.uv_layers["UVMap"].active_render = True

    print(f"Baked Cycles AO ({size}x{size}, {samples} spp) -> {out_jpg_path}")


def render_previews(objs, prefix, angles=None, res=(768, 576), samples=28):
    """Render studio Cycles preview PNGs of the asset for visual verification against references."""
    if os.environ.get("SKIP_PREVIEWS") == "1":
        return []
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    try:
        scene.cycles.denoiser = 'OPENIMAGEDENOISE'
    except Exception:
        scene.cycles.use_denoising = False
    scene.render.resolution_x = res[0]
    scene.render.resolution_y = res[1]
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.view_settings.view_transform = 'Filmic'
    scene.view_settings.look = 'Medium High Contrast'

    # Compute bounding box of target objects
    pts = []
    for o in objs:
        if o.type == 'MESH':
            for corner in o.bound_box:
                pts.append(o.matrix_world @ Vector(corner))
    bmin = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    bmax = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    center = (bmin + bmax) * 0.5
    radius = max((bmax - bmin).length * 0.5, 0.05)

    # Studio backdrop & world
    world = bpy.data.worlds.new("StudioWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.045, 0.042, 0.048, 1.0)
        bg.inputs["Strength"].default_value = 0.7

    studio_objs = []
    # Matte floor plane under bmin.z
    bpy.ops.mesh.primitive_plane_add(size=radius * 12.0, location=(center.x, center.y, bmin.z - 0.001))
    floor = bpy.context.active_object
    floor.data.materials.append(make_pbr_mat("StudioFloor", base_color=(0.08, 0.075, 0.07, 1.0), roughness=0.75))
    studio_objs.append(floor)

    # Key, Fill, Rim lights
    def add_area(name, loc, target, energy, color, size):
        ld = bpy.data.lights.new(name, type='AREA')
        ld.energy = energy
        ld.color = color
        ld.size = size
        lo = bpy.data.objects.new(name, ld)
        bpy.context.collection.objects.link(lo)
        lo.location = loc
        direction = target - loc
        lo.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
        studio_objs.append(lo)

    d = radius * 3.0
    add_area("Key", center + Vector((d * 0.85, -d * 0.9, d * 1.1)), center, 80.0 * (radius ** 2 + 0.15), (1.0, 0.91, 0.78), radius * 1.6)
    add_area("Fill", center + Vector((-d * 1.0, -d * 0.6, d * 0.6)), center, 32.0 * (radius ** 2 + 0.15), (0.78, 0.86, 1.0), radius * 2.0)
    add_area("Rim", center + Vector((-d * 0.3, d * 1.1, d * 0.9)), center, 55.0 * (radius ** 2 + 0.15), (1.0, 0.96, 0.88), radius * 1.4)

    cam_data = bpy.data.cameras.new("PreviewCam")
    cam_data.lens = 55.0
    cam = bpy.data.objects.new("PreviewCam", cam_data)
    bpy.context.collection.objects.link(cam)
    scene.camera = cam
    studio_objs.append(cam)

    if angles is None:
        angles = [
            ("hero", 32, 22, 2.35),
            ("front", 0, 12, 2.25),
        ]

    rendered = []
    for tag, az_deg, el_deg, dist_mult in angles:
        az = math.radians(az_deg)
        el = math.radians(el_deg)
        dist = radius * dist_mult
        cam.location = center + Vector((
            dist * math.cos(el) * math.sin(az),
            -dist * math.cos(el) * math.cos(az),
            dist * math.sin(el),
        ))
        cam.rotation_euler = (center - cam.location).to_track_quat('-Z', 'Y').to_euler()
        out_png = os.path.join(PREVIEWS_DIR, f"{prefix}_{tag}.png")
        scene.render.filepath = out_png
        bpy.ops.render.render(write_still=True)
        rendered.append(out_png)
        print(f"Preview rendered -> {out_png}")

    # Remove studio helper objects before export
    for so in studio_objs:
        bpy.data.objects.remove(so, do_unlink=True)
    return rendered


def export_glb(objs, out_path):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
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
    size_kb = os.path.getsize(out_path) / 1024.0
    print(f"Exported GLB ({size_kb:.1f} KB) -> {out_path}")
