import sys, math, numpy as np
sys.path.insert(0, "/home/claude/v143/wan2gp-previs3d")
import bodypose as B
H = 1.78
P = dict(root=0.53, spine=0.05, chest=0.11, neck=0.14, head=0.04, shoulder=(0.115, 0.12), arm=(0.175, 0.15, 0.085), hip=0.055, leg=(0.245, 0.245))
PARENT = dict(hips='root', spine='hips', chest='spine', neck='chest', head='neck')
OFF = dict(root=(0, P['root'], 0), hips=(0, 0, 0), spine=(0, P['spine'], 0), chest=(0, P['chest'], 0), neck=(0, P['neck'], 0), head=(0, P['head'], 0))
for side, sign in (('l', 1), ('r', -1)):
    PARENT.update({f'{side}_shoulder': 'chest', f'{side}_elbow': f'{side}_shoulder', f'{side}_wrist': f'{side}_elbow',
                   f'{side}_hip': 'hips', f'{side}_knee': f'{side}_hip', f'{side}_ankle': f'{side}_knee'})
    OFF.update({f'{side}_shoulder': (sign * P['shoulder'][0], P['shoulder'][1], 0), f'{side}_elbow': (0, -P['arm'][0], 0), f'{side}_wrist': (0, -P['arm'][1], 0),
                f'{side}_hip': (sign * P['hip'], -0.02, 0), f'{side}_knee': (0, -P['leg'][0], 0), f'{side}_ankle': (0, -P['leg'][1], 0)})
ORDER = ['root', 'hips', 'spine', 'chest', 'neck', 'head'] + [f'{s}_{j}' for s in 'lr' for j in ('shoulder', 'elbow', 'wrist', 'hip', 'knee', 'ankle')]
def fk(rot):
    W, X = {}, {}
    for j in ORDER:
        R = B.matrix_xyz(rot.get(j, [0, 0, 0]))
        if j == 'root': W[j], X[j] = R, np.array(OFF[j]) * H
        else:
            W[j] = W[PARENT[j]] @ R; X[j] = X[PARENT[j]] + W[PARENT[j]] @ (np.array(OFF[j]) * H)
    pt = lambda j, v: X[j] + W[j] @ (np.array(v) * H)
    L = np.zeros((70, 3))
    L[B.NOSE] = pt('head', (0, 0.06, 0.07)); L[B.L_EAR] = pt('head', (0.055, 0.075, 0)); L[B.R_EAR] = pt('head', (-0.055, 0.075, 0))
    L[B.NECK] = X['neck']
    for s, (sh, el, wr, ix, md, pk, hp, kn, an, tb, ts, hl) in {'l': (5, 7, 62, 49, 53, 61, 9, 11, 13, 15, 16, 17), 'r': (6, 8, 41, 28, 32, 40, 10, 12, 14, 18, 19, 20)}.items():
        L[sh], L[el], L[wr] = X[f'{s}_shoulder'], X[f'{s}_elbow'], X[f'{s}_wrist']
        L[md] = pt(f'{s}_wrist', (0, -0.05, 0)); L[ix] = pt(f'{s}_wrist', (0, -0.045, 0.012)); L[pk] = pt(f'{s}_wrist', (0, -0.045, -0.012))
        L[hp], L[kn], L[an] = X[f'{s}_hip'], X[f'{s}_knee'], X[f'{s}_ankle']
        L[tb] = pt(f'{s}_ankle', (0.01, -0.03, 0.08)); L[ts] = pt(f'{s}_ankle', (-0.01, -0.03, 0.08)); L[hl] = pt(f'{s}_ankle', (0, -0.03, -0.03))
    return L
import re
src = open('/home/claude/v143/wan2gp-previs3d/web/js/figure.js').read()
def preset(name):
    import json, subprocess
    return json.loads(subprocess.run(['node', '--input-type=module', '-e', f"""
const L = ([x, y, z]) => [x, -y, -z];
const both = (side, right) => ({{[`r_${{side}}`]: right, [`l_${{side}}`]: L(right)}});
const arms = (shoulder, elbow) => ({{...both('shoulder', shoulder), ...both('elbow', elbow)}});
const legs = (hip, knee) => ({{...both('hip', hip), ...both('knee', knee)}});
const PRESETS = {src[src.index('export const PRESETS = {') + 23:src.index('export const BODIES')].rstrip().rstrip(';')};
console.log(JSON.stringify(PRESETS['{name}']));"""], capture_output=True, text=True).stdout)
worst_all = 0
for name in ['stand', 'walk', 'run', 'guard', 'punch', 'kick', 'sit', 'crouch', 'kneel', 'point', 'wave', 'arms_crossed', 'hands_up', 'lying', 'fall']:
    rot = preset(name)
    L = fk(rot)
    yaw = B._axis_angle(np.array([0, 1.0, 0]), math.radians(35))
    sam = (yaw @ L.T).T * np.array([1, -1, -1])
    out = B.joints_from_landmarks(sam.tolist())
    L2 = fk(out['joints'])
    keys = [5, 6, 7, 8, 41, 62, 9, 10, 11, 12, 13, 14, 15, 18, 0, 3, 4, 32, 53]
    c1, c2 = L[keys] - L[9:11].mean(0), L2[keys] - L2[9:11].mean(0)
    err = np.linalg.norm(c1 - c2, axis=1).max()
    worst_all = max(worst_all, err)
    print(f"{name:13s} yaw {out['yaw']:6.1f} worst {err*100:5.1f} cm")
