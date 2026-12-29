// v315: the face of a video on a figure. MediaPipe's Face Landmarker (Google, Apache 2.0) reads it here in the page, picture by picture: 52
// movements of the face and how the head is turned. They become GNM's expressions (OpenXR's names). The video never leaves the computer.
// The release in vendor/mediapipe is 0.10.21 on purpose: the later ones (1.x) send usage figures to Google.
import * as THREE from 'three';

export const FACE_FPS = 24;
const sides = (from, to) => ({[`${from}Left`]: [[`${to}_l`, 1]], [`${from}Right`]: [[`${to}_r`, 1]]});
const MAP = {
  ...sides('browDown', 'brow_lowerer'), browInnerUp: [['inner_brow_raiser_l', 1], ['inner_brow_raiser_r', 1]], ...sides('browOuterUp', 'outer_brow_raiser'),
  cheekPuff: [['cheek_puff_l', 1], ['cheek_puff_r', 1]], ...sides('cheekSquint', 'cheek_raiser'), ...sides('eyeBlink', 'eyes_closed'),
  ...sides('eyeLookDown', 'eyes_look_down'), ...sides('eyeLookUp', 'eyes_look_up'), eyeLookInLeft: [['eyes_look_right_l', 1]], eyeLookOutLeft: [['eyes_look_left_l', 1]],
  eyeLookInRight: [['eyes_look_left_r', 1]], eyeLookOutRight: [['eyes_look_right_r', 1]], ...sides('eyeSquint', 'lid_tightener'), ...sides('eyeWide', 'upper_lid_raiser'),
  jawForward: [['jaw_thrust', 1]], jawLeft: [['jaw_sideways_left', 1]], jawRight: [['jaw_sideways_right', 1]], jawOpen: [['jaw_drop', 1]], mouthClose: [['lips_toward', 1]],
  ...sides('mouthDimple', 'dimpler'), ...sides('mouthFrown', 'lip_corner_depressor'), mouthFunnel: ['lb', 'lt', 'rb', 'rt'].map((part) => [`lip_funneler_${part}`, 1]),
  mouthLeft: [['mouth_left', 1]], mouthRight: [['mouth_right', 1]], ...sides('mouthLowerDown', 'lower_lip_depressor'), ...sides('mouthPress', 'lip_pressor'),
  mouthPucker: [['lip_pucker_l', 1], ['lip_pucker_r', 1]], mouthRollLower: [['lip_suck_lb', 1], ['lip_suck_rb', 1]], mouthRollUpper: [['lip_suck_lt', 1], ['lip_suck_rt', 1]],
  mouthShrugLower: [['chin_raiser_b', 1]], mouthShrugUpper: [['chin_raiser_t', 1]],
  // the reader hardly ever gives the cheeks: a smile lifts them
  mouthSmileLeft: [['lip_corner_puller_l', 1], ['cheek_raiser_l', 0.4]], mouthSmileRight: [['lip_corner_puller_r', 1], ['cheek_raiser_r', 0.4]],
  ...sides('mouthStretch', 'lip_stretcher'), ...sides('mouthUpperUp', 'upper_lip_raiser'), ...sides('noseSneer', 'nose_wrinkler'),
};
export const FACE_NAMES = [...new Set(Object.values(MAP).flat().map(([name]) => name))].sort();
// what a face at rest already reads as a little of (each person's lids and brows): the least of the clip is taken as rest
const RESTING = /^(browDown|eyeSquint|eyeBlink|eyeWide|eyeLook|browInnerUp|browOuterUp|mouthPress|mouthRoll|mouthShrug|mouthPucker|mouthClose|mouthStretch|mouthLowerDown|mouthUpperUp|noseSneer)/;

const GOOGLE = 'https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task';
let reader = null;
function loadReader(modelUrl) {
  if (!reader) reader = (async () => {
    const base = new URL('../vendor/mediapipe/', import.meta.url).href;
    let answer = await fetch(modelUrl), model = null;
    if (!answer.ok) {  // v317: the server could not download it: the browser asks Google for it (only the reader; the video stays here)
      const detail = (await answer.json().catch(() => ({}))).detail || `HTTP ${answer.status}`;
      answer = await fetch(GOOGLE).catch(() => null);
      model = answer?.ok ? new Uint8Array(await answer.arrayBuffer()) : null;
      if (!model || model.length < 1e6) throw new Error(detail);
    } else model = new Uint8Array(await answer.arrayBuffer());
    const {FaceLandmarker} = await import(`${base}vision_bundle.js`);
    const make = (delegate) => FaceLandmarker.createFromOptions({wasmLoaderPath: `${base}vision_wasm_internal.js`, wasmBinaryPath: `${base}vision_wasm_internal.wasm`},
      {baseOptions: {modelAssetBuffer: model.slice(), delegate}, runningMode: 'IMAGE', numFaces: 4, outputFaceBlendshapes: true, outputFacialTransformationMatrixes: true});
    return make('GPU').catch(() => make('CPU'));
  })().catch((error) => { reader = null; throw error; });
  return reader;
}

