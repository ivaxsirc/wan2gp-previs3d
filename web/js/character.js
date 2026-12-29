// v216 (the user: «from photos of a character, a realistic 3D one, jointed if it can be»): a character's mesh, made by WanGP from its
// photos, put on the mannequin's skeleton. The mesh is fitted to the figure (its height, its feet on the floor, its middle on the hips);
// each of its points follows the one or two bones of the mannequin nearest to it, as the mannequin stood when it was bound (standing).
// Then every pose and every joint the user turns moves the character as it moves the mannequin. A mesh made from photos has no skeleton
// of its own: this is a simple automatic skinning, good for a body in a pose, rough where an arm touches the body in the photos.
import * as THREE from 'three';
import {applyPose} from './figure.js';

// The bones: [the joint that turns it, from that joint, to the next one (or a point out from it, in the joint's own space)]
const BONES = [
  ['hips', 'hips', 'spine'], ['spine', 'spine', 'chest'], ['chest', 'chest', 'neck'], ['neck', 'neck', 'head'], ['head', 'head', [0, 0.13, 0]],
  ['l_shoulder', 'l_shoulder', 'l_elbow'], ['l_elbow', 'l_elbow', 'l_wrist'], ['l_wrist', 'l_wrist', [0, -0.11, 0]],
  ['r_shoulder', 'r_shoulder', 'r_elbow'], ['r_elbow', 'r_elbow', 'r_wrist'], ['r_wrist', 'r_wrist', [0, -0.11, 0]],
  ['l_hip', 'l_hip', 'l_knee'], ['l_knee', 'l_knee', 'l_ankle'], ['l_ankle', 'l_ankle', [0, -0.04, 0.16]],
  ['r_hip', 'r_hip', 'r_knee'], ['r_knee', 'r_knee', 'r_ankle'], ['r_ankle', 'r_ankle', [0, -0.04, 0.16]],
];

// How thick the body is round each bone (for a 1.75 m figure): a point is the bone's whose surface it is nearest, not whose line (the
// side of the chest is nearer to an arm hanging by it than to the spine, but it is chest)
const RADIUS = {hips: 0.15, spine: 0.15, chest: 0.16, neck: 0.06, head: 0.1, l_shoulder: 0.05, r_shoulder: 0.05, l_elbow: 0.04, r_elbow: 0.04,
  l_wrist: 0.04, r_wrist: 0.04, l_hip: 0.085, r_hip: 0.085, l_knee: 0.055, r_knee: 0.055, l_ankle: 0.05, r_ankle: 0.05};
// Bones that meet at a joint: only they share the points round it (the arm never pulls the chest's skin)
const NEXT = {hips: ['spine', 'l_hip', 'r_hip'], spine: ['hips', 'chest'], chest: ['spine', 'neck', 'l_shoulder', 'r_shoulder'], neck: ['chest', 'head'],
  head: ['neck'], l_shoulder: ['chest', 'l_elbow'], l_elbow: ['l_shoulder', 'l_wrist'], l_wrist: ['l_elbow'], r_shoulder: ['chest', 'r_elbow'],
  r_elbow: ['r_shoulder', 'r_wrist'], r_wrist: ['r_elbow'], l_hip: ['hips', 'l_knee'], l_knee: ['l_hip', 'l_ankle'], l_ankle: ['l_knee'],
  r_hip: ['hips', 'r_knee'], r_knee: ['r_hip', 'r_ankle'], r_ankle: ['r_knee']};

const bindings = new Map();  // one binding for each mesh, figure size and turn: the weights are worked out once

function bodyMatrix(body, node) {  // a joint's matrix in the figure's own space (its body)
  return new THREE.Matrix4().copy(body.matrixWorld).invert().multiply(node.matrixWorld);
}

// The character's meshes, fitted to the figure standing: one list of geometries (their own copies) in the body's space.
function fitted(model, figure, height, turn) {
  const holder = new THREE.Group();
  const copy = model.clone(true);
  copy.rotation.y = (turn || 0) * Math.PI / 180;
  holder.add(copy);
  holder.updateMatrixWorld(true);
  const box = new THREE.Box3().setFromObject(copy);
  const size = box.getSize(new THREE.Vector3());
  const scale = height / Math.max(1e-6, size.y);
  // v325 (the user's lying woman, all torn): fitted in the figure's own space. In the world's, a figure already turned in the set had its mesh
  // tied a quarter turn away from its skeleton
  figure.body.updateMatrix();
  const hips = figure.joints.hips.getWorldPosition(new THREE.Vector3()).applyMatrix4(new THREE.Matrix4().copy(figure.body.matrixWorld).invert()).applyMatrix4(figure.body.matrix);
  const bodyInverse = new THREE.Matrix4().copy(figure.body.matrix).invert();
  const centre = box.getCenter(new THREE.Vector3());
  // over the hips goes the middle of the head and the chest, not of everything: a dress with a train has its middle far behind the person
  const upper = {x: 0, z: 0, n: 0}, seen = new THREE.Vector3();
  copy.traverse((child) => {
    if (!child.isMesh) return;
    const p = child.geometry.attributes.position, step = Math.max(1, Math.floor(p.count / 20000));
    for (let i = 0; i < p.count; i += step) {
      seen.fromBufferAttribute(p, i).applyMatrix4(child.matrixWorld);
      if (seen.y > box.min.y + size.y * 0.72) { upper.x += seen.x; upper.z += seen.z; upper.n++; }
    }
  });
  if (upper.n > 30) { centre.z = upper.z / upper.n; if (Math.abs(upper.x / upper.n - centre.x) > size.y * 0.06) centre.x = upper.x / upper.n; }
  const place = new THREE.Matrix4().makeTranslation(hips.x, 0, hips.z).multiply(new THREE.Matrix4().makeScale(scale, scale, scale))
    .multiply(new THREE.Matrix4().makeTranslation(-centre.x, -box.min.y, -centre.z));
  const meshes = [];
  copy.traverse((child) => {
    if (!child.isMesh) return;
    const geometry = child.geometry.clone();
    geometry.applyMatrix4(new THREE.Matrix4().multiplyMatrices(bodyInverse, new THREE.Matrix4().multiplyMatrices(place, child.matrixWorld)));
    meshes.push({geometry, material: child.material});
  });
  return meshes;
}

function distanceToSegment(p, a, b) {
  const ab = b.clone().sub(a);
  const t = Math.max(0, Math.min(1, p.clone().sub(a).dot(ab) / Math.max(1e-9, ab.lengthSq())));
  return p.distanceTo(a.clone().addScaledVector(ab, t));
}

function bind(model, figure, height, turn, bound = {}) {
  // v237: the mannequin in the character's own pose (the pose of its photo: hands on the hips, say), so each part of the mesh is tied to
  // the bone it really is on. Stood up instead, the arms of a character with its hands on its hips were tied to the hips and never moved.
  applyPose(figure, 'stand', bound, 0);
  figure.body.updateMatrixWorld(true);
  const meshes = fitted(model, figure, height, turn);
  const segments = BONES.map(([joint, from, to]) => {
    const start = figure.joints[from].getWorldPosition(new THREE.Vector3());
    const end = typeof to === 'string' ? figure.joints[to].getWorldPosition(new THREE.Vector3())
      : new THREE.Vector3(...to).multiplyScalar(height / 1.75).applyMatrix4(figure.joints[from].matrixWorld);
    const inverse = new THREE.Matrix4().copy(figure.body.matrixWorld).invert();
    return {joint, a: start.applyMatrix4(inverse), b: end.applyMatrix4(inverse), radius: (RADIUS[joint] || 0.05) * height / 1.75};
  });
  const rest = Object.fromEntries(BONES.map(([joint]) => [joint, bodyMatrix(figure.body, figure.joints[joint]).invert()]));
  const point = new THREE.Vector3();
  for (const mesh of meshes) {
    const position = mesh.geometry.attributes.position;
    const count = position.count;
    const bones = new Uint8Array(count * 2);
    const weights = new Float32Array(count * 2);
    for (let i = 0; i < count; i++) {
      point.fromBufferAttribute(position, i);
      let best = [Infinity, 0], second = [Infinity, 0];
      segments.forEach((segment, index) => {
        const d = Math.max(0, distanceToSegment(point, segment.a, segment.b) - segment.radius);  // from the bone's surface
        if (d < best[0]) { second = best; best = [d, index]; } else if (d < second[0]) { second = [d, index]; }
      });
      // the nearest bone has it; the next one shares it where the two are nearly as near (round a joint), so the skin bends smoothly
      // the second shares only across a joint the two bones meet at, and only near it
      const joined = (NEXT[segments[best[1]].joint] || []).includes(segments[second[1]].joint);
      const wa = 1 / Math.pow(best[0] + 0.02, 2), wb = joined && second[0] < best[0] + 0.06 ? 1 / Math.pow(second[0] + 0.02, 2) : 0;
      bones[i * 2] = best[1]; bones[i * 2 + 1] = second[1];
      weights[i * 2] = wa / (wa + wb); weights[i * 2 + 1] = wb / (wa + wb);
    }
    mesh.rest = Float32Array.from(position.array);
    mesh.restNormal = mesh.geometry.attributes.normal ? Float32Array.from(mesh.geometry.attributes.normal.array) : null;
    mesh.bones = bones;
    mesh.weights = weights;
  }
  return {meshes, rest, joints: BONES.map(([joint]) => joint)};
}

