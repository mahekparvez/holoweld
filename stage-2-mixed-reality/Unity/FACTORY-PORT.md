# Original factory in Unity

Open this folder in **Unity 2022.3.62f1**, then select **HOLOWELD → Open Workshop**.
The first import creates an editable factory scene; press Play for the SO-101 weld demos.
If you opened an earlier version, select **HOLOWELD → Rebuild Factory From Source Export**
once to replace the old simplified room. This replaces the generated environment;
keep custom work in a separate scene or prefab before rebuilding.

The factory is the original `stage-1-simulation/src/scene.ts` environment, exported
by executing its `buildRoom` and `buildBench` functions. It includes the full-size
floor, both walls, wall ribs and braces, light fixtures, both drawer cabinets,
conduits, boundary stripes, bench feet and shelf, steel coupons, clamps, seam
guide, power unit and curved cables. The original SO-101 mesh resources and
straight/weave reference playback remain in the existing Unity controller.

The export contains 152 render objects, 151 meshes, three deterministic surface
textures and seven obstacle bounds. The bounds are reference data, not a Unity
collision solver. Geometry has the same meter units and numeric transforms as
the source; triangle winding is reversed for Unity. Signs use native TextMesh
lettering, and Standard materials approximate the original Three.js materials.
The seam guide is a solid line instead of a dashed line. Lighting and effects
use the existing Unity implementation, so this is not a pixel-identical render.

`Assets/HoloWeldGenerated/Workshop.unity` is generated on import. Factory geometry
is baked into editable GameObjects and assets under `Assets/HoloWeldGenerated`;
the robot and playback effects are created on entering Play mode. The generated
folder stays gitignored and is recreated from checked-in resources.

## Regenerate after changing the browser factory

From the repository root:

```sh
npm --prefix stage-1-simulation ci --ignore-scripts
node stage-2-mixed-reality/tools/export-factory.mjs
python3 stage-2-mixed-reality/tools/verify-factory.py
python3 stage-2-mixed-reality/tools/verify-workshop.py
```

Then use **HOLOWELD → Rebuild Factory From Source Export** in Unity.
The checked-in export makes Node unnecessary for opening and running Unity.

## HoloLens

Use the existing [Windows build and installation instructions](START-HERE.md).
The environment stays under the placement root, so the headset can place it
with the same gesture as before. This change does not add hand-to-tool control,
network teleoperation or welding physics.

## Verification

The exporter and resource validators run without Unity. They verify source
provenance, finite mesh data, valid indices, normalized rotations and normals,
texture dimensions, original floor extent, labels, reference trajectories and
robot resources. The existing browser TypeScript/production build is also checked.

Unity is not installed in the implementation workspace. C# compilation, editor
import, rendering, UWP export, HoloLens performance and physical headset behavior
remain unverified. No Unity build or headset test is claimed.
