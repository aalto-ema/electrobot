"""Research workspace. CSV calculations use raw data, display curves use envelopes."""
import csv
from dataclasses import asdict
from pathlib import Path
import numpy as np
from PySide6.QtCore import Qt,QPoint,QRect,QSize
from PySide6.QtGui import QColor,QPainter,QPdfWriter
from PySide6.QtSvg import QSvgGenerator
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QComboBox,QTableWidget,QTableWidgetItem,
    QDoubleSpinBox,QLabel,QCheckBox,QFileDialog,QAbstractItemView,QTabWidget,QGraphicsScene,QGraphicsView,
    QMessageBox,QLineEdit)
from .analysis import Options,compare,descriptors
from .widgets import Plot,button,envelope


class Compare(QDialog):
    def __init__(self,history):
        super().__init__(history)
        self.setWindowTitle('Compare screening results')
        self.resize(1120,780)
        self.root=history.root
        self.rows=[]
        self.layout_box=QVBoxLayout(self)
        def line():
            row=QHBoxLayout()
            self.layout_box.addLayout(row)
            return row
        row=line()
        self.runs=QComboBox()
        self.runs.setMinimumContentsLength(25)
        self.runs.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        for i in range(history.runs.count()):
            self.runs.addItem(history.runs.itemText(i),history.runs.itemData(i)[0])
        self.runs.setCurrentIndex(history.runs.currentIndex())
        row.addWidget(self.runs,1)
        row.addWidget(button('Add run',self.add))
        row.addWidget(button('Clear',self.reset))
        self.filter=QComboBox()
        self.filter.addItems(['CV','LSV','CA','OCP'])
        row.addWidget(self.filter)
        row.addWidget(button('Select method',self.select))
        self.find=QLineEdit()
        self.find.setPlaceholderText('ID, group or replicate')
        self.find.setMaximumWidth(195)
        self.find.textChanged.connect(self.filter_rows)
        row.insertWidget(3,self.find)
        self.keys='address id group replicate step method area mass run mode status trace'.split()
        self.table=QTableWidget(0,len(self.keys))
        self.table.setHorizontalHeaderLabels([k.title() for k in self.keys])
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.itemChanged.connect(self.invalidate)
        self.layout_box.addWidget(self.table,2)
        row=line()
        def combo(items):
            c=QComboBox()
            c.addItems(items)
            c.currentIndexChanged.connect(self.invalidate)
            row.addWidget(c)
            return c
        def number(text,value,lo=-3,hi=3):
            c=QDoubleSpinBox()
            c.setDecimals(5)
            c.setRange(lo,hi)
            c.setValue(value)
            c.valueChanged.connect(self.invalidate)
            row.addWidget(QLabel(text))
            row.addWidget(c)
            return c
        self.scale=combo(['µA','mA/cm²','mA/mg'])
        self.branch=combo(['Whole trace','First rising','First falling'])
        self.low=number('E min (V)',-3)
        self.high=number('Max',3)
        self.threshold=number('|I| onset',10,.00001,1e9)
        self.eq=number('E eq (V)',0)
        row=line()
        self.average=QCheckBox('Mean ± SD by group')
        self.average.toggled.connect(self.invalidate)
        row.addWidget(self.average)
        self.map_metric=QComboBox()
        self.map_metric.addItems(['maximum','minimum','final','charge_uC','onset_V','slope_mV_dec'])
        self.map_metric.currentIndexChanged.connect(self.invalidate)
        row.addWidget(QLabel('Map'))
        row.addWidget(self.map_metric)
        row.addWidget(button('Calculate',self.calculate,True))
        self.exports=[]
        for kind in ('CSV','SVG','PDF'):
            b=button(kind,lambda checked=False,k=kind:self.save(k))
            row.addWidget(b)
            self.exports.append(b)
        self.tabs=QTabWidget()
        self.plot=Plot()
        self.tabs.addTab(self.plot,'Overlay')
        self.scene=QGraphicsScene(self)
        self.map=QGraphicsView(self.scene)
        self.tabs.addTab(self.map,'Rack map')
        self.tabs.currentChanged.connect(self.fit)
        self.layout_box.addWidget(self.tabs,4)
        self.metrics=QTableWidget()
        self.metrics.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.layout_box.addWidget(self.metrics,2)
        self.info=QLabel()
        self.info.setWordWrap(True)
        self.layout_box.addWidget(self.info)
        self.add()

    def reset(self):
        self.rows=[]
        self.table.setRowCount(0)
        self.invalidate()

    def invalidate(self):
        self.plot.clear()
        self.metrics.clear()
        self.metrics.setRowCount(0)
        self.scene.clear()
        self.info.setText('Select complete traces, then Calculate. Onset and Tafel fit require one sweep. Set a suitable potential range and verify the reference.')
        for b in self.exports:b.setEnabled(False)

    def add(self):
        folder=self.root/self.runs.currentData()
        if any(d['run']==folder.name for d in self.rows):return
        try:items=list(descriptors(folder))
        except Exception as exc:
            self.info.setText(str(exc))
            return
        self.invalidate()
        self.table.blockSignals(True)
        self.table.setRowCount(len(self.rows)+len(items))
        for d in items:
            for j,k in enumerate(self.keys):
                item=QTableWidgetItem(str(d[k]))
                if j==0:item.setCheckState(Qt.Unchecked)
                self.table.setItem(len(self.rows),j,item)
            self.rows.append(d)
        self.table.blockSignals(False)
        self.table.resizeColumnsToContents()
        for column in range(6):self.table.setColumnWidth(column,max(66,self.table.columnWidth(column)))
        self.filter_rows()
        if not items:self.info.setText('No complete traces for this run.')
        elif len(items)==len(self.rows):
            self.filter.setCurrentText('CV' if any(r['method']=='CV' for r in items) else items[0]['method'])
            self.select()

    def filter_rows(self):
        value=self.find.text().casefold().strip()
        for i,d in enumerate(self.rows):
            self.table.setRowHidden(i,bool(value) and not any(value in d[k].casefold() for k in ('address','id','group','replicate','material')))
        self.invalidate()

    def select(self):
        self.table.blockSignals(True)
        for i,d in enumerate(self.rows):
            self.table.item(i,0).setCheckState(Qt.Checked if not self.table.isRowHidden(i) and d['method']==self.filter.currentText() else Qt.Unchecked)
        self.table.blockSignals(False)
        self.invalidate()

    def calculate(self):
        self.invalidate()
        self.selected=[r for i,r in enumerate(self.rows) if not self.table.isRowHidden(i) and self.table.item(i,0).checkState()==Qt.Checked]
        self.options=Options(self.scale.currentText(),self.branch.currentText(),self.low.value(),
                             self.high.value(),self.threshold.value(),self.eq.value())
        self.average_mode=self.average.isChecked()
        self.data=[]
        dots=[]
        legend=[]
        try:
            for number,(items,x,mean,sd,metrics) in enumerate(compare(self.selected,self.options,self.average_mode),1):
                d=items[0]
                label=d['group'] if self.average_mode else (d['id'] or d['address'])+' · '+d['run'][-6:]+' / '+str(d['step'])
                legend.append(label)
                self.plot.synthetic=d['mode']=='simulation'
                self.plot.technique=d['method']
                self.plot.units=self.options.scale
                self.plot.data[number]=envelope(list(zip(x,mean)),1400)
                for desc,m in zip(items,metrics):
                    row=dict(curve=number,**{k:v for k,v in desc.items() if not k.startswith('_')},**m)
                    self.data.append(row)
                    key=self.map_metric.currentText()
                    if key in m:dots.append((desc,m[key]))
                if self.average_mode:
                    row=dict(curve=number,group=d['group'],id=f'Mean (n={len(items)})')
                    for k in set.intersection(*(set(m) for m in metrics)):
                        v=[m[k] for m in metrics]
                        row[k]=float(np.mean(v))
                        if len(v)>1:row[k+'_SD']=float(np.std(v,ddof=1))
                    self.data.append(row)
        except Exception as exc:
            self.invalidate()
            self.info.setText(str(exc))
            return
        self.legend=legend
        self.headers=list(dict.fromkeys(['curve','address','id','group','minimum','maximum','final']+[k for d in self.data for k in d]))
        self.metrics.setColumnCount(len(self.headers))
        self.metrics.setHorizontalHeaderLabels(self.headers)
        self.metrics.setRowCount(len(self.data))
        for i,row in enumerate(self.data):
            for j,key in enumerate(self.headers):
                value=row.get(key,'')
                cell=QTableWidgetItem(f'{value:.6g}' if isinstance(value,float) else str(value))
                if j==0:cell.setForeground(self.colour(row[key]))
                self.metrics.setItem(i,j,cell)
        self.metrics.resizeColumnsToContents()
        for column in range(7):self.metrics.setColumnWidth(column,max(79,self.metrics.columnWidth(column)))
        self.plot.update()
        self.draw_map(dots)
        for b in self.exports:b.setEnabled(True)
        unit='V' if self.plot.technique=='OCP' else self.options.scale
        self.info.setText(f'{len(self.selected)} traces · {unit} · {d["reference"]} · Net charge uses stored time (sweeps may be nominal). '
                          'Fit uses uncorrected E − E eq vs log₁₀ |I|. Check the linear region and sign. Blank metrics are unavailable.')
    @staticmethod
    def colour(i):
        return QColor.fromHsv((i*137+34)%360,190,170)

    def draw_map(self,dots):
        if not dots or len({d['run'] for d,_ in dots})!=1 or len({d['slot'] for d,_ in dots})!=len(dots):
            self.scene.addText('Select one run and one available value per slot.')
        else:
            lo,hi=min(v for _,v in dots),max(v for _,v in dots)
            for d,v in dots:
                x,y=d['_xy']
                rect=self.scene.addEllipse(-15,-15,30,30)
                rect.setPos(x,-y)
                rect.setBrush(QColor.fromHsvF(.52,.15+.72*(v-lo)/(hi-lo or 1),.98))
                text=self.scene.addSimpleText(f"{d['address']}\n{v:.3g}")
                text.setScale(.55)
                text.setPos(x-text.boundingRect().width()*.275,-y-text.boundingRect().height()*.275)
                text.setToolTip(str(v))
        self.fit()

    def fit(self):
        bounds=self.scene.itemsBoundingRect().adjusted(-3,-3,3,3)
        self.scene.setSceneRect(bounds)
        self.map.fitInView(bounds,Qt.KeepAspectRatio)

    def save(self,kind):
        ext=kind.lower()
        path,_=QFileDialog.getSaveFileName(self,'Save comparison','comparison.'+ext,f'{kind} (*.{ext})')
        if not path:return
        try:self.write(path,kind)
        except Exception as exc:QMessageBox.warning(self,'Export failed',str(exc))

    def write(self,path,kind):
        if kind=='CSV':
            params=asdict(self.options)
            if self.plot.technique=='OCP':params['scale']='V'
            with open(path,'w',encoding='utf-8',newline='') as f:
                out=csv.DictWriter(f,fieldnames=self.headers+list(params))
                out.writeheader()
                for row in self.data:out.writerow({**row,**params})
            return
        mapping=self.tabs.currentIndex()==1
        panel=self.map if mapping else self.plot
        width=max(760,panel.width())
        height=panel.height()+80+(0 if mapping else ((len(self.legend)+2)//3)*24)
        if kind=='SVG':
            device=QSvgGenerator()
            device.setFileName(str(path))
            device.setSize(QSize(width,height))
            device.setViewBox(QRect(0,0,width,height))
        else:
            device=QPdfWriter(str(path))
        p=QPainter(device)
        if not p.isActive():raise OSError('Could not write figure')
        try:
            scale=min(device.width()/width,device.height()/height)
            p.scale(scale,scale)
            font=self.font()
            font.setPixelSize(13)
            p.setFont(font)
            unit='V' if self.plot.technique=='OCP' else self.options.scale
            title=self.map_metric.currentText() if mapping else self.options.branch
            if mapping:unit={'charge_uC':'µC','onset_V':'V','slope_mV_dec':'mV/dec'}.get(title,unit)
            p.drawText(10,20,f"Electrobot   ·   {self.selected[0]['mode']}   ·   {self.plot.technique}   ·   {title}   ·   {unit}   ·   {self.selected[0]['reference']}")
            if mapping:self.render_map(p)
            else:panel.render(p,QPoint(0,35))
            if not mapping:
                for i,label in enumerate(self.legend):
                    p.setPen(self.colour(i+1))
                    p.drawText(QRect(i%3*width//3+8,panel.height()+45+i//3*24,width//3-12,22),Qt.AlignLeft,f'{i+1}   {label}')
        finally:p.end()

    def render_map(self,p):
        p.translate(0,35)
        self.map.render(p)
