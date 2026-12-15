"""Review a journal without issuing any device commands."""
from dataclasses import replace
import json
import logging
from .config import Settings
from .library import GROUPS
from .protocols import plan
from .records import read_events, read_summary


def outstanding(s,events):
    done={row['electrode'] for row in events if row['state']=='done' and row.get('location')=='rack'}
    return [i for i in s.slots() if i not in done]


def draft(current,source,events,remaining):
    order=outstanding(source,events) if remaining else source.slots()
    if not order:raise ValueError('All returns were recorded.')
    keys=GROUPS['Protocol']|GROUPS['Batch']
    values={k:getattr(source,k) for k in keys}
    if remaining and source.sequence:
        # Keep queue-relative selectors tied to their original physical samples.
        rows=[]
        for row,targets in zip(source.sequence,plan(source)['matches']):
            subset=[str(i) for i in targets if i in order]
            if subset:rows.append(dict(row,slots=','.join(subset)))
        values['sequence']=rows
    values.update(run_name=source.run_name+(' · remaining' if remaining else ' · copy'),
                  order=order,first_electrode=order[0],electrodes=len(order))
    if current.mode=='hardware':
        values.update(calibrated=False,fixture_verified=False)
    return replace(current,**values).validate()


def review(w,folder):
    from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QLabel,QMessageBox,
                                   QPlainTextEdit,QTabWidget,QListWidget)
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QPixmap
    from .widgets import button
    dialog=QDialog(w)
    dialog.setWindowTitle('Run review and recovery')
    dialog.resize(910,570)
    layout=QVBoxLayout(dialog)
    tabs=QTabWidget()
    marker=folder.parent/'recovery.json'
    summary=read_summary(folder)
    events=read_events(folder)
    source=Settings(**json.loads((folder/'settings.json').read_text(encoding="utf-8"))).validate()
    attachments = {}
    diagnostics = {}
    for title, name in [('Diagnostics','robot-diagnostics.json'),('Timing','timing.json')]:
        path = folder / name
        if not path.exists():
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                raise ValueError("Expected a JSON object")
            if name == 'timing.json':
                from .timing import report
                attachments[title] = report(data, source)
            else:
                diagnostics = data
                attachments[title] = json.dumps(data, indent=2)
        except (OSError, ValueError, TypeError, KeyError, AttributeError, IndexError, OverflowError):
            logging.getLogger(__name__).warning("Cannot display %s", path, exc_info=True)
            attachments[title] = f"Could not read {name}. Check the original file and application log."
    todo=outstanding(source,events)
    last=events[-1] if events else {}
    address=lambda i:source.address(i) if i else '—'
    state=summary.get('status','incomplete')
    layout.addWidget(QLabel(f'{folder.name}   ·   {source.mode}   ·   {state}   ·   {len(source.slots())-len(todo)} / {source.electrodes} returns recorded'))
    layout.addWidget(QLabel(f"Last slot {address(last.get('electrode'))}    ·    Last commanded location {last.get('location','unknown')}    ·    Verify physically before motion."))
    layout.addWidget(tabs)
    def page(title,text):
        box=QPlainTextEdit()
        box.setReadOnly(True)
        box.setPlainText(text)
        tabs.addTab(box,title)
    issues=[r['detail'] for r in events if r['state'] in ('failed','stopped','cleanup_error','vision','qc')]
    notice=''
    if marker.exists():
        notice='Unresolved hardware record (may be from another run)\n'+marker.read_text()+'\n\n'
    if source.mode=='hardware' and diagnostics.get('stationary_rejection') and not marker.exists():
        notice+='Stationary target rejection. Inspect the requested pose, correct the layout and recheck the route. Verify current homing status in Manual robot.\n\n'
    elif source.mode=='hardware' and (state!='completed' or marker.exists()):
        notice+='Inspect the cell, gripper and rack. Verify cell off and secure the electrode. Resolve alarms in Manual robot. Home when required after inspection. Recheck the fixture before a new run.\n\n'
    page('Run status',notice+'Outstanding   '+(', '.join(map(address,todo)) or 'None')+
         '\n\n'+('\n'.join(reversed(issues)) or 'No quality or failure events recorded.'))
    page('Timeline','\n'.join(f"{r['time'][11:19]}   {address(r.get('electrode'))}   {r['state']}   {r['detail']}" for r in events))
    for title, text in attachments.items():
        page(title, text)
    photos=sorted(folder.glob('WE-*.png'))
    if photos:
        panel=QDialog(dialog,Qt.WindowType.Widget)
        box=QHBoxLayout(panel)
        names=QListWidget()
        names.addItems([p.name for p in photos])
        view=QLabel()
        box.addWidget(names)
        box.addWidget(view,1)
        names.currentRowChanged.connect(lambda i:view.setPixmap(QPixmap(str(photos[i])).scaled(540,335,Qt.KeepAspectRatio,Qt.SmoothTransformation)))
        names.setCurrentRow(0)
        tabs.addTab(panel,'Photos')
    if summary.get('measurements'):
        records=QListWidget()
        tabs.addTab(records,'Traces · open in Research')
        for stem,r in summary['measurements'].items():
            records.addItem(f"{stem}   ·   {r['points']} points   ·   "+('Complete' if r['completed'] else 'Partial'))
        def open_trace(item):
            w.history.trace=item.text().split('   ·')[0]
            w.history.target=folder.name
            dialog.accept()
            w.nav.setCurrentRow(3)
            w.history.refresh()
        records.itemActivated.connect(open_trace)
    actions=QHBoxLayout()
    layout.addLayout(actions)
    def prepare(remaining):
        if w.busy:return
        try:
            candidate=draft(w.read_settings(False),source,events,remaining)
            msg=('Copy samples and protocol onto the CURRENT station and mode? Check addresses, physical samples and calibration. '
                 'Each selected sample starts its entire protocol again, including any previously measured steps. No movement will occur.')
            if QMessageBox.question(dialog,'Prepare new batch',msg,QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:return
            w.apply_settings(candidate)
            w.nav.setCurrentRow(0)
            dialog.accept()
            w.review_batch()
        except Exception as exc:QMessageBox.warning(dialog,'Check batch',str(exc))
    if marker.exists():actions.addWidget(button('Confirm physical recovery…',lambda:(w.recover_location(),dialog.reject())))
    else:
        actions.addWidget(button('Duplicate batch',lambda:prepare(False)))
        if todo:actions.addWidget(button('Prepare remaining…',lambda:prepare(True),True))
    actions.addStretch()
    actions.addWidget(button('Close',dialog.accept))
    dialog.exec()


def station_revision(s):
    from .library import export_part
    import hashlib
    values=export_part(s,'Station')['values']
    payload=json.dumps(values,sort_keys=True,separators=(',',':'))
    return hashlib.sha256(payload.encode()).hexdigest()[:10]


def rehearsal_evidence(root,s,pose):
    """Previous evidence never changes readiness or authorizes hardware."""
    from .library import export_part
    for path in sorted(root.glob('*/summary.json'),reverse=True):
        try:
            record=json.loads(path.read_text())
            if (record.get('mode'),record.get('run_type'),record.get('status'))!=(s.mode,'robot_rehearsal','completed'):
                continue
            old=Settings(**json.loads((path.parent/'settings.json').read_text()))
            before=export_part(old,'Station')['values']
            now=export_part(s,'Station')['values']
            changes=[k for k in before if before[k]!=now[k]]
            if old.slots()!=s.slots():changes.append('selected slots or order')
            if old.rinse_dips!=s.rinse_dips:changes.append('rinse dips')
            if old.settle!=s.settle or old.rinse_dwell!=s.rinse_dwell:changes.append('handling times')
            origin=record.get('start_pose')
            if not origin or not pose:changes.append('starting pose unverified')
            elif any(pose[k]!=origin[k] for k in 'xyzr'):changes.append('starting pose')
            return f"Last completed {s.mode} rehearsal   ·   {path.parent.name}\n"+(
                'Changed or unknown   ·   '+', '.join(changes) if changes else
                'Same recorded station, order, handling and start pose. Recheck current hardware.')
        except (ValueError,OSError,TypeError,KeyError,AttributeError):continue
    return 'No completed rehearsal in this mode.'


def show_readiness(w,root):
    from PySide6.QtWidgets import QDialog,QVBoxLayout,QLabel,QHBoxLayout
    from .widgets import button
    s=w.read_settings(False)
    dlg=QDialog(w)
    dlg.setWindowTitle('Review session readiness')
    dlg.resize(680,460)
    box=QVBoxLayout(dlg)
    def line(msg):
        label=QLabel(msg)
        label.setWordWrap(True)
        box.addWidget(label)
    line(f'{s.mode.upper()}    ·    Station {station_revision(s)}    ·    {len(s.slots())} selected')
    line(rehearsal_evidence(root,s,w.current_pose))
    model=w.platform_editor.review
    line(model['message'] if model else 'Modular layout preview pending or unavailable.')
    line('Controller   ·   '+w.robot_diagnostics.get('preflight','Unchecked')+
         '\nPhysical verification   ·   '+('Operator confirmed' if s.calibrated and s.fixture_verified else 'Unconfirmed'))
    issues=w.blockers()
    if not w.device_state.get('potentiostat'):issues.append('Connect potentiostat for measurements only')
    if not w.plan:issues.append('Check protocol assignments')
    if not issues:line('Ready for preflight. Verify physical clearance before starting.')
    def go(msg):
        dlg.accept()
        if 'diagnostic' in msg:w.show_robot_diagnostics()
        elif 'unresolved' in msg:w.run_review()
        elif 'protocol' in msg:w.edit_sequence()
        elif 'Connect' in msg:w.nav.setCurrentRow(0)
        elif 'Calibration' in msg:
            w.nav.setCurrentRow(2)
            w.settings_tabs.setCurrentIndex(1)
            w.robot_sections.setCurrentIndex(3)
        elif 'robot' in msg or 'release' in msg or 'alarm' in msg:w.nav.setCurrentRow(1)
        else:
            w.nav.setCurrentRow(2)
            w.settings_tabs.setCurrentIndex(0 if s.platform else 1)
    for msg in issues[:7]:
        row=QHBoxLayout()
        label=QLabel(msg)
        label.setWordWrap(True)
        row.addWidget(label,1)
        row.addWidget(button('Open',lambda checked=False,m=msg:go(m)))
        box.addLayout(row)
    if len(issues)>7:line(f'{len(issues)-7} more issues in Settings.')
    box.addStretch()
    box.addWidget(button('Close',dlg.accept))
    dlg.exec()
