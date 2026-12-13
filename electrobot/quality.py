"""Operator-calibrated optical and electrochemical screening checks."""
import time
from threading import Lock


class FrameBuffer:
    def __init__(self):
        self.lock=Lock()
        self.latest=None

    def put(self,image):
        with self.lock:
            self.latest=(time.monotonic(),image.copy()) if image is not None else None

    def capture(self,control):
        start=time.monotonic()
        while time.monotonic()-start<3:
            control.check()
            with self.lock:
                if self.latest and self.latest[0]>start:
                    return self.latest[1]
            control.wait(.05)
        raise RuntimeError('No fresh camera frame for pickup verification')


def suggest_limit(good,empty):
    if good and empty and max(good)<min(empty):
        middle=round((max(good)+min(empty))/2,2)
        if max(good)<=middle<min(empty):return middle

def score(image,reference,roi=None):
    from PySide6.QtGui import QImage
    import numpy as np
    def crop(frame):
        if frame.isNull(): raise ValueError('Missing reference image')
        x,y,w,h=roi or [1/3]*4
        rect=frame.copy(int(x*frame.width()),int(y*frame.height()),max(1,int(w*frame.width())),max(1,int(h*frame.height())))
        gray=rect.scaled(96,96).convertToFormat(QImage.Format.Format_Grayscale8)
        return np.frombuffer(gray.constBits(),dtype=np.uint8).astype(float)
    return float(np.abs(crop(image)-crop(reference if isinstance(reference,QImage) else QImage(reference))).mean())


def check_ocp(values,s):
    if len(values)<3: raise RuntimeError('OCP QC needs at least three readings')
    tail=values[-max(3,len(values)//3):]
    if min(tail)<s.ocp_min or max(tail)>s.ocp_max or max(tail)-min(tail)>s.ocp_span:
        raise RuntimeError('OCP outside configured stability or potential limits. Inspect contact and cell.')
