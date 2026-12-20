#!/usr/bin/env python3
"""Build five friendly stylized Haredi runner characters as a standalone GLB."""
from collections import defaultdict
from pathlib import Path
import sys
import trimesh
import numpy as np

SKIN = (218, 164, 128, 255)
BLACK = (25, 27, 34, 255)
DARK = (34, 36, 43, 255)
WHITE = (242, 240, 231, 255)
BROWN = (65, 45, 34, 255)
GOLD = (211, 164, 75, 255)
BLUE = (48, 86, 126, 255)
GREY = (185, 184, 176, 255)

def paint(mesh, color):
    mesh.visual.face_colors = color
    return mesh

def box(name, extents, pos, color):
    m = trimesh.creation.box(extents=extents)
    m.apply_translation(pos)
    return name, paint(m, color)

def sphere(name, scale, pos, color):
    m = trimesh.creation.icosphere(subdivisions=2, radius=1)
    m.apply_scale(scale)
    m.apply_translation(pos)
    return name, paint(m, color)

def cylinder_y(name, radius, height, pos, color, sections=16):
    m = trimesh.creation.cylinder(radius=radius, height=height, sections=sections)
    rot = trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0])
    m.apply_transform(rot)
    m.apply_translation(pos)
    return name, paint(m, color)

def character(index, x, title, kind, scale=1.0):
    pieces = []
    def add(part):
        name, mesh = part
        mesh.apply_scale(scale)
        mesh.apply_translation([x, 0, 0])
        pieces.append((name, mesh))

    coat = [BLACK, DARK, BLUE, BLACK, (48, 48, 54, 255)][index]
    beard_color = [None, BROWN, None, BROWN, GREY][index]
    hat_color = [BLACK, BLACK, BLUE, BROWN, BLACK][index]

    # Legs and shoes.
    for side in (-1, 1):
        add(box(f"{title}_leg_{side}", (.22, .67, .25), (side*.17, .43, 0), DARK))
        add(box(f"{title}_shoe_{side}", (.30, .15, .43), (side*.17, .10, .09), BLACK))

    # Long jacket / coat, white shirt and tie.
    add(box(f"{title}_coat", (.78, 1.12, .43), (0, 1.04, 0), coat))
    add(box(f"{title}_shirt", (.25, .78, .045), (0, 1.12, .245), WHITE))
    add(box(f"{title}_tie", (.075, .45, .04), (0, 1.10, .278), (104, 33, 36, 255)))
    add(box(f"{title}_collar_l", (.14, .13, .07), (-.09, 1.60, .25), WHITE))
    add(box(f"{title}_collar_r", (.14, .13, .07), (.09, 1.60, .25), WHITE))

    # Arms and hands.
    for side in (-1, 1):
        add(box(f"{title}_arm_{side}", (.22, .66, .26), (side*.49, 1.24, .005), coat))
        add(sphere(f"{title}_hand_{side}", (.12, .13, .12), (side*.49, .84, .04), SKIN))

    # Head, ears, face, eyes and smile.
    add(sphere(f"{title}_head", (.33, .39, .31), (0, 1.96, .03), SKIN))
    for side in (-1, 1):
        add(sphere(f"{title}_ear_{side}", (.075, .11, .07), (side*.32, 1.96, .03), SKIN))
        add(sphere(f"{title}_eye_{side}", (.035, .045, .025), (side*.12, 2.00, .317), BLACK))
    add(sphere(f"{title}_nose", (.045, .065, .045), (0, 1.91, .345), SKIN))
    add(box(f"{title}_smile", (.13, .018, .02), (0, 1.82, .33), (117, 61, 50, 255)))

    # Payot on the sides.
    if index != 4:
        for side in (-1, 1):
            add(cylinder_y(f"{title}_payot_{side}", .035, .36, (side*.30, 1.78, .04), BROWN, 10))

    # Beard for selected characters.
    if beard_color:
        add(sphere(f"{title}_beard", (.23, .27 if index == 4 else .22, .18), (0, 1.66, .22), beard_color))
        if index == 4:
            add(sphere(f"{title}_mustache", (.19, .07, .11), (0, 1.83, .32), GREY))

    # Different headwear.
    if kind == "kippah":
        add(sphere(f"{title}_kippah", (.23, .09, .23), (0, 2.31, .02), BLUE))
    elif kind == "shtreimel":
        add(cylinder_y(f"{title}_shtreimel_base", .40, .16, (0, 2.34, .02), BROWN, 20))
        add(cylinder_y(f"{title}_shtreimel_top", .34, .32, (0, 2.55, .02), (41, 31, 25, 255), 20))
        for i in range(12):
            a = i * 2*np.pi/12
            add(sphere(f"{title}_fur_{i}", (.09, .09, .09), (.31*np.cos(a), 2.53, .02+.31*np.sin(a)), (80, 59, 44, 255)))
    else:
        add(cylinder_y(f"{title}_hat_brim", .46, .075, (0, 2.32, .02), BLACK, 24))
        add(cylinder_y(f"{title}_hat_crown", .31, .32, (0, 2.50, .02), hat_color, 20))

    # A small warm-colored pin on the jacket.
    add(box(f"{title}_badge", (.10, .12, .025), (.22, 1.43, .226), GOLD))

    return pieces

def main():
    output = Path(sys.argv[1] if len(sys.argv) > 1 else "characters.glb")
    output.parent.mkdir(parents=True, exist_ok=True)
    people = [
        (0, "בחור ישיבה", "fedora", 1.0),
        (1, "אברך", "fedora", 1.02),
        (2, "ילד", "kippah", .88),
        (3, "חסיד", "shtreimel", 1.03),
        (4, "מבוגר", "fedora", 1.04),
    ]
    grouped = defaultdict(list)
    for i, (idx, title, kind, size) in enumerate(people):
        x = (i - 2) * 1.75
        for part_name, mesh in character(idx, x, title, kind, size):
            color = tuple(int(c) for c in mesh.visual.main_color)
            grouped[(i, title, color)].append(mesh)

    scene = trimesh.Scene()
    for (i, title, color), meshes in grouped.items():
        merged = trimesh.util.concatenate(meshes)
        merged.visual.face_colors = color
        label = f"character_{i+1}_{title}_{color[0]:02x}{color[1]:02x}{color[2]:02x}"
        scene.add_geometry(merged, geom_name=label, node_name=label)

    scene.metadata["name"] = "Five Friendly Haredi Characters"
    scene.export(output, file_type="glb")
    if not output.exists() or output.stat().st_size < 10000:
        raise SystemExit("GLB export failed or produced an unexpectedly small file")
    print(f"Created {output} ({output.stat().st_size} bytes) with five separate character groups")

if __name__ == "__main__":
    main()
