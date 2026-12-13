from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QTableWidget,QTableWidgetItem,
    QComboBox,QLabel,QMessageBox,QDialogButtonBox)
from dataclasses import replace
from .widgets import button
from .protocols import plan


class SequenceEditor(QDialog):
    keys=('slots','start','end','rate','duration','interval','start_v','vertex1_v','vertex2_v','scan_rate','cycles')

    def __init__(self,parent,settings):
        super().__init__(parent)
        self.settings=settings
        self.setWindowTitle('Measurement sequence')
        self.resize(1190,520)
        layout=QVBoxLayout(self)
        note=QLabel('Steps run from top to bottom for each electrode. Use * for all, 1,3 for physical slots, #1,3 for positions within this batch, or @control for the control group. '
                    'Blank CV overrides use dashboard values. LSV uses start, end and rate. CA holds start potential. '
                    'CA and OCP use duration and interval. Remove all steps to return to dashboard CV.')
        note.setWordWrap(True)
        layout.addWidget(note)
        self.table=QTableWidget(0,3+len(self.keys))
        self.table.setHorizontalHeaderLabels(['Method','Slots','Start (V)','End (V)','Rate (V/s)','Duration (s)','Interval (s)','CV start (V)','CV high (V)','CV low (V)','CV rate (V/s)','CV cycles','Active','Matches'])
        self.table.horizontalHeader().setDefaultSectionSize(80)
        self.table.setColumnWidth(0,87)
        self.table.setColumnWidth(1,104)
        layout.addWidget(self.table)
        actions=QHBoxLayout()
        for name in ('CV','OCP','LSV','CA'):
            actions.addWidget(button('+ '+name,lambda checked=False,n=name:self.add({'method':n})))
        actions.addWidget(button('Remove selected',lambda:(self.table.removeRow(self.table.currentRow()),self.update_estimate())))
        actions.addWidget(button('↑ Up',lambda:self.reorder(-1)))
        actions.addWidget(button('↓ Down',lambda:self.reorder(1)))
        actions.addWidget(button('Duplicate',lambda:self.reorder(0)))
        actions.addWidget(button('Use batch positions',self.relative))
        layout.addLayout(actions)
        self.estimate=QLabel()
        layout.addWidget(self.estimate)
        buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        for row in settings.sequence: self.add(row)
        self.table.itemChanged.connect(self.update_estimate)
        self.update_estimate()

    def add(self,row):
        r=self.table.rowCount()
        self.table.insertRow(r)
        combo=QComboBox()
        combo.addItems(['CV','OCP','LSV','CA'])
        combo.setCurrentText(row['method'])
        self.table.setCellWidget(r,0,combo)
        for c,(key,value) in enumerate(zip(self.keys,('*',0,.5,.1,10,.1,'','','','','')),1):
            self.table.setItem(r,c,QTableWidgetItem(str(row.get(key,value))))
        from PySide6.QtCore import Qt
        enabled=QTableWidgetItem()
        enabled.setFlags(Qt.ItemFlag.ItemIsEnabled|Qt.ItemFlag.ItemIsUserCheckable|Qt.ItemFlag.ItemIsSelectable)
        enabled.setCheckState(Qt.CheckState.Checked if row.get('enabled',True) else Qt.CheckState.Unchecked)
        self.table.setItem(r,12,enabled)
        info=QTableWidgetItem()
        info.setFlags(Qt.ItemFlag.ItemIsEnabled|Qt.ItemFlag.ItemIsSelectable)
        self.table.setItem(r,13,info)
        def show_fields():
            from PySide6.QtCore import Qt
            from PySide6.QtGui import QColor
            fields={'OCP':[5,6],'CA':[2,5,6],'LSV':[2,3,4],'CV':[7,8,9,10,11]}
            row=self.table.indexAt(combo.pos()).row()
            if row<0 or self.table.cellWidget(row,0)!=combo:
                row=next(i for i in range(self.table.rowCount()) if self.table.cellWidget(i,0)==combo)
            self.table.blockSignals(True)
            for column in range(2,len(self.keys)+1):
                item=self.table.item(row,column)
                enabled=column in fields[combo.currentText()]
                item.setFlags((Qt.ItemFlag.ItemIsEnabled|Qt.ItemFlag.ItemIsEditable|Qt.ItemFlag.ItemIsSelectable) if enabled else Qt.ItemFlag.NoItemFlags)
                item.setBackground(QColor('#ffffff' if enabled else '#edf2f5'))
                item.setForeground(QColor('#233f50' if enabled else '#edf2f5'))
            self.table.blockSignals(False)
        show_fields()
        combo.currentIndexChanged.connect(show_fields)
        combo.currentIndexChanged.connect(self.update_estimate)
        self.update_estimate()

    def relative(self):
        for r in range(self.table.rowCount()):
            item=self.table.item(r,1)
            if item.text().strip() and item.text().strip()[0].isdigit():
                item.setText('#'+item.text().strip())

    def reorder(self,direction):
        r=self.table.currentRow()
        self.update_estimate()
        dest=r+direction
        if r<0 or dest<0 or dest>=len(self.rows):return
        rows=self.rows.copy()
        if direction==0:
            dest=r+1
            rows.insert(dest,rows[r].copy())
        else:rows[r],rows[dest]=rows[dest],rows[r]
        self.table.setRowCount(0)
        for row in rows:self.add(row)
        self.table.setCurrentCell(dest,1)
        self.update_estimate()

    def update_estimate(self):
        try:
            self.rows=[dict(method=self.table.cellWidget(r,0).currentText(),
                        **{key:self.table.item(r,c).text().strip() for c,key in enumerate(self.keys,1)})
                       for r in range(self.table.rowCount())]
            from PySide6.QtCore import Qt,QSignalBlocker
            with QSignalBlocker(self.table):
                for i,row in enumerate(self.rows):
                    if self.table.item(i,12).checkState()!=Qt.CheckState.Checked:row['enabled']=False
                    self.table.item(i,13).setText('—')
                preview=plan(replace(self.settings,sequence=self.rows))
                for i,targets in enumerate(preview['matches']):
                    item=self.table.item(i,13)
                    item.setText(str(len(targets)) if self.rows[i].get('enabled',True) else 'Off')
                    item.setToolTip(', '.join(self.settings.address(x) for x in targets))
            warning='   ·   Unused rows '+str(preview['unused']) if preview['unused'] else ''
            self.estimate.setText(f"{preview['count']} traces  ·  {preview['seconds']:.1f} s acquisition only"+warning)
            return True
        except (ValueError,TypeError,AttributeError,ZeroDivisionError) as exc:
            self.estimate.setText(str(exc))
            return False

    def accept(self):
        if self.update_estimate(): super().accept()
        else: QMessageBox.warning(self,'Check protocol',self.estimate.text())

