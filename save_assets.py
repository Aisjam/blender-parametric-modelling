"""Save independent native modifier assets to an editable personal asset library."""
import bpy, os, re, uuid, tempfile
from pathlib import Path

PERSONAL_NAME = "My Parametric Assets"
CATEGORIES = ("General", "Form", "Structure", "Surface", "Distribution", "Detail")
PACKAGE = __package__

def personal_path(context):
    addon = context.preferences.addons.get(PACKAGE) if PACKAGE else None
    chosen = getattr(addon.preferences, "personal_directory", "") if addon else ""
    if chosen:
        return Path(bpy.path.abspath(chosen)).expanduser().resolve()
    return Path(bpy.utils.user_resource('DATAFILES', path='parametric_user_assets', create=True)).resolve()

def ensure_personal_library(context, root):
    root.mkdir(parents=True, exist_ok=True)
    libs = context.preferences.filepaths.asset_libraries
    normalized = os.path.normcase(os.path.realpath(str(root)))
    lib = next((x for x in libs if os.path.normcase(os.path.realpath(bpy.path.abspath(x.path))) == normalized), None)
    return lib or libs.new(name=PERSONAL_NAME, directory=str(root))

def ensure_catalog(root, category):
    # Preserve user-authored catalog IDs, paths, comments and all unrelated entries.
    path = root / "blender_assets.cats.txt"
    original = path.read_text(encoding='utf-8') if path.exists() else "VERSION 1\n\n"
    defined = {}
    for line in original.splitlines():
        parts = line.split(":", 2)
        if len(parts) == 3:
            try: defined[parts[1]] = str(uuid.UUID(parts[0]))
            except ValueError: pass
    base = "Geometry Nodes/Parametric/My Assets"
    target = base if category == "General" else base + "/" + category
    additions = []
    for parent in ["Geometry Nodes", "Geometry Nodes/Parametric", base, target]:
        if parent not in defined:
            defined[parent] = str(uuid.uuid5(uuid.NAMESPACE_URL, "https://aisjam.com.au/parametric/personal/" + parent))
            additions.append(defined[parent]+":"+parent+":"+parent.replace("/", "-"))
    if additions:
        text = original.rstrip("\n") + "\n" + "\n".join(additions) + "\n"
        fd, tmp = tempfile.mkstemp(prefix=".parametric-cats-", suffix=".tmp", dir=root)
        try:
            with os.fdopen(fd, 'w', encoding='utf-8', newline='\n') as handle: handle.write(text)
            os.replace(tmp, path)
        finally:
            if os.path.exists(tmp): os.unlink(tmp)
    return defined[target]

def get_source(context, requested=""):
    ob = getattr(context, "object", None)
    mods = [m for m in ob.modifiers if m.type == 'NODES' and m.node_group] if ob else []
    if requested:
        mod = next((m for m in mods if m.name == requested), None)
        return (mod.node_group,mod) if mod else (None,None)
    space = getattr(context,"space_data",None)
    if getattr(space,'type',None) == 'NODE_EDITOR':
        tree = getattr(space,'edit_tree',None)
        if tree and tree.bl_idname == 'GeometryNodeTree':
            return tree, next((m for m in mods if m.node_group == tree),None)
    active = getattr(ob.modifiers,'active',None) if ob else None
    mod = active if active in mods else (mods[0] if mods else None)
    return (mod.node_group,mod) if mod else (None,None)

def modifier_value(mod, identifier):
    """Return (is attribute driven, value), using the documented Blender 5.2 RNA API."""
    if bpy.app.version >= (5,2,0):
        prop = getattr(mod.properties.inputs, identifier)
        return getattr(prop,'type',None) == 'ATTRIBUTE', prop.value
    return bool(mod.get(identifier+"_use_attribute",False)), mod[identifier]

