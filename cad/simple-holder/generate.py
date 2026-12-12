"""Standalone two-print dry experiment. Units are mm. No device or profile access."""
import hashlib
import json
import math
from pathlib import Path
import sys

import numpy as np
import trimesh as tm
from shapely.geometry import LineString

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from electrobot.electrode_holder import box, cylinder
from electrobot.fixed_contact_cad import annulus, insert, interface, subtract
from electrobot.mesh_utils import connected_solids
from electrobot.rectangular_rack import deck, interfaces
from electrobot.robot_cell_cap import at, stack_interfaces, upper_deck, validate as validate_cap


def revolve(points):
    return tm.creation.revolve(np.asarray(points), sections=128)


def holder(c, d):
    """Top down on the printer. The back of the washer has space for a joint."""
    h, step = c['holder_height'], c['holder_lower_height']
    pilot, flange, grip = [c[k]/2 for k in ('holder_lower_diameter',
                                           'holder_flange_diameter', 'holder_grip_diameter')]
    end = step + c['holder_flange_height']
    start = end - (flange - grip)
    if start <= step or d['screw_z']-2 < end or d['screw_z']+2 > h:
        raise ValueError('Check flange bevel and set screw height')
    shell = revolve([[0, 0], [pilot-.5, 0], [pilot, .5], [pilot, step],
                     [flange, step], [flange, start], [grip, end], [grip, h], [0, h]])
    return subtract(shell, [
        cylinder(d['bore'], h+2, h/2),
        cylinder(c['wire_hole'], h+2, h/2, y=c['holder_wire_y']),
        cylinder(3, 1.7, .65, y=c['holder_wire_y']),
        cylinder(d['screw_pilot'], grip+1, d['screw_z'], axis='y', y=(grip+1)/2)
    ])


def wire_path(d):
    # Local XY before rotation. U in a single plane, the long right arm continues out.
    r, y = d['rail_radius'], d['bend_start']
    arc = [(r*math.cos(a), y+r*math.sin(a)) for a in np.linspace(math.pi, 0, 97)]
    return [(-r, d['short_end']), *arc, (r, -d['tail_length_from_axis'])]


def rotate(mesh, a):
    return mesh.apply_transform(tm.transformations.rotation_matrix(a, [0, 0, 1]))


def cup(c, d, angle):
    floor, h = c['insert_floor'], c['insert_height']
    rb, rf, rg = [c[k]/2 for k in ('insert_od', 'insert_flange_od', 'insert_id')]
    throat, bevel = c['insert_through_hole']/2, d['entry_bevel']
    lip = h-c['insert_flange_height']
    shell = revolve([[throat, 0], [rb, 0], [rb, lip], [rf, lip], [rf, h],
                     [rg+bevel, h], [rg, h-bevel], [rg, floor], [throat, floor], [throat, 0]])
    height = h+1-floor+d['groove_depth']
    line = LineString(wire_path(d)).buffer(d['groove_width']/2)
    slot = tm.creation.extrude_polygon(line, height)
    slot.apply_translation([0, 0, floor-d['groove_depth']])
    # Widen only beyond the pilot for the insulated exit. Support both contact runs.
    y0, y1 = d['tail_relief_start'], d['tail_length_from_axis']
    tail = box([d['tail_slot_width'], y1-y0, height+d['tail_relief_depth']],
               [d['rail_radius'], -(y0+y1)/2, h+1-(height+d['tail_relief_depth'])/2])
    return subtract(shell, [rotate(slot, angle), rotate(tail, angle)])


def require(ok, message):
    if not ok:
        raise ValueError(message)


def check_solid(mesh, count, bed):
    require(mesh.is_volume and mesh.is_watertight and connected_solids(mesh) == count,
            'Invalid solid count, winding or closure')
    require(np.all(mesh.extents <= bed) and abs(mesh.bounds[0, 2]) < 1e-4, 'Print bounds')


def clear(a, b):
    overlap = tm.boolean.intersection([a, b], engine='manifold')
    if not overlap.is_empty:
        # Coplanar contacts can return a zero-volume sheet. Avoid a mass-centre
        # calculation (division by zero) by using the signed tetrahedron sum.
        x, y, z = overlap.triangles.transpose(1, 0, 2)
        volume = np.einsum('ij,ij->', x, np.cross(y, z))/6
        require(abs(volume) < 1e-4, 'Interference')