// v325: the bones of each point of a character's mesh, more carefully than «the nearest»: a long skirt goes with the hips and both legs as one
// cloth; a hand resting on it does not take it along; and the weights run smoothly over the mesh, so that no part tears from the next.
// weights: 17 numbers a point (human.joints' order). arms: whether a point is mostly an arm's.
function clothWeights(mesh, human, segments, partOf, height) {
  const position = mesh.geometry.attributes.position, count = position.count, bones = human.joints.length, at = (name) => human.joints.indexOf(name);
  // points in the same place (the seams of the texture) are one
  const same = new Uint32Array(count), first = new Map();
  let points = 0;
  const where = [];
  for (let i = 0; i < count; i++) {
    const key = `${Math.round(position.getX(i) * 5000)},${Math.round(position.getY(i) * 5000)},${Math.round(position.getZ(i) * 5000)}`;
    let n = first.get(key);
    if (n === undefined) { n = points++; first.set(key, n); where.push(i); }
    same[i] = n;
  }
  const index = mesh.geometry.index, corner = (k) => same[index ? index.getX(k) : k], corners = index ? index.count : count;
  const links = Array.from({length: points}, () => []);
  for (let k = 0; k < corners; k += 3) {
    const a = corner(k), b = corner(k + 1), c = corner(k + 2);
    links[a].push(b, c); links[b].push(a, c); links[c].push(a, b);
  }
  const by = Object.fromEntries(segments.map((segment) => [segment.joint, segment])), p = new THREE.Vector3();
  const surface = (joint) => Math.max(0, distanceToSegment(p, by[joint].a, by[joint].b) - by[joint].radius);
  const legs = ['l_hip', 'l_knee', 'r_hip', 'r_knee'], arms = {l: ['l_shoulder', 'l_elbow', 'l_wrist'], r: ['r_shoulder', 'r_elbow', 'r_wrist']}, k = height / 1.75;
  const hipY = (by.l_hip.a.y + by.r_hip.a.y) / 2, kneeY = (by.l_knee.a.y + by.r_knee.a.y) / 2, footY = Math.min(by.l_ankle.a.y, by.r_ankle.a.y);
  // a skirt: between the hips and the feet, much of the mesh is far from the legs, or right between them
  let below = 0, loose = 0;
  for (let n = 0; n < points; n++) {
    p.fromBufferAttribute(position, where[n]);
    if (p.y > hipY - 0.12 * k || p.y < footY + 0.06 * k) continue;
    if (Math.min(...arms.l.map(surface), ...arms.r.map(surface)) < 0.03 * k) continue;
    below++;
    const near = Math.min(...legs.map(surface));
    if (near > 0.055 * k) loose++;
  }
  const skirt = below > 50 && loose / below > 0.33;
  const middleX = (by.l_hip.a.x + by.r_hip.a.x) / 2, apart = Math.abs(by.l_hip.a.x - by.r_hip.a.x) || 0.18, leftIs = Math.sign(by.l_hip.a.x - by.r_hip.a.x) || 1;
  let weights = new Float32Array(points * bones);
  const ramp = (v) => { const u = Math.max(0, Math.min(1, v)); return u * u * (3 - 2 * u); };
  for (let n = 0; n < points; n++) {
    const i = where[n];
    p.fromBufferAttribute(position, i);
    const armNear = Math.min(...arms.l.map(surface), ...arms.r.map(surface)), others = segments.filter((segment) => !/_(shoulder|elbow|wrist)$/.test(segment.joint)).map((segment) => surface(segment.joint));
    const own = partOf(human.joints[mesh.strongest[i]]);
    if (skirt && p.y < hipY + 0.02 * k && !(own.endsWith('_arm') && armNear < 0.022 * k)) {
      const down = ramp((hipY + 0.02 * k - p.y) / (0.28 * k)), shin = ramp((kneeY + 0.08 * k - p.y) / (0.2 * k)), left = ramp(0.5 + leftIs * (p.x - middleX) / (apart * 2.4));
      weights[n * bones + at('hips')] = 1 - down;
      for (const [side, share] of [['l', left], ['r', 1 - left]]) {
        weights[n * bones + at(`${side}_hip`)] = down * share * (1 - shin);
        weights[n * bones + at(`${side}_knee`)] = down * share * shin;
      }
    } else if (own.endsWith('_arm') && armNear > 0.09 * k && Math.min(...others) < armNear + 0.05 * k) {
      const nearest = segments.filter((segment) => !/_(shoulder|elbow|wrist)$/.test(segment.joint)).reduce((a, b) => (surface(a.joint) <= surface(b.joint) ? a : b));
      weights[n * bones + at(nearest.joint)] = 1;
    } else for (let s = 0; s < 4; s++) weights[n * bones + human.bones[mesh.nearest[i] * 4 + s]] += human.weights[mesh.nearest[i] * 4 + s];
  }
  const armBones = human.joints.map((name) => /_(shoulder|elbow|wrist)$/.test(name));
  const armShare = (n) => { let sum = 0; for (let b = 0; b < bones; b++) if (armBones[b]) sum += weights[n * bones + b]; return sum; };
  // smooth over the mesh, but not between an arm and what it only touches (its armpit is on the trunk side of the shoulder: that one does)
  const isArm = Uint8Array.from({length: points}, (_, n) => (armShare(n) > 0.5 ? 1 : 0));
  // a fingertip left on the skirt, a bit of cloth left on a hand: a small island goes with what is round it
  const island = new Int32Array(points).fill(-1);
  for (let n = 0; n < points; n++) {
    if (island[n] >= 0) continue;
    const found = [n];
    let borders = 0;
    island[n] = n;
    for (let q = 0; q < found.length; q++) for (const other of links[found[q]]) {
      if (isArm[other] !== isArm[n]) borders++;
      else if (island[other] < 0) { island[other] = n; found.push(other); }
    }
    if (!borders || found.length > points * 0.012) continue;
    for (const m of found) {
      const i = where[m], source = found.map((one) => links[one].find((other) => isArm[other] !== isArm[n])).find((other) => other !== undefined);
      p.fromBufferAttribute(position, i);
      weights.copyWithin(m * bones, source * bones, (source + 1) * bones);
    }
    const now = 1 - isArm[n];
    for (const m of found) isArm[m] = now;
  }
  const shoulderY = Math.min(by.l_shoulder.a.y, by.r_shoulder.a.y) - 0.13 * k;
  const joins = (a, b) => isArm[a] === isArm[b] || (position.getY(where[a]) > shoulderY && position.getY(where[b]) > shoulderY);
  for (let turn = 0; turn < 14; turn++) {
    const next = new Float32Array(weights.length);
    for (let n = 0; n < points; n++) {
      let used = 1;
      for (let b = 0; b < bones; b++) next[n * bones + b] = weights[n * bones + b];
      for (const other of links[n]) if (joins(n, other)) { used++; for (let b = 0; b < bones; b++) next[n * bones + b] += weights[other * bones + b]; }
      for (let b = 0; b < bones; b++) next[n * bones + b] /= used;
    }
    weights = next;
  }
  // the four that matter most, for each point of the mesh
  mesh.bones4 = new Uint8Array(count * 4);
  mesh.weights4 = new Float32Array(count * 4);
  for (let i = 0; i < count; i++) {
    const n = same[i], order = Array.from({length: bones}, (_, b) => b).sort((a, b) => weights[n * bones + b] - weights[n * bones + a]).slice(0, 4);
    const all = order.reduce((sum, b) => sum + weights[n * bones + b], 0) || 1;
    order.forEach((b, s) => { mesh.bones4[i * 4 + s] = b; mesh.weights4[i * 4 + s] = weights[n * bones + b] / all; });
  }
  // the triangles that tie an arm to what it touches: they are let go when the arm moves away
  mesh.ties = [];
  for (let c = 0; c < corners; c += 3) if (!joins(corner(c), corner(c + 1)) || !joins(corner(c + 1), corner(c + 2)) || !joins(corner(c), corner(c + 2))) mesh.ties.push(c);
  // how much of each point is skirt (for the cloth to lie down with the person)
  mesh.skirt = skirt ? Uint8Array.from({length: count}, (_, i) => (!isArm[same[i]] && position.getY(i) < hipY ? 1 : 0)) : null;
  return skirt;
}

// The character on the figure, in its pose: its meshes added to the figure's body, the mannequin hidden.
export function dressFigure(figure, model, {src, height, body, turn = 0, pose, joints, lift, bound = {}}) {
  const key = `${src}|${height}|${body}|${turn}|${JSON.stringify(bound)}`;
  if (!bindings.has(key)) bindings.set(key, bind(model, figure, height, turn, bound));
  const binding = bindings.get(key);
  applyPose(figure, pose, joints || {}, lift || 0);  // the pose asked for (bind stood it up)
  figure.body.updateMatrixWorld(true);
  const moves = binding.joints.map((joint) => bodyMatrix(figure.body, figure.joints[joint]).multiply(binding.rest[joint]));
  figure.body.traverse((child) => { if (child.isMesh) child.visible = false; });
  const v = new THREE.Vector3(), out = new THREE.Vector3(), part = new THREE.Vector3();
  for (const mesh of binding.meshes) {
    const geometry = mesh.geometry.clone();
    const position = geometry.attributes.position;
    for (let i = 0; i < position.count; i++) {
      v.set(mesh.rest[i * 3], mesh.rest[i * 3 + 1], mesh.rest[i * 3 + 2]);
      out.set(0, 0, 0);
      for (let k = 0; k < 2; k++) {
        const w = mesh.weights[i * 2 + k];
        if (w > 0) out.addScaledVector(part.copy(v).applyMatrix4(moves[mesh.bones[i * 2 + k]]), w);
      }
      position.setXYZ(i, out.x, out.y, out.z);
    }
    position.needsUpdate = true;
    geometry.computeVertexNormals();
    geometry.computeBoundingSphere();
    // a person is not metal: a mesh with no metal map but full metalness (glTF's default) would come out black without a sky to reflect
    for (const material of [mesh.material].flat()) if (material?.isMeshStandardMaterial && !material.metalnessMap && material.metalness > 0.5) material.metalness = 0;
    const skin = new THREE.Mesh(geometry, mesh.material);
    skin.castShadow = true;
    skin.receiveShadow = true;
    skin.userData.character = true;
    figure.body.add(skin);
  }
}

