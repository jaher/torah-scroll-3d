"""Build the stately synagogue Bimah reading table (Shulhan) in headless Blender:
carved dark walnut cabinetwork, fluted pilasters, stepped crown/plinth moldings,
brass trim inlay, 5-degree ergonomic sloped reading top, and plush draped crimson
velvet bimah cover (mappah) with gold bullion fringe and corner tassels."""
import math
import os
import sys
import bpy
import bmesh
from mathutils import Vector, Matrix

sys.path.insert(0, os.path.dirname(__file__))
from common import (
    ASSETS_MODELS, ASSETS_TEXTURES,
    reset_scene, make_pbr_mat, join_objects,
    bake_ao_jpg, render_previews, export_glb, set_smooth,
)


def add_box(name, size, loc, material, bevel=0.004, rot=(0.0, 0.0, 0.0)):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=rot)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = size
    bpy.ops.object.transform_apply(scale=True)
    if bevel > 0.0:
        mod = obj.modifiers.new("Bevel", 'BEVEL')
        mod.width = bevel
        mod.segments = 2
        bpy.ops.object.modifier_apply(modifier=mod.name)
    obj.data.materials.append(material)
    set_smooth(obj, 35.0)
    return obj


def build_velvet_cloth(w, d, z_center, slope_rad, drape_drop, mat_velvet, mat_gold):
    """Build a sculpted draped velvet runner/tablecloth resting over the sloped tabletop
    with organic corner folds, gold braided border, and bullion fringe."""
    parts = []
    # Main cloth mesh subdivided so vertices fold organically over the 4 edges
    nx, ny = 48, 36
    # Total unfolded cloth size
    cw = w + 2.0 * drape_drop
    cd = d + 2.0 * drape_drop
    bm = bmesh.new()
    grid = []

    hw = w * 0.5
    hd = d * 0.5
    cos_s = math.cos(slope_rad)
    sin_s = math.sin(slope_rad)

    for j in range(ny + 1):
        v = j / ny
        raw_y = (v - 0.5) * cd
        row = []
        for i in range(nx + 1):
            u = i / nx
            raw_x = (u - 0.5) * cw

            # Clamp on tabletop vs overhang drape
            over_x = max(0.0, abs(raw_x) - hw)
            over_y = max(0.0, abs(raw_y) - hd)
            over = math.sqrt(over_x * over_x + over_y * over_y)

            sx = math.copysign(min(abs(raw_x), hw), raw_x)
            sy = math.copysign(min(abs(raw_y), hd), raw_y)

            # Tabletop surface z at (sx, sy): front edge is at -Y (toward viewer in Blender),
            # back edge is at +Y (higher by sin_s * sy)
            table_z = z_center + sy * math.tan(slope_rad) + 0.004

            if over <= 1e-5:
                # Flat on table with tiny subtle velvet loft
                px, py, pz = sx, sy, table_z + 0.0005 * math.sin(sx * 9.0) * math.cos(sy * 9.0)
            else:
                # Smoothly round over the rim (radius 0.018m) then hang downward with gentle pleats
                r_bend = 0.018
                if over < r_bend * math.pi * 0.5:
                    ang = over / r_bend
                    out_d = r_bend * math.sin(ang)
                    drop_z = r_bend * (1.0 - math.cos(ang))
                else:
                    rem = over - r_bend * math.pi * 0.5
                    out_d = r_bend + rem * 0.09
                    drop_z = r_bend + rem * 0.995

                dir_x = (over_x / over) * (1.0 if raw_x >= 0 else -1.0)
                dir_y = (over_y / over) * (1.0 if raw_y >= 0 else -1.0)
                # Subtle organic cloth ripple along hanging hem
                ripple = 0.0065 * math.sin(sx * 16.0 + sy * 14.0) * min(drop_z / drape_drop, 1.0)
                px = sx + dir_x * (out_d + ripple)
                py = sy + dir_y * (out_d + ripple)
                pz = table_z - drop_z

            row.append(bm.verts.new((px, py, pz)))
        grid.append(row)

    for j in range(ny):
        for i in range(nx):
            bm.faces.new((grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    uv = bm.loops.layers.uv.new("UVMap")
    for f in bm.faces:
        for l in f.loops:
            co = l.vert.co
            l[uv].uv = (co.x / cw + 0.5, co.y / cd + 0.5)

    mesh = bpy.data.meshes.new("VelvetCloth")
    bm.to_mesh(mesh)
    bm.free()
    cloth = bpy.data.objects.new("VelvetCloth", mesh)
    bpy.context.collection.objects.link(cloth)
    cloth.data.materials.append(mat_velvet)
    set_smooth(cloth, 60.0)

    # Give velvet cloth real 3mm thickness so underside never clips
    sol = cloth.modifiers.new("Solidify", 'SOLIDIFY')
    sol.thickness = 0.0035
    sol.offset = -1.0
    bpy.context.view_layer.objects.active = cloth
    bpy.ops.object.modifier_apply(modifier=sol.name)
    parts.append(cloth)

    # Lush continuous gold bullion fringe valance along the bottom hem of the velvet drape
    hem_z_front = z_center - hd * math.tan(slope_rad) + 0.004 - drape_drop + 0.012
    hem_z_back = z_center + hd * math.tan(slope_rad) + 0.004 - drape_drop + 0.012
    trim_y_front = -(hd + 0.039)
    trim_y_back = (hd + 0.039)
    trim_x = hw + 0.039

    parts.append(add_box("GoldHemFront", (w + 0.082, 0.014, 0.022), (0.0, trim_y_front, hem_z_front), mat_gold, bevel=0.003))
    parts.append(add_box("GoldHemBack", (w + 0.082, 0.014, 0.022), (0.0, trim_y_back, hem_z_back), mat_gold, bevel=0.003))
    for sx in (-trim_x, trim_x):
        parts.append(add_box(f"GoldHemSide_{sx:.1f}", (0.014, d + 0.082, 0.022),
                             (sx, 0.0, (hem_z_front + hem_z_back) * 0.5), mat_gold, bevel=0.003,
                             rot=(slope_rad, 0.0, 0.0)))

    # Hanging gold bullion fringe tassels densely spaced along front & side hems
    n_fringe = 44
    for i in range(n_fringe):
        fx = -hw - 0.02 + (w + 0.04) * (i / (n_fringe - 1))
        bpy.ops.mesh.primitive_cylinder_add(
            vertices=8, radius=0.0045, depth=0.034,
            location=(fx, trim_y_front, hem_z_front - 0.025),
        )
        fr = bpy.context.active_object
        fr.data.materials.append(mat_gold)
        set_smooth(fr, 45.0)
        parts.append(fr)

    # Gold corner tassels hanging from the 4 corners of the velvet cloth
    for cx in (-trim_x, trim_x):
        for cy, hz in ((trim_y_front, hem_z_front), (trim_y_back, hem_z_back)):
            bpy.ops.mesh.primitive_uv_sphere_add(segments=14, ring_count=10, radius=0.013, location=(cx, cy, hz - 0.016))
            kn = bpy.context.active_object
            kn.data.materials.append(mat_gold)
            set_smooth(kn, 50.0)
            parts.append(kn)
            bpy.ops.mesh.primitive_cone_add(vertices=18, radius1=0.018, radius2=0.007, depth=0.052, location=(cx, cy, hz - 0.048))
            ts = bpy.context.active_object
            ts.data.materials.append(mat_gold)
            set_smooth(ts, 45.0)
            parts.append(ts)

    return parts


def build():
    reset_scene()

    walnut_tex = os.path.join(ASSETS_TEXTURES, "walnut_wood.jpg")
    mat_walnut = make_pbr_mat(
        "BimahWalnut",
        base_color=(0.14, 0.072, 0.035, 1.0),
        metallic=0.0,
        roughness=0.34,
        coat=0.22,
        image_path=walnut_tex,
    )
    mat_walnut_panel = make_pbr_mat(
        "BimahWalnutPanel",
        base_color=(0.09, 0.044, 0.020, 1.0),
        metallic=0.0,
        roughness=0.38,
        coat=0.18,
        image_path=walnut_tex,
    )
    mat_brass = make_pbr_mat(
        "BimahBrass",
        base_color=(0.82, 0.63, 0.25, 1.0),
        metallic=0.92,
        roughness=0.28,
    )
    mat_velvet = make_pbr_mat(
        "BimahCrimsonVelvet",
        base_color=(0.24, 0.022, 0.032, 1.0),
        metallic=0.0,
        roughness=0.88,
        sheen=0.85,
        noise_scale=45.0,
        noise_bump=0.06,
        color_var=0.15,
    )
    mat_gold_fringe = make_pbr_mat(
        "GoldBullion",
        base_color=(0.86, 0.67, 0.22, 1.0),
        metallic=0.85,
        roughness=0.32,
        noise_scale=60.0,
        noise_bump=0.18,
    )

    parts = []

    # Table dimensions (meters): 1.92m wide x 1.06m deep x 0.90m center height
    # Resting on Z = 0.0 (floor). Front faces -Y (becomes +Z toward viewer in Three.js!)
    W = 1.92
    D = 1.06
    H_center = 0.90
    slope_deg = 5.0
    slope_rad = math.radians(slope_deg)

    # 1. Stepped Base Plinth resting on Z=0
    parts.append(add_box("BasePlinthBottom", (W - 0.06, D - 0.06, 0.055), (0.0, 0.0, 0.0275), mat_walnut, bevel=0.006))
    parts.append(add_box("BasePlinthMid",    (W - 0.11, D - 0.11, 0.045), (0.0, 0.0, 0.075),  mat_walnut_panel, bevel=0.005))
    parts.append(add_box("BasePlinthTrim",   (W - 0.13, D - 0.13, 0.022), (0.0, 0.0, 0.105),  mat_brass, bevel=0.003))

    # 2. Main Cabinet Body (z from 0.115 to 0.805)
    body_w = W - 0.18
    body_d = D - 0.18
    body_h = 0.69
    body_z = 0.115 + body_h * 0.5
    parts.append(add_box("CabinetCore", (body_w, body_d, body_h), (0.0, 0.0, body_z), mat_walnut, bevel=0.004))

    # Recessed front & back decorative coffered panels (3 bays on front/back, 1 wide bay on each side)
    bay_w = 0.43
    for side_y in (-body_d * 0.5, body_d * 0.5):
        sy_sign = -1.0 if side_y < 0 else 1.0
        for bx in (-0.52, 0.0, 0.52):
            # Raised outer panel frame
            parts.append(add_box(f"PanelFrame_{sy_sign}_{bx}", (bay_w, 0.022, 0.50),
                                 (bx, side_y + sy_sign * 0.006, body_z), mat_walnut, bevel=0.005))
            # Inner dark panel
            parts.append(add_box(f"PanelInner_{sy_sign}_{bx}", (bay_w - 0.06, 0.016, 0.44),
                                 (bx, side_y + sy_sign * 0.012, body_z), mat_walnut_panel, bevel=0.003))
            # Thin brass accent border
            parts.append(add_box(f"PanelBrass_{sy_sign}_{bx}", (bay_w - 0.04, 0.006, 0.46),
                                 (bx, side_y + sy_sign * 0.016, body_z), mat_brass, bevel=0.0015))

    # Side panels
    for side_x in (-body_w * 0.5, body_w * 0.5):
        sx_sign = -1.0 if side_x < 0 else 1.0
        parts.append(add_box(f"SidePanelFrame_{sx_sign}", (0.022, body_d - 0.20, 0.50),
                             (side_x + sx_sign * 0.006, 0.0, body_z), mat_walnut, bevel=0.005))
        parts.append(add_box(f"SidePanelInner_{sx_sign}", (0.016, body_d - 0.26, 0.44),
                             (side_x + sx_sign * 0.012, 0.0, body_z), mat_walnut_panel, bevel=0.003))

    # 3. Four Carved Corner Fluted Pilasters + Capitals
    for px in (-body_w * 0.5, body_w * 0.5):
        for py in (-body_d * 0.5, body_d * 0.5):
            parts.append(add_box(f"Pilaster_{px:.2f}_{py:.2f}", (0.095, 0.095, body_h + 0.02),
                                 (px, py, body_z), mat_walnut, bevel=0.008))
            # Brass collar capital & base
            parts.append(add_box(f"PilasterCap_{px:.2f}_{py:.2f}", (0.112, 0.112, 0.026),
                                 (px, py, body_z + body_h * 0.5 - 0.01), mat_brass, bevel=0.004))
            parts.append(add_box(f"PilasterBase_{px:.2f}_{py:.2f}", (0.112, 0.112, 0.026),
                                 (px, py, body_z - body_h * 0.5 + 0.01), mat_walnut_panel, bevel=0.004))

    # 4. Stepped Upper Apron & Cornice Molding supporting the sloped desk
    parts.append(add_box("UpperCornice1", (W - 0.06, D - 0.06, 0.042), (0.0, 0.0, 0.815), mat_walnut, bevel=0.006))
    parts.append(add_box("UpperBrassLine", (W - 0.03, D - 0.03, 0.014), (0.0, 0.0, 0.842), mat_brass, bevel=0.002))

    # 5. Sloped Hardwood Reading Tabletop (tilted 5 deg down toward -Y front reader)
    # Center of top surface sits at Z = H_center = 0.900
    top_thick = 0.048
    parts.append(add_box("SlopedTabletop", (W, D, top_thick),
                         (0.0, 0.0, H_center - top_thick * 0.5),
                         mat_walnut, bevel=0.008, rot=(slope_rad, 0.0, 0.0)))

    # Subtle side book-rest rails on far left/right uncovered walnut borders only (so velvet drapes uninterrupted!)
    front_y = -D * 0.5 + 0.014
    front_z = H_center + front_y * math.tan(slope_rad) + 0.007
    for sx_rail in (-0.90, 0.90):
        parts.append(add_box(f"CornerLip_{sx_rail:.1f}", (0.11, 0.018, 0.014),
                             (sx_rail, front_y, front_z), mat_walnut_panel, bevel=0.004, rot=(slope_rad, 0.0, 0.0)))

    # 6. Plush Draped Crimson Velvet Bimah Cloth (Mappah) with Gold Bullion Fringe & Tassels
    # Covers central 1.72m width x full depth, leaving gorgeous walnut corners & moldings slightly visible on far left/right
    cloth_parts = build_velvet_cloth(
        w=1.66, d=D - 0.03, z_center=H_center, slope_rad=slope_rad,
        drape_drop=0.22, mat_velvet=mat_velvet, mat_gold=mat_gold_fringe,
    )
    parts.extend(cloth_parts)

    # Join wood/brass/velvet cleanly into BimahTable
    bimah = join_objects(parts, "BimahTable")

    bake_ao_jpg(bimah, os.path.join(ASSETS_TEXTURES, "bimah_ao.jpg"), size=1024, samples=24)

    render_previews([bimah], "bimah", angles=[
        ("hero", 34, 24, 2.3),
        ("front", 0, 14, 2.2),
    ])

    export_glb([bimah], os.path.join(ASSETS_MODELS, "bimah_table.glb"))


if __name__ == "__main__":
    build()
