"""Sample assignments stay with physical slots, including after a shuffle."""
import csv,random
from PySide6.QtCore import Qt,QTimer
from PySide6.QtGui import QBrush,QColor,QPen,QKeySequence,QShortcut
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QLabel,QGraphicsView,
    QGraphicsScene,QTableWidget,QTableWidgetItem,QFileDialog,QMessageBox,QHeaderView)
from .widgets import button

from .sample_data import FIELDS,batch,read_plate

class Plate(QDialog):
    def __init__(self,parent,s):
        super().__init__(parent)
        self.s=s
        self.setWindowTitle('Samples and run order')
        self.resize(990,685)
        layout=QVBoxLayout(self)
        layout.addWidget(QLabel('Click seats or tick rows. The number gives run order. Area is exposed area in cm².'))
        self.scene=QGraphicsScene(self)
        self.view=QGraphicsView(self.scene)
        self.view.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.view.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        layout.addWidget(self.view,3)
        row=QHBoxLayout()
        layout.addLayout(row)
        self.n=len(s.platform['modules'])*8 if s.platform else 100
        for title,fn in [('All',lambda:self.show_order(list(range(1,self.n+1)))),('Clear',lambda:self.show_order([])),
                         ('Shuffle',self.shuffle),('Slot order',lambda:self.show_order(sorted(self.order))),
                         ('Auto IDs',self.name),('Import CSV…',self.import_file),('Export CSV…',self.export)]:
            row.addWidget(button(title,fn))
        self.table=QTableWidget(self.n,8)
        self.table.verticalHeader().hide()
        self.paste_key=QShortcut(QKeySequence.StandardKey.Paste,self.table)
        self.paste_key.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        self.paste_key.activated.connect(self.paste)
        self.table.setHorizontalHeaderLabels(['Slot','Order','Sample ID','Material','Area (cm²)','Group','Replicate','Mass (mg)'])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.table,3)
        self.dots={}
        for i in range(1,self.n+1):
            for j in range(8):
                item=QTableWidgetItem(s.address(i) if j==0 else '')
                if j<2:item.setFlags(Qt.ItemFlag.ItemIsEnabled|Qt.ItemFlag.ItemIsSelectable)
                if j==0:
                    item.setFlags(item.flags()|Qt.ItemFlag.ItemIsUserCheckable)
                    item.setCheckState(Qt.CheckState.Unchecked)
                self.table.setItem(i-1,j,item)
            if s.platform or i<=max(s.slots()):
                from .platform_geometry import plate
                x,y,_=s.rack_pose(i)
                if s.platform:x,y=plate(s.platform,x,y)
                dot=self.scene.addEllipse(-16,-16,32,32,QPen(QColor('#287368')))
                dot.setPos(x,-y)
                lab=self.scene.addSimpleText(s.address(i))
                lab.setParentItem(dot)
                lab.setPos(-lab.boundingRect().width()/2,-lab.boundingRect().height()/2)
                lab.mousePressEvent=dot.mousePressEvent=lambda e,i=i:self.toggle(i)
                self.dots[i]=dot
        self.table.itemChanged.connect(self.changed)
        self.info=QLabel()
        row=QHBoxLayout()
        row.addWidget(self.info,1)
        row.addWidget(button('Cancel',self.reject))
        row.addWidget(button('Use batch',self.accept,True))
        layout.addLayout(row)
        self.populate(s)

    def resizeEvent(self,e):
        super().resizeEvent(e)
        if hasattr(self,'view'):QTimer.singleShot(0,self.fit)
    def fit(self):
        bounds=self.scene.itemsBoundingRect().adjusted(-3,-3,3,3)
        self.scene.setSceneRect(bounds)
        self.view.fitInView(bounds,Qt.AspectRatioMode.KeepAspectRatio)
    def showEvent(self,e):
        super().showEvent(e)
        QTimer.singleShot(0,self.fit)

    def populate(self,s):
        for i in range(self.n):
            for j,k in enumerate(FIELDS,2):
                self.table.item(i,j).setText(s.samples.get(str(i+1),{}).get(k,''))
        self.show_order([i for i in s.slots() if i<=self.n])

    def toggle(self,i):
        item=self.table.item(i-1,0)
        item.setCheckState(Qt.CheckState.Unchecked if i in self.order else Qt.CheckState.Checked)
        self.table.scrollToItem(item)

    def changed(self,item):
        if item.column()!=0:return
        i=item.row()+1
        self.show_order([j for j in self.order if j!=i]+([i] if item.checkState()==Qt.CheckState.Checked else []))

    def show_order(self,order):
        self.order=order
        self.table.blockSignals(True)
        for i in range(1,self.n+1):
            active=i in order
            self.table.item(i-1,0).setCheckState(Qt.CheckState.Checked if active else Qt.CheckState.Unchecked)
            self.table.item(i-1,1).setText(str(order.index(i)+1) if active else '')
            if i in self.dots:self.dots[i].setBrush(QBrush(QColor('#9de1cd' if active else '#f7fafb')))
        self.table.blockSignals(False)
        self.info.setText(f'{len(order)} selected   ·   '+' → '.join(self.s.address(i) for i in order[:10])+(' …' if len(order)>10 else ''))

    def paste(self):
        from PySide6.QtWidgets import QApplication
        row,col=self.table.currentRow(),self.table.currentColumn()
        data=[line.split('\t') for line in QApplication.clipboard().text().splitlines()]
        if not data:return
        if row<0 or col<2 or row+len(data)>self.n or col+max(map(len,data))>self.table.columnCount():
            return QMessageBox.warning(self,'Paste samples','Select the first metadata cell. The pasted block must fit in the table.')
        for i,values in enumerate(data):
            for j,text in enumerate(values):
                self.table.item(row+i,col+j).setText(text.strip())

    def name(self):
        for i in self.order:
            item=self.table.item(i-1,2)
            if not item.text():item.setText('WE-'+self.s.address(i))

    def shuffle(self):
        random.shuffle(self.order)
        self.show_order(self.order)

    def result_settings(self):
        meta={}
        for i in range(self.n):
            d={key:self.table.item(i,j).text().strip() for j,key in enumerate(FIELDS,2)}
            if any(d.values()):meta[str(i+1)]=d
        return batch(self.s,self.order,meta)

    def accept(self):
        try:self.result_settings()
        except ValueError as exc:return QMessageBox.warning(self,'Samples',str(exc))
        super().accept()

    def import_file(self):
        path,_=QFileDialog.getOpenFileName(self,'Load selected rows in CSV order','','CSV (*.csv)')
        if path:
            try:self.populate(read_plate(self.s,path))
            except Exception as exc:QMessageBox.warning(self,'CSV import',str(exc))

    def export(self):
        path,_=QFileDialog.getSaveFileName(self,'Save selected samples','samples.csv','CSV (*.csv)')
        if not path:return
        try:
            s=self.result_settings()
            with open(path,'w',encoding='utf-8',newline='') as f:
                out=csv.DictWriter(f,fieldnames=['slot',*FIELDS])
                out.writeheader()
                for i in s.slots():out.writerow(dict(slot=s.address(i),**s.samples.get(str(i),{})))
        except Exception as exc:QMessageBox.warning(self,'CSV export',str(exc))