def export_modifier_asset(context, source, mod, asset_name, category, capture=True, include_datablocks=False, root=None):
    if not source or source.bl_idname != 'GeometryNodeTree':
        raise ValueError("Select a Geometry Nodes modifier or node group.")
    if not asset_name.strip(): raise ValueError("Enter an asset name.")
    root = Path(root).resolve() if root else personal_path(context)
    # Never export user edits into the read-only bundled library.
    if root == (Path(__file__).resolve().parent / 'assets').resolve():
        raise ValueError("Choose a writable personal folder outside the bundled assets.")
    ensure_personal_library(context, root)
    catalog = ensure_catalog(root, category)
    safe = re.sub(r'[^\w .-]+', '_',asset_name.strip(),flags=re.UNICODE).strip('. ')[:90] or 'Modifier Asset'
    if safe.upper() in {'CON','PRN','AUX','NUL',*(f'COM{i}' for i in range(1,10)),*(f'LPT{i}' for i in range(1,10))}: safe = 'Asset '+safe
    # Unique name: do not overwrite any previous saved asset.
    dest = root / (safe+'.blend')
    i=2
    while dest.exists():
        dest = root / (safe+f' {i:02d}.blend');i+=1
    group = source.copy()
    copied = 0; skipped = 0
    try:
        group.name = dest.stem
        group.is_modifier = True
        group.use_fake_user = True
        if 'parametric_suite_version' in group: del group['parametric_suite_version']
        if not group.asset_data: group.asset_mark()
        group.asset_data.catalog_id = catalog
        if not group.asset_data.description:
            group.asset_data.description = f"Reusable modifier asset saved from {source.name}"
        if not any(tag.name == 'Personal Asset' for tag in group.asset_data.tags):
            group.asset_data.tags.new('Personal Asset')
        for sock in group.interface.items_tree:
            if sock.item_type != 'SOCKET' or sock.in_out != 'INPUT' or not hasattr(sock,'default_value'):
                continue
            is_id = sock.socket_type in {'NodeSocketObject','NodeSocketCollection','NodeSocketMaterial','NodeSocketImage','NodeSocketTexture'}
            if is_id and not include_datablocks:
                if sock.default_value is not None: sock.default_value = None
                if capture and mod:
                    try:
                        _,value = modifier_value(mod,sock.identifier)
                        if value is not None: skipped+=1
                    except (AttributeError,KeyError,TypeError,RuntimeError): pass
                continue
            if not capture or mod is None: continue
            try:
                is_attribute,value=modifier_value(mod,sock.identifier)
                if is_attribute:
                    skipped+=1;continue
                if sock.socket_type == 'NodeSocketBool': value=bool(value)
                elif sock.socket_type == 'NodeSocketInt': value=int(value)
                elif sock.socket_type.startswith('NodeSocketFloat'): value=float(value)
                elif isinstance(value,bpy.types.ID) and not include_datablocks:
                    skipped+=1;continue
                elif hasattr(value,'__iter__') and not isinstance(value,(str,bytes,bpy.types.ID)): value=tuple(value)
                sock.default_value=value
                copied+=1
            except (AttributeError,KeyError,TypeError,ValueError,RuntimeError,OverflowError):
                skipped+=1
        # Write through a temporary path before installing the independent .blend.
        # A new filename is chosen every time; no existing asset is replaced.
        token = uuid.uuid4().hex
        temp = root / ('.parametric-'+token+'.blend')
        try:
            bpy.data.libraries.write(str(temp), {group}, path_remap='ABSOLUTE', fake_user=True, compress=True)
            if dest.exists(): raise FileExistsError(str(dest))
            os.replace(temp,dest)
        finally:
            if temp.exists(): temp.unlink()
    finally:
        bpy.data.node_groups.remove(group)
    return dest,copied,skipped

def refresh_browser(context):
    # Refresh only Asset Browsers; no mode changes or file opening.
    for window in context.window_manager.windows:
        for area in window.screen.areas:
            if area.type == 'FILE_BROWSER' and area.ui_type == 'ASSETS':
                try:
                    with context.temp_override(window=window,area=area):
                        if bpy.ops.asset.library_refresh.poll(): bpy.ops.asset.library_refresh()
                except (RuntimeError,TypeError,AttributeError): pass

