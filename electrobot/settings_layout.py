"""Compact layouts scoped to the Settings page."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QScrollArea,
    QTabWidget, QSplitter, QGroupBox, QGridLayout, QLabel, QFormLayout)

STYLE = """
QWidget#settingsPage QGroupBox { margin-top: 9px; border-radius: 8px; }
QWidget#settingsPage QGroupBox::title { left: 10px; }
QWidget#settingsPage QSpinBox, QWidget#settingsPage QDoubleSpinBox,
QWidget#settingsPage QLineEdit, QWidget#settingsPage QComboBox { padding: 3px 6px; }
QWidget#settingsPage QPushButton { padding: 6px 12px; }
QWidget#settingsPage QTabWidget::pane { border: none; }
QWidget#settingsPage QTabBar::tab { background: #eaf0f4; padding: 7px 12px;
    color: #435d6b; border-bottom: 2px solid transparent; }
QWidget#settingsPage QTabBar::tab:selected { background: #e2f4ef;
    color: #086c62; border-bottom-color: #108879; }
QWidget#settingsPage QTabBar::tab:hover { background: #dcece9; }
QWidget#settingsPage QSplitter::handle:vertical { background: #d6e0e5; margin: 2px 0; }
"""


def section(tabs,title):
    scroll=QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QScrollArea.Shape.NoFrame)
    content=QWidget()
    layout=QVBoxLayout(content)
    layout.setContentsMargins(6,3,6,3)
    layout.setSpacing(6)
    layout.setAlignment(Qt.AlignmentFlag.AlignTop)
    scroll.setWidget(content)
    tabs.addTab(scroll,title)
    return layout


def diagram_page(tabs,title,diagram,feedback):
    page=QWidget()
    outer=QVBoxLayout(page)
    outer.setContentsMargins(4,6,4,0)
    outer.setSpacing(4)
    outer.addWidget(feedback)
    split=QSplitter(Qt.Orientation.Vertical)
    outer.addWidget(split,1)
    diagram.setMinimumHeight(225)
    split.addWidget(diagram)
    controls=QWidget()
    panel=QVBoxLayout(controls)
    panel.setContentsMargins(0,0,0,0)
    panel.setSpacing(5)
    sections=QTabWidget()
    sections.setMinimumHeight(165)
    panel.addWidget(sections)
    split.addWidget(controls)
    split.setChildrenCollapsible(False)
    split.setSizes([287,413])
    split.setStretchFactor(0,1)
    split.setStretchFactor(1,1)
    split.setHandleWidth(7)
    split.handle(1).setToolTip('Drag to resize the diagram and controls')
    tabs.addTab(page,title)
    return sections,panel


def line(*widgets):
    row=QHBoxLayout()
    row.setSpacing(8)
    for widget in widgets: row.addWidget(widget)
    row.addStretch()
    return row


def columns(layout,*widgets):
    row=QHBoxLayout()
    row.setSpacing(12)
    for widget in widgets: row.addWidget(widget,1,Qt.AlignmentFlag.AlignTop)
    layout.addLayout(row)


def matrix(window,title,headers,rows):
    group=QGroupBox(title)
    grid=QGridLayout(group)
    grid.setContentsMargins(14,19,14,10)
    grid.setSpacing(4)
    for col,name in enumerate(headers,1):
        grid.addWidget(QLabel(name),0,col)
    for row,(label,items) in enumerate(rows,1):
        grid.addWidget(QLabel(label),row,0)
        for col,(key,low,high) in enumerate(items,1):
            field=window.field(None,key,f'{label} {headers[col-1]}',low,high)
            grid.addWidget(field,row,col)
    grid.setColumnStretch(len(headers)+1,1)
    return group


def pairs(window,title,items):
    """Two equal columns of labelled controls, filled top to bottom."""
    group=QGroupBox(title)
    row=QHBoxLayout(group)
    row.setContentsMargins(14,20,14,10)
    half=(len(items)+1)//2
    for part in (items[:half],items[half:]):
        form=QFormLayout()
        form.setVerticalSpacing(5)
        form.setHorizontalSpacing(10)
        for item in part: window.field(form,*item)
        row.addLayout(form,1)
    return group
