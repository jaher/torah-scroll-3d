"""Build the wooden Torah rollers (Atzei Chayim) in headless Blender with turned handles,
ogee-profiled flange discs (tzalachot), inlaid silver rings, brass/silver ferrules, and baked Cycles AO."""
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


def build():
    reset_scene()

    walnut_tex = os.path.join(ASSETS_TEXTURES, "walnut_wood.jpg")
    mat_wood = make_pbr_mat(
        "WalnutWood",
        base_color=(0.16, 0.082, 0.038, 1.0),
        metallic=0.0,
        roughness=0.28,
        coat=0.32,
        image_path=walnut_tex,
    )
    mat_wood_dark = make_pbr_mat(
        "WalnutDarkTrim",
        base_color=(0.085, 0.040, 0.018, 1.0),
        metallic=0.0,
        roughness=0.24,
        coat=0.38,
        image_path=walnut_tex,
    )
    mat_silver = make_pbr_mat(
        "EtzSilver",
        base_color=(0.86, 0.85, 0.82, 1.0),
        metallic=0.96,
        roughness=0.22,
    )
    mat_ivory = make_pbr_mat(
        "InlayIvory",
        base_color=(0.88, 0.82, 0.68, 1.0),
        metallic=0.0,
        roughness=0.32,
        coat=0.2,
    )

    # Real-world dimensions (along Z axis in Blender -> becomes Y axis in Three.js,
    # and we orient it along the scroll's height axis in Three.js!)
    # Parchment span: z from -0.255 to +0.255 (51 cm parchment height)
    # Lower flange disc: z around -0.268 .. -0.255
    # Upper flange disc: z around +0.255 .. +0.268
    # Lower handle: z from -0.455 to -0.268
    # Upper handle + crown finial peg: z from +0.268 to +0.475
    parts = []

    # 1. Central hardwood spindle with turned wooden transition collars into both flanges
    spindle_prof = [
        (0.032, -0.256),
        (0.026, -0.250),
        (0.024, -0.244),
        (0.0195, -0.236),
        (0.0195,  0.236),
        (0.024,   0.244),
        (0.026,   0.250),
        (0.032,   0.256),
    ]
    parts.append(create_lathe("Spindle", spindle_prof, segments=56, material=mat_wood))

    # 2. Lower & Upper wide turned flange discs (Tzalachot) — radius 9.8 cm with graceful ogee profile
    def make_flange(name, z_inner, sign):
        # sign = -1 for lower disc (flares downward), +1 for upper disc (flares upward)
        # Profile goes from inner spindle out to rim and back to handle neck
        pts = [
            (0.019, z_inner),
            (0.042, z_inner),
            (0.088, z_inner + sign * 0.001),
            (0.095, z_inner + sign * 0.003),
            (0.099, z_inner + sign * 0.0065),
            (0.099, z_inner + sign * 0.011),
            (0.094, z_inner + sign * 0.0145),
            (0.082, z_inner + sign * 0.016),
            (0.068, z_inner + sign * 0.0175),
            (0.056, z_inner + sign * 0.022),
            (0.044, z_inner + sign * 0.0245),
            (0.032, z_inner + sign * 0.029),
            (0.022, z_inner + sign * 0.033),
        ]
        if sign < 0:
            pts.reverse()
        obj = create_lathe(name, pts, segments=72, cap_bottom=False, cap_top=False, material=mat_wood)
        return obj

    parts.append(make_flange("LowerFlange", -0.255, -1.0))
    parts.append(make_flange("UpperFlange",  0.255,  1.0))

    # Decorative inlaid ivory/silver concentric rings on outer faces of both flanges
    for tag, z_ring, r_mid in [
        ("LowerInlayOuter", -0.271, 0.076),
        ("LowerInlayInner", -0.276, 0.056),
        ("UpperInlayOuter",  0.271, 0.076),
        ("UpperInlayInner",  0.276, 0.056),
    ]:
        bpy.ops.mesh.primitive_torus_add(
            major_radius=r_mid,
            minor_radius=0.0022,
            major_segments=72,
            minor_segments=14,
            location=(0.0, 0.0, z_ring),
        )
        t = bpy.context.active_object
        t.name = tag
        t.data.materials.append(mat_silver if "Outer" in tag else mat_ivory)
        set_smooth(t, 45.0)
        parts.append(t)

    # Dark wood trim collar rings at flange rims
    for tag, z_rim in [("LowerRimBand", -0.264), ("UpperRimBand", 0.264)]:
        bpy.ops.mesh.primitive_torus_add(
            major_radius=0.0985,
            minor_radius=0.0026,
            major_segments=72,
            minor_segments=14,
            location=(0.0, 0.0, z_rim),
        )
        t = bpy.context.active_object
        t.name = tag
        t.data.materials.append(mat_wood_dark)
        set_smooth(t, 45.0)
        parts.append(t)

    # 3. Ergonomic Baluster-Turned Lower Handle (z: -0.455 to -0.288)
    lower_handle_prof = [
        (0.003, -0.455),
        (0.011, -0.452),
        (0.016, -0.446),
        (0.018, -0.438),
        (0.014, -0.429),
        (0.019, -0.423),
        (0.020, -0.417),
        (0.015, -0.411),
        # Grip swell
        (0.017, -0.398),
        (0.021, -0.375),
        (0.022, -0.352),
        (0.019, -0.330),
        (0.014, -0.314),
        # Upper bead & cove into flange neck
        (0.019, -0.306),
        (0.020, -0.299),
        (0.016, -0.293),
        (0.022, -0.288),
    ]
    parts.append(create_lathe("LowerHandle", lower_handle_prof, segments=56, material=mat_wood))

    # Silver end cap & collar ferrule on lower handle
    lower_cap_prof = [
        (0.002, -0.457),
        (0.012, -0.454),
        (0.017, -0.447),
        (0.0188, -0.438),
        (0.0155, -0.430),
    ]
    parts.append(create_lathe("LowerSilverCap", lower_cap_prof, segments=56, material=mat_silver))

    # 4. Turned Upper Handle & Crown Finial Peg (z: +0.288 to +0.478)
    upper_handle_prof = [
        (0.022, 0.288),
        (0.016, 0.294),
        (0.020, 0.301),
        (0.019, 0.308),
        (0.014, 0.316),
        # Grip swell
        (0.019, 0.334),
        (0.022, 0.356),
        (0.021, 0.378),
        (0.016, 0.398),
        (0.013, 0.408),
        # Crown support ring & finial
        (0.020, 0.414),
        (0.021, 0.420),
        (0.014, 0.427),
        (0.013, 0.448),
        (0.011, 0.464),
        (0.006, 0.474),
        (0.001, 0.478),
    ]
    parts.append(create_lathe("UpperHandle", upper_handle_prof, segments=56, material=mat_wood))

    # Silver finial tip & decorative collar rings on upper handle
    upper_silver_prof = [
        (0.0145, 0.427),
        (0.0140, 0.449),
        (0.0120, 0.465),
        (0.0070, 0.475),
        (0.0015, 0.480),
    ]
    parts.append(create_lathe("UpperSilverTip", upper_silver_prof, segments=56, material=mat_silver))

    for z_c in (-0.303, 0.304, 0.417):
        bpy.ops.mesh.primitive_torus_add(
            major_radius=0.0205,
            minor_radius=0.0028,
            major_segments=56,
            minor_segments=14,
            location=(0.0, 0.0, z_c),
        )
        t = bpy.context.active_object
        t.data.materials.append(mat_silver)
        set_smooth(t, 45.0)
        parts.append(t)

    # Join into clean single multi-material object
    etz = join_objects(parts, "EtzChayim")

    # Bake Cycles AO to JPG
    bake_ao_jpg(etz, os.path.join(ASSETS_TEXTURES, "etz_chayim_ao.jpg"), size=1024, samples=24)

    # Render verification previews
    render_previews([etz], "etz_chayim", angles=[
        ("hero", 35, 16, 4.3),
        ("detail_flange", 25, 38, 2.1),
    ])

    export_glb([etz], os.path.join(ASSETS_MODELS, "etz_chayim.glb"))


if __name__ == "__main__":
    build()
