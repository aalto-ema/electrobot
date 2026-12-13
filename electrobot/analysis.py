"""Reproducible, exploratory trace comparisons on original sampling grids."""
import csv
import json
from dataclasses import dataclass
import numpy as np
from .config import Settings
from .protocols import methods


@dataclass(frozen=True)
class Options:
    scale:str='µA'
    branch:str='Whole trace'
    low:float=-3.
    high:float=3.
    threshold:float=10.
    equilibrium:float=0.


def descriptors(folder):
    summary=folder/'summary.json'
    if not summary.exists():return
    s=Settings(**json.loads((folder/'settings.json').read_text()))
    data=json.loads(summary.read_text())
    for name,r in sorted(data.get('measurements',{}).items()):
        path=folder/(name+'.csv')
        if not (r.get('completed') and path.is_file() and path.parent==folder):continue
        slot=r['slot']
        index=int(name.split('-')[2]) if s.sequence else 1
        method=list(methods(s,slot))[index-1]
        params=tuple(getattr(method,key) for key in ('technique','start_v','end_v','vertex1_v','vertex2_v',
                     'scan_rate','step_v','cycles','duration_s','interval_s','reference_label'))
        info=s.samples.get(str(slot),{})
        yield dict(run=folder.name,mode=s.mode,status=data['status'],slot=slot,address=s.address(slot),
                   id=info.get('id',''),material=info.get('material',''),group=info.get('group',''),
                   replicate=info.get('replicate',''),area=info.get('area',''),mass=info.get('mass',''),
                   step=index,method=r['method'],reference=s.reference_label,trace=name,
                   _path=path,_points=r['points'],_xy=s.rack_pose(slot)[:2],_protocol=params)


def sweep(e,direction):
    # Return one contiguous cycle leg in acquisition order, including the vertex.
    signs=np.sign(np.diff(e))
    starts=np.flatnonzero(signs==direction)
    if not len(starts):raise ValueError('Selected sweep direction is absent')
    a=starts[0]
    ends=np.flatnonzero(signs[a:]!=direction)
    return slice(a,a+ends[0]+1 if len(ends) else len(e))


def evaluate(d,o):
    method=d['method']
    ocp=method=='OCP'
    scan=method in ('CV','LSV')
    if not scan and o.branch!='Whole trace':raise ValueError('Use Whole trace for time series')
    if ocp and o.scale!='µA':raise ValueError('OCP has no current to normalize')
    if not o.low<o.high:raise ValueError('Set an increasing potential window')
    with d['_path'].open(newline='') as f:
        rows=csv.DictReader(f)
        def values():
            for r in rows:
                if r['technique']!=method or r['synthetic']!=str(d['mode']=='simulation'):
                    raise ValueError('Trace metadata mismatch')
                yield float(r['time_s']),float(r['potential_V']),0. if ocp else float(r['current_uA'])
        a=np.array(list(values()),dtype=float)
    if len(a)!=d['_points'] or len(a)<2 or not np.isfinite(a).all() or np.any(np.diff(a[:,0])<0):
        raise ValueError('Check trace length, units and timestamps')
    t,e,i=a.T
    branch=o.branch!='Whole trace'
    if scan:
        leg=sweep(e,1 if o.branch=='First rising' else -1) if branch else slice(None)
        t,e,i=t[leg],e[leg],i[leg]
        use=(e>=o.low)&(e<=o.high)
        adjacent=use[1:]&use[:-1]
        if not adjacent.any():raise ValueError('Too few consecutive points in range')
    else:
        use=np.ones(len(e),dtype=bool)
        adjacent=use[1:]
    charge=float((np.diff(t)*(i[1:]+i[:-1])/2)[adjacent].sum())
    t,e,i=t[use],e[use],i[use]
    factor=1.
    if o.scale!='µA':
        key='area' if o.scale=='mA/cm²' else 'mass'
        factor=1000*float(d[key] or 0)
        if not np.isfinite(factor) or factor<=0:raise ValueError('Enter positive '+key+' for '+d['address'])
    x=e if scan else t
    y=e if ocp else i/factor
    metrics=dict(minimum=float(y.min()),maximum=float(y.max()),final=float(y[-1]))
    if not ocp:metrics.update(charge_uC=charge)
    if scan:
        metrics.update(E_min_V=float(e[y.argmin()]),E_max_V=float(e[y.argmax()]))
        if branch:
            hits=np.flatnonzero(np.abs(y)>=o.threshold)
            if len(hits) and hits[0]>0:metrics['onset_V']=float(e[hits[0]])
            if len(y)>=3 and (np.all(y>0) or np.all(y<0)):
                log=np.log10(abs(y))
                if np.ptp(log)>1e-8:
                    eta=(e-o.equilibrium)*1000
                    slope,intercept=np.polyfit(log,eta,1)
                    metrics.update(slope_mV_dec=float(slope),intercept_mV=float(intercept),
                                   R2=float(np.corrcoef(log,eta)[0,1]**2))
    return x,y,metrics


def compare(selected,o,average):
    if not selected:raise ValueError('Select traces to compare')
    if len({(d['mode'],d['method'],d['reference']) for d in selected})!=1:
        raise ValueError('Choose one mode, technique and reference label')
    groups={}
    for d in selected:
        key=d['group'] if average else (d['run'],d['trace'])
        if not key:raise ValueError('Assign sample groups before averaging')
        groups.setdefault(key,[]).append(d)
    for key,items in groups.items():
        metrics=[]
        for n,d in enumerate(items,1):
            x,y,m=evaluate(d,o)
            if n==1:
                grid=x
                mean=y.copy()
                ss=np.zeros_like(y)
            else:
                if (d['_protocol']!=items[0]['_protocol'] or d['step']!=items[0]['step']
                    or not np.array_equal(grid,x)):
                    raise ValueError('Group means require identical steps, protocols and sampling grids')
                delta=y-mean
                mean+=delta/n
                ss+=delta*(y-mean)
            metrics.append(m)
        yield items,grid,mean,np.sqrt(np.maximum(ss,0)/(n-1)) if n>1 else None,metrics
