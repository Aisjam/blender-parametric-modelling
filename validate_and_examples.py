"""Headless regression checks and create an editable example scene."""
import bpy, pathlib, math, bmesh
from mathutils import Vector
ROOT=pathlib.Path(__file__).resolve().parent
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
groups={}
for p in sorted((ROOT/'assets').glob('*.blend')):
 with bpy.data.libraries.load(str(p),link=False) as (s,d):
  assert s.node_groups==[p.stem],(p,s.node_groups)
  d.node_groups=[p.stem]
 g=d.node_groups[0]; assert g.is_modifier and g.asset_data and g.asset_data.catalog_id
 groups[p.stem]=g
def material(name,color):
 m=bpy.data.materials.new(name);m.diffuse_color=(*color,1);return m
label_mat=material('Label Ink',(.06,.08,.11));mats={n:material(n,c) for n,c in zip(groups,[(.2,.6,.65),(.74,.52,.28),(.25,.65,.84),(.7,.4,.2),(.52,.65,.79),(.78,.61,.36),(.4,.79,.5),(.6,.77,.62),(.82,.53,.3),(.47,.76,.82)])}
def mesh(name,vs,es,fs,collection=None):
 d=bpy.data.meshes.new(name);d.from_pydata(vs,es,fs);d.update()
 o=bpy.data.objects.new(name,d);(collection or scene.collection).objects.link(o);return o
def plane(name,sz=4):
 a=sz/2;return mesh(name,[(-a,-a,0),(a,-a,0),(a,a,0),(-a,a,0)],[],[(0,1,2,3)])
def path(name):
 return mesh(name,[(-2,-1,0),(-1,0,0),(0,0,0),(1,.5,.4),(2,1,.9)],[(0,1),(1,2),(2,3),(3,4)],[])
def curve(name,pts,closed=False,collection=None):
 c=bpy.data.curves.new(name,'CURVE');c.dimensions='3D';s=c.splines.new('POLY');s.points.add(len(pts)-1)
 for p,q in zip(s.points,pts):p.co=(*q,1)
 s.use_cyclic_u=closed
 o=bpy.data.objects.new(name,c);(collection or scene.collection).objects.link(o);o.hide_render=True;return o
def set_input(mod,name,value):
 item=next(s for s in mod.node_group.interface.items_tree if s.item_type=='SOCKET' and s.in_out=='INPUT' and s.name==name)
 mod[item.identifier]=value
def add(o,name,settings=None):
 m=o.modifiers.new(name,'NODES');m.node_group=groups[name]
 if any(s.name=='Override Material' for s in m.node_group.interface.items_tree):
  set_input(m,'Override Material',True);set_input(m,'Material',mats[name])
 for k,v in (settings or {}).items():set_input(m,k,v)
 o.update_tag();return m
def evaluate(o,name,minv=1,minf=1):
 bpy.context.view_layer.update();deps=bpy.context.evaluated_depsgraph_get();ev=o.evaluated_get(deps);me=ev.to_mesh()
 assert me is not None
 v,e,f=len(me.vertices),len(me.edges),len(me.polygons)
 assert v>=minv and f>=minf,(name,v,e,f)
 assert all(math.isfinite(x) for p in me.vertices for x in p.co),name
 bm=bmesh.new();bm.from_mesh(me);boundary=sum(e.is_boundary for e in bm.edges);bm.free()
 print('PASS',name,'verts',v,'edges',e,'faces',f,'boundary',boundary,flush=True)
 ev.to_mesh_clear();return v,e,f,boundary
def place(o,col,row):
 o.location=(col*8,row*8,0);o.update_tag()
def label(name,x,y):
 d=bpy.data.curves.new(name,'FONT');d.body=name;d.size=.42;d.align_x='CENTER';d.materials.append(label_mat)
 o=bpy.data.objects.new('Label - '+name,d);scene.collection.objects.link(o);o.location=(x,y-3.2,.05);return o

