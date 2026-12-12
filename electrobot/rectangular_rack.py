"""Eight-place dry rack for the fixed-contact carrier. All CAD coordinates are mm."""
import hashlib
import json
import math
from pathlib import Path

import numpy as np
import trimesh as tm
from shapely.geometry import Polygon, box as rectangle
from shapely.ops import unary_union

from .config import Settings
from .electrode_holder import cylinder
from .fixed_contact_cad import subtract
from .mesh_utils import connected_solids


def layout(d):
    """Reuse the application's order in a local fixture frame. Ignore tool Z."""
    settings = Settings(rack_layout='rectangular', first_electrode=1, electrodes=8,
                        rack_columns=4, rack_pitch=d['pitch'],
                        rack_x=d['end_margin'], rack_y=d['side_margin'])
    xy = [(x, y) for x, y, _ in settings.rack_export_positions()]
    length = max(x for x, y in xy) + d['end_margin']
    width = max(y for x, y in xy) + d['side_margin']
    return length, width, xy


def interfaces(d, holder):
    length, width, xy = layout(d)
    top = holder['holder_height'] - holder['holder_lower_height']
    drop = d['electrode_total'] + d['extra_tip_projection'] - d['exposed_terminal_estimate'] - top
    heights = []
    for h in d['frame_heights']:
        seat = h + d['deck_thickness']
        heights.append(dict(frame_mm=h, seat_z_mm=seat, max_drop_mm=seat-d['tip_gap_target'],
                            estimated_tip_gap_mm=seat-drop))
    return dict(deck_xyz_mm=[length, width, d['deck_thickness']], seats_xy_mm=xy,
                holder_above_seat_mm=top, estimated_drop_mm=drop, variants=heights,
                radial_play_mm=round((d['seat_diameter']-holder['holder_lower_diameter'])/2, 3),
                flange_bearing_width_mm=round((holder['holder_flange_diameter']-d['seat_diameter'])/2-d['lead_in'], 3),
                slot_side_gap_mm=(d['slot_width']-holder['electrode_diameter'])/2,
                lifted_ring_gap_mm=d['trial_lift']-holder['holder_lower_height']-holder['washer_thickness'])


def validate(d, holder):
    for field, value in d.items():
        if field == 'provenance':
            continue
        for n in value if isinstance(value, list) else [value]:
            if not math.isfinite(n) or n < 0 or (n == 0 and field not in ('extra_tip_projection', 'exposed_terminal_estimate')):
                raise ValueError(f'Invalid {field}')
    if len(d['printer_xyz']) != 3 or not d['frame_heights'] or len(set(d['frame_heights'])) != len(d['frame_heights']):
        raise ValueError('Specify printer XYZ and distinct frame heights')
    fit = interfaces(d, holder)
    if fit['estimated_drop_mm'] <= holder['holder_lower_height'] or any(
            row['estimated_tip_gap_mm'] < d['tip_gap_target'] for row in fit['variants']):
        raise ValueError('Check electrode length and remove or increase frames with insufficient tip clearance')
    if not .25 <= fit['radial_play_mm'] <= 1 or fit['flange_bearing_width_mm'] < 1.8:
        raise ValueError('Check seat clearance and remaining flange support')
    if fit['slot_side_gap_mm'] < 1 or d['slot_width'] > holder['holder_lower_diameter']-4:
        raise ValueError('Slot must pass the rod and retain the collar')
    if d['trial_lift'] < holder['holder_lower_height']+holder['washer_thickness']+2:
        raise ValueError('Lift must clear the underside washer')
    if not (5 <= d['deck_thickness'] <= 7 and .5 <= d['lead_in'] <= 1.4
            and 11 <= d['frame_thickness'] <= 14 and 11 <= d['bolt_inset'] <= 13):
        raise ValueError('Outside the M3 joint design range')
    if (d['pitch'] < 40 or d['end_margin'] < d['frame_thickness']+15 or d['side_margin'] < 22
            or min(d['frame_heights']) < 50 or holder['holder_flange_diameter'] > 26):
        raise ValueError('Insufficient clearance around seats, cutouts or frame')


def extrude(poly, height, z=0):
    mesh = tm.creation.extrude_polygon(poly, height, engine='earcut')
    return mesh.apply_translation([0, 0, z])


def rounded(x, y, w, h, r):
    return rectangle(x+r, y+r, x+w-r, y+h-r).buffer(r, quad_segs=8)


