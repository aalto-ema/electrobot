"""Sample assignments stay with physical slots, including after a shuffle."""
import csv,math
from dataclasses import replace
FIELDS=('id','material','area','group','replicate','mass')

def validate_samples(s):
    if not isinstance(s.samples,dict) or not isinstance(s.order,list):
        raise ValueError('Check sample metadata and queue.')
    if s.order and (any(type(i)!=int or not 1<=i<=100 for i in s.order)
        or len(set(s.order))!=len(s.order) or len(s.order)!=s.electrodes or s.first_electrode!=s.order[0]):
        raise ValueError('Queue must have unique slot numbers and match first slot and count.')
    for k,data in s.samples.items():
        if not isinstance(k,str) or not k.isdecimal() or not 1<=int(k)<=100 or str(int(k))!=k or not isinstance(data,dict):
            raise ValueError('Invalid sample slot')
        if any(key not in FIELDS or not isinstance(v,str) for key,v in data.items()):
            raise ValueError('Check sample fields')
        if data.get('mass'):
            mass=float(data['mass'])
            if not math.isfinite(mass) or mass<=0:raise ValueError(f'Slot {k} needs a positive mass in mg or a blank.')
        if data.get('area'):
            area=float(data['area'])
            if not math.isfinite(area) or not 0<area<=10000:raise ValueError(f'Slot {k} needs a positive area in cm² or a blank.')

def batch(s,order,samples):
    if not order:raise ValueError('Select at least one slot.')
    return replace(s,order=order,first_electrode=order[0],electrodes=len(order),samples=samples).validate()

def read_plate(s,path):
    order=[]
    samples={}
    capacity=8*len(s.platform['modules']) if s.platform else 100
    addresses={s.address(i):i for i in range(1,capacity+1)}
    with open(path,encoding='utf-8-sig',newline='') as stream:
        reader=csv.DictReader(stream)
        if not reader.fieldnames or 'slot' not in reader.fieldnames or set(reader.fieldnames)-{'slot',*FIELDS}:
            raise ValueError('Expected headers slot,id,material,area,group,replicate,mass')
        for d in reader:
            token=(d['slot'] or '').strip().upper()
            i=addresses.get(token,int(token) if token.isdecimal() else 0)
            if i in order or not 1<=i<=capacity or None in d: raise ValueError('Check CSV row for slot '+token)
            samples[str(i)]={k:(d.get(k) or '').strip() for k in FIELDS}
            order.append(i)
    return batch(s,order,samples)
