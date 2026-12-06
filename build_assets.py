"""Author editable Geometry Nodes assets. Execute with Blender 4.3+ in background."""
import bpy, math, uuid, pathlib, sys
from mathutils import Vector
ROOT=pathlib.Path(__file__).resolve().parent
ASSETS=ROOT/'assets'
ASSETS.mkdir(exist_ok=True)
CATEGORIES={'Loft':'Form','Sweep':'Form','Frame':'Structure','Lattice':'Structure','Panel':'Surface','Facade':'Surface','Rail':'Distribution','Scatter':'Distribution','Trim':'Detail','Cable':'Detail'}
DESC={
'Loft':'Morph multiple closed profiles along a guide spline.',
'Sweep':'Sweep a round, rectangular or custom profile along curves and mesh edges.',
'Frame':'Build structural members along selected mesh edges or input curves.',
'Lattice':'Generate a rectangular structural grid or follow subdivided mesh edges.',
'Panel':'Split surfaces into individually inset and extruded panels.',
'Facade':'Place modular components at face centres, oriented to each surface.',
'Rail':'Repeat modular objects along splines, mesh edges or face centres.',
'Scatter':'Distribute modular objects on faces with seeded random variation.',
'Trim':'Sweep a constant or custom moulding along selected boundaries and sharp edges.',
'Cable':'Generate circular cable, conduit or open-ended hollow pipe along paths.'}
# Stable catalogue UUIDs independent of release.
def catid(path): return str(uuid.uuid5(uuid.NAMESPACE_URL,'https://aisjam.com.au/parametric/'+path))
cats=['Geometry Nodes','Geometry Nodes/Parametric']+['Geometry Nodes/Parametric/'+c for c in ['Form','Structure','Surface','Distribution','Detail']]
(ASSETS/'blender_assets.cats.txt').write_text('VERSION 1\n\n'+'\n'.join(f'{catid(p)}:{p}:{p.replace("/","-")}' for p in cats)+'\n')

