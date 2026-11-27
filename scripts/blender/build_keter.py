"""Build the Baroque Ashkenazi Sterling Silver Torah Crown (Keter Torah) in headless Blender,
inspired by the MET museum reference (torah_keter_1.jpg):
chased beaded base circlet, repousse scrollwork medallions, 8 arched openwork C-scroll ribs,
hanging interior silver bells (pa'amonim), and 24k gold-gilt floral/finial accents."""
import math
import os
import sys
import bpy
import bmesh
from mathutils import Vector, Matrix

sys.path.insert(0, os.path.dirname(__file__))
from common import (
    ASSETS_MODELS, ASSETS_TEXTURES,
    reset_scene, create_lathe, make_pbr_mat, join_objects,
    bake_ao_jpg, render_previews, export_glb, set_smooth,
)


def make_tube_along_points(name, pts, radii, segments=14, material=None):
    bm = bmesh.new()
    rings = []
    n = len(pts)
    for j in range(n):
        p = Vector(pts[j])
        if j == 0:
            tan = (Vector(pts[1]) - p).normalized()
        elif j == n - 1:
            tan = (p - Vector(pts[n - 2])).normalized()
        else:
            tan = (Vector(pts[j + 1]) - Vector(pts[j - 1])).normalized()
        up = Vector((0, 0, 1)) if abs(tan.z) < 0.92 else Vector((1, 0, 0))
        side = tan.cross(up).normalized()
        normal = side.cross(tan).normalized()
        r = radii[j]
        ring = []
        for i in range(segments):
            ang = 2.0 * math.pi * i / segments
            v = p + (side * math.cos(ang) + normal * math.sin(ang)) * r
            ring.append(bm.verts.new(v))
        rings.append(ring)

    for j in range(n - 1):
        for i in range(segments):
            ni = (i + 1) % segments
            bm.faces.new((rings[j][i], rings[j][ni], rings[j + 1][ni], rings[j + 1][i]))

    # Cap ends
    c0 = bm.verts.new(Vector(pts[0]))
    for i in range(segments):
        bm.faces.new((c0, rings[0][(i + 1) % segments], rings[0][i]))
    c1 = bm.verts.new(Vector(pts[-1]))
    for i in range(segments):
        bm.faces.new((c1, rings[-1][i], rings[-1][(i + 1) % segments]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    set_smooth(obj, 50.0)
    if material:
        obj.data.materials.append(material)
    return obj


def build():
    reset_scene()

    mat_silver = make_pbr_mat(
        "KeterSilver",
        base_color=(0.87, 0.86, 0.83, 1.0),
        metallic=0.98,
        roughness=0.19,
    )
    mat_silver_dark = make_pbr_mat(
        "KeterOxidizedSilver",
        base_color=(0.56, 0.54, 0.52, 1.0),
        metallic=0.94,
        roughness=0.36,
        noise_scale=35.0,
        noise_bump=0.06,
    )
    mat_gold = make_pbr_mat(
        "KeterGoldGilt",
        base_color=(0.94, 0.74, 0.25, 1.0),
        metallic=0.98,
        roughness=0.20,
    )

    parts = []
    # Crown sits on Z = 0.0; total height ~0.235 m, base diameter ~0.185 m (radius ~0.092 m)

    # 1. Flared Baroque Lower Base Band (z = 0.000 to 0.058) — thick double-walled ring
    base_prof = [
        (0.084, 0.000),
        (0.092, 0.000),
        (0.094, 0.005),
        (0.091, 0.010),
        (0.093, 0.025),
        (0.096, 0.042),
        (0.099, 0.050),
        (0.095, 0.056),
        (0.088, 0.056),
        (0.085, 0.044),
        (0.082, 0.012),
        (0.084, 0.000),
    ]
    parts.append(create_lathe("BaseBand", base_prof, segments=72, cap_bottom=False, cap_top=False, material=mat_silver_dark))

    # Raised polished silver & gold-gilt beaded molding rings around the base band
    for z_r, maj_r, min_r, mat in [
        (0.006, 0.0945, 0.0032, mat_silver),
        (0.048, 0.0990, 0.0035, mat_silver),
        (0.055, 0.0970, 0.0024, mat_gold),
    ]:
        bpy.ops.mesh.primitive_torus_add(
            major_radius=maj_r, minor_radius=min_r,
            major_segments=72, minor_segments=14, location=(0.0, 0.0, z_r),
        )
        t = bpy.context.active_object
        t.data.materials.append(mat)
        set_smooth(t, 50.0)
        parts.append(t)

    # Repousse cartouche medallions & pearls around the lower band (8 around circumference)
    n_ribs = 8
    for i in range(n_ribs):
        ang = 2.0 * math.pi * i / n_ribs
        ca, sa = math.cos(ang), math.sin(ang)
        # Oval repousse medallion on base
        bpy.ops.mesh.primitive_uv_sphere_add(segments=18, ring_count=12, radius=1.0,
                                             location=(0.0945 * ca, 0.0945 * sa, 0.027),
                                             rotation=(0.0, 0.0, ang))
        med = bpy.context.active_object
        med.scale = (0.0055, 0.016, 0.012)
        bpy.ops.object.transform_apply(scale=True)
        med.data.materials.append(mat_silver)
        set_smooth(med, 55.0)
        parts.append(med)

        # Gold floral boss between medallions
        ang_m = ang + math.pi / n_ribs
        bpy.ops.mesh.primitive_uv_sphere_add(segments=14, ring_count=10, radius=0.0065,
                                             location=(0.0955 * math.cos(ang_m), 0.0955 * math.sin(ang_m), 0.028))
        boss = bpy.context.active_object
        boss.data.materials.append(mat_gold)
        set_smooth(boss, 55.0)
        parts.append(boss)

    # 2. Eight Arched Openwork Baroque Crown Ribs (bulging outward gracefully then arching to top dome)
    for i in range(n_ribs):
        ang = 2.0 * math.pi * i / n_ribs
        ca, sa = math.cos(ang), math.sin(ang)
        pts = []
        radii = []
        n_steps = 18
        for s in range(n_steps + 1):
            t = s / n_steps
            # Baroque ogee crown silhouette: swells out to r=0.118 at mid-height then sweeps cleanly into top collar r=0.032
            r = 0.094 + 0.026 * math.sin(t * math.pi * 1.15) - 0.064 * (t ** 1.65)
            z = 0.052 + 0.132 * t + 0.010 * math.sin(t * math.pi)
            pts.append((r * ca, r * sa, z))
            radii.append(0.0062 - 0.0018 * t)
        parts.append(make_tube_along_points(f"CrownRib_{i}", pts, radii, segments=14, material=mat_silver))

        # Pearls/beads along the outer spine of each arched rib
        for s in range(2, n_steps - 1, 2):
            px, py, pz = pts[s]
            dist = math.hypot(px, py)
            scale_out = (dist + 0.0045) / max(dist, 1e-4)
            bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8, radius=0.0036,
                                                 location=(px * scale_out, py * scale_out, pz))
            bead = bpy.context.active_object
            bead.data.materials.append(mat_gold if s % 4 == 0 else mat_silver)
            set_smooth(bead, 55.0)
            parts.append(bead)

        # Graceful non-clipping Baroque filigree arches curving smoothly OVER each medallion bezel
        ang_mid = ang + math.pi / n_ribs
        cm, sm = math.cos(ang_mid), math.sin(ang_mid)

        # Pair of curved S-scroll tendrils arching symmetrically from adjacent ribs into top/bottom of bezel (ZERO clipping!)
        for side in (-1.0, 1.0):
            s_pts = []
            s_rads = []
            for k in range(15):
                tk = k / 14.0
                # Sweep gracefully from rib at z=0.060 upward & inward to crown shoulder z=0.132 without touching medallion center
                a2 = ang + side * (0.04 + 0.28 * math.sin(tk * math.pi * 0.85))
                r2 = 0.097 + 0.015 * math.sin(tk * math.pi) - 0.008 * tk
                z2 = 0.060 + 0.074 * tk + 0.012 * math.sin(tk * math.pi * 2.0)
                s_pts.append((r2 * math.cos(a2), r2 * math.sin(a2), z2))
                s_rads.append(0.0032 * (1.0 - 0.3 * tk))
            parts.append(make_tube_along_points(f"Scroll_{i}_{side:.0f}", s_pts, s_rads, segments=10, material=mat_silver_dark))

        # Ornate Beaded Silver Bezel Frame + Repousse Gold Floral Rosette Cartouche between ribs
        bezel_loc = (0.106 * cm, 0.106 * sm, 0.098)
        bpy.ops.mesh.primitive_torus_add(
            major_radius=0.0175, minor_radius=0.0030,
            major_segments=32, minor_segments=12,
            location=bezel_loc,
            rotation=(0.0, math.pi * 0.5, ang_mid),
        )
        bez = bpy.context.active_object
        bez.scale = (1.0, 0.84, 1.18)
        bpy.ops.object.transform_apply(scale=True)
        bez.data.materials.append(mat_silver)
        set_smooth(bez, 55.0)
        parts.append(bez)

        # Chased dark-silver recessed backing inside bezel
        bpy.ops.mesh.primitive_uv_sphere_add(segments=18, ring_count=12, radius=1.0,
                                             location=(0.104 * cm, 0.104 * sm, 0.098),
                                             rotation=(0.0, 0.0, ang_mid))
        back = bpy.context.active_object
        back.scale = (0.0045, 0.014, 0.019)
        bpy.ops.object.transform_apply(scale=True)
        back.data.materials.append(mat_silver_dark)
        set_smooth(back, 55.0)
        parts.append(back)

        # Embossed 6-petal Gold Gilt Floral Rosette mounted cleanly on the front of the cartouche
        bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8, radius=0.0052,
                                             location=(0.1095 * cm, 0.1095 * sm, 0.098))
        center_gem = bpy.context.active_object
        center_gem.data.materials.append(mat_gold)
        set_smooth(center_gem, 55.0)
        parts.append(center_gem)
        tangent = Vector((-sm, cm, 0.0))
        for pk in range(6):
            pa = 2.0 * math.pi * pk / 6.0
            poff = tangent * (0.0082 * math.cos(pa)) + Vector((0, 0, 0.0102 * math.sin(pa)))
            ploc = Vector((0.1082 * cm, 0.1082 * sm, 0.098)) + poff
            bpy.ops.mesh.primitive_uv_sphere_add(segments=10, ring_count=8, radius=0.0036, location=ploc)
            pet = bpy.context.active_object
            pet.data.materials.append(mat_gold)
            set_smooth(pet, 55.0)
            parts.append(pet)

    # 3. Upper Pierced Gallery Ring at waist of dome (z = 0.138)
    bpy.ops.mesh.primitive_torus_add(
        major_radius=0.095, minor_radius=0.0038,
        major_segments=64, minor_segments=14, location=(0.0, 0.0, 0.136),
    )
    mid_ring = bpy.context.active_object
    mid_ring.data.materials.append(mat_silver)
    set_smooth(mid_ring, 50.0)
    parts.append(mid_ring)

    # 4. Hanging Miniature Silver Bells (Pa'amonim) suspended inside the crown arches!
    bell_prof = [
        (0.001, 0.024),
        (0.004, 0.022),
        (0.006, 0.016),
        (0.0075, 0.008),
        (0.0105, 0.002),
        (0.0110, 0.000),
        (0.0095, 0.000),
        (0.0065, 0.008),
        (0.0040, 0.018),
    ]
    for i in range(n_ribs):
        ang = 2.0 * math.pi * (i + 0.5) / n_ribs
        bx, by = 0.064 * math.cos(ang), 0.064 * math.sin(ang)
        bell = create_lathe(f"Bell_{i}", bell_prof, segments=24, cap_bottom=False, cap_top=True, material=mat_silver)
        bell.location = (bx, by, 0.092)
        parts.append(bell)
        # Tiny clapper & suspension stem
        bpy.ops.mesh.primitive_uv_sphere_add(segments=10, ring_count=8, radius=0.0028, location=(bx, by, 0.091))
        cl = bpy.context.active_object
        cl.data.materials.append(mat_gold)
        parts.append(cl)
        parts.append(make_tube_along_points(f"BellWire_{i}", [(bx, by, 0.115), (bx, by, 0.138)], [0.0011, 0.0011], 8, mat_silver))

    # 5. Upper Summit Collar, Miniature Secondary Crown, & Royal Gold Finial Orb (z = 0.175 to 0.248)
    summit_prof = [
        (0.036, 0.174),
        (0.042, 0.180),
        (0.038, 0.187),
        (0.026, 0.193),
        (0.032, 0.200),
        (0.035, 0.208),
        (0.025, 0.214),
        (0.010, 0.217),
    ]
    parts.append(create_lathe("SummitCollar", summit_prof, segments=56, material=mat_silver))

    # Smooth spherical gold orb + royal spire finial
    finial_prof = [
        (0.007, 0.214),
        (0.011, 0.217),
        (0.0145, 0.220),
        (0.0170, 0.224),
        (0.0180, 0.228),
        (0.0175, 0.232),
        (0.0150, 0.236),
        (0.0110, 0.239),
        (0.0065, 0.242),
        (0.0050, 0.246),
        (0.0032, 0.251),
        (0.0010, 0.256),
    ]
    parts.append(create_lathe("GoldFinial", finial_prof, segments=56, material=mat_gold))

    # Apply transforms before joining
    for p in parts:
        bpy.ops.object.select_all(action='DESELECT')
        p.select_set(True)
        bpy.context.view_layer.objects.active = p
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    keter = join_objects(parts, "KeterCrown")

    bake_ao_jpg(keter, os.path.join(ASSETS_TEXTURES, "keter_ao.jpg"), size=1024, samples=24)

    render_previews([keter], "keter", angles=[
        ("hero", 28, 18, 3.1),
        ("top34", 45, 42, 3.0),
    ])

    export_glb([keter], os.path.join(ASSETS_MODELS, "keter.glb"))


if __name__ == "__main__":
    build()
