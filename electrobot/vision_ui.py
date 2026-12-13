"""Frame comparison and supervised camera calibration. No robot commands."""
from pathlib import Path
from PySide6.QtCore import Qt,QRect,QPoint,QTimer
from PySide6.QtGui import QPixmap,QPainter,QPen,QColor,QImage
from PySide6.QtWidgets import (QDialog,QLabel,QHBoxLayout,QVBoxLayout,QWidget,
    QFileDialog,QMessageBox,QDoubleSpinBox,QListWidget,QComboBox)
from .widgets import button
from .quality import score,suggest_limit

class Frame(QWidget):
    def __init__(self,viewer):
        super().__init__()
        self.viewer=viewer
        self.image=QImage()
        self.start=None
        self.setMinimumSize(250,220)

    def paintEvent(self,event):
        p=QPainter(self)
        p.fillRect(self.rect(),QColor('#162f3c'))
        if self.image.isNull():
            p.setPen(QColor('white'))
            p.drawText(self.rect(),Qt.AlignmentFlag.AlignCenter,'Choose a PNG or use a live camera')
            return
        size=self.image.size().scaled(self.size(),Qt.AspectRatioMode.KeepAspectRatio)
        r=QRect(QPoint(),size)
        r.moveCenter(self.rect().center())
        self.box=r
        p.drawImage(r,self.image)
        a,b,c,d=self.viewer.roi
        p.setPen(QPen(QColor('#ffbc4c'),2))
        p.drawRect(QRect(r.left()+round(a*r.width()),r.top()+round(b*r.height()),round(c*r.width()),round(d*r.height())))
    def mousePressEvent(self,e):
        if not self.image.isNull() and self.box.contains(e.pos()):self.start=e.pos()
    def mouseReleaseEvent(self,e):
        if self.start is None:return
        r=self.box
        t=QRect(self.start,e.pos()).normalized().intersected(r)
        self.start=None
        if t.width()>6 and t.height()>6:
            self.viewer.roi=[(t.x()-r.x())/r.width(),(t.y()-r.y())/r.height(),t.width()/r.width(),t.height()/r.height()]
            self.viewer.evaluate()

