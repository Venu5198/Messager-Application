"""
Build a unified, segmented 3D Multi-Organ Oncology Atlas (`anatomy_atlas.glb`)
aligned accurately inside `frontend/static/models/human_body.glb`'s normalized
standing coordinate space (height=2.0, centered at (0,0,0), facing +Z).

Groups (8) and sub-meshes (38):
- lungs: right_upper_lobe, right_middle_lobe, right_lower_lobe,
         left_upper_lobe, left_lower_lobe, trachea_bronchi
- breast: left_breast_uoq, left_breast_inner, right_breast_uoq,
          right_breast_inner, axillary_lymph_nodes, chest_port
- liver: right_hepatic_lobe, left_hepatic_lobe, gallbladder_biliary
- gi_upper: stomach_fundus_body, stomach_antrum, pancreas_head, pancreas_body_tail
- colon: ascending_colon, transverse_colon, descending_colon, sigmoid_colon, rectum
- pelvic_gu: kidney_left, kidney_right, bladder, prostate, uterus_ovaries
- neuro_hn: brain_frontal, brain_temporal, brain_parietal, brain_occipital,
            cerebellum, thyroid, cervical_lymph_nodes
- hematologic: spleen, lymphatic_chain
"""

from __future__ import annotations

import os
import numpy as np
import trimesh


def _make_pbr_material(rgba: tuple[int, int, int, int], roughness: float = 0.48, metallic: float = 0.04):
    return trimesh.visual.material.PBRMaterial(
        baseColorFactor=[rgba[0] / 255.0, rgba[1] / 255.0, rgba[2] / 255.0, rgba[3] / 255.0],
        roughnessFactor=roughness,
        metallicFactor=metallic,
    )


def _fix_normals_numpy(mesh: trimesh.Trimesh) -> trimesh.Trimesh:
    """Flip inverted face windings relative to vertex centroid offset (no networkx needed)."""
    if len(mesh.faces) == 0:
        return mesh
    centroids = mesh.triangles_center
    origin = mesh.vertices.mean(axis=0)
    dots = np.sum((centroids - origin) * mesh.face_normals, axis=1)
    if np.mean(dots < 0) > 0.5:
        mesh.faces = mesh.faces[:, ::-1]
    _ = mesh.vertex_normals
    return mesh


def _deformed_ellipsoid(
    center: tuple[float, float, float],
    radii: tuple[float, float, float],
    subdivisions: int = 3,
    deform_fn=None,
    rgba: tuple[int, int, int, int] = (210, 150, 150, 255),
    roughness: float = 0.48,
    metallic: float = 0.04,
) -> trimesh.Trimesh:
    mesh = trimesh.creation.icosphere(subdivisions=subdivisions, radius=1.0)
    verts = mesh.vertices.copy()
    if deform_fn is not None:
        verts = deform_fn(verts)
    verts[:, 0] = verts[:, 0] * radii[0] + center[0]
    verts[:, 1] = verts[:, 1] * radii[1] + center[1]
    verts[:, 2] = verts[:, 2] * radii[2] + center[2]
    mesh.vertices = verts
    _fix_normals_numpy(mesh)
    mesh.visual = trimesh.visual.TextureVisuals(material=_make_pbr_material(rgba, roughness, metallic))
    return mesh


