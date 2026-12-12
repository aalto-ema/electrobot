from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QTableWidget,QTableWidgetItem,
    QComboBox,QLabel,QMessageBox,QDialogButtonBox)
from dataclasses import replace
from .widgets import button
from .protocols import methods


class SequenceEditor(QDialog):
    keys=('slots','start','end','rate','duration','interval','start_v','vertex1_v','vertex2_v','scan_rate','cycles')

    def __init__(self,parent,settings):
        super().__init__(parent)
        self.settings=settings
        self.setWindowTitle('Measurement sequence')
        self.resize(1150,480)
        layout=QVBoxLayout(self)
        note=QLabel('Steps run from top to bottom for each electrode. Use * for all slots or a comma-separated list. '
                    'Blank CV overrides use dashboard values. LSV uses start, end and rate. CA holds start potential. '
                    'CA and OCP use duration and interval. Remove all steps to return to dashboard CV.')
        note.setWordWrap(True)
        layout.addWidget(note)
        self.table=QTableWidget(0,1+len(self.keys))
        self.table.setHorizontalHeaderLabels(['Method','Slots','Start (V)','End (V)','Rate (V/s)','Duration (s)','Interval (s)','CV start (V)','CV high (V)','CV low (V)','CV rate (V/s)','CV cycles'])
        self.table.horizontalHeader().setDefaultSectionSize(91)
        layout.addWidget(self.table)
        actions=QHBoxLayout()
        for name in ('CV','OCP','LSV','CA'):
            actions.addWidget(button('+ '+name,lambda checked=False,n=name:self.add({'method':n})))
        actions.addWidget(button('Remove selected',lambda:(self.table.removeRow(self.table.currentRow()),self.update_estimate())))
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

    def update_estimate(self):
        try:
            self.rows=[dict(method=self.table.cellWidget(r,0).currentText(),
                        **{key:self.table.item(r,c).text().strip() for c,key in enumerate(self.keys,1)})
                       for r in range(self.table.rowCount())]
            s=replace(self.settings,sequence=self.rows)
            total=sum(m.potential_points()[-1][0] for i in range(s.first_electrode,s.first_electrode+s.electrodes)
                      for m in methods(s,i))
            self.estimate.setText(f'Nominal acquisition · {total:.1f} s excluding transfers, settling and rinsing')
            return True
        except (ValueError,TypeError,AttributeError,ZeroDivisionError) as exc:
            self.estimate.setText(str(exc))
            return False

    def accept(self):
        if self.update_estimate(): super().accept()
        else: QMessageBox.warning(self,'Check protocol',self.estimate.text())
