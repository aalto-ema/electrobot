"""Eight-seat plate coordinates, teaching and constrained carrier transfers (mm)."""
from dataclasses import replace
from functools import lru_cache
import math

from shapely.geometry import LineString, Point, Polygon

# cad/rectangular-rack/manifest.json 1957fc5e0c86a63c, checked in tests.
WIDTH, DEPTH, DECK = 176, 88, 6
SEATS = [(x,y) for y in (24,64) for x in (28,68,108,148)]
DEFAULTS = [(-103,-190),(103,-190),(-205,0),(205,0),(-103,190),(103,190)]


def preset(s):
    if s.transfer_plan:
        raise ValueError('Remove the saved transfer plan explicitly before changing platforms.')
    p=dict(modules=[[x,y,90 if i>=2 else 0] for i,(x,y) in enumerate(DEFAULTS[:4])],frame=100,drop=76,
           base=[0,0,90],width=185,depth=170,pedestal=20,
           cell_height=95,rinse_height=85,cell_diameter=110,rinse_diameter=110,
           lift=15,exit=40)
    return replace(s,platform=p,route_simplification=False,rack_layout='rectangular',rack_pitch=40.,rack_columns=4,
                   order=[],samples={},first_electrode=1,electrodes=min(s.electrodes,32),
                   rack_z=-40.,cell_z=-40.,rinse_z=-40.,safe_z=50.,
                   cell_x=155.,cell_y=272.,rinse_x=155.,rinse_y=-272.,
                   calibrated=False,fixture_verified=False)


def rotate(x,y,angle):
    c=math.cos(math.radians(angle))
    d=math.sin(math.radians(angle))
    return x*c-y*d,x*d+y*c


def robot(p,x,y):
    a,b,r=p['base']
    return rotate(x-a,y-b,r)


def plate(p,x,y):
    a,b,r=p['base']
    u,v=rotate(x,y,-r)
    return u+a,v+b


def slot(p,index,out=False):
    if not 1<=index<=8*len(p['modules']):
        raise ValueError('Selected slot exceeds installed rack capacity.')
    m,i=divmod(index-1,8)
    x,y,r=p['modules'][m]
    u,v=SEATS[i]
    if out:
        v+=p['exit']*(1 if i>=4 else -1)
    dx,dy=rotate(u-WIDTH/2,v-DEPTH/2,r)
    return robot(p,x+dx,y+dy)


def teach(s,first,last):
    """Fit the plate to taught A1/A4 without rescaling any printed geometry."""
    p=s.platform
    for pose in (first,last):
        s.validate_pose(pose)
    if abs(math.dist(first[:2],last[:2])-120)>2 or abs(first[2]-last[2])>2:
        raise ValueError('A1 and A4 must be 120 mm apart and level within 2 mm.')
    x,y=plate(p,*slot(p,1))
    angle=math.degrees(math.atan2(last[1]-first[1],last[0]-first[0]))-p['modules'][0][2]
    dx,dy=rotate(*first[:2],-angle)
    updated=dict(p,base=[x-dx,y-dy,(angle+180)%360-180])
    return reposition(s,updated,rack_z=first[2])


def reposition(s,p,**kwargs):
    # Keep station centres fixed on the physical plate when the robot datum moves.
    for name in ('cell','rinse'):
        xy=plate(s.platform,getattr(s,name+'_x'),getattr(s,name+'_y'))
        kwargs[name+'_x'],kwargs[name+'_y']=robot(p,*xy)
    return replace(s,platform=p,calibrated=False,fixture_verified=False,**kwargs)


def footprints(s):
    p=s.platform
    def rectangle(x,y,w,h,r):
        return Polygon([robot(p,x+dx,y+dy) for dx,dy in
                        (rotate(i*w/2,j*h/2,r) for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)])])
    shapes={chr(65+i):rectangle(x,y,WIDTH,DEPTH,r) for i,(x,y,r) in enumerate(p['modules'])}
    shapes['Base']=rectangle(*p['base'][:2],p['width'],p['depth'],0)
    for name in ('cell','rinse'):
        shapes[name]=Point(getattr(s,name+'_x'),getattr(s,name+'_y')).buffer(p[name+'_diameter']/2)
    return shapes