// v222 (the user: «copy charbaby and adapt it to Previs, without Blender»): a real human body with a real rig, from charbaby's own base:
// MakeHuman's CC0 base mesh and its default rig's skin weights (MPFB2), read without Blender (tools/build_human.py makes assets/human.json).
// The body follows the mannequin: each of its joints turns as the mannequin's turns from standing, its bones first lined up with the
// mannequin's (MakeHuman stands with its arms out, the mannequin with them down), and every point moves with up to four of its bones.
const TRUNK = new Set(['hips', 'spine', 'chest', 'neck', 'head']);
const CHAIN = {hips: 'spine', spine: 'chest', chest: 'neck', neck: 'head', l_shoulder: 'l_elbow', l_elbow: 'l_wrist', r_shoulder: 'r_elbow',
  r_elbow: 'r_wrist', l_hip: 'l_knee', l_knee: 'l_ankle', r_hip: 'r_knee', r_knee: 'r_ankle'};
const PARENT = {spine: 'hips', chest: 'spine', neck: 'chest', head: 'neck', l_shoulder: 'chest', r_shoulder: 'chest', l_elbow: 'l_shoulder',
  r_elbow: 'r_shoulder', l_wrist: 'l_elbow', r_wrist: 'r_elbow', l_hip: 'hips', r_hip: 'hips', l_knee: 'l_hip', r_knee: 'r_hip', l_ankle: 'l_knee', r_ankle: 'r_knee'};
const humanAssets = new Map();  // v304: one for each body file (MakeHuman's human.json, GNM's gnm.json)

function decode(text, Type) {
  const bytes = Uint8Array.from(atob(text), (c) => c.charCodeAt(0));
  return new Type(bytes.buffer);
}

function halfToFloat(h) {
  const s = (h & 0x8000) ? -1 : 1, e = (h >> 10) & 0x1f, f = h & 0x3ff;
  if (e === 0) return s * Math.pow(2, -14) * (f / 1024);
  if (e === 31) return f ? NaN : s * Infinity;
  return s * Math.pow(2, e - 15) * (1 + f / 1024);
}

export function loadHuman(url) {
  if (!humanAssets.has(url)) humanAssets.set(url, fetch(url).then((response) => response.json()).then((raw) => {
    const human = {joints: raw.joints, count: raw.count, triangles: decode(raw.triangles, Uint16Array), uv: decode(raw.uv, Float32Array),
      eyesStart: raw.eyes_start || 0, tones: raw.tones ? decode(raw.tones, Uint8Array) : null,  // v233: the eyeballs
      bones: decode(raw.bones, Uint8Array), weights: decode(raw.weights, Float32Array), bodies: {}};
    for (const [gender, body] of Object.entries(raw.bodies)) {
      const sliders = {};
      for (const [key, [low, high]] of Object.entries(body.sliders)) sliders[key] = [low, high].map((text) => Float32Array.from(decode(text, Uint16Array), halfToFloat));
      human.bodies[gender] = {positions: decode(body.positions, Float32Array), joints: body.joints, height: body.height, sliders};
      // v228: the other ages, as differences from the young body
      human.ages = human.ages || {};
      human.ages[gender] = Object.fromEntries(Object.entries(body.ages || {}).map(([age, aged]) => [age,
        {delta: Float32Array.from(decode(aged.delta, Uint16Array), halfToFloat), joints: aged.joints, height: aged.height}]));
    }
    if (raw.expressions) {  // v304: GNM's 68 OpenXR expressions, on the face's points (added before the bones move them)
      human.expressions = {names: raw.expressions.names, points: decode(raw.expressions.points, Uint16Array),
        deltas: Float32Array.from(decode(raw.expressions.deltas, Uint16Array), halfToFloat)};
    }
    return human;
  }));
  return humanAssets.get(url);
}

// v304 (the user: «in close shots the facial expressions matter a lot»): the figures' expressions on GNM's face, as OpenXR weights
const both = (name, value) => ({[`${name}_l`]: value, [`${name}_r`]: value});
export const FACE_SHAPES = {
  smile: {...both('lip_corner_puller', 0.8), ...both('cheek_raiser', 0.4)},
  grin: {...both('lip_corner_puller', 1), ...both('cheek_raiser', 0.7), ...both('upper_lip_raiser', 0.4), ...both('lip_stretcher', 0.3), jaw_drop: 0.15},
  laugh: {...both('lip_corner_puller', 1), ...both('cheek_raiser', 0.8), ...both('upper_lip_raiser', 0.3), ...both('lid_tightener', 0.4), jaw_drop: 0.5},
  surprise: {...both('inner_brow_raiser', 1), ...both('outer_brow_raiser', 1), ...both('upper_lid_raiser', 0.7), jaw_drop: 0.5},
  pucker: {...both('lip_pucker', 1), lip_funneler_lb: 0.4, lip_funneler_lt: 0.4, lip_funneler_rb: 0.4, lip_funneler_rt: 0.4},
  frown: {...both('brow_lowerer', 1), ...both('lid_tightener', 0.3)},
  sad: {...both('inner_brow_raiser', 0.8), ...both('lip_corner_depressor', 0.8), ...both('brow_lowerer', 0.2), chin_raiser_b: 0.3},
  angry: {...both('brow_lowerer', 1), ...both('lid_tightener', 0.5), ...both('lip_pressor', 0.5), ...both('nose_wrinkler', 0.3), ...both('upper_lip_raiser', 0.2)},
  squint: {...both('lid_tightener', 1), ...both('cheek_raiser', 0.5)},
  raise: {...both('inner_brow_raiser', 0.9), ...both('outer_brow_raiser', 0.9)},
  closed: both('eyes_closed', 1),
  scrunch: {...both('nose_wrinkler', 1), ...both('upper_lip_raiser', 0.3), ...both('lid_tightener', 0.3)},
};

function addExpression(human, points, face) {
  const data = human.expressions;
  if (!data || !face) return points;
  const weights = typeof face === 'string' ? FACE_SHAPES[face] : face;
  if (!weights) return points;
  const n = data.points.length;
  for (const [name, weight] of Object.entries(weights)) {
    const k = data.names.indexOf(name);
    if (k < 0 || !weight) continue;
    const base = k * n * 3;
    for (let i = 0; i < n; i++) {
      const v = data.points[i] * 3;
      points[v] += data.deltas[base + i * 3] * weight;
      points[v + 1] += data.deltas[base + i * 3 + 1] * weight;
      points[v + 2] += data.deltas[base + i * 3 + 2] * weight;
    }
  }
  return points;
}

// v228: a body of any age, between MakeHuman's own: a baby of 1 year, a child of 11, a young adult of 25 and an old person of 90 (its
// proportions, not only its size: a child's head is larger for its body, its legs shorter). Made once for each sex and whole year.
const AGES = [[1, 'baby'], [11, 'child'], [25, 'young'], [90, 'old']];
function bodyKey(human, gender, age) {
  const years = Math.round(Math.max(1, Math.min(90, Number(age) || 25)));
  const key = years === 25 || !human.ages?.[gender] ? gender : `${gender}@${years}`;
  if (human.bodies[key]) return key;
  let low = AGES[0], high = AGES[AGES.length - 1];
  for (let i = 0; i < AGES.length - 1; i++) if (years >= AGES[i][0] && years <= AGES[i + 1][0]) { low = AGES[i]; high = AGES[i + 1]; break; }
  const f = (years - low[0]) / Math.max(high[0] - low[0], 1);
  const young = human.bodies[gender];
  const of = (name) => name === 'young' ? {delta: null, joints: young.joints, height: young.height} : human.ages[gender][name];
  const a = of(low[1]), b = of(high[1]);
  const positions = Float32Array.from(young.positions);
  for (let i = 0; i < positions.length; i++) positions[i] += (a.delta ? a.delta[i] : 0) * (1 - f) + (b.delta ? b.delta[i] : 0) * f;
  const joints = Object.fromEntries(Object.keys(young.joints).map((name) => [name, a.joints[name].map((value, k) => value * (1 - f) + b.joints[name][k] * f)]));
  let top = 0;
  for (let i = 1; i < positions.length; i += 3) top = Math.max(top, positions[i]);
  human.bodies[key] = {positions, joints, height: top, sliders: young.sliders};
  return key;
}