class Graph:
 def __init__(self,name):
  self.g=bpy.data.node_groups.new(name,'GeometryNodeTree');self.g.is_modifier=True
  self.g.interface.new_socket(name='Geometry',in_out='INPUT',socket_type='NodeSocketGeometry')
  self.g.interface.new_socket(name='Geometry',in_out='OUTPUT',socket_type='NodeSocketGeometry')
  self.input=self.n('NodeGroupInput');self.output=self.n('NodeGroupOutput')
 @property
 def src(self): return self.input.outputs['Geometry']
 def s(self,name,typ,default=None,lo=None,hi=None,description=''):
  sock=self.g.interface.new_socket(name=name,in_out='INPUT',socket_type='NodeSocket'+typ)
  if default is not None:sock.default_value=default
  if lo is not None:sock.min_value=lo
  if hi is not None:sock.max_value=hi
  sock.description=description
  return self.input.outputs[name]
 def n(self,t,label='',props=None,**kw):
  n=self.g.nodes.new(t); n.label=label
  for k,v in (props or {}).items():setattr(n,k,v)
  for k,v in kw.items():self.set(n,k.replace('_',' '),v)
  return n
 def sock(self,sockets,key):
  if isinstance(key,int): return sockets[key]
  matches=[s for s in sockets if s.name==key and s.enabled and not s.hide]
  if not matches: matches=[s for s in sockets if s.name==key and s.enabled]
  if not matches: raise KeyError(key)
  return matches[0]
 def set(self,n,key,v):
  s=self.sock(n.inputs,key)
  if isinstance(v,bpy.types.NodeSocket): self.g.links.new(v,s)
  elif v is not None:s.default_value=v
 def out(self,n,key=0): return self.sock(n.outputs,key)
 def math(self,op,a,b=None):
  n=self.n('ShaderNodeMath',props={'operation':op});self.set(n,0,a)
  if b is not None:self.set(n,1,b)
  return n.outputs[0]
 def switch(self,cond,a,b,type='GEOMETRY'):
  n=self.n('GeometryNodeSwitch',props={'input_type':type});self.set(n,'Switch',cond);self.set(n,'False',a);self.set(n,'True',b);return self.out(n,'Output')
 def combine(self,x=0,y=0,z=0):return self.out(self.n('ShaderNodeCombineXYZ',X=x,Y=y,Z=z))
 def join(self,*geo):
  n=self.n('GeometryNodeJoinGeometry')
  for x in geo:self.set(n,0,x)
  return n.outputs[0]
 def domain(self,geo,component,key):
  return self.out(self.n('GeometryNodeAttributeDomainSize',props={'component':component},Geometry=geo),key)
 def has(self,geo,component,key):return self.math('GREATER_THAN',self.domain(geo,component,key),0)
 def finish(self,geo):
  self.set(self.output,'Geometry',geo)
  depths={}
  def depth(n):
   if n.name not in depths:
    parents=[l.from_node for s in n.inputs for l in s.links]
    depths[n.name]=1+max((depth(p) for p in parents),default=-1)
   return depths[n.name]
  rows={}
  for n in self.g.nodes:
   d=depth(n); r=rows.get(d,0);rows[d]=r+1;n.location=(d*220,-r*200);n.width=190
  return self.g
 def keep(self,geo,valid=None):
  b=self.s('Keep Source','Bool',False,description='Join generated geometry with original input.')
  out=self.switch(b,geo,self.join(self.src,geo))
  if valid is not None:out=self.switch(valid,self.src,out)
  return out
 def material(self,geo,label='Material'):
  use=self.s('Override Material','Bool',False,description='Assign the selected material when enabled.')
  mat=self.s(label,'Material')
  return self.out(self.n('GeometryNodeSetMaterial',Geometry=geo,Selection=use,Material=mat))
 def path(self,edge_mode=None, object_input=True):
  geo=self.src
  if object_input:
   obj=self.s('Guide Object','Object',description='Optional guide curve or mesh. Leave unset to use the input geometry.')
   use=self.s('Use Guide Object','Bool',False)
   source=self.out(self.n('GeometryNodeObjectInfo',props={'transform_space':'RELATIVE'},Object=obj),'Geometry')
   geo=self.switch(use,geo,source)
  sep=self.n('GeometryNodeSeparateComponents',Geometry=geo)
  edge_curve=self.out(self.n('GeometryNodeMeshToCurve',Mesh=self.out(sep,'Mesh'),Selection=True if edge_mode is None else edge_mode))
  return self.join(self.out(sep,'Curve'),edge_curve)
 def edges(self,default=0):
  mode=self.s('Edge Mode','Int',default,0,2,'0 All edges; 1 Boundary edges; 2 Sharp edges.')
  angle=self.s('Sharp Angle (Degrees)','Float',30,0,180)
  fc=self.out(self.n('GeometryNodeInputMeshEdgeNeighbors'),'Face Count')
  boundary=self.math('LESS_THAN',fc,1.5)
  ea=self.out(self.n('GeometryNodeInputMeshEdgeAngle'),'Unsigned Angle')
  sharp=self.math('GREATER_THAN',ea,self.math('RADIANS',angle))
  return self.switch(self.math('GREATER_THAN',mode,1.5),self.switch(self.math('GREATER_THAN',mode,0.5),True,boundary,'BOOLEAN'),sharp,'BOOLEAN')
 def profile(self,radius_default=.1,custom=True):
  width=self.s('Width','Float',radius_default*2,.001,100)
  height=self.s('Height','Float',radius_default*2,.001,100)
  sides=self.s('Round Resolution','Int',12,3,128)
  rect=self.s('Rectangular Profile','Bool',False)
  circle=self.out(self.n('GeometryNodeCurvePrimitiveCircle',Resolution=sides,Radius=self.math('MULTIPLY',width,.5)))
  ellipse=self.out(self.n('GeometryNodeTransform',Geometry=circle,Scale=self.combine(1,self.math('DIVIDE',height,width),1)))
  rectangle=self.out(self.n('GeometryNodeCurvePrimitiveQuadrilateral',Width=width,Height=height))
  out=self.switch(rect,ellipse,rectangle)
  if custom:
   obj=self.s('Custom Profile','Object',description='Closed planar curve in local XY; dimensions are those of the curve itself.')
   use=self.s('Use Custom Profile','Bool',False)
   prof=self.out(self.n('GeometryNodeObjectInfo',props={'transform_space':'ORIGINAL'},Object=obj),'Geometry')
   # Reset profile location by using original space; source curve geometry local.
   out=self.switch(use,out,prof)
  return out
 def sweep(self,path,profile,caps):
  return self.out(self.n('GeometryNodeCurveToMesh',Curve=path,Profile_Curve=profile,Fill_Caps=caps))
 def grid_surface(self,default=False):
  grid=self.s('Generate Grid','Bool',default,description='Use a local XY grid instead of the input mesh.')
  x=self.s('Columns','Int',6,1,128)
  y=self.s('Rows','Int',4,1,128)
  sx=self.s('Width','Float',6,.01,10000)
  sy=self.s('Height','Float',4,.01,10000)
  level=self.s('Subdivide Input','Int',0,0,4)
  mesh=self.out(self.n('GeometryNodeSubdivideMesh',Mesh=self.src,Level=level))
  base=self.out(self.n('GeometryNodeMeshGrid',Size_X=sx,Size_Y=sy,Vertices_X=self.math('ADD',x,1),Vertices_Y=self.math('ADD',y,1)))
  return self.switch(grid,mesh,base)
 def random(self,typ,lo,hi,seed):
  n=self.n('FunctionNodeRandomValue',props={'data_type':typ},Min=lo,Max=hi,Seed=seed)
  return self.out(n,'Value')
 def instances(self,points,rotation,default_size=(.25,.25,.25),scale=None,random_scale=False,yaw=False):
  collection=self.s('Modules','Collection',description='Children of this collection become independently selectable modules.')
  use=self.s('Use Modules','Bool',False,description='Use supplied collection instead of the preview cube.')
  seed=self.s('Seed','Int',0,0,1000000)
  ci=self.out(self.n('GeometryNodeCollectionInfo',props={'transform_space':'ORIGINAL'},Collection=collection,Separate_Children=True,Reset_Children=True))
  # A cube makes the tool immediately demonstrable without external dependencies.
  cube=self.out(self.n('GeometryNodeMeshCube',Size=default_size))
  valid=self.has(ci,'INSTANCES','Instance Count')
  chosen=self.switch(self.math('MULTIPLY',use,valid),cube,ci)
  count=self.domain(ci,'INSTANCES','Instance Count')
  index=self.random('INT',0,self.math('MAXIMUM',self.math('SUBTRACT',count,1),0),seed)
  rand=self.s('Random Module','Bool',True)
  index=self.switch(rand,0,index,'INT')
  base_scale=self.s('Module Scale','Vector',(1,1,1),0.001,100)
  if scale is not None:
   n=self.n('ShaderNodeVectorMath',props={'operation':'SCALE'});self.set(n,0,base_scale);self.set(n,'Scale',scale);base_scale=n.outputs[0]
  if random_scale:
   a=self.s('Min Scale','Float',.8,.001,100);b=self.s('Max Scale','Float',1.2,.001,100)
   v=self.random('FLOAT',a,b,seed)
   n=self.n('ShaderNodeVectorMath',props={'operation':'SCALE'});self.set(n,0,base_scale);self.set(n,'Scale',v);base_scale=n.outputs[0]
  if yaw:
   turn=self.s('Random Rotation (Degrees)','Float',180,0,360)
   ang=self.random('FLOAT',self.math('MULTIPLY',self.math('RADIANS',turn),-1),self.math('RADIANS',turn),seed)
   n=self.n('FunctionNodeRotateEuler',props={'rotation_type':'EULER','space':'LOCAL'},Rotation=rotation,Rotate_By=self.combine(0,0,ang))
   rotation=self.out(n,'Rotation')
  inst=self.out(self.n('GeometryNodeInstanceOnPoints',Points=points,Instance=chosen,Pick_Instance=self.math('MULTIPLY',use,valid),Instance_Index=index,Rotation=rotation,Scale=base_scale))
  real=self.s('Realize Instances','Bool',False)
  return self.switch(real,inst,self.out(self.n('GeometryNodeRealizeInstances',Geometry=inst)))
 def face_points(self,mesh):
  # Capture evaluated per-face normal and area before converting faces to points.
  normal=self.out(self.n('GeometryNodeInputNormal'),'Normal')
  area=self.out(self.n('GeometryNodeInputMeshFaceArea'),'Area')
  def store(geo,name,dtype,value):
   return self.out(self.n('GeometryNodeStoreNamedAttribute',props={'data_type':dtype,'domain':'FACE'},Geometry=geo,Name=name,Value=value))
  mesh=store(mesh,'_param_normal','FLOAT_VECTOR',normal)
  mesh=store(mesh,'_param_area','FLOAT',area)
  pts=self.out(self.n('GeometryNodeMeshToPoints',props={'mode':'FACES'},Mesh=mesh))
  no=self.out(self.n('GeometryNodeInputNamedAttribute',props={'data_type':'FLOAT_VECTOR'},Name='_param_normal'),'Attribute')
  ar=self.out(self.n('GeometryNodeInputNamedAttribute',props={'data_type':'FLOAT'},Name='_param_area'),'Attribute')
  rot=self.out(self.n('FunctionNodeAlignEulerToVector',props={'axis':'Z'},Vector=no),'Rotation')
  return pts,rot,ar

