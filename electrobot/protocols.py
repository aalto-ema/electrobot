"""Ordered methods. Empty schedules retain the single dashboard CV."""
from dataclasses import replace
import math


def methods(s,slot):
    if not isinstance(s.sequence,list) or len(s.sequence)>100:
        raise ValueError('Use up to 100 protocol steps')
    if not s.sequence:
        yield s
        return
    matched=False
    for row in s.sequence:
        if not isinstance(row,dict) or row.get('method') not in ('CV','OCP','LSV','CA'):
            raise ValueError('Unknown protocol step')
        if not applies(s,row,slot): continue
        matched=True
        name=row['method']
        step=replace(s,sequence=[],technique=name)
        if name=='CV':
            params={key:float(row[key]) for key in ('start_v','vertex1_v','vertex2_v','scan_rate') if row.get(key,'')!=''}
            if row.get('cycles','')!='': params['cycles']=int(row['cycles'])
            step=replace(step,**params)
            step.end_v=step.start_v
            if params: step.validate()
        else:
            a,b,duration,interval,rate=[float(row.get(k,v)) for k,v in
                [('start',0),('end',.5),('duration',10),('interval',.1),('rate',s.scan_rate)]]
            if not all(math.isfinite(v) for v in (a,b,duration,interval,rate)):
                raise ValueError('Non-finite method parameter')
            if max(abs(a),abs(b))>3: raise ValueError('Potential outside ±3 V')
            if name=='LSV':
                if abs(a-b)<s.step_v or not .0001<=rate<=10:
                    raise ValueError('Check LSV span and scan rate')
                step=replace(step,start_v=a,end_v=b,scan_rate=rate)
            else:
                if not .001<=interval<=duration<=86400 or duration/interval>=200000:
                    raise ValueError('Check interval, duration and 200,000 point limit')
                step=replace(step,start_v=a,duration_s=duration,interval_s=interval)
        yield step
    if not matched: raise ValueError(f'No protocol step for WE {slot}')


def points(s):
    if s.technique=='LSV':
        distance=abs(s.end_v-s.start_v)
        n=math.ceil(distance/s.step_v)
        if n>=200000: raise ValueError('LSV exceeds point limit')
        return [(i*distance/n/s.scan_rate,s.start_v+(s.end_v-s.start_v)*i/n,
                 1 if s.end_v>s.start_v else -1) for i in range(n+1)]
    if s.technique not in ('CA','OCP'): raise ValueError('Unknown method')
    return [(i*s.interval_s,s.start_v,1) for i in range(int(s.duration_s/s.interval_s+1e-8)+1)]


def applies(s,row,slot):
    if row.get('enabled',True) is False:return False
    selection=row.get('slots','*')
    if not isinstance(selection,str): raise ValueError('Invalid slot list')
    if selection=='*':return True
    if selection.startswith('@'):
        if not selection[1:].strip():raise ValueError('Enter a group name after @')
        return s.samples.get(str(slot),{}).get('group')==selection[1:]
    relative=selection.startswith('#')
    try:numbers=[int(i) for i in selection[int(relative):].split(',')]
    except ValueError:raise ValueError('Use *, 1,3 or #1,3 or @group') from None
    if not all(1<=n<=100 for n in numbers): raise ValueError('Use positions 1–100')
    return (s.slots().index(slot)+1 if relative else slot) in numbers

def plan(s):
    """Same row selection and parameter resolution as acquisition."""
    slots=s.slots()
    matches=[[i for i in slots if applies(s,row,i)] for row in s.sequence]
    unused=[n for n,(row,targets) in enumerate(zip(s.sequence,matches),1)
            if row.get('enabled',True) and not targets]
    details=[]
    times={}
    for i in slots:
        names=[]
        duration=0
        for method in methods(s,i):
            key=(method.technique,method.start_v,method.end_v,method.vertex1_v,method.vertex2_v,
                 method.step_v,method.cycles,method.scan_rate,method.duration_s,method.interval_s)
            if key not in times: times[key]=method.potential_points()[-1][0]
            duration+=times[key]
            names.append(method.technique)
        details.append(dict(slot=i,address=s.address(i),sample=s.samples.get(str(i),{}),
                            methods=names,seconds=duration))
    return dict(details=details,matches=matches,unused=unused,count=sum(len(r['methods']) for r in details),
                seconds=sum(r['seconds'] for r in details))
