// A posable clay figure: a joint hierarchy dressed as an articulated artist's mannequin, sized from its height, standing on its feet.
// Facing +Z unrotated; its left side is +X. Joint rotations are Euler XYZ in degrees.
import * as THREE from 'three';
import {t} from './i18n.js';

export const POSES = ['stand', 'walk', 'run', 'guard', 'punch', 'kick', 'sit', 'crouch', 'kneel', 'jump', 'lying', 'swim', 'point', 'wave', 'arms_crossed', 'hands_up', 'fall'];
export const JOINTS = ['root', 'hips', 'spine', 'chest', 'neck', 'head', 'l_shoulder', 'l_elbow', 'l_wrist', 'r_shoulder', 'r_elbow', 'r_wrist',
  'l_hip', 'l_knee', 'l_ankle', 'r_hip', 'r_knee', 'r_ankle'];
export const JOINT_LABELS = {root: t('Whole body'), hips: t('Hips'), spine: t('Waist'), chest: t('Chest'), neck: t('Neck'), head: t('Head'),
  l_shoulder: t('Left shoulder'), l_elbow: t('Left elbow'), l_wrist: t('Left wrist'), r_shoulder: t('Right shoulder'), r_elbow: t('Right elbow'), r_wrist: t('Right wrist'),
  l_hip: t('Left hip'), l_knee: t('Left knee'), l_ankle: t('Left ankle'), r_hip: t('Right hip'), r_knee: t('Right knee'), r_ankle: t('Right ankle')};
export const POSE_LABELS = {stand: t('Standing'), walk: t('Walking'), run: t('Running'), guard: t('Fighting guard'), punch: t('Punch'), kick: t('Front kick'), sit: t('Sitting'),
  crouch: t('Crouching'), kneel: t('Kneeling'), jump: t('Jumping'), lying: t('Lying down'), swim: t('Swimming'), point: t('Pointing'), wave: t('Waving'), arms_crossed: t('Arms crossed'),
  hands_up: t('Hands up'), fall: t('Falling')};

// Mirror a right-side rotation onto the left side (the body is symmetric across X).
const L = ([x, y, z]) => [x, -y, -z];
const both = (side, right) => ({[`r_${side}`]: right, [`l_${side}`]: L(right)});
const arms = (shoulder, elbow) => ({...both('shoulder', shoulder), ...both('elbow', elbow)});
const legs = (hip, knee) => ({...both('hip', hip), ...both('knee', knee)});