def sweep():
 g=Graph('Sweep');path=g.path();p=g.profile()
 caps=g.s('Fill Caps','Bool',True)
 return g.finish(g.keep(g.material(g.sweep(path,p,caps)),g.has(path,'CURVE','Spline Count')))

def frame():
 g=Graph('Frame');path=g.path(g.edges());width=g.s('Beam Width','Float',.12,.001,100);height=g.s('Beam Depth','Float',.12,.001,100)
 p=g.out(g.n('GeometryNodeCurvePrimitiveQuadrilateral',Width=width,Height=height))
 caps=g.s('Fill Caps','Bool',True)
 return g.finish(g.keep(g.material(g.sweep(path,p,caps)),g.has(path,'CURVE','Spline Count')))

def lattice():
 g=Graph('Lattice');mesh=g.grid_surface(True);path=g.out(g.n('GeometryNodeMeshToCurve',Mesh=mesh))
 w=g.s('Strut Width','Float',.08,.001,100);h=g.s('Strut Depth','Float',.08,.001,100)
 p=g.out(g.n('GeometryNodeCurvePrimitiveQuadrilateral',Width=w,Height=h))
 return g.finish(g.keep(g.material(g.sweep(path,p,True)),g.has(path,'CURVE','Spline Count')))

def panel():
 g=Graph('Panel');mesh=g.grid_surface(False)
 gap=g.s('Gap Ratio','Float',.06,0,.95,'Fraction of each face width removed; exact on uniform rectangles.')
 thick=g.s('Thickness','Float',.08,0,100)
 split=g.out(g.n('GeometryNodeSplitEdges',Mesh=mesh))
 # Split edges makes disconnected faces, scaling each about its face centre.
 scaled=g.out(g.n('GeometryNodeScaleElements',props={'domain':'FACE','scale_mode':'UNIFORM'},Geometry=split,Scale=g.math('SUBTRACT',1,gap)))
 ext=g.out(g.n('GeometryNodeExtrudeMesh',props={'mode':'FACES'},Mesh=scaled,Offset_Scale=thick,Individual=True),'Mesh')
 bottom=g.out(g.n('GeometryNodeFlipFaces',Mesh=scaled))
 closed=g.out(g.n('GeometryNodeMergeByDistance',Geometry=g.join(ext,bottom),Distance=0.000001))
 geo=g.switch(g.math('GREATER_THAN',thick,0.000001),scaled,closed)
 return g.finish(g.keep(g.material(geo),g.has(mesh,'MESH','Face Count')))

