"""Run HoloWeld Level 3 in MuJoCo with the Menagerie UR5e."""
import argparse
from contextlib import nullcontext
import json
import math
from pathlib import Path
import time
import xml.etree.ElementTree as ET

import mujoco
import numpy as np

ASSETS = Path(__file__).resolve().parents[1] / "stage-1-simulation" / "public" / "ur5e"
BASE = (0.025, 0, 0.836)
PLATE = 0.859
START, END = 0.205, 0.319
ROOT = 0.047
LENGTH = 0.092
DIRECTION = np.array([-0.3, 0, -1])
DIRECTION /= np.linalg.norm(DIRECTION)
HOME = [0.56907548, -1.84088243, -2.35660535, 2.37915454, -1.72626010, 0]


def numbers(node, name, default):
    return list(map(float, node.get(name, default).split()))


def station_box(world, name, x, y, z, width, height, depth, color):
    ET.SubElement(world, "geom", name=name, type="box", pos=f"{x} {-z} {y}",
                  size=f"{width/2} {depth/2} {height/2}", rgba=color)


def build_model():
    root = ET.parse(ASSETS / "ur5e.xml").getroot()
    root.find("compiler").set("meshdir", str(ASSETS / "assets"))
    world = root.find("worldbody")
    world.find("body").set("pos", " ".join(map(str, BASE)))
    wrist = world.find(".//body[@name='wrist_3_link']")
    attachment = wrist.find("site[@name='attachment_site']")
    tool = ET.SubElement(wrist, "body", name="electrode_holder", pos=attachment.attrib["pos"],
                         quat=attachment.attrib["quat"])
    ET.SubElement(tool, "geom", name="holder", type="capsule", size=".012", mass=".08",
                  fromto=f"0 0 .012 0 0 {ROOT}", rgba=".18 .20 .22 1")
    # The electrode shortens during the program. Its visible length is updated
    # in the viewer, and its measured tip drives the shared process rules.
    ET.SubElement(tool, "site", name="tip", pos=f"0 0 {ROOT + LENGTH}", size=".0017",
                  rgba="0 0 0 0")

    ET.SubElement(world, "light", pos="0.2 -0.7 2.5", dir="0 0 -1")
    ET.SubElement(world, "geom", name="floor", type="plane", size="4 4 .1",
                  rgba=".26 .30 .32 1")
    def box(name, x, y, z, width, height, depth, color):
        station_box(world, name, x, y, z, width, height, depth, color)
    steel = ".37 .42 .45 1"
    frame = ".19 .22 .24 1"
    silver = ".65 .70 .74 1"
    box("wall", .70, 1.43, -1.12, 7, 2.9, .08, frame)
    box("bench_top", .354, .814, 0, .83, .041, .58, steel)
    box("bench_apron", .354, .782, 0, .81, .024, .554, frame)
    for i, x in enumerate((.006, .695)):
        for j, z in enumerate((-.227, .227)):
            box(f"leg_{i}_{j}", x, .39, z, .052, .77, .052, frame)
            box(f"foot_{i}_{j}", x, .018, z, .081, .018, .081, steel)
    for i, z in enumerate((-.227, .227)):
        box(f"crossbar_{i}", .35, .26, z, .70, .037, .04, frame)
    box("shelf", .35, .27, 0, .73, .026, .49, frame)
    for i, side in enumerate((-1, 1)):
        box(f"underplate_{i}", .262, .843, side*.075, .146, .016, .043, frame)
        box(f"coupon_{i}", .262, PLATE-.004, side*.05, .154, .008, .0975, silver)
    for i, x in enumerate((.211,.323)):
        for j, z in enumerate((-.087,.087)):
            box(f"clamp_mount_{i}_{j}", x, .8445, z, .029, .015, .022, frame)
            box(f"clamp_body_{i}_{j}", x, .861, z+math.copysign(.008,z),
                .026, .018, .022, ".80 .43 .10 1")
            box(f"clamp_screw_{i}_{j}", x, .866, z, .006, .032, .006, silver)
            box(f"clamp_handle_{i}_{j}", x, .88, z, .026, .005, .005, frame)
    box("power_unit", .87, .548, -.23, .234, .173, .216, ".64 .29 .12 1")
    return root


