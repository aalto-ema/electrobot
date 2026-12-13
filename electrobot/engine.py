"""Hardware-independent experiment sequence and explicitly synthetic CV data."""
import csv
import json
import math
import threading
import time
from pathlib import Path
from dataclasses import asdict
from datetime import datetime

from .robot_checks import TargetRejected

class Cancelled(Exception): pass

class Control:
    def __init__(self):
        self.cancel=threading.Event()
        self.resume=threading.Event(); self.resume.set()
    def check(self):
        while not self.resume.wait(0.05):
            if self.cancel.is_set(): raise Cancelled()
        if self.cancel.is_set(): raise Cancelled()
    def wait(self,seconds):
        remaining=seconds
        while remaining>0:
            self.check(); start=time.monotonic()
            self.cancel.wait(min(.05,remaining))
            remaining-=time.monotonic()-start
        self.check()

class SimRobot:
    def __init__(self,settings,control):
        self.s=settings; self.control=control; self.holding=False; self.homed=True; self.gripper_state='released'
        self.current_pose={'x':200.0,'y':0.0,'z':80.0,'r':0.0}; self.pose_callback=lambda p:None
        self.diagnostic_callback=lambda d:None
        self.diagnostics={'target':None,'actual':dict(self.current_pose),'fault':'','preflight':'Simulation; no controller reachability check'}
    def diagnostic(self,**values):
        self.diagnostics.update(values); self.diagnostic_callback(dict(self.diagnostics))
    def move(self,pose):
        self.s.validate_pose(pose)
        target=dict(zip(('x','y','z','r'),(*pose,self.s.tool_r) if len(pose)==3 else pose))
        self.diagnostic(target=target)
        start=dict(self.current_pose)
        for step in range(1,11):
            self.control.wait(.08/self.s.simulation_speed)
            self.current_pose={k:start[k]+(target[k]-start[k])*step/10 for k in target}
            self.diagnostic(actual=dict(self.current_pose))
            self.pose_callback(dict(self.current_pose))
    def transfer(self,points):
        # Simulation follows the same geometry; it does not claim hardware blending.
        for pose in points: self.move(pose)

    def grip(self,closed):
        self.control.wait(.4/self.s.simulation_speed); self.holding=closed
        self.gripper_state='closed' if closed else 'released'
    def open_fully(self):
        self.control.wait(.4/self.s.simulation_speed); self.holding=False; self.gripper_state='fully_open'

    def connect(self): self.pose_callback(self.current_pose)
    def disconnect(self): pass
    def pose(self): self.diagnostic(actual=dict(self.current_pose)); self.pose_callback(self.current_pose); return dict(self.current_pose)
    def home(self): self.move(self.s.home_target()); self.homed=True
    def stop(self): pass

class SimPotentiostat:
    name='Simulated EmStat4S LR'
    def __init__(self,s=None): self.s=s
    def connect(self): pass
    def disconnect(self): pass
    def cell_off(self): pass
    def validate_protocol(self,s): s.potential_points()

    def measure(self,s,index,control,point,stream=None):
        previous=0
        for t,e,direction in s.potential_points():
            control.wait((t-previous)/s.simulation_speed)
            previous=t
            # Demonstration curve only; not a chemistry model.
            current=(direction*5 + 45*math.exp(-((e-.18)/.09)**2) if direction>0
                     else -5-40*math.exp(-((e+.12)/.10)**2))*(1+.04*index)
            if s.technique=='OCP': point(t,.15+.04*math.exp(-t/3),None)
            elif s.technique=='CA': point(t,e,20*(1+.04*index)/math.sqrt(.1+t))
            else: point(t,e,current)