// Shoulders and hips: negative x raises the limb forwards, z swings it sideways (r: negative z outwards). Knees: positive x bends.
// Elbows: negative x bends the forearm forwards. Spine, chest, neck, head: positive x leans forwards.
export const PRESETS = {
  stand: {...arms([4, 0, -8], [-15, 0, 0])},  // v231: the elbows a little bent, as a body at rest holds them
  walk: {r_shoulder: [-22, 0, -6], l_shoulder: [20, 0, 6], r_elbow: [-18, 0, 0], l_elbow: [-12, 0, 0],
    r_hip: [18, 0, 0], r_knee: [12, 0, 0], l_hip: [-24, 0, 0], l_knee: [8, 0, 0], r_ankle: [-8, 0, 0]},
  run: {spine: [12, 0, 0], head: [-8, 0, 0], r_shoulder: [-55, 0, -8], r_elbow: [-95, 0, 0], l_shoulder: [45, 0, 8], l_elbow: [-80, 0, 0],
    l_hip: [-65, 0, 0], l_knee: [75, 0, 0], r_hip: [28, 0, 0], r_knee: [55, 0, 0], r_ankle: [20, 0, 0]},
  guard: {spine: [8, 0, 0], chest: [0, -20, 0], head: [10, 15, 0], r_shoulder: [-45, 0, -28], r_elbow: [-125, 0, 0], l_shoulder: [-55, 0, 22],
    l_elbow: [-120, 0, 0], l_hip: [-18, 0, 4], l_knee: [18, 0, 0], r_hip: [12, 0, -6], r_knee: [20, 0, 0]},
  punch: {spine: [10, 0, 0], chest: [0, 28, 0], head: [8, -20, 0], r_shoulder: [-88, 0, -4], r_elbow: [-8, 0, 0], l_shoulder: [-50, 0, 22],
    l_elbow: [-125, 0, 0], l_hip: [-25, 0, 4], l_knee: [22, 0, 0], r_hip: [18, 0, -6], r_knee: [10, 0, 0]},
  kick: {spine: [-12, 0, 0], r_shoulder: [-40, 0, -30], r_elbow: [-110, 0, 0], l_shoulder: [-45, 0, 30], l_elbow: [-110, 0, 0],
    r_hip: [-88, 0, 0], r_knee: [15, 0, 0], r_ankle: [-30, 0, 0], l_knee: [12, 0, 0]},
  sit: {...arms([-28, 0, -6], [-60, 0, 0]), ...legs([-90, 0, 0], [90, 0, 0])},
  crouch: {spine: [32, 0, 0], head: [-25, 0, 0], ...arms([-45, 0, -10], [-45, 0, 0]), ...legs([-105, 0, 0], [130, 0, 0]), ...both('ankle', [-25, 0, 0])},
  kneel: {...arms([0, 0, -8], [-15, 0, 0]), l_hip: [-90, 0, 0], l_knee: [90, 0, 0], r_hip: [0, 0, 0], r_knee: [90, 0, 0], r_ankle: [40, 0, 0]},
  jump: {spine: [6, 0, 0], ...arms([-155, 0, -12], [-10, 0, 0]), ...legs([-45, 0, 0], [85, 0, 0]), ...both('ankle', [25, 0, 0])},
  lying: {root: [-90, 0, 0], ...arms([0, 0, -12], [-5, 0, 0]), ...legs([0, 0, -4], [3, 0, 0])},
  // v295 (the user: «a person swimming is neither standing nor sitting»): face down, a front crawl stroke: the right arm reaching forward
  // over the head, the left one back along the body, the head lifted to breathe, the legs long with a small kick
  swim: {root: [90, 0, 0], head: [-30, 0, 0], neck: [-10, 0, 0], r_shoulder: [-165, 0, -8], r_elbow: [-12, 0, 0], l_shoulder: [25, 0, 10],
    l_elbow: [-25, 0, 0], r_hip: [8, 0, 0], r_knee: [18, 0, 0], l_hip: [-10, 0, 0], l_knee: [6, 0, 0], ...both('ankle', [35, 0, 0])},
  fall: {root: [-55, 0, 0], head: [25, 0, 0], ...arms([-120, 0, -45], [-20, 0, 0]), l_hip: [-40, 0, 0], l_knee: [50, 0, 0], r_hip: [-15, 0, 0], r_knee: [20, 0, 0]},
  point: {r_shoulder: [-88, 18, -6], r_elbow: [-4, 0, 0], l_shoulder: [2, 0, 7], l_elbow: [-6, 0, 0], head: [0, -10, 0]},
  wave: {r_shoulder: [-10, 0, -150], r_elbow: [-35, 0, 0], l_shoulder: [2, 0, 7], l_elbow: [-6, 0, 0]},
  arms_crossed: {r_shoulder: [-18, 65, -10], r_elbow: [-92, 0, 0], r_wrist: [0, -26, 0], l_shoulder: [-16, -69, 12], l_elbow: [-90, 0, 0], l_wrist: [0, 26, 0]},  // v224: worked out with bodypose.py (before, the hands went up)
  hands_up: {...arms([-15, 0, -155], [-25, 0, 0])},
};

const DEG = Math.PI / 180;

export const BODIES = ['man', 'woman', 'child'];
export const BODY_LABELS = {man: t('Man'), woman: t('Woman'), child: t('Child')};
export const BODY_HEIGHTS = {man: 1.78, woman: 1.66, child: 1.25};

