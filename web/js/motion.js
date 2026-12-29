// v312: a moving shot of the clay set, between captured frames (each keeps where every thing, figure and camera was) or from one frame with a
// camera move. This file only works out where everything is at each moment; stage.film draws it. The clay and depth videos are the guide of a
// video model (H3 ControlNet-Union now; PixRenderer and others take the same kind of video).
import {JOINTS, clampJoint, poseRotations} from './figure.js';

export const FPS = 24;
export const LENGTHS = [107, 124, 158, 192, 243, 294, 362];  // H3 makes blocks of 17 frames (+5), 107 at least and 362 in one go
export const CAMERA_MOVES = ['still', 'in', 'out', 'left', 'right', 'orbit_left', 'orbit_right', 'up', 'pan_left', 'pan_right'];
const DEG = Math.PI / 180;

const mix = (a, b, t) => a + (b - a) * t;
const mix3 = (a, b, t) => a.map((value, axis) => mix(value, b[axis], t));
const smooth = (t) => t * t * (3 - 2 * t);
const minus = (a, b) => a.map((value, axis) => value - b[axis]);
const length = (v) => Math.hypot(...v);
const turnTo = (a, b) => ((b - a + 540) % 360 + 360) % 360 - 180;  // the short way round, in degrees
const mixAngle = (a, b, t) => a + turnTo(a, b) * t;

// The start and the end of a whole move are gentle; what is between captured moments goes on without stopping at each one
function eased(t, first, last) {
  if (first && last) return smooth(t);
  if (first) return t * t * (2 - t);
  if (last) return 1 - (1 - t) * (1 - t) * (1 + t);
  return t;
}

const polar = ([x, y, z]) => ({r: Math.max(1e-6, Math.hypot(x, y, z)), around: Math.atan2(x, z) / DEG, above: Math.asin(Math.max(-1, Math.min(1, y / Math.max(1e-6, Math.hypot(x, y, z))))) / DEG});
const fromPolar = ({r, around, above}) => [r * Math.cos(above * DEG) * Math.sin(around * DEG), r * Math.sin(above * DEG), r * Math.cos(above * DEG) * Math.cos(around * DEG)];
const mixPolar = (a, b, t) => ({r: mix(a.r, b.r, t), around: mixAngle(a.around, b.around, t), above: mix(a.above, b.above, t)});

// Between two cameras: it goes round what it looks at (never through it), and turns on the spot when it stays where it is
export function cameraBetween(a, b, t) {
  const rest = {lens: mix(a.lens, b.lens, t), roll: mix(a.roll || 0, b.roll || 0, t)};
  if (length(minus(a.position, b.position)) < 0.02) {
    const look = fromPolar(mixPolar(polar(minus(a.target, a.position)), polar(minus(b.target, b.position)), t));
    return {...a, ...rest, position: [...a.position], target: a.position.map((value, axis) => value + look[axis])};
  }
  const target = mix3(a.target, b.target, t);
  const away = fromPolar(mixPolar(polar(minus(a.position, a.target)), polar(minus(b.position, b.target)), t));
  return {...a, ...rest, target, position: target.map((value, axis) => value + away[axis])};
}

// Where a camera ends after a move. amount: 1 as usual, less or more of it
export function movedCamera(camera, move, amount = 1) {
  const away = polar(minus(camera.position, camera.target));
  const seen = fromPolar(away);
  const place = (change) => ({...camera, position: camera.target.map((value, axis) => value + fromPolar({...away, ...change})[axis])});
  const side = [Math.cos(away.around * DEG), 0, -Math.sin(away.around * DEG)];  // to the camera's right
  const slide = (share) => ({...camera, position: camera.position.map((v, axis) => v + side[axis] * away.r * share), target: camera.target.map((v, axis) => v + side[axis] * away.r * share)});
  const pan = (degrees) => {
    const look = polar(seen.map((value) => -value));
    return {...camera, target: camera.position.map((value, axis) => value + fromPolar({...look, around: look.around + degrees})[axis])};
  };
  switch (move) {
    case 'in': return place({r: away.r * Math.max(0.25, 1 - 0.4 * amount)});
    case 'out': return place({r: away.r * (1 + 0.5 * amount)});
    case 'left': return slide(-0.3 * amount);
    case 'right': return slide(0.3 * amount);
    case 'orbit_left': return place({around: away.around - 45 * amount});
    case 'orbit_right': return place({around: away.around + 45 * amount});
    case 'up': return place({above: Math.min(80, away.above + 25 * amount)});
    case 'pan_left': return pan(25 * amount);
    case 'pan_right': return pan(-25 * amount);
    default: return {...camera};
  }
}