class Vision(QDialog):
    def __init__(self,w):
        super().__init__(w)
        self.w=w
        self.setWindowTitle('Camera inspection')
        self.resize(965,650)
        self.roi=w.s.roi or [1/3]*4
        self.path=w.fields['pickup_reference'].text()
        self.trials=[]
        box=QVBoxLayout(self)
        box.addWidget(QLabel('Reference on the left  ·  Test frame on the right  ·  Drag a rectangle on either image to define the comparison region.'))
        row=QHBoxLayout()
        box.addLayout(row,1)
        self.reference=Frame(self)
        self.current=Frame(self)
        self.reference.image=QImage(self.path) if self.path else QImage()
        row.addWidget(self.reference)
        row.addWidget(self.current)
        self.live=True
        row=QHBoxLayout()
        box.addLayout(row)
        for t,f in [('Reference PNG…',self.pick),('Save live reference…',self.save),('Test PNG…',self.preview),
                    ('Live',self.resume),('Centre third',self.centre),('Full screen',self.full)]:
            row.addWidget(button(t,f))
        self.info=QLabel()
        box.addWidget(self.info)
        row=QHBoxLayout()
        box.addLayout(row)
        row.addWidget(button('Add good grips…',lambda:self.add('Good')))
        row.addWidget(button('Add empty grips…',lambda:self.add('Empty')))
        row.addWidget(button('Reset trials',self.clear))
        self.limit=QDoubleSpinBox()
        self.limit.setRange(0,255)
        self.limit.setValue(w.fields['image_limit'].value())
        row.addWidget(QLabel('Limit'))
        row.addWidget(self.limit)
        self.suggest=button('Use suggestion',lambda:self.limit.setValue(self.proposed))
        row.addWidget(self.suggest)
        self.list=QListWidget()
        self.list.setMaximumHeight(110)
        self.list.currentRowChanged.connect(self.choose_trial)
        box.addWidget(self.list)
        self.feedback=QLabel()
        box.addWidget(self.feedback)
        row=QHBoxLayout()
        box.addLayout(row)
        row.addWidget(QLabel('Use independent test images. A visual match cannot confirm retention.'))
        row.addStretch()
        row.addWidget(button('Close',self.reject))
        self.apply=button('Apply reference and limit',self.commit,True)
        row.addWidget(self.apply)
        self.timer=QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(180)
        self.evaluate()

    def full(self):
        if self.isFullScreen():self.showNormal()
        else:self.showFullScreen()

    def tick(self):
        if self.live:
            self.current.image=self.w.last_frame if self.w.last_frame is not None else QImage()
            self.current.update()
        connected=self.w.camera and self.w.camera.isRunning()
        text=('Live' if connected else 'Offline · last frame') if self.live else 'Test image'
        if not self.current.image.isNull() and not self.reference.image.isNull():
            value=self.difference(self.current.image)
            text+=f'   ·   Difference {value:.2f}   ·   '+('Within limit' if value<=self.limit.value() else 'Above limit')
        self.info.setText(text)
        self.apply.setEnabled(not self.w.busy and not self.reference.image.isNull())

    def difference(self,image):
        return score(image.convertToFormat(QImage.Format_RGB888),self.reference.image,self.roi)

    def evaluate(self):
        self.reference.update()
        self.current.update()
        self.list.clear()
        data={'Good':[],'Empty':[]}
        if not self.reference.image.isNull():
            for kind,path in self.trials:
                frame=QImage(path)
                if frame.isNull():continue
                value=self.difference(frame)
                self.list.addItem(f'{kind}   ·   {value:.2f}   ·   {path}')
                self.list.item(self.list.count()-1).setData(Qt.ItemDataRole.UserRole,path)
                data[kind].append(value)
        self.proposed=suggest_limit(data['Good'],data['Empty'])
        if not all(data.values()):text='Choose a reference, then add examples of both classes from pickup and retrieval.'
        elif self.proposed is None:text='No separation. Improve framing and lighting before using automatic checks.'
        else:text=f"Highest good {max(data['Good']):.2f}   ·   Lowest empty {min(data['Empty']):.2f}   ·   Suggested {self.proposed:.2f}"
        self.feedback.setText(text)
        self.suggest.setEnabled(self.proposed is not None)
        self.tick()

    def choose_trial(self,i):
        if i>=0:
            self.live=False
            self.current.image=QImage(self.list.item(i).data(Qt.ItemDataRole.UserRole))
            self.current.update()
    def pick(self):
        p,_=QFileDialog.getOpenFileName(self,'Reference','','PNG (*.png)')
        if p:
            self.path=p
            self.reference.image=QImage(p)
            self.evaluate()
    def preview(self):
        p,_=QFileDialog.getOpenFileName(self,'Test','','PNG (*.png)')
        if p:
            self.live=False
            self.current.image=QImage(p)
            self.current.update()
    def save(self):
        if not self.w.camera or not self.w.camera.isRunning() or self.w.last_frame is None:
            return QMessageBox.warning(self,'Camera','Connect the camera and wait for a live frame.')
        frame=self.w.last_frame.copy()
        p,_=QFileDialog.getSaveFileName(self,'Save current live frame','reference.png','PNG (*.png)')
        if p and not frame.save(p):return QMessageBox.warning(self,'Camera','Could not save PNG.')
        if p:
            self.path=p
            self.reference.image=QImage(p)
            self.evaluate()
    def resume(self):self.live=True
    def centre(self):
        self.roi=[1/3]*4
        self.evaluate()
    def clear(self):
        self.trials=[]
        self.evaluate()
    def add(self,kind):
        files,_=QFileDialog.getOpenFileNames(self,'Choose '+kind+' examples','','PNG (*.png)')
        self.trials.extend((kind,f) for f in files)
        self.evaluate()
    def commit(self):
        if self.w.busy:return
        self.w.s.roi=self.roi
        self.w.fields['pickup_reference'].setText(self.path)
        self.w.fields['image_limit'].setValue(self.limit.value())
        self.w.fields['fixture_verified'].setChecked(False)
        self.accept()
