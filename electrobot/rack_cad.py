"""Rod rack CAD using the exact same XY slot locations as robot execution."""
import json
from pathlib import Path
from dataclasses import asdict


def rack_geometry(s):
    from shapely.geometry import Point,MultiPoint
    positions=s.rack_export_positions()
    if s.rack_design=='lattice':
        from .lattice_rack import footprint
        d=s.lattice_dimensions()
        return positions,footprint(s),d['bore'],d['outer']
    bore=(s.rod_diameter+s.rack_socket_clearance)/2
    outer=bore+s.rack_socket_wall
    xy=[p[:2] for p in positions]
    # Convex envelope gives a stable connected base, including for one row.
    base=MultiPoint(xy).convex_hull.buffer(outer+s.rack_margin,quad_segs=24)
    return positions,base,bore,outer


def export_rack(s,folder):
    if s.platform:
        return export_platform(s,folder)
    if s.rack_design=='lattice':
        from .lattice_rack import export_lattice
        return export_lattice(s,folder)
    s.validate()
    issues=[m for keys,m in s.calibration_issues() if 'Rack slots need' in m]
    if issues: raise ValueError(issues[0])
    import trimesh as tm
    folder=Path(folder); folder.mkdir(parents=True,exist_ok=True)
    positions,base,bore,outer=rack_geometry(s)
    origin=base.bounds[:2]
    from shapely.affinity import translate
    base=translate(base,xoff=-origin[0],yoff=-origin[1])
    mesh=tm.creation.extrude_polygon(base,s.rack_base_thickness,engine='earcut')
    posts=[]; cutters=[]
    for x,y,_ in positions:
        x-=origin[0]; y-=origin[1]
        post=tm.creation.cylinder(radius=outer,height=s.rack_post_height+.05,sections=64)
        post.apply_translation([x,y,s.rack_base_thickness+s.rack_post_height/2-.025]); posts.append(post)
        cut=tm.creation.cylinder(radius=bore,height=s.rack_socket_depth+.1,sections=64)
        cut.apply_translation([x,y,s.rack_base_thickness+s.rack_post_height-s.rack_socket_depth/2+.05]); cutters.append(cut)
    mesh=tm.boolean.union([mesh,*posts],engine='manifold')
    mesh=tm.boolean.difference([mesh,*cutters],engine='manifold')
    # Reuse connected-component check without scipy.
    from .mesh_utils import connected_solids
    if not mesh.is_watertight or not mesh.is_volume or connected_solids(mesh)!=1:
        raise ValueError('Rack failed closed, connected-solid validation')
    mesh.export(folder/'electrode_rack.stl')
    coords=[[round(x-origin[0],4),round(y-origin[1],4)] for x,y,_ in positions]
    source='// Millimetres. Blind rod sockets. Robot XY origin recorded in JSON.\n$fn=64;\n'
    source+=f'base_h={s.rack_base_thickness}; post_h={s.rack_post_height}; depth={s.rack_socket_depth}; bore={2*bore}; outer={2*outer};\n'
    source+='slots='+json.dumps(coords)+';\n'
    # Same convex buffered profile as STL, sampled as a polygon.
    source+='outline='+json.dumps([[round(x,5),round(y,5)] for x,y in base.exterior.coords[:-1]])+';\n'
    source+='difference(){ union(){linear_extrude(base_h) polygon(outline); for(p=slots) translate([p[0],p[1],base_h-.05]) cylinder(h=post_h+.05,d=outer);} for(p=slots) translate([p[0],p[1],base_h+post_h-depth]) cylinder(h=depth+.1,d=bore);}\n'
    (folder/'electrode_rack.scad').write_text(source)
    meta={'settings':asdict(s),'units':'mm','robot_xy_at_stl_origin':list(origin),
          'slot_robot_xyz':positions,'slot_local_xy':coords,'bounds_mm':mesh.bounds.tolist(),
          'watertight':bool(mesh.is_watertight),'connected_solids':1,
          'note':'Print base down. Blind sockets may touch active tips; use dummy rods first. Rack gripping Z must be taught after assembly; it does not determine printed height. No flag-electrode insert yet.'}
    (folder/'rack_manifest.json').write_text(json.dumps(meta,indent=2)+'\n')
    return folder/'electrode_rack.stl'


def export_platform(s,folder):
    """Reuse the checked rack plates, with a placement manifest for this installation."""
    import shutil
    import trimesh
    from .platform_geometry import robot,rotate,slot
    s.validate()
    p=s.platform
    folder=Path(folder)
    folder.mkdir(parents=True,exist_ok=True)
    source=Path(__file__).resolve().parents[1]/'cad'/'rectangular-rack'
    design=json.loads((source/'manifest.json').read_text())
    plate=f"rack_{int(p['frame'])}_print.stl"
    for file in (plate,'test_print.stl'):
        shutil.copyfile(source/file,folder/file)
    shutil.copyfile(source/'README.md',folder/'RACK.md')
    shutil.copyfile(source/'assembly-preview.png',folder/'assembly-preview.png')
    modules=[]
    for i,(x,y,angle) in enumerate(p['modules']):
        dx,dy=rotate(-88,-44,angle)
        modules.append(dict(name=chr(65+i),origin_xy=robot(p,x+dx,y+dy),
                            rotation_deg=angle+p['base'][2]))
    positions=[dict(address=s.address(i),seat_xyz=pose,exit_xy=slot(p,i,True))
               for i,pose in enumerate(s.rack_export_positions(),1)]
    supports={}
    for name in ('cell','rinse'):
        h=p['frame']+6-p[name+'_height']
        if h<=0: continue
        if h<.4: raise ValueError('Support below 0.4 mm. Use a shim or revise station dimensions.')
        diameter=p[name+'_diameter']
        mesh=trimesh.creation.cylinder(radius=diameter/2,height=h,sections=96)
        mesh.apply_translation([0,0,h/2])
        filename=name+'_spacer.stl'
        mesh.export(folder/filename)
        supports[filename]=dict(height=h,diameter=diameter,quantity=1)
    meta=dict(design='Eight-seat rectangular rack',geometry_id=design['geometry_id'],
              units='mm',frame=p['frame'],print_plate=plate,quantity=len(modules),
              coordinates='Robot XY, rotation from +X, deck origin near left. Z is taught tool Z.',
              modules=modules,positions=positions,supports=supports,platform=p)
    (folder/'rack_manifest.json').write_text(json.dumps(meta,indent=2))
    (folder/'ASSEMBLY.md').write_text(
        f'# Electrobot platform\n\nPrint {len(modules)} copies of {plate}, one per module. '
        'Dry-fit test_print.stl first. See RACK.md for fastening and holder checks. '
        'Use the placement PDF and rack_manifest.json for origins and rotations.\n\n'
        'Print each spacer listed below once, flat side down. These are nominal height spacers. '
        'Provide independent vessel retention and verify tip clearance, cable routing and wet compatibility. '
        'Teach robot Z independently. Test with dummy electrodes before operation.\n\n'
        +''.join(f"- {file} at {info['height']:g} mm high\n" for file,info in supports.items()))
    return folder/plate
