"""Cross-layer checks for independently saved station, sample and method settings."""
import json
from pathlib import Path
from dataclasses import replace
from tempfile import TemporaryDirectory
import unittest

from electrobot.analysis import compare,descriptors,evaluate,Options
from electrobot.config import Settings
from electrobot.engine import Experiment,Control
from electrobot.library import export_part,merge
from electrobot.platform_geometry import preset
from electrobot.protocols import plan
from electrobot.run_review import draft,outstanding,read_events
from electrobot.sample_data import batch,read_plate
from electrobot.quality import suggest_limit,score


class Workflow(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.s=preset(Settings())
        self.batch=batch(self.s,[9,3,1],{str(i):dict(area='.1',mass='.25',group='test') for i in [9,3,1]})
        self.protocol=replace(self.batch,sequence=[dict(method='CV',slots='@test'),dict(method='CA',slots='#2'),
            dict(method='LSV',slots='9'),dict(method='OCP',slots='2'),dict(method='OCP',enabled=False)])
    def run_sim(self,s):
        c=Control()
        c.wait=lambda t:c.check()
        return Experiment(s,c,lambda e:None,lambda *a:None,self.root).run()

    def test_isolated_load(self):
        hardware=replace(self.s,calibrated=True,fixture_verified=True,mode='hardware')
        for kind in ('Station','Protocol','Batch'):
            part=export_part(self.protocol,kind)
            merged,changes=merge(hardware,json.loads(json.dumps(part)))
            self.assertEqual(merged.mode,'hardware')
            self.assertEqual(merged.calibrated,kind!='Station')
            self.assertEqual(merged.fixture_verified,kind!='Station')
            self.assertEqual(merged.sequence,self.protocol.sequence if kind=='Protocol' else [])
            self.assertEqual(merged.order,[9,3,1] if kind=='Batch' else [])
            part['values']['mode']='simulation'
            with self.assertRaises(ValueError):merge(self.s,part)

    def test_rehearsal_evidence(self):
        from electrobot.run_review import rehearsal_evidence,station_revision
        c=Control()
        c.wait=lambda t:c.check()
        folder,status=Experiment(self.batch,c,lambda e:None,lambda *a:None,self.root,rehearsal=True).run()
        self.assertEqual(status,'completed')
        data=json.loads((folder/'summary.json').read_text())
        self.assertEqual(data['station_revision'],station_revision(replace(self.batch,run_name='new')))
        pose=data['start_pose']
        self.assertIn('Same recorded',rehearsal_evidence(self.root,self.batch,pose))
        self.assertIn('order',rehearsal_evidence(self.root,self.s,pose))
        self.assertIn('starting pose',rehearsal_evidence(self.root,self.batch,dict(pose,z=10)))
        self.assertIn('No completed',rehearsal_evidence(self.root,replace(self.batch,mode='hardware'),pose))

    def test_import(self):
        path=self.root/'test.csv'
        path.write_text('slot,id,group,area,mass\nB1,α,1,0.2,0.01\n3,G,2,,\n')
        s=read_plate(self.s,path)
        self.assertEqual(s.slots(),[9,3])
        self.assertEqual(s.samples['9']['id'],'α')
        for rows in ['B1\n9','E1','0','A9']:
            path.write_text('slot\n'+rows)
            with self.assertRaises(ValueError):read_plate(self.s,path)
        with self.assertRaises(ValueError):batch(self.s,[1],{'1':dict(mass='nan')})

    def test_mapping_and_recovery(self):
        p=plan(self.protocol)
        self.assertEqual(p['matches'],[[9,3,1],[3],[9],[],[]])
        self.assertEqual(p['unused'],[4])
        self.assertEqual(p['count'],5)
        events=[dict(state='done',location='rack',electrode=9),dict(state='measure',electrode=3)]
        remaining=draft(self.s,self.protocol,events,True)
        self.assertEqual(remaining.slots(),[3,1])
        self.assertEqual(plan(remaining)['matches'],[[3,1],[3]])
        self.assertEqual(self.protocol.sequence[1]['slots'],'#2')
        folder,status=self.run_sim(self.protocol)
        self.assertEqual(status,'completed')
        events=read_events(folder)
        self.assertEqual([r['electrode'] for r in events if r['state']=='done'],[9,3,1])
        self.assertEqual(outstanding(self.protocol,events),[])
        self.assertEqual(json.loads((folder/'plan.json').read_text()),p)
        timing=json.loads((folder/'timing.json').read_text())
        self.assertEqual(timing['returned'],3)
        self.assertAlmostEqual(sum(timing['stages_s'].values()),timing['elapsed_s'])
        self.assertIn('XY transfer',timing['stages_s'])
        self.assertIn('Settling',timing['stages_s'])

    def test_ocp_failure_does_not_skip(self):
        s=replace(self.batch,sequence=[dict(method='OCP',duration=6,interval=.5)],ocp_check=True,ocp_span=.001)
        folder,status=self.run_sim(s)
        self.assertEqual(status,'failed')
        events=read_events(folder)
        self.assertEqual(outstanding(s,events),[9,3,1])
        self.assertGreater(next(r['span_V'] for r in events if r['state']=='qc'),s.ocp_span)
        self.assertEqual(events[-1]['location'],'cell')

    def test_comparison(self):
        folder,_=self.run_sim(self.batch)
        traces=list(descriptors(folder))
        opts=Options(scale='mA/cm²')
        items,x,y,sd,m=next(compare(traces,opts,True))
        self.assertEqual(len(items),3)
        self.assertAlmostEqual(m[0]['maximum'],.52)
        self.assertAlmostEqual(max(y),sum(d['maximum'] for d in m)/3)
        self.assertGreater(max(sd),0)
        x,y,m=evaluate(items[0],Options(scale='mA/mg',branch='First rising',low=0,high=.3,threshold=.08))
        self.assertAlmostEqual(max(y),.208)
        self.assertTrue(all(b>a for a,b in zip(x,x[1:])))
        self.assertIn('onset_V',m)
        self.assertIn('slope_mV_dec',m)
        for key,val in [('mode','hardware'),('_protocol',('other',)),('step',2)]:
            with self.assertRaises(ValueError):list(compare([traces[0],dict(traces[1],**{key:val})],opts,True))

    def test_roi(self):
        from PySide6.QtGui import QImage
        a=QImage(100,100,QImage.Format_RGB32)
        a.fill(0xffffffff)
        b=a.copy()
        for y in range(20):
            for x in range(20):b.setPixel(x,y,0xff000000)
        self.assertEqual(score(a,b),0)
        self.assertEqual(score(a,b,[0,0,.2,.2]),255)
        self.assertIsNone(suggest_limit([3,5],[5,7]))
        self.assertEqual(suggest_limit([3,5],[7,10]),6)
        with self.assertRaises(ValueError):replace(self.s,roi=[.5,.5,.75,.75]).validate()
