"""Native fixture editor. Only the worker issues robot commands."""
from PySide6.QtCore import Qt, QPointF, QRectF
from PySide6.QtGui import QPainter, QPen, QColor, QFont
from PySide6.QtWidgets import (QWidget,QLabel,QVBoxLayout,QHBoxLayout,QFormLayout,
    QDoubleSpinBox,QComboBox,QScrollArea,QPushButton,QMessageBox)
from . import platform_geometry as geo

ink='#153549'
teal='#087968'
muted='#526f7e'
amber='#a5530c'
line='#cedde2'
white='#ffffff'
def label(s,size=14,color=ink,bold=False):
    a=QLabel(s)
    a.setStyleSheet(f'color:{color};font-size:{size}px;font-weight:{600 if bold else 400}')
    return a

class Plan(QWidget):
    def __init__(self,parent):
        super().__init__()
        self.ui=parent
        self.setMinimumSize(410,340)
        self.targets=[]
    def mousePressEvent(self,event):
        for rect,name in self.targets:
            if rect.contains(event.position()):
                self.ui.select.setCurrentText(name)
                return
    def paintEvent(self,event):
        s=self.ui
        p=QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        ww,hh=self.width(),self.height()
        def rect(r,bg,stroke=line,rad=5,weight=1):
            p.setBrush(QColor(bg))
            p.setPen(QPen(QColor(stroke),weight))
            p.drawRoundedRect(r,rad,rad)
        def txt(x,y,text,size=13,c=ink,bold=False,center=True):
            font=QFont()
            font.setPixelSize(size)
            font.setBold(bold)
            p.setFont(font)
            p.setPen(QColor(c))
            p.drawText(QPointF(x-(p.fontMetrics().horizontalAdvance(text)/2 if center else 0),y),text)
        def seg(x,y,X,Y,c=ink,weight=1,dash=False):
            pen=QPen(QColor(c),weight)
            if dash: pen.setStyle(Qt.DashLine)
            p.setPen(pen)
            p.drawLine(QPointF(x,y),QPointF(X,Y))
        def circ(x,y,r,bg,stroke=ink,weight=1):
            p.setPen(QPen(QColor(stroke),weight))
            p.setBrush(QColor(bg))
            p.drawEllipse(QPointF(x,y),r,r)
        floor=hh-min(190,hh*.34)
        rect(QRectF(1,1,ww-2,floor-7),'#f4f8fa')
        txt(17,25,'PLAN    /    Click a fixture to edit',13,muted,True,False)
        txt(ww-68,25,'mm   ·   +Y ↑',12,muted)
        parts=s.parts()
        bounds=QRectF()
        for name,r in parts.items(): bounds=bounds.united(r)
        bounds=bounds.adjusted(-52,-56,52,56)
        z=min((ww-20)/bounds.width(),(floor-48)/bounds.height())
        X=lambda x: ww/2+z*(x-bounds.center().x())
        Y=lambda y: (floor+31)/2-z*(y-bounds.center().y())
        def scale(r):
            return QRectF(X(r.left()),Y(r.bottom()),r.width()*z,r.height()*z)
        for i in range(-20,21):
            if bounds.left()<50*i<bounds.right():
                seg(X(50*i),Y(bounds.top()),X(50*i),Y(bounds.bottom()),'#e2ebef')
            if bounds.top()<50*i<bounds.bottom():
                seg(X(bounds.left()),Y(50*i),X(bounds.right()),Y(50*i),'#e2ebef')
        seg(X(0)-7,Y(0),X(0)+7,Y(0),muted,1.5)
        seg(X(0),Y(0)-7,X(0),Y(0)+7,muted,1.5)
        txt(X(0)+11,Y(0)+4,'0, 0',11,muted,False,False)
        self.targets=[]
        active=s.select.currentText()
        for name,r in parts.items():
            R=scale(r)
            self.targets.append((R,name))
            x,y=R.center().x(),R.center().y()
            stroke=amber if name in s.bad else teal if name==active else '#77929d'
            weight=2.5 if name==active or name in s.bad else 1.2
            if name.startswith('Rack'):
                rect(R,white,stroke,4,weight)
                for i,(pt,out,blocked) in enumerate(s.paths[name]):
                    u,v=X(pt.x()),Y(pt.y())
                    a,b=X(out.x()),Y(out.y())
                    c=amber if blocked else teal
                    seg(u,v,a,b,c,1.4)
                    dx,dy=(a-u)*.13,(b-v)*.13
                    for sign in (-1,1):
                        seg(a,b,a-dx+dy*sign*.65,b-dy-dx*sign*.65,c,1.4)
                    circ(u,v,13*z,'#ffedd7' if blocked else '#def4ed',c)
                    if z>.59: txt(u,v+4,name[-1]+str(i+1),min(12,int(z*15)),c,True)
                    else: circ(u,v,2,c,c)
                if z<=.59: txt(x,y+4,name[-1],11,ink,True)
            elif name=='Robot base':
                rect(R,'#d7e4eb',stroke,8,weight)
                circ(x,y,min(R.width(),R.height())*.35,'#ebf2f6','#8da4af')
                txt(x,y+4,'Dobot',12,ink,True)
            else:
                circ(x,y,R.width()/2,white,stroke,weight)
                circ(x,y,R.width()*.4,'#c7e9fd' if name=='Rinse' else '#f7e8ce',stroke)
                txt(x,y+4,name,12,ink,True)
        if s.review:
            path=s.review['route']
            def point(pose):
                x,y=geo.plate(s.p,*pose[:2])
                return X(x),Y(y)
            seen=set()
            for (_,a),(_,b) in zip(path,path[1:]):
                if a[:2]!=b[:2] and (a[:2],b[:2]) not in seen:
                    seg(*point(a),*point(b),'#596da6',1.25,True)
                    seen.add((a[:2],b[:2]))
            if s.review['warning']:
                j,_,bad=s.review['warning']
                seg(*point(path[max(j-1,0)][1]),*point(path[j][1]),'#af352c',3)
                circ(*point(bad),6,'#af352c',white)
        txt(15,floor+21,'SIDE VIEW    /    Physical heights above bench',13,muted,True,False)
        h=s.height_mm()
        base=hh-30
        k=(hh-floor-83)/max(h+14,s.val('Robot base','Pedestal'),1)
        level=base-k*h
        seg(15,base,ww-15,base,muted,2)
        for i,name in enumerate(['Robot base','Rack A','Cell','Rinse']):
            x=ww*(.135+.245*i)
            v=s.val
            txt(x,hh-9,name if i!=1 else 'All racks',12,ink,True)
            if i==0:
                height=k*v(name,'Pedestal')
                rect(QRectF(x-40,base-height,80,height),'#b2c5cf',muted,2)
                rect(QRectF(x-35,base-height-21,70,21),'#d7e4eb',muted,3)
            elif i==1:
                for shift in (-41,36):
                    rect(QRectF(x+shift,level,5,base-level),line,muted,1)
                rect(QRectF(x-46,level,92,6),white,muted,1)
                for shift in (-22,0,22):
                    seg(x+shift,level,x+shift,level+k*s.p['drop'],ink,3)
                    rect(QRectF(x+shift-7,level-10,14,10),'#c3e8df',teal,1)
            else:
                block=h-v(name,'Foot to seat' if i==2 else 'Foot to rim')
                bot=base-k*block
                if block>=0: rect(QRectF(x-36,bot,72,base-bot),line,muted,2)
                rect(QRectF(x-29,level,58,min(bot,base)-level),white,amber if block<0 else muted,2)
                rect(QRectF(x-26,level+(min(bot,base)-level)*.38,52,(min(bot,base)-level)*.6),'#c7e9fd','#c7e9fd',1)
                if i==2: rect(QRectF(x-30,level,60,6),line,muted,1)
                txt(x,level-7,f'{block:+} mm support',11,amber if block<0 else teal,True)
        seg(ww*.26,level,ww-8,level,teal,1.3,True)
        txt(ww*.38,level-16,f'{h} mm seat',12,teal,True)
        p.end()