class PARAMETRIC_OT_save_modifier_asset(bpy.types.Operator):
    bl_idname = "parametric.save_modifier_asset"
    bl_label = "Save Modifier as Asset"
    bl_description = "Create a reusable copy in the personal Asset Browser library without altering the current modifier"
    modifier_name: bpy.props.StringProperty(options={'HIDDEN','SKIP_SAVE'})
    asset_name: bpy.props.StringProperty(name="Asset Name",maxlen=100)
    category: bpy.props.EnumProperty(name="Category",items=[(c,c,"") for c in CATEGORIES],default='General')
    capture_settings: bpy.props.BoolProperty(name="Save Current Parameter Values",default=True)
    include_datablocks: bpy.props.BoolProperty(name="Include Object/Collection/Material Inputs",description="May embed project-specific datablocks and dependencies",default=False)
    @classmethod
    def poll(cls,context): return get_source(context)[0] is not None
    def invoke(self,context,event):
        tree,mod=get_source(context,self.modifier_name)
        if not tree:
            self.report({'ERROR'},'Select a Geometry Nodes modifier');return {'CANCELLED'}
        self.asset_name=tree.name+" Preset"
        if mod:self.modifier_name=mod.name
        return context.window_manager.invoke_props_dialog(self,width=380)
    def draw(self,context):
        layout=self.layout
        tree,mod=get_source(context,self.modifier_name)
        if tree:layout.label(text="Source: "+tree.name)
        layout.prop(self,'asset_name')
        layout.prop(self,'category')
        row=layout.row();row.enabled=mod is not None;row.prop(self,'capture_settings')
        layout.prop(self,'include_datablocks')
        layout.label(text="Destination: My Parametric Assets")
    def execute(self,context):
        tree,mod=get_source(context,self.modifier_name)
        try:
            path,copied,skipped=export_modifier_asset(context,tree,mod,self.asset_name,self.category,self.capture_settings,self.include_datablocks)
        except Exception as exc:
            self.report({'ERROR'},str(exc));return {'CANCELLED'}
        refresh_browser(context)
        self.report({'INFO'},f"Saved {path.stem}: {copied} values copied, {skipped} skipped. Refresh Asset Browser if needed.")
        return {'FINISHED'}

class PARAMETRIC_PT_asset_tools(bpy.types.Panel):
    bl_label = "Parametric Assets"
    bl_idname = "PARAMETRIC_PT_asset_tools"
    bl_space_type = 'PROPERTIES'
    bl_region_type = 'WINDOW'
    bl_context = 'modifier'
    @classmethod
    def poll(cls,context):
        ob=getattr(context,'object',None)
        return ob is not None and any(m.type=='NODES' and m.node_group for m in ob.modifiers)
    def draw(self,context):
        for mod in context.object.modifiers:
            if mod.type=='NODES' and mod.node_group:
                row=self.layout.row(align=True)
                row.label(text=mod.name)
                op=row.operator("parametric.save_modifier_asset",text="Save as Asset")
                op.modifier_name=mod.name

class PARAMETRIC_PT_node_asset_tools(bpy.types.Panel):
    bl_label = "Parametric Assets"
    bl_idname = "PARAMETRIC_PT_node_asset_tools"
    bl_space_type = 'NODE_EDITOR'
    bl_region_type = 'UI'
    bl_category = 'Parametric'
    @classmethod
    def poll(cls,context):
        return getattr(context.space_data,'tree_type',None)=='GeometryNodeTree' and get_source(context)[0] is not None
    def draw(self,context):
        self.layout.operator("parametric.save_modifier_asset",text="Save Modifier as Asset")

CLASSES=(PARAMETRIC_OT_save_modifier_asset,PARAMETRIC_PT_asset_tools,PARAMETRIC_PT_node_asset_tools)
