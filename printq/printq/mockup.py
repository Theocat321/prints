"""3D mockup of a plate as GLB (coloured meshes on the bed), cached next to the plan."""
from pathlib import Path
from types import SimpleNamespace

import trimesh
from shapely import wkt

from . import config, slicer, store


def _rgba(hex_colour: str):
    h = hex_colour.lstrip("#")
    return [int(h[i:i + 2], 16) for i in (0, 2, 4)] + [255]


def _paint(mesh, hex_colour):
    """Solid material colour (glTF baseColorFactor) - survives GLB export, unlike face colours."""
    from trimesh.visual.material import PBRMaterial
    from trimesh.visual.texture import TextureVisuals

    mesh.visual = TextureVisuals(material=PBRMaterial(baseColorFactor=_rgba(hex_colour), roughnessFactor=0.6,
                                                      metallicFactor=0.0))
    return mesh


def _extrude(geom, height):
    polys = geom.geoms if geom.geom_type == "MultiPolygon" else [geom]
    return [trimesh.creation.extrude_polygon(p, max(height, 0.4)) for p in polys if p.area > 0]


def plate_glb(plan, plate, colours: dict, palette: list) -> bytes:
    cache = config.home() / "plans" / plan.created / f"plate-{plate.n}.glb"
    if cache.exists():
        return cache.read_bytes()
    scene = trimesh.Scene()
    if plate.presliced:
        heights = slicer.object_heights(plate.gcode) if plate.gcode and Path(plate.gcode).exists() else {}
        for i, pl in enumerate(plate.placements):
            for k, mesh in enumerate(_extrude(wkt.loads(pl["outline"]), heights.get(pl.get("label"), 10.0))):
                _paint(mesh, palette[i % len(palette)])
                scene.add_geometry(mesh, node_name=f"{pl.get('label', 'obj')}-{i}-{k}")
    else:
        for pl in plate.placements:
            jid = pl["key"].split("#")[0]
            mesh = slicer.placed_mesh(SimpleNamespace(rot=pl["rot"], dx=pl["dx"], dy=pl["dy"]), store.get_job(jid).stl)
            _paint(mesh, colours.get(jid, palette[0]))
            scene.add_geometry(mesh, node_name=pl["key"])
    data = scene.export(file_type="glb")
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_bytes(data)
    return data
