"""Nominal dry-fit checks for the eight-place fixed-contact rack."""
import json
import math
from pathlib import Path
import tempfile
import unittest

import numpy as np
import trimesh as tm

from electrobot.config import Settings
from electrobot.electrode_holder import box, cylinder
from electrobot.fixed_contact_cad import annulus, holder_halves
from electrobot.mesh_utils import connected_solids
from electrobot.rectangular_rack import export, geometry_id, interfaces, mounting, parts, validate


def placed(mesh, xyz):
    return mesh.copy().apply_translation(xyz)


class RectangularRackTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cad = Path(__file__).resolve().parents[1]/'cad'
        cls.d = json.loads((cad/'rectangular-rack/dimensions.json').read_text())
        cls.c = json.loads((cad/'fixed-contact-prototype/dimensions.json').read_text())
        cls.fit = interfaces(cls.d, cls.c)
        cls.meshes = parts(cls.d, cls.c)

    def clear(self, a, b):
        overlap = tm.boolean.intersection([a, b], engine='manifold')
        self.assertLess(abs(overlap.volume), 1e-5)

    def assembled(self, h):
        transforms = mounting(self.d, h)
        for key in ('deck', 'left', 'right'):
            matrix = transforms[key]
            self.assertAlmostEqual(np.linalg.det(matrix), 1)
            name = 'deck' if key == 'deck' else f'frame_{h:g}'
            yield self.meshes[name].copy().apply_transform(matrix)

    def test_positions_dimensions_and_drop(self):
        fit = self.fit
        settings = Settings(rack_columns=4, rack_pitch=40, rack_x=28, rack_y=24, electrodes=8)
        self.assertEqual(fit['seats_xy_mm'], [settings.rack_pose(i)[:2] for i in range(1, 9)])
        self.assertEqual(fit['deck_xyz_mm'], [176, 88, 6])
        self.assertEqual(fit['estimated_drop_mm'], 76)
        self.assertEqual(fit['flange_bearing_width_mm'], 2.4)
        self.assertEqual(fit['radial_play_mm'], .6)
        self.assertEqual(fit['slot_side_gap_mm'], 2)
        self.assertEqual(fit['lifted_ring_gap_mm'], 4)
        for h in (80, 100):
            deck, left, right = self.assembled(h)
            np.testing.assert_allclose(deck.bounds, [[0, 0, h], [176, 88, h+6]])
            np.testing.assert_allclose(left.bounds, [[0, 0, 0], [12, 88, h]])
            np.testing.assert_allclose(right.bounds, [[164, 0, 0], [176, 88, h]])
            for side in (left, right):
                self.clear(deck, side)
            self.assertGreaterEqual(deck.bounds[1, 2]-fit['estimated_drop_mm'], 10)
        # A flush terminal would need the taller version for 10 mm of clearance.
        tall = dict(self.d, frame_heights=[100], exposed_terminal_estimate=0)
        validate(tall, self.c)
        self.assertEqual(interfaces(tall, self.c)['variants'][0]['estimated_tip_gap_mm'], 10)

    def test_seating_and_outward_sweep(self):
        c = self.c
        rack = tm.util.concatenate(list(self.assembled(80)))
        carrier = holder_halves(c)
        ring = annulus(c['washer_od'], c['washer_id'], c['washer_thickness'], -c['washer_thickness'])
        level = 86
        lift = self.d['trial_lift']
        drop = self.fit['estimated_drop_mm']
        diameter = c['electrode_diameter']
        for x, y in self.fit['seats_xy_mm']:
            with self.subTest(x=x, y=y):
                for piece in [*carrier, ring]:
                    self.clear(rack, placed(piece, [x, y, level-c['holder_lower_height']]))
                # A flange cannot fall through. Check actual bearing area just below the top.
                bearing = annulus(26, 18, .1, level-.1)
                area = tm.boolean.intersection([rack, placed(bearing, [x, y, 0])], engine='manifold').volume/.1
                self.assertGreater(area, 140)
                # The full lower section envelope bounds the collar and washer during lift.
                self.clear(rack, cylinder(18, 30, level, x=x, y=y))
                side = -1 if y < 44 else 1
                dy = side*40
                # Conservative swept boxes include the rod and entire holder envelope.
                rod = box([diameter, abs(dy)+diameter, drop], [x, y+dy/2, level+lift-drop/2])
                upper = box([26, abs(dy)+26, 45], [x, y+dy/2, level+lift-11+22.5])
                self.clear(rack, rod)
                self.clear(rack, upper)
                for xx, yy in self.fit['seats_xy_mm']:
                    if (xx, yy) != (x, y):
                        other = cylinder(26, 110, 65, x=xx, y=yy)
                        self.clear(rod, other)
                        self.clear(upper, other)

    def check_joint(self, top, support, x, y, h, direction):
        bolt = cylinder(3, 16, h+6.5-8, x=x, y=y)
        washer = placed(annulus(7, 3.2, .5, h+6), [x, y, 0])
        nut = tm.creation.cylinder(radius=5.5/math.sqrt(3), height=2.4, sections=6)
        for offset in (0, 2, 4, 6):
            self.clear(placed(nut, [x+direction*offset, y, h-5.2]), support)
        for piece in (top, support):
            self.clear(bolt, piece)
            self.clear(washer, piece)
        self.assertLess(bolt.bounds[0, 2], h-6.4)

    def test_mounting_hardware_and_trial_joint(self):
        for h in (80, 100):
            deck, left, right = self.assembled(h)
            for x, support, direction in [(6, left, -1), (170, right, 1)]:
                for y in (12, 76):
                    self.check_joint(deck, support, x, y, h, direction)
                for y in (24, 64):
                    self.clear(cylinder(4, 15, 2, x=x, y=y), support)
                    self.clear(cylinder(9, 6, 11, x=x, y=y), support)
        seat = placed(self.meshes['test_seat'], [0, 0, 16])
        block = self.meshes['test_joint'].copy().apply_transform(
            [[0, 0, -1, 12], [-1, 0, 0, 24], [0, 1, 0, 0], [0, 0, 0, 1]])
        self.check_joint(seat, block, 6, 12, 16, -1)
        self.clear(seat, cylinder(18, 30, 20, x=28, y=24))

    def test_plates_and_individual_files(self):
        with tempfile.TemporaryDirectory() as output:
            result = export(self.d, self.c, output)
            self.assertEqual(len(result['files']), 8)
            for name, entry in result['files'].items():
                mesh = tm.load_mesh(Path(output)/name)
                self.assertTrue(mesh.is_watertight and mesh.is_volume)
                self.assertEqual(geometry_id(mesh), entry['geometry_id'])
                self.assertEqual(connected_solids(mesh), entry['components'])
                np.testing.assert_allclose(mesh.bounds[0], 0)
                self.assertTrue(np.all(mesh.extents <= self.d['printer_xyz']))
                face_on_bed = (mesh.triangles[:, :, 2] == 0).all(axis=1)
                self.assertGreater(mesh.area_faces[face_on_bed].sum(), 200)
                if 'instances' in entry:
                    plate = []
                    for item in entry['instances']:
                        piece = tm.load_mesh(Path(output)/item['file'])
                        piece.apply_translation(item['translation_mm'])
                        for other in plate:
                            self.assertTrue(np.any(piece.bounds[0]-other.bounds[1] >= 8))
                        plate.append(piece)
                    self.assertAlmostEqual(sum(part.volume for part in plate), mesh.volume, delta=.1)
            for h in (80, 100):
                entry = result['files'][f'rack_{h}_print.stl']
                self.assertEqual(entry['components'], 3)
                self.assertEqual(entry['size_mm'], [184, h+96, 12])

    def test_unsuitable_configurations(self):
        for changes in (dict(frame_heights=[70]), dict(slot_width=18), dict(slot_width=6),
                        dict(extra_tip_projection=2), dict(lead_in=2), dict(seat_diameter=18),
                        dict(pitch=30), dict(trial_lift=10), dict(exposed_terminal_estimate=0)):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                validate(dict(self.d, **changes), self.c)
        with tempfile.TemporaryDirectory() as folder, self.assertRaisesRegex(ValueError, 'printer'):
            export(dict(self.d, printer_xyz=[180, 180, 250]), self.c, folder)