// v232: a shop mannequin's body: the same proportions, the head smoothed into an egg (no eyes, nose, mouth or ears), as the white
// display mannequins are. Smoothing (Taubin: it keeps the volume) only where the head bone holds the skin, fading out at the neck.
function plainKey(human, key) {
  const plain = `${key}#plain`;
  if (human.bodies[plain]) return plain;
  const body = human.bodies[key], count = human.count, positions = Float32Array.from(body.positions);
  const weld = new Int32Array(count), seen = new Map();
  for (let i = 0; i < count; i++) {
    const id = `${Math.round(positions[i * 3] * 1e4)},${Math.round(positions[i * 3 + 1] * 1e4)},${Math.round(positions[i * 3 + 2] * 1e4)}`;
    if (!seen.has(id)) seen.set(id, i);
    weld[i] = seen.get(id);
  }
  const head = human.joints.indexOf('head');
  const strength = new Float32Array(count);
  for (let i = 0; i < count; i++) {
    let w = 0;
    for (let k = 0; k < 4; k++) if (human.bones[i * 4 + k] === head) w += human.weights[i * 4 + k];
    strength[weld[i]] = Math.max(strength[weld[i]], Math.min(1, Math.max(0, (w - 0.25) / 0.65)) ** 1.5);
  }
  // the head becomes an egg: each of its points pushed or pulled, along the line from the head's centre, onto an egg as wide, tall and
  // deep as the head (without the ears), a little narrower at the chin. Where the head bone holds less (the neck), less so.
  const low = [Infinity, Infinity, Infinity], high = [-Infinity, -Infinity, -Infinity];
  for (let i = 0; i < count; i++) if (weld[i] === i && strength[i] > 0.95) for (let k = 0; k < 3; k++) {
    low[k] = Math.min(low[k], positions[i * 3 + k]); high[k] = Math.max(high[k], positions[i * 3 + k]);
  }
  const centre = [0, 1, 2].map((k) => (low[k] + high[k]) / 2);
  // the inside of the mouth and the eyes' sockets face the head's centre: once on the egg they would show as dark stripes, so they go
  const original = body.positions, t = human.triangles, kept = [];
  for (let i = 0; i < t.length; i += 3) {
    const [a, b, c] = [t[i], t[i + 1], t[i + 2]];
    if (Math.min(strength[weld[a]], strength[weld[b]], strength[weld[c]]) > 0.5) {
      const p = (v, k) => original[v * 3 + k];
      const e1 = [0, 1, 2].map((k) => p(b, k) - p(a, k)), e2 = [0, 1, 2].map((k) => p(c, k) - p(a, k));
      const n = [e1[1] * e2[2] - e1[2] * e2[1], e1[2] * e2[0] - e1[0] * e2[2], e1[0] * e2[1] - e1[1] * e2[0]];
      const out = [0, 1, 2].map((k) => (p(a, k) + p(b, k) + p(c, k)) / 3 - centre[k]);
      if (n[0] * out[0] + n[1] * out[1] + n[2] * out[2] < 0) continue;
    }
    kept.push(a, b, c);
  }
  const half = [(high[0] - low[0]) / 2 * 0.8, (high[1] - low[1]) / 2 * 0.98, (high[2] - low[2]) / 2 * 0.92];
  centre[2] -= half[2] * 0.03;
  for (let i = 0; i < count; i++) {
    if (weld[i] !== i || !strength[i]) continue;
    const d = [0, 1, 2].map((k) => positions[i * 3 + k] - centre[k]);
    const length = Math.hypot(...d) || 1e-6;
    const u = d.map((v) => v / length);
    const taper = 1 - 0.11 * (1 - u[1]);  // the chin narrower than the crown, smoothly
    const radius = 1 / Math.sqrt((u[0] / (half[0] * taper)) ** 2 + (u[1] / half[1]) ** 2 + (u[2] / (half[2] * taper)) ** 2);
    const f = strength[i];
    for (let k = 0; k < 3; k++) positions[i * 3 + k] += (centre[k] + u[k] * radius - positions[i * 3 + k]) * f;
  }
  for (let i = 0; i < count; i++) if (weld[i] !== i) for (let k = 0; k < 3; k++) positions[i * 3 + k] = positions[weld[i] * 3 + k];
  human.bodies[plain] = {...body, positions, triangles: Uint32Array.from(kept)};
  return plain;
}

function restShape(human, gender, shape = {}) {
  const body = human.bodies[gender];
  const points = Float32Array.from(body.positions);
  for (const [key, amount] of Object.entries(shape)) {
    const value = Math.max(-1, Math.min(1, Number(amount) || 0));
    const deltas = body.sliders[key]?.[value < 0 ? 0 : 1];
    if (!deltas || !value) continue;
    for (let i = 0; i < points.length; i++) points[i] += deltas[i] * Math.abs(value);
  }
  return points;
}

// v243 (charbaby's step 2, without Blender): a character made from photos moved by the realistic body's skeleton instead of a guessed one.
// The realistic body, as tall as the figure and in the character's own pose (its photo's), is put inside the character's mesh; each point
// of the mesh takes the bones of the body's nearest point (MakeHuman's own skin weights, made by hand for a real body), and then moves as
// those bones move. The arms bend at the elbow and not at the jacket.
const humanBindings = new Map();

// How far, on the whole, the mesh's points are from the mannequin's bones in a pose (each from its nearest bone's surface): the smaller,
// the better the mannequin in that pose lies inside the mesh.
function meshMiss(figure, meshes, pose, height) {
  applyPose(figure, 'stand', pose, 0);
  figure.body.updateMatrixWorld(true);
  const bodyInverse = new THREE.Matrix4().copy(figure.body.matrixWorld).invert();
  const segments = BONES.map(([joint, from, to]) => {
    const start = figure.joints[from].getWorldPosition(new THREE.Vector3());
    const end = typeof to === 'string' ? figure.joints[to].getWorldPosition(new THREE.Vector3())
      : new THREE.Vector3(...to).multiplyScalar(height / 1.75).applyMatrix4(figure.joints[from].matrixWorld);
    return {a: start.applyMatrix4(bodyInverse), b: end.applyMatrix4(bodyInverse), radius: (RADIUS[joint] || 0.05) * height / 1.75};
  });
  let miss = 0;
  const point = new THREE.Vector3();
  for (const mesh of meshes) {
    const array = mesh.geometry.attributes.position.array, step = Math.max(1, Math.round(array.length / 3 / 4000));
    for (let i = 0; i < array.length / 3; i += step) {
      point.fromArray(array, i * 3);
      let best = Infinity;
      for (const segment of segments) best = Math.min(best, Math.max(0, distanceToSegment(point, segment.a, segment.b) - segment.radius));
      miss += Math.min(best, 0.3);
    }
  }
  return miss;
}

