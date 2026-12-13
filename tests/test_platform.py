"""Contract checks for the eight-place platform, with no physical device access."""
from dataclasses import asdict,replace
import json
import math
from pathlib import Path
import tempfile
import unittest

import trimesh

from electrobot import platform_geometry as geo
from electrobot.config import Settings
from electrobot.engine import Experiment,Control,SimRobot
from electrobot.rack_cad import export_rack
from electrobot.mesh_utils import connected_solids


class PlatformTests(unittest.TestCase):
    def setUp(self):
        self.s=geo.preset(Settings(electrodes=32))

    def test_module_matches_print_and_profile(self):
        s=self.s.validate()
        doc=json.loads((Path(__file__).parents[1]/'cad/rectangular-rack/manifest.json').read_text())
        self.assertEqual(doc['interfaces']['seats_xy_mm'],[list(p) for p in geo.SEATS])
        self.assertEqual([geo.WIDTH,geo.DEPTH,geo.DECK],doc['interfaces']['deck_xyz_mm'])
        saved=Settings(**json.loads(json.dumps(asdict(s)))).validate()
        self.assertEqual(saved,s)
        self.assertEqual(replace(saved,electrodes=1).rack_export_positions(),s.rack_export_positions())
        self.assertEqual(s.address(32),'D8')
        with self.assertRaisesRegex(ValueError,'capacity'):
            replace(saved,first_electrode=2).validate()
        self.assertFalse(s.screening_preset().platform)

    def test_all_exits_return_and_rotation(self):
        s=self.s
        for i in range(1,33):
            seat=s.rack_pose(i)
            unseat,out,high=[p for _,p in s.pickup_steps(i)]
            self.assertEqual(unseat[2],seat[2]+15)
            self.assertAlmostEqual(math.dist(out,unseat),40)
            self.assertEqual(high[2],s.safe_z)
            self.assertEqual(high[:2],out[:2])
            axis=0 if i<=16 else 1
            self.assertAlmostEqual(out[axis]-unseat[axis],40 if (i-1)%8<4 else -40)
            self.assertAlmostEqual(out[1-axis],unseat[1-axis])
        s.platform['modules'][0][2]=90
        self.assertAlmostEqual(s.pickup_steps(1)[1][1][1]-s.rack_pose(1)[1],40)

    def test_teach_preserves_print_scale_and_station_offsets(self):
        s=self.s
        aligned=geo.teach(s,(180,20,1,0),(300,20,1,0))
        self.assertEqual(aligned.rack_pose(1),(180,20,1))
        self.assertEqual(aligned.rack_pose(4),(300,20,1))
        self.assertFalse(aligned.calibrated)
        self.assertAlmostEqual(math.dist((aligned.cell_x,aligned.cell_y),aligned.rack_pose(1)[:2]),
                               math.dist((s.cell_x,s.cell_y),s.rack_pose(1)[:2]))
        with self.assertRaisesRegex(ValueError,'120 mm'):
            geo.teach(s,(180,20,1,0),(301,40,1,0))

    def test_invalid_fixtures_and_legacy_plan(self):
        s=self.s
        for changes in (dict(drop=100),dict(frame=80),dict(exit=10),dict(lift=5),
                        dict(base=[205,0,90]),dict(modules=[])):
            with self.assertRaises(ValueError):
                replace(s,platform=dict(s.platform,**changes)).validate()
        with self.assertRaisesRegex(ValueError,'Travel Z'):
            replace(s,safe_z=20).validate()
        with self.assertRaises(ValueError):
            geo.preset(replace(s,transfer_plan={'test':1}))
        s.platform['modules'][2][0]=-158
        with self.assertRaisesRegex(ValueError,'exit blocked'): s.validate()

    def test_simulation_matches_route_for_entire_rack(self):
        s=self.s
        s.continuous_motion=True
        control=Control()
        control.wait=lambda _:None
        robot=SimRobot(s,control)
        moves=[]
        def record(pose):
            s.validate_pose(pose)
            target=(*pose,s.tool_r) if len(pose)==3 else pose
            robot.current_pose=dict(zip('xyzr',target))
            moves.append(tuple(target))
        robot.move=record
        route=s.planned_route(tuple(robot.pose().values()))
        self.assertEqual(sum('slide in' in name for name,_ in route),32)
        self.assertEqual(sum('slide out' in name for name,_ in route),32)
        with tempfile.TemporaryDirectory() as folder:
            out,status=Experiment(s,control,lambda e:None,lambda *a:None,Path(folder),robot,rehearsal=True).run()
            self.assertEqual(status,'completed')
            self.assertFalse(list(out.glob('*.csv')))
            self.assertEqual(moves,[pose for _,pose in route[1:]])

    def test_print_package(self):
        with tempfile.TemporaryDirectory() as folder:
            path=export_rack(self.s,folder)
            self.assertTrue(path.is_file())
            data=json.loads(Path(folder,'rack_manifest.json').read_text())
            self.assertEqual(data['quantity'],4)
            self.assertEqual(data['positions'][8]['address'],'B1')
            self.assertEqual(len(data['modules']),4)
            for name,height in [('cell',11),('rinse',21)]:
                mesh=trimesh.load(Path(folder,name+'_spacer.stl'))
                self.assertTrue(mesh.is_watertight and connected_solids(mesh)==1)
                self.assertAlmostEqual(mesh.bounds[0,2],0)
                self.assertAlmostEqual(mesh.extents[2],height)
                self.assertAlmostEqual(mesh.extents[0],self.s.platform[name+'_diameter'])
