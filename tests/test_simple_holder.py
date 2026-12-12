"""Reopen the example parts and check the independent sleeve and stationary cup."""
import hashlib
import json
from pathlib import Path
import runpy
import tempfile
import unittest

import numpy as np
import trimesh as tm

from electrobot.mesh_utils import connected_solids


class SimpleHolderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = Path(__file__).resolve().parents[1]/'cad'/'simple-holder'
        cls.cad = runpy.run_path(str(cls.root/'generate.py'))
        cls.record = json.loads((cls.root/'manifest.json').read_text(encoding='utf-8'))

    def test_print_and_interfaces(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder)
            current = self.cad['run'](target)
            self.assertEqual(self.record['inputs'], current['inputs'])
            for filename, count in [('cup.stl', 1), ('sleeve.stl', 1), ('pair.stl', 2)]:
                src = self.root/filename
                self.assertEqual(hashlib.sha256(src.read_bytes()).hexdigest(),
                                 self.record['files'][filename]['sha256'])
                example, new = tm.load(src), tm.load(target/filename)
                self.assertEqual(connected_solids(example), count)
                self.assertTrue(example.is_volume and example.is_watertight)
                np.testing.assert_allclose(example.bounds, new.bounds, atol=.001)
                self.assertAlmostEqual(example.volume, new.volume, delta=.05)
            self.assertEqual(current['checks_mm'], self.record['checks_mm'])
            self.assertEqual(current['checks_mm']['flange_rim_gap'], 1.8)
            self.assertEqual(current['checks_mm']['washer_to_rack_after_lift'], 4)
            self.assertAlmostEqual(current['checks_mm']['flange_above_gasket'], 28.1)

    def test_washer_still_covers_both_rails(self):
        trial = self.record['inputs']['trial']
        c = self.record['inputs']['carrier']
        play = (c['insert_id']-c['holder_lower_diameter'])/2
        drift = (trial['groove_width']-trial['wire_diameter'])/2
        top = trial['wire_diameter']-trial['groove_depth']
        self.assertAlmostEqual(top, .4)
        for theta in np.linspace(0, 2*np.pi, 65):
            for side in (-1, 1):
                for wire_offset in (-drift, drift):
                    r = side*trial['rail_radius']+wire_offset-play*np.cos(theta)
                    self.assertLessEqual(c['washer_id']/2+1, abs(r)+1e-6)
                    self.assertGreaterEqual(c['washer_od']/2-1, abs(r)-1e-6)
                    self.assertTrue(trial['short_end'] < play*np.sin(theta) < trial['bend_start'])

    def test_print_to_assembly(self):
        offsets = self.record['translations']
        sleeve = tm.load(self.root/'sleeve.stl')
        sleeve.apply_transform(np.diag([1., -1., -1., 1.]))
        sleeve.apply_translation(offsets['sleeve'])
        cup = tm.load(self.root/'cup.stl').apply_translation(offsets['cup'])
        np.testing.assert_allclose(sleeve.bounds[:, 2], [13.1, 37.1], atol=1e-4)
        np.testing.assert_allclose(cup.bounds[:, 2], [7.7, 21.3], atol=1e-4)
        self.cad['clear'](cup, sleeve)