export function dressCharacterHuman(figure, model, human, {src, height, body, age = null, girl = false, turn = 0, pose, joints, lift, bound = {}}) {
  const key = `${src}|${height}|${body}|${age}|${girl}|${turn}|${JSON.stringify(bound)}`;
  const rig = makeRig(figure, human, {body, height, age, girl});
  if (!humanBindings.has(key)) {
    applyPose(figure, 'stand', bound, 0);
    figure.body.updateMatrixWorld(true);
    const meshes = fitted(model, figure, height, turn);
    // v244: the photo's turn (root) is kept only if the mesh agrees: some models make the mesh facing the camera's way, some straight
    if (bound.root && Math.abs(bound.root[1]) > 3) {
      const straight = {...bound, root: [bound.root[0], 0, bound.root[2]]};
      if (meshMiss(figure, meshes, straight, height) < meshMiss(figure, meshes, bound, height)) bound = straight;
    }
    applyPose(figure, 'stand', bound, 0);
    figure.body.updateMatrixWorld(true);
    const bind = rig.solve('stand', bound, 0);
    const inside = bind.skinPoints(rig.points, human.bones, human.weights, human.count, rig.scale);
    // v243: each point of the mesh first goes to a part of the body (the trunk, an arm, a leg) by the mannequin's bone it is nearest, as
    // before; then it takes the bones of the realistic body's nearest point of that same part. A wide jacket's side, near the arm, keeps
    // to the trunk (the arm never drags the chest), and the arm, the elbow and the shoulder bend as a real body's do.
    const partOf = (name) => /^[lr]_(shoulder|elbow|wrist)$/.test(name) ? `${name[0]}_arm` : /^[lr]_(hip|knee|ankle)$/.test(name) ? `${name[0]}_leg` : 'trunk';
    const bodyInverse = new THREE.Matrix4().copy(figure.body.matrixWorld).invert();
    const segments = BONES.map(([joint, from, to]) => {
      const start = figure.joints[from].getWorldPosition(new THREE.Vector3());
      const end = typeof to === 'string' ? figure.joints[to].getWorldPosition(new THREE.Vector3())
        : new THREE.Vector3(...to).multiplyScalar(height / 1.75).applyMatrix4(figure.joints[from].matrixWorld);
      return {joint, part: partOf(joint), a: start.applyMatrix4(bodyInverse), b: end.applyMatrix4(bodyInverse), radius: (RADIUS[joint] || 0.05) * height / 1.75};
    });
    // the body's points, by part (each by its strongest bone), in a grid of 4 cm cells to find the nearest quickly
    const cellSize = 0.04, grids = {};
    const keyOf = (x, y, z) => `${Math.floor(x / cellSize)},${Math.floor(y / cellSize)},${Math.floor(z / cellSize)}`;
    for (let i = 0; i < human.count; i++) {
      let strongest = 0;
      for (let k = 1; k < 4; k++) if (human.weights[i * 4 + k] > human.weights[i * 4 + strongest]) strongest = k;
      const part = partOf(human.joints[human.bones[i * 4 + strongest]]);
      inside[i * 3] += bind.offset.x; inside[i * 3 + 1] += bind.offset.y; inside[i * 3 + 2] += bind.offset.z;
      const grid = grids[part] || (grids[part] = new Map());
      const k = keyOf(inside[i * 3], inside[i * 3 + 1], inside[i * 3 + 2]);
      if (!grid.has(k)) grid.set(k, []);
      grid.get(k).push(i);
    }
    const nearest = (grid, x, y, z) => {
      const cx = Math.floor(x / cellSize), cy = Math.floor(y / cellSize), cz = Math.floor(z / cellSize);
      let best = -1, bestDistance = Infinity;
      for (let reach = 1; reach <= 12; reach++) {
        for (let dx = -reach; dx <= reach; dx++) for (let dy = -reach; dy <= reach; dy++) for (let dz = -reach; dz <= reach; dz++) {
          if (reach > 1 && Math.max(Math.abs(dx), Math.abs(dy), Math.abs(dz)) < reach) continue;  // only the new shell
          for (const i of grid.get(`${cx + dx},${cy + dy},${cz + dz}`) || []) {
            const d = (inside[i * 3] - x) ** 2 + (inside[i * 3 + 1] - y) ** 2 + (inside[i * 3 + 2] - z) ** 2;
            if (d < bestDistance) { bestDistance = d; best = i; }
          }
        }
        if (best >= 0 && Math.sqrt(bestDistance) < (reach - 1) * cellSize) break;  // nothing nearer can be further out
      }
      return Math.max(0, best);
    };
    const point = new THREE.Vector3();
    for (const mesh of meshes) {
      const position = mesh.geometry.attributes.position;
      mesh.rest = Float32Array.from(position.array);
      mesh.nearest = new Uint32Array(position.count);
      mesh.strongest = new Uint8Array(position.count);
      for (let i = 0; i < position.count; i++) {
        point.fromBufferAttribute(position, i);
        let part = 'trunk', bestDistance = Infinity;
        for (const segment of segments) {
          const d = Math.max(0, distanceToSegment(point, segment.a, segment.b) - segment.radius);
          if (d < bestDistance) { bestDistance = d; part = segment.part; }
        }
        const j = mesh.nearest[i] = nearest(grids[part] || grids.trunk, point.x, point.y, point.z);
        let strongest = 0;
        for (let k = 1; k < 4; k++) if (human.weights[j * 4 + k] > human.weights[j * 4 + strongest]) strongest = k;
        mesh.strongest[i] = human.bones[j * 4 + strongest];
      }
      clothWeights(mesh, human, segments, partOf, height);
    }
    humanBindings.set(key, {meshes, bind});
  }
  const {meshes, bind} = humanBindings.get(key);
  const now = rig.solve(pose, joints || {}, lift || 0);
  figure.body.updateMatrixWorld(true);
  // each joint: from where it was at the binding to where it is now (turn since then, then its place)
  const moves = human.joints.map((name) => {
    const turnBy = now.rotation[name].clone().multiply(bind.rotation[name].clone().invert());
    return {turnBy, from: bind.place[name].clone().add(bind.offset), to: now.place[name].clone().add(now.offset)};
  });
  figure.body.traverse((child) => { if (child.isMesh) child.visible = false; });
  const v = new THREE.Vector3(), part = new THREE.Vector3(), sum = new THREE.Vector3();
  // v325: lying down, a wide skirt falls on the legs and the floor instead of standing up like a bell
  const foot = (side) => now.place[`${side}_ankle`].clone().add(now.offset), top = now.place.l_hip.clone().add(now.place.r_hip).multiplyScalar(0.5).add(now.offset), end = foot('l').add(foot('r')).multiplyScalar(0.5);
  const along = end.clone().sub(top), lying = Math.abs(along.y) < along.length() * 0.45;
  const fall = (p) => {
    const t = Math.max(0, Math.min(1.15, ((p.x - top.x) * along.x + (p.z - top.z) * along.z) / Math.max(1e-6, along.x ** 2 + along.z ** 2)));
    const middle = top.y + along.y * t, over = p.y - middle, thick = 0.13 - 0.05 * t;
    if (over > thick) p.y = middle + thick + (over - thick) * 0.12;
    else if (over < -0.09) p.y = middle - 0.09 + (over + 0.09) * 0.05;
  };
  for (const mesh of meshes) {
    const geometry = mesh.geometry.clone();
    const position = geometry.attributes.position;
    for (let i = 0; i < position.count; i++) {
      v.set(mesh.rest[i * 3], mesh.rest[i * 3 + 1], mesh.rest[i * 3 + 2]);
      sum.set(0, 0, 0);
      for (let k = 0; k < 4; k++) {
        const w = mesh.weights4[i * 4 + k];
        if (!w) continue;
        const move = moves[mesh.bones4[i * 4 + k]];
        part.copy(v).sub(move.from).applyQuaternion(move.turnBy).add(move.to);
        sum.addScaledVector(part, w);
      }
      if (lying && mesh.skirt?.[i]) fall(sum);
      position.setXYZ(i, sum.x, sum.y, sum.z);
    }
    if (mesh.ties.length) {  // v325: stretched ones only
      const index = geometry.index, at = (k) => (index ? index.getX(k) : k), a = new THREE.Vector3(), b = new THREE.Vector3(), gone = new Set();
      const rest = (i, j) => Math.hypot(mesh.rest[i * 3] - mesh.rest[j * 3], mesh.rest[i * 3 + 1] - mesh.rest[j * 3 + 1], mesh.rest[i * 3 + 2] - mesh.rest[j * 3 + 2]);
      for (const c of mesh.ties) for (const [i, j] of [[at(c), at(c + 1)], [at(c + 1), at(c + 2)], [at(c), at(c + 2)]]) {
        const long = a.fromBufferAttribute(position, i).distanceTo(b.fromBufferAttribute(position, j));
        if (long > 0.03 && long > 2.5 * rest(i, j)) { gone.add(c); break; }
      }
      if (gone.size) {
        const total = index ? index.count : position.count, kept = [];
        for (let c = 0; c < total; c += 3) if (!gone.has(c)) kept.push(at(c), at(c + 1), at(c + 2));
        geometry.setIndex(kept);
      }
    }
    position.needsUpdate = true;
    geometry.computeVertexNormals();
    geometry.computeBoundingSphere();
    for (const material of [mesh.material].flat()) if (material?.isMeshStandardMaterial && !material.metalnessMap && material.metalness > 0.5) material.metalness = 0;
    const skin = new THREE.Mesh(geometry, mesh.material);
    skin.castShadow = skin.receiveShadow = true;
    skin.userData.character = true;
    figure.body.add(skin);
  }
}

// v243: the realistic body's rig, for a figure: its proportions (sex, age, build) and a way to put it in any pose (each joint's turn and
// place, every point moved by its bones). Used to dress the figure (dressHuman) and to move a character made from photos with it.
function makeRig(figure, human, {body = 'woman', height = 1.66, shape, age = null, girl = false, face = null} = {}) {
  const sex = body === 'woman' || (body === 'child' && girl) ? 'female' : 'male';
  const aged = bodyKey(human, sex, age ?? (body === 'child' ? 8 : 25));
  const gender = aged;  // v233: a sculpture keeps the real face (the egg head of v232 looked like a Martian)
  const asset = human.bodies[gender];
  const scale = height / asset.height;
  const points = addExpression(human, restShape(human, gender, shape), face);
  const rest = Object.fromEntries(Object.entries(asset.joints).map(([name, p]) => [name, new THREE.Vector3(p[0], p[1], p[2]).multiplyScalar(scale)]));
  // the mannequin standing, then in its pose: each joint's turn from standing, and where its hips went
  const bodySpace = (node) => new THREE.Matrix4().copy(figure.body.matrixWorld).invert().multiply(node.matrixWorld);
  const read = () => {
    figure.body.updateMatrixWorld(true);
    return Object.fromEntries(human.joints.map((name) => {
      const m = bodySpace(figure.joints[name]);
      return [name, {q: new THREE.Quaternion().setFromRotationMatrix(m), p: new THREE.Vector3().setFromMatrixPosition(m)}];
    }));
  };
  applyPose(figure, 'stand', {}, 0);
  const stand = read();
  // v242: the body in a pose: each joint's turn from standing (its bone first lined up with the mannequin's), and where each joint goes
  const solve = (poseName, overrides, lifted) => {
    applyPose(figure, poseName, overrides || {}, lifted || 0);
    const posed = read();
    const turn = {};
    for (const name of human.joints) {
      const child = CHAIN[name];
      let line = new THREE.Quaternion();
      if (TRUNK.has(name)) {
        // v230: the back, the neck and the head keep the body's own natural curve
      } else if (child) {
        const from = rest[child].clone().sub(rest[name]).normalize();
        const to = stand[child].p.clone().sub(stand[name].p).normalize();
        line = new THREE.Quaternion().setFromUnitVectors(from, to);
      } else if (PARENT[name] && name !== 'head') {
        line = null;  // a hand, a foot: lined up as its parent bone (v224: the head keeps its own)
      }
      turn[name] = {line, delta: posed[name].q.clone().multiply(stand[name].q.clone().invert())};
    }
    const rotation = {}, place = {};
    for (const name of ['hips', 'spine', 'chest', 'neck', 'head', 'l_shoulder', 'l_elbow', 'l_wrist', 'r_shoulder', 'r_elbow', 'r_wrist', 'l_hip', 'l_knee', 'l_ankle', 'r_hip', 'r_knee', 'r_ankle']) {
      const line = turn[name].line || turn[PARENT[name]].line;
      turn[name].line = line;
      rotation[name] = turn[name].delta.clone().multiply(line);
      if (name === 'hips') place.hips = rest.hips.clone().add(posed.hips.p.clone().sub(stand.hips.p));
      else place[name] = place[PARENT[name]].clone().add(rest[name].clone().sub(rest[PARENT[name]]).applyQuaternion(rotation[PARENT[name]]));
    }
    const skinPoints = (source, bones, weights, count, factor) => {
      const out = new Float32Array(count * 3);
      const v = new THREE.Vector3(), part = new THREE.Vector3(), sum = new THREE.Vector3();
      const index = human.joints.map((name) => [rotation[name], rest[name], place[name]]);
      for (let i = 0; i < count; i++) {
        v.set(source[i * 3] * factor, source[i * 3 + 1] * factor, source[i * 3 + 2] * factor);
        sum.set(0, 0, 0);
        for (let k = 0; k < 4; k++) {
          const w = weights[i * 4 + k];
          if (!w) continue;
          const [q, from, to] = index[bones[i * 4 + k]];
          part.copy(v).sub(from).applyQuaternion(q).add(to);
          sum.addScaledVector(part, w);
        }
        out[i * 3] = sum.x; out[i * 3 + 1] = sum.y; out[i * 3 + 2] = sum.z;
      }
      return out;
    };
    return {posed, place, skinPoints, rotation, offset: posed.hips.p.clone().sub(place.hips)};
  };
  return {gender, scale, points, rest, asset, solve};
}

