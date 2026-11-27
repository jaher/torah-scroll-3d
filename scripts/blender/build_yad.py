"""Build the antique sterling silver Torah Pointer (Yad) in headless Blender,
inspired by Cooper-Hewitt/MET 18th-century silver yad references:
openwork foliate pommel finial + hanging ring, spiral-fluted grip shaft,
beaded collar rings, tapered upper shaft, beaded cuff, and sculpted pointing hand."""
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
    bake_ao_jpg, render_previews, export_glb, set_smooth, recalc_normals,
)


def make_twisted_grip(name, z0, z1, r_base, flutes=8, turns=1.35, material=None):
    """Create a spiral-fluted silver grip cylinder along Z."""
    bm = bmesh.new()
    n_seg = 64
    n_z = 48
    rings = []
    for j in range(n_z + 1):
        t = j / n_z
        z = z0 + (z1 - z0) * t
        # Gentle subtle waist taper
        r_env = r_base * (0.94 + 0.08 * math.sin(t * math.pi))
        twist = turns * 2.0 * math.pi * t
        ring = []
        for i in range(n_seg):
            ang = 2.0 * math.pi * i / n_seg
            flute = math.sin(flutes * (ang - twist))
            # Fade flutes smoothly near ends
            fade = min(t * 7.0, (1.0 - t) * 7.0, 1.0)
            r = r_env + 0.0011 * flute * fade
            ring.append(bm.verts.new((r * math.cos(ang), r * math.sin(ang), z)))
        rings.append(ring)

    for j in range(n_z):
        for i in range(n_seg):
            ni = (i + 1) % n_seg
            bm.faces.new((rings[j][i], rings[j][ni], rings[j + 1][ni], rings[j + 1][i]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    uv = bm.loops.layers.uv.new("UVMap")
    for f in bm.faces:
        for l in f.loops:
            co = l.vert.co
            l[uv].uv = (math.atan2(co.y, co.x) / (2.0 * math.pi) + 0.5, (co.z - z0) / (z1 - z0))

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    set_smooth(obj, 45.0)
    if material:
        obj.data.materials.append(material)
    return obj


def make_capsule(name, p0, p1, r0, r1, segments=16, material=None):
    """Smooth tapered bone/finger segment with rounded ends between p0 and p1."""
    v0 = Vector(p0)
    v1 = Vector(p1)
    axis = v1 - v0
    length = axis.length
    if length < 1e-6:
        return None
    bm = bmesh.new()
    # Create profile with hemisphere caps
    n_cap = 5
    prof = []
    # Bottom cap
    for k in range(n_cap):
        a = -math.pi * 0.5 + (math.pi * 0.5) * (k / n_cap)
        prof.append((r0 * math.cos(a), r0 * math.sin(a)))
    # Shaft
    prof.append((r0, 0.0))
    prof.append((r0 * 0.65 + r1 * 0.35, length * 0.35))
    prof.append((r0 * 0.35 + r1 * 0.65, length * 0.70))
    prof.append((r1, length))
    # Top cap
    for k in range(1, n_cap + 1):
        a = (math.pi * 0.5) * (k / n_cap)
        prof.append((r1 * math.cos(a), length + r1 * math.sin(a)))

    rings = []
    for r, z in prof:
        r_s = max(r, 1e-5)
        ring = []
        for i in range(segments):
            ang = 2.0 * math.pi * i / segments
            ring.append(bm.verts.new((r_s * math.cos(ang), r_s * math.sin(ang), z)))
        rings.append(ring)

    for j in range(len(rings) - 1):
        for i in range(segments):
            ni = (i + 1) % segments
            bm.faces.new((rings[j][i], rings[j][ni], rings[j + 1][ni], rings[j + 1][i]))

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    rot = axis.normalized().to_track_quat('Z', 'Y').to_matrix().to_4x4()
    obj.matrix_world = Matrix.Translation(v0) @ rot
    set_smooth(obj, 55.0)
    if material:
        obj.data.materials.append(material)
    return obj


def build():
    reset_scene()

    mat_silver = make_pbr_mat(
        "SterlingSilver",
        base_color=(0.88, 0.87, 0.84, 1.0),
        metallic=0.98,
        roughness=0.18,
    )
    mat_silver_antique = make_pbr_mat(
        "AntiqueSilver",
        base_color=(0.68, 0.66, 0.63, 1.0),
        metallic=0.95,
        roughness=0.32,
    )
    mat_gold = make_pbr_mat(
        "GoldAccent",
        base_color=(0.92, 0.74, 0.28, 1.0),
        metallic=0.98,
        roughness=0.20,
    )

    parts = []
    # Oriented along +Z from pommel (z=0.0) to fingertip (z=0.265 m = 26.5 cm)

    # 1. Pommel finial & hanging ring (z = 0.000 to 0.044)
    # Suspension ring
    bpy.ops.mesh.primitive_torus_add(
        major_radius=0.0085,
        minor_radius=0.0014,
        major_segments=32,
        minor_segments=12,
        location=(0.0, 0.0, -0.006),
        rotation=(math.pi * 0.5, 0.0, 0.0),
    )
    ring_obj = bpy.context.active_object
    ring_obj.data.materials.append(mat_silver)
    set_smooth(ring_obj, 45.0)
    parts.append(ring_obj)

    # Inner turned pommel core & orb (like Cooper-Hewitt torah_yad_2.jpg!)
    pommel_prof = [
        (0.002, 0.000),
        (0.005, 0.003),
        (0.007, 0.006),
        (0.0035, 0.009),
        (0.004, 0.015),
        (0.010, 0.020),
        (0.0115, 0.024),
        (0.010, 0.028),
        (0.0045, 0.034),
        (0.008, 0.039),
        (0.009, 0.042),
        (0.0065, 0.045),
    ]
    parts.append(create_lathe("PommelCore", pommel_prof, segments=40, material=mat_silver))

    # 6 smooth curved Baroque scroll ribs around the pommel orb (16 interpolated curve segments — zero angularity!)
    for k in range(6):
        ang = 2.0 * math.pi * k / 6.0
        n_c = 16
        c_pts = []
        for s in range(n_c + 1):
            t = s / n_c
            r_c = 0.0055 + 0.0115 * math.sin(t * math.pi) + 0.0025 * math.sin(t * math.pi * 3.0)
            z_c = 0.007 + 0.034 * t
            c_pts.append((r_c * math.cos(ang), r_c * math.sin(ang), z_c))
        for s in range(n_c):
            seg = make_capsule(f"PommelRib_{k}_{s}", c_pts[s], c_pts[s + 1], 0.00135, 0.00135, segments=10, material=mat_silver_antique)
            if seg:
                parts.append(seg)

    # 2. Slender spiral-fluted lower grip shaft (z = 0.044 to 0.132)
    parts.append(make_twisted_grip("TwistedGrip", 0.044, 0.132, 0.0056, flutes=8, turns=1.8, material=mat_silver))

    # 3. Central ornate turned knop / collar ring (z = 0.130 to 0.148)
    knop_prof = [
        (0.0055, 0.130),
        (0.0082, 0.133),
        (0.0094, 0.137),
        (0.0098, 0.140),
        (0.0088, 0.144),
        (0.0062, 0.147),
        (0.0054, 0.149),
    ]
    parts.append(create_lathe("CenterKnop", knop_prof, segments=48, material=mat_silver_antique))
    for z_b in (0.132, 0.146):
        bpy.ops.mesh.primitive_torus_add(
            major_radius=0.0076, minor_radius=0.0011,
            major_segments=40, minor_segments=12, location=(0.0, 0.0, z_b),
        )
        b = bpy.context.active_object
        b.data.materials.append(mat_gold)
        set_smooth(b, 45.0)
        parts.append(b)

    # 4. Sleek tapered upper shaft (z = 0.148 to 0.218)
    upper_prof = [
        (0.0055, 0.148),
        (0.0052, 0.172),
        (0.0047, 0.198),
        (0.0043, 0.214),
        # Fluted/beaded lace cuff before the wrist
        (0.0066, 0.217),
        (0.0074, 0.220),
        (0.0062, 0.223),
        (0.0070, 0.226),
        (0.0052, 0.229),
    ]
    parts.append(create_lathe("UpperShaftCuff", upper_prof, segments=48, material=mat_silver))

    for i in range(12):
        ang = 2.0 * math.pi * i / 12.0
        bpy.ops.mesh.primitive_uv_sphere_add(
            segments=12, ring_count=8, radius=0.0012,
            location=(0.0072 * math.cos(ang), 0.0072 * math.sin(ang), 0.223),
        )
        s = bpy.context.active_object
        s.data.materials.append(mat_gold)
        set_smooth(s, 55.0)
        parts.append(s)

    # 5. Delicate Sculpted Pointing Hand (z = 0.228 to 0.270)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=28, ring_count=18, radius=1.0, location=(0.0, 0.0005, 0.238))
    palm = bpy.context.active_object
    palm.name = "YadPalm"
    palm.scale = (0.0072, 0.0042, 0.0102)
    bpy.ops.object.transform_apply(scale=True)
    palm.data.materials.append(mat_silver)
    set_smooth(palm, 60.0)
    parts.append(palm)

    # Graceful slender extended index finger
    parts.append(make_capsule("Index1", (-0.0030, 0.0002, 0.245), (-0.0027, 0.0000, 0.256), 0.0022, 0.0019, 18, mat_silver))
    parts.append(make_capsule("Index2", (-0.0027, 0.0000, 0.256), (-0.0024, -0.0005, 0.264), 0.0019, 0.0016, 18, mat_silver))
    parts.append(make_capsule("Index3", (-0.0024, -0.0005, 0.264), (-0.0022, -0.0010, 0.2705), 0.0016, 0.0012, 18, mat_silver))

    # Delicate curled middle, ring, and pinky fingers tucked smoothly into palm
    for idx, (fx, r_f, z_top) in enumerate([
        (0.0007, 0.0019, 0.249),
        (0.0038, 0.0017, 0.247),
        (0.0063, 0.0015, 0.244),
    ]):
        parts.append(make_capsule(f"Finger_{idx}_a", (fx, 0.0010, 0.242), (fx, 0.0020, z_top), r_f, r_f * 0.9, 14, mat_silver))
        parts.append(make_capsule(f"Finger_{idx}_b", (fx, 0.0020, z_top), (fx, -0.0018, z_top - 0.0022), r_f * 0.9, r_f * 0.82, 14, mat_silver))
        parts.append(make_capsule(f"Finger_{idx}_c", (fx, -0.0018, z_top - 0.0022), (fx, -0.0028, z_top - 0.0062), r_f * 0.82, r_f * 0.72, 14, mat_silver))

    parts.append(make_capsule("Thumb1", (-0.0058, -0.0008, 0.234), (-0.0068, -0.0022, 0.241), 0.0022, 0.0019, 14, mat_silver))
    parts.append(make_capsule("Thumb2", (-0.0068, -0.0022, 0.241), (-0.0044, -0.0034, 0.245), 0.0019, 0.0015, 14, mat_silver))

    for p in parts:
        bpy.ops.object.select_all(action='DESELECT')
        p.select_set(True)
        bpy.context.view_layer.objects.active = p
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    yad = join_objects(parts, "YadPointer")
    tip_z = 0.2705
    for v in yad.data.vertices:
        v.co.z -= tip_z
    yad.data.update()

    bake_ao_jpg(yad, os.path.join(ASSETS_TEXTURES, "yad_ao.jpg"), size=1024, samples=24)

    render_previews([yad], "yad", angles=[
        ("hero", 40, 14, 4.4),
        ("hand_closeup", 20, 8, 3.8),
    ])

    export_glb([yad], os.path.join(ASSETS_MODELS, "yad.glb"))


if __name__ == "__main__":
    build()