// A step of walking or running: the angles of the joints at a moment of the stride (0..1; the right leg goes forward first)
export function gait(stride, run = false) {
  const p = stride * 2 * Math.PI;
  const leg = (q) => {
    const hip = run ? -10 - 42 * Math.sin(q) : -23 * Math.sin(q);
    const knee = run ? 15 + 75 * Math.max(0, Math.cos(q)) : 6 + 42 * Math.max(0, Math.cos(q));
    return {hip: [hip, 0, 0], knee: [knee, 0, 0], ankle: [Math.max(-15, Math.min(15, -(hip + knee) * 0.25)), 0, 0]};
  };
  const right = leg(p), left = leg(p + Math.PI);
  const swing = (run ? 42 : 20) * Math.sin(p);
  const elbow = run ? -88 : -20;
  return {spine: [run ? 10 : 2, 0, 0], r_hip: right.hip, r_knee: right.knee, r_ankle: right.ankle, l_hip: left.hip, l_knee: left.knee, l_ankle: left.ankle,
    r_shoulder: [swing, 0, -7], l_shoulder: [-swing, 0, 7], r_elbow: [elbow, 0, 0], l_elbow: [elbow, 0, 0]};
}

const STAYS = ['swim', 'lying', 'fall'];  // these do not get up to walk

// How far along its way someone who walks is, and how much they are walking: 0 where they start from their pose and where they end in it, and
// all the way when they come walking (from) or go on walking (on) past a moment in the middle
// ramp: the share of the way given to starting and to stopping, close to a second: what it takes to turn round and sit down
const rampOf = (seconds) => Math.max(0.15, Math.min(0.4, 0.9 / seconds));
function pace(t, from, on, RAMP) {
  const slow = (from ? 0 : RAMP / 2) + (on ? 0 : RAMP / 2);
  let went = t - (from ? 0 : RAMP / 2);
  if (!from && t < RAMP) went = t * t / (2 * RAMP);
  if (!on && t > 1 - RAMP) went = 1 - slow - (1 - t) ** 2 / (2 * RAMP);
  return {way: Math.max(0, Math.min(1, went / (1 - slow))), walking: smooth(Math.min(1, from ? 1 : t / RAMP, on ? 1 : (1 - t) / RAMP))};
}

// Someone who sits gets up in front of the seat and comes back to its front to sit down: nobody walks through a sofa
const inFront = (item) => {
  if (item.pose !== 'sit') return item.position;
  const turn = item.rotation[1] * DEG, step = 0.3 * (item.height || 1.75);
  return [item.position[0] + Math.sin(turn) * step, item.position[1], item.position[2] + Math.cos(turn) * step];
};

const travels = (a, b) => Math.hypot(b.position[0] - a.position[0], b.position[2] - a.position[2]);
const walksThere = (a, b) => Boolean(a && b) && a.type === 'figure' && b.type === 'figure' && travels(a, b) > 0.4 && !(STAYS.includes(a.pose) && STAYS.includes(b.pose)) && !a.animation;
const heading = (a, b) => Math.atan2(b.position[0] - a.position[0], b.position[2] - a.position[2]) / DEG;