class Experiment:
    def __init__(self,s,control,event,point,output=Path('runs'),robot=None,potentiostat=None,rehearsal=False,frames=None):
        self.frames=frames
        self.rehearsal=rehearsal
        self.s=s.validate(); self.control=control; self.event=event; self.point=point
        self.output=Path(output); self.robot=robot; self.potentiostat=potentiostat
    def run(self):
        from .timing import Timing
        clock=Timing()
        s=self.s.validate_batch(rehearsal=self.rehearsal)
        if s.mode=='hardware' and (self.robot is None or (not self.rehearsal and self.potentiostat is None)):
            raise RuntimeError('Hardware requires connected robot and potentiostat; simulation fallback is disabled')
        robot=self.robot or SimRobot(s,self.control)
        pot=self.potentiostat if self.rehearsal else (self.potentiostat or SimPotentiostat(s))
        robot.s=s; robot.control=self.control
        if s.mode=='hardware' and robot.holding:
            raise RuntimeError('Secure/release the held electrode before a new hardware batch')
        if s.mode=='hardware' and not robot.homed:
            raise RuntimeError('Home the robot before starting a hardware batch')
        from .protocols import methods
        if not self.rehearsal:
            for slot in s.slots():
                for method in methods(s,slot): pot.validate_protocol(method)
        if s.mode=='hardware':
            initial=robot.pose()
            s.validate_pose(tuple(initial[k] for k in ('x','y','z','r')))
            s.validate_pose((initial['x'],initial['y'],s.safe_z,s.tool_r))
        synthetic=s.mode=='simulation'
        origin_pose=robot.pose() if synthetic else initial
        from .run_review import station_revision
        revision=station_revision(s)
        marker=self.output/'recovery.json'
        if not synthetic and marker.exists():
            raise RuntimeError('Unresolved electrode location. Inspect the cell and rack and acknowledge recovery in Quality checks.')
        if not synthetic and (s.camera_check or s.record_images):
            from PySide6.QtGui import QImage
            if self.frames is None or (s.camera_check and QImage(s.pickup_reference).isNull()):
                raise RuntimeError('Pickup camera or reference unavailable')
            self.frames.capture(self.control)
        speed=s.simulation_speed if synthetic else 1.0
        folder=self.output/(datetime.now().strftime('%Y%m%d-%H%M%S-%f'))
        folder.mkdir(parents=True)
        (folder/'settings.json').write_text(json.dumps(asdict(s),indent=2))
        import platform
        from importlib.metadata import version,PackageNotFoundError
        packages={}
        for package in ('PySide6','pypalmsens','dobotkit','opencv-python'):
            try: packages[package]=version(package)
            except PackageNotFoundError: pass
        (folder/'environment.json').write_text(json.dumps(dict(schema=2,python=platform.python_version(),
            platform=platform.system(),packages=packages,robot=type(robot).__name__,
            potentiostat=getattr(pot,'name',None)),indent=2))
        if not self.rehearsal:
            from .protocols import plan
            (folder/'plan.json').write_text(json.dumps(plan(s),indent=2))
        measurements={}; location='rack'; log=[]; status='completed'; electrode=None
        stages={'preflight':'Route check','pickup':'Pickup','insert':'Insert','retrieve':'Retrieve',
                'rinse':'Rinse','return':'Return','measure':'Measurement','done':'Between samples',
                'failed':'Cleanup','stopped':'Cleanup','qc':'Quality check'}
        def emit(state,detail,**values):
            entry={'time':datetime.now().isoformat(),'electrode':electrode,'state':state,'detail':detail}
            entry.update(values)
            entry['elapsed_s']=clock.switch(stages.get(state,clock.stage),electrode if state!='done' else None)
            entry['location']=location
            if s.platform and electrode: entry['address']=s.address(electrode)
            log.append(entry); self.event(entry)
            with (folder/'events.jsonl').open('a') as journal:
                journal.write(json.dumps(entry)+'\n')
        visits=None
        def travel(x,y,z,returning=None):
            if visits is not None:
                _,steps,_=next(visits)
                if steps[-1][1][:3]!=(x,y,z):
                    raise RuntimeError('Platform route no longer matches station.')
            else:
                current=robot.pose()
                steps=s.travel_steps(tuple(current[k] for k in ('x','y','z','r')),(x,y,z),returning)
            horizontal=[]
            for stage,pose in steps:
                if s.continuous_motion and stage.startswith('transfer '):
                    horizontal.append(pose)
                    continue
                if horizontal:
                    prior=clock.stage
                    clock.switch('XY transfer',electrode)
                    robot.transfer(horizontal)
                    clock.switch(prior,electrode)
                    horizontal=[]
                prior=clock.stage
                if stage.startswith('transfer '):clock.switch('XY transfer',electrode)
                robot.move(pose)
                clock.switch(prior,electrode)
        def checkpoint(place):
            nonlocal location
            location=place
            if not synthetic:
                temp=marker.with_suffix('.tmp')
                temp.write_text(json.dumps(dict(run=folder.name,slot=electrode,commanded=place)))
                temp.replace(marker)

        def inspect(stage):
            if synthetic or not (s.camera_check or s.record_images): return
            from .quality import score
            clock.switch('Camera',electrode)
            frame=self.frames.capture(self.control)
            if not frame.save(str(folder/f'WE-{electrode:03d}-{stage}.png')):
                raise RuntimeError('Could not save pickup image')
            if stage=='return' or not s.camera_check:
                emit('photo',stage+' image saved')
                return
            difference=score(frame,s.pickup_reference,s.roi)
            emit('vision',f'{stage} · image difference {difference:.2f} / limit {s.image_limit:g}',score=difference,limit=s.image_limit)
            if difference>s.image_limit: raise RuntimeError('Pickup image mismatch. Inspect the gripper.')

        handling=False
        retain_home=False
        def lift(x,y): robot.move((x,y,s.safe_z))
        try:
            if isinstance(getattr(robot,'diagnostics',None),dict): robot.batch_active=True
            if pot is not None: pot.cell_off()
            if s.platform:
                start=origin_pose
                origin=tuple(start[k] for k in 'xyzr')
                compiled=list(s.visits(origin,self.control.check))
                route=s.planned_route(origin,compiled)
                for _,pose in route: s.validate_pose(pose)
                visits=iter(compiled)
            if s.mode=='hardware' and hasattr(robot,'preflight_route'):
                if hasattr(robot,'prepare_transfers'):
                    robot.prepare_transfers(tuple(initial[k] for k in ('x','y','z','r')))
                    (folder/'settings.json').write_text(json.dumps(asdict(s),indent=2))
                emit('preflight','Checking planned lift, transfer and station poses without moving')
                robot.preflight_route(route if s.platform else s.planned_route(tuple(initial[k] for k in 'xyzr')))
            if self.rehearsal: emit('rehearsal','Robot-only rehearsal: gripper actuates; no measurement or electrochemistry data')
            handling=True
            robot.grip(False)
            for electrode in s.slots():
                self.control.check()
                x,y,_=s.rack_pose(electrode)
                emit('pickup',f'Picking up electrode {electrode} from its rack slot')
                travel(x,y,s.rack_z); checkpoint('unknown'); robot.grip(True); checkpoint('gripper')
                for _,pose in s.pickup_steps(electrode): robot.move(pose)
                inspect('pickup')
                emit('insert','Seating carrier in the cell fixture')
                travel(s.cell_x,s.cell_y,s.cell_z); checkpoint('unknown'); robot.grip(False); checkpoint('cell'); lift(s.cell_x,s.cell_y)
                clock.switch('Settling',electrode)
                self.control.wait(s.settle/speed)
                if self.rehearsal:
                    emit('wait','Measurement omitted in robot-only rehearsal')
                else:
                    for number,method in enumerate(methods(s,electrode),1):
                        self.control.check()
                        technique=method.technique
                        emit('measure',f'{number} · {technique} · {s.mode}')
                        stem=f'electrode-{electrode:03d}'
                        if s.sequence: stem+=f'-{number:02d}-{technique}'
                        source='protocol' if synthetic else ('sdk' if technique in ('CA','OCP') else f'nominal_{technique.lower()}_step')
                        with (folder/(stem+'.csv')).open('w',newline='') as f:
                            writer=csv.writer(f)
                            writer.writerow(['time_s','potential_V','current_uA','synthetic','time_source','technique'])
                            record=measurements[stem]={'points':0,'completed':False,'slot':electrode,'method':technique}
                            potentials=[]
                            def sample(t,e,i):
                                if not all(math.isfinite(v) for v in ((t,e) if technique=='OCP' else (t,e,i))):
                                    raise ValueError('Potentiostat returned non-finite data')
                                if technique=='OCP': potentials.append(e)
                                writer.writerow([t,e,i,synthetic,source,technique])
                                f.flush()
                                record['points']+=1
                                self.point(electrode,t,e if technique in ('CV','LSV') else t,e if technique=='OCP' else i)
                            pot.measure(method,electrode,self.control,sample,stream=folder/(stem+'-sdk.jsonl') if not synthetic else None)
                            if not record['points']: raise RuntimeError('Empty measurement')
                            record['completed']=True
                        pot.cell_off()
                        if technique=='OCP' and s.ocp_check:
                            from .quality import check_ocp
                            tail=potentials[-max(3,len(potentials)//3):]
                            limits=dict(low_V=min(tail),high_V=max(tail),span_V=max(tail)-min(tail))
                            detail=f"OCP {min(tail):.5g} to {max(tail):.5g} V · span {limits['span_V']:.5g} V"
                            try:check_ocp(potentials,s)
                            except RuntimeError:
                                emit('qc',detail+' · failed',**limits)
                                raise
                            emit('qc',detail+' · within limits',**limits)
                emit('retrieve','Retrieving carrier after cell disconnect')
                travel(s.cell_x,s.cell_y,s.cell_z); checkpoint('unknown'); robot.grip(True); checkpoint('gripper'); lift(s.cell_x,s.cell_y)
                inspect('retrieve')
                for dip in range(s.rinse_dips):
                    emit('rinse',f'Rinse dip {dip+1} of {s.rinse_dips}')
                    travel(s.rinse_x,s.rinse_y,s.rinse_z)
                    self.control.wait(s.rinse_dwell/speed); lift(s.rinse_x,s.rinse_y)
                emit('return','Returning electrode to its original slot')
                travel(x,y,s.rack_z,electrode); checkpoint('unknown'); robot.grip(False); checkpoint('rack'); lift(x,y)
                if not synthetic: marker.unlink()
                if s.record_images: inspect('return')
                emit('done',f'Electrode {electrode} completed')
        except Cancelled:
            status='stopped'; emit('stopped','Stopped; no automatic recovery movement')
        except Exception as exc:
            if isinstance(exc,TargetRejected) and not handling and not synthetic:
                retain_home=robot.stationary_rejection()
            status='failed'; emit('failed',str(exc))
        finally:
            if hasattr(robot,'batch_active'): robot.batch_active=False
            clock.switch('Cleanup')
            cleanup_errors=[]
            if status!='completed' and not retain_home:
                try: robot.stop()
                except Exception as exc: cleanup_errors.append(f'Robot stop failed: {exc}')
            try:
                if pot is not None: pot.cell_off()
            except Exception as exc: cleanup_errors.append(f'Cell off failed: {exc}')
            for error in cleanup_errors: emit('cleanup_error',error)
            if cleanup_errors: status='failed'
            if s.mode=='hardware' and hasattr(robot,'diagnostics'):
                (folder/'robot-diagnostics.json').write_text(json.dumps(robot.diagnostics,indent=2))
            (folder/'events.json').write_text(json.dumps(log,indent=2))
            timing=clock.snapshot()
            timing['returned']=sum(r['state']=='done' for r in log)
            (folder/'timing.json').write_text(json.dumps(timing,indent=2))
            (folder/'summary.json').write_text(json.dumps({'run_type':'robot_rehearsal' if self.rehearsal else 'experiment','measurement_performed':any(m['points'] for m in measurements.values()),'measurements':measurements,'last_commanded_location':location,'mode':s.mode,'status':status,'run_name':s.run_name,'cleanup_errors':cleanup_errors,
                 'station_revision':revision,'start_pose':origin_pose,'grip_state_is_commanded':True,'holding_electrode':robot.holding,'last_electrode':electrode},indent=2))
        return folder,status
