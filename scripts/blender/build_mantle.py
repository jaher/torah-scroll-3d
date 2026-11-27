"""Build the folded/draped Royal Crimson Velvet Torah Mantle (Me'il) with gold embroidery
in headless Blender, resting gracefully beside the open scroll on the bimah table."""
import math
import os
import sys
import bpy
import bmesh
from mathutils import Vector

sys.path.insert(0, os.path.dirname(__file__))
from common import (
    ASSETS_MODELS, ASSETS_TEXTURES,
    reset_scene, make_pbr_mat, join_objects,
    bake_ao_jpg, render_previews, export_glb, set_smooth,
)


def make_velvet_mantle_mat():
    mat = bpy.data.materials.new("VelvetMantleGold")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    if "Sheen" in bsdf.inputs:
        bsdf.inputs["Sheen"].default_value = 0.75
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    # Albedo texture
    tex_col = nt.nodes.new("ShaderNodeTexImage")
    tex_col.image = bpy.data.images.load(os.path.join(ASSETS_TEXTURES, "mantle_albedo.jpg"), check_existing=True)
    nt.links.new(tex_col.outputs["Color"], bsdf.inputs["Base Color"])

    # Metallic texture (gold embroidery gleams, velvet stays non-metallic)
    tex_met = nt.nodes.new("ShaderNodeTexImage")
    img_m = bpy.data.images.load(os.path.join(ASSETS_TEXTURES, "mantle_metal.jpg"), check_existing=True)
    img_m.colorspace_settings.name = 'Non-Color'
    tex_met.image = img_m
    nt.links.new(tex_met.outputs["Color"], bsdf.inputs["Metallic"])

    # Roughness texture
    tex_rgh = nt.nodes.new("ShaderNodeTexImage")
    img_r = bpy.data.images.load(os.path.join(ASSETS_TEXTURES, "mantle_rough.jpg"), check_existing=True)
    img_r.colorspace_settings.name = 'Non-Color'
    tex_rgh.image = img_r
    nt.links.new(tex_rgh.outputs["Color"], bsdf.inputs["Roughness"])

    # Subtle bump from gold embroidery relief
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.22
    bump.inputs["Distance"].default_value = 0.0025
    nt.links.new(tex_met.outputs["Color"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def build():
    reset_scene()

    mat_mantle = make_velvet_mantle_mat()
    mat_gold = make_pbr_mat(
        "MantleGoldTrim",
        base_color=(0.88, 0.69, 0.24, 1.0),
        metallic=0.92,
        roughness=0.28,
    )

    # Sculpted resting/draped velvet Torah Mantle lying gracefully flat/softly pillowed on the bimah
    # Length (along Y) ~ 0.42 m, Width (along X) ~ 0.24 m, soft pillowed drapery height ~ 0.062 m
    # Resting on Z = 0.0; embroidered crown & כתר תורה face directly UP (+Z) so they are richly visible!
    bm = bmesh.new()
    nx, ny = 48, 56
    W, L = 0.25, 0.44
    H_peak = 0.056

    grid_top = []
    grid_bot = []

    for j in range(ny + 1):
        v = j / ny  # 0 at bottom hem (-Y), 1 at top collar (+Y)
        y = (v - 0.5) * L
        # Natural mantle silhouette: slightly narrower at top collar, flaring gently toward bottom hem
        half_w = (W * 0.5) * (1.06 - 0.16 * v + 0.03 * math.sin(v * math.pi * 2.5))
        row_t = []
        row_b = []
        for i in range(nx + 1):
            u = i / nx  # 0 left edge .. 1 right edge
            x_norm = (u - 0.5) * 2.0  # -1 .. +1
            x = x_norm * half_w

            # Pillowed cross-section (thick soft folded velvet cylinder flattened by gravity)
            arch = math.sqrt(max(0.0, 1.0 - min(1.0, abs(x_norm) ** 2.2)))
            # Organic lengthwise cloth folds & soft creases
            fold1 = 0.0065 * math.sin(x_norm * 5.2 + v * 3.1) * arch
            fold2 = 0.0040 * math.cos(v * 9.5 - x_norm * 2.8) * arch
            # Subtle gather near top collar (v > 0.85)
            collar_pinch = 1.0 - 0.28 * max(0.0, (v - 0.82) / 0.18) ** 1.5
            z_top = max(0.006, H_peak * arch * collar_pinch + fold1 + fold2)
            # Bottom surface rests gently on Z=0 with slight rounded edge curl
            z_bot = 0.003 * (1.0 - arch)

            row_t.append(bm.verts.new((x, y, z_top)))
            row_b.append(bm.verts.new((x, y, z_bot)))
        grid_top.append(row_t)
        grid_bot.append(row_b)

    uv = bm.loops.layers.uv.new("UVMap")

    # Top face (maps u in [0.12..0.88] so the central embroidery fills the top beautifully!)
    for j in range(ny):
        for i in range(nx):
            ft = bm.faces.new((grid_top[j][i], grid_top[j][i + 1], grid_top[j + 1][i + 1], grid_top[j + 1][i]))
            for loop in ft.loops:
                co = loop.vert.co
                uu = 0.5 + (co.x / (W * 1.15))
                vv = 0.04 + 0.92 * ((co.y / L) + 0.5)
                loop[uv].uv = (max(0.01, min(0.99, uu)), max(0.01, min(0.99, vv)))

            # Bottom face
            fb = bm.faces.new((grid_bot[j][i], grid_bot[j + 1][i], grid_bot[j + 1][i + 1], grid_bot[j][i + 1]))
            for loop in fb.loops:
                loop[uv].uv = (0.05, 0.5)

    # Stitch left, right, front, back edges cleanly
    for j in range(ny):
        # Left edge (i=0)
        bm.faces.new((grid_bot[j][0], grid_top[j][0], grid_top[j + 1][0], grid_bot[j + 1][0]))
        # Right edge (i=nx)
        bm.faces.new((grid_bot[j][nx], grid_bot[j + 1][nx], grid_top[j + 1][nx], grid_top[j][nx]))
    for i in range(nx):
        # Bottom hem (j=0)
        bm.faces.new((grid_bot[0][i], grid_bot[0][i + 1], grid_top[0][i + 1], grid_top[0][i]))
        # Top collar (j=ny)
        bm.faces.new((grid_bot[ny][i], grid_top[ny][i], grid_top[ny][i + 1], grid_bot[ny][i + 1]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("VelvetMantleMesh")
    bm.to_mesh(mesh)
    bm.free()

    mantle_body = bpy.data.objects.new("VelvetMantleBody", mesh)
    bpy.context.collection.objects.link(mantle_body)
    mantle_body.data.materials.append(mat_mantle)
    set_smooth(mantle_body, 60.0)

    parts = [mantle_body]

    # Twin gold-rimmed top collar openings (where the Atzei Chayim upper handles emerge when dressed!)
    for sx in (-0.045, 0.045):
        bpy.ops.mesh.primitive_torus_add(
            major_radius=0.018, minor_radius=0.0045,
            major_segments=28, minor_segments=12,
            location=(sx, L * 0.48, 0.025),
            rotation=(math.pi * 0.45, 0.0, 0.0),
        )
        grom = bpy.context.active_object
        grom.data.materials.append(mat_gold)
        set_smooth(grom, 50.0)
        parts.append(grom)

    # Plush gold bullion cord trim piping along left & right seams
    for sx_sign in (-1.0, 1.0):
        bpy.ops.mesh.primitive_cylinder_add(
            vertices=14, radius=0.004, depth=L * 0.94,
            location=(sx_sign * W * 0.49, 0.0, 0.011),
            rotation=(math.pi * 0.5, 0.0, sx_sign * 0.075),
        )
        cord = bpy.context.active_object
        cord.data.materials.append(mat_gold)
        set_smooth(cord, 45.0)
        parts.append(cord)

    # Plush 3D gold bullion fringe tassels along the bottom hem of the velvet mantle
    n_fringe = 26
    for i in range(n_fringe):
        fx = -W * 0.48 + W * 0.96 * (i / (n_fringe - 1))
        bpy.ops.mesh.primitive_cylinder_add(
            vertices=8, radius=0.0032, depth=0.026,
            location=(fx, -L * 0.5 - 0.012, 0.006),
            rotation=(math.pi * 0.5, 0.0, 0.0),
        )
        fr = bpy.context.active_object
        fr.data.materials.append(mat_gold)
        set_smooth(fr, 45.0)
        parts.append(fr)

    for p in parts:
        bpy.ops.object.select_all(action='DESELECT')
        p.select_set(True)
        bpy.context.view_layer.objects.active = p
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    mantle = join_objects(parts, "TorahMantle")

    bake_ao_jpg(mantle, os.path.join(ASSETS_TEXTURES, "mantle_ao.jpg"), size=1024, samples=24)

    render_previews([mantle], "mantle", angles=[
        ("hero", 24, 46, 3.1),
        ("top", 0, 82, 2.85),
    ])

    export_glb([mantle], os.path.join(ASSETS_MODELS, "mantle.glb"))


if __name__ == "__main__":
    build()
