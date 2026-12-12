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
        selection=row.get('slots','*')
        if not isinstance(selection,str): raise ValueError('Invalid slot list')
        if selection!='*':
            slots=[int(i) for i in selection.split(',')]
            if not all(1<=n<=100 for n in slots): raise ValueError('Use rack slots 1–100')
            if slot not in slots: continue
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
        step.potential_points()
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