// Proportions as fractions of the height: where each joint sits and how long each bone is. A child has a larger head and shorter legs.
const PROPORTIONS = {
  man:   {root: 0.53, spine: 0.05, chest: 0.11, neck: 0.14, head: 0.04, headSize: 1.0, shoulder: [0.115, 0.12], arm: [0.175, 0.15, 0.085],
          hip: 0.055, leg: [0.245, 0.245], torso: 1.4, waist: 1.0, pelvis: 1.15, chestShape: 'man'},
  woman: {root: 0.525, spine: 0.05, chest: 0.11, neck: 0.142, head: 0.04, headSize: 0.97, shoulder: [0.103, 0.118], arm: [0.17, 0.145, 0.08],
          hip: 0.06, leg: [0.243, 0.243], torso: 1.28, waist: 0.86, pelvis: 1.32, chestShape: 'woman'},
  child: {root: 0.49, spine: 0.05, chest: 0.1, neck: 0.12, head: 0.035, headSize: 1.32, shoulder: [0.1, 0.105], arm: [0.16, 0.135, 0.08],
          hip: 0.052, leg: [0.225, 0.225], torso: 1.3, waist: 1.05, pelvis: 1.15, chestShape: 'child'},
};

// A surface of revolution around the bone, from a profile of [radius, y] pairs (fractions of the height, y going up), flattened front
// to back or side to side by sx and sz: muscles and the shapes of the torso, smooth like a sculpted mannequin.
// The profile is smoothed by a spline, and an open end gets a dome, so every piece is a closed, rounded shape.
function lathe(profile, H, material, sx = 1, sz = 1) {
  const points = profile.map(([radius, y]) => [Math.max(0.0005, radius), y]);
  const [r0, y0] = points[0], [r1, y1] = points.at(-1);
  if (r0 > 0.004) points.unshift([r0 * 0.72, y0 - r0 * 0.32], [0.0005, y0 - r0 * 0.5]);
  if (r1 > 0.004) points.push([r1 * 0.72, y1 + r1 * 0.32], [0.0005, y1 + r1 * 0.5]);
  const curve = new THREE.SplineCurve(points.map(([radius, y]) => new THREE.Vector2(radius * H, y * H)));
  const smooth = curve.getPoints(Math.max(24, points.length * 6)).map((point) => new THREE.Vector2(Math.max(0.0002, point.x), point.y));
  const mesh = new THREE.Mesh(new THREE.LatheGeometry(smooth, 32), material);
  mesh.scale.set(sx, 1, sz);
  mesh.castShadow = mesh.receiveShadow = true;
  return mesh;
}

// A limb hanging down from its joint: a profile from the joint (top) to the next one, given as [radius, share of the length].
function bone(profile, length, H, material, sx = 1, sz = 1) {
  return lathe(profile.map(([radius, share]) => [radius, -share * length]).reverse(), H, material, sx, sz);
}

function ball(radius, H, material) {
  const mesh = new THREE.Mesh(new THREE.SphereGeometry(radius * H, 20, 14), material);
  mesh.castShadow = mesh.receiveShadow = true;
  return mesh;
}