export function dressHuman(figure, human, {body = 'woman', height = 1.66, pose, joints, lift, shape, outfit, age = null, girl = false, plain = false, skin: painted = null, textures = null, face = null} = {}) {
  if (plain && outfit) outfit = {...outfit, hair: 'none'};  // a shop mannequin has no hair (it may wear clothes)
  const {gender, scale, points, solve} = makeRig(figure, human, {body, height, shape, age, girl, face});
  // v242: painted from a photo: the body in the photo's pose, matched to where SAM 3D Body saw the person, gives each point its place in the photo
  const paint = painted?.points && textures?.front ? photoPaint(human, gender, points, scale, solve('stand', painted.pose || {}, 0), painted) : null;
  const {posed, place, skinPoints} = solve(pose, joints, lift);
  const count = human.count;
  const out = skinPoints(points, human.bones, human.weights, count, scale);
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.BufferAttribute(out, 3));
  geometry.setAttribute('uv', new THREE.BufferAttribute(human.uv, 2));
  geometry.setIndex(new THREE.BufferAttribute(human.bodies[gender].triangles || human.triangles, 1));
  geometry.computeVertexNormals();
  // the body stands where the mannequin stood: its hips over the mannequin's
  let material = new THREE.MeshStandardMaterial(plain ? {color: 0xe6e6eb, roughness: 0.42} : {color: 0xc9a58c, roughness: 0.75});
  if (paint) {  // v242: the photo on the front, the back view on the back, a plain colour of the person where the photo cannot see
    geometry.setAttribute('uv', new THREE.BufferAttribute(paint.front, 2));
    geometry.setAttribute('uv1', new THREE.BufferAttribute(paint.back, 2));
    geometry.setIndex(new THREE.BufferAttribute(paint.index, 1));
    geometry.clearGroups();
    paint.groups.forEach(([start, length, which]) => geometry.addGroup(start, length, which));
    const front = new THREE.MeshStandardMaterial({map: textures.front, roughness: 0.8});
    const backMap = textures.back || textures.front;
    const back = new THREE.MeshStandardMaterial({map: backMap, roughness: 0.8});
    if (textures.back) {
      back.map.channel = 1;
    } else {
      back.map = null;
      back.color.set(paint.fill);
    }
    material = [front, back, new THREE.MeshStandardMaterial({color: paint.fill, roughness: 0.85})];
    outfit = null;  // its clothes and hair are in the photo
  } else if (human.eyesStart && human.tones) {  // v233: the eyes, after the skin's triangles: white, iris and pupil (one white for a sculpture)
    const total = geometry.index.count;
    geometry.addGroup(0, human.eyesStart, 0);
    geometry.addGroup(human.eyesStart, total - human.eyesStart, 1);
    const colours = new Float32Array(human.count * 3);
    const tone = {0: [1, 1, 1], 1: [0.93, 0.92, 0.89], 2: [0.33, 0.22, 0.14], 3: [0.04, 0.03, 0.03], 4: [0.94, 0.92, 0.84], 5: [0.72, 0.38, 0.4], 6: [0.28, 0.1, 0.1]};  // v304: GNM's teeth, gums and tongue, the mouth's inside  // v304: GNM's teeth, gums and tongue
    for (let i = 0; i < human.count; i++) colours.set(tone[human.tones[i]] || tone[0], i * 3);
    geometry.setAttribute('color', new THREE.BufferAttribute(colours, 3));
    const eyes = plain ? material : new THREE.MeshStandardMaterial({vertexColors: true, roughness: 0.25});
    material = [material, eyes];
  }
  const skin = new THREE.Mesh(geometry, material);
  skin.position.set(posed.hips.p.x - place.hips.x, posed.hips.p.y - place.hips.y, posed.hips.p.z - place.hips.z);
  skin.castShadow = skin.receiveShadow = true;
  skin.userData.character = true;
  figure.body.traverse((child) => { if (child.isMesh) child.visible = false; });
  figure.body.add(skin);
  if (outfit) {
    const clothes = dressOutfit(human, gender, points, out, outfit, (source, bones, weights, n) => skinPoints(source, bones, weights, n, scale), scale);
    clothes.position.copy(skin.position);
    skin.add(clothes);
    clothes.position.set(0, 0, 0);
  }
  return skin;
}

// v242 (charbaby's last step, without Blender): the realistic body painted from a photo of the person. The body is put in the photo's pose
// (SAM 3D Body's), then turned, moved and scaled so that its joints fall on the joints SAM 3D Body found in the photo (the best similarity,
// Horn's method); then each of its points is seen through the photo's camera: where it shows, it takes the photo's colour, where it faces
// away the back view's (a picture of the person from behind, mirrored), and where it is hidden (an arm in front of it) a plain colour.
function similarity(from, to) {
  const n = from.length;
  const a0 = from.reduce((sum, p) => sum.add(p), new THREE.Vector3()).multiplyScalar(1 / n);
  const b0 = to.reduce((sum, p) => sum.add(p), new THREE.Vector3()).multiplyScalar(1 / n);
  const S = [[0, 0, 0], [0, 0, 0], [0, 0, 0]];
  let spread = 0;
  for (let i = 0; i < n; i++) {
    const a = from[i].clone().sub(a0), b = to[i].clone().sub(b0);
    const av = [a.x, a.y, a.z], bv = [b.x, b.y, b.z];
    for (let r = 0; r < 3; r++) for (let c = 0; c < 3; c++) S[r][c] += av[r] * bv[c];
    spread += a.lengthSq();
  }
  const [[xx, xy, xz], [yx, yy, yz], [zx, zy, zz]] = S;
  const N = [[xx + yy + zz, yz - zy, zx - xz, xy - yx], [yz - zy, xx - yy - zz, xy + yx, zx + xz],
    [zx - xz, xy + yx, -xx + yy - zz, yz + zy], [xy - yx, zx + xz, yz + zy, -xx - yy + zz]];
  const shift = Math.abs(xx) + Math.abs(yy) + Math.abs(zz) + Math.abs(xy) + Math.abs(xz) + Math.abs(yx) + Math.abs(yz) + Math.abs(zx) + Math.abs(zy) + 1e-9;
  let q = [1, 0, 0, 0];
  for (let k = 0; k < 200; k++) {  // the largest eigenvector (power iteration on N + shift·I)
    const next = N.map((row, r) => row.reduce((sum, value, c) => sum + value * q[c], 0) + shift * q[r]);
    const length = Math.hypot(...next) || 1;
    q = next.map((value) => value / length);
  }
  const rotation = new THREE.Quaternion(q[1], q[2], q[3], q[0]).normalize();
  let dot = 0;
  for (let i = 0; i < n; i++) dot += to[i].clone().sub(b0).dot(from[i].clone().sub(a0).applyQuaternion(rotation));
  const scale = dot / Math.max(spread, 1e-9);
  const shiftBy = b0.clone().sub(a0.clone().applyQuaternion(rotation).multiplyScalar(scale));
  return {rotation, scale, shift: shiftBy};
}