class PlatformEditor(QWidget):
    def __init__(self,window):
        super().__init__()
        self.window=window
        self.p={}
        self.review=None
        root=QVBoxLayout(self)
        header=QHBoxLayout()
        root.addLayout(header)
        self.capacity=label('',15,ink,True)
        header.addWidget(self.capacity)
        header.addStretch()
        guide=QPushButton('Setup guide…')
        guide.clicked.connect(window.commission)
        header.addWidget(guide)
        all_seats=QPushButton('Check all seats')
        all_seats.clicked.connect(lambda:window.submit('check_layout',True))
        header.addWidget(all_seats)
        self.toggle=QPushButton()
        self.toggle.clicked.connect(self.switch)
        header.addWidget(self.toggle)
        self.body=QWidget()
        root.addWidget(self.body,1)
        row=QHBoxLayout(self.body)
        row.setContentsMargins(0,0,0,0)
        scroll=QScrollArea()
        scroll.setFixedWidth(310)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.NoFrame)
        row.addWidget(scroll)
        panel=QWidget()
        scroll.setWidget(panel)
        controls=QVBoxLayout(panel)
        controls.setContentsMargins(3,3,10,3)
        controls.addWidget(label('Rack modules',15,ink,True))
        controls.addWidget(label('176 × 88 mm   ·   40 mm pitch',13,muted))
        self.count=QComboBox()
        self.count.addItems([f'{i} × 8     /     {8*i} positions' for i in range(1,7)])
        self.count.activated.connect(self.resize_rack)
        controls.addWidget(self.count)
        self.frame=QComboBox()
        self.frame.addItems(['80 mm frames','100 mm frames'])
        self.frame.activated.connect(lambda i:self.change('frame',80+i*20))
        controls.addWidget(self.frame)
        self.tip=label('',12,teal,True)
        controls.addWidget(self.tip)
        controls.addSpacing(6)
        controls.addWidget(label('Edit component   ·   mm',15,ink,True))
        self.select=QComboBox()
        self.select.currentTextChanged.connect(self.edit)
        controls.addWidget(self.select)
        self.form=QFormLayout()
        self.form.setFieldGrowthPolicy(QFormLayout.FieldsStayAtSizeHint)
        controls.addLayout(self.form)
        self.hint=window.note('')
        controls.addWidget(self.hint)
        controls.addStretch()
        check=QPushButton('Check layout from Home')
        check.clicked.connect(lambda:self.window.submit('check_layout'))
        controls.addWidget(check)
        self.export=QPushButton('Export rack print package…')
        self.export.clicked.connect(window.export_rack)
        controls.addWidget(self.export)
        self.plan=Plan(self)
        row.addWidget(self.plan,1)
        self.report=window.note('')
        root.addWidget(self.report)
        self.reload()

    def switch(self):
        from dataclasses import replace
        s=self.window.read_settings(False)
        try:
            if s.platform:
                s=replace(s,platform={},calibrated=False,fixture_verified=False)
            else:
                s=geo.preset(s)
        except ValueError as exc:
            QMessageBox.warning(self,'Platform',str(exc))
            return
        self.window.apply_settings(s)

    def reload(self):
        self.p=self.window.s.platform
        self.body.setVisible(bool(self.p))
        self.toggle.setText('Use legacy layout' if self.p else 'Set up modular platform')
        if not self.p:
            self.capacity.setText('Legacy grid or radial layout')
            self.report.setText('Your saved geometry is active. Set up a modular platform to replace it with four eight-place racks and example station poses. Verify all positions before use.')
            return
        n=len(self.p['modules'])
        self.capacity.setText(f'{n*8} installed positions    /    Fixed-contact holder')
        self.count.setCurrentIndex(n-1)
        self.frame.setCurrentIndex(int(self.p['frame']==100))
        previous=self.select.currentText()
        self.select.blockSignals(True)
        self.select.clear()
        self.select.addItems([f'Rack {chr(65+i)}' for i in range(n)]+['Robot base','Cell','Rinse','Holder and exit'])
        self.select.setCurrentText(previous)
        self.select.blockSignals(False)
        self.edit()

    def height_mm(self):
        return self.p['frame']+geo.DECK

    def val(self,name,key):
        return self.p[{'Pedestal':'pedestal','Foot to seat':'cell_height','Foot to rim':'rinse_height'}[key]]

    def parts(self):
        def rect(x,y,w,h):
            return QRectF(x-w/2,y-h/2,w,h)
        p=self.p
        result={}
        for i,(x,y,r) in enumerate(p['modules']):
            w,h=(geo.WIDTH,geo.DEPTH) if r%180==0 else (geo.DEPTH,geo.WIDTH)
            result[f'Rack {chr(65+i)}']=rect(x,y,w,h)
        result['Robot base']=rect(*p['base'][:2],p['width'],p['depth'])
        for name in ('Cell','Rinse'):
            d=p[name.lower()+'_diameter']
            result[name]=rect(*self.station(name),d,d)
        return result

    def station(self,name):
        return geo.plate(self.p,*(self.window.fields[name.lower()+'_'+a].value() for a in 'xy'))

    def resize_rack(self,i):
        modules=self.p['modules'][:i+1]
        while len(modules)<=i:
            modules.append([*geo.DEFAULTS[len(modules)],90 if len(modules) in (2,3) else 0])
        self.change('modules',modules)
        self.reload()

    def change(self,key,value):
        if key=='base':
            s=geo.reposition(self.window.read_settings(False),dict(self.p,base=value))
            if not self.in_range((s.cell_x,s.cell_y,s.rinse_x,s.rinse_y)): return
            self.p[key]=value
            for name in ('cell_x','cell_y','rinse_x','rinse_y'):
                self.window.fields[name].setValue(getattr(s,name))
            self.invalidate()
            return
        self.p[key]=value
        self.invalidate()

    def invalidate(self):
        w=self.window
        w.first_reference=None
        for key in ('calibrated','fixture_verified'):
            w.fields[key].setChecked(False)
        w.update_calibration_feedback()
        w.prepare_queue()

    def in_range(self,coords):
        if all(abs(x)<=400 for x in coords): return True
        from PySide6.QtCore import QTimer
        QTimer.singleShot(0,self.edit)
        self.report.setText('Station outside the ±400 mm robot coordinate editor. Change the plate or base position.')
        return False

    def location(self,name,i,value):
        if name.startswith('Rack'):
            self.p['modules'][ord(name[-1])-65][i]=value
        elif name=='Robot base':
            base=self.p['base'].copy()
            base[i]=value
            self.change('base',base)
            return
        else:
            xy=list(self.station(name))
            xy[i]=value
            target=geo.robot(self.p,*xy)
            if not self.in_range(target): return
            for axis,v in zip('xy',target):
                self.window.fields[name.lower()+'_'+axis].setValue(v)
        self.invalidate()

    def edit(self,*args):
        while self.form.rowCount():
            self.form.removeRow(0)
        name=self.select.currentText()
        if not name or not self.p: return
        def number(title,value,minimum,maximum,callback):
            box=QDoubleSpinBox()
            box.setRange(minimum,maximum)
            box.setValue(value)
            box.setFixedWidth(111)
            box.setKeyboardTracking(False)
            box.setAccessibleName(title)
            box.valueChanged.connect(callback)
            self.form.addRow(title,box)
        if name!='Holder and exit':
            centre=self.parts()[name].center()
            for i,v in enumerate((centre.x(),centre.y())):
                number('Centre '+'XY'[i],v,-550,550,lambda v,i=i:self.location(name,i,v))
        if name.startswith('Rack'):
            angles=QComboBox()
            angles.addItems(['0°','90°','180°','270°'])
            angles.setCurrentIndex(int(self.p['modules'][ord(name[-1])-65][2]//90))
            angles.activated.connect(lambda i:self.location(name,2,i*90))
            self.form.addRow('Orientation',angles)
        if name=='Robot base':
            number('Plate angle (°)',self.p['base'][2],-180,180,lambda v:self.location(name,2,v))
        params={'Robot base':[('Width','width',90,280),('Depth','depth',90,280),('Pedestal','pedestal',0,140)],
                'Cell':[('Diameter','cell_diameter',40,160),('Foot to seat','cell_height',30,170)],
                'Rinse':[('Diameter','rinse_diameter',40,160),('Foot to rim','rinse_height',30,170)],
                'Holder and exit':[('Flange to tip','drop',15,150),('Unseat lift','lift',15,60),('Exit length','exit',40,100)]}
        for title,key,lo,hi in params.get(name,[]):
            number(title,self.p[key],lo,hi,lambda v,k=key:self.change(k,v))
        self.hint.setText({'Cell':'Measure to the holder seat on the cap. Teach tool Z separately.',
            'Rinse':'The rim follows the rack. Teach dip depth with the actual liquid level.',
            'Robot base':'Angle rotates plate axes into robot XY. Pedestal height never changes taught Z.',
            'Holder and exit':'Measure the longest assembled drop. Verify the collar and washer clear the deck with a dummy rod.'}.get(name,
            'Centres use plate coordinates. Keep the two long edges clear for outward slides.'))
        self.plan.update()

    def refresh(self,s,issues):
        if not self.p: return
        height=self.height_mm()
        self.tip.setText(f'{height:g} mm seat   /   {height-self.p["drop"]:g} mm under tip')
        self.paths={}
        self.bad=set()
        shapes=geo.footprints(s)
        from shapely.geometry import LineString
        for i,pose in enumerate(s.rack_export_positions(),1):
            name='Rack '+s.address(i)[0]
            end=geo.slot(self.p,i,True)
            path=LineString([pose[:2],end])
            blocked=any(shape.distance(path)<=13 for key,shape in shapes.items() if key!=name[-1])
            if blocked: self.bad.add(name)
            self.paths.setdefault(name,[]).append((QPointF(*geo.plate(self.p,*pose[:2])),QPointF(*geo.plate(self.p,*end)),blocked))
        if self.review and not issues:
            self.report.setText(self.review['message'])
            self.plan.update()
            return
        self.report.setStyleSheet('color:'+ (amber if issues else muted))
        self.report.setText(issues[0][1] if issues else 'Nominal slot exits clear. Verify controller reach, cables, gripper and station clearance in Calibration.')
        self.plan.update()