// before, after: the same figure in the moment before a and the one after b, when there are; walked: the metres it has walked already
export function figureBetween(a, b, t, seconds, walk = true, {before = null, after = null, walked = 0} = {}) {
  const soft = eased(t, !before, !after);  // poses one after another without stopping at each
  const from = poseRotations(a.pose, a.joints || {}), to = poseRotations(b.pose, b.joints || {});
  const joints = Object.fromEntries(JOINTS.map((joint) => [joint, mix3(from[joint], to[joint], soft)]));
  const distance = travels(a, b);
  const height = a.height || 1.75;
  let position, rotation, lift = mix(a.lift || 0, b.lift || 0, soft);
  if (walk && walksThere(a, b)) {
    const came = walksThere(before, a), goes = walksThere(b, after);
    const RAMP = rampOf(seconds);
    const {way, walking} = pace(t, came, goes, RAMP);
    const run = distance / seconds > 2.4 || a.pose === 'run' || b.pose === 'run';
    const step = gait((walked + distance * way) / ((run ? 2.4 : 1.4) * height / 1.75), run);
    for (const joint of JOINTS) joints[joint] = clampJoint(joint, mix3(joints[joint], step[joint] || (joint === 'root' ? [0, 0, 0] : joints[joint].map((value) => value * 0.3)), walking));
    position = mix3(came ? a.position : inFront(a), goes ? b.position : inFront(b), way);
    if (!came && a.pose === 'sit' && t < RAMP) position = mix3(a.position, position, smooth(t / RAMP));
    if (!goes && b.pose === 'sit' && t > 1 - RAMP) position = mix3(position, b.position, smooth((t - 1 + RAMP) / RAMP));
    let ahead = heading(a, b);  // turning little by little where the way bends
    if (came && t < 0.2) ahead = mixAngle(ahead + turnTo(ahead, heading(before, a)) / 2, ahead, smooth(t / 0.2));
    if (goes && t > 0.8) ahead = mixAngle(ahead, ahead + turnTo(ahead, heading(b, after)) / 2, smooth((t - 0.8) / 0.2));
    const turned = mixAngle(a.rotation[1], b.rotation[1], smooth(t));
    rotation = [mix(a.rotation[0], b.rotation[0], t), mixAngle(turned, ahead, walking), mix(a.rotation[2], b.rotation[2], t)];
    // on the floor while walking: up or down (from a seat, onto one) only at the ends
    lift = (a.lift || 0) * (came ? 0 : 1 - smooth(Math.min(1, t / RAMP))) + (b.lift || 0) * (goes ? 0 : smooth(Math.max(0, (t - 1 + RAMP) / RAMP)));
  } else {
    position = mix3(a.position, b.position, soft);
    rotation = a.rotation.map((value, axis) => mixAngle(value, b.rotation[axis], soft));
  }
  return {...(t < 1 ? a : b), pose: t < 0.5 ? a.pose : b.pose, joints, position, rotation, lift,
    ...(a.animation && a.animation === b.animation ? {moment: mix(Number(a.moment) || 0, Number(b.moment) || 0, t)} : {})};
}

// v314: a figure that moves like the person of a video (motionclip.py). The clip at a moment, in seconds: joints, turn, way and lift
function clipFrame(clip, seconds) {
  const at = Math.max(0, Math.min(clip.count - 1, seconds * clip.fps)), index = Math.min(clip.count - 2, Math.floor(at)), t = at - index;
  if (clip.count < 2) return {joints: Object.fromEntries(JOINTS.map((joint) => [joint, clip.joints[joint]?.[0] || [0, 0, 0]])), turn: 0, way: [0, 0], lift: 0};
  const pair = (track) => mix(track[index], track[index + 1], t);
  return {joints: Object.fromEntries(JOINTS.map((joint) => [joint, clip.joints[joint] ? mix3(clip.joints[joint][index], clip.joints[joint][index + 1], t) : [0, 0, 0]])),
    turn: pair(clip.turn), way: mix3(clip.way[index], clip.way[index + 1], t), lift: pair(clip.lift)};
}
const spin = ([x, z], degrees) => [x * Math.cos(degrees * DEG) + z * Math.sin(degrees * DEG), -x * Math.sin(degrees * DEG) + z * Math.cos(degrees * DEG)];

// How the figure is `seconds` after it began to move: its joints, how much it has turned, how far it has gone (from where it was, facing +Z)
export function clipMoment(clip, item, seconds) {
  const from = Math.min(item.moves_from || 0, item.moves_length || 0), to = Math.max(from + 0.05, item.moves_to || item.moves_length || 0);
  const span = to - from, gone = Math.max(0, seconds) * (item.moves_speed || 1);
  const first = clipFrame(clip, from), end = clipFrame(clip, to);
  const local = (frame) => ({...frame, turn: frame.turn - first.turn, way: spin([frame.way[0] - first.way[0], frame.way[1] - first.way[1]], -first.turn)});
  const rounds = item.moves_loop ? Math.floor(gone / span) : 0;
  const now = item.moves_loop ? gone - rounds * span : Math.min(gone, span);
  const here = local(clipFrame(clip, from + now)), whole = local(end);
  if (item.moves_loop) {  // the end of a round goes into the beginning of the next without a jerk
    const seam = Math.min(0.25, span / 4), into = Math.max(0, (now - span + seam) / seam);
    if (into > 0) for (const joint of JOINTS) here.joints[joint] = here.joints[joint].map((value, axis) => mixAngle(value, first.joints[joint][axis], smooth(into)));
  }
  let turn = 0, way = [0, 0];
  for (let round = 0; round < rounds; round++) { const step = spin(whole.way, turn); way = [way[0] + step[0], way[1] + step[1]]; turn += whole.turn; }
  const step = spin(here.way, turn);
  const size = clip.height > 0.5 ? (item.height || 1.75) / clip.height : 1;  // a child takes shorter steps than the actor
  return {joints: Object.fromEntries(JOINTS.map((joint) => [joint, clampJoint(joint, here.joints[joint])])), turn: turn + here.turn,
    way: item.moves_travel === false ? [0, 0] : [(way[0] + step[0]) * size, (way[1] + step[1]) * size], lift: here.lift * size};
}