const seek = (video, second) => new Promise((resolve, reject) => {
  const late = setTimeout(() => done(new Error('The video could not be read.')), 15000);
  const done = (error) => { clearTimeout(late); video.removeEventListener('seeked', arrived); error ? reject(error) : resolve(); };
  const arrived = () => done();
  video.addEventListener('seeked', arrived);
  video.currentTime = second;
});

// The faces inside a part of the picture (x, y, side: in pixels of the video), enlarged when they are small
function facesIn(landmarker, canvas, video, x, y, w, h) {
  const scale = Math.min(3, 640 / Math.max(w, h));
  canvas.width = Math.max(64, Math.round(w * scale));
  canvas.height = Math.max(64, Math.round(h * scale));
  const pen = canvas.getContext('2d', {willReadFrequently: true});
  pen.fillStyle = '#777';
  pen.fillRect(0, 0, canvas.width, canvas.height);
  pen.drawImage(video, -x * scale, -y * scale, video.videoWidth * scale, video.videoHeight * scale);
  const found = landmarker.detect(canvas);
  return (found.faceLandmarks || []).map((marks, index) => {
    const xs = marks.map((mark) => x + mark.x * canvas.width / scale), ys = marks.map((mark) => y + mark.y * canvas.height / scale);
    const [left, right, top, bottom] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)];
    return {x: (left + right) / 2, y: (top + bottom) / 2, size: Math.max(right - left, bottom - top),
      shapes: Object.fromEntries((found.faceBlendshapes?.[index]?.categories || []).map((one) => [one.categoryName, one.score])), matrix: found.facialTransformationMatrixes?.[index]?.data || null};
  });
}

// Anywhere in the picture: whole first, then in pieces (a face far from the camera is too small for the reader in the whole one)
function searchFaces(landmarker, canvas, video) {
  const w = video.videoWidth, h = video.videoHeight, least = Math.min(w, h);
  let faces = facesIn(landmarker, canvas, video, 0, 0, w, h);
  for (const share of [0.55, 0.3]) {
    if (faces.length) break;
    const side = least * share, across = Math.ceil((w - side) / (side * 0.6)) + 1, down = Math.ceil((h - side) / (side * 0.6)) + 1;
    for (let row = 0; row < down; row++) for (let column = 0; column < across; column++) {
      for (const face of facesIn(landmarker, canvas, video, across > 1 ? (w - side) * column / (across - 1) : 0, down > 1 ? (h - side) * row / (down - 1) : 0, side, side)) {
        if (!faces.some((other) => Math.hypot(other.x - face.x, other.y - face.y) < Math.max(other.size, face.size) * 0.6)) faces.push(face);
      }
    }
  }
  return faces;
}

// video: a loaded <video>. who: 0 the largest face, 1.. from the left at the beginning. → the clip for the server
export async function readFace(video, {modelUrl, start = 0, seconds = 5, who = 0, mirror = false, calm = 1, stopped = () => false, onProgress = () => {}}) {
  onProgress(0, 0);
  const landmarker = await loadReader(modelUrl);
  const canvas = document.createElement('canvas');
  const length = Math.min(seconds, Math.max(0.2, (Number.isFinite(video.duration) ? video.duration : start + seconds) - start));
  const count = Math.max(2, Math.floor(length * FACE_FPS));
  const readings = [], crops = [], small = document.createElement('canvas');
  small.width = small.height = 256;
  let last = null, missing = 0;
  video.pause();
  for (let index = 0; index < count; index++) {
    if (stopped()) return null;
    await seek(video, start + (index + 0.5) / FACE_FPS);
    let faces = [];
    if (last) {
      const side = last.size * 2.4;
      faces = facesIn(landmarker, canvas, video, last.x - side / 2, last.y - side / 2, side, side).filter((face) => Math.hypot(face.x - last.x, face.y - last.y) < last.size * (0.8 + missing * 0.1));
    }
    if (!faces.length && (!last || missing % 6 === 2)) faces = searchFaces(landmarker, canvas, video);
    let face = null;
    if (faces.length) {
      if (last) face = faces.reduce((a, b) => (Math.hypot(a.x - last.x, a.y - last.y) <= Math.hypot(b.x - last.x, b.y - last.y) ? a : b));
      else if (who > 0) face = [...faces].sort((a, b) => a.x - b.x)[Math.min(who, faces.length) - 1];
      else face = faces.reduce((a, b) => (a.size >= b.size ? a : b));
      last = face;
      missing = 0;
    } else missing++;
    readings.push(face);
    if (face) {  // v320: the actor's face alone, for the real photo to act like it (LivePortrait's own framing)
      const side = face.size * 2.1, pen = small.getContext('2d'), scale = 256 / side;
      pen.setTransform(1, 0, 0, 1, 0, 0);
      pen.fillStyle = '#777';
      pen.fillRect(0, 0, 256, 256);
      if (mirror) pen.setTransform(-1, 0, 0, 1, 256, 0);
      pen.drawImage(video, -(face.x - side / 2) * scale, -(face.y - side * 0.58) * scale, video.videoWidth * scale, video.videoHeight * scale);
      crops.push(small.toDataURL('image/jpeg', 0.9).split(',')[1]);
    } else crops.push(null);
    onProgress(index + 1, count);
    if (!last && index >= 2 * FACE_FPS) break;  // two seconds without anyone
    if (index % 4 === 0) await new Promise((resolve) => setTimeout(resolve));
  }
  return {...faceClip(readings, {mirror, calm, looked: count}), crops};
}

