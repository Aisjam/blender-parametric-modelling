"""Run using Blender in background mode to test personal modifier assets."""
import bpy, sys, pathlib, tempfile
ROOT=pathlib.Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent))
suite=__import__(ROOT.name,fromlist=['save_assets'])
s=suite.save_assets
suite.register()
with tempfile.TemporaryDirectory() as d:
 root=pathlib.Path(d)
 # Preserve an existing catalog entry even if it is unrelated.
 (root/'blender_assets.cats.txt').write_text('VERSION 1\n\n11111111-1111-1111-1111-111111111111:Other:Other\n')
 obj=bpy.context.object
 assert bpy.ops.object.parametric_modifier_add(tool='PANEL')=={'FINISHED'}
 mod=obj.modifiers[-1];source=mod.node_group
 assert source.is_modifier and source.asset_data
 sockets={i.name:i for i in source.interface.items_tree if i.item_type=='SOCKET' and i.in_out=='INPUT'}
 def change(name,val):mod[sockets[name].identifier]=val
 change('Columns',13);change('Thickness',.25);change('Generate Grid',True)
 p,c,k=s.export_modifier_asset(bpy.context,source,mod,'Dungeon Panel','Surface',root=root)
 print('EXPORTED',p.name,c,k);assert p.exists() and c>=8
 assert sockets['Columns'].default_value==6
 with bpy.data.libraries.load(str(p),link=False) as (a,b): b.node_groups=a.node_groups
 asset=b.node_groups[0]
 assert asset.asset_data and asset.is_modifier and asset.asset_data.catalog_id
 defaults={x.name:x.default_value for x in asset.interface.items_tree if x.item_type=='SOCKET' and x.in_out=='INPUT' and hasattr(x,'default_value')}
 assert defaults['Columns']==13 and abs(defaults['Thickness']-.25)<1e-6 and defaults['Generate Grid']
 assert 'Other:Other' in (root/'blender_assets.cats.txt').read_text()
 duplicate,_,_=s.export_modifier_asset(bpy.context,source,mod,'Dungeon Panel','Surface',root=root)
 assert duplicate!=p and p.exists() and duplicate.exists()
 # Verify all ten assets remain modifier-enabled and asset marked.
 for name in suite.TOOLS:
  with bpy.data.libraries.load(str(suite.ASSETS/(name+'.blend')),link=False) as (a,b):b.node_groups=[name]
  g=b.node_groups[0];assert g.is_modifier and g.asset_data and g.asset_data.catalog_id
 print('PASS: ten bundled assets, parameter capture, source unchanged, new file, catalog preservation, duplicate protection')
suite.unregister()