// v315: a face's movement at a second of it: GNM's expressions and how the head turns. After its end the face goes back to rest
export function faceMoment(clip, seconds, strength = 1) {
  const at = Math.max(0, Math.min(clip.count - 1, seconds * clip.fps)), index = Math.min(clip.count - 2, Math.floor(at)), t = at - index;
  const rest = 1 - smooth(Math.min(1, Math.max(0, seconds - (clip.count - 1) / clip.fps) / 0.6));
  const shape = {};
  clip.names.forEach((name, k) => {
    const value = mix(clip.weights[index][k], clip.weights[index + 1][k], t) * rest * strength;
    if (value >= 0.01) shape[name] = Math.round(Math.min(name.startsWith('eyes_closed') ? 1 : 1.3, value) * 1000) / 1000;
  });
  return {shape, head: mix3(clip.head[index], clip.head[index + 1], t).map((value) => value * rest)};
}

function withFace(item, clip, seconds) {
  let second = (item.face_moves_from || 0) + seconds;
  if (item.face_moves_body && item.moves) {  // read from the same video: at the same moment of it as the body
    const from = item.moves_from || 0, span = Math.max(0.05, (item.moves_to || item.moves_length || 0) - from), gone = seconds * (item.moves_speed || 1);
    second = from + (item.moves_loop ? gone % span : Math.min(gone, span));
  }
  const now = faceMoment(clip, second, item.face_moves_strength ?? 1);
  const made = {...item, face_shape: {eyes_closed_l: 0, ...now.shape}};
  if (item.face_moves_head === false || (item.face_moves_body && item.moves)) return made;  // the body's own reading has the head already
  const joints = poseRotations(item.pose, item.joints || {});
  const add = (joint, share) => clampJoint(joint, joints[joint].map((value, axis) => value + now.head[axis] * share));
  return {...made, joints: {...(item.joints || {}), neck: add('neck', 0.4), head: add('head', 0.6)}};
}

// In a shot: from where it is in the first frame. When it was put elsewhere in the last one, its way is bent little by little to end there
function clipFigure(clip, item, last, seconds, total) {
  const place = (moment) => { const [x, z] = spin(moment.way, item.rotation[1]); return [item.position[0] + x, item.position[1], item.position[2] + z]; };
  const now = clipMoment(clip, item, seconds);
  let position = place(now);
  if (last && length(minus(last.position, item.position)) > 0.05) {
    const gap = minus(last.position, place(clipMoment(clip, item, total)));
    position = position.map((value, axis) => value + gap[axis] * Math.min(1, seconds / Math.max(0.01, total)));
  }
  return {...item, pose: 'stand', joints: now.joints, position, rotation: [item.rotation[0], item.rotation[1] + now.turn, item.rotation[2]], lift: now.lift};
}

function thingBetween(a, b, t) {
  const s = smooth(t);
  return {...(t < 1 ? a : b), position: mix3(a.position, b.position, s), rotation: a.rotation.map((value, axis) => mixAngle(value, b.rotation[axis], s)),
    ...(a.scale && b.scale ? {scale: mix3(a.scale, b.scale, s)} : {})};
}

const still = (a, b) => ['position', 'rotation', 'scale', 'pose', 'joints', 'lift', 'moment'].every((key) => JSON.stringify(a[key] ?? null) === JSON.stringify(b[key] ?? null));

