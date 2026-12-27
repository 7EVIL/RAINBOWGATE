"""
Gold Star Coin Builder for Autodesk Maya (Python 3, Maya 2022 or newer)

HOW TO RUN
    Maya > Windows > General Editors > Script Editor > a Python tab,
    open this file (File > Load Script...) and press Ctrl+Enter.

WHAT IT MAKES
    One closed mesh, 100 % real 4-sided faces (no triangles, no n-gons):
    raised rounded star on both sides, recessed field with a groove,
    rounded rim and notched edge. Soft bevels, clean UVs, gold material,
    pivot in the centre, front side facing +Z.

HOW THE TOPOLOGY STAYS ALL-QUAD
    The inside of the star is five 4-sided patches that meet in the centre
    (centre / valley / tip / valley), so no triangle fan is needed.
    Everything outside the star is edge loops with the same vertex count.
    80 vertices around fits both the 5-point star (16 per arm)
    and 16 edge notches (5 per notch).

All sizes are in centimetres.
"""
import json
import math
from contextlib import contextmanager

import maya.cmds as cmds
import maya.api.OpenMaya as om

WINDOW = "goldCoinBuilderWin"
COIN_NAME = "SM_GoldCoin"
MATERIAL_NAME = "M_GoldCoin"
PARAM_ATTR = "goldCoinParams"

DEFAULTS = {
    "diameter": 10.0,      # cm
    "thickness": 2.35,     # cm
    "star": 1.0,           # star size multiplier
    "relief": 1.0,         # height of the star / depth of the field
    "notch_depth": 1.0,    # depth of the edge notches
    "notches": 16,         # 0, 8, 10, 16 or 20
    "quality": "game",     # light, game or high
}

LIMITS = {
    "diameter": (0.5, 500.0),
    "thickness": (0.05, 250.0),
    "star": (0.6, 1.15),
    "relief": (0.3, 1.6),
    "notch_depth": (0.0, 2.0),
}

NOTCH_COUNTS = (0, 8, 10, 16, 20)

# n     = edges from a star tip to the next valley (10 * n vertices around)
# field = quad rows between the star and the groove
# star / rim = segments of every rounded corner, from the inside to the outside
QUALITY = {
    "light": {"n": 8, "field": 1, "star": (1, 2), "rim": (1, 1, 1, 1, 2)},
    "game": {"n": 8, "field": 2, "star": (1, 3), "rim": (1, 1, 1, 2, 3)},
    "high": {"n": 16, "field": 4, "star": (3, 5), "rim": (2, 2, 3, 4, 5)},
}
QUALITY_LABELS = (
    ("light", "Light (many coins on screen)"),
    ("game", "Game AAA (default)"),
    ("high", "High (close-up / bake)"),
)

ARM = 2.0 * math.pi / 5.0


# ---------------------------------------------------------------------------
# Shape maths. Everything here works on a coin with radius 1.
# ---------------------------------------------------------------------------

def _rotate(p, angle):
    """Rotate a 2D point clockwise."""
    c, s = math.cos(angle), math.sin(angle)
    return (p[0] * c + p[1] * s, -p[0] * s + p[1] * c)


def _fillet_corners(points, radii, segments):
    """Round the inner corners of an open 2D line. One point list per corner."""
    corners = []
    for i in range(1, len(points) - 1):
        px, py = points[i]
        ax, ay = points[i - 1][0] - px, points[i - 1][1] - py
        bx, by = points[i + 1][0] - px, points[i + 1][1] - py
        la, lb = math.hypot(ax, ay), math.hypot(bx, by)
        ax, ay, bx, by = ax / la, ay / la, bx / lb, by / lb
        half = 0.5 * math.acos(max(-1.0, min(1.0, ax * bx + ay * by)))
        radius = radii[i - 1]
        # Never let two roundings run into each other.
        cut = min(radius / math.tan(half), 0.46 * min(la, lb))
        radius = cut * math.tan(half)
        mx, my = ax + bx, ay + by
        ml = math.hypot(mx, my)
        dist = radius / math.sin(half)
        cx, cy = px + mx / ml * dist, py + my / ml * dist
        a0 = math.atan2(py + ay * cut - cy, px + ax * cut - cx)
        a1 = math.atan2(py + by * cut - cy, px + bx * cut - cx)
        sweep = (a1 - a0 + math.pi) % (2.0 * math.pi) - math.pi
        count = segments[i - 1]
        corners.append([
            (cx + radius * math.cos(a0 + sweep * k / count),
             cy + radius * math.sin(a0 + sweep * k / count))
            for k in range(count + 1)])
    return corners