function photoPaint(human, key, points, scale, solved, painted) {
  const count = human.count;
  const posed = solved.skinPoints(points, human.bones, human.weights, count, scale);
  const from = [], to = [];
  for (const [name, p] of Object.entries(painted.points)) {
    if (!solved.place[name] || !Array.isArray(p)) continue;
    from.push(solved.place[name].clone());
    to.push(new THREE.Vector3(p[0], -p[1], -p[2]));  // SAM 3D Body's camera (x right, y down, z away) -> y up, the camera looking down -z
  }
  if (from.length < 6) return null;
  const fit = similarity(from, to);
  const triangles = human.bodies[key].triangles || human.triangles;
  const shape = new THREE.BufferGeometry();
  shape.setAttribute('position', new THREE.BufferAttribute(posed, 3));
  shape.setIndex(new THREE.BufferAttribute(triangles, 1));
  shape.computeVertexNormals();
  const normals = shape.attributes.normal.array;
  const [width, height] = painted.size, focal = painted.focal;
  const camera = new Float32Array(count * 3), facing = new Float32Array(count);
  const front = new Float32Array(count * 2), back = new Float32Array(count * 2);
  const v = new THREE.Vector3(), nrm = new THREE.Vector3();
  for (let i = 0; i < count; i++) {
    v.fromArray(posed, i * 3).applyQuaternion(fit.rotation).multiplyScalar(fit.scale).add(fit.shift);
    nrm.fromArray(normals, i * 3).applyQuaternion(fit.rotation);
    camera.set([v.x, v.y, v.z], i * 3);
    facing[i] = nrm.dot(v);  // < 0: it faces the camera
    const depth = Math.max(-v.z, 1e-3);
    const u = focal * v.x / depth + width / 2, w = focal * -v.y / depth + height / 2;
    front.set([u / width, 1 - w / height], i * 2);
    back.set([1 - u / width, 1 - w / height], i * 2);
  }
  // what the photo cannot see: a point behind another one, by a coarse depth buffer of the points facing the camera (and from behind)
  const GW = 200, GH = Math.max(1, Math.round(200 * height / width));
  const nearest = new Float32Array(GW * GH).fill(Infinity), farthest = new Float32Array(GW * GH).fill(-Infinity);
  const cell = (i) => {
    const x = Math.floor(front[i * 2] * GW), y = Math.floor((1 - front[i * 2 + 1]) * GH);
    return x < 0 || y < 0 || x >= GW || y >= GH ? -1 : y * GW + x;
  };
  for (let i = 0; i < count; i++) {
    const c = cell(i);
    if (c < 0) continue;
    const depth = -camera[i * 3 + 2], x = c % GW, y = Math.floor(c / GW);
    for (let dy = -1; dy <= 1; dy++) for (let dx = -1; dx <= 1; dx++) {
      const xx = x + dx, yy = y + dy;
      if (xx < 0 || yy < 0 || xx >= GW || yy >= GH) continue;
      const k = yy * GW + xx;
      if (facing[i] < 0) nearest[k] = Math.min(nearest[k], depth);
      else farthest[k] = Math.max(farthest[k], depth);
    }
  }
  const seen = new Uint8Array(count);  // 1 from the front, 2 from behind
  for (let i = 0; i < count; i++) {
    const c = cell(i);
    if (c < 0) continue;
    const depth = -camera[i * 3 + 2];
    if (facing[i] < 0 && depth <= nearest[c] + 0.05) seen[i] = 1;
    else if (facing[i] >= 0 && depth >= farthest[c] - 0.05) seen[i] = 2;
  }
  const groups = [[], [], []];
  for (let t = 0; t < triangles.length; t += 3) {
    const tri = [triangles[t], triangles[t + 1], triangles[t + 2]];
    const f = tri.filter((i) => seen[i] === 1).length, b = tri.filter((i) => seen[i] === 2).length;
    groups[f >= 2 ? 0 : b >= 2 ? 1 : 2].push(...tri);
  }
  const index = new Uint32Array(triangles.length);
  let at = 0;
  const ranges = groups.map((list, which) => { index.set(list, at); const range = [at, list.length, which]; at += list.length; return range; });
  return {front, back, index, groups: ranges, fill: painted.fill || '#6b6560'};
}

// v223 (GarmentCode's and mesh-2-hair's idea, without their simulators or Blender): clothes, shoes and hair made from the body itself.
// A garment is the part of the skin it covers, a little outside it (so it bends with every joint), or, for a skirt and long hair,
// a sheet built around the body and tied to its bones. Each is given by a few words: what kind, and its colour.
export const OUTFIT = {
  top: ['none', 'tshirt', 'longsleeve', 'tank', 'jacket', 'bikini', 'swimsuit'],  // v299: swimwear
  bottom: ['none', 'trousers', 'shorts', 'skirt', 'longskirt', 'briefs'],
  hair: ['none', 'short', 'long', 'bun', 'ponytail'],
};
export const OUTFIT_COLORS = {top: '#6b7f99', bottom: '#3b4150', shoes: '#2b2623', hair: '#3b2a1f'};
const studiedAssets = new WeakMap();  // v304: one study for each body file (MakeHuman's and GNM's have other meshes)

function study(human, gender) {
  if (!studiedAssets.has(human)) studiedAssets.set(human, {});
  const studied = studiedAssets.get(human);
  if (studied[gender]) return studied[gender];
  const body = human.bodies[gender], points = body.positions, count = human.count, names = human.joints;
  const joint = (name) => new THREE.Vector3(...body.joints[name]);
  const dominant = new Uint8Array(count);
  for (let i = 0; i < count; i++) {
    let best = 0;
    for (let k = 1; k < 4; k++) if (human.weights[i * 4 + k] > human.weights[i * 4 + best]) best = k;
    dominant[i] = human.bones[i * 4 + best];
  }
  // where along its arm or its leg a point is: 0 at the shoulder or the hip, 1 at the wrist or the ankle
  const along = new Float32Array(count).fill(-9);
  const v = new THREE.Vector3();
  for (const side of ['l', 'r']) {
    const shoulder = joint(`${side}_shoulder`), wrist = joint(`${side}_wrist`), arm = wrist.clone().sub(shoulder);
    const hip = joint(`${side}_hip`), ankle = joint(`${side}_ankle`);
    for (let i = 0; i < count; i++) {
      const name = names[dominant[i]];
      v.set(points[i * 3], points[i * 3 + 1], points[i * 3 + 2]);
      if (name === `${side}_shoulder` || name === `${side}_elbow` || name === `${side}_wrist`) along[i] = v.clone().sub(shoulder).dot(arm) / arm.lengthSq();
      if (name === `${side}_hip` || name === `${side}_knee` || name === `${side}_ankle`) along[i] = (hip.y - v.y) / (hip.y - ankle.y);
    }
  }
  // the same point on both sides of a texture seam turns into one, so a garment's surface has no cracks
  const weld = new Int32Array(count), seen = new Map();
  for (let i = 0; i < count; i++) {
    const key = `${Math.round(points[i * 3] * 1e4)},${Math.round(points[i * 3 + 1] * 1e4)},${Math.round(points[i * 3 + 2] * 1e4)}`;
    if (!seen.has(key)) seen.set(key, i);
    weld[i] = seen.get(key);
  }
  // the head's box, for the hairline
  const head = names.indexOf('head'), box = new THREE.Box3();
  for (let i = 0; i < count; i++) if (dominant[i] === head) box.expandByPoint(v.set(points[i * 3], points[i * 3 + 1], points[i * 3 + 2]));
  studied[gender] = {dominant, along, weld, head: box};
  return studied[gender];
}

function weldedNormals(study, positions, triangles, count) {
  const sum = new Float32Array(count * 3);
  const a = new THREE.Vector3(), b = new THREE.Vector3(), c = new THREE.Vector3(), n = new THREE.Vector3();
  for (let t = 0; t < triangles.length; t += 3) {
    const [i, j, k] = [triangles[t], triangles[t + 1], triangles[t + 2]];
    a.fromArray(positions, i * 3); b.fromArray(positions, j * 3); c.fromArray(positions, k * 3);
    n.subVectors(c, b).cross(a.clone().sub(b));
    for (const index of [i, j, k]) { const w = study.weld[index] * 3; sum[w] += n.x; sum[w + 1] += n.y; sum[w + 2] += n.z; }
  }
  const out = new Float32Array(count * 3);
  for (let i = 0; i < count; i++) {
    const w = study.weld[i] * 3;
    n.set(sum[w], sum[w + 1], sum[w + 2]).normalize();
    out[i * 3] = n.x; out[i * 3 + 1] = n.y; out[i * 3 + 2] = n.z;
  }
  return out;
}

// a sheet around the body, ring by ring: for each height, as far out as the body reaches there in each direction, plus a gap
function sheet(points, keep, center, rings, around, {from = 0, to = Math.PI * 2, gap = 0.012, flare = 0, grow = 0}) {
  const count = points.length / 3, slab = Math.abs(rings[0] - rings[rings.length - 1]) / rings.length + 0.01;
  const positions = [], heights = [], sides = [];
  let last = null;
  rings.forEach((y, r) => {
    const reach = new Float32Array(around + 1);
    for (let i = 0; i < count; i++) {
      if (!keep(i) || Math.abs(points[i * 3 + 1] - y) > slab) continue;
      const dx = points[i * 3] - center.x, dz = points[i * 3 + 2] - center.z;
      let angle = Math.atan2(dx, dz);
      if (angle < 0) angle += Math.PI * 2;
      const span = to - from;
      let f = ((angle - from + Math.PI * 4) % (Math.PI * 2)) / span;
      if (f > 1) continue;
      const bin = Math.round(f * around), radius = Math.hypot(dx, dz);
      for (const b of [bin - 1, bin, bin + 1]) if (b >= 0 && b <= around) reach[b] = Math.max(reach[b], radius);
    }
    const f = r / (rings.length - 1);
    const ring = Array.from(reach, (radius, b) => {
      let value = (radius || (last ? last[b] - gap - flare * f : 0.05)) + gap + flare * f;
      if (last && grow >= 0) value = Math.max(value, last[b] - 0.004 + grow);
      return value;
    });
    for (let b = 0; b <= around; b++) {
      const angle = from + (to - from) * b / around;
      positions.push(center.x + Math.sin(angle) * ring[b], y, center.z + Math.cos(angle) * ring[b]);
      heights.push(f); sides.push(Math.sin(angle));
    }
    last = ring;
  });
  const index = [];
  for (let r = 0; r < rings.length - 1; r++) for (let b = 0; b < around; b++) {
    const a = r * (around + 1) + b, c = a + around + 1;
    index.push(a, c, a + 1, a + 1, c, c + 1);
  }
  return {positions: Float32Array.from(positions), heights, sides, index};
}

function tie(count, weightsOf, names) {
  const bones = new Uint8Array(count * 4), weights = new Float32Array(count * 4);
  for (let i = 0; i < count; i++) {
    const list = Object.entries(weightsOf(i)).filter(([, w]) => w > 0.001).slice(0, 4);
    const total = list.reduce((sum, [, w]) => sum + w, 0) || 1;
    list.forEach(([name, w], k) => { bones[i * 4 + k] = names.indexOf(name); weights[i * 4 + k] = w / total; });
  }
  return {bones, weights};
}