def _sweep_tube(
    points: np.ndarray,
    radii: np.ndarray | float,
    sections: int = 16,
    haustra_freq: float = 0.0,
    haustra_amp: float = 0.0,
    cap: bool = True,
    rgba: tuple[int, int, int, int] = (205, 160, 145, 255),
    roughness: float = 0.5,
    metallic: float = 0.04,
) -> trimesh.Trimesh:
    """Sweep a smooth tube along a 3D polyline with optional haustral pulsing."""
    pts = np.asarray(points, dtype=np.float64)
    n = len(pts)
    if np.isscalar(radii):
        r_arr = np.full(n, float(radii), dtype=np.float64)
    else:
        r_arr = np.asarray(radii, dtype=np.float64)

    tangents = np.zeros_like(pts)
    tangents[0] = pts[1] - pts[0]
    tangents[-1] = pts[-1] - pts[-2]
    tangents[1:-1] = pts[2:] - pts[:-2]
    norms = np.linalg.norm(tangents, axis=1, keepdims=True)
    tangents = tangents / np.maximum(norms, 1e-8)

    # Parallel transport frame so rings never twist abruptly
    normals = np.zeros_like(pts)
    binormals = np.zeros_like(pts)
    ref = np.array([0.0, 0.0, 1.0]) if abs(tangents[0, 2]) < 0.9 else np.array([1.0, 0.0, 0.0])
    n0 = np.cross(tangents[0], ref)
    n0 /= np.linalg.norm(n0)
    normals[0] = n0
    binormals[0] = np.cross(tangents[0], normals[0])

    for i in range(1, n):
        proj = normals[i - 1] - np.dot(normals[i - 1], tangents[i]) * tangents[i]
        ln = np.linalg.norm(proj)
        if ln < 1e-6:
            proj = normals[i - 1]
        else:
            proj /= ln
        normals[i] = proj
        binormals[i] = np.cross(tangents[i], normals[i])

    angles = np.linspace(0, 2 * np.pi, sections, endpoint=False)
    cos_a = np.cos(angles)
    sin_a = np.sin(angles)

    verts = []
    for i in range(n):
        t_param = i / max(1, n - 1)
        r = r_arr[i]
        if haustra_freq > 0.0:
            r = r * (1.0 + haustra_amp * np.sin(t_param * np.pi * haustra_freq))
        ring = pts[i] + r * (cos_a[:, None] * normals[i] + sin_a[:, None] * binormals[i])
        verts.append(ring)

    verts_arr = np.vstack(verts)
    faces = []
    for i in range(n - 1):
        base0 = i * sections
        base1 = (i + 1) * sections
        for j in range(sections):
            jn = (j + 1) % sections
            faces.append([base0 + j, base1 + j, base1 + jn])
            faces.append([base0 + j, base1 + jn, base0 + jn])

    if cap:
        start_idx = len(verts_arr)
        end_idx = start_idx + 1
        verts_arr = np.vstack([verts_arr, pts[0:1], pts[-1:]])
        for j in range(sections):
            jn = (j + 1) % sections
            faces.append([start_idx, jn, j])
            b = (n - 1) * sections
            faces.append([end_idx, b + j, b + jn])

    mesh = trimesh.Trimesh(vertices=verts_arr, faces=np.asarray(faces, dtype=np.int64), process=True)
    _fix_normals_numpy(mesh)
    mesh.visual = trimesh.visual.TextureVisuals(material=_make_pbr_material(rgba, roughness, metallic))
    return mesh


def _bezier_curve(ctrl_pts: list[list[float]], num: int = 28) -> np.ndarray:
    pts = np.asarray(ctrl_pts, dtype=np.float64)
    m = len(pts) - 1
    ts = np.linspace(0.0, 1.0, num)
    from math import comb
    out = np.zeros((num, 3), dtype=np.float64)
    for k in range(m + 1):
        bern = comb(m, k) * (ts ** k) * ((1.0 - ts) ** (m - k))
        out += bern[:, None] * pts[k]
    return out


def _combine_meshes(parts: list[trimesh.Trimesh], rgba, roughness=0.48, metallic=0.04) -> trimesh.Trimesh:
    combo = trimesh.util.concatenate(parts)
    _ = combo.vertex_normals
    combo.visual = trimesh.visual.TextureVisuals(material=_make_pbr_material(rgba, roughness, metallic))
    return combo