def facade():
 g=Graph('Facade');mesh=g.grid_surface(False);pts,rot,area=g.face_points(mesh)
 fit=g.s('Fit Face Area','Bool',True,description='Scale by square root of face area. Best for approximately square faces; modules authored in local XY.')
 factor=g.s('Fit Factor','Float',.82,.001,100)
 scale=g.switch(fit,1,g.math('MULTIPLY',g.math('SQRT',area),factor),'FLOAT')
 geo=g.instances(pts,rot,(1,1,.12),scale=scale)
 return g.finish(g.keep(geo,g.has(mesh,'MESH','Face Count')))

def rail():
 g=Graph('Rail');path=g.path()
 dist=g.s('Spacing','Float',.5,.01,100);cnt=g.s('Count per Spline','Int',8,2,4096);use_count=g.s('Use Count','Bool',False)
 a=g.n('GeometryNodeCurveToPoints',props={'mode':'LENGTH'},Curve=path,Length=dist)
 b=g.n('GeometryNodeCurveToPoints',props={'mode':'COUNT'},Curve=path,Count=cnt)
 # Keep tangent and orientation fields on their own generated point branches.
 def alignment(node):
  return g.out(g.n('FunctionNodeAlignEulerToVector',props={'axis':'X'},Vector=g.out(node,'Tangent')),'Rotation')
 # Capture rotation as point attribute before switches.
 def store(pts,rot):
  return g.out(g.n('GeometryNodeStoreNamedAttribute',props={'data_type':'FLOAT_VECTOR','domain':'POINT'},Geometry=pts,Name='_param_rotation',Value=rot))
 p1=store(g.out(a,'Points'),alignment(a));p2=store(g.out(b,'Points'),alignment(b))
 pts=g.switch(use_count,p1,p2)
 surf=g.s('Use Surface Faces','Bool',False,description='Instead of curves, distribute at the centres of input mesh faces.')
 sub=g.s('Subdivide Surface','Int',0,0,4)
 surface=g.out(g.n('GeometryNodeSubdivideMesh',Mesh=g.src,Level=sub))
 fp,fr,_=g.face_points(surface)
 pts=g.switch(surf,pts,store(fp,fr))
 rot=g.out(g.n('GeometryNodeInputNamedAttribute',props={'data_type':'FLOAT_VECTOR'},Name='_param_rotation'),'Attribute')
 geo=g.instances(pts,rot,(.25,.25,.25))
 valid=g.has(pts,'POINTCLOUD','Point Count')
 return g.finish(g.keep(geo,valid))