def seat_tools(d, x, y, direction):
    """A continuous revolved tool avoids a seam between the guide and the lead-in."""
    t, r, bevel = d['deck_thickness'], d['seat_diameter']/2, d['lead_in']
    profile = [[0, -1], [r, -1], [r, t-bevel], [r+bevel+1, t+1], [0, t+1]]
    guide = tm.creation.revolve(profile, sections=128).apply_translation([x, y, 0])
    a, reach = d['slot_width']/2, d['side_margin']
    throat = [(-a, 0), (a, 0), (a, reach-2), (a+3, reach+1), (-a-3, reach+1), (-a, reach-2)]
    escape = Polygon([(x+u, y+direction*v) for u, v in throat])
    return [guide, extrude(escape, t+2, -1)]


def digit(n, x, y, top):
    """Recessed seven-segment labels, readable with slot 1 at the near left."""
    bars = ['bc', 'abdeg', 'abcdg', 'bcfg', 'acdfg', 'acdefg', 'abc', 'abcdefg']
    strokes = {key: rectangle(-1.6, v-.4, 1.6, v+.4) for key, v in zip('agd', [2, 0, -2])}
    for key, u, v in [('b', 1.2, 1), ('c', 1.2, -1), ('e', -1.2, -1), ('f', -1.2, 1)]:
        strokes[key] = rectangle(u-.4, v-1.4, u+.4, v+1.4)
    poly = unary_union([strokes[k] for k in bars[n-1]]).simplify(.001)
    return extrude(poly, 1, top-.6).apply_translation([x, y, 0])


def deck(d, coupon=False):
    length, width, xy = layout(d)
    t = d['deck_thickness']
    if coupon:
        length, width, xy = d['end_margin']+17, d['side_margin']+17, xy[:1]
    tools = []
    for i, (x, y) in enumerate(xy, 1):
        side = -1 if y < width/2 or coupon else 1
        tools.extend(seat_tools(d, x, y, side))
        if not coupon:
            tools.append(digit(i, x, width/2 + side*3.5, t))
    if not coupon:
        for x in sorted({x for x, y in xy})[:-1]:
            tools.append(extrude(rounded(x+d['pitch']/2-11, width/2-11, 22, 22, 6), t+2, -1))
    u, v = d['frame_thickness']/2, d['bolt_inset']
    for x in ([u] if coupon else [u, length-u]):
        for y in ([v] if coupon else [v, width-v]):
            tools.append(cylinder(3.6, t+2, t/2, x=x, y=y))
    return subtract(extrude(rounded(0, 0, length, width, 3), t), tools)


def cross_hole(x, y0, y1, z, diameter):
    """Horizontal bore along print Y, with a self-supporting 45 degree roof."""
    radius = diameter/2
    arc = np.linspace(math.radians(135), math.radians(405), 61)
    points = [(x+radius*math.cos(a), z+radius*math.sin(a)) for a in arc]
    points.append((x, z+radius*math.sqrt(2)))
    mesh = extrude(Polygon(points), y1-y0)
    return mesh.apply_transform([[1, 0, 0, 0], [0, 0, -1, y1],
                                 [0, 1, 0, 0], [0, 0, 0, 1]])


def frame(d, h, coupon=False):
    """Printed flat, outside up. Print X spans rack depth, print Y becomes height."""
    _, width, xy = layout(d)
    thick, v = d['frame_thickness'], d['bolt_inset']
    if coupon:
        width = v*2
    blank = extrude(rectangle(0, 0, width, h), thick)
    tools = []
    if not coupon:
        # Keep a broad sill and diagonal shoulders, with a driver/nut access window.
        window = [(9, 15), (16, 8), (width-16, 8), (width-9, 15),
                  (width-9, h-24), (width-25, h-8), (25, h-8), (9, h-24)]
        tools.append(extrude(Polygon(window), thick+2, -1))
        for x in sorted({y for _, y in xy}):
            tools.append(cross_hole(x, -1, 9, thick/2, 4.6))
    for x in ([v] if coupon else [v, width-v]):
        tools.append(cross_hole(x, h-12, h+1, thick/2, 3.6))
        # M3 hex nut slides in edge-on. Its far corner stops at the back wall.
        tools.append(extrude(rectangle(x-2.95, h-7, x+2.95, h-4), thick/2+4.4, thick/2-3.4))
    return subtract(blank, tools)