// The figure's joints and meshes, standing in its own space with its feet near y=0: an articulated artist's mannequin with sculpted
// muscles, a torso in three pieces and ball joints, in the proportions of a man, a woman or a child.
export function buildFigure(height, material, kind = 'man') {
  const H = height;
  const P = PROPORTIONS[kind] || PROPORTIONS.man;
  const joints = {};
  const body = new THREE.Group();
  const jointMaterial = material.clone();
  jointMaterial.color = material.color.clone().multiplyScalar(0.86);  // the joints a shade darker, as on a real mannequin
  const pivot = (name, parent, x, y, z = 0) => {
    const node = new THREE.Object3D();
    node.name = name;
    node.position.set(x * H, y * H, z * H);
    parent.add(node);
    joints[name] = node;
    return node;
  };
  const part = (node, mesh, x = 0, y = 0, z = 0) => {
    mesh.position.set(x * H, y * H, z * H);
    mesh.traverse((child) => { child.userData.joint = node.name; });
    node.add(mesh);
    return mesh;
  };

  const root = pivot('root', body, 0, P.root);
  const hips = pivot('hips', root, 0, 0);
  // Pelvis: wide at the hip bones, narrowing to the crotch.
  part(hips, lathe([[0.02, -0.085], [0.055, -0.075], [0.08, -0.045], [0.088, -0.015], [0.082, 0.02], [0.072, 0.05]], H, material, P.pelvis, 0.74));
  const spine = pivot('spine', hips, 0, P.spine);
  // Abdomen: the waist, a separate piece between pelvis and ribcage.
  const waist = 0.066 * P.waist;
  part(spine, lathe([[0.07, -0.005], [waist, 0.04], [waist * 1.03, 0.075], [0.074, P.chest + 0.005]], H, material, 1.2, 0.74));
  const chest = pivot('chest', spine, 0, P.chest);
  // Ribcage and shoulders: widest under the arms, closing to the base of the neck.
  part(chest, lathe([[0.072, 0], [0.082, 0.04], [0.09, 0.085], [0.087, 0.108], [0.074, P.neck - 0.018], [0.05, P.neck - 0.004], [0.028, P.neck + 0.006]], H, material, P.torso, 0.7));
  if (P.chestShape === 'man') {
    for (const sign of [1, -1]) part(chest, ball(0.045, H, material), sign * 0.046, 0.094, 0.036).scale.set(1.2, 0.7, 0.42);
  } else if (P.chestShape === 'woman') {
    for (const sign of [1, -1]) part(chest, ball(0.041, H, material), sign * 0.041, 0.079, 0.032).scale.set(1, 0.85, 0.6);
  }
  const neck = pivot('neck', chest, 0, P.neck);
  part(neck, lathe([[0.03, -0.01], [0.025, 0.02], [0.026, 0.055]], H, material));
  const head = pivot('head', neck, 0, P.head);
  // Head: an egg with a narrower jaw, no face but a small nose, so it shows where it looks.
  const k = P.headSize;
  const skull = part(head, lathe([[0.001, 0], [0.032, 0.004], [0.048, 0.028], [0.058, 0.066], [0.061, 0.088], [0.055, 0.112], [0.036, 0.128], [0.001, 0.133]].map(([r, y]) => [r * k, y * k]), H, material, 0.88, 1.04));
  skull.position.z = 0.006 * H;
  part(head, ball(0.01 * k, H, material), 0, 0.06 * k, 0.063 * k).scale.set(0.6, 1.25, 1.1);

  const [shoulderX, shoulderY] = P.shoulder;
  const [upper, lower, hand] = P.arm;
  const [thigh, shin] = P.leg;
  for (const [side, sign] of [['l', 1], ['r', -1]]) {
    const shoulder = pivot(`${side}_shoulder`, chest, sign * shoulderX, shoulderY);
    part(shoulder, ball(0.033, H, jointMaterial), -sign * 0.004, -0.004);
    part(shoulder, bone([[0.03, 0.08], [0.033, 0.22], [0.029, 0.55], [0.025, 0.88], [0.022, 0.99]], upper, H, material, 1, 0.92));
    const elbow = pivot(`${side}_elbow`, shoulder, 0, -upper);
    part(elbow, ball(0.025, H, jointMaterial));
    part(elbow, bone([[0.023, 0.07], [0.027, 0.25], [0.023, 0.6], [0.018, 0.94], [0.016, 0.99]], lower, H, material, 1, 0.85));
    const wrist = pivot(`${side}_wrist`, elbow, 0, -lower);
    part(wrist, ball(0.018, H, jointMaterial));
    // Hand: a flat palm, the fingers together and a thumb on the front, palms facing the body.
    part(wrist, ball(0.03, H, material), 0, -hand * 0.42, 0).scale.set(0.45, 1.25, 0.95);
    part(wrist, new THREE.Mesh(new THREE.CapsuleGeometry(0.016 * H, hand * 0.35 * H, 4, 10), material), 0, -hand * 0.82, 0).scale.set(0.55, 1, 1.45);
    const thumb = part(wrist, new THREE.Mesh(new THREE.CapsuleGeometry(0.009 * H, hand * 0.28 * H, 4, 8), material), sign * -0.004, -hand * 0.45, 0.024);
    thumb.rotation.x = 0.45;
    const hip = pivot(`${side}_hip`, hips, sign * P.hip, -0.02);
    part(hip, ball(0.046, H, jointMaterial));
    part(hip, bone([[0.05, 0.03], [0.054, 0.2], [0.047, 0.6], [0.037, 0.92], [0.033, 0.99]], thigh, H, material, 1, 0.95));
    const knee = pivot(`${side}_knee`, hip, 0, -thigh);
    part(knee, ball(0.035, H, jointMaterial));
    const calf = part(knee, bone([[0.031, 0.06], [0.038, 0.28], [0.03, 0.62], [0.022, 0.92], [0.02, 0.99]], shin, H, material, 1, 1));
    calf.position.z = -0.004 * H;
    const ankle = pivot(`${side}_ankle`, knee, 0, -shin);
    part(ankle, ball(0.022, H, jointMaterial));
    // Foot: a wedge from the heel to the toes, flat underneath.
    const foot = part(ankle, new THREE.Mesh(new THREE.CapsuleGeometry(0.027 * H, 0.1 * H, 4, 12).rotateX(Math.PI / 2), material), 0, -0.022, 0.04);
    foot.scale.set(1.05, 0.72, 1);
  }
  body.userData.joints = joints;
  return {body, joints};
}

