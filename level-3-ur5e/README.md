# Level 3 · UR5e welding cell

The UR5e runs HoloWeld's straight pass and circular weave on the Stage 1
bench, clamps, and seam. Its base is shifted 25 mm along station X to fit
the bench. Arc and bead deposition use a geometric process model.

## Browser

From the repository root:

```bash
./level-3-ur5e/launch.sh
```

Open [Level 3](http://127.0.0.1:4186/level-3/), then select **Weld → Run straight
pass** or **Run circular weave**. The seam audit shows which bins received a bead.

## Native MuJoCo

On macOS, run this from the repository root with `uv` installed:

```bash
uv run --python 3.12 --with mujoco==4.1.0 -- mjpython level-3-ur5e/mujoco_cell.py --viewer
```

Both programs loop in the viewer. Choose one with `--pattern straight` or
`--pattern weave`. For a headless audit, use `python` in place of `mjpython` and
omit `--viewer`.