function dressOutfit(human, gender, points, posed, outfit, skin, scale) {
  const group = new THREE.Group(), facts = study(human, gender), names = human.joints, count = human.count;
  const asset = human.bodies[gender], H = asset.height, J = (name) => new THREE.Vector3(...asset.joints[name]);
  const normals = weldedNormals(facts, posed, human.triangles, count);
  const nameOf = (i) => names[facts.dominant[i]];
  const torso = (i) => ['hips', 'spine', 'chest'].includes(nameOf(i));
  const arm = (i) => /_(shoulder|elbow|wrist)$/.test(nameOf(i));
  const leg = (i) => /_(hip|knee|ankle)$/.test(nameOf(i));
  const y = (i) => points[i * 3 + 1];
  const material = (key) => new THREE.MeshStandardMaterial({color: outfit[`${key}_color`] || OUTFIT_COLORS[key], roughness: 0.85, side: THREE.DoubleSide});
  const shell = (keep, gap, key) => {
    const kept = [];
    for (let t = 0; t < human.triangles.length; t += 3) {
      const [a, b, c] = [human.triangles[t], human.triangles[t + 1], human.triangles[t + 2]];
      if (keep(a) && keep(b) && keep(c)) kept.push(a, b, c);
    }
    if (!kept.length) return;
    const map = new Map(), positions = [], normal = [], index = [];
    for (const i of kept) {
      if (!map.has(i)) {
        map.set(i, positions.length / 3);
        for (let k = 0; k < 3; k++) { positions.push(posed[i * 3 + k] + normals[i * 3 + k] * gap * scale); normal.push(normals[i * 3 + k]); }
      }
      index.push(map.get(i));
    }
    const geometry = new THREE.BufferGeometry();
    geometry.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));
    geometry.setAttribute('normal', new THREE.Float32BufferAttribute(normal, 3));
    geometry.setIndex(index);
    add(geometry, key);
  };
  const add = (geometry, key) => {
    const mesh = new THREE.Mesh(geometry, material(key));
    mesh.castShadow = mesh.receiveShadow = true;
    mesh.userData.character = true;
    mesh.userData.garment = key;
    group.add(mesh);
  };
  const tied = (made, weightsOf, key) => {
    const n = made.positions.length / 3, {bones, weights} = tie(n, weightsOf, names);
    const geometry = new THREE.BufferGeometry();
    geometry.setAttribute('position', new THREE.BufferAttribute(skin(made.positions, bones, weights, n), 3));
    geometry.setIndex(made.index);
    geometry.computeVertexNormals();
    add(geometry, key);
  };
  const waist = H * 0.585, hipY = J('l_hip').y, kneeY = J('l_knee').y, ankleY = J('l_ankle').y;
  // the top
  const top = outfit.top || 'none';
  if (top === 'bikini') {  // v299: a band round the chest
    const chestY = J('chest').y;
    shell((i) => torso(i) && y(i) > chestY - 0.045 * H && y(i) < chestY + 0.02 * H, 0.008, 'top');
  } else if (top === 'swimsuit') {  // v299: one piece, from the crotch to under the arms, no sleeves
    const chestY = J('chest').y;
    shell((i) => (torso(i) && y(i) < chestY + 0.025 * H) || (leg(i) && facts.along[i] < 0.03 && facts.along[i] > -1), 0.008, 'top');
  } else if (top !== 'none') {
    const sleeve = {tshirt: 0.33, longsleeve: 0.97, tank: -0.02, jacket: 0.99}[top] ?? 0.33;
    const hem = top === 'jacket' ? H * 0.5 : H * 0.545;
    const neck = J('neck').y - (top === 'tank' ? 0.035 : 0.005) * H;
    shell((i) => (torso(i) && y(i) > hem && y(i) < neck) || (arm(i) && facts.along[i] < sleeve && (facts.along[i] > -1 || y(i) < neck)),
      top === 'jacket' ? 0.02 : 0.012, 'top');
  }
  // the bottom
  const bottom = outfit.bottom || 'none';
  if (bottom === 'trousers' || bottom === 'shorts') {
    const length = bottom === 'shorts' ? 0.33 : 0.95;
    shell((i) => (torso(i) && y(i) < waist) || (leg(i) && facts.along[i] < length), 0.007, 'bottom');
  } else if (bottom === 'briefs') {  // v299: a bikini bottom or swimming briefs
    shell((i) => (torso(i) && y(i) < H * 0.555) || (leg(i) && facts.along[i] < 0.04 && facts.along[i] > -1), 0.007, 'bottom');
  } else if (bottom === 'skirt' || bottom === 'longskirt') {
    const hem = bottom === 'skirt' ? kneeY - 0.02 * H : ankleY + 0.06 * H;
    const rings = Array.from({length: 14}, (_, r) => waist - (waist - hem) * r / 13);
    const made = sheet(points, (i) => torso(i) || leg(i), new THREE.Vector3(0, 0, J('hips').z), rings, 40,
      {gap: 0.008, flare: bottom === 'skirt' ? 0.05 : 0.09, grow: 0});
    const crotch = hipY - waist;
    tied(made, (i) => {
      const drop = Math.max(0, Math.min(1, (waist - made.positions[i * 3 + 1] + crotch * 0) / (waist - hem)));
      const side = Math.max(0, Math.min(1, 0.5 + made.positions[i * 3] / 0.18));
      const legs = Math.min(1, drop * 1.6);
      return {hips: 1 - legs, l_hip: legs * side, r_hip: legs * (1 - side)};
    }, 'bottom');
  }
  // shoes
  if (outfit.shoes) shell((i) => leg(i) && facts.along[i] > 0.955, 0.008, 'shoes');
  // hair
  const hair = outfit.hair || 'none';
  if (hair !== 'none') {
    const box = facts.head, c = box.getCenter(new THREE.Vector3()), size = box.getSize(new THREE.Vector3());
    const scalp = (i) => {
      if (nameOf(i) !== 'head') return false;
      const ny = (y(i) - c.y) / (size.y / 2), nz = (points[i * 3 + 2] - c.z) / (size.z / 2);
      return ny > 0.42 || (nz < 0.15 && ny > -0.05) || (nz < -0.35 && ny > -0.6);
    };
    shell(scalp, hair === 'short' ? 0.012 : 0.016, 'hair');
    const back = new THREE.Vector3(c.x, 0, c.z);
    if (hair === 'long') {
      const start = c.y - size.y * 0.05, end = J('l_shoulder').y - 0.13 * H;
      const rings = Array.from({length: 16}, (_, r) => start - (start - end) * r / 15);
      const made = sheet(points, (i) => torso(i) || ['neck', 'head'].includes(nameOf(i)), back, rings, 24, {from: Math.PI * 0.66, to: Math.PI * 1.34, gap: 0.026, grow: 0});
      const neckY = J('neck').y, headY = J('head').y, chestY = J('chest').y;
      tied(made, (i) => {
        const py = made.positions[i * 3 + 1];
        if (py > headY) return {head: 1};
        if (py > neckY) { const f = (headY - py) / (headY - neckY); return {head: 1 - f, neck: f}; }
        const f = Math.min(1, (neckY - py) / (0.4 * (neckY - chestY)));  // on the back it goes with the back
        return {neck: 1 - f, chest: f};
      }, 'hair');
    }
    if (hair === 'bun' || hair === 'ponytail') {
      const radius = hair === 'bun' ? size.y * 0.2 : size.y * 0.11;
      const at = new THREE.Vector3(c.x, c.y + size.y * (hair === 'bun' ? 0.32 : 0.12), c.z - size.z * 0.55 - radius * 0.45);
      const ball = new THREE.SphereGeometry(radius, 16, 12).translate(at.x, at.y, at.z);
      const made = {positions: ball.attributes.position.array, index: Array.from(ball.index.array)};
      tied(made, () => ({head: 1}), 'hair');
      if (hair === 'ponytail') {
        const length = size.y * 1.3;
        const tail = new THREE.CylinderGeometry(radius * 0.7, radius * 0.25, length, 12, 6, true).translate(at.x, at.y - length / 2 - radius * 0.3, at.z - radius * 0.3);
        const headY = J('head').y;
        const made2 = {positions: tail.attributes.position.array, index: Array.from(tail.index.array)};
        tied(made2, (i) => {
          const py = made2.positions[i * 3 + 1];
          const f = Math.max(0, Math.min(1, (headY + size.y * 0.15 - py) / length));
          return {head: 1 - f * 0.6, neck: f * 0.6};
        }, 'hair');
      }
    }
  }
  return group;
}

// v228: how tall a person usually is at an age (growth charts, rounded), to start from when the age is chosen
export function typicalHeight(age, female) {
  const table = female
    ? [[1, 0.75], [2, 0.86], [4, 1.02], [6, 1.15], [8, 1.27], [10, 1.38], [12, 1.51], [14, 1.6], [16, 1.62], [18, 1.63], [60, 1.62], [90, 1.56]]
    : [[1, 0.76], [2, 0.87], [4, 1.03], [6, 1.16], [8, 1.28], [10, 1.38], [12, 1.49], [14, 1.64], [16, 1.73], [18, 1.76], [60, 1.75], [90, 1.69]];
  const years = Math.max(1, Math.min(90, Number(age) || 25));
  for (let i = 0; i < table.length - 1; i++) {
    const [a, ha] = table[i], [b, hb] = table[i + 1];
    if (years <= b) return Math.round((ha + (hb - ha) * (years - a) / (b - a)) * 100) / 100;
  }
  return table[table.length - 1][1];
}
