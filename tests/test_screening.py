import json
from pathlib import Path
import tempfile
import unittest
from types import SimpleNamespace
from PySide6.QtGui import QImage
from electrobot.config import Settings
from electrobot.drivers import DobotRobot,PalmSensPotentiostat
from electrobot.engine import Experiment,Control,SimRobot,SimPotentiostat
from electrobot.protocols import methods
from electrobot.quality import score,check_ocp
from electrobot.research import analyse,index_runs
from electrobot.widgets import envelope
from test_drivers import FakeArm,FakeSDK


class Instant(Control):
    def wait(self,seconds): self.check()


class ScreeningTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        self.control=Instant()
        self.s=Settings(electrodes=1,calibrated=True,fixture_verified=True)

    def run_batch(self,robot=None,pot=None,rehearse=False):
        return Experiment(self.s,self.control,lambda e:None,lambda *p:None,self.root,robot,pot,rehearse).run()

    def test_rejection_does_not_claim_measurement(self):
        self.s.mode='hardware'
        robot=DobotRobot(self.s,self.control,arm_factory=FakeArm)
        robot.connect()
        robot.home()
        robot.arm.limited=lambda p:True
        folder,status=self.run_batch(robot,SimPotentiostat())
        self.assertEqual(status,'failed')
        self.assertFalse(json.loads((folder/'summary.json').read_text())['measurement_performed'])
        self.assertFalse((self.root/'recovery.json').exists())
        self.assertFalse(list(folder.glob('*.csv')))

    def test_route_cache_single_use_and_alarm_guard(self):
        self.s.reuse_route_check=True
        r=DobotRobot(self.s,self.control,arm_factory=FakeArm)
        r.connect()
        r.home()
        route=[('home',(200,0,0,0)),('up',(200,0,20,0))]
        r.preflight_route(route)
        r.preflight_route(route)
        self.assertEqual(r.diagnostics['query_count'],0)
        self.assertGreater(r.diagnostics['reused_samples'],0)
        r.preflight_route(route)
        self.assertGreater(r.diagnostics['query_count'],0)
        r.arm.current['x']+=1
        r.preflight_route(route)
        self.assertEqual(r.diagnostics['reused_samples'],0)
        r.batch_active=True
        r.arm.cmds.get_alarms_state=lambda:None
        with self.assertRaisesRegex(RuntimeError,'Alarm feedback unavailable'): r.preflight_route(route)

    def test_partial_run_persists_cell_location_and_blocks_restart(self):
        class Fault(SimPotentiostat):
            def measure(self,s,index,control,point,stream=None):
                point(0,0,3)
                raise RuntimeError('Lost connection')
        self.s.mode='hardware'
        robot=SimRobot(self.s,self.control)
        folder,status=self.run_batch(robot,Fault())
        self.assertEqual(status,'failed')
        self.assertEqual(json.loads((self.root/'recovery.json').read_text())['commanded'],'cell')
        data=json.loads((folder/'summary.json').read_text())
        self.assertTrue(data['measurement_performed'])
        self.assertFalse(data['measurements']['electrode-001']['completed'])
        with self.assertRaisesRegex(RuntimeError,'Unresolved'): self.run_batch(robot,Fault())

    def test_sequence_and_metrics(self):
        self.s.electrodes=2
        self.s.sequence=[dict(method='OCP'),dict(method='LSV',slots='1',start=.4,end=-.2),
                         dict(method='CA',slots='2'),dict(method='CV')]
        folder,status=self.run_batch()
        self.assertEqual(status,'completed')
        self.assertEqual(len(list(folder.glob('*.csv'))),6)
        self.assertEqual(index_runs(self.root)[0][0],folder.name)
        meta=json.loads((folder/'summary.json').read_text())
        for path in folder.glob('*.csv'):
            metrics,curve=analyse(path,.1,meta['measurements'][path.stem])
            self.assertEqual(metrics[-1],'Complete')
            if metrics[1]=='OCP': self.assertEqual(metrics[7],'—')
            if metrics[1]=='LSV': self.assertLess(curve[-1][0],curve[0][0])
        folder,status=self.run_batch(rehearse=True)
        self.assertFalse(list(folder.glob('*.csv')))

    def test_charge_and_density(self):
        path=self.root/'step.csv'
        path.write_text('time_s,potential_V,current_uA,technique\n0,0,100,CA\n2,0,300,CA\n')
        metrics,_=analyse(path,.1,dict(completed=True,points=2))
        self.assertEqual(metrics[7:9],['400','3'])

    def test_time_series_units_and_methods(self):
        sdk=FakeSDK()
        p=PalmSensPotentiostat(self.s,sdk)
        p.connect()
        self.addCleanup(p.disconnect)
        self.s.sequence=[dict(method='OCP'),dict(method='CA'),dict(method='LSV')]
        for name in ('OpenCircuitPotentiometry','ChronoAmperometry','LinearSweepVoltammetry'):
            setattr(sdk,name,lambda **kw:kw)
        for step in methods(self.s,1):
            if step.technique=='LSV':
                self.assertEqual(p.method(step)['end_potential'],.5)
                continue
            async def measure(method,callback,stream,step=step):
                callback(SimpleNamespace(x_array=SimpleNamespace(unit='ms'),
                    y_array=SimpleNamespace(unit='mV' if step.technique=='OCP' else 'mA'),
                    new_datapoints=lambda:[dict(x=500,y=2)]))
            p.manager.measure=measure
            results=[]
            p.measure(step,1,self.control,lambda *args,results=results:results.append(args))
            self.assertEqual(results,[(.5,.002,None) if step.technique=='OCP' else (.5,0,2000)])

    def test_qc_and_envelope(self):
        path=self.root/'good.png'
        image=QImage(90,90,QImage.Format.Format_RGB32)
        image.fill(0xff000000)
        image.save(str(path))
        self.assertEqual(score(image,str(path)),0)
        image.fill(0xffffffff)
        self.assertGreater(score(image,str(path)),200)
        with self.assertRaises(RuntimeError): check_ocp([0,.2,0],self.s)
        data=[(n,900 if n==345 else 0) for n in range(10000)]
        self.assertIn((345,900),envelope(data,100))

    def test_missing_slot_rejected_before_pickup(self):
        self.s.sequence=[dict(method='CA',slots='2')]
        with self.assertRaisesRegex(ValueError,'WE 1'): self.run_batch()
        self.assertFalse(list(self.root.iterdir()))