# Loft: world-space guide and cross sections surrounding the host.
host=mesh('01 Loft',[],[],[]);place(host,0,2)
origin=host.location.copy();guide=curve('Loft Guide',[origin+Vector((0,0,z)) for z in (0,3.4)])
profs=bpy.data.collections.new('Loft Profiles');scene.collection.children.link(profs)
for i,(z,rx,ry) in enumerate([(0,.8,.8),(1.5,1.1,.5),(3.4,.5,.25)]):
 curve(f'Profile {i+1}',[origin+Vector((rx*math.cos(t*math.tau/48),ry*math.sin(t*math.tau/48),z)) for t in range(48)],True,profs)
add(host,'Loft',{'Guide Curve':guide,'Profiles':profs});evaluate(host,'Loft',1000,1000);label('Loft',0,16)
# Sweep, Frame, Lattice, Panel, Facade, Rail, Scatter, Trim, Cable
examples={}
for name,xy,geo,options in [
 ('Sweep',(1,2),'path',{'Rectangular Profile':True,'Width':.4,'Height':.25}),
 ('Frame',(2,2),'frame',{'Beam Width':.14,'Beam Depth':.14}),
 ('Lattice',(3,2),'plane',{'Generate Grid':True,'Columns':5,'Rows':5}),
 ('Panel',(0,1),'plane',{'Generate Grid':True,'Columns':5,'Rows':4,'Gap Ratio':.12}),
 ('Facade',(1,1),'plane',{'Generate Grid':True,'Columns':5,'Rows':4,'Realize Instances':True}),
 ('Rail',(2,1),'path',{'Use Count':True,'Count per Spline':11,'Realize Instances':True}),
 ('Scatter',(3,1),'plane',{'Density':2,'Realize Instances':True,'Keep Source':True}),
 ('Trim',(0,0),'plane',{'Rectangular Profile':True,'Width':.2,'Height':.08,'Keep Source':True,'Profile Offset':(0,0,.05)}),
 ('Cable',(1,0),'path',{'Radius':.18,'Hollow Pipe':True,'Wall Thickness':.04})]:
 if geo=='path':o=path(name)
 elif geo=='frame':
  vs=[(x,y,z) for z in (0,2) for y in (-1.6,1.6) for x in (-1.6,1.6)]
  es=[(0,1),(1,3),(3,2),(2,0),(4,5),(5,7),(7,6),(6,4),(0,4),(1,5),(2,6),(3,7)]
  o=mesh(name,vs,es,[])
 else:o=plane(name)
 place(o,*xy); mod=add(o,name,options); results=evaluate(o,name);examples[name]=(o,mod,results);label(name,xy[0]*8,xy[1]*8)
# Regression tests for important controls; reset after each.
rail,mod,r=examples['Rail']; assert r[0]==11*8,r
set_input(mod,'Count per Spline',17);rail.update_tag();assert evaluate(rail,'Rail count updated')[0]==17*8
set_input(mod,'Count per Spline',11)
pan,mod,r=examples['Panel']; assert r[2]>=20*6 and r[3]==0,r
set_input(mod,'Columns',7);pan.update_tag();assert evaluate(pan,'Panel columns updated')[2]>r[2];set_input(mod,'Columns',5)
lat,mod,r=examples['Lattice'];set_input(mod,'Columns',7);lat.update_tag();assert evaluate(lat,'Lattice columns updated')[0]>r[0];set_input(mod,'Columns',5)
cab,mod,r=examples['Cable'];set_input(mod,'Hollow Pipe',False);cab.update_tag();assert evaluate(cab,'Cable solid')[0]<r[0];set_input(mod,'Hollow Pipe',True)
# External modules, multiple candidates, and mesh-face rail.
mods=bpy.data.collections.new('Test Modules');scene.collection.children.link(mods)
p1=mesh('Module A',[(0,0,0),(.4,0,0),(0,.4,0),(0,0,.5)],[],[(0,2,1),(0,1,3),(1,2,3),(2,0,3)],mods)
p2=mesh('Module B',[(0,0,0),(.2,0,0),(0,.2,0)],[],[(0,1,2)],mods)
p1.location=(40,40,0);p2.location=(41,40,0)
for name in ['Rail','Facade','Scatter']:
 o,m,_=examples[name];set_input(m,'Modules',mods);set_input(m,'Use Modules',True);o.update_tag();evaluate(o,name+' custom modules');set_input(m,'Use Modules',False);set_input(m,'Modules',None)
