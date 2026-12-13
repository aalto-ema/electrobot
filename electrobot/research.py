"""Rebuildable local run index. Raw CSV and settings remain authoritative."""
import csv
import hashlib
import html
import json
import math
import sqlite3
from pathlib import Path
from PySide6.QtCore import QThread,Signal
from PySide6.QtWidgets import (QWidget,QVBoxLayout,QHBoxLayout,QComboBox,QTableWidget,
    QTableWidgetItem,QLabel,QAbstractItemView,QMessageBox,QDoubleSpinBox,QFileDialog)
from .widgets import Plot,button,envelope

HEADERS=['Trace','Method','Points','Min I (µA)','Max I (µA)','E at max I (V)',
         'Final E (V)','Net Q (µC)','Max j (mA/cm²)','Record','ID','Group','Area (cm²)']


def index_runs(root):
    root.mkdir(exist_ok=True,parents=True)
    db=sqlite3.connect(root/'index.sqlite')
    try:
        with db:
            db.execute('CREATE TABLE IF NOT EXISTS runs (folder TEXT PRIMARY KEY, name TEXT, mode TEXT, status TEXT, kind TEXT)')
            db.execute('DELETE FROM runs')
            for path in root.glob('*/settings.json'):
                folder=path.parent
                try:
                    settings=json.loads(path.read_text())
                    summary=folder/'summary.json'
                    data=json.loads(summary.read_text()) if summary.exists() else {}
                    row=(folder.name,settings.get('run_name',''),settings.get('mode','unknown'),
                         data.get('status','incomplete'),data.get('run_type','unknown'))
                    db.execute('INSERT INTO runs VALUES (?,?,?,?,?)',tuple(map(str,row)))
                except (OSError,ValueError,AttributeError): continue
        return db.execute('SELECT * FROM runs ORDER BY folder DESC').fetchall()
    finally: db.close()


def analyse(path,area,record):
    series=[]
    previous=None
    low=high=peak=None
    charge=0.
    count=0
    with path.open(newline='') as f:
        for row in csv.DictReader(f):
            method=row.get('technique','CV')
            t,e=float(row['time_s']),float(row['potential_V'])
            i=None if method=='OCP' else float(row['current_uA'])
            if not all(math.isfinite(x) for x in (t,e,i) if x is not None):
                raise ValueError('Non-finite data')
            if previous and t<previous[0]: raise ValueError('Time reversed')
            if i is not None:
                if high is None or i>high: high,peak=i,e
                low=i if low is None else min(low,i)
                if previous: charge+=(t-previous[0])*(i+previous[1])/2
            previous=t,i
            series.append((t if method in ('CA','OCP') else e,e if method=='OCP' else i))
            count+=1
            if len(series)>6000: series=envelope(series,2000)
    if not count: raise ValueError('No samples')
    state='Complete' if record.get('completed') and record.get('points')==count else 'Partial or unverified'
    values=[path.stem,method,count,low,high,peak,e,charge if i is not None and count>1 else None,
            high/(1000*area) if area and high is not None else None,state]
    return ['—' if v is None else f'{v:.6g}' if isinstance(v,float) else str(v) for v in values],series


class Reader(QThread):
    ready=Signal(object)
    failed=Signal(str)
    def __init__(self,parent,folder,area):
        super().__init__(parent)
        self.folder=folder
        self.area=area

    def run(self):
        try:
            if self.folder is None:
                self.ready.emit(index_runs(self.parent().root))
                return
            summary=self.folder/'summary.json'
            records=json.loads(summary.read_text()).get('measurements',{}) if summary.exists() else {}
            metadata=json.loads((self.folder/"settings.json").read_text()).get("samples",{})
            rows=[]
            for path in sorted(self.folder.glob('electrode-*.csv')):
                if self.isInterruptionRequested(): return
                try:
                    record=records.get(path.stem,{})
                    sample=metadata.get(str(record.get('slot')),{})
                    area=self.area or float(sample.get('area') or 0)
                    values,points=analyse(path,area,record)
                    rows.append((values+[sample.get('id',''),sample.get('group',''),str(area or '—')],points))
                except (ValueError,KeyError,TypeError,csv.Error) as exc:
                    rows.append(([path.stem,'—','0']+['—']*6+[str(exc)],[]))
            self.ready.emit(rows)
        except Exception as exc: self.failed.emit(str(exc))


