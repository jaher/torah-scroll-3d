"""Build the Silver Torah Breastplate (Tass / Choshen) in headless Blender,
inspired by the Ingwiller Synagogue reference (shield_2.jpg):
scalloped baroque shield plate, raised repousse scrolled border, twin spiral columns,
crowned Tablets of the Law (Luchot) with engraved Ten Commandments texture,
central parsha plaque frame, oval medallion, and draped silver suspension chain."""
import math
import os
import sys
import bpy
import bmesh
from mathutils import Vector

sys.path.insert(0, os.path.dirname(__file__))
from common import (
    ASSETS_MODELS, ASSETS_TEXTURES,
    reset_scene, create_lathe, make_pbr_mat, join_objects,
    bake_ao_jpg, render_previews, export_glb, set_smooth,
)


def make_scalloped_shield(name, w, h, thick, material):
    """Create a sculpted Baroque scalloped shield backplate lying flat on XY (face pointing +Z)."""
    bm = bmesh.new()
    n_ring = 96
    top_verts = []
    bot_verts = []

    for i in range(n_ring):
        ang = 2.0 * math.pi * i / n_ring
        ca, sa = math.cos(ang), math.sin(ang)
        # Superellipse-like baroque shield contour with subtle scalloped corner lobes
        rx = (w * 0.5) * (1.0 + 0.08 * math.cos(4.0 * ang) - 0.04 * math.sin(ang))
        ry = (h * 0.5) * (1.0 + 0.07 * math.cos(4.0 * ang) + 0.06 * math.sin(ang))
        # Soften into shield shape
        sx = math.copysign(abs(ca) ** 0.72, ca) * rx
        sy = math.copysign(abs(sa) ** 0.72, sa) * ry
        # Slight convex doming across shield
        dome = 0.004 * (1.0 - min(1.0, (sx / (w * 0.5)) ** 2 * 0.5 + (sy / (h * 0.5)) ** 2 * 0.5))
        top_verts.append(bm.verts.new((sx, sy, thick + dome)))
        bot_verts.append(bm.verts.new((sx, sy, 0.0)))

    # Center vertices for smooth convex face
    c_top = bm.verts.new((0.0, 0.0, thick + 0.008))
    c_bot = bm.verts.new((0.0, 0.0, 0.0))

    for i in range(n_ring):
        ni = (i + 1) % n_ring
        bm.faces.new((c_top, top_verts[i], top_verts[ni]))
        bm.faces.new((c_bot, bot_verts[ni], bot_verts[i]))
        bm.faces.new((bot_verts[i], bot_verts[ni], top_verts[ni], top_verts[i]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    uv = bm.loops.layers.uv.new("UVMap")
    for f in bm.faces:
        for l in f.loops:
            co = l.vert.co
            l[uv].uv = (co.x / w + 0.5, co.y / h + 0.5)

    # Save perimeter coords BEFORE freeing bm!
    rim_pts = [v.co.copy() for v in top_verts]

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(material)
    set_smooth(obj, 42.0)

    # Raised rolled beaded border rim following the exact shield perimeter
    bm_r = bmesh.new()
    r_seg = 12
    rim_rings = []
    for i in range(n_ring):
        p = rim_pts[i]
        p_next = rim_pts[(i + 1) % n_ring]
        p_prev = rim_pts[(i - 1) % n_ring]
        tan = (p_next - p_prev).normalized()
        up = Vector((0, 0, 1))
        out = tan.cross(up).normalized()
        ring = []
        rad = 0.0052
        for k in range(r_seg):
            a = 2.0 * math.pi * k / r_seg
            v = p + out * (rad * math.cos(a)) + up * (rad * math.sin(a) + 0.002)
            ring.append(bm_r.verts.new(v))
        rim_rings.append(ring)

    for i in range(n_ring):
        ni = (i + 1) % n_ring
        for k in range(r_seg):
            nk = (k + 1) % r_seg
            bm_r.faces.new((rim_rings[i][k], rim_rings[ni][k], rim_rings[ni][nk], rim_rings[i][nk]))
    bmesh.ops.recalc_face_normals(bm_r, faces=bm_r.faces)
    m_r = bpy.data.meshes.new(name + "_Rim")
    bm_r.to_mesh(m_r)
    bm_r.free()
    rim_obj = bpy.data.objects.new(name + "_Rim", m_r)
    bpy.context.collection.objects.link(rim_obj)
    set_smooth(rim_obj, 55.0)
    return obj, rim_obj


def build():
    reset_scene()

    luchot_tex = os.path.join(ASSETS_TEXTURES, "tass_luchot.jpg")
    plaque_tex = os.path.join(ASSETS_TEXTURES, "tass_plaque.jpg")
    repousse_tex = os.path.join(ASSETS_TEXTURES, "tass_repousse.jpg")

    mat_silver = make_pbr_mat(
        "TassSilver",
        base_color=(0.88, 0.87, 0.84, 1.0),
        metallic=0.98,
        roughness=0.18,
    )
    mat_silver_oxidized = make_pbr_mat(
        "TassSilverBase",
        base_color=(0.72, 0.70, 0.67, 1.0),
        metallic=0.92,
        roughness=0.34,
        image_path=repousse_tex,
    )
    mat_gold = make_pbr_mat(
        "TassGold",
        base_color=(0.94, 0.74, 0.25, 1.0),
        metallic=0.98,
        roughness=0.20,
    )
    mat_luchot = make_pbr_mat(
        "TassLuchot",
        base_color=(0.88, 0.86, 0.82, 1.0),
        metallic=0.88,
        roughness=0.26,
        image_path=luchot_tex,
    )
    mat_plaque = make_pbr_mat(
        "TassPlaque",
        base_color=(0.90, 0.84, 0.68, 1.0),
        metallic=0.84,
        roughness=0.26,
        image_path=plaque_tex,
    )

    parts = []
    # Shield dimensions: ~18.5 cm wide x 23.0 cm tall, resting flat on XY (face +Z)
    W, H = 0.185, 0.230
    shield, rim = make_scalloped_shield("TassPlate", W, H, 0.005, mat_silver_oxidized)
    rim.data.materials.append(mat_silver)
    parts.extend([shield, rim])

    # 2. Central Embossed Tablets of the Law (Luchot) with UV-mapped Ten Commandments engraving
    bm = bmesh.new()
    # Two arched tablet tops fused into a clean textured relief plaque
    lw, lh, lz = 0.078, 0.088, 0.0155
    cy_l = 0.025
    # Create clean subdivided plane with arched top silhouette
    nx, ny = 24, 16
    grid = []
    for j in range(ny + 1):
        v = j / ny
        row = []
        for i in range(nx + 1):
            u = i / nx
            x = (u - 0.5) * lw
            # Double-arch top curve (two domes side by side!)
            local_u = abs((u - 0.25) * 4.0) if u < 0.5 else abs((u - 0.75) * 4.0)
            arch_h = lh * (0.82 + 0.18 * math.sqrt(max(0.0, 1.0 - min(1.0, local_u) ** 2)))
            y = cy_l - lh * 0.45 + v * arch_h
            # Slight pillowed relief edge
            edge_dist = min(u, 1.0 - u, v, 1.0 - v)
            z = lz + 0.0025 * min(edge_dist * 8.0, 1.0)
            row.append(bm.verts.new((x, y, z)))
        grid.append(row)
    uv = bm.loops.layers.uv.new("UVMap")
    for j in range(ny):
        for i in range(nx):
            f = bm.faces.new((grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]))
            for loop in f.loops:
                co = loop.vert.co
                u_val = (co.x / lw) + 0.5
                v_val = (co.y - (cy_l - lh * 0.45)) / lh
                loop[uv].uv = (max(0.0, min(1.0, u_val)), max(0.0, min(1.0, v_val)))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ml = bpy.data.meshes.new("LuchotPlaque")
    bm.to_mesh(ml)
    bm.free()
    luchot_obj = bpy.data.objects.new("LuchotPlaque", ml)
    bpy.context.collection.objects.link(luchot_obj)
    luchot_obj.data.materials.append(mat_luchot)
    set_smooth(luchot_obj, 45.0)
    sol = luchot_obj.modifiers.new("Solidify", 'SOLIDIFY')
    sol.thickness = 0.006
    sol.offset = -1.0
    bpy.context.view_layer.objects.active = luchot_obj
    bpy.ops.object.modifier_apply(modifier=sol.name)
    parts.append(luchot_obj)

    # 3. Twin Classical Flanking Columns (Jachin & Boaz) with stepped plinth bases & Corinthian capitals
    col_prof = [
        (0.0115, 0.000), (0.0115, 0.007), (0.0092, 0.010), (0.0098, 0.014),
        (0.0072, 0.018), (0.0070, 0.055), (0.0065, 0.098), (0.0062, 0.112),
        (0.0082, 0.116), (0.0105, 0.122), (0.0122, 0.128), (0.0122, 0.132),
    ]
    for sx in (-0.056, 0.056):
        col = create_lathe(f"Col_{sx:.2f}", col_prof, segments=32, material=mat_silver)
        col.rotation_euler = (-math.pi * 0.5, 0.0, 0.0)
        col.location = (sx, -0.050, 0.012)
        parts.append(col)
        # Stepped gold plinth base & ornate gilded capital ring
        for cy_c, sy_c in [(-0.046, 0.010), (0.078, 0.012)]:
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(sx, cy_c, 0.013))
            c = bpy.context.active_object
            c.scale = (0.022, sy_c, 0.014)
            bpy.ops.object.transform_apply(scale=True)
            mod = c.modifiers.new("Bevel", 'BEVEL')
            mod.width = 0.002
            mod.segments = 2
            bpy.ops.object.modifier_apply(modifier=mod.name)
            c.data.materials.append(mat_gold)
            set_smooth(c, 40.0)
            parts.append(c)

    # 4. Sculpted Pierced 5-Arch Miniature Gold Crown cleanly perched ABOVE Tablets (y = 0.082..0.105, zero overlap!)
    # Crown base band
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.081, 0.016))
    cb = bpy.context.active_object
    cb.scale = (0.056, 0.009, 0.008)
    bpy.ops.object.transform_apply(scale=True)
    cb.data.materials.append(mat_gold)
    set_smooth(cb, 40.0)
    parts.append(cb)
    # 5 arched gold ribs rising cleanly to miniature summit orb at (0, 0.104, 0.019)
    for rx in (-0.024, -0.012, 0.0, 0.012, 0.024):
        bm_a = bmesh.new()
        prev_ring = None
        for k in range(9):
            tk = k / 8.0
            ax = rx * (1.0 - tk) * (1.0 + 0.25 * math.sin(tk * math.pi))
            ay = 0.084 + 0.020 * tk
            az = 0.0165 + 0.004 * math.sin(tk * math.pi)
            ring = []
            for s in range(8):
                a = 2.0 * math.pi * s / 8.0
                ring.append(bm_a.verts.new((ax + 0.0022 * math.cos(a), ay, az + 0.0022 * math.sin(a))))
            if prev_ring:
                for s in range(8):
                    ns = (s + 1) % 8
                    bm_a.faces.new((prev_ring[s], prev_ring[ns], ring[ns], ring[s]))
            prev_ring = ring
        bmesh.ops.recalc_face_normals(bm_a, faces=bm_a.faces)
        ma = bpy.data.meshes.new("MiniCrownArch")
        bm_a.to_mesh(ma)
        bm_a.free()
        ao = bpy.data.objects.new("MiniCrownArch", ma)
        bpy.context.collection.objects.link(ao)
        ao.data.materials.append(mat_gold)
        set_smooth(ao, 50.0)
        parts.append(ao)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=14, ring_count=10, radius=0.0048, location=(0.0, 0.106, 0.018))
    orb = bpy.context.active_object
    orb.data.materials.append(mat_gold)
    set_smooth(orb, 55.0)
    parts.append(orb)

    # 5. Framed Parsha/Festival Plaque inscribed "שבת" (UV-mapped with tass_plaque.jpg — NO blank brick!)
    bm_p = bmesh.new()
    pw, ph, pz = 0.056, 0.021, 0.0165
    cy_p = -0.042
    v0 = bm_p.verts.new((-pw * 0.5, cy_p - ph * 0.5, pz))
    v1 = bm_p.verts.new(( pw * 0.5, cy_p - ph * 0.5, pz))
    v2 = bm_p.verts.new(( pw * 0.5, cy_p + ph * 0.5, pz))
    v3 = bm_p.verts.new((-pw * 0.5, cy_p + ph * 0.5, pz))
    uv_p = bm_p.loops.layers.uv.new("UVMap")
    fp = bm_p.faces.new((v0, v1, v2, v3))
    uv_coords = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
    for loop, uvc in zip(fp.loops, uv_coords):
        loop[uv_p].uv = uvc
    mp = bpy.data.meshes.new("ShabbatPlaque")
    bm_p.to_mesh(mp)
    bm_p.free()
    plaque = bpy.data.objects.new("ShabbatPlaque", mp)
    bpy.context.collection.objects.link(plaque)
    plaque.data.materials.append(mat_plaque)
    sol_p = plaque.modifiers.new("Solidify", 'SOLIDIFY')
    sol_p.thickness = 0.0045
    sol_p.offset = -1.0
    bpy.context.view_layer.objects.active = plaque
    bpy.ops.object.modifier_apply(modifier=sol_p.name)
    parts.append(plaque)

    # Chased decorative gold bezel + silver cartouche medallion below plaque (zero clipping)
    bpy.ops.mesh.primitive_torus_add(
        major_radius=0.026, minor_radius=0.0028,
        major_segments=32, minor_segments=12,
        location=(0.0, -0.079, 0.012),
    )
    ob = bpy.context.active_object
    ob.scale = (1.28, 0.72, 1.0)
    bpy.ops.object.transform_apply(scale=True)
    ob.data.materials.append(mat_gold)
    set_smooth(ob, 55.0)
    parts.append(ob)

    bpy.ops.mesh.primitive_uv_sphere_add(segments=28, ring_count=14, radius=1.0, location=(0.0, -0.079, 0.011))
    oval = bpy.context.active_object
    oval.scale = (0.031, 0.017, 0.0045)
    bpy.ops.object.transform_apply(scale=True)
    oval.data.materials.append(mat_silver_oxidized)
    set_smooth(oval, 55.0)
    parts.append(oval)

    # 6. Three Miniature Hanging Silver Bells along the bottom scalloped edge
    for bx in (-0.044, 0.0, 0.044):
        bpy.ops.mesh.primitive_cone_add(vertices=18, radius1=0.0075, radius2=0.003, depth=0.015,
                                        location=(bx, -0.124, 0.007), rotation=(math.pi * 0.5, 0.0, 0.0))
        bl = bpy.context.active_object
        bl.data.materials.append(mat_silver)
        set_smooth(bl, 45.0)
        parts.append(bl)

    # 7. Solid Cast Suspension Lugs anchored onto top rim + Draped Silver Chain Arc
    for sx in (-0.062, 0.062):
        bpy.ops.mesh.primitive_torus_add(
            major_radius=0.0068, minor_radius=0.0018,
            major_segments=20, minor_segments=10, location=(sx, 0.114, 0.008),
        )
        r = bpy.context.active_object
        r.data.materials.append(mat_silver)
        parts.append(r)

    n_links = 23
    for k in range(n_links):
        t = k / (n_links - 1)
        x = -0.062 + 0.124 * t
        y = 0.118 + 0.048 * math.sin(t * math.pi)
        ang_z = math.atan2(0.048 * math.pi * math.cos(t * math.pi), 0.124)
        bpy.ops.mesh.primitive_torus_add(
            major_radius=0.0048, minor_radius=0.0014,
            major_segments=16, minor_segments=8,
            location=(x, y, 0.006),
            rotation=(0.35 if k % 2 == 0 else -0.35, 0.0, ang_z),
        )
        lk = bpy.context.active_object
        lk.data.materials.append(mat_silver)
        set_smooth(lk, 45.0)
        parts.append(lk)

    for p in parts:
        bpy.ops.object.select_all(action='DESELECT')
        p.select_set(True)
        bpy.context.view_layer.objects.active = p
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    tass = join_objects(parts, "TassBreastplate")

    bake_ao_jpg(tass, os.path.join(ASSETS_TEXTURES, "tass_ao.jpg"), size=1024, samples=24)

    render_previews([tass], "tass", angles=[
        ("hero", 22, 48, 2.3),
        ("top", 0, 75, 2.1),
    ])

    export_glb([tass], os.path.join(ASSETS_MODELS, "tass.glb"))


if __name__ == "__main__":
    build()
