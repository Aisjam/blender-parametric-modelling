# Parametric Modelling Suite

[← Back to Aisjam's Blender Tools](https://github.com/Aisjam/Blender)
Version 0.1.1 — Aisjam

![Ten modifiers in the example scene](docs/preview.png)

A native, non-destructive Geometry Nodes modifier asset library. Each of the ten tools is a separate editable node group; after a modifier is appended to a project, no Python or external dependency is needed to evaluate it.

**Runtime tested:** Blender 4.3.2. Built using native modifier assets to avoid reliance on version-specific custom panels. Blender 5.2 catalog integration matches Blender's documented catalog format; 5.2.1 itself was not available for runtime testing.

## Build an installable extension ZIP

Clone this repository and run Blender's extension builder from the repository root:

```sh
blender --command extension build --source-dir . --output-filepath ../Parametric-Modelling-Suite-v0.1.1.zip
```

On Windows, use the full path to `blender.exe` if Blender is not in your PATH.

## Install (recommended)

1. Disable old standalone Loft add-ons to avoid duplicated controls.
2. In Blender, go to Edit > Preferences > Add-ons, open the dropdown and choose Install from Disk. Select the extension ZIP without extracting.
3. Enable Parametric Modelling Suite. It attempts to register its bundled asset library automatically. If needed, expand the extension's preferences and click Register Parametric Asset Library, then Save Preferences.
4. In Object Mode, select a mesh, then use Add Modifier > Parametric > category > tool. Blender 5.2 skips the Geometry Nodes top-level catalogue; older releases may put Parametric beneath Geometry Nodes.
5. If the assets do not appear, refresh the Asset Browser or restart Blender. Check Preferences > Asset Libraries (or File Paths in older Blender): the library path must be the bundled `assets` folder. F3 > Add Parametric Modifier is a direct fallback that works without catalog discovery.

## Manual install (no add-on required)

Extract the ZIP into a persistent folder. In Edit > Preferences > Asset Libraries (File Paths in 4.x), add its **assets** directory as a local library. Do not point Blender at the ZIP or the examples folder. Save preferences. The assets appear in your Asset Browser and Add Modifier menus wherever Blender supports modifier assets.

## Save your own modifier assets (new in 0.1.1)

All ten shipped node groups are already marked as assets, with their **Modifier** usage flag enabled. The bundled library is available without saving each group individually.

To save a customised version:
1. Select an object with a Geometry Nodes modifier.
2. Open the Modifiers tab and expand **Parametric Assets**. Click **Save as Asset** beside the desired modifier. Alternatively use the Geometry Nodes editor's N sidebar > Parametric, or F3 > Save Modifier as Asset.
3. Name it and pick a workflow category. Leave Save Current Parameter Values enabled to make the current constant parameter values defaults on the saved copy.
4. The tool creates an independent .blend in the writable **My Parametric Assets** asset library. It appears under Parametric > My Assets in the modifier menu, and in the Asset Browser. Refresh the Asset Browser if needed.
5. The original node group and modifier remain unchanged. Existing files are never intentionally overwritten; repeated names produce numbered files.

Choose a permanent Personal Asset Folder in the extension preferences if desired. Otherwise the default is Blender's version-specific user data directory. The library is registered automatically when the first asset is saved; save Blender preferences to retain the registration. Your saved asset files stay in this separate library when you update or disable the extension. Use the Asset Libraries preferences to register that folder again in another Blender version.

By default, the export copies constant modifier inputs but omits object, collection, material, image and texture input references. Reassign those references when using the asset. You can explicitly include datablock inputs; their dependencies may be written into the asset file. Attribute-driven values are not converted to interface defaults. Any dependencies directly referenced by the node graph itself may be included by Blender. This saves an editable modifier group, not a baked mesh or the entire scene/modifier stack.

## Workflow

| Catalogue | Modifier | How to use |
| --- | --- | --- |
| Form | Loft | Add to a mesh host. Assign one open Guide Curve and a collection of two or more closed, planar, un-beveled curve profiles placed at stations along the guide. Match seam points and winding. Adjust Profile Resolution, Path Resolution, interpolation, twist, caps and UVs. |
| Form | Sweep | Apply to a mesh edge chain or supply a guide curve and enable Use Guide Object. Round/elliptical or rectangular width and height, resolution, caps; custom closed planar XY curve profile with Use Custom Profile. |
| Structure | Frame | Add to a wireframe mesh, a polygon mesh, or a supplied guide. Edge Mode: 0 all, 1 boundaries (including loose edges), 2 sharp edges. Set threshold, rectangular beam width/depth and caps. |
| Structure | Lattice | Default produces an XY structural grid. Set columns, rows, width, height and strut dimensions. Disable Generate Grid to follow input mesh edges, optionally subdividing the input first. |
| Surface | Panel | Apply to mesh faces or enable Generate Grid. Subdivide, set proportionate gap, thickness, material and keep source. Positive thickness produces closed panels; zero thickness produces inset surfaces. |
| Surface | Facade | Apply to face mesh or enable Generate Grid; modules are instanced at the face centres, aligned along face normals. Supply a collection, Use Modules, and optional random selection. Fit Face Area scales by sqrt(area); scale axes and Fit Factor control fit. |
| Distribution | Rail | Apply to mesh edges or enable Use Guide Object and supply a curve. Set spacing, or enable Use Count and set count per spline. Modules align local X along tangent; Use Surface Faces switches to face centre placement with normals and subdivision. |
| Distribution | Scatter | Add to a surface mesh. Set density, distribution seed, surface alignment, module collection, random module selection, scale range and random yaw. |
| Detail | Trim | Apply to the edges of a mesh. Default Edge Mode 1 uses boundary edges; 0 all, 2 sharp. Optional supplied guide and custom closed XY cross-section; profile offset, width, height, resolution, caps. |
| Detail | Cable | Apply to a path or enable the guide object. Radius, circular resolution, solid end caps, optional open-ended hollow pipe with wall thickness. |

### Module sources (Rail, Facade, Scatter)
A simple cube preview is used until Use Modules is enabled and a nonempty collection supplied. Each child is a candidate; source origins should be at the intended placement point. Module Scale adjusts local XYZ. Random Module and Seed control selection. Instances remain lightweight by default; enable Realize Instances when a downstream operation needs actual mesh geometry. For Rail, author objects along local X; for Facade and Scatter, local Z is outward/up.

### Example file
Open `examples/Parametric Examples.blend` directly. There are ten sample objects with their live modifiers and the three source profiles for Loft. Select any object and edit its modifier inputs. For curves and custom profiles, source objects can be hidden from rendering. Do not put a modifier host inside its own source collection or select itself as the guide.

### Scope of this first release
- Native node assets are individually reusable; this is a foundation with ten working modifiers, not a full architectural production system.
- Panel supports face-based subdivision and uniform rectangular grids (not elaborate patterns, rivets or automatic trim-sheet mapping). Gap is a ratio, not an exact global distance on arbitrary polygons. Coincident panels can weld at zero gap.
- Frame and Lattice create swept struts; crossings are not boolean-unioned or engineered joints.
- Facade uses face-centre placement and approximate area fit, not irregular shape-aware clipping or floor/window rule grammars. Orient source geometry or rotate the host for walls.
- Rail is a fresh native path/face-distribution implementation, not a port of a proprietary product or a verified merge of an earlier independent Rail add-on. No weighted/end/segment rules in this release.
- Scatter is random density distribution, not collision exclusion or rulesets.
- Trim uses Blender curve-to-mesh corner handling; no custom joint algorithm.
- Cable hollow mode creates open-ended inner and outer surfaces (no annular end faces); wall thickness is clamped to keep the inner radius positive.
- Sweep/Trim custom profiles must be planar XY curve geometry; guide paths must contain curves or mesh edges. No automatic roll correction beyond Blender's curve frames.
- Only Loft provides explicit generated UVs; other tools do not yet provide a standardised world-scale UV or trim-sheet system.
- Geometry remains non-destructive until the modifier is applied. Source mesh is preserved in the data block even with Keep Source off.

## Development
`build_assets.py` authors the native graphs, including the prebuilt Loft graph in `loft_source.blend`. Run with Blender in background mode to regenerate assets; `validate_and_examples.py` loads them independently, runs regression checks, and builds the example file. No Python needs to run on a user's machine to evaluate a saved modifier.

Tests in Blender 4.3.2 (including test_asset_export.py for modifier asset persistence): all ten asset files append independently, generate finite non-empty mesh geometry on prepared inputs; Loft caps, closed Panel thickness, spacing/count changes, grid density changes, Cable hollow/solid, external module collections, Rail surface mode, native library registration and fallback add operator.

---

## Support & Connect

If you find this tool useful, consider giving the repository a ⭐ on GitHub. It helps others discover the project and supports the continued development of free creative tools.

- [Website](https://aisjam.com.au/)
- [GitHub](https://github.com/Aisjam)
- [YouTube — Aisjam](https://www.youtube.com/@Aisjam)
- [YouTube — Aisjam 3D](https://www.youtube.com/@aisjam3D)
- [YouTube — Aisjam Immersive](https://www.youtube.com/@AisjamImmersive)
- [Explore more Blender tools](https://github.com/Aisjam/Blender)

Created by [Aisjam](https://aisjam.com.au/)
