"""One serialized device owner; GUI only submits commands or sets cancel events."""
import queue
from dataclasses import asdict,replace
from datetime import datetime,timezone
from pathlib import Path
from PySide6.QtCore import QThread,Signal
from .engine import Control,Cancelled,Experiment,SimRobot,SimPotentiostat
from .robot_checks import TargetRejected
from .drivers import DobotRobot,PalmSensPotentiostat

def recovery(command,payload):
    return command in ('stop','disconnect','clear_alarms','pose') or (command=='grip' and payload is False)


class DeviceWorker(QThread):
    state=Signal(dict); pose=Signal(dict); event=Signal(dict); diagnostic=Signal(dict)
    point=Signal(int,float,float,float); result=Signal(str,str)
    completed=Signal(str,bool,str)
    workspace_sample=Signal(dict)
    layout_event=Signal(dict)
    def __init__(self,output):
        super().__init__(); self.output=Path(output); self.commands=queue.Queue()
        from .quality import FrameBuffer
        self.frames=FrameBuffer()
        self.control=Control(); self.robot=None; self.pot=None
        self.cleanup_error=''; self.robot_connected=False; self.pot_connected=False; self.mode='simulation'
    def submit(self,command,settings,payload=None):
        control=Control(); self.control=control
        self.commands.put((command,settings,payload,control))
    def cancel(self):
        self.control.cancel.set(); self.control.resume.set()
    def shutdown(self):
        self.cancel(); self.commands.put(('shutdown',None,None,None))
    def emit_pose(self,pose):
        self.pose.emit(pose); self.publish()
    def publish(self):
        self.state.emit({'mode':self.mode,'cleanup_error':self.cleanup_error,'robot':self.robot_connected,'potentiostat':self.pot_connected,
            'homed':bool(self.robot and self.robot.homed),
            'holding':bool(self.robot and self.robot.holding),
            'gripper_state':self.robot.gripper_state if self.robot_connected else 'unknown',
            'potentiostat_name':self.pot.name if self.pot_connected else 'Disconnected'})
    def close_devices(self):
        errors=[]
        for attr,flag in (('pot','pot_connected'),('robot','robot_connected')):
            device=getattr(self,attr)
            if device:
                try: device.disconnect()
                except Exception as exc: errors.append(f'{attr}: {exc}')
            setattr(self,attr,None); setattr(self,flag,False)
        if errors:
            self.cleanup_error='Connection state unknown: '+'; '.join(errors)
            raise RuntimeError(self.cleanup_error)
    def setup(self,s,control):
        if self.robot is None or self.mode!=s.mode:
            self.close_devices(); self.mode=s.mode
            if s.mode=='simulation':
                self.robot=SimRobot(s,control); self.pot=SimPotentiostat(s)
                self.robot_connected=True; self.pot_connected=True
            else:
                self.robot=DobotRobot(s,control); self.pot=PalmSensPotentiostat(s)
            self.robot.pose_callback=self.emit_pose
            self.robot.diagnostic_callback=self.diagnostic.emit
            self.diagnostic.emit(dict(self.robot.diagnostics))
        self.robot.s=s; self.robot.control=control; self.pot.s=s
    def run(self):
        while True:
            try: command,s,payload,control=self.commands.get(timeout=.5)
            except queue.Empty:
                if self.mode=='hardware' and self.robot_connected:
                    try: self.robot.poll_health(); self.publish()
                    except Exception as exc:
                        self.robot.homed=False
                        self.robot.diagnostic(fault=f'Feedback lost: {exc}. Check connection and home again.')
                        self.pose.emit({}); self.publish()
                continue
            if command=='shutdown':
                try: self.close_devices()
                except Exception as exc: self.completed.emit(command,False,str(exc))
                self.publish(); return
            ok=True; message=''
            try:
                if not recovery(command,payload) and command not in ('rehearsal_pose','workspace_scan','plan_layout','layout_pose'): s.validate()
                if recovery(command,payload) and self.robot is not None:
                    self.robot.control=control
                else:
                    self.setup(s,control)
                control.check()
                if command=='check_layout':
                    from .robot_checks import segment_samples
                    prior=s.home_target()
                    for _,approach,departure in s.visits(prior,control.check):
                        for _,target in approach+departure:
                            control.check()
                            for sample in segment_samples(prior,target,s.reachability_step):
                                s.validate_pose(sample)
                            prior=target
                    message='Selected routes fit the nominal layout from Home. Controller and physical clearances unchecked.'
                elif command=='configure':
                    if self.robot_connected: self.robot.pose()
                elif command=='connect_robot':
                    self.robot.connect(); self.robot_connected=True
                elif command=='connect_potentiostat':
                    self.pot.connect(); self.pot_connected=True
                elif command=='disconnect':
                    self.close_devices()
                elif command in ('run','rehearse'):
                    if not self.robot_connected or (command=='run' and not self.pot_connected):
                        raise RuntimeError('Connect the robot before rehearsal' if command=='rehearse' else 'Connect both the robot and potentiostat before starting a batch')
                    folder,status=Experiment(s,control,self.event.emit,self.point.emit,self.output,
                        self.robot,self.pot if self.pot_connected else None,rehearsal=command=='rehearse',frames=self.frames).run()
                    self.result.emit(str(folder),status)
                    if status=='failed':
                        import json
                        ok=False
                        events=json.loads((folder/'events.json').read_text())
                        message='\n'.join(e['detail'] for e in events if e['state'] in ('failed','cleanup_error')) or 'Batch failed. See Activity.'
                else:
                    if not self.robot_connected: raise RuntimeError('Connect the robot first')
                    if command=='home': self.robot.home()
                    elif command in ('pose','rehearsal_pose'): self.robot.pose()
                    elif command=='move': self.robot.move(payload)
                    elif command=='jog':
                        pose=self.robot.pose(); target=[pose[k] for k in ('x','y','z','r')]
                        axis,delta=payload; target[axis]+=delta; self.robot.move(target)
                    elif command=='grip': self.robot.grip(payload)
                    elif command=='open_fully': self.robot.open_fully()
                    elif command=='check_route':
                        if self.mode!='hardware': raise ValueError('Controller route check requires Hardware mode and a connected robot')
                        pose=self.robot.pose()
                        initial=tuple(pose[k] for k in ('x','y','z','r'))
                        self.robot.prepare_transfers(initial)
                        self.robot.preflight_route(s.planned_route(initial))
                        if s.route_simplification and s.transfer_plan:
                            self.layout_event.emit({'kind':'simplified','plan':s.transfer_plan})
                    elif command=='clear_alarms': self.robot.clear_alarms()
                    elif command=='layout_pose':
                        pose=self.robot.pose()
                        self.layout_event.emit({'kind':'pose','role':payload,'pose':pose})
                    elif command=='plan_layout':
                        if self.mode!='hardware' or not self.robot.homed:
                            raise ValueError('Layout planning needs a connected, homed Hardware robot')
                        if self.robot.holding: raise ValueError('Secure/release the held electrode before planning a layout')
                        from .config import Settings
                        from .layout_planner import LayoutPlanner
                        proposed=Settings(**payload['settings'])
                        self.robot.check_alarms()
                        pose=self.robot.pose()
                        planner=LayoutPlanner(proposed,self.robot.controller_limited,control.check,
                            lambda text:self.layout_event.emit({'kind':'progress','text':text}))
                        result=planner.find(tuple(pose[k] for k in ('x','y','z','r')),payload['count'],payload['spacing'])
                        self.layout_event.emit({'kind':'result','settings':asdict(result)})
                    elif command=='workspace_scan':
                        if self.mode!='hardware' or not self.robot.homed:
                            raise ValueError('Workspace mapping needs a connected, homed Hardware robot')
                        from .workspace_map import scan_points
                        points=scan_points(payload)
                        self.workspace_sample.emit({'kind':'start','metadata':{'format':'electrobot-controller-workspace-v1',
                            'source':'DobotLink.CheckPoseLimit','started_utc':datetime.now(timezone.utc).isoformat(),
                            'spec':payload,'settings_snapshot':asdict(s),'complete':False},'total':len(points)})
                        try:
                            for i,point in enumerate(points):
                                control.check()
                                # Rejections are map data, not motion faults. An unsupported
                                # query aborts; it must not paint every sample as unreachable.
                                accepted=not self.robot.controller_limited(point)
                                try: replace(s,workspace_enabled=True).validate_pose(point); inside=True
                                except ValueError: inside=False
                                self.workspace_sample.emit({'kind':'point','point':[*point,accepted,inside],'done':i+1,'total':len(points)})
                        except Exception:
                            self.workspace_sample.emit({'kind':'finish','complete':False}); raise
                        self.workspace_sample.emit({'kind':'finish','complete':True})
                    elif command=='stop': self.robot.stop()
                    else: raise ValueError(f'Unknown command: {command}')
                    if command!='stop': self.robot.pose()
            except Cancelled:
                ok=False; message='Stopped'
                if self.robot_connected and command not in ('workspace_scan','plan_layout','layout_pose','check_layout'):
                    try: self.robot.stop()
                    except Exception as exc: message+=f'; stop failed: {exc}'
            except Exception as exc:
                ok=False; message=str(exc)
                retained=(command in ('move','jog','check_route') and self.mode=='hardware' and self.robot_connected
                          and isinstance(exc,TargetRejected) and self.robot.stationary_rejection())
                if retained:
                    message+='\nNo motion issued. Homing retained. Adjust the target and check the route again.'
                if command in ('home','move','jog','grip','open_fully','run','rehearse') and self.robot_connected and not retained:
                    try: self.robot.stop()
                    except Exception as cleanup: message+=f'; stop failed: {cleanup}'
            finally:
                self.publish(); self.completed.emit(command,ok,message)
