"""Orthographic views made from the exported STL files and the mating carrier CAD."""
import importlib.util
import math

import trimesh as tm

from electrobot.electrode_holder import cylinder
from electrobot.fixed_contact_cad import annulus, holder_halves


def preview(folder, d, holder, manifest):
    spec = importlib.util.spec_from_file_location('contact_preview', folder.parent/'fixed-contact-prototype/preview.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    fit = manifest['interfaces']
    variant = fit['variants'][0]
    h, seat = variant['frame_mm'], variant['seat_z_mm']
    colors = {'deck': '#80b4ce', 'left': '#507e9c', 'right': '#507e9c'}
    rack = []
    plate = []
    for key, matrix in variant['print_to_assembly'].items():
        mesh = tm.load_mesh(folder/('deck.stl' if key == 'deck' else f'frame_{h:g}.stl'))
        rack.append((mesh.apply_transform(matrix), colors[key]))
    for instance in manifest['files'][variant['plate']]['instances']:
        mesh = tm.load_mesh(folder/instance['file'])
        plate.append((mesh.apply_translation(instance['translation_mm']),
                      colors['deck' if instance['file'] == 'deck.stl' else 'left']))
    bolts = []
    for x, y in manifest['frame_bolts_xy_mm']:
        bolts.extend([(cylinder(3, 16, seat-7.5, x=x, y=y), '#5a6a7a'),
                      (cylinder(5.5, 3, seat+2, x=x, y=y), '#374459'),
                      (cylinder(7, .5, seat+.25, x=x, y=y), '#b0bfc7')])
        nut = tm.creation.cylinder(radius=5.5/math.sqrt(3), height=2.4, sections=6)
        bolts.append((nut.apply_translation([x, y, h-5.2]), '#dfb67e'))

    def loaded(i, lift=0, slide=0):
        x, y = fit['seats_xy_mm'][i-1]
        y += slide
        origin = seat-holder['holder_lower_height']+lift
        top = origin+holder['holder_height']
        pin = d['exposed_terminal_estimate']
        body = d['electrode_total']+d['extra_tip_projection']-pin
        pieces = [(m.apply_translation([x, y, origin]), '#5ec4ae') for m in holder_halves(holder)]
        ring = annulus(holder['washer_od'], holder['washer_id'], holder['washer_thickness'], origin-holder['washer_thickness'])
        pieces += [(ring.apply_translation([x, y, 0]), '#de9054'),
                   (cylinder(holder['electrode_diameter'], body, top-body/2, x=x, y=y), '#425365')]
        if pin:
            pieces.append((cylinder(2.5, pin, top+pin/2, x=x, y=y), '#c78949'))
        return pieces

    stored = rack+bolts+loaded(1)+loaded(5)+loaded(6)+loaded(8)
    raised = rack+bolts+loaded(2, d['trial_lift'], -d['side_margin']-7)+loaded(3)
    coupon = tm.load_mesh(folder/'test_print.stl')
    module.render_panels([
        ('Assembled rack with four example holders', stored, [.63, -1, .51],
         f'{h:g} mm frames shown. Each flange sits on the deck at {seat:g} mm.'),
        ('Three parts on one print plate', plate, [0, -.12, 1],
         'Print flat with the numbers and the two pairs of nut pockets facing up.'),
        ('Manual check of the side exit', raised, [.49, -1, .4],
         f'Lift {d["trial_lift"]:g} mm and slide straight out. The robot needs a separate exit path.'),
        ('Optional test print for the seat and joint', [(coupon, colors['deck'])], [.45, -.8, .8],
         'Use one M3 × 16 screw, a flat washer and an M3 hex nut to test the joint.')
    ], folder/'assembly-preview.png', 'Eight-position electrode rack',
       'Blue parts are printed. Green holders, rods and fasteners show the fit. Terminal dimensions are estimates.')