def browser_model(root):
    robot = root.find("worldbody/body")
    palette = {m.attrib["name"]: numbers(m, "rgba", "1 1 1 1")
               for m in root.findall("asset/material")}
    defaults = {}
    def gather(node, settings):
        settings = {**settings, **(node.find("joint").attrib if node.find("joint") is not None else {})}
        if node.get("class"):
            defaults[node.get("class")] = settings
        for child in node.findall("default"):
            gather(child, settings)
    gather(root.find("default"), {})
    def parse(body):
        name = body.get("name")
        link = dict(name=name, pos=numbers(body, "pos", "0 0 0"),
                    quat=numbers(body, "quat", "1 0 0 0"), meshes=[], boxes=[],
                    children=[parse(child) for child in body.findall("body")])
        joint = body.find("joint")
        if joint is not None:
            settings = {**defaults[joint.get("class")], **joint.attrib}
            link.update(joint=settings["name"], limits=list(map(float, settings["range"].split())),
                        axis=list(map(float, settings["axis"].split())))
        for geom in body.findall("geom"):
            pos = numbers(geom, "pos", "0 0 0")
            quat = numbers(geom, "quat", "1 0 0 0")
            if geom.get("mesh"):
                link["meshes"].append(dict(file=geom.get("mesh")+".obj", pos=pos, quat=quat,
                                           color=palette[geom.get("material")][:3]))
            elif geom.get("class") in ("collision", "eef_collision"):
                radius, half_length = numbers(geom, "size", "0 0")
                if geom.get("class") == "collision":
                    half_length += radius * .5
                link["boxes"].append(dict(pos=pos, quat=quat, half=[radius, radius, half_length]))
        return link
    robot.set("pos", "0 0 0")
    (ASSETS / "model.json").write_text(json.dumps(
        {"link": parse(robot), "base": [BASE[0], BASE[2], -BASE[1]], "home": HOME,
         "toolRoot": [0, 0, .012], "electrodeRoot": [0, 0, ROOT], "electrodeAxis": [0, 0, 1]},
        separators=(",", ":")) + "\n")


def measured_tip(data, length):
    tool = data.body("electrode_holder")
    direction = tool.xmat.reshape(3, 3)[:, 2]
    return tool.xpos + (ROOT + length)*direction, direction


def inverse(model, data, target, length):
    jacp, jacr = np.zeros((3, 6)), np.zeros((3, 6))
    tool = model.body("electrode_holder").id
    limits = model.actuator_ctrlrange
    for _ in range(180):
        mujoco.mj_forward(model, data)
        tip, direction = measured_tip(data, length)
        residual = np.r_[target - tip, .12*(DIRECTION - direction)]
        if np.linalg.norm(residual) < .00005:
            return data.qpos.copy()
        mujoco.mj_jac(model, data, jacp, jacr, tip, tool)
        jacobian = np.vstack((jacp, .12*np.cross(jacr.T, direction).T))
        step = jacobian.T @ np.linalg.solve(jacobian @ jacobian.T + .003**2*np.eye(6), residual)
        data.qpos[:] = np.clip(data.qpos + np.clip(step, -.18, .18), *limits.T)
    raise RuntimeError(f"IK failed at {target}")


def marker(scene, kind, a, b, radius, color, emission=0):
    geom = scene.geoms[scene.ngeom]
    mujoco.mjv_initGeom(geom, kind, np.full(3, radius), a, np.eye(3).ravel(),
                        np.asarray(color, dtype=np.float32))
    if b is not None:
        mujoco.mjv_connector(geom, kind, radius, a, b)
    geom.emission = emission
    scene.ngeom += 1


def show_weld(scene, data, length, beads, pool):
    scene.ngeom = 0
    sphere, capsule = mujoco.mjtGeom.mjGEOM_SPHERE, mujoco.mjtGeom.mjGEOM_CAPSULE
    for point in beads:
        marker(scene, sphere, point, None, .0019, [.36,.31,.26,1])
    tip, direction = measured_tip(data, length)
    marker(scene, capsule, tip - length * direction, tip, .0017, [.62,.60,.56,1])
    if pool is not None:
        marker(scene, capsule, tip, pool, .0015, [.65,.85,1,1], 1)
        marker(scene, sphere, pool, None, .0032, [1,.49,.10,1], .9)