test=plane('Rail Face Test'); m=add(test,'Rail',{'Use Surface Faces':True,'Subdivide Surface':1,'Realize Instances':True});assert evaluate(test,'Rail surface')[0]==4*8
bpy.data.objects.remove(test,do_unlink=True)
for o in list(mods.objects):bpy.data.objects.remove(o,do_unlink=True)
bpy.data.collections.remove(mods)
# Provide example user-editable facade modules, located outside the overview.
facade_modules=bpy.data.collections.new("Facade Modules");scene.collection.children.link(facade_modules)
def module_boxes(name,boxes):
 verts=[];faces=[]
 for center,size in boxes:
  cx,cy,cz=center;dx,dy,dz=[a/2 for a in size];start=len(verts)
  verts.extend([(cx+x*dx,cy+y*dy,cz+z*dz) for z in (-1,1) for y in (-1,1) for x in (-1,1)])
  faces.extend([tuple(start+i for i in p) for p in [(0,2,3,1),(4,5,7,6),(0,1,5,4),(1,3,7,5),(3,2,6,7),(2,0,4,6)]])
 obj=mesh(name,verts,[],faces,facade_modules);obj.location=(40+len(facade_modules.objects)*2,40,0)
 obj.data.materials.append(mats['Facade']);return obj
# Window-shaped trim and solid accent panel candidate (local XY).
module_boxes("Window Frame",[((-.42,0,0),(.16,1,.2)),((.42,0,0),(.16,1,.2)),((0,-.42,0),(.68,.16,.2)),((0,.42,0),(.68,.16,.2)),((0,0,0),(.06,.68,.12))])
module_boxes("Accent Panel",[((0,0,0),(1,1,.09)),((0,0,.06),(.7,.7,.12))])
o,m,_=examples['Facade'];set_input(m,'Modules',facade_modules);set_input(m,'Use Modules',True);set_input(m,'Fit Factor',.82);o.update_tag();evaluate(o,'Facade live example modules')
# UI orientation; open in material-colored solid shading and show all samples.
for o in bpy.context.selected_objects:o.select_set(False)
host.select_set(True);bpy.context.view_layer.objects.active=host
for screen in bpy.data.screens:
 for area in screen.areas:
  if area.type=='VIEW_3D':
   space=area.spaces.active;space.shading.type='SOLID';space.shading.color_type='MATERIAL'
   space.region_3d.view_distance=38;space.region_3d.view_location=(12,8,0);space.region_3d.view_rotation=(.879,.475,.02,.02)
scene.unit_settings.system='METRIC'
scene.render.engine='BLENDER_WORKBENCH'
scene.render.resolution_x=1600;scene.render.resolution_y=1150;scene.render.resolution_percentage=100
scene.display.shading.color_type='MATERIAL';scene.display.shading.light='STUDIO';scene.display.shading.show_shadows=True;scene.display.shading.show_cavity=True;scene.display.shading.background_type='WORLD';scene.world=scene.world or bpy.data.worlds.new('Overview World');scene.world.color=(.56,.56,.56)
cam_data=bpy.data.cameras.new('Overview');cam=bpy.data.objects.new('Overview',cam_data);scene.collection.objects.link(cam)
cam.location=(12,-18,34);cam.rotation_euler=(Vector((12,8,.6))-cam.location).to_track_quat('-Z','Y').to_euler();cam_data.type='ORTHO';cam_data.ortho_scale=32;scene.camera=cam
bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'examples'/'Parametric Examples.blend'),compress=True)