def _star_half_arm(n, size):
    """Points and outward normals from a star tip (+Y) to the next valley.

    Moving every point along its normal gives a perfectly parallel outline,
    because the centres of the rounded corners stay where they are.
    """
    tip, valley = 0.666 * size, 0.323 * size
    r_tip, r_valley = 0.085 * size, 0.060 * size
    vdir = (math.sin(ARM / 2), math.cos(ARM / 2))
    ex, ey = valley * vdir[0], valley * vdir[1] - tip
    length = math.hypot(ex, ey)
    nx, ny = -ey / length, ex / length
    tip_c = (0.0, tip - r_tip / ny)
    s = (r_valley + tip * ny) / (vdir[0] * nx + vdir[1] * ny)
    val_c = (s * vdir[0], s * vdir[1])
    theta = math.atan2(nx, ny)

    n_tip = max(1, int(round(n * 0.375)))
    n_val = max(1, n // 4)
    n_line = n - n_tip - n_val
    p1 = (tip_c[0] + r_tip * nx, tip_c[1] + r_tip * ny)
    p2 = (val_c[0] - r_valley * nx, val_c[1] - r_valley * ny)

    points, normals = [], []
    for j in range(n + 1):
        if j <= n_tip:
            a = theta * j / n_tip
            nrm = (math.sin(a), math.cos(a))
            pos = (tip_c[0] + r_tip * nrm[0], tip_c[1] + r_tip * nrm[1])
        elif j < n_tip + n_line:
            t = float(j - n_tip) / n_line
            nrm = (nx, ny)
            pos = (p1[0] + (p2[0] - p1[0]) * t, p1[1] + (p2[1] - p1[1]) * t)
        else:
            t = float(j - n_tip - n_line) / n_val
            a = theta + (ARM / 2 - theta) * t
            nrm = (math.sin(a), math.cos(a))
            pos = (val_c[0] - r_valley * nrm[0], val_c[1] - r_valley * nrm[1])
        points.append(pos)
        normals.append(nrm)
    return points, normals, r_tip, r_valley


def _full_ring(half):
    """Repeat a half arm (tip to valley) to the whole clockwise ring."""
    n = len(half) - 1
    ring = []
    for i in range(10 * n):
        arm, j = divmod(i, 2 * n)
        if j <= n:
            ring.append(_rotate(half[j], arm * ARM))
        else:
            x, y = half[2 * n - j]
            ring.append(_rotate((-x, y), (arm + 1) * ARM))
    return ring


def _star_patch(n, top_half, inner_half):
    """Quad grid for one fifth of the star top, relaxed to even quads.

    grid[u][v]: [0][0] is the coin centre, [n][n] the tip,
    [n][0] the right valley and [0][n] the left valley.
    """
    valley = inner_half[n]
    right = [inner_half[n - v] for v in range(n + 1)]
    grid = [[None] * (n + 1) for _ in range(n + 1)]
    for u in range(n + 1):
        for v in range(n + 1):
            a, b = float(u) / n, float(v) / n
            c0 = (valley[0] * a, valley[1] * a)
            d0 = (-valley[0] * b, valley[1] * b)
            c1 = (-right[u][0], right[u][1])
            d1 = right[v]
            tip = right[n]
            grid[u][v] = tuple(
                (1 - b) * c0[k] + b * c1[k] + (1 - a) * d0[k] + a * d1[k]
                - (a * (1 - b) * valley[k]
                   + b * (1 - a) * (-valley[0], valley[1])[k]
                   + a * b * tip[k])
                for k in (0, 1))

    for _ in range(3 * n):
        new = [row[:] for row in grid]
        for u in range(n + 1):
            for v in range(u + 1):       # the other half is the mirror image
                if u == 0:
                    continue
                near = [grid[u - 1][v]]
                if u < n:
                    near.append(grid[u + 1][v])
                else:
                    near.append(top_half[n - v])
                if v < n:
                    near.append(grid[u][v + 1])
                if v > 0:
                    near.append(grid[u][v - 1])
                else:                    # neighbour in the next fifth
                    near.append(_rotate(grid[1][u], ARM))
                if u == n and v == n:
                    near = [grid[n - 1][n], grid[n][n - 1], top_half[0]]
                x = sum(p[0] for p in near) / len(near)
                y = sum(p[1] for p in near) / len(near)
                new[u][v] = (x, y)
                new[v][u] = (-x, y)
            new[u][u] = (0.0, new[u][u][1])
        grid = new
    return grid


def _notch_layout(total, count):
    """Angle and depth (0..1) of every vertex on the outer edge."""
    step = 2.0 * math.pi / total
    if not count:
        return [i * step for i in range(total)], [0.0] * total
    per = total // count
    half_pitch = math.pi / count
    half_width = min(math.radians(2.1), 0.3 * half_pitch)
    groove = max(1, int(round(per * 0.2)))
    angles, depth = [], []
    for i in range(total):
        notch, j = divmod(i, per)
        side = 1.0
        if j > per / 2.0:
            notch, j, side = notch + 1, per - j, -1.0
        if j <= groove:
            offset = half_width * j / groove
            amount = 0.5 * (1.0 + math.cos(math.pi * j / groove))
        else:
            t = (j - groove) / (per / 2.0 - groove)
            offset = half_width + (half_pitch - half_width) * t
            amount = 0.0
        angles.append(notch * 2.0 * half_pitch + side * offset)
        depth.append(amount)
    return angles, depth


def build_coin_data(params):
    """Return points, faces and UVs of the coin in centimetres."""
    p = dict(DEFAULTS, **params)
    q = QUALITY[p["quality"]]
    n = q["n"]
    total = 10 * n
    radius = p["diameter"] * 0.5
    h = p["thickness"] / p["diameter"]          # half thickness, radius = 1
    thin = min(1.0, h / 0.16)                   # thin coins get flatter relief
    k = p["relief"] * thin
    z_field = h - 0.062 * k
    z_groove = z_field - 0.014 * k
    z_star = h - 0.006 * k

    pts, uvs, rings, quads = [], [], [], []     # front side only

    def add_ring(xy, z, uv):
        start = len(pts)
        for i in range(total):
            pts.append((xy[i][0], xy[i][1], z))
            uvs.append(uv[i])
        rings.append([start + i for i in range(total)])

    # --- star -------------------------------------------------------------
    half, normals, r_tip, r_valley = _star_half_arm(n, p["star"])

    def inset(d):
        return [(a[0] - b[0] * d, a[1] - b[1] * d)
                for a, b in zip(half, normals)]

    base, top = _fillet_corners(
        [(-0.030, z_field), (0.0, z_field), (0.018, z_star), (0.075, z_star)],
        (0.012, 0.032), q["star"])
    star_profile = (base + top)[::-1]           # (inset, z), top to bottom
    d_top = star_profile[0][0]
    top_half = inset(d_top)
    inner_half = inset(d_top + 0.6 * (r_tip - d_top))
    grid = _star_patch(n, top_half, inner_half)

    pts.append((0.0, 0.0, z_star))
    uvs.append((0.0, 0.0))
    index = {}
    for arm in range(5):
        for u in range(1, n):
            for v in range(n):
                xy = _rotate(grid[u][v], arm * ARM)
                index[arm, u, v] = len(pts)
                pts.append((xy[0], xy[1], z_star))
                uvs.append(xy)
    inner = _full_ring([grid[n][n - j] for j in range(n + 1)])
    add_ring(inner, z_star, inner)

    def patch_id(arm, u, v):
        if u == n:
            return rings[0][(2 * n * arm + n - v) % total]
        if v == n:
            return rings[0][(2 * n * arm - n + u) % total]
        if u == 0:
            return 0 if v == 0 else index[(arm - 1) % 5, v, 0]
        return index[arm, u, v]

    for arm in range(5):
        for u in range(n):
            for v in range(n):
                quads.append((patch_id(arm, u, v), patch_id(arm, u + 1, v),
                              patch_id(arm, u + 1, v + 1),
                              patch_id(arm, u, v + 1)))

    # "extra" is how much longer the real surface is than its flat view.
    # Adding it to the UVs keeps the texture unstretched on the steep walls.
    extra = 0.0
    prev = star_profile[0]
    full_normals = _full_ring(normals)
    wall = sum(math.hypot(b[0] - a[0], b[1] - a[1]) - abs(b[0] - a[0])
               for a, b in zip(star_profile, star_profile[1:]))
    # A small star has tight valleys: limit it there so the UVs never fold.
    room = 0.7 * (r_valley + star_profile[-1][0])
    share = min(1.0, room / wall)
    for d, z in star_profile:
        extra += share * (math.hypot(d - prev[0], z - prev[1])
                          - abs(d - prev[0]))
        prev = (d, z)
        xy = _full_ring(inset(d))
        add_ring(xy, z, [(a[0] + b[0] * extra, a[1] + b[1] * extra)
                         for a, b in zip(xy, full_normals)])
    star_edge = [pts[i][:2] for i in rings[-1]]

    # --- field, groove, rim and outer edge ----------------------------------
    bevel = 0.050 * thin
    # The notches must stay inside the rounding of the outer edge.
    notch_cut = min(0.022 * p["notch_depth"], 0.7 * bevel)
    corners = _fillet_corners(
        [(0.680, z_field), (0.712, z_field), (0.722, z_groove),
         (0.738, z_groove), (0.756, h), (1.0, h), (1.0, 0.0)],
        (0.010, 0.008, 0.010, 0.022, bevel), q["rim"])
    even = [2.0 * math.pi * i / total for i in range(total)]
    warped, depth = _notch_layout(total, p["notches"])

    r_field, z_first = corners[0][0]
    rows = q["field"]
    for row in range(1, rows):
        t = float(row) / rows
        xy, uv = [], []
        for i in range(total):
            c = (math.sin(even[i]), math.cos(even[i]))
            a = tuple(star_edge[i][m] * (1 - t) + c[m] * r_field * t
                      for m in (0, 1))
            xy.append(a)
            uv.append(tuple(
                a[m] + extra * (full_normals[i][m] * (1 - t) + c[m] * t)
                for m in (0, 1)))
        add_ring(xy, z_field, uv)

    prev = (r_field, z_first)
    for c_id, corner in enumerate(corners):
        outer = c_id == len(corners) - 1
        for s, (r, z) in enumerate(corner):
            extra += math.hypot(r - prev[0], z - prev[1]) - abs(r - prev[0])
            prev = (r, z)
            xy, uv = [], []
            # The notches fade in over the outer rounding.
            fade = float(s) / (len(corner) - 1) if outer else 0.0
            cut = notch_cut * math.sin(fade * math.pi / 2)
            for i in range(total):
                a = warped[i] if outer else even[i]
                c = (math.sin(a), math.cos(a))
                rr = r - cut * depth[i]
                xy.append((c[0] * rr, c[1] * rr))
                uv.append((c[0] * (r + extra), c[1] * (r + extra)))
            add_ring(xy, z, uv)

    for a, b in zip(rings, rings[1:]):
        for i in range(total):
            j = (i + 1) % total
            quads.append((a[i], a[j], b[j], b[i]))

    # --- mirror to the back and close the side ------------------------------
    count = len(pts)
    rim = rings[-1]
    points = [(x * radius, y * radius, z * radius) for x, y, z in pts]
    points += [(x * radius, y * radius, -z * radius) for x, y, z in pts]
    faces = list(quads)
    faces += [tuple(i + count for i in reversed(f)) for f in quads]
    side_start = len(faces)
    for i in range(total):
        j = (i + 1) % total
        faces.append((rim[i], rim[j], rim[j] + count, rim[i] + count))

    # --- UV layout: two discs on top, the side as two strips below ----------
    disc = 1.0 + extra
    side_h = 2.0 * pts[rim[0]][2]
    pad = 0.04
    width = 4.0 * disc + 3.0 * pad
    height = 2.0 * disc + 2.0 * side_h + 4.0 * pad
    scale = 1.0 / max(width, height)
    ox, oy = 0.5 - 0.5 * width * scale, 0.5 - 0.5 * height * scale
    cy = 2.0 * side_h + 3.0 * pad + disc

    def place(u, v):
        return (ox + u * scale, oy + v * scale)

    uv_list = [place(pad + disc + u, cy + v) for u, v in uvs]
    uv_list += [place(2 * pad + 3 * disc - u, cy + v) for u, v in uvs]
    uv_faces = list(faces[:side_start])
    half_n = total // 2
    left = 0.5 * (width - math.pi)
    for strip in range(2):
        start = len(uv_list)
        low = pad + strip * (side_h + pad)
        for i in range(half_n + 1):
            a = i + strip * half_n
            angle = warped[a] if a < total else 2.0 * math.pi
            u = left + angle - strip * math.pi
            uv_list.append(place(u, low))
            uv_list.append(place(u, low + side_h))
        for i in range(half_n):
            a = start + 2 * i
            uv_faces.append((a, a + 2, a + 3, a + 1))

    return {"points": points, "faces": faces,
            "uvs": uv_list, "uv_faces": uv_faces}


# ---------------------------------------------------------------------------
# Maya scene
# ---------------------------------------------------------------------------

@contextmanager
def _undo_off():
    state = cmds.undoInfo(query=True, state=True)
    cmds.undoInfo(stateWithoutFlush=False)
    try:
        yield
    finally:
        cmds.undoInfo(stateWithoutFlush=state)


@contextmanager
def _undo_chunk(name):
    cmds.undoInfo(openChunk=True, chunkName=name)
    try:
        yield
    finally:
        cmds.undoInfo(closeChunk=True)


def _mesh_fn(node):
    sel = om.MSelectionList()
    sel.add(node)
    path = sel.getDagPath(0)
    path.extendToShape()
    return om.MFnMesh(path)


def _shape(coin):
    shapes = cmds.listRelatives(coin, shapes=True, fullPath=True,
                                noIntermediate=True, type="mesh")
    return shapes[0] if shapes else None


def _make_mesh(data):
    """Create a mesh transform. The duplicate at the end makes it undoable."""
    counts = [4] * len(data["faces"])
    with _undo_off():
        fn = om.MFnMesh()
        obj = fn.create([om.MPoint(*p) for p in data["points"]], counts,
                        [i for f in data["faces"] for i in f])
        fn.setUVs([uv[0] for uv in data["uvs"]], [uv[1] for uv in data["uvs"]])
        fn.assignUVs(counts, [i for f in data["uv_faces"] for i in f])
        edges = fn.numEdges
        fn.setEdgeSmoothings(list(range(edges)), [True] * edges)
        fn.updateSurface()
        temp = om.MFnDagNode(obj).fullPathName()
    copy = cmds.duplicate(temp, name=COIN_NAME + "_new#")[0]
    with _undo_off():
        cmds.delete(temp)
    # Large faces decide the shading: flat areas stay flat, bevels stay smooth.
    cmds.setAttr(_shape(copy) + ".vertexNormalMethod", 3)
    return cmds.ls(copy, long=True)[0]


def _gold_shading_group():
    if cmds.objExists(MATERIAL_NAME):
        groups = cmds.listConnections(MATERIAL_NAME, type="shadingEngine")
        if groups:
            return groups[0]
    mat = cmds.shadingNode("standardSurface", asShader=True,
                           name=MATERIAL_NAME)
    cmds.setAttr(mat + ".base", 1.0)
    cmds.setAttr(mat + ".baseColor", 0.93, 0.56, 0.13, type="double3")
    cmds.setAttr(mat + ".metalness", 1.0)
    cmds.setAttr(mat + ".specular", 1.0)
    cmds.setAttr(mat + ".specularColor", 1.0, 0.86, 0.55, type="double3")
    cmds.setAttr(mat + ".specularRoughness", 0.32)
    group = cmds.sets(renderable=True, noSurfaceShader=True, empty=True,
                      name=mat + "SG")
    cmds.connectAttr(mat + ".outColor", group + ".surfaceShader", force=True)
    return group


def read_params(coin):
    """Settings stored on a coin, or None if the node is not a coin."""
    if not coin or not cmds.objExists(coin):
        return None
    if not cmds.attributeQuery(PARAM_ATTR, node=coin, exists=True):
        return None
    try:
        stored = json.loads(cmds.getAttr(coin + "." + PARAM_ATTR))
    except (TypeError, ValueError):
        return None
    return dict(DEFAULTS, **stored)


def _write_params(coin, params):
    if not cmds.attributeQuery(PARAM_ATTR, node=coin, exists=True):
        cmds.addAttr(coin, longName=PARAM_ATTR, dataType="string")
    cmds.setAttr(coin + "." + PARAM_ATTR, json.dumps(params, sort_keys=True),
                 type="string")


def is_editable(coin, data):
    """False if the mesh was changed by hand, so nothing gets overwritten."""
    shape = _shape(coin)
    if not shape:
        return False
    if cmds.listConnections(shape + ".inMesh", source=True):
        return False
    fn = _mesh_fn(shape)
    return (fn.numVertices == len(data["points"])
            and fn.numPolygons == len(data["faces"]))


def create_coin(**params):
    """Create a new coin and return its name. Undo removes it in one step."""
    params = dict(DEFAULTS, **params)
    with _undo_chunk("Create gold coin"):
        node = _make_mesh(build_coin_data(params))
        cmds.sets(_shape(node), edit=True, forceElement=_gold_shading_group())
        coin = cmds.rename(node, COIN_NAME if not cmds.objExists(COIN_NAME)
                           else COIN_NAME + "_#")
        _write_params(coin, params)
        cmds.select(coin, replace=True)
    return coin


def update_coin(coin, params):
    """Rebuild the mesh under the same transform.

    Position, rotation, parent, name and material are kept.
    Returns False if the mesh was edited by hand.
    """
    old_params = read_params(coin)
    if old_params is None or not is_editable(coin, build_coin_data(old_params)):
        return False
    params = dict(DEFAULTS, **params)
    selection = cmds.ls(selection=True, long=True)
    with _undo_chunk("Edit gold coin"):
        old = _shape(coin)
        short = old.split("|")[-1]
        same = all(old_params[key] == params[key]
                   for key in ("quality", "notches"))
        groups = list(dict.fromkeys(
            cmds.listConnections(old, type="shadingEngine") or []))
        per_face = {}
        if same and len(groups) > 1:            # keep per-face materials
            for group in groups:
                per_face[group] = [
                    m[m.index(".f["):] for m in cmds.sets(group, query=True) or []
                    if ".f[" in m
                    and _shape(m.split(".")[0]) == old]

        node = _make_mesh(build_coin_data(params))
        new = cmds.parent(_shape(node), coin, shape=True, relative=True)[0]
        cmds.delete(old)
        cmds.delete(node)
        new = cmds.rename(new, short)
        new = _shape(coin)
        cmds.sets(new, edit=True, forceElement=(
            groups[0] if groups else _gold_shading_group()))
        for group, members in per_face.items():
            if members:
                cmds.sets([new + m for m in members], edit=True,
                          forceElement=group)
        _write_params(coin, params)
        kept = [s for s in selection if cmds.objExists(s)]
        cmds.select(kept or [coin], replace=True)
    return True


def mesh_report(coin):
    """Counts read from the real mesh in the scene."""
    fn = _mesh_fn(_shape(coin))
    counts, _ = fn.getVertices()
    quads = sum(1 for c in counts if c == 4)
    return {"vertices": fn.numVertices, "quads": quads,
            "not_quads": len(counts) - quads,
            "triangles": sum(c - 2 for c in counts)}


# ---------------------------------------------------------------------------
# UI
# ---------------------------------------------------------------------------

class CoinWindow(object):

    def __init__(self):
        self.coin = None                        # UUID, survives renaming
        self.params = dict(DEFAULTS)
        self.before = None                      # settings before a slider drag
        self.sliders = {}

    # -- window --------------------------------------------------------------
    def show(self):
        if cmds.window(WINDOW, exists=True):
            cmds.deleteUI(WINDOW)
        cmds.window(WINDOW, title="Gold Coin Builder", sizeable=True,
                    widthHeight=(430, 430))
        cmds.scrollLayout(childResizable=True)
        cmds.columnLayout(adjustableColumn=True, rowSpacing=6,
                          columnOffset=("both", 8))
        cmds.separator(height=4, style="none")
        self.title = cmds.text(label="", align="left", font="boldLabelFont",
                               height=22)

        self._frame("Size (cm)")
        self._slider("diameter", "Diameter", 1.0, 100.0)
        self._slider("thickness", "Thickness", 0.1, 30.0)
        self.lock = cmds.checkBoxGrp(
            label="Keep proportions", numberOfCheckBoxes=1, value1=True,
            columnWidth=(1, 110),
            annotation="On: both sliders scale the whole coin. "
                       "Off: change diameter and thickness separately.")
        self._end_frame()

        self._frame("Shape")
        self._slider("star", "Star size", *LIMITS["star"])
        self._slider("relief", "Star height", *LIMITS["relief"])
        self._slider("notch_depth", "Notch depth", *LIMITS["notch_depth"])
        self.notches = cmds.optionMenuGrp(
            label="Edge notches", columnWidth=(1, 110),
            changeCommand=self._on_menu)
        for count in NOTCH_COUNTS:
            cmds.menuItem(label=str(count) if count else "None (smooth edge)")
        self.quality = cmds.optionMenuGrp(
            label="Mesh detail", columnWidth=(1, 110),
            changeCommand=self._on_menu)
        for _, label in QUALITY_LABELS:
            cmds.menuItem(label=label)
        self._end_frame()

        self.info = cmds.text(label="", align="left", height=36)
        cmds.rowLayout(numberOfColumns=2, adjustableColumn=1,
                       columnWidth2=(260, 130),
                       columnAttach=[(1, "both", 0), (2, "both", 4)])
        cmds.button(label="Create new coin", height=34,
                    backgroundColor=(0.80, 0.60, 0.20),
                    command=self._on_create)
        cmds.button(label="Reset sliders", height=34, width=120,
                    command=self._on_reset)
        cmds.setParent("..")

        for event in ("SelectionChanged", "Undo", "Redo", "SceneOpened",
                      "NewSceneOpened"):
            cmds.scriptJob(event=[event, self._sync], parent=WINDOW)
        cmds.showWindow(WINDOW)
        self._sync()
        if not self._coin():
            found = [c for c in cmds.ls("*." + PARAM_ATTR, objectsOnly=True,
                                        long=True, recursive=True) or []
                     if read_params(c)]
            if found:
                self._use(found[-1])
            else:
                self._on_create()

    def _frame(self, label):
        cmds.frameLayout(label=label, collapsable=True, marginHeight=6)
        cmds.columnLayout(adjustableColumn=True, rowSpacing=3)

    def _end_frame(self):
        cmds.setParent("..")
        cmds.setParent("..")

    def _slider(self, key, label, low, high):
        low_limit, high_limit = LIMITS[key]
        self.sliders[key] = cmds.floatSliderGrp(
            label=label, field=True, precision=2,
            minValue=low, maxValue=high,
            fieldMinValue=low_limit, fieldMaxValue=high_limit,
            value=DEFAULTS[key], columnWidth3=(110, 65, 200),
            adjustableColumn=3,
            dragCommand=lambda value, k=key: self._on_drag(k, value),
            changeCommand=lambda value, k=key: self._on_change(k, value))

    # -- state -----------------------------------------------------------------
    def _coin(self):
        nodes = cmds.ls(self.coin, long=True) if self.coin else []
        return nodes[0] if nodes else None

    def _use(self, coin):
        self.coin = cmds.ls(coin, uuid=True)[0]
        self.params = read_params(coin)
        self.before = None
        self._refresh()

    def _sync(self, *_):
        """Follow the selection and undo / redo."""
        for node in cmds.ls(selection=True, long=True, objectsOnly=True) or []:
            if cmds.nodeType(node) == "mesh":
                node = cmds.listRelatives(node, parent=True, fullPath=True)[0]
            if read_params(node):
                self._use(node)
                return
        coin = self._coin()
        if coin and read_params(coin):
            self._use(coin)
        else:
            self.coin = None
            self._refresh()

    def _refresh(self):
        for key, control in self.sliders.items():
            cmds.floatSliderGrp(control, edit=True, value=self.params[key])
        cmds.optionMenuGrp(self.notches, edit=True, select=(
            NOTCH_COUNTS.index(self.params["notches"]) + 1))
        names = [key for key, _ in QUALITY_LABELS]
        cmds.optionMenuGrp(self.quality, edit=True, select=(
            names.index(self.params["quality"]) + 1))
        coin = self._coin()
        if not coin:
            cmds.text(self.title, edit=True,
                      label="No coin yet - press Create new coin")
            cmds.text(self.info, edit=True, label="")
            return
        cmds.text(self.title, edit=True,
                  label="Editing: " + coin.split("|")[-1])
        if _shape(coin):
            r = mesh_report(coin)
            cmds.text(self.info, edit=True, label=(
                "{:,} quads  |  {:,} vertices  |  {:,} triangles in engine\n"
                "Faces that are not 4-sided: {}".format(
                    r["quads"], r["vertices"], r["triangles"],
                    r["not_quads"])))

    def _changed(self, key, value):
        """Current settings with one value changed (and proportions kept)."""
        params = dict(self.before or self.params)
        if key in ("diameter", "thickness"):
            other = "thickness" if key == "diameter" else "diameter"
            if cmds.checkBoxGrp(self.lock, query=True, value1=True):
                low, high = LIMITS[other]
                factor = value / params[key]
                factor = max(low / params[other],
                             min(high / params[other], factor))
                params[other] *= factor
                value = params[key] * factor
        params[key] = value
        # Outside this range the coin is a needle or a sheet of paper.
        ratio = params["thickness"] / params["diameter"]
        if not 0.03 <= ratio <= 1.5:
            ratio = max(0.03, min(1.5, ratio))
            if key == "diameter":
                params["diameter"] = params["thickness"] / ratio
            else:
                params["thickness"] = params["diameter"] * ratio
        return params

    # -- callbacks -------------------------------------------------------------
    def _on_drag(self, key, value):
        """Fast live preview while the mouse button is down."""
        coin = self._coin()
        if self.before is None:
            self.before = dict(self.params)
            self.live = bool(coin) and is_editable(
                coin, build_coin_data(self.before))
        self.params = self._changed(key, value)
        for name in ("diameter", "thickness"):
            if name != key:
                cmds.floatSliderGrp(self.sliders[name], edit=True,
                                    value=self.params[name])
        if self.live:
            self._set_points(coin, self.params)

    def _on_change(self, key, value):
        """Slider released or a number typed: one undoable step."""
        params = self._changed(key, value)
        if self.before is not None:
            if self.live and self._coin():
                self._set_points(self._coin(), self.before)
            self.before = None
        self._apply(params)

    def _on_menu(self, *_):
        params = dict(self.params)
        params["notches"] = NOTCH_COUNTS[
            cmds.optionMenuGrp(self.notches, query=True, select=True) - 1]
        params["quality"] = QUALITY_LABELS[
            cmds.optionMenuGrp(self.quality, query=True, select=True) - 1][0]
        self._apply(params)

    def _on_create(self, *_):
        self._use(create_coin(**self.params))

    def _on_reset(self, *_):
        self._apply(dict(DEFAULTS))

    def _apply(self, params):
        coin = self._coin()
        if coin and not update_coin(coin, params):
            cmds.warning("This coin was edited by hand, so it was not changed. "
                         "Press 'Create new coin' to make a fresh one.")
            params = read_params(coin) or params
        self.params = params
        self._refresh()

    @staticmethod
    def _set_points(coin, params):
        fn = _mesh_fn(_shape(coin))
        data = build_coin_data(params)
        fn.setPoints([om.MPoint(*p) for p in data["points"]])
        fn.updateSurface()
        cmds.refresh(currentView=True)


def show():
    """Open the window. Creates the first coin if the scene has none."""
    global _coin_window
    _coin_window = CoinWindow()
    _coin_window.show()
    return _coin_window


if __name__ == "__main__":
    show()