def mounting(d, h):
    """Rigid transforms, individual print coordinates to assembled coordinates."""
    length, width, _ = layout(d)
    f = d['frame_thickness']
    return {
        'deck': [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, h], [0, 0, 0, 1]],
        'left': [[0, 0, -1, f], [-1, 0, 0, width], [0, 1, 0, 0], [0, 0, 0, 1]],
        'right': [[0, 0, 1, length-f], [1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 1]],
    }


def parts(d, holder):
    validate(d, holder)
    solids = {'deck': deck(d), 'test_seat': deck(d, True), 'test_joint': frame(d, 16, True)}
    solids.update({f'frame_{h:g}': frame(d, h) for h in d['frame_heights']})
    return solids


def geometry_id(mesh):
    """Fingerprint vertex coordinates independent of STL facet enumeration."""
    triangles = mesh.triangles.round(4)
    canonical = sorted(sorted(map(tuple, face)) for face in triangles)
    values = np.asarray(canonical, dtype='<f8')
    values[values == 0] = 0  # normalise negative zero
    return hashlib.sha256(values.tobytes()).hexdigest()[:16]


def export(d, holder, folder):
    solids = parts(d, holder)
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    length, width, xy = layout(d)
    gap = 8
    fit = interfaces(d, holder)
    plates = {'test_print': [('test_seat', 0, 0), ('test_joint', solids['test_seat'].extents[0]+gap, 0)]}
    for variant in fit['variants']:
        h = variant['frame_mm']
        name = f'frame_{h:g}'
        plate = f'rack_{h:g}_print'
        plates[plate] = [('deck', 0, 0), (name, 0, width+gap), (name, width+gap, width+gap)]
        variant.update(plate=plate+'.stl', quantity={'deck.stl': 1, name+'.stl': 2},
                       print_to_assembly=mounting(d, h))
    for name, items in plates.items():
        solids[name] = tm.util.concatenate([solids[key].copy().apply_translation([x, y, 0])
                                            for key, x, y in items])
    files = {}
    for key, mesh in solids.items():
        count = len(plates[key]) if key in plates else 1
        if not mesh.is_volume or not mesh.is_watertight or connected_solids(mesh) != count:
            raise ValueError(f'Invalid mesh for {key}')
        if np.any(mesh.extents > d['printer_xyz']) or not np.allclose(mesh.bounds[0], 0):
            raise ValueError(f'{key} does not fit configured printer or is off bed')
        data = mesh.export(file_type='stl')
        path = folder / (key+'.stl')
        path.write_bytes(data)
        saved = tm.load_mesh(path)
        if not (saved.is_volume and saved.is_watertight and connected_solids(saved) == count
                and np.allclose(saved.bounds, mesh.bounds, atol=1e-5)
                and np.isclose(saved.volume, mesh.volume)):
            raise ValueError(f'STL verification failed for {key}')
        files[path.name] = dict(geometry_id=geometry_id(saved), components=count,
                                size_mm=saved.extents.tolist(), solid_volume_mm3=round(saved.volume, 2))
        if key in plates:
            files[path.name]['instances'] = [
                dict(file=part+'.stl', translation_mm=[float(x), float(y), 0]) for part, x, y in plates[key]]
    identity = json.dumps([d, holder, fit, files], sort_keys=True).encode()
    manifest = dict(geometry_id=hashlib.sha256(identity).hexdigest()[:16], units='mm',
                    origin='Near left corner of rack footprint at bench level. +X along slots 1 to 4, +Y toward row 2.',
                    transform='Column vector, individual STL to rack. Remove plate translations first. Both nut slots face out.',
                    source='electrobot/rectangular_rack.py', carrier='cad/fixed-contact-prototype/dimensions.json',
                    conditions='Choose ONE height. Nominal fit only. No robot coordinates or side-extraction commands.',
                    interfaces=fit, files=files,
                    frame_bolts_xy_mm=[[x, y] for x in (d['frame_thickness']/2, length-d['frame_thickness']/2)
                                       for y in (d['bolt_inset'], width-d['bolt_inset'])],
                    base_mounts_xy_mm=[[x, y] for x in (d['frame_thickness']/2, length-d['frame_thickness']/2)
                                       for y in sorted({p[1] for p in xy})])
    (folder/'manifest.json').write_text(json.dumps(manifest, indent=2)+'\n', encoding='utf-8')
    return manifest