def run(folder=HERE):
    cad = HERE.parent

    def load(name):
        return json.loads((cad/name/'dimensions.json').read_text(encoding='utf-8'))

    c, cap, rack, d = [load(n) for n in ('fixed-contact-prototype', 'robot-cell-cap',
                                         'rectangular-rack', 'simple-holder')]
    c['insert_flange_od'] = cap['compact_insert_flange_diameter']
    validate_cap(cap, c)
    fit = interfaces(rack, c)
    ref = stack_interfaces(cap, c)
    rad, groove, wire = d['rail_radius'], d['groove_width'], d['wire_diameter']
    throat = c['insert_through_hole']/2
    require(all(math.isfinite(x) for x in d.values() if isinstance(x, (int, float))), 'Non-finite dimension')
    require(0 < rad < c['insert_id']/2 and 0 < d['tail_relief_start'] and
            groove < d['tail_slot_width'] < 2*rad, 'Wire exit')
    require(0 < wire < groove and 0 < d['groove_depth'] < wire, 'Wire seating')
    require(d['tail_relief_start'] < d['tail_length_from_axis'] and
            d['short_end'] < 0 < d['bend_start'] and d['bend_start']+rad+groove/2 < c['insert_od']/2,
            'U layout')
    require(rad-groove/2-throat >= .7, 'Groove too close to rod passage')
    require(d['tail_relief_start']**2+(rad-d['tail_slot_width']/2)**2 >
            (c['insert_id']/2)**2, 'Exit under pilot')
    require(0 < d['tail_relief_depth'] < c['insert_floor']-d['groove_depth']-1,
            'Exit slot floor')
    require(c['electrode_diameter'] < d['bore'] and d['bore']/2+1.5+.6 < abs(c['holder_wire_y'])
            and abs(c['holder_wire_y'])+1.5 < c['holder_lower_diameter']/2-.5, 'Wire relief')
    # The long leg crosses the existing -Y cable opening at the wall mid-radius.
    r0, r1 = cap['we_socket_diameter']/2, cap['we_pedestal_diameter']/2
    require(d['tail_length_from_axis'] > r1+2 and
            math.hypot(rad, d['short_end'])+groove/2 < c['insert_od']/2, 'Wire ends')
    angle = -math.asin(rad/((r0+r1)/2))
    clearance = cap['we_cable_slot_width']/2 - max(abs(rad+r*math.sin(angle))
                for r in (r0, r1))/math.cos(angle) - d['tail_slot_width']/2/math.cos(angle)
    require(clearance > .2, 'Cable slot margin')
    z = c['insert_floor'] - d['groove_depth'] + wire
    require(abs(z-interface(c)['bar_contact_z_mm']) < 1e-6, 'Preserve the contact plane')
    hj = z+c['washer_thickness']
    play = (c['insert_id']-c['holder_lower_diameter'])/2
    margin = min(rad-c['washer_id']/2, c['washer_od']/2-rad) - play - (groove-wire)/2
    require(play > 0 and margin > .5 and min(-d['short_end'],d['bend_start']) > play,
            'Insufficient lateral contact margin')
    require(c['insert_height'] > hj and hj+c['holder_lower_height']-c['insert_height'] > .8,
            'Wrong stop height')
    require(abs(c['holder_wire_y'])-d['bore']/2 > c['wire_hole']/2+.6, 'Wire wall too thin')
    require(c['insert_od'] < 2*r0 < c['insert_flange_od'] <= 2*r1, 'Socket fit')
    body, contact = holder(c, d), cup(c, d, angle)
    ring = annulus(c['washer_od'], c['washer_id'], c['washer_thickness'], -c['washer_thickness'])
    combined = tm.util.concatenate([body, ring])
    # Check nominal placement against v1 deck, and the actual saddle used by the rack.
    xx, yy = cap['we_xy']
    cup_z = ref['insert_origin_z_mm']
    top = upper_deck(cap)
    clear(top, at(contact, [xx, yy, cup_z]))
    clear(contact, cylinder(c['electrode_diameter'], 60, 0))
    for lift in [0, .5, 4, 8, 11]:
        clear(contact, at(combined, [0, 0, hj+lift]))
    seat = deck(rack, coupon=True)
    sx, sy = fit['seats_xy_mm'][0]
    local_z = rack['deck_thickness']-c['holder_lower_height']
    clear(seat, at(combined, [sx, sy, local_z]))
    require(fit['lifted_ring_gap_mm'] >= 2 and fit['radial_play_mm'] > 0, 'Rack interface')
    test_rod = cylinder(c['electrode_diameter'], 45, 0)
    for dy in [0, -sy/2, -sy, -40]:
        clear(seat, at(test_rod, [sx, sy+dy, 0]))
    # Compare against the original compact insert. Retain the old contact level.
    clear(insert(c), at(combined, [0, 0, hj]))
    clear(body, cylinder(c['wire_max_od'], 30, 12, y=c['holder_wire_y']))
    # A flat screw against a circular body offsets it by the radial clearance.
    offset = (d['bore']-c['electrode_diameter'])/2
    require(0 < offset <= .2 and c['wire_max_od'] < c['wire_hole'], 'Bore or sleeve wire')
    require(0 < d['screw_pilot'] < 4 and d['screw_z']+2 < c['holder_height'], 'Tap pilot')
    require(c['electrode_diameter']/2 + 6 < c['holder_grip_diameter']/2, 'Screw protrusion')
    require(0 < d['entry_bevel'] < c['insert_height']-hj and
            c['insert_id']/2 + d['entry_bevel'] < c['insert_od']/2, 'Guide bevel')
    for dx, dy in [(0, 1), (1, 0), (0, -1), (-1, 0)]:
        clear(contact, cylinder(c['electrode_diameter'], 50, 0,
                                x=dx*(play+offset), y=dy*(play+offset)))
    # Straight contact lengths are supported. The bend lies beyond the washer.
    require(math.hypot(rad, d['bend_start']) > c['washer_od']/2 + play + groove/2,
            'Bend must lie beyond the landing face')
    for side in (-1, 1):
        wire_run = cylinder(wire, 2*d['bend_start'], z-wire/2, axis='y', x=side*rad)
        clear(contact, rotate(wire_run, angle))
    # The long arm passes through the -Y opening, continuing straight out of the cup.
    length = d['tail_length_from_axis']
    tail = cylinder(wire, length, z-wire/2, axis='y', x=rad, y=-length/2)
    clear(top, at(rotate(tail, angle), [xx, yy, cup_z]))
    bottom = ref['glass_gasket_land_z_mm']
    flange = cup_z+hj+c['holder_lower_height']
    drop = fit['estimated_drop_mm']
    checks = dict(rail_top_above_floor=wire-d['groove_depth'], guide_radial_play=play,
                  radial_track_margin_with_groove_play=margin, cable_slot_side_margin=clearance,
                  bore_offset_when_clamped=offset, tip_radial_play_at_entry=throat-c['electrode_diameter']/2,
                  guide_entry_radial_play=play+d['entry_bevel'],
                  flange_rim_gap=hj+c['holder_lower_height']-c['insert_height'],
                  washer_to_rack_after_lift=fit['lifted_ring_gap_mm'],
                  rack_radial_play=fit['radial_play_mm'], holder_flange_z=flange,
                  flange_above_gasket=flange-bottom, estimated_drop=drop,
                  estimated_tip_below_gasket=drop-(flange-bottom),
                  estimated_tip_below_plug=drop-(flange-ref['cell_thread_tip_z_mm']))
    print_body = body.copy()
    print_body.apply_transform([[1, 0, 0, 0], [0, -1, 0, 0], [0, 0, -1, c['holder_height']], [0, 0, 0, 1]])
    plate = tm.util.concatenate([at(print_body, [16, 20, 0]), at(contact, [54, 20, 0])])
    require(c['holder_flange_diameter']/2 < 16 and c['insert_flange_od']/2 < 20 and
            (c['holder_flange_diameter']+c['insert_flange_od'])/2 < 38, 'Plate layout')
    designs = {'sleeve': (print_body, 1), 'cup': (contact, 1), 'pair': (plate, 2)}
    folder.mkdir(exist_ok=True, parents=True)
    files = {}
    for name, (mesh, count) in designs.items():
        path = folder/(name+'.stl')
        mesh.export(path)
        disk = tm.load(path)
        check_solid(disk, count, rack['printer_xyz'])
        files[path.name] = dict(solids=count, size_mm=disk.extents.round(3).tolist(),
                                sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    record = dict(design='single-wire-dry-trial', units='mm', files=files,
                  inputs=dict(trial=d, carrier=c, cap=cap, rack=rack),
                  checks_mm={k:round(v, 4) for k, v in checks.items()},
                  plate_centres_xy=dict(sleeve=[16,20], cup=[54,20]),
                  assembly='Cap base/deck interface Z=0. Translate cup. Rotate printed sleeve 180 deg around X before translating.',
                  translations=dict(cup=[xx,yy,round(cup_z,4)], sleeve=[xx,yy,round(cup_z+hj+c['holder_height'],4)]),
                  quantity='One sleeve per electrode, one cup per station. Pair contains one each.',
                  wire_path_xy_before_rotation_mm=wire_path(d)[0:2]+wire_path(d)[-2:],
                  wire_bend='Upper semicircle, 180 degrees from left to right. Extend long tail as needed.',
                  rotate_wire_about_z_degrees=round(math.degrees(angle),5),
                  wire_axis_z=round(z-wire/2,4), notes='Dry geometry only. Ring, wire, socket, retention screw and electrode are separate.')
    record['geometry_id'] = hashlib.sha256(json.dumps(record, sort_keys=True).encode()).hexdigest()[:16]
    (folder/'manifest.json').write_text(json.dumps(record, indent=2)+'\n', encoding='utf-8')
    return record


if __name__ == '__main__':
    print(run()['checks_mm'])