// The rotation of every joint for a pose, with the figure's own overrides on top.
// v243: how far each joint can turn, as a body can (the right side; the left is its mirror). Degrees, [min, max] for x, y and z, with the
// signs above: an elbow or a knee bends one way only and stops nearly straight, a wrist does not turn round, the head stops at the shoulder.
const RIGHT_LIMITS = {
  shoulder: [[-180, 60], [-90, 90], [-180, 40]], elbow: [[-150, 5], [-90, 90], [-10, 10]], wrist: [[-80, 80], [-35, 35], [-45, 45]],
  hip: [[-135, 45], [-50, 50], [-75, 25]], knee: [[-5, 160], [-15, 15], [-8, 8]], ankle: [[-50, 45], [-30, 30], [-30, 30]],
};
export const LIMITS = {
  hips: [[-70, 70], [-60, 60], [-45, 45]], spine: [[-45, 70], [-45, 45], [-35, 35]], chest: [[-45, 70], [-45, 45], [-35, 35]],
  neck: [[-55, 65], [-80, 80], [-45, 45]], head: [[-45, 45], [-45, 45], [-35, 35]],
  ...Object.fromEntries(Object.entries(RIGHT_LIMITS).flatMap(([part, [x, y, z]]) => [
    [`r_${part}`, [x, y, z]], [`l_${part}`, [x, [-y[1], -y[0]], [-z[1], -z[0]]]]])),
};

export function clampJoint(joint, angles) {
  const limit = LIMITS[joint];
  if (!limit || !Array.isArray(angles)) return angles;
  return angles.map((value, axis) => Math.max(limit[axis][0], Math.min(limit[axis][1], Number(value) || 0)));
}

export function poseRotations(pose, overrides = {}) {
  const preset = PRESETS[pose] || PRESETS.stand;
  const rotations = {};
  for (const joint of JOINTS) rotations[joint] = clampJoint(joint, overrides[joint] || preset[joint] || [0, 0, 0]);
  return rotations;
}

export function applyPose(figure, pose, overrides, lift = 0) {
  const {body, joints} = figure;
  const rotations = poseRotations(pose, overrides);
  for (const joint of JOINTS) {
    const [x, y, z] = rotations[joint];
    joints[joint].rotation.set(x * DEG, y * DEG, z * DEG);
  }
  ground(body, lift);
}

// Lower or raise the body so that its lowest point touches the floor, plus any lift (a jump).
export function ground(body, lift = 0) {
  body.position.y = 0;
  body.updateMatrixWorld(true);
  const inverse = new THREE.Matrix4().copy(body.matrixWorld).invert();
  const parentSpace = new THREE.Matrix4().copy(body.matrix);
  let lowest = Infinity;
  const box = new THREE.Box3();
  body.traverse((node) => {
    if (!node.isMesh) return;
    node.geometry.computeBoundingBox();
    box.copy(node.geometry.boundingBox).applyMatrix4(new THREE.Matrix4().multiplyMatrices(parentSpace, new THREE.Matrix4().multiplyMatrices(inverse, node.matrixWorld)));
    lowest = Math.min(lowest, box.min.y);
  });
  body.position.y = (Number.isFinite(lowest) ? -lowest : 0) + (lift || 0);
}

export function jointRotation(node) {
  return [node.rotation.x, node.rotation.y, node.rotation.z].map((value) => Math.round(value / DEG * 10) / 10);
}