def run(model, pattern, data=None, viewer=None):
    data = mujoco.MjData(model) if data is None else data
    ik = mujoco.MjData(model)
    lock = viewer.lock if viewer else nullcontext
    length = LENGTH
    ik.qpos[:] = HOME
    previous = inverse(model, ik, np.array([START,0,PLATE+.004]), length)
    with lock():
        mujoco.mj_resetData(model, data)
        data.qpos[:] = previous
        mujoco.mj_forward(model, data)
    beads, errors, coverage = [], [], set()
    contacts = 0
    stiffness = model.actuator_gainprm[:,0]
    damping = -model.actuator_biasprm[:,2]
    speed = 0.
    last = measured_tip(data, length)[0]
    dt = model.opt.timestep
    substeps = 8
    period = dt*substeps
    for t in np.arange(period, 12, period):
        started = time.monotonic()
        amplitude = .0025*.65 if pattern == "weave" else 0.
        x = START + t*.011 + math.sin(t*5)*amplitude
        if x > END:
            break
        target = np.array([x, -(1-math.cos(t*5))*amplitude, PLATE+.004])
        command = inverse(model, ik, target, length)
        velocity = (command - previous)/period
        with lock():
            for substep in range(1, substeps+1):
                desired = previous + substep/substeps*(command-previous)
                data.ctrl[:] = np.clip(desired + (data.qfrc_bias + damping*velocity)/stiffness,
                                       *model.actuator_ctrlrange.T)
                mujoco.mj_step(model, data)
                contacts += data.ncon
            mujoco.mj_kinematics(model, data)
            tip, direction = measured_tip(data, length)
        errors.append(np.linalg.norm(tip-target))
        speed += (np.linalg.norm(tip[:2]-last[:2])/period - speed)*.2
        last = tip
        previous = command
        gap = tip[2]-PLATE
        pool = None
        if (START-.002 <= tip[0] <= END+.002 and abs(tip[1]) < .008
                and .0015 <= gap <= .0075 and -direction[2] >= math.cos(math.radians(40))
                and length > .025 and not data.ncon):
            length = max(.025, length-period*.0012)
            pool = np.array([tip[0], tip[1], PLATE+.0009])
            if .003 <= speed <= .032 and (not beads or np.linalg.norm(pool-beads[-1])>.00125):
                beads.append(pool)
                coverage.add(int(np.clip((pool[0]-START)/.002,0,56)))
        if viewer:
            if not viewer.is_running():
                return False
            with lock():
                show_weld(viewer.user_scn, data, length, beads, pool)
            viewer.sync()
            time.sleep(max(0,period-(time.monotonic()-started)))
    if viewer:
        with lock():
            show_weld(viewer.user_scn, data, length, beads, None)
        viewer.sync()
    print(f"{pattern}: {len(coverage)}/57 seam bins, {len(beads)} bead samples, "
          f"{np.sqrt(np.mean(np.square(errors)))*1000:.2f} mm RMS, {contacts} contacts",
          flush=True)
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--viewer", action="store_true")
    parser.add_argument("--pattern", choices=["straight", "weave", "both"], default="both")
    parser.add_argument("--export-browser", action="store_true")
    args = parser.parse_args()
    root = build_model()
    if args.export_browser:
        browser_model(root)
        return
    model = mujoco.MjModel.from_xml_string(ET.tostring(root, encoding="unicode"))
    patterns = ("straight", "weave") if args.pattern == "both" else (args.pattern,)
    if args.viewer:
        from mujoco import viewer
        data = mujoco.MjData(model)
        data.qpos[:] = HOME
        mujoco.mj_forward(model, data)
        with viewer.launch_passive(model, data) as window:
            window.cam.lookat[:] = [.22,0,.99]
            window.cam.distance = 1.32
            window.cam.azimuth = 135
            window.cam.elevation = -22
            while window.is_running():
                for pattern in patterns:
                    if not run(model, pattern, data, window):
                        return
                    time.sleep(2)
    else:
        for pattern in patterns:
            run(model, pattern)


if __name__ == "__main__":
    main()