def validate(s):
    p=s.platform
    def number(x,lo,hi):
        return type(x) in (float,int) and math.isfinite(x) and lo<=x<=hi
    if not isinstance(p,dict) or not isinstance(p.get('modules'),list) or not 1<=len(p['modules'])<=6:
        raise ValueError('Install one to six eight-place modules.')
    if not all(number(v,-400,400) for v in (s.cell_x,s.cell_y,s.rinse_x,s.rinse_y)):
        raise ValueError('Station centres must fit the ±400 mm coordinate editor.')
    for pose in [p.get('base'),*p['modules']]:
        if not isinstance(pose,list) or len(pose)!=3 or not all(number(x,-550,550) for x in pose[:2]) or not number(pose[2],-360,360):
            raise ValueError('Invalid platform position or angle.')
    limits=dict(width=(90,280),depth=(90,280),pedestal=(0,140),drop=(15,150),
                cell_height=(30,170),rinse_height=(30,170),cell_diameter=(40,160),
                rinse_diameter=(40,160),lift=(15,60),exit=(40,100))
    if p.get('frame') not in (80,100) or not all(number(p.get(k),*bounds) for k,bounds in limits.items()):
        raise ValueError('Check platform dimensions, lift and exit distance.')
    if any(v[2] not in (0,90,180,270) for v in p['modules']):
        raise ValueError('Rotate modules in 90 degree increments.')
    if s.transfer_plan:
        raise ValueError('Remove the saved transfer plan before using slot exits.')
    if s.route_simplification:
        raise ValueError('Legacy shortcut plans cannot be applied to platform exits.')
    if abs(p['base'][2])>180:
        raise ValueError('Plate angle must be within ±180 degrees.')
    if max(s.slots())>8*len(p['modules']):
        raise ValueError('Batch exceeds installed capacity. Reduce the slot range or add a rack.')
    seat=p['frame']+DECK
    if seat-p['drop']<10:
        raise ValueError('Less than 10 mm under the tip. Use taller frames.')
    if max(p['cell_height'],p['rinse_height'])>seat:
        raise ValueError('Station too tall. Recess the station or use taller frames.')
    if s.safe_z < max(s.cell_z+p['drop']+5,s.rinse_z+p['drop']+5,s.rack_z+p['lift']):
        raise ValueError('Raise Travel Z for the measured tip drop plus 5 mm above the stations.')
    shapes=footprints(s)
    for i,(key,shape) in enumerate(shapes.items()):
        for other in list(shapes)[:i]:
            if shape.intersects(shapes[other]):
                raise ValueError(f'{key} and {other} overlap. Separate these fixtures.')
    for i,pose in enumerate(s.rack_export_positions(),1):
        end=slot(p,i,True)
        path=LineString([pose[:2],end])
        for key,shape in shapes.items():
            if key!=s.address(i)[0] and shape.distance(path)<=13:
                raise ValueError(f'{s.address(i)} exit blocked by {key}. Increase the aisle or rotate the rack.')


def transfer(s,start,target):
    # Only the empty tool may approach directly over a rack. Keep the held
    # electrode in aisles outside the decks. The station approach is vertical.
    shapes=footprints(s)
    a,b=tuple(start[:2]),tuple(target[:2])
    obstacles=[]
    for key,shape in shapes.items():
        if key!='Base' and any(shape.covers(Point(*pos)) for pos in (a,b)):
            continue
        if key in ('cell','rinse'):
            shape=shape.envelope
        obstacles.append(shape.buffer(14,join_style='mitre'))
    return [(*xy,s.safe_z,s.tool_r) for xy in corridor(tuple(obstacles),a,b)]


@lru_cache(maxsize=256)
def corridor(obstacles,a,b):
    from .layout_planner import shortest
    def clear(u,v):
        return not any(LineString([u,v]).intersects(o) for o in obstacles)
    if any(o.covers(Point(*q)) for o in obstacles for q in (a,b)):
        raise ValueError(f'Transfer endpoint lacks clearance from {a} to {b}. Check exits, stations and base.')
    if a==b or clear(a,b):
        return [b]
    nodes=[a,b]
    for shape in obstacles:
        nodes.extend(shape.buffer(1,join_style='mitre').exterior.coords[:-1])
    graph=[[] for _ in nodes]
    for i,u in enumerate(nodes):
        for j,v in enumerate(nodes[:i]):
            if clear(u,v):
                graph[i].append((j,math.dist(u,v)))
                graph[j].append((i,math.dist(u,v)))
    try:
        return [nodes[n] for n in shortest(graph,0,1)[1:]]
    except ValueError as exc:
        raise ValueError('No open transfer aisle between fixtures.') from exc
