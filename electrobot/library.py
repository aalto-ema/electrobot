"""Portable, typed station, protocol and batch files. Runs retain complete snapshots."""
from dataclasses import asdict,replace
import json
from pathlib import Path
from .config import Settings

PROTOCOL=set('sequence technique duration_s interval_s start_v vertex1_v vertex2_v end_v scan_rate step_v cycles current_range_ua reference_label settle rinse_dips rinse_dwell ocp_check ocp_min ocp_max ocp_span camera_check'.split())
BATCH={'first_electrode','electrodes','run_name','order','samples'}
SESSION={'mode','calibrated','fixture_verified','simulation_speed'}
GROUPS={'Station':set(asdict(Settings()))-PROTOCOL-BATCH-SESSION,'Protocol':PROTOCOL,'Batch':BATCH}

def export_part(settings,kind):
    values=asdict(settings)
    return dict(format='electrobot-part-v1',kind=kind,values={k:values[k] for k in sorted(GROUPS[kind])})

def merge(settings,part):
    if not isinstance(part,dict) or part.get('format')!='electrobot-part-v1':
        raise ValueError('For a full snapshot use Settings → Load configuration.')
    kind=part['kind']
    values=part['values']
    if kind not in GROUPS or not isinstance(values,dict) or values.keys()!=GROUPS[kind]:
        raise ValueError('Unexpected fields or profile type.')
    before=asdict(settings)
    changes=[]
    defaults=asdict(Settings())
    for key,v in values.items():
        old=before[key]
        if type(v)!=type(defaults[key]) and not (type(v) in (float,int) and type(defaults[key])==float):
            raise ValueError('Unexpected value for '+key)
        if old!=v: changes.append(f'{key}   {str(old)[:45]} → {str(v)[:45]}')
    candidate=replace(settings,**values)
    if kind=='Station':
        candidate=replace(candidate,calibrated=False,fixture_verified=False)
    return candidate.validate(),changes

def manage(window,root):
    from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QLabel,QComboBox,
        QListWidget,QPushButton,QFileDialog,QMessageBox,QPlainTextEdit)
    folder=Path(root)/'library'
    dialog=QDialog(window)
    dialog.setWindowTitle('Station, protocol and batch library')
    dialog.resize(660,500)
    box=QVBoxLayout(dialog)
    kind=QComboBox()
    kind.addItems(GROUPS)
    box.addWidget(kind)
    hint=QLabel()
    hint.setWordWrap(True)
    box.addWidget(hint)
    files=QListWidget()
    box.addWidget(files)
    preview=QPlainTextEdit()
    preview.setReadOnly(True)
    box.addWidget(preview)
    row=QHBoxLayout()
    box.addLayout(row)
    def action(label,fn):
        b=QPushButton(label)
        b.clicked.connect(fn)
        row.addWidget(b)
        return b
    def reload():
        hint.setText(dict(Station='Hardware, platform, camera reference and taught poses. Loading clears both readiness checks.',
            Protocol='Technique rows, voltages, range, quality rules, settling and rinse. Keeps the current station and samples.',
            Batch='Run name, selected slots, order and sample metadata. Keeps the method and station.')[kind.currentText()])
        files.clear()
        preview.clear()
        use.setEnabled(False)
        for f in sorted((folder/kind.currentText()).glob('*.json')):
            files.addItem(f.name)
    def inspect(path):
        use.setEnabled(False)
        try:
            part=json.loads(Path(path).read_text(encoding='utf-8'))
            updated,changes=merge(window.read_settings(False),part)
            if part['kind']!=kind.currentText(): raise ValueError('Select '+part['kind']+' first.')
            dialog.candidate=updated
            preview.setPlainText(Path(path).name+'\n'+'\n'.join(changes or ['No field differences.']))
            use.setEnabled(True)
        except Exception as exc: preview.setPlainText(str(exc))
    def save():
        try:
            current=window.read_settings()
            dest=folder/kind.currentText()
            dest.mkdir(parents=True,exist_ok=True)
            name,_=QFileDialog.getSaveFileName(dialog,'Save '+kind.currentText(),str(dest/'New profile.json'),'JSON (*.json)')
            if not name:return
            path=Path(name)
            tmp=path.with_suffix('.json.tmp')
            tmp.write_text(json.dumps(export_part(current,kind.currentText()),indent=2),encoding='utf-8')
            tmp.replace(path)
            reload()
            inspect(path)
        except Exception as exc: QMessageBox.warning(dialog,'Cannot save',str(exc))
    def browse():
        name,_=QFileDialog.getOpenFileName(dialog,'Choose '+kind.currentText(),str(folder),'JSON (*.json)')
        if name:inspect(name)
    def apply():
        try:
            window.apply_settings(dialog.candidate)
            dialog.accept()
            window.statusBar().showMessage(kind.currentText()+' applied. Review the selected batch and save configuration to persist.')
        except Exception as exc:QMessageBox.warning(dialog,'Cannot apply',str(exc))
    action('Save current as…',save)
    action('Browse…',browse)
    use=action('Apply selected',apply)
    action('Close',dialog.reject)
    kind.currentTextChanged.connect(reload)
    files.currentTextChanged.connect(lambda t:inspect(folder/kind.currentText()/t) if t else None)
    reload()
    dialog.exec()