def build_atlas() -> trimesh.Scene:
    scene = trimesh.Scene()
    root = "atlas_root"
    scene.graph.update(frame_to=root, frame_from="world")

    def add_organ(organ_key: str, submeshes: dict[str, trimesh.Trimesh]):
        scene.graph.update(frame_to=organ_key, frame_from=root)
        for sub_name, mesh in submeshes.items():
            scene.add_geometry(
                mesh,
                node_name=sub_name,
                geom_name=sub_name,
                parent_node_name=organ_key,
            )

    # 1. LUNGS & AIRWAYS (`lungs`)
    # Coordinates calibrated inside human_body.glb lung_r [-0.135..0.006, 0.271..0.659] & lung_l [0.024..0.147, 0.397..0.668]
    def _lung_taper(side: float):
        def fn(v):
            o = v.copy()
            # Slightly narrower at apex (+y), concave mediastinal face toward x=0
            o[:, 0] *= (1.0 - 0.18 * np.clip(o[:, 1], 0, 1))
            # Mediastinal concavity
            inner = (o[:, 0] * (-side)) > 0
            o[inner, 0] *= 0.68
            # Posterior deeper than anterior
            o[:, 2] -= 0.08 * o[:, 1]
            return o
        return fn

    pink_lung = (224, 155, 162, 235)
    airway_col = (195, 205, 220, 235)

    right_upper = _deformed_ellipsoid((-0.070, 0.590, -0.004), (0.048, 0.068, 0.062), 3, _lung_taper(-1.0), pink_lung)
    right_middle = _deformed_ellipsoid((-0.072, 0.486, 0.024), (0.048, 0.056, 0.056), 3, _lung_taper(-1.0), (220, 148, 156, 235))
    right_lower = _deformed_ellipsoid((-0.074, 0.382, -0.024), (0.054, 0.088, 0.066), 3, _lung_taper(-1.0), (215, 142, 150, 235))
    left_upper = _deformed_ellipsoid((0.080, 0.578, 0.002), (0.046, 0.072, 0.060), 3, _lung_taper(1.0), pink_lung)
    left_lower = _deformed_ellipsoid((0.084, 0.440, -0.022), (0.050, 0.086, 0.064), 3, _lung_taper(1.0), (215, 142, 150, 235))

    trach_main = _sweep_tube(_bezier_curve([[0.0, 0.720, -0.006], [0.001, 0.650, -0.008], [0.002, 0.575, -0.012]], 16), 0.011, 14, rgba=airway_col)
    bronch_r = _sweep_tube(_bezier_curve([[0.001, 0.580, -0.012], [-0.030, 0.552, -0.015], [-0.062, 0.525, -0.015]], 12), np.linspace(0.009, 0.005, 12), 12, rgba=airway_col)
    bronch_l = _sweep_tube(_bezier_curve([[0.003, 0.580, -0.012], [0.036, 0.556, -0.014], [0.068, 0.532, -0.012]], 12), np.linspace(0.009, 0.005, 12), 12, rgba=airway_col)
    trachea_bronchi = _combine_meshes([trach_main, bronch_r, bronch_l], airway_col)

    add_organ("lungs", {
        "right_upper_lobe": right_upper,
        "right_middle_lobe": right_middle,
        "right_lower_lobe": right_lower,
        "left_upper_lobe": left_upper,
        "left_lower_lobe": left_lower,
        "trachea_bronchi": trachea_bronchi,
    })

    # 2. BREAST & AXILLA (`breast`)
    # Anterior thoracic wall sits at z ~ 0.095..0.115, y ~ 0.46..0.58, chest_port at (0.092, 0.56, 0.098)
    tissue_rose = (232, 184, 178, 220)
    node_teal = (120, 198, 178, 235)
    port_silver = (165, 185, 210, 255)

    def _flat_anterior(v):
        o = v.copy()
        o[o[:, 2] < 0, 2] *= 0.35
        return o

    left_breast_uoq = _deformed_ellipsoid((0.095, 0.532, 0.096), (0.038, 0.036, 0.024), 3, _flat_anterior, tissue_rose)
    left_breast_inner = _deformed_ellipsoid((0.052, 0.506, 0.106), (0.036, 0.036, 0.024), 3, _flat_anterior, tissue_rose)
    right_breast_uoq = _deformed_ellipsoid((-0.095, 0.532, 0.096), (0.038, 0.036, 0.024), 3, _flat_anterior, tissue_rose)
    right_breast_inner = _deformed_ellipsoid((-0.052, 0.506, 0.106), (0.036, 0.036, 0.024), 3, _flat_anterior, tissue_rose)

    ax_nodes = []
    for side in (-1.0, 1.0):
        for dx, dy, dz, r in [
            (0.145, 0.565, 0.032, 0.010),
            (0.155, 0.545, 0.024, 0.009),
            (0.162, 0.582, 0.015, 0.008),
            (0.132, 0.585, 0.048, 0.008),
        ]:
            ax_nodes.append(_deformed_ellipsoid((side * dx, dy, dz), (r, r * 1.25, r), 2, None, node_teal))
    ax_cord_l = _sweep_tube(_bezier_curve([[0.130, 0.585, 0.048], [0.150, 0.562, 0.030], [0.160, 0.540, 0.020]], 10), 0.003, 8, rgba=node_teal)
    ax_cord_r = _sweep_tube(_bezier_curve([[-0.130, 0.585, 0.048], [-0.150, 0.562, 0.030], [-0.160, 0.540, 0.020]], 10), 0.003, 8, rgba=node_teal)
    axillary_lymph_nodes = _combine_meshes(ax_nodes + [ax_cord_l, ax_cord_r], node_teal)

    port_hub = trimesh.creation.cylinder(radius=0.017, height=0.011, sections=24)
    port_hub.apply_transform(trimesh.transformations.translation_matrix([0.092, 0.560, 0.098]))
    port_catheter = _sweep_tube(
        _bezier_curve([[0.092, 0.560, 0.095], [0.072, 0.612, 0.058], [0.025, 0.625, 0.032], [-0.010, 0.558, 0.026]], 18),
        0.0035, 10, rgba=port_silver, roughness=0.25, metallic=0.65,
    )
    chest_port = _combine_meshes([port_hub, port_catheter], port_silver, roughness=0.22, metallic=0.72)

    add_organ("breast", {
        "left_breast_uoq": left_breast_uoq,
        "left_breast_inner": left_breast_inner,
        "right_breast_uoq": right_breast_uoq,
        "right_breast_inner": right_breast_inner,
        "axillary_lymph_nodes": axillary_lymph_nodes,
        "chest_port": chest_port,
    })

    # 3. LIVER & BILIARY (`liver`)
    # Inside liver [-0.133..0.110, 0.287..0.467, -0.067..0.118], gallbladder [-0.047, 0.326, 0.049]
    liver_brown = (165, 86, 78, 240)
    gall_green = (78, 152, 92, 245)

    def _liver_r_deform(v):
        o = v.copy()
        # Dome at top, tapered inferior edge on right lower border
        o[:, 1] -= 0.18 * np.clip(-o[:, 0], 0, 1)
        o[o[:, 1] < 0, 2] *= 0.72
        return o

    def _liver_l_deform(v):
        o = v.copy()
        # Tapering wedge toward anatomical left (+x)
        taper = np.clip(1.0 - 0.45 * o[:, 0], 0.35, 1.25)
        o[:, 1] *= taper
        o[:, 2] *= taper
        return o

    right_hepatic_lobe = _deformed_ellipsoid((-0.064, 0.376, 0.022), (0.066, 0.078, 0.072), 3, _liver_r_deform, liver_brown)
    left_hepatic_lobe = _deformed_ellipsoid((0.036, 0.402, 0.048), (0.062, 0.044, 0.044), 3, _liver_l_deform, (176, 94, 84, 240))
    gb_sac = _deformed_ellipsoid((-0.046, 0.312, 0.062), (0.016, 0.026, 0.016), 3, None, gall_green)
    cbd = _sweep_tube(_bezier_curve([[-0.040, 0.332, 0.056], [-0.024, 0.338, 0.044], [-0.015, 0.305, 0.034]], 12), 0.004, 10, rgba=gall_green)
    gallbladder_biliary = _combine_meshes([gb_sac, cbd], gall_green)

    add_organ("liver", {
        "right_hepatic_lobe": right_hepatic_lobe,
        "left_hepatic_lobe": left_hepatic_lobe,
        "gallbladder_biliary": gallbladder_biliary,
    })

    # 4. STOMACH & PANCREAS (`gi_upper`)
    # Stomach [0.045, 0.368, 0.044], Pancreas [0.009, 0.304, 0.024]
    stomach_col = (212, 138, 128, 235)
    panc_col = (228, 192, 118, 240)

    stomach_fundus_body = _sweep_tube(
        _bezier_curve([[0.014, 0.440, 0.038], [0.062, 0.422, 0.042], [0.088, 0.376, 0.056], [0.058, 0.332, 0.066]], 18),
        np.array([0.016, 0.024, 0.032, 0.036, 0.037, 0.036, 0.034, 0.032, 0.030, 0.029, 0.028, 0.027, 0.026, 0.025, 0.024, 0.023, 0.022, 0.021]),
        16, rgba=stomach_col,
    )
    stomach_antrum = _sweep_tube(
        _bezier_curve([[0.056, 0.332, 0.066], [0.025, 0.318, 0.068], [-0.012, 0.328, 0.056], [-0.032, 0.312, 0.038]], 16),
        np.linspace(0.022, 0.013, 16), 14, rgba=stomach_col,
    )
    pancreas_head = _deformed_ellipsoid((-0.024, 0.296, 0.024), (0.026, 0.026, 0.019), 3, None, panc_col)
    pancreas_body_tail = _sweep_tube(
        _bezier_curve([[-0.012, 0.300, 0.024], [0.022, 0.312, 0.020], [0.055, 0.324, 0.010], [0.082, 0.338, 0.002]], 16),
        np.linspace(0.019, 0.008, 16), 14, haustra_freq=7.0, haustra_amp=0.10, rgba=panc_col,
    )

    add_organ("gi_upper", {
        "stomach_fundus_body": stomach_fundus_body,
        "stomach_antrum": stomach_antrum,
        "pancreas_head": pancreas_head,
        "pancreas_body_tail": pancreas_body_tail,
    })

    # 5. COLORECTAL (`colon`)
    # Fits cleanly inside colon [-0.146..0.137, -0.028..0.329, -0.103..0.111]
    colon_col = (204, 152, 134, 235)
    ascending_colon = _sweep_tube(
        _bezier_curve([[-0.108, 0.075, 0.042], [-0.114, 0.145, 0.040], [-0.112, 0.218, 0.038], [-0.105, 0.278, 0.038]], 18),
        0.024, 16, haustra_freq=10.0, haustra_amp=0.12, rgba=colon_col,
    )
    transverse_colon = _sweep_tube(
        _bezier_curve([[-0.104, 0.278, 0.040], [-0.040, 0.242, 0.078], [0.038, 0.248, 0.078], [0.104, 0.296, 0.036]], 22),
        0.022, 16, haustra_freq=12.0, haustra_amp=0.12, rgba=colon_col,
    )
    descending_colon = _sweep_tube(
        _bezier_curve([[0.104, 0.296, 0.034], [0.112, 0.220, 0.026], [0.108, 0.142, 0.024], [0.095, 0.078, 0.022]], 18),
        0.021, 16, haustra_freq=10.0, haustra_amp=0.11, rgba=colon_col,
    )
    sigmoid_colon = _sweep_tube(
        _bezier_curve([[0.094, 0.078, 0.022], [0.068, 0.032, 0.042], [0.018, 0.048, 0.018], [0.002, 0.015, -0.010]], 16),
        0.019, 14, haustra_freq=8.0, haustra_amp=0.10, rgba=colon_col,
    )
    rectum = _sweep_tube(
        _bezier_curve([[0.002, 0.016, -0.010], [0.0, -0.022, -0.028], [0.0, -0.062, -0.026]], 12),
        np.array([0.019, 0.020, 0.021, 0.022, 0.022, 0.022, 0.021, 0.020, 0.018, 0.016, 0.014, 0.012]),
        14, rgba=(196, 142, 126, 238),
    )

    add_organ("colon", {
        "ascending_colon": ascending_colon,
        "transverse_colon": transverse_colon,
        "descending_colon": descending_colon,
        "sigmoid_colon": sigmoid_colon,
        "rectum": rectum,
    })

    # 6. KIDNEYS & PELVIC GU (`pelvic_gu`)
    # Kidneys: R [-0.068, 0.276, -0.015], L [0.072, 0.298, -0.024]; Bladder [0, -0.014, 0.023]
    renal_col = (162, 76, 76, 240)
    bladder_col = (218, 170, 128, 235)
    pelvic_gland_col = (196, 132, 146, 235)

    def _bean(side: float):
        def fn(v):
            o = v.copy()
            # Indent renal hilum facing x=0
            o[:, 0] -= side * 0.28 * np.exp(-3.5 * (o[:, 1] ** 2)) * (o[:, 0] * (-side) > 0)
            return o
        return fn

    kidney_left = _deformed_ellipsoid((0.072, 0.298, -0.024), (0.028, 0.050, 0.022), 3, _bean(1.0), renal_col)
    kidney_right = _deformed_ellipsoid((-0.068, 0.276, -0.015), (0.028, 0.050, 0.022), 3, _bean(-1.0), renal_col)
    bladder = _deformed_ellipsoid((0.0, -0.012, 0.026), (0.036, 0.032, 0.034), 3, None, bladder_col)
    prostate = _deformed_ellipsoid((0.0, -0.052, 0.014), (0.021, 0.018, 0.020), 2, None, pelvic_gland_col)

    uterus_body = _deformed_ellipsoid((0.0, 0.008, 0.002), (0.028, 0.032, 0.020), 2, None, (210, 138, 152, 235))
    ovary_l = _deformed_ellipsoid((0.044, 0.016, 0.004), (0.013, 0.010, 0.010), 2, None, (220, 156, 166, 235))
    ovary_r = _deformed_ellipsoid((-0.044, 0.016, 0.004), (0.013, 0.010, 0.010), 2, None, (220, 156, 166, 235))
    tube_l = _sweep_tube(_bezier_curve([[0.018, 0.026, 0.002], [0.036, 0.032, 0.004], [0.044, 0.022, 0.004]], 8), 0.004, 8, rgba=pelvic_gland_col)
    tube_r = _sweep_tube(_bezier_curve([[-0.018, 0.026, 0.002], [-0.036, 0.032, 0.004], [-0.044, 0.022, 0.004]], 8), 0.004, 8, rgba=pelvic_gland_col)
    uterus_ovaries = _combine_meshes([uterus_body, ovary_l, ovary_r, tube_l, tube_r], (210, 138, 152, 235))

    add_organ("pelvic_gu", {
        "kidney_left": kidney_left,
        "kidney_right": kidney_right,
        "bladder": bladder,
        "prostate": prostate,
        "uterus_ovaries": uterus_ovaries,
    })

    # 7. BRAIN & HEAD/NECK (`neuro_hn`)
    # Brain inside [ -0.083..0.085, 0.851..0.987, -0.129..0.080 ], cen=(0.0007, 0.9194, -0.0246)
    brain_col = (224, 186, 178, 235)
    cereb_col = (204, 164, 158, 238)
    thyroid_col = (198, 122, 128, 240)

    def _gyri(v):
        o = v.copy()
        ripple = 1.0 + 0.028 * np.sin(8.0 * o[:, 0]) * np.cos(8.0 * o[:, 1]) * np.sin(8.0 * o[:, 2])
        return o * ripple[:, None]

    # Paired hemispheres per lobe so longitudinal fissure reads cleanly
    brain_frontal = _combine_meshes([
        _deformed_ellipsoid((-0.028, 0.930, 0.034), (0.030, 0.042, 0.042), 3, _gyri, brain_col),
        _deformed_ellipsoid((0.028, 0.930, 0.034), (0.030, 0.042, 0.042), 3, _gyri, brain_col),
    ], brain_col)
    brain_parietal = _combine_meshes([
        _deformed_ellipsoid((-0.032, 0.958, -0.028), (0.034, 0.034, 0.044), 3, _gyri, (220, 182, 174, 235)),
        _deformed_ellipsoid((0.032, 0.958, -0.028), (0.034, 0.034, 0.044), 3, _gyri, (220, 182, 174, 235)),
    ], (220, 182, 174, 235))
    brain_temporal = _combine_meshes([
        _deformed_ellipsoid((-0.056, 0.902, -0.012), (0.022, 0.026, 0.042), 3, _gyri, (216, 176, 170, 235)),
        _deformed_ellipsoid((0.056, 0.902, -0.012), (0.022, 0.026, 0.042), 3, _gyri, (216, 176, 170, 235)),
    ], (216, 176, 170, 235))
    brain_occipital = _combine_meshes([
        _deformed_ellipsoid((-0.026, 0.922, -0.088), (0.030, 0.034, 0.034), 3, _gyri, (214, 174, 168, 235)),
        _deformed_ellipsoid((0.026, 0.922, -0.088), (0.030, 0.034, 0.034), 3, _gyri, (214, 174, 168, 235)),
    ], (214, 174, 168, 235))
    cerebellum = _combine_meshes([
        _deformed_ellipsoid((-0.024, 0.874, -0.072), (0.024, 0.020, 0.026), 3, _gyri, cereb_col),
        _deformed_ellipsoid((0.024, 0.874, -0.072), (0.024, 0.020, 0.026), 3, _gyri, cereb_col),
    ], cereb_col)

    thy_l = _deformed_ellipsoid((0.016, 0.706, 0.016), (0.011, 0.022, 0.012), 2, None, thyroid_col)
    thy_r = _deformed_ellipsoid((-0.016, 0.706, 0.016), (0.011, 0.022, 0.012), 2, None, thyroid_col)
    thy_isthmus = _deformed_ellipsoid((0.0, 0.700, 0.022), (0.014, 0.008, 0.007), 2, None, thyroid_col)
    thyroid = _combine_meshes([thy_l, thy_r, thy_isthmus], thyroid_col)

    cerv_parts = []
    for side in (-1.0, 1.0):
        cerv_parts.append(_sweep_tube(_bezier_curve([[side * 0.036, 0.778, 0.002], [side * 0.034, 0.734, 0.008], [side * 0.032, 0.688, 0.012]], 10), 0.003, 8, rgba=node_teal))
        for y in (0.768, 0.742, 0.716, 0.692):
            cerv_parts.append(_deformed_ellipsoid((side * 0.035, y, 0.006), (0.007, 0.009, 0.007), 2, None, node_teal))
    cervical_lymph_nodes = _combine_meshes(cerv_parts, node_teal)

    add_organ("neuro_hn", {
        "brain_frontal": brain_frontal,
        "brain_temporal": brain_temporal,
        "brain_parietal": brain_parietal,
        "brain_occipital": brain_occipital,
        "cerebellum": cerebellum,
        "thyroid": thyroid,
        "cervical_lymph_nodes": cervical_lymph_nodes,
    })

    # 8. SYSTEMIC BLOOD CANCERS (`hematologic`)
    # Spleen cen=(0.100, 0.355, -0.008) + cervical/axillary/mediastinal/inguinal lymphatic chain
    spleen_col = (146, 70, 96, 240)
    lymph_col = (94, 188, 168, 232)

    def _spleen_deform(v):
        o = v.copy()
        o[o[:, 0] < 0, 0] *= 0.55
        return o

    spleen = _deformed_ellipsoid((0.100, 0.356, -0.008), (0.030, 0.042, 0.048), 3, _spleen_deform, spleen_col)

    lymph_parts = []
    # Central thoracic/para-aortic lymphatic trunk + iliac bifurcation + nodes
    lymph_parts.append(_sweep_tube(_bezier_curve([[0.002, 0.680, -0.010], [0.004, 0.500, -0.015], [0.002, 0.320, -0.010], [0.0, 0.160, 0.0]], 20), 0.004, 8, rgba=lymph_col))
    lymph_parts.append(_sweep_tube(_bezier_curve([[0.0, 0.160, 0.0], [0.045, 0.070, 0.018], [0.078, -0.025, 0.028]], 12), 0.0035, 8, rgba=lymph_col))
    lymph_parts.append(_sweep_tube(_bezier_curve([[0.0, 0.160, 0.0], [-0.045, 0.070, 0.018], [-0.078, -0.025, 0.028]], 12), 0.0035, 8, rgba=lymph_col))
    for lx, ly, lz in [
        (0.034, 0.735, 0.006), (-0.034, 0.735, 0.006),
        (0.016, 0.560, -0.008), (-0.016, 0.560, -0.008),
        (0.012, 0.480, -0.012), (-0.012, 0.480, -0.012),
        (0.145, 0.565, 0.030), (-0.145, 0.565, 0.030),
        (0.014, 0.260, -0.008), (-0.014, 0.260, -0.008),
        (0.055, 0.055, 0.022), (-0.055, 0.055, 0.022),
        (0.078, -0.020, 0.028), (-0.078, -0.020, 0.028),
    ]:
        lymph_parts.append(_deformed_ellipsoid((lx, ly, lz), (0.009, 0.012, 0.009), 2, None, lymph_col))
    lymphatic_chain = _combine_meshes(lymph_parts, lymph_col)

    add_organ("hematologic", {
        "spleen": spleen,
        "lymphatic_chain": lymphatic_chain,
    })

    return scene


def main():
    out_path = os.path.join("frontend", "static", "models", "anatomy_atlas.glb")
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    scene = build_atlas()
    glb_bytes = trimesh.exchange.gltf.export_glb(scene)
    with open(out_path, "wb") as f:
        f.write(glb_bytes)
    size_kb = len(glb_bytes) / 1024.0
    print(f"Wrote {out_path} ({size_kb:.1f} KB, {len(scene.geometry)} sub-meshes)")


if __name__ == "__main__":
    main()
