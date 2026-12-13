"""Guided station setup and a conservative geometric warning, independent of hardware."""
import math
from PySide6.QtWidgets import QDialog,QVBoxLayout,QLabel,QHBoxLayout,QListWidget
from .widgets import button

def route_review(s,all_slots,check):
    from dataclasses import replace
    from .robot_checks import segment_samples
    if all_slots:
        s=replace(s,first_electrode=1,electrodes=len(s.rack_export_positions()),order=[]).validate()
    start=s.home_target()
    route=s.planned_route(start,s.visits(start,check))
    previous=start
    peak=0
    warning=None
    for j,(label,target) in enumerate(route):
        check()
        for pose in segment_samples(previous,target,s.reachability_step):
            s.validate_pose(pose)
            radius=math.hypot(*pose[:2])
            peak=max(peak,radius)
            if warning is None and (radius>340 or abs(math.degrees(math.atan2(pose[1],pose[0])))>135):
                warning=(j,label,pose)
        previous=target
    title='All seats' if all_slots else 'Selected queue'
    detail=f'{title} · nominal layout from Home · peak {peak:.1f} mm · controller and physical clearance unchecked.'
    if warning:
        _,name,pose=warning
        detail+=' Reach warning · '+name+' · XYZ/R '+', '.join(f'{v:.1f}' for v in pose)
    return dict(route=route,warning=warning,message=detail)

class Guide(QDialog):
    steps=[
        ('Devices','Select mode and check device identities. Connect on Experiment. With the arm empty, inspect the sweep and explicitly home on Manual robot.',0),
        ('Installed fixtures','Use Platform to set rack count, orientations, measured drop and vessel heights. Leave both long exits clear. Check all seats.',2),
        ('Rack A1','Use Manual robot to position the empty tool at the first grip reference. Read pose, then capture here.',1),
        ('Rack A4','Move to A4 in the same row. Read pose. Expected horizontal separation 120 ± 2 mm, Z difference at most 2 mm.',1),
        ('Cell seat','Teach the actual WE seating position. Check contact after release with the cell off.',1),
        ('Rinse depth','Teach the bottom of the dip, away from the floor and walls. Verify the common carrier rotation.',1),
        ('Travel height','Teach the clearance height. Keep the hanging tip clear along every transfer. Only Z will be copied.',1),
        ('Route and readiness','Check the selected model from Home. Check the actual route on a homed controller. Inspect clearances and grip before confirming readiness.',2),
        ('Rehearse and save','Select one dummy slot and use Robot rehearsal under supervision. Verify the intended queue separately. Save the verified station in Library and save configuration.',0)]
    def __init__(self,w):
        super().__init__(w)
        self.w=w
        self.setWindowTitle('Commission a modular station')
        self.resize(820,525)
        outer=QHBoxLayout(self)
        box=QVBoxLayout()
        outer.addLayout(box,1)
        from .platform_ui import Plan
        self.diagram=Plan(w.platform_editor)
        outer.addWidget(self.diagram,1)
        self.list=QListWidget()
        self.list.addItems([f'{i+1}   {step[0]}' for i,step in enumerate(self.steps)])
        box.addWidget(self.list)
        self.hint=QLabel()
        self.hint.setWordWrap(True)
        box.addWidget(self.hint)
        self.pose=QLabel()
        self.pose.setWordWrap(True)
        box.addWidget(self.pose)
        self.capture=button('Capture reported pose',self.record,True)
        box.addWidget(self.capture)
        row=QHBoxLayout()
        row.addWidget(button('Open step',self.goto))
        row.addWidget(button('Next',lambda:self.list.setCurrentRow(min(8,self.list.currentRow()+1))))
        row.addWidget(button('Close',self.close))
        box.addLayout(row)
        self.list.currentRowChanged.connect(self.refresh)
        self.list.setCurrentRow(0)
        w.worker.pose.connect(self.refresh)
        w.worker.state.connect(self.refresh)

    def refresh(self,*_):
        i=self.list.currentRow()
        self.diagram.setVisible(bool(self.w.s.platform))
        self.diagram.update()
        self.hint.setText(self.steps[i][1])
        w=self.w
        xyz=w.current_pose
        msg='Reported XYZ/R   '+', '.join(f'{xyz[k]:.2f}' for k in 'xyzr') if xyz else 'Read pose before capture.'
        if i==3 and w.first_reference and xyz:
            ref=w.first_reference[1]
            msg+=f'\nXY span {math.dist(ref[:2],(xyz["x"],xyz["y"])):.2f} mm   ΔZ {abs(ref[2]-xyz["z"]):.2f} mm'
        self.pose.setText(msg)
        self.capture.setVisible(2<=i<=6)
        self.capture.setEnabled(bool(xyz and w.s.platform and not w.busy and w.device_state.get('homed') and not w.device_state.get('holding')))

    def goto(self):
        i=self.list.currentRow()
        w=self.w
        w.nav.setCurrentRow(self.steps[i][2])
        if i in (1,7):
            w.settings_tabs.setCurrentIndex(int(i==7))
            if i==7:w.robot_sections.setCurrentIndex(3)
        self.refresh()

    def record(self):
        w=self.w
        if w.busy or not w.s.platform or not w.current_pose or w.device_state['holding'] or not w.device_state['homed']:return
        i=self.list.currentRow()
        if i in (2,3):
            if not w.capture_reference(1 if i==2 else 4):return
        elif i in (4,5,6):
            w.teach_station.setCurrentIndex(i-3)
            w.teach_pose()
        self.list.setCurrentRow(i+1)