// keys: [{objects, camera}], two at least. count: the frames of the video. at(frame): the objects and the camera of that frame.
// clips: the motions of the figures that have one, by file. slow: 2 films it at half its speed (H3 draws quick limbs better so)
export function shotPath(keys, count, {walk = true, clips = new Map(), slow = 1} = {}) {
  const spans = keys.length - 1;
  const items = keys.map((key) => new Map(key.objects.map((item) => [item.id, item])));
  // each part takes as long as its way: the longest walk in it, or how far the camera goes (none less than half its even share)
  const ways = Array.from({length: spans}, (_, index) => Math.max(...keys[index].objects.map((item) => {
    const other = items[index + 1].get(item.id);
    return walk && walksThere(item, other) ? travels(item, other) : 0;
  }), 0) || length(minus(keys[index].camera.position, keys[index + 1].camera.position)) * 0.5);
  const all = ways.reduce((sum, way) => sum + way, 0);
  const shares = ways.map((way) => (all > 0 ? 0.5 / spans + 0.5 * way / all : 1 / spans));
  const starts = shares.map((_, index) => shares.slice(0, index).reduce((sum, share) => sum + share, 0));
  const total = (count - 1) / FPS / slow;
  const cameraMoves = keys.some((key) => !same(key.camera, keys[0].camera));
  return {count, cameraMoves, at(frame) {
    const now = Math.min(1, Math.max(0, frame / Math.max(1, count - 1)));
    let index = spans - 1;
    while (index > 0 && now < starts[index]) index--;
    const t = now >= 1 ? 1 : Math.min(1, (now - starts[index]) / shares[index]);
    const a = keys[index], b = keys[index + 1];
    // what is only in one of the two moments is there during the part that starts with it
    const moving = (item) => {
      const clip = item.type === 'figure' && item.moves && clips.get(item.moves);
      const began = clip && items[0].get(item.id);
      return began ? clipFigure(clip, {...began, ...Object.fromEntries(Object.entries(item).filter(([key]) => !['position', 'rotation'].includes(key)))}, items[spans].get(item.id), now * total, total) : null;
    };
    const objects = (t >= 1 ? b.objects : a.objects).map((item) => {
      const moved = moving(item);
      if (moved) return moved;
      if (t >= 1) return item;
      const other = items[index + 1].get(item.id);
      if (!other || other.type !== item.type || still(item, other)) return item;
      if (item.type !== 'figure') return thingBetween(item, other, t);
      let walked = 0;
      for (let past = 0; past < index; past++) {
        const one = items[past].get(item.id), two = items[past + 1].get(item.id);
        if (walksThere(one, two)) walked += travels(one, two);
      }
      return figureBetween(item, other, t, shares[index] * total, walk, {before: items[index - 1]?.get(item.id), after: items[index + 2]?.get(item.id), walked});
    });
    const camera = cameraBetween(a.camera, b.camera, eased(t, index === 0, index === spans - 1));
    const faced = objects.map((item) => (item.type === 'figure' && item.face_moves && clips.get(item.face_moves) ? withFace(item, clips.get(item.face_moves), now * total) : item));
    // the photo behind a camera is seen from one place only: with the camera moving it cannot stay
    return {objects: faced, camera: cameraMoves ? {...camera, plate_background: false} : camera};
  }};
}

const same = (a, b) => length(minus(a.position, b.position)) < 0.01 && length(minus(a.target, b.target)) < 0.01 && Math.abs(a.lens - b.lens) < 0.1;

// The camera's move in words, for the video model
export function moveWords(a, b) {
  if (same(a, b)) return 'The camera is locked off, perfectly still.';
  const before = polar(minus(a.position, a.target)), after = polar(minus(b.position, b.target));
  const words = [];
  if (length(minus(a.position, b.position)) < 0.02) words.push(`pans ${turnTo(before.around, after.around) > 0 ? 'left' : 'right'} on the spot`);
  else {
    const round = turnTo(before.around, after.around);
    if (Math.abs(round) > 12) words.push(`moves round the subject in a smooth arc to the ${round > 0 ? 'right' : 'left'}`);
    if (after.r < before.r * 0.88) words.push('pushes in slowly');
    else if (after.r > before.r * 1.12) words.push('pulls back slowly');
    if (b.position[1] - a.position[1] > 0.4) words.push('rises');
    else if (a.position[1] - b.position[1] > 0.4) words.push('comes down');
    if (!words.length) words.push('glides smoothly alongside');
  }
  if (b.lens > a.lens * 1.15) words.push('zooms in');
  else if (b.lens < a.lens / 1.15) words.push('zooms out');
  return `The camera ${words.join(', ')}.`;
}