class History(QWidget):
    def __init__(self,root):
        super().__init__()
        self.root=root
        self.reader=None
        self.target=None
        self.trace=None
        self.rows=[]
        layout=QVBoxLayout(self)
        bar=QHBoxLayout()
        self.runs=QComboBox()
        self.runs.setMinimumContentsLength(26)
        self.runs.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        bar.addWidget(self.runs,1)
        bar.addWidget(button('Refresh',self.refresh))
        bar.addWidget(QLabel('Area (cm²)'))
        self.area=QDoubleSpinBox()
        self.area.setDecimals(5)
        self.area.setRange(0,10000)
        self.area.setSpecialValueText('Sample')
        bar.addWidget(self.area)
        bar.addWidget(button('Analyse',self.load))
        self.export=button('Export report',self.report)
        bar.addWidget(self.export)
        bar.addWidget(button('Run review',self.review))
        bar.addWidget(button('Compare…',self.compare,True))
        layout.addLayout(bar)
        self.note=QLabel('Refresh to index local runs. Select a row to inspect a trace.')
        self.note.setWordWrap(True)
        layout.addWidget(self.note)
        self.table=QTableWidget(0,len(HEADERS))
        self.table.setHorizontalHeaderLabels(HEADERS)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        layout.addWidget(self.table)
        self.plot=Plot()
        layout.addWidget(self.plot)
        self.table.currentCellChanged.connect(self.display)
        self.runs.currentIndexChanged.connect(self.clear)
        self.area.valueChanged.connect(self.clear)
        self.clear()

    def clear(self):
        self.rows=[]
        self.table.setRowCount(0)
        self.plot.clear()
        self.export.setEnabled(False)
        self.note.setText('Select Analyse to compute metrics from the raw CSV files.')

    def compare(self):
        from .analysis_ui import Compare
        if getattr(self.window(),'busy',False):
            self.note.setText('Finish device activity before opening comparisons.')
        elif self.runs.currentData():Compare(self).exec()

    def review(self):
        if self.runs.currentData():
            self.window().run_review(self.root/self.runs.currentData()[0])
    def refresh(self):
        self.start(None)

    def load(self):
        if self.runs.currentData(): self.start(self.root/self.runs.currentData()[0])

    def start(self,folder):
        if self.reader and self.reader.isRunning(): return
        self.clear()
        self.setEnabled(False)
        self.note.setText('Reading local records…')
        self.reader=Reader(self,folder,self.area.value())
        self.reader.ready.connect(self.populate)
        self.reader.failed.connect(self.note.setText)
        self.reader.finished.connect(self.finished)
        self.reader.start()

    def finished(self):
        self.setEnabled(not getattr(self.window(),"busy",False))
        if self.target and self.reader.folder is None:
            target,self.target=self.target,None
            for i in range(self.runs.count()):
                if self.runs.itemData(i)[0]==target:
                    self.runs.setCurrentIndex(i)
                    self.load()
                    break

    def populate(self,rows):
        if self.reader.folder is None:
            self.runs.clear()
            for row in rows: self.runs.addItem(' · '.join(row),row)
            self.note.setText(f'{len(rows)} runs indexed. Choose a run and select Analyse.')
            return
        self.rows=rows
        self.table.setRowCount(len(rows))
        for r,(values,_) in enumerate(rows):
            for c,value in enumerate(values): self.table.setItem(r,c,QTableWidgetItem(value))
        self.table.resizeColumnsToContents()
        self.export.setEnabled(bool(rows))
        self.note.setText('Net charge uses stored time, including nominal sweep times. Verify completion before comparison.' if rows else 'No traces recorded for this run.')
        if rows:
            index=next((i for i,(v,_) in enumerate(rows) if v[0]==self.trace),0)
            self.table.setCurrentCell(index,0)
        self.trace=None

    def display(self,row,*args):
        self.plot.clear()
        if 0<=row<len(self.rows):
            values,series=self.rows[row]
            self.plot.synthetic=self.runs.currentData()[2]=='simulation'
            self.plot.technique=values[1]
            for x,y in series: self.plot.add(1,0,x,y)

    def report(self):
        name,_=QFileDialog.getSaveFileName(self,'Save screening report','screening.html','HTML (*.html)')
        if not name: return
        try:
            def table_row(values):
                return '<tr>'+''.join('<td>'+html.escape(v)+'</td>' for v in values)+'</tr>'
            settings=(self.reader.folder/'settings.json').read_bytes()
            Path(name).write_text('<!doctype html><meta charset="utf-8"><style>body{font:15px system-ui;margin:4%}td{padding:9px;border-bottom:1px solid #ccc}tr:first-child{background:#d7eee9}</style>'
                +'<h1>Electrobot screening</h1><p>'+html.escape(self.runs.currentText())+'</p>'
                +f'<p>Area (cm²) {self.area.text()} · {html.escape(self.note.text())}</p><table>'
                +table_row(HEADERS)+''.join(table_row(v) for v,_ in self.rows)+'</table>'
                +'<p>Settings SHA-256 '+hashlib.sha256(settings).hexdigest()+'</p><details><summary>Run configuration</summary><pre>'
                +html.escape(settings.decode())+'</pre></details>',encoding='utf-8')
        except OSError as exc: QMessageBox.warning(self,'Export failed',str(exc))
