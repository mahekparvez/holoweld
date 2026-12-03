"""Validate the exported source geometry and textures without a Unity installation."""
import hashlib
import json
import math
from pathlib import Path

root = Path(__file__).resolve().parents[2]
resources = root / 'stage-2-mixed-reality/Unity/Assets/Resources'
factory = json.loads((resources / 'Factory/Factory.json').read_text())
source = root / factory['source']
assert factory['sourceSha256'] == hashlib.sha256(source.read_bytes()).hexdigest(), 'Factory export is stale'
assert factory['version'] == 1
assert len(factory['obstacles']) == 7
for geometry in factory['geometries']:
    vertices, normals, uv, indices = (geometry[k] for k in ('vertices', 'normals', 'uv', 'triangles'))
    assert len(vertices) == len(normals) and len(vertices) % 3 == 0
    assert len(uv) == len(vertices) // 3 * 2
    assert len(indices) % 3 == 0
    assert all(isinstance(i, int) and 0 <= i < len(vertices) // 3 for i in indices)
    assert all(math.isfinite(v) for v in vertices + normals + uv)
    for i in range(0, len(normals), 3):
        assert abs(math.sqrt(sum(v*v for v in normals[i:i+3])) - 1) < 1e-5
for item in factory['items']:
    if item.get('line'):
        assert item['name'] == 'Seam guide'
        assert len(item['points']) == 6
        assert all(abs(a-b) < 1e-7 for a,b in zip(item['points'], [0.205, 0.85935, 0, 0.319, 0.85935, 0]))
        continue
    assert 0 <= item['geometry'] < len(factory['geometries'])
    assert 0 <= item['material'] < len(factory['materials'])
    assert len(item['position']) == len(item['scale']) == 3 and len(item['rotation']) == 4
    assert all(math.isfinite(v) for k in ('position','rotation','scale') for v in item[k])
    assert abs(sum(v*v for v in item['rotation']) - 1) < 1e-5
for material in factory['materials']:
    if material['texture']:
        assert (resources / (material['texture']+'.bytes')).stat().st_size == material['width']*material['height']*4
labels = [m['labels'] for m in factory['materials'] if m['labels']]
assert ['WELD BAY', 'SMAW  /  ROBOTICS LAB'] in labels
assert ['HW / 01', 'SO-101  •  SMAW'] in labels
assert ['SMAW', 'POWER UNIT'] in labels
# The original 8 m × 7 m floor must survive the port (the earlier Unity room was smaller).
assert any(max(g['vertices'][::3])-min(g['vertices'][::3]) == 8 for g in factory['geometries'])
print(f"Factory verified: {len(factory['items'])} objects, {len(factory['geometries'])} meshes, source hash and texture sizes agree.")