const swapped = (name) => (/Left$/.test(name) ? name.replace(/Left$/, 'Right') : /Right$/.test(name) ? name.replace(/Right$/, 'Left') : name);

function smoothed(values, sigma) {
  if (sigma < 0.2) return values;
  const reach = Math.ceil(sigma * 3), n = values.length;
  return values.map((_, at) => {
    let sum = 0, total = 0;
    for (let d = -reach; d <= reach; d++) {
      const i = at + d;
      if (i < 0 || i >= n) continue;
      const w = Math.exp(-d * d / (2 * sigma * sigma));
      sum += values[i] * w; total += w;
    }
    return sum / total;
  });
}

// where nothing was read, from the one before to the one after
function filled(values) {
  const known = values.map((value, index) => (value === null ? -1 : index)).filter((index) => index >= 0);
  let next = 0;
  return values.map((value, index) => {
    if (value !== null) return value;
    while (next < known.length && known[next] < index) next++;
    const a = known[next - 1], b = known[next];
    if (a === undefined) return values[b];
    if (b === undefined) return values[a];
    return values[a] + (values[b] - values[a]) * (index - a) / (b - a);
  });
}

export function faceClip(readings, {mirror = false, calm = 1, looked = readings.length} = {}) {
  const seen = readings.filter(Boolean);
  if (seen.length < 3) throw new Error('No face was seen in that part of the video.');
  const weights = Object.fromEntries(FACE_NAMES.map((name) => [name, new Array(readings.length).fill(0)]));
  for (const [source, targets] of Object.entries(MAP)) {
    const from = mirror ? swapped(source) : source;
    let track = filled(readings.map((face) => (face ? face.shapes[from] || 0 : null)));
    if (RESTING.test(source)) {
      const sorted = seen.map((face) => face.shapes[from] || 0).sort((a, b) => a - b), rest = Math.min(0.45, sorted[Math.floor(sorted.length * 0.1)]);
      track = track.map((value) => Math.max(0, (value - rest) / (1 - rest)));
    }
    track = smoothed(track, /Blink/.test(source) ? 0.4 * calm : 0.8 * calm);  // a blink lasts three pictures: it must not melt away
    for (const [name, share] of targets) track.forEach((value, index) => { weights[name][index] += value * share; });
  }
  // the head, from how it is most of the time (the camera may be at one side)
  const turns = readings.map((face) => (face?.matrix ? new THREE.Quaternion().setFromRotationMatrix(new THREE.Matrix4().extractRotation(new THREE.Matrix4().fromArray(face.matrix))) : null));
  const first = turns.find(Boolean);
  let head = readings.map(() => [0, 0, 0]);
  if (first) {
    const mean = turns.reduce((sum, turn) => { if (turn) { const sign = turn.dot(first) < 0 ? -1 : 1; ['x', 'y', 'z', 'w'].forEach((key) => { sum[key] += turn[key] * sign; }); } return sum; }, {x: 0, y: 0, z: 0, w: 0});
    const rest = new THREE.Quaternion(mean.x, mean.y, mean.z, mean.w).normalize().invert();
    const angles = turns.map((turn) => { if (!turn) return null; const e = new THREE.Euler().setFromQuaternion(rest.clone().multiply(turn), 'XYZ'); return [e.x, e.y, e.z].map((value) => value * 180 / Math.PI); });
    const axes = [0, 1, 2].map((axis) => smoothed(filled(angles.map((angle) => (angle ? angle[axis] * (mirror && axis > 0 ? -1 : 1) : null))), 1.5 * calm));
    head = readings.map((_, index) => axes.map((axis) => Math.round(axis[index] * 10) / 10));
  }
  return {fps: FACE_FPS, count: readings.length, names: FACE_NAMES, weights: readings.map((_, index) => FACE_NAMES.map((name) => Math.round(Math.min(1.2, weights[name][index]) * 100) / 100)), head, found: seen.length, looked};
}
