"""Parametric Modelling Suite — native Geometry Nodes asset library."""
import bpy
from pathlib import Path
import os
from . import save_assets

PACKAGE = __package__ or __name__
ASSETS = Path(__file__).resolve().parent / "assets"
NAME = "Parametric Modelling Suite"
TOOLS = ("Loft", "Sweep", "Frame", "Lattice", "Panel", "Facade", "Rail", "Scatter", "Trim", "Cable")
_registered_path = None

def _canonical(path):
    return os.path.normcase(os.path.realpath(bpy.path.abspath(str(path))))

def _library():
    collection = bpy.context.preferences.filepaths.asset_libraries
    path = _canonical(ASSETS)
    return collection, next((lib for lib in collection if _canonical(lib.path) == path), None)

def _ensure_library():
    global _registered_path
    libs, lib = _library()
    if lib is None:
        lib = libs.new(name=NAME, directory=str(ASSETS))
        _registered_path = _canonical(ASSETS)
    return lib

def _deferred_registration():
    try:
        _ensure_library()
    except Exception as exc:
        # A manual asset-folder installation and the fallback operator remain available.
        print("Parametric: library registration failed:", exc)
    return None

class PARAMETRIC_OT_register_library(bpy.types.Operator):
    bl_idname = "parametric.register_library"
    bl_label = "Register Parametric Asset Library"
    bl_description = "Add the bundled native modifier assets to Blender's asset libraries"
    def execute(self, context):
        try:
            _ensure_library()
        except Exception as exc:
            self.report({'ERROR'}, str(exc)); return {'CANCELLED'}
        self.report({'INFO'}, "Parametric library registered. Save Preferences if required.")
        return {'FINISHED'}

class PARAMETRIC_OT_add_modifier(bpy.types.Operator):
    bl_idname = "object.parametric_modifier_add"
    bl_label = "Add Parametric Modifier"
    bl_description = "Choose one of the bundled Parametric Geometry Nodes modifiers"
    bl_options = {'REGISTER', 'UNDO'}
    bl_property = "tool"
    tool: bpy.props.EnumProperty(name="Modifier", items=[(name.upper(), name, "") for name in TOOLS])
    @classmethod
    def poll(cls, context):
        ob = context.object
        return ob is not None and ob.mode == 'OBJECT' and ob.type in {'MESH','CURVE','CURVES','FONT','POINTCLOUD','VOLUME'}
    def invoke(self, context, event):
        context.window_manager.invoke_search_popup(self)
        return {'RUNNING_MODAL'}
    def execute(self, context):
        name = next(x for x in TOOLS if x.upper() == self.tool)
        mod = None
        try:
            group = next((g for g in bpy.data.node_groups if g.bl_idname == 'GeometryNodeTree' and g.get('parametric_suite_version') == '0.1.0' and g.name == name), None)
            if group is None:
                with bpy.data.libraries.load(str(ASSETS / (name + ".blend")), link=False) as (src, dst):
                    if name not in src.node_groups:
                        raise RuntimeError("Bundled modifier not found")
                    dst.node_groups = [name]
                group = dst.node_groups[0]
            mod = context.object.modifiers.new(name, 'NODES')
            mod.node_group = group
            context.object.update_tag()
        except Exception as exc:
            if mod is not None:
                context.object.modifiers.remove(mod)
            self.report({'ERROR'}, str(exc)); return {'CANCELLED'}
        return {'FINISHED'}

class PARAMETRIC_preferences(bpy.types.AddonPreferences):
    bl_idname = PACKAGE
    personal_directory: bpy.props.StringProperty(name="Personal Asset Folder", subtype="DIR_PATH", description="Optional custom folder for saved modifier assets; blank uses Blender user data")
    def draw(self, context):
        layout = self.layout
        layout.label(text="Native modifier assets: Add Modifier > Parametric")
        layout.operator("parametric.register_library", text="Register Parametric Asset Library")
        layout.label(text="Fallback: F3 > Add Parametric Modifier")
        layout.label(text="Manual library folder:")
        layout.label(text=str(ASSETS))
        layout.prop(self,"personal_directory")
        layout.label(text="Save Modifier as Asset is available in Modifiers and F3.")

CLASSES = (PARAMETRIC_OT_register_library, PARAMETRIC_OT_add_modifier, PARAMETRIC_preferences) + save_assets.CLASSES
def register():
    for cls in CLASSES: bpy.utils.register_class(cls)
    # Add-on registration can occur while Blender restricts its context.
    if not bpy.app.timers.is_registered(_deferred_registration):
        bpy.app.timers.register(_deferred_registration, first_interval=0.2)

def unregister():
    if bpy.app.timers.is_registered(_deferred_registration):
        bpy.app.timers.unregister(_deferred_registration)
    # Don't remove the asset library if pre-existing or manually created.
    global _registered_path
    if _registered_path:
        try:
            libs, lib = _library()
            if lib is not None and _canonical(lib.path) == _registered_path:
                libs.remove(lib)
        except Exception as exc:
            print("Parametric: library removal deferred:",exc)
    _registered_path = None
    for cls in reversed(CLASSES): bpy.utils.unregister_class(cls)