def scatter():
 g=Graph('Scatter')
 density=g.s('Density','Float',4,0,10000);seed=g.s('Distribution Seed','Int',0,0,1000000)
 dist=g.n('GeometryNodeDistributePointsOnFaces',props={'distribute_method':'RANDOM'},Mesh=g.src,Density=density,Seed=seed)
 align=g.s('Align to Surface','Bool',True)
 rot=g.switch(align,(0,0,0),g.out(dist,'Rotation'),'ROTATION')
 geo=g.instances(g.out(dist,'Points'),rot,random_scale=True,yaw=True)
 return g.finish(g.keep(geo,g.has(g.src,'MESH','Face Count')))

def trim():
 g=Graph('Trim');path=g.path(g.edges(1));p=g.profile(.05)
 offset=g.s('Profile Offset','Vector',(0,0,0),-100,100,'Translate cross section in profile-local coordinates.')
 p=g.out(g.n('GeometryNodeTransform',Geometry=p,Translation=offset))
 caps=g.s('Fill Caps','Bool',True)
 return g.finish(g.keep(g.material(g.sweep(path,p,caps)),g.has(path,'CURVE','Spline Count')))

def cable():
 g=Graph('Cable');path=g.path();r=g.s('Radius','Float',.06,.001,100);wall=g.s('Wall Thickness','Float',.01,.0001,100)
 sides=g.s('Resolution','Int',12,3,128);hollow=g.s('Hollow Pipe','Bool',False)
 caps=g.s('Fill Solid Ends','Bool',True)
 # Open ended hollow pipe: separate inner/outer surface with reversed normals.
 outer=g.out(g.n('GeometryNodeCurvePrimitiveCircle',Radius=r,Resolution=sides))
 inner=g.out(g.n('GeometryNodeCurvePrimitiveCircle',Radius=g.math('MAXIMUM',g.math('SUBTRACT',r,wall),.0001),Resolution=sides))
 solid=g.sweep(path,outer,caps);outer_mesh=g.sweep(path,outer,False)
 inner_mesh=g.out(g.n('GeometryNodeFlipFaces',Mesh=g.sweep(path,inner,False)))
 geo=g.switch(hollow,solid,g.join(outer_mesh,inner_mesh))
 return g.finish(g.keep(g.material(geo),g.has(path,'CURVE','Spline Count')))

# Import the established multi-profile Loft graph intact.
with bpy.data.libraries.load(str(ROOT/'loft_source.blend'),link=False) as (src,dst):
 dst.node_groups=['Loft']
groups={'Loft':dst.node_groups[0]}
for fn in [sweep,frame,lattice,panel,facade,rail,scatter,trim,cable]:
 print('BUILD',fn.__name__,flush=True)
 group=fn();groups[group.name]=group
for name,group in groups.items():
 group.is_modifier=True
 group.use_fake_user=True
 if not group.asset_data:group.asset_mark()
 group.asset_data.description=DESC[name]
 group.asset_data.catalog_id=catid('Geometry Nodes/Parametric/'+CATEGORIES[name])
 group.asset_data.author='Aisjam'
 for tag in ('Parametric','Non-Destructive',CATEGORIES[name]):group.asset_data.tags.new(tag)
 group['parametric_suite_version']='0.1.0'
 # One standalone file per modifier: no Python is needed to use them.
 bpy.data.libraries.write(str(ASSETS/f'{name}.blend'),{group},fake_user=True,compress=True)
 print('ASSET',name,len(group.nodes),flush=True)