def review(parent,s,preview):
    """Explicit decisions only. Rebase relative to the intended pattern before execution."""
    dialog=QDialog(parent)
    dialog.setWindowTitle('Review sample assignments')
    dialog.resize(780,450)
    layout=QVBoxLayout(dialog)
    label=QLabel(f"{preview['count']} traces  ·  {preview['seconds']:.1f} s acquisition  ·  {s.rinse_dips} dips per sample")
    layout.addWidget(label)
    grid=QTableWidget(len(preview['details']),5)
    grid.setHorizontalHeaderLabels(['Slot','Sample ID','Group','Ordered methods','Seconds'])
    grid.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
    grid.horizontalHeader().setStretchLastSection(True)
    grid.setColumnWidth(3,260)
    for i,r in enumerate(preview['details']):
        for j,v in enumerate([r['address'],r['sample'].get('id',''),r['sample'].get('group',''),
                              ' → '.join(r['methods']),f"{r['seconds']:.1f}"]):
            item=QTableWidgetItem(v)
            item.setToolTip(v)
            grid.setItem(i,j,item)
    layout.addWidget(grid)
    buttons=QHBoxLayout()
    if preview['unused']:
        txt=QLabel('No selected samples match rows '+', '.join(str(i)+' ('+s.sequence[i-1]['method']+')' for i in preview['unused'])+'. Review the selectors before proceeding.')
        txt.setStyleSheet('color:#a0390f;font-weight:600')
        txt.setWordWrap(True)
        layout.addWidget(txt)
    buttons.addWidget(button('Edit protocol',lambda:dialog.done(2)))
    buttons.addStretch()
    buttons.addWidget(button('Close',dialog.reject))
    layout.addLayout(buttons)
    if dialog.exec()==2:parent.edit_sequence()
