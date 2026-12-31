// Previs 3D editor: the document, its panels and everything the user does with it. The stage draws it; the server keeps it.
import {OUTFIT, OUTFIT_COLORS, typicalHeight} from './character.js';
import * as THREE from 'three';
import {ASPECTS, Stage} from './stage.js';
import {BODIES, BODY_HEIGHTS, BODY_LABELS, JOINT_LABELS, JOINTS, POSE_LABELS, POSES, poseRotations} from './figure.js';
import {api, showrunner} from './api.js';
import {Studio, zipFiles} from './studio.js';
import {readFace} from './face.js';
import {clipMoment, faceMoment, CAMERA_MOVES, FPS, LENGTHS, moveWords, movedCamera, shotPath} from './motion.js';
import {ASPECTS as LOOK_ASPECTS, rolePhrases, roleLines, sharedAspects, textureLooks} from './roles.js';
import {SHAPES, STYLES, faceFor, shapeFor, styleFor} from './furniture.js';
import {LANGUAGE, setLanguage, t, tServer} from './i18n.js';

export const VERSION = '337';  // the same number as plugin_info.json and the zip's name

const $ = (selector) => document.querySelector(selector);
const clone = (value) => JSON.parse(JSON.stringify(value));
const uid = (prefix) => `${prefix}_${Math.random().toString(36).slice(2, 8)}`;
const round = (value, digits = 3) => Math.round(value * 10 ** digits) / 10 ** digits;

function h(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props || {})) {
    if (value === undefined || value === null || value === false) continue;
    if (key === 'class') node.className = value;
    else if (key === 'style') node.setAttribute('style', value);
    else if (key.startsWith('on')) node.addEventListener(key.slice(2).toLowerCase(), value);
    else if (key === 'html') node.innerHTML = value;
    else if (value === true) node.setAttribute(key, '');
    else node.setAttribute(key, value);
  }
  for (const child of children.flat()) if (child !== null && child !== undefined && child !== false) node.append(child instanceof Node ? child : String(child));
  return node;
}

const ICONS = {
  box: '<svg viewBox="0 0 24 24"><path d="M4 8l8-4 8 4v8l-8 4-8-4z"/><path d="M4 8l8 4 8-4M12 12v8"/></svg>',
  wall: '<svg viewBox="0 0 24 24"><path d="M3 6h18v12H3zM3 12h18M9 6v6M15 12v6"/></svg>',
  plane: '<svg viewBox="0 0 24 24"><path d="M2 16l6-6h14l-6 6z"/></svg>',
  cylinder: '<svg viewBox="0 0 24 24"><ellipse cx="12" cy="6" rx="6" ry="2.5"/><path d="M6 6v12c0 1.4 2.7 2.5 6 2.5s6-1.1 6-2.5V6"/></svg>',
  sphere: '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="8"/><ellipse cx="12" cy="12" rx="8" ry="3"/></svg>',
  cone: '<svg viewBox="0 0 24 24"><path d="M12 3l7 16H5z"/><ellipse cx="12" cy="19" rx="7" ry="2"/></svg>',
  stairs: '<svg viewBox="0 0 24 24"><path d="M3 20h5v-5h5v-5h5V5h3"/></svg>',
  figure: '<svg viewBox="0 0 24 24"><circle cx="12" cy="4.5" r="2"/><path d="M12 7v7M8 10l4-2 4 2M9 21l3-7 3 7"/></svg>',
  camera: '<svg viewBox="0 0 24 24"><rect x="3" y="7" width="13" height="10" rx="1.5"/><path d="M16 11l5-3v8l-5-3"/></svg>',
  asset: '<svg viewBox="0 0 24 24"><path d="M5 17l3-7h8l3 7z"/><circle cx="8" cy="18" r="1.6"/><circle cx="16" cy="18" r="1.6"/><path d="M12 3v4M10 5h4"/></svg>',
};
const KIND_LABELS = {box: t('Box'), wall: t('Wall'), plane: t('Floor'), cylinder: t('Column'), sphere: t('Sphere'), cone: t('Cone'), stairs: t('Stairs'), gable: t('Gable'), slope: t('Gable'), figure: t('Figure'), asset: t('Model'), scan: t('Scan')};

const state = {
  status: null,
  scenes: [],
  scene: null,          // the document being edited
  roomReviews: {},      // room-from-photos jobs that only looked: their settings, to build once the user checked the inventory
  frames: [],
  jobs: [],
  selection: null,      // {kind: 'object' | 'camera', id}
  view: 'editor',
  mode: 'translate',
  snap: false,
  poseMode: false,
  joint: null,
  measuring: false,
  history: [],
  future: [],
  dirty: false,
  saving: null,
  sr: {available: false, productions: [], production: null},
  planSheets: (() => { try { return localStorage.getItem('previs3d:plan-sheets') === '1'; } catch { return false; } })(),  // v112
  levelFilter: 'all',   // a house: the floor being worked on (v186: the others are put away while editing), or 'all'
  hiddenRooms: new Set(),  // rooms put away while editing
  activeRoom: '',       // where new objects go
  soloRoom: '',         // "only this room": everything else is put away while editing
};

let stage;
let saveTimer = null;
let pollTimer = null;

// Messages ------------------------------------------------------------------------------------------------------------------------------------

function toast(message, kind = 'info') {
  const node = h('div', {class: `toast ${kind}`, role: kind === 'error' ? 'alert' : 'status'}, message);
  $('#toasts').append(node);
  setTimeout(() => node.remove(), kind === 'error' ? 7000 : 3500);
}

function fail(error) {
  console.error(error);
  toast(tServer(error?.message || String(error)), 'error');
}

// Loading and saving ------------------------------------------------------------------------------------------------------------------------

// v255: DeepBump's relief for the textures, when it is chosen in Models and downloaded
function reliefSource(id = state.scene?.id) {
  return id && state.status?.config?.relief === 'deepbump' && state.status?.deepbump ? (path) => api.reliefUrl(id, path) : null;
}

async function openScene(id) {
  try {
    const {scene, frames, jobs} = await api.scene(id);
    state.scene = scene;
    state.frames = frames;
    state.jobs = jobs;
    state.selection = null;
    state.soloRoom = '';
    state.history = [snapshot()];
    state.future = [];
    state.view = 'editor';
    history.replaceState(null, '', `#${id}`);
    stage.fileUrl = (src) => api.fileUrl(id, src);
    stage.reliefSource = reliefSource(id);  // v255
    stage.setView('editor');
    stage.load(scene);
    // Cameras cut by distance (older versions) get a cut fixed where that distance reaches now, so it stops moving with the camera.
    let migrated = false;
    for (const camera of scene.cameras) {
      if (camera.cut > 0 && !(camera.cut_planes || []).length) {
        Object.assign(camera, {cut_planes: [stage.planeInFront(camera.id, camera.cut)], cut: 0});
        stage.updateCamera(camera);
        migrated = true;
      }
    }
    if (migrated) commit();
    stage.select(null);
    stage.frameAll();
    $('#brief-text').value = scene.prompt || '';
    requestAnimationFrame(() => $('#brief-text').dispatchEvent(new Event('input')));
    if (scene.link?.production) await loadProduction(scene.link.production, false);
    renderAll();
    if (jobs.some((job) => job.status === 'running' || job.status === 'queued')) pollJobs();
  } catch (error) {
    fail(error);
    showSets();
  }
}

function snapshot() {
  const {title, prompt, aspect, objects, cameras, active_camera, lighting, link} = state.scene;
  return JSON.stringify({title, prompt, aspect, objects, cameras, active_camera, lighting, link});
}

// Every finished change: one undo step and a save soon after.
function commit() {
  if (!state.scene) return;
  const current = snapshot();
  if (state.history[state.history.length - 1] !== current) {
    state.history.push(current);
    if (state.history.length > 80) state.history.shift();
    state.future = [];
  }
  scheduleSave();
  renderPanels();
}

function scheduleSave(delay = 700) {
  state.dirty = true;
  clearTimeout(saveTimer);
  saveTimer = setTimeout(save, delay);
}

async function save() {
  clearTimeout(saveTimer);
  if (!state.scene || !state.dirty) return;
  if (state.saving) { await state.saving; return save(); }
  state.dirty = false;
  const scene = state.scene;
  state.saving = api.saveScene(scene.id, JSON.parse(snapshot()), scene.revision).then((saved) => {
    if (state.scene?.id === saved.id) { scene.revision = saved.revision; scene.updated = saved.updated; }
  }).catch(async (error) => {
    if (error.status === 409 && error.payload?.scene) {
      toast(t('The set was changed by Deepy meanwhile. Its version is shown; your last change was not kept.'), 'error');
      adoptServerScene(error.payload.scene);
    } else {
      state.dirty = true;
      fail(error);
    }
  }).finally(() => { state.saving = null; });
  return state.saving;
}

// v73: a change the server makes to the set's objects (a picture alone, a texture, a colour from the review): the set is saved first, so
// nothing of the user's is pending, and the server's scene is taken after, so that the next save is not refused as a conflict (it was:
// the user's last change was lost and the message said Deepy had changed the set).
async function serverChange(work) {
  await save();
  const result = await work();
  try {
    const {scene} = await api.scene(state.scene.id);
    if (scene && scene.id === state.scene.id) {
      for (const object of scene.objects) {
        const index = state.scene.objects.findIndex((entry) => entry.id === object.id);
        if (index >= 0 && JSON.stringify(state.scene.objects[index]) !== JSON.stringify(object)) {
          state.scene.objects[index] = object;
          stage.updateObject(object);
        }
      }
      state.scene.revision = scene.revision;
      state.history.push(snapshot());
      renderPanels();
    }
  } catch { /* the next save takes the server's scene if needed */ }
  return result;
}

function adoptServerScene(scene) {
  state.scene = scene;
  stage.load(scene);
  state.history.push(snapshot());
  renderAll();
}

function restore(json) {
  Object.assign(state.scene, JSON.parse(json));
  stage.load(state.scene);
  if (state.selection && !findSelection()) select(null);
  scheduleSave();
  renderAll();
}

function undo() {
  if (state.history.length < 2) return;
  state.future.push(state.history.pop());
  restore(state.history[state.history.length - 1]);
}

function redo() {
  const next = state.future.pop();
  if (!next) return;
  state.history.push(next);
  restore(next);
}

// Finding and changing things ---------------------------------------------------------------------------------------------------------------

function findObject(id) { return state.scene?.objects.find((item) => item.id === id) || null; }
const OUTFIT_LABELS = () => ({
  top: {title: t('Clothes on top'), none: t('Nothing'), tshirt: t('T-shirt'), longsleeve: t('Long sleeves'), tank: t('Sleeveless'), jacket: t('Jacket or coat'), bikini: t('Bikini top'), swimsuit: t('Swimsuit (one piece)')},
  bottom: {title: t('Clothes below'), none: t('Nothing'), trousers: t('Trousers'), shorts: t('Shorts'), skirt: t('Skirt'), longskirt: t('Long skirt or dress'), briefs: t('Bikini bottom or briefs')},
  hair: {title: t('Hair'), none: t('Bald'), short: t('Short'), long: t('Long'), bun: t('Bun'), ponytail: t('Ponytail')},
});
const SHAPE_LABELS = () => ({chair: t('Chair'), armchair: t('Armchair'), sofa: t('Sofa'), stool: t('Stool'), bench: t('Bench'), table: t('Table'),
  desk: t('Desk'), bed: t('Bed'), nightstand: t('Bedside table'), wardrobe: t('Wardrobe'), cabinet: t('Chest of drawers'), shelf: t('Bookcase'),
  counter: t('Kitchen counter'), fridge: t('Fridge'), toilet: t('Toilet'), sink: t('Washbasin'), bathtub: t('Bathtub'), shower: t('Shower'),
  tv: t('Television'), car: t('Car'), lamp: t('Floor lamp'), plant: t('Plant'), lounger: t('Sun lounger'), rug: t('Rug'),
  pouf: t('Pouf'), picture: t('Picture or mirror'), door: t('Door'), window: t('Window'), hob: t('Hob'), kitchen_sink: t('Kitchen sink'),
  glass_wall: t('Glass partition'), monitor: t('Computer'), beam: t('Ceiling beam'), pendant: t('Hanging light')});

function findCamera(id) { return state.scene?.cameras.find((item) => item.id === id) || null; }
function findSelection() {
  const selection = state.selection;
  if (!selection) return null;
  return selection.kind === 'camera' ? findCamera(selection.id) : findObject(selection.id);
}

function select(selection) {
  if (state.removing && !(selection?.kind === 'camera' && selection.id === state.removing)) toggleRemoving(null, false);
  state.selection = selection;
  state.joint = null;
  if (!selection || selection.kind !== 'object' || findObject(selection.id)?.type !== 'figure') state.poseMode = false;
  stage.setPoseMode(state.poseMode);
  stage.select(selection);
  renderPanels();
}

function freshId(base) {
  const taken = new Set([...state.scene.objects.map((item) => item.id), ...state.scene.cameras.map((item) => item.id)]);
  let id = base.toLowerCase().replace(/[^a-z0-9]+/g, '_').replace(/^_|_$/g, '') || 'object';
  if (!/^[a-z0-9]/.test(id)) id = `o_${id}`;
  let candidate = id, count = 2;
  while (taken.has(candidate)) candidate = `${id}_${count++}`;
  return candidate;
}

const DEFAULT_SIZES = {box: {w: 1, h: 1, d: 1}, wall: {w: 4, h: 2.7, d: 0.15}, plane: {w: 6, h: 0.02, d: 6}, cylinder: {w: 0.5, h: 3, d: 0.5},
  sphere: {w: 1, h: 1, d: 1}, cone: {w: 1, h: 1.5, d: 1}, stairs: {w: 1.2, h: 1.5, d: 2.5}, asset: {w: 1, h: 1, d: 1}};

function placeOnFloor() {
  const target = stage.view === 'editor' ? stage.orbit.target : stage.shotOrbit?.target || stage.orbit.target;
  return [round(target.x, 2), levelElevation(currentLevel()), round(target.z, 2)];
}

// Floors and rooms -------------------------------------------------------------------------------------------------------------------------

const currentLevel = () => (state.levelFilter === 'all' ? 0 : state.levelFilter);
const sceneLevels = () => state.scene?.levels?.length ? state.scene.levels : [{id: 0, name: '', elevation: 0}];
const levelElevation = (id) => sceneLevels().find((level) => level.id === id)?.elevation ?? 3 * id;
function levelName(level) {
  if (level.name) return level.name;
  return level.id === 0 ? t('Ground floor') : level.id < 0 ? t('Basement {count}', {count: -level.id}) : t('Floor {count}', {count: level.id});
}
const sceneRooms = () => [...new Set((state.scene?.objects || []).map((item) => item.room).filter(Boolean))].sort((a, b) => a.localeCompare(b));

// What the free view leaves out while editing: the floors above the one chosen, and the rooms put away.
// v266: the storey nudged in steps while it is seen over the ones below: each press moves it at once
let storeyBusy = false;
function storeyNudgeBar(level) {
  const step = h('select', {title: t('Step')}, [['0.01', '1 cm'], ['0.05', '5 cm'], ['0.1', '10 cm'], ['0.5', '50 cm'], ['1', '1 m']]
    .map(([value, label]) => h('option', {value, selected: value === (state.storeyStep || '0.05')}, label)));
  step.addEventListener('change', () => { state.storeyStep = step.value; });
  const nudge = (dx, dy, dz, grow = 0) => async () => {
    if (storeyBusy) return;
    storeyBusy = true;
    const amount = Number(step.value) || 0.05;
    try {
      await save();
      await api.storeyMove(state.scene.id, level, dx * amount, dy * amount, dz * amount, 1 + grow * Math.min(0.05, amount / 10));
      const fresh = await api.scene(state.scene.id);
      adoptServerScene(fresh.scene);
      renderAll();
    } catch (error) { fail(error); }
    storeyBusy = false;
  };
  const button = (label, title, action) => h('button', {class: 'plain small', type: 'button', title, onclick: action}, label);
  return h('div', {class: 'solo-bar', style: 'flex-wrap:wrap;gap:4px'},
    h('span', {}, t('Move it:')),
    button('←', t('Left'), nudge(-1, 0, 0)), button('→', t('Right'), nudge(1, 0, 0)),
    button('↑', t('Backward'), nudge(0, 0, -1)), button('↓', t('Forward'), nudge(0, 0, 1)),
    button('⤒', t('Up'), nudge(0, 1, 0)), button('⤓', t('Down'), nudge(0, -1, 0)),
    button('−', t('Smaller'), nudge(0, 0, 0, -1)), button('+', t('Bigger'), nudge(0, 0, 0, 1)),
    step, button(t('Exact…'), t('Type the distances and the scale'), () => storeyMoveDialog(level)),
    h('button', {class: 'primary small', type: 'button', onclick: () => { state.storeyMoving = null; renderPanels(); }}, t('Done')));
}

// v265: a whole storey moved (right/left, forward/back, up/down) and scaled across, all its pieces together
function storeyMoveDialog(level) {
  const field = (value, step) => h('input', {type: 'number', class: 'field', value, step, style: 'width:7em'});
  const dx = field(0, 0.05), dz = field(0, 0.05), dy = field(0, 0.05), scale = field(100, 1);
  openDialog(h('h3', {}, t('Move the storey: {storey}', {storey: levelName(sceneLevels().find((entry) => entry.id === level) || {id: level})})),
    h('p', {class: 'note'}, t('Everything on it moves together: walls, floors, doors, windows, furniture and people. The scale stretches the walls and floors across (not their height, nor the furniture\'s size). The furniture put in later from its plan lands in its new place.')),
    fieldRow(t('To the right (m)'), dx, t('Negative: to the left (along X).')),
    fieldRow(t('Forward (m)'), dz, t('Negative: back (along Z).')),
    fieldRow(t('Up (m)'), dy, t('Negative: down. Its storey height moves too.')),
    fieldRow(t('Scale (%)'), scale, t('100: as it is; 110: a tenth bigger.')),
    h('div', {class: 'buttons'}, h('button', {class: 'plain', onclick: closeDialog}, t('Cancel')),
      h('button', {class: 'primary', onclick: async () => {
        try {
          await save();
          const done = await api.storeyMove(state.scene.id, level, Number(dx.value) || 0, Number(dy.value) || 0, Number(dz.value) || 0, (Number(scale.value) || 100) / 100);
          const fresh = await api.scene(state.scene.id);
          adoptServerScene(fresh.scene);
          renderAll();
          closeDialog();
          toast(t('{count} pieces of the storey moved.', {count: done.moved}));
        } catch (error) { fail(error); }
      }}, t('Move it'))));
}

function applyPlanSheets() {
  if (!stage) return;
  stage.showPlanSheets(Boolean(state.planSheets), state.levelFilter === 'all' ? 'all' : state.levelFilter);
}

// v265: what lies over a storey (a ceiling, a roof, the floor of the storey above): put away to see inside (and in the studio, v310)
function overhead(item) {
  const levels = sceneLevels();
  const lowest = Math.min(0, ...levels.map((entry) => entry.id));
  const level = item.level || 0;
  const flat = item.type === 'plane' || (['box', 'wall'].includes(item.type) && Number(item.size?.h || 1) < 0.45);
  if (!flat || item.type === 'figure') return false;
  const height = Number(item.position?.[1] || 0) - Number(levels.find((entry) => entry.id === level)?.elevation ?? level * 3);
  const floor = item.spec_wall === 'floor' || /^(terra|floor|forjat|suelo)/i.test(item.name || '') || (item.type === 'plane' && item.drawn_walls !== undefined && height < 0.3);
  return height > 1.8 || (floor && level > lowest && item.id !== 'floor');
}

function applyEditorHidden() {
  if (!state.scene || !stage) return;
  applyPlanSheets();
  const solo = state.soloRoom && soloKeeps(state.soloRoom);
  if (state.soloRoom && !solo) state.soloRoom = '';
  stage.setEditorClip(solo ? roomFootprint(state.soloRoom) : null);
  stage.setEditorCutaway(solo ? roomWalls(state.soloRoom, solo) : null);
  const ids = state.scene.objects.filter((item) => (solo ? !solo.has(item.id)
    // v186 (the user: «choosing the ground floor it still shows both»): a storey chosen shows that storey alone, the ones under it put away too
    : (state.levelFilter !== 'all' && (item.level || 0) !== state.levelFilter && !(state.withBelow && (item.level || 0) < state.levelFilter))
      || (item.room && state.hiddenRooms.has(item.room)) || (state.noCeilings && overhead(item)))).map((item) => item.id);
  stage.setEditorHidden(ids);
}

// "Only this room": its own objects, plus the walls, floors and doors of other rooms (or of none) that stand on its edges, since rooms share
// their walls and Deepy gives a shared wall to only one of them. Nothing of other floors: the ceiling is the slab of the floor above.
const isWall = (item, box) => item.type === 'wall' || (['box', 'plane'].includes(item.type) && box.max.y - box.min.y > 1.5
  && Math.min(box.max.x - box.min.x, box.max.z - box.min.z) < 0.4);
function roomFootprint(room) {
  const own = state.scene.objects.filter((item) => item.room === room);
  if (!own.length) return null;
  const level = own[0].level || 0;
  // Where the room is: its furniture (a wall of its own can run on past it, along a neighbour), else its walls, else whatever it has.
  const boxes = own.map((item) => [item, stage.boundsOf(item.id)]).filter(([, box]) => box);
  const furniture = boxes.filter(([item, box]) => !isWall(item, box) && item.type !== 'plane');
  const walled = boxes.filter(([item, box]) => isWall(item, box));
  const area = {minX: Infinity, maxX: -Infinity, minZ: Infinity, maxZ: -Infinity};
  for (const [, box] of (furniture.length ? furniture : walled.length ? walled : boxes)) {
    area.minX = Math.min(area.minX, box.min.x); area.maxX = Math.max(area.maxX, box.max.x);
    area.minZ = Math.min(area.minZ, box.min.z); area.maxZ = Math.max(area.maxZ, box.max.z);
  }
  if (!Number.isFinite(area.minX)) return null;
  // Furniture alone stops short of the walls: reach out to the nearest wall on each side, up to 6 m away.
  const walls = state.scene.objects.filter((item) => (item.level || 0) === level)
    .map((item) => [item, stage.boundsOf(item.id)]).filter(([item, box]) => box && isWall(item, box));
  const spans = (a0, a1, b0, b1) => Math.min(a1, b1) - Math.max(a0, b0) > 0.3;
  const reach = (side) => {
    let best = null;
    for (const [, box] of walls) {
      const alongX = box.max.x - box.min.x > box.max.z - box.min.z;
      if (side === 'minZ' || side === 'maxZ') {
        if (!alongX || !spans(box.min.x, box.max.x, area.minX, area.maxX)) continue;
        const middle = (box.min.z + box.max.z) / 2;
        const gap = side === 'minZ' ? area.minZ - middle : middle - area.maxZ;
        if (gap > -0.3 && gap < 6 && (best === null || Math.abs(gap) < Math.abs(best - area[side]))) best = middle;
      } else {
        if (alongX || !spans(box.min.z, box.max.z, area.minZ, area.maxZ)) continue;
        const middle = (box.min.x + box.max.x) / 2;
        const gap = side === 'minX' ? area.minX - middle : middle - area.maxX;
        if (gap > -0.3 && gap < 6 && (best === null || Math.abs(gap) < Math.abs(best - area[side]))) best = middle;
      }
    }
    return best;
  };
  const sides = Object.fromEntries(['minX', 'maxX', 'minZ', 'maxZ'].map((side) => [side, reach(side)]));
  for (const [side, value] of Object.entries(sides)) {
    if (value === null) continue;
    area[side] = side.startsWith('min') ? Math.min(area[side], value) : Math.max(area[side], value);
  }
  return {...area, level, own};
}
function soloKeeps(room) {
  const area = roomFootprint(room);
  if (!area) return null;
  const keep = new Set(area.own.map((item) => item.id));
  const grow = 0.12;
  // The ceiling goes, whoever it was given to and whatever its floor number: anything flat and wide from 2.2 m above the floor up, and
  // anything of other rooms that high.
  const ceiling = levelElevation(area.level) + 2.2;
  for (const item of area.own) {
    const box = stage.boundsOf(item.id);
    if (box && box.min.y >= ceiling && box.max.y - box.min.y < 0.5 && (box.max.x - box.min.x) * (box.max.z - box.min.z) > 2) keep.delete(item.id);
  }
  for (const item of state.scene.objects) {
    if (keep.has(item.id) || area.own.includes(item) || (item.level || 0) !== area.level) continue;
    const box = stage.boundsOf(item.id);
    if (!box || box.min.y >= ceiling) continue;
    if (item.type === 'figure') {  // a person counts where they stand
      const x = (box.min.x + box.max.x) / 2, z = (box.min.z + box.max.z) / 2;
      if (x > area.minX && x < area.maxX && z > area.minZ && z < area.maxZ) keep.add(item.id);
      continue;
    }
    const overlapX = Math.min(box.max.x, area.maxX + grow) - Math.max(box.min.x, area.minX - grow);
    const overlapZ = Math.min(box.max.z, area.maxZ + grow) - Math.max(box.min.z, area.minZ - grow);
    // On an edge (a wall, a door), or under the room (a floor slab, a rug): most of it, or at least a metre of it, lies inside.
    if (overlapX >= Math.min(1, (box.max.x - box.min.x) * 0.5) && overlapZ >= Math.min(1, (box.max.z - box.min.z) * 0.5)) keep.add(item.id);
  }
  return keep;
}
// The walls of the room seen from outside: those standing between a viewpoint and the middle of the room are left out (as in a doll's
// house with its near walls lifted off), so the room can be looked into from any side.
function roomWalls(room, keep) {
  const area = roomFootprint(room);
  if (!area) return null;
  const middle = {x: (area.minX + area.maxX) / 2, z: (area.minZ + area.maxZ) / 2};
  const walls = [];
  for (const id of keep) {
    const item = findObject(id);
    const box = item && stage.boundsOf(id);
    if (!box || !isWall(item, box)) continue;
    const axis = box.max.x - box.min.x < box.max.z - box.min.z ? 'x' : 'z';  // the wall's thin side faces along this axis
    const at = (box.min[axis] + box.max[axis]) / 2;
    if (Math.abs(at - middle[axis]) < 0.3) continue;  // a partition through the middle of the room is not one of its sides
    walls.push({id, axis, at, side: Math.sign(at - middle[axis])});
  }
  return walls;
}
const wallsFacing = (walls, position) => walls.filter((wall) => (position[wall.axis === 'x' ? 0 : 2] - wall.at) * wall.side > 0).map((wall) => wall.id);

// The same cut for a shot camera, so the frame shows what the free view shows: everything else is left out of the camera, and four cuts
// stop at the room's walls the walls that run on along the neighbours. Pressed again later, it takes in what was added since.
function cameraOnlyRoom(camera, room) {
  const keep = soloKeeps(room);
  const area = roomFootprint(room);
  if (!keep || !area) return;
  const margin = 0.2, y = levelElevation(area.level) + 1.4;
  const middleX = (area.minX + area.maxX) / 2, middleZ = (area.minZ + area.maxZ) / 2;
  const sizeX = area.maxX - area.minX + 2 * margin, sizeZ = area.maxZ - area.minZ + 2 * margin;
  const cut = (normal, constant, center, width) => ({normal, constant: round(constant, 4), center, width: Math.max(0.5, round(width, 2))});
  const facing = wallsFacing(roomWalls(room, keep) || [], camera.position);
  changeCamera(camera, {
    hide_objects: [...state.scene.objects.filter((item) => !keep.has(item.id)).map((item) => item.id), ...facing],
    cut_planes: [
      cut([1, 0, 0], -(area.minX - margin), [area.minX - margin, y, middleZ], sizeZ),
      cut([-1, 0, 0], area.maxX + margin, [area.maxX + margin, y, middleZ], sizeZ),
      cut([0, 0, 1], -(area.minZ - margin), [middleX, y, area.minZ - margin], sizeX),
      cut([0, 0, -1], area.maxZ + margin, [middleX, y, area.maxZ + margin], sizeX),
    ],
    cut: 0,
  });
}

function soloRoom(room) {
  state.soloRoom = state.soloRoom === room ? '' : room;
  if (room) state.activeRoom = room;
  renderPanels();
  if (state.soloRoom) {
    const area = roomFootprint(room);
    const level = levelElevation(area?.level || 0);
    if (area) stage.focusBox(new THREE.Box3(new THREE.Vector3(area.minX, level, area.minZ), new THREE.Vector3(area.maxX, level + 2.8, area.maxZ)));
  } else stage.frameAll();
}

function addLevel() {
  const levels = sceneLevels();
  const top = levels[levels.length - 1];
  state.scene.levels = [...levels, {id: top.id + 1, name: '', elevation: round(top.elevation + 3, 2)}];
  state.levelFilter = top.id + 1;
  commit();
  renderPanels();
}

// The size of a room made from photos, changed after it is built: the room is made again with each thing where it was left, measured
// from the same corner. A floating panel, not a dialog, so the room can be watched through its photo camera meanwhile: the walls are
// right when they fall on the photo's (this is how a room is measured from its photos).
const resizingJobs = new Set();
async function roomSizePanel(room) {
  let size;
  try { size = await api.roomSize(state.scene.id, room); } catch (error) {
    if (error.status === 404) toast(t('Restart WanGP: the plugin\'s server does not know this yet (it still runs an older version).'), 'error');
    else fail(error);
    return;
  }
  if (!size || size.width == null) { toast(t('This room was not made from photos or a description: change its walls by hand.'), 'error'); return; }
  $('#room-size')?.remove();
  const values = {width: Number(size.width) || 4, depth: Number(size.depth) || 4, height: Number(size.height) || 2.6};
  const prefix = room.toLowerCase().replace(/[^a-z0-9]+/g, '_').replace(/^_+|_+$/g, '').slice(0, 20) || 'room';
  const photoCamera = findCamera(`cam_${prefix}`);
  const apply = h('button', {class: 'primary', onclick: async () => {
    apply.disabled = true;
    try {
      await save();
      const job = await api.resizeRoom(state.scene.id, room, values.width, values.depth, values.height);
      resizingJobs.add(job.id);
      state.jobs.push(job);
      renderJobs();
      pollJobs();
    } catch (error) { fail(error); }
    finally { setTimeout(() => { apply.disabled = false; }, 800); }
  }}, t('Apply'));
  const panel = h('div', {class: 'room-size', id: 'room-size'},
    h('strong', {}, t('Size of {room}', {room})),
    fieldRow(t('Width'), numberInput(values.width, (value) => { values.width = value; }, {step: 0.05, min: 1, max: 30}), t('Width is the Back and Front walls; depth is the Left and Right walls.')),
    fieldRow(t('Depth'), numberInput(values.depth, (value) => { values.depth = value; }, {step: 0.05, min: 1, max: 30})),
    fieldRow(t('Height'), numberInput(values.height, (value) => { values.height = value; }, {step: 0.05, min: 2, max: 6})),
    h('details', {}, h('summary', {class: 'note'}, t('How to measure it')),
      h('p', {class: 'note'}, t('Each piece, door and window keeps its distance from its corner, and its size as you left it. To measure the room from a photo, look through its camera with the photo over it: first match the camera on something of known size (a door is about 2.1 m high), then change the width and depth until the walls and corners fall on the photo\'s.'))),
    h('div', {class: 'buttons'},
      photoCamera ? h('button', {class: 'plain', onclick: () => setView(photoCamera.id)}, t('Look through the photo')) : null,
      h('button', {class: 'plain', onclick: () => panel.remove()}, t('Close')), apply));
  $('#viewport').append(panel);
}

function moveRoom(room) {
  const inputs = ['x', 'y', 'z'].map((axis) => h('input', {type: 'number', step: 0.05, value: 0, 'aria-label': axis}));
  openDialog(h('h3', {}, t('Move {room}', {room})),
    h('p', {class: 'note'}, t('Every object of the room moves by these metres.')),
    fieldRow(t('Move by'), h('div', {class: 'vec'}, inputs)),
    h('div', {class: 'buttons'}, h('button', {class: 'plain', onclick: closeDialog}, t('Cancel')), h('button', {class: 'primary', onclick: () => {
      const delta = inputs.map((input) => Number(input.value) || 0);
      for (const item of state.scene.objects.filter((entry) => entry.room === room)) {
        item.position = item.position.map((value, axis) => round(value + delta[axis], 3));
        stage.updateObject(item);
      }
      commit();
      closeDialog();
      renderPanels();
    }}, t('Move'))));
}

function addObject(type, extra = {}) {
  if (!state.scene) return;
  const count = state.scene.objects.filter((item) => item.type === type).length + 1;
  const name = extra.name || t('{kind} {count}', {kind: KIND_LABELS[type], count});
  const data = {id: freshId(extra.name || `${type}_${count}`), type, name, position: placeOnFloor(), rotation: [0, 0, 0], scale: [1, 1, 1], locked: false,
    level: currentLevel(), room: state.activeRoom || '', ...extra};
  if (type === 'figure') {
    const camera = stage.activeCamera().position;
    data.rotation = [0, round(Math.atan2(camera.x - data.position[0], camera.z - data.position[2]) * 180 / Math.PI, 1), 0];
    Object.assign(data, {height: 1.75, pose: 'stand', joints: {}, lift: 0, cast: '', description: '', ...extra});
  } else if (!data.size) {
    data.size = {...DEFAULT_SIZES[type] || {w: 1, h: 1, d: 1}};
  }
  if (type === 'asset') Object.assign(data, {prompt: extra.prompt || name, src: extra.src || '', image: ''});
  state.scene.objects.push(data);
  stage.addObject(data);
  select({kind: 'object', id: data.id});
  commit();
  return data;
}

function addCamera(fromView = true) {
  const view = fromView ? stage.viewAsCamera() : {position: [0, 1.6, 7], target: [0, 1.2, 0], lens: 35};
  const data = {id: uid('cam'), name: t('Camera {count}', {count: state.scene.cameras.length + 1}), roll: 0, shot: '', notes: '', ...view};
  state.scene.cameras.push(data);
  if (!state.scene.active_camera) state.scene.active_camera = data.id;
  stage.addCamera(data);
  select({kind: 'camera', id: data.id});
  if (fromView && state.soloRoom) cameraOnlyRoom(data, state.soloRoom);  // what the free view shows is what this camera frames
  if (fromView) state.scene.active_camera = data.id;  // the camera just placed is the one frames are captured from
  commit();
  renderTools();
}

// Capturing in the free view captures what the free view shows: a camera called "Free view" is put where the view is (with the cut of
// "only this room" when it is on), and the frame is captured through it.
function freeViewCamera() {
  let camera = findCamera('cam_free');
  if (!camera) {
    camera = {id: 'cam_free', name: t('Free view'), roll: 0, shot: '', notes: '', ...stage.viewAsCamera()};
    state.scene.cameras.push(camera);
    stage.addCamera(camera);
  }
  changeCamera(camera, {...stage.viewAsCamera(), roll: 0, cut_planes: [], hide_objects: [], cut: 0}, false);
  if (state.soloRoom) cameraOnlyRoom(camera, state.soloRoom);
  else commit();
  renderTools();
  return camera;
}

function removeSelection() {
  const selection = state.selection;
  if (!selection) return;
  if (selection.kind === 'camera') {
    state.scene.cameras = state.scene.cameras.filter((item) => item.id !== selection.id);
    if (state.scene.active_camera === selection.id) state.scene.active_camera = state.scene.cameras[0]?.id || '';
    stage.deleteCamera(selection.id);
  } else {
    state.scene.objects = state.scene.objects.filter((item) => item.id !== selection.id);
    stage.removeObject(selection.id);
  }
  select(null);
  commit();
}

function duplicateSelection() {
  const item = findSelection();
  if (!item) return;
  if (state.selection.kind === 'camera') {
    const copy = {...clone(item), id: uid('cam'), name: t('{name} copy', {name: item.name})};
    copy.position = [copy.position[0] + 0.5, copy.position[1], copy.position[2]];
    copy.target = [copy.target[0] + 0.5, copy.target[1], copy.target[2]];
    state.scene.cameras.push(copy);
    stage.addCamera(copy);
    select({kind: 'camera', id: copy.id});
  } else {
    const copy = {...clone(item), id: freshId(item.id), name: t('{name} copy', {name: item.name})};
    copy.position = [round(copy.position[0] + 0.6, 3), copy.position[1], copy.position[2]];
    state.scene.objects.push(copy);
    stage.addObject(copy);
    select({kind: 'object', id: copy.id});
  }
  commit();
}

// A field changed in the inspector: draw it now, commit when the edit ends.
function changeObject(item, changes, final = true) {
  Object.assign(item, changes);
  stage.updateObject(item);
  if (final) commit();
}

function changeCamera(item, changes, final = true) {
  Object.assign(item, changes);
  stage.updateCamera(item);
  if (final) commit();
  if (stage.view === item.id) updateLensLabel();
}

function setView(view) {
  if (state.removing && view !== state.removing) toggleRemoving(null, false);
  state.view = view;
  setTimeout(refreshPlate, 0);
  stage.setView(view);
  if (view !== 'editor') state.scene.active_camera = view;
  renderTools();
  renderPanels();
}

function activeCaptureCamera() {
  if (state.view !== 'editor') return findCamera(state.view);
  return findCamera(state.scene?.active_camera) || state.scene?.cameras[0] || null;
}

// Panels ------------------------------------------------------------------------------------------------------------------------------------

function renderAll() {
  renderBar();
  renderTools();
  renderPanels();
  renderFrames();
  renderJobs();
}

function renderPanels() {
  applyEditorHidden();
  renderOutliner();
  renderInspector();
  renderHint();
}

function renderBar() {
  $('#set-title').textContent = state.scene?.title || t('No set open');
  const link = $('#link');
  link.replaceChildren();
  if (!state.scene || !state.sr.available) return;
  const productions = state.sr.productions.filter((item) => !item.archived);
  const production = h('select', {title: t('The Showrunner production this set is for'), onchange: (event) => linkProduction(event.target.value)},
    h('option', {value: ''}, t('No production')),
    productions.map((item) => h('option', {value: item.id, selected: item.id === state.scene.link?.production}, item.title)));
  link.append(production);
  const shots = state.sr.production?.shots || [];
  if (state.scene.link?.production && shots.length) {
    link.append(h('select', {title: t('The shot the frames are for'), onchange: (event) => { state.scene.link.shot = event.target.value; commit(); renderBar(); }},
      h('option', {value: ''}, t('Choose a shot')),
      shots.map((shot, index) => h('option', {value: shot.id, selected: shot.id === state.scene.link.shot}, `${index + 1}. ${shotName(shot)}`))));
  }
}

function shotName(shot) {
  return (shot.title || shot.intent || shot.id).slice(0, 48);
}

const ADD_ITEMS = [['box', t('Box')], ['wall', t('Wall')], ['plane', t('Floor')], ['cylinder', t('Column')], ['sphere', t('Sphere')], ['cone', t('Cone')], ['stairs', t('Stairs')], ['figure', t('Figure')], ['camera', t('Camera')]];

function renderAddGrid() {
  const grid = $('#add-grid');
  grid.replaceChildren(
    ...ADD_ITEMS.map(([type, label]) => h('button', {type: 'button', title: type === 'camera' ? t('A shot camera at your current view') : t('Add a {kind}', {kind: label.toLowerCase()}),
      onclick: () => state.scene && (type === 'camera' ? addCamera(true) : addObject(type)), html: `${ICONS[type]}<span>${label}</span>`})),
    h('button', {type: 'button', class: 'wide', onclick: () => state.scene && describedObjectDialog(), html: `${ICONS.asset}<span>${t('Described object')}</span>`}),
    h('button', {type: 'button', class: 'wide', onclick: () => state.scene && personDialog(), html: `${ICONS.figure}<span>${t('A person, described')}</span>`}),
    h('button', {type: 'button', class: 'wide', onclick: () => state.scene && furniturePhotoDialog(), html: `${ICONS.box || ''}<span>${t('Furniture from a photo')}</span>`}),
    h('button', {type: 'button', class: 'wide', onclick: () => state.scene && peoplePhotoDialog(), html: `${ICONS.figure}<span>${t('People from a photo')}</span>`}),
    h('button', {type: 'button', class: 'wide', onclick: () => state.scene && importModel()}, t('Import a model (GLB, PLY)')),
    h('button', {type: 'button', class: 'wide', onclick: () => state.scene && roomFromPhotosDialog()}, t('A room from photos')),
    h('button', {type: 'button', class: 'wide', onclick: () => state.scene && houseFromPlanDialog()}, t('A house from its plans')),
    h('button', {type: 'button', class: 'wide', title: t('A camera in each room of the house, entering it by its door, in the order of a walk through it; a frame of each. Then make the first realistic for all of them, and send them to Showrunner as the walk'),
      onclick: () => state.scene && houseTour()}, t('A tour of the house')),
    h('button', {type: 'button', class: 'wide', title: t('The walls you drew on a layer of their own over the plan (Photoshop: a layer called «Murs»), built as you drew them'),
      onclick: () => state.scene && drawnWallsDialog()}, t('Walls drawn on the plan (PSD)')),
    h('button', {type: 'button', class: 'wide', title: t('The furniture marked on the plan\'s Photoshop file (a layer per piece, named with what it is), or proposed by Deepy, put in the storey already built'),
      onclick: () => state.scene && furniturePlanDialog()}, t('Furniture from the plan (PSD)')),
    h('button', {type: 'button', class: 'wide', title: t('A photo of one side of the house, marked in Photoshop (layers «Façana» and «Finestres»): that side built again with its windows and doors as the photo shows them'),
      onclick: () => state.scene && facadePhotoDialog()}, t('Façade from a photo (PSD)')),
    h('button', {type: 'button', class: 'wide', onclick: () => state.scene && houseDesignDialog()}, t('A house from a description')),
    h('button', {type: 'button', class: 'wide', onclick: () => state.scene && wordsEditDialog()}, t('Change with words')),
    h('button', {type: 'button', class: 'wide', onclick: () => state.scene && facadeDialog()}, t('Façade')),
    h('button', {type: 'button', class: 'wide', onclick: () => state.scene && photoCheckDialog()}, t('Check the house with photos')),
    h('button', {type: 'button', class: 'wide', title: t('Fills the floor slab between the storeys of a house, where there is a gap between them'), onclick: async () => {
      if (!state.scene) return;
      try {
        await save();
        const done = await api.fillSlabs(state.scene.id);
        const fresh = await api.scene(state.scene.id);
        adoptServerScene(fresh.scene);
        renderAll();
        const told = [];
        if (done.added) told.push(t('{count} floor slabs added between the storeys.', {count: done.added}));
        if (done.gaps) told.push(t('{count} narrow strips between rooms closed with a wall.', {count: done.gaps}));
        toast(told.length ? told.join(' ') : t('No gap between the storeys.'));
      } catch (error) { fail(error); }
    }}, t('Join the storeys')),
    h('button', {type: 'button', class: 'wide', onclick: () => state.scene && housePhotosDialog()}, t('A house plan from photos')),
    h('button', {type: 'button', class: 'wide', onclick: () => state.scene && scansPlanDialog()}, t('Plan from the scans')),
    h('button', {type: 'button', class: 'wide', onclick: () => state.scene && scanDialog()}, t('Scan a place from photos or video')),
  );
}

function renderOutliner() {
  const host = $('#outliner');
  host.replaceChildren();
  if (!state.scene) return;
  const levels = sceneLevels();
  // The floor being worked on: the others are put away while editing (v186: the ones under it too).
  host.append(h('div', {class: 'level-bar'},
    h('select', {'aria-label': t('Storey'), onchange: (event) => { state.levelFilter = event.target.value === 'all' ? 'all' : Number(event.target.value); renderPanels(); }},
      h('option', {value: 'all', selected: state.levelFilter === 'all'}, t('All floors')),
      levels.map((level) => h('option', {value: level.id, selected: state.levelFilter === level.id}, levelName(level)))),
    h('button', {class: 'plain small', title: t('Add a floor 3 m above the top one'), onclick: addLevel}, t('+ Floor')),
    // v265: the whole storey moved or scaled; and the house seen inside (the storeys under the chosen one, no ceilings)
    state.levelFilter !== 'all' ? h('button', {class: `${state.storeyMoving === state.levelFilter ? 'primary' : 'plain'} small`, title: t('Move or scale everything on this storey together'),
      onclick: () => {
        // v266 (the user: «I must keep seeing the storey below, or I cannot fit it where it goes»): nudged from the bar, the ones below shown
        state.storeyMoving = state.storeyMoving === state.levelFilter ? null : state.levelFilter;
        if (state.storeyMoving !== null) state.withBelow = true;
        renderPanels();
      }}, t('Move the storey…')) : null,
    levels.length > 1 && state.levelFilter !== 'all' ? h('label', {class: 'check small', title: t('The storeys under this one too, as a doll\'s house: this one is seen from above, with no ceiling')},
      h('input', {type: 'checkbox', checked: Boolean(state.withBelow), onchange: (event) => { state.withBelow = event.target.checked; applyEditorHidden(); }}), ' ', t('With the ones below')) : null,
    h('label', {class: 'check small', title: t('Takes away the ceilings, the roofs and the floors of the storeys above another, to see inside from the free view')},
      h('input', {type: 'checkbox', checked: Boolean(state.noCeilings), onchange: (event) => { state.noCeilings = event.target.checked; applyEditorHidden(); }}), ' ', t('No ceilings'))));
  if (state.storeyMoving !== null && state.storeyMoving !== undefined && state.storeyMoving === state.levelFilter) host.append(storeyNudgeBar(state.storeyMoving));
  if (state.soloRoom) host.append(h('div', {class: 'solo-bar'}, h('span', {}, t('Only {room}', {room: state.soloRoom})),
    h('button', {class: 'plain small', onclick: () => soloRoom('')}, t('Show everything'))));
  const row = (item) => {
    const selected = state.selection?.kind === 'object' && state.selection.id === item.id;
    const away = stage?.editorHidden?.has(item.id);
    return h('div', {class: `row${selected ? ' selected' : ''}${away ? ' away' : ''}`, onclick: () => { if (item.room) state.activeRoom = item.room; select({kind: 'object', id: item.id}); }},
      h('span', {class: 'name'}, item.name),
      item.type === 'asset' && !item.src ? h('span', {class: 'pending', title: t('No 3D model yet')}, t('no model')) : h('span', {class: 'kind'}, item.locked ? t('locked') : (item.type === 'figure' ? POSE_LABELS[item.pose] || item.pose : KIND_LABELS[item.type])));
  };
  const rooms = sceneRooms();
  if (rooms.length || levels.length > 1) {
    // A house: floor by floor, room by room.
    for (const level of levels) {
      const onLevel = state.scene.objects.filter((item) => (item.level || 0) === level.id);
      if (levels.length > 1) host.append(h('div', {class: 'group level'}, `${levelName(level)} · ${level.elevation} m`));
      if (!onLevel.length) { host.append(h('div', {class: 'empty-note'}, t('Nothing on this floor yet.'))); continue; }
      for (const room of [...rooms, '']) {
        const items = onLevel.filter((item) => (item.room || '') === room);
        if (!items.length) continue;
        const hidden = room && state.hiddenRooms.has(room);
        host.append(h('div', {class: `group room${room && state.activeRoom === room ? ' active' : ''}`},
          h('span', {class: 'room-name', onclick: () => room && soloRoom(room), title: room ? t('Click to see only this room (click again to see everything). New objects go to this room.') : ''}, room || t('No room')),
          room ? h('span', {class: 'room-tools'},
            h('button', {class: `plain small${state.soloRoom === room ? ' on' : ''}`, title: t('See only this room while editing, from above'), onclick: () => soloRoom(room)}, state.soloRoom === room ? t('All') : t('Only')),
            h('button', {class: 'plain small', title: hidden ? t('Show this room while editing') : t('Put this room away while editing (it stays in frames)'),
              onclick: () => { hidden ? state.hiddenRooms.delete(room) : state.hiddenRooms.add(room); renderPanels(); }}, hidden ? t('Show') : t('Hide')),
            h('button', {class: 'plain small', title: t('Move every object of this room'), onclick: () => moveRoom(room)}, t('Move')),
            h('button', {class: 'plain small', title: t('Change the size of this room (made from photos): its width, depth and height'), onclick: () => roomSizePanel(room)}, t('Room size')),
            h('button', {class: 'plain small', title: t('Give this room its real photos: its pieces take how they look, and the ones it lacks are proposed'), onclick: () => furnishDialog(room)}, t('Photos'))) : null));
        for (const item of items) host.append(row(item));
      }
    }
  } else {
    const groups = [[t('Figures'), (item) => item.type === 'figure'], [t('Models'), (item) => item.type === 'asset'], [t('Scans'), (item) => item.type === 'scan'],
      [t('Set'), (item) => !['figure', 'asset', 'scan'].includes(item.type)]];
    for (const [title, test] of groups) {
      const items = state.scene.objects.filter(test);
      if (!items.length) continue;
      host.append(h('div', {class: 'group'}, title));
      for (const item of items) host.append(row(item));
    }
  }
  host.append(h('div', {class: 'group'}, t('Cameras')));
  if (!state.scene.cameras.length) host.append(h('div', {class: 'empty-note'}, t('Add a camera to capture frames.')));
  for (const camera of state.scene.cameras) {
    const selected = state.selection?.kind === 'camera' && state.selection.id === camera.id;
    host.append(h('div', {class: `row${selected ? ' selected' : ''}`, onclick: () => select({kind: 'camera', id: camera.id}), ondblclick: () => setView(camera.id)},
      h('span', {class: 'name'}, camera.name), h('span', {class: 'kind'}, t(state.view === camera.id ? '{lens} mm, looking' : '{lens} mm', {lens: Math.round(camera.lens)}))));
  }
}

function renderHint() {
  const hint = $('#hint');
  if (!state.scene) {
    hint.hidden = false;
    hint.replaceChildren(h('strong', {}, t('No set open')), t('Open a set or start a new one.'), h('div', {class: 'actions', style: 'justify-content:center'}, h('button', {class: 'primary', onclick: showSets}, t('Your sets'))));
    return;
  }
  hint.hidden = state.scene.objects.length > 0;
  hint.replaceChildren(h('strong', {}, t('An empty stage')), t('Describe the set at the top and press Lay out, or add shapes and figures from the left.'));
}

// Inspector ---------------------------------------------------------------------------------------------------------------------------------

function fieldRow(label, control, title) {
  return h('div', {class: 'field-row', title}, h('label', {}, label), control);
}

function numberInput(value, onchange, {step = 0.05, min, max} = {}) {
  const input = h('input', {type: 'number', step, min, max, value: round(value, 3)});
  input.addEventListener('input', () => { if (input.value !== '' && Number.isFinite(+input.value)) onchange(+input.value, false); });
  input.addEventListener('change', () => { if (input.value !== '' && Number.isFinite(+input.value)) onchange(+input.value, true); });
  return input;
}

function vectorInput(values, onchange, options) {
  return h('div', {class: 'vec'}, values.map((value, index) => numberInput(value, (number, final) => {
    const next = [...values];
    next[index] = number;
    values = next;
    onchange(next, final);
  }, options)));
}

function textInput(value, onchange, {multiline = false, placeholder = ''} = {}) {
  const input = multiline ? h('textarea', {rows: 3, placeholder}) : h('input', {type: 'text', placeholder});
  input.value = value || '';
  input.addEventListener('change', () => onchange(input.value.trim()));
  return input;
}

function slider(value, min, max, step, onchange, unit = '') {
  const range = h('input', {type: 'range', min, max, step, value});
  const number = h('input', {type: 'number', min, max, step, value: round(value, 2)});
  range.addEventListener('input', () => { number.value = range.value; onchange(+range.value, false); });
  range.addEventListener('change', () => onchange(+range.value, true));
  number.addEventListener('change', () => { range.value = number.value; onchange(+number.value, true); });
  return h('div', {class: 'slider', title: unit}, range, number);
}

// v319 (the user: «when you let the slider go the menu jumps up and you have to come down again»): every change draws the menu again, so it
// goes back to where it was, with the same slider in hand (the arrow keys go on moving it)
let inspectorShown = '';
function renderInspector() {
  const panel = $('#inspector');
  const top = panel.scrollTop, inputs = () => [...panel.querySelectorAll('input, select, textarea')];
  const held = document.activeElement?.type === 'range' && panel.contains(document.activeElement) ? inputs().indexOf(document.activeElement) : -1;
  drawInspector();
  renderActing();
  const item = state.scene && findSelection();
  const shown = !item ? 'scene' : item.type === 'figure' ? `figure/${state.figureTab}` : item.id;
  const back = shown === inspectorShown ? top : 0;
  inspectorShown = shown;
  if (held >= 0 && back === top) { const again = inputs()[held]; if (again?.type === 'range') again.focus({preventScroll: true}); }
  panel.scrollTop = back;
  if (back) requestAnimationFrame(() => { if (inspectorShown === shown && panel.scrollTop < back) panel.scrollTop = back; });  // its pictures take a moment to have a size
}

function drawInspector() {
  const panel = $('#inspector');
  panel.replaceChildren();
  panel.classList.add('inspector');
  if (!state.scene) return;
  const item = findSelection();
  if (!item) return renderSceneInspector(panel);
  if (state.selection.kind === 'camera') return renderCameraInspector(panel, item);
  panel.append(h('h3', {}, item.name), h('div', {class: 'sub'}, item.type === 'figure' ? t('Figure') : KIND_LABELS[item.type]));
  panel.append(fieldRow(t('Name'), textInput(item.name, (value) => changeObject(item, {name: value || item.name}))));
  const place = item.type === 'figure' ? h('div') : panel;  // v319: a figure has it in its «Pose and place» tab
  // Its floor (moving it to another floor keeps its height above that floor) and its room.
  place.append(fieldRow(t('Storey'), h('select', {onchange: (event) => {
    const level = Number(event.target.value);
    const lift = item.position[1] - levelElevation(item.level || 0);
    changeObject(item, {level, position: [item.position[0], round(levelElevation(level) + lift, 3), item.position[2]]});
    renderPanels();
  }}, sceneLevels().map((level) => h('option', {value: level.id, selected: (item.level || 0) === level.id}, levelName(level))))));
  const roomList = h('datalist', {id: 'room-names'}, sceneRooms().map((room) => h('option', {value: room})));
  const roomInput = h('input', {type: 'text', value: item.room || '', list: 'room-names', placeholder: t('Bedroom, kitchen, garage…')});
  roomInput.addEventListener('change', () => { changeObject(item, {room: roomInput.value.trim()}); if (roomInput.value.trim()) state.activeRoom = roomInput.value.trim(); renderPanels(); });
  place.append(fieldRow(t('Room'), h('div', {}, roomInput, roomList)));
  place.append(fieldRow(t('Position'), vectorInput(item.position, (value, final) => changeObject(item, {position: value}, final), {step: 0.05}), t('Bottom centre, in metres')));
  place.append(fieldRow(t('Rotation'), vectorInput(item.rotation, (value, final) => changeObject(item, {rotation: value}, final), {step: 5}), t('Degrees')));
  // v98: upright again (no tilt; a turn close to a quarter snaps to it), or back where it stood before it was first moved by hand
  if (item.type !== 'figure') {
    const upright = () => {
      const yaw = item.rotation?.[1] || 0;
      const quarter = Math.round(yaw / 90) * 90;
      changeObject(item, {rotation: [0, Math.abs(yaw - quarter) <= 12 ? quarter : yaw, 0]});
      renderInspector();
    };
    const back = () => { changeObject(item, {position: [...item.home.position], rotation: [...item.home.rotation]}); renderInspector(); };
    panel.append(h('div', {class: 'actions'},
      h('button', {class: 'plain small', type: 'button', title: t('No tilt: it stands straight, turned as it was (a turn close to a quarter becomes exact)'), onclick: upright}, t('Straighten')),
      item.home ? h('button', {class: 'plain small', type: 'button', title: t('Where it stood and how it was turned before you first moved it by hand'), onclick: back}, t('Back where it was')) : null));
  }
  if (item.type === 'figure') renderFigureFields(panel, item, place);
  else {
    if (['box', 'asset'].includes(item.type) && !item.src) {
      // The clay furniture the block is drawn as, inside its size: guessed from the name unless chosen here.
      const guessed = shapeFor({...item, shape: ''});
      panel.append(fieldRow(t('Shape'), h('select', {onchange: (event) => { changeObject(item, {shape: event.target.value}); renderInspector(); }},
        h('option', {value: '', selected: !item.shape}, guessed ? t('From the name: {shape}', {shape: SHAPE_LABELS()[guessed]}) : t('From the name: block')),
        h('option', {value: 'box', selected: item.shape === 'box'}, t('Plain block')),
        SHAPES.map((shape) => h('option', {value: shape, selected: item.shape === shape}, SHAPE_LABELS()[shape]))),
        t('Fitted to the size below. Front towards +Z: the back of a chair, sofa or bed is at -Z.')));
      renderStyleFields(panel, item, item.shape && item.shape !== 'box' ? item.shape : guessed);
    }
    // v165: a wall of the house: change it with words, it is «this wall»
    if (item.type === 'wall' || item.facade || /^paret/i.test(item.name || '')) {
      panel.append(h('button', {type: 'button', class: 'wide', onclick: () => wordsEditDialog()}, t('Change this wall with words')));
      // v192: a window or a door just where the user clicks on this wall
      panel.append(h('div', {class: 'actions', style: 'gap:6px'},
        h('button', {type: 'button', onclick: () => placeOpening(item, 'window')}, t('A window goes here')),
        h('button', {type: 'button', onclick: () => placeOpening(item, 'door')}, t('A door goes here'))));
      panel.append(h('button', {type: 'button', class: 'wide', onclick: () => fillBetween(item)}, t('A window between this wall and another')));
    }
    // v162: a tree, a shrub, a round thing can be shaped from its photo too
    if (['box', 'asset', 'sphere', 'cylinder'].includes(item.type) && !item.house_part) renderPhotoModel(panel, item);
    if (item.size) panel.append(fieldRow(t('Size'), vectorInput([item.size.w, item.size.h, item.size.d], ([w, h, d], final) => changeObject(item, {size: {w: Math.max(0.01, w), h: Math.max(0.01, h), d: Math.max(0.01, d)}}, final), {step: 0.05, min: 0.01}), t('Width, height, depth in metres')));
    // v61: the colour the clay takes with "Photo colours" (the photos' guess can be wrong: a strip of white wall over a window took the
    // dark panel's colour). The captures, the colour guide and every method follow it.
    if (!['figure', 'camera', 'scan'].includes(item.type)) {
      const swatch = h('input', {type: 'color', value: item.color || '#b4b0a8'});
      swatch.addEventListener('change', () => changeObject(item, {color: swatch.value}));
      panel.append(fieldRow(t('Colour'), h('div', {class: 'colour-row'}, swatch,
        item.color ? h('button', {class: 'plain small', type: 'button', title: t('No colour of its own: only its picture and its texture, all over it'),
          onclick: () => { changeObject(item, {color: ''}); renderInspector(); }}, t('No colour')) : h('span', {class: 'muted small'}, t('none: its picture and texture'))),
        t('The colour it has with Photo colours on. With none, its picture or texture covers it all')));
      // v92: a picture the object points to that the server does not have (the set draws it without it instead of black)
      const lost = [item.look_image, item.surface_texture, item.texture].filter((path) => path && stage?.missingFiles.has(path));
      // v93: a textured 3D model does not use its picture alone, so nothing to do there; and the old name can be forgotten in one click
      if (lost.length) {
        const unused = item.type === 'asset' && lost.every((path) => path === item.look_image);
        panel.append(h('div', {class: 'note warning'},
          h('div', {}, `${t(unused ? 'Its old picture alone is not in the scene folder any more. Its 3D model does not need it: if the model looks right, there is nothing to do.' : 'Its picture is not in the scene folder any more, so the set draws it without it. Make it again (Draw it alone, Texture or Picture on the face).')} `, h('span', {class: 'muted small'}, lost.join(', '))),
          h('button', {class: 'plain small', type: 'button', title: t('The object stops pointing to the missing file. Nothing else changes'),
            onclick: () => { changeObject(item, Object.fromEntries([['look_image', 'surface_texture', 'texture']].flat().filter((key) => lost.includes(item[key])).map((key) => [key, '']))); renderInspector(); }},
            t('Forget it'))));
      }
    }
    // v90: the picture on a flat thing's face (a painting's canvas, a screen, a door's leaf, a wardrobe's front), from any photo: four
    // corners marked with Lines straighten it into the face's proportions, so the drawing fits the shape
    const faceShape = shapeFor(item);
    const face = ['picture', 'tv', 'door', 'wardrobe'].includes(faceShape) ? faceFor(faceShape, item.size || {w: 1, h: 1, d: 0.05}, item.style || {}) : null;
    if (face) {
      const label = {picture: t('Canvas picture'), tv: t('Screen picture'), door: t('Door picture'), wardrobe: t('Front picture')}[faceShape];
      const pickFace = async () => {
        let photos = [];
        try { photos = (await api.stylePhotos(state.scene.id)).photos || []; } catch { /* own photo only */ }
        const panel = photoPicker({name: item.name, hint: item.shape || '', objectId: item.id, photos, onCancel: closeDialog,
          title: t('The picture for {name}: choose a photo and mark its four corners with Lines (it is straightened into the shape of {name}), or a box.', {name: item.name}),
          onUse: async (photo, picked) => {
            const result = await api.facePicture(state.scene.id, item.id, photo, picked, face.w / face.h);
            changeObject(item, {texture: result.texture});
            closeDialog();
            renderInspector();
            toast(result.straightened ? t('Straightened and put on it.') : t('Put on it.'));
          }});
        const dialog = openDialog(h('h3', {}, label), panel);
        dialog.classList.add('wide');
        dialog.addEventListener('close', () => dialog.classList.remove('wide'), {once: true});
      };
      const uploadFace = h('label', {class: 'plain small upload'}, t('Upload'), h('input', {type: 'file', accept: 'image/png,image/jpeg,image/webp', hidden: true, onchange: async (event) => {
        const file = event.target.files[0];
        event.target.value = '';
        if (!file) return;
        try { const result = await api.faceUpload(state.scene.id, item.id, file); changeObject(item, {texture: result.texture}); renderInspector(); } catch (error) { fail(error); }
      }}));
      panel.append(fieldRow(label, h('div', {class: 'texture-row'},
        item.texture ? h('img', {class: 'texture-thumb', src: api.fileUrl(state.scene.id, item.texture), alt: ''}) : null,
        h('button', {class: 'plain small', type: 'button', onclick: () => pickFace().catch(fail)}, t('Crop a photo')), uploadFace,
        item.texture ? h('button', {class: 'plain small', type: 'button', onclick: () => { changeObject(item, {texture: ''}); renderInspector(); }}, t('Remove')) : null),
        t('Mark the four corners with Lines: it is straightened to fit. Seen with Photo colours on')));
    }
    // v73: its material from a photo (texture), all over it in the set; the colour becomes the texture's average
    if (!['figure', 'camera', 'scan'].includes(item.type)) {
      const pickTexture = async () => {
        let photos = [];
        try { photos = (await api.stylePhotos(state.scene.id)).photos || []; } catch { /* own photo only */ }
        const panel = photoPicker({name: item.name, hint: item.shape || '', objectId: item.id, photos, onCancel: closeDialog,
          title: t('A texture for {name}: choose a photo (or upload one of yours) and mark the piece you want, a box, lines or freehand. It is used as it is.', {name: item.name}),
          onUse: async (photo, picked) => {
            await serverChange(() => api.cropPicture(state.scene.id, item.id, photo, {...picked, as_texture: true}));
            closeDialog();
            renderInspector();
            toast(t('Its texture is on it in the set: update the textures before Texture + realism.'));
          }});
        const dialog = openDialog(h('h3', {}, t('Texture of {name}', {name: item.name})), panel);
        dialog.classList.add('wide');
        dialog.addEventListener('close', () => dialog.classList.remove('wide'), {once: true});
      };
      const upload = h('label', {class: 'plain small upload'}, t('Upload'), h('input', {type: 'file', accept: 'image/png,image/jpeg,image/webp', hidden: true, onchange: async (event) => {
        const file = event.target.files[0];
        event.target.value = '';
        if (!file) return;
        try { await serverChange(() => api.uploadTexture(state.scene.id, item.id, file)); renderInspector(); } catch (error) { fail(error); }
      }}));
      panel.append(fieldRow(t('Texture'), h('div', {class: 'texture-row'},
        item.surface_texture ? h('img', {class: 'texture-thumb', src: api.fileUrl(state.scene.id, item.surface_texture), alt: ''}) : null,
        h('button', {class: 'plain small', type: 'button', onclick: () => pickTexture().catch(fail)}, t('Crop a photo')), upload,
        item.surface_texture ? h('button', {class: 'plain small', type: 'button', onclick: () => { changeObject(item, {surface_texture: ''}); renderInspector(); }}, t('Remove')) : null),
        state.scene.lighting?.photo_colors === false ? t('Seen with Photo colours on') : t('Its material from a photo, all over it: the captures and Texture + realism show it')));
      if (item.surface_texture) {
        panel.append(fieldRow(t('Texture size'), slider(item.surface_tile || 0.6, 0.1, 3, 0.05, (value, final) => changeObject(item, {surface_tile: value}, final), t('metres for one repeat'))));
      }
    }
    // v72: how it really is, in words (in English for the models): the review's text is kept here, and every method uses it
    if (!['figure', 'camera', 'scan'].includes(item.type)) {
      panel.append(fieldRow(t('How it is'), textInput(item.description || '', (value) => changeObject(item, {description: value}), {multiline: true,
        placeholder: t('In English, e.g. a black leather pouf')}), t('Used by every realistic method and the review')));
    }
    panel.append(fieldRow(t('Scale'), vectorInput(item.scale, (value, final) => changeObject(item, {scale: value.map((number) => Math.max(0.001, number))}, final), {step: 0.05, min: 0.001})));
  }
  if (item.type === 'asset') renderAssetFields(panel, item);
  if (item.type === 'scan') renderScanFields(panel, item);
  if (item.type !== 'figure' && item.type !== 'scan') panel.append(studioRow(item));  // v310
  const flags = h('div', {class: 'actions'},
    h('label', {class: 'check'}, h('input', {type: 'checkbox', checked: item.locked, onchange: (event) => { changeObject(item, {locked: event.target.checked}); stage.attachTransform(); }}), t('Locked')),
    item.type !== 'figure' ? h('label', {class: 'check', title: t('Shown while editing, left out of captured frames')}, h('input', {type: 'checkbox', checked: item.hidden_in_frames, onchange: (event) => changeObject(item, {hidden_in_frames: event.target.checked})}), t('Hide in frames')) : null);
  panel.append(flags);
  panel.append(h('div', {class: 'actions'}, h('button', {class: 'plain', onclick: () => stage.focusSelection()}, t('Focus')), h('button', {class: 'plain', onclick: duplicateSelection}, t('Duplicate')), h('button', {class: 'plain danger', onclick: removeSelection}, t('Delete'))));
}

// v314: a figure moves like the person of a video, with its own body (SAM 3D Body, then motionclip.py). It moves in «Moving shot»; in the set it
// shows the moment chosen here.
const motionClips = new Map();
function motionClip(path) {
  const key = `${state.scene.id}/${path}`;
  if (!motionClips.has(key)) motionClips.set(key, fetch(api.fileUrl(state.scene.id, path)).then((answer) => {
    if (!answer.ok) throw new Error(t('The motion of the figure is no longer there.'));
    return answer.json();
  }).catch((error) => { motionClips.delete(key); throw error; }));
  return motionClips.get(key);
}

// v318 (the user: «the face does not move, it only takes the face of the video»): the movement seen in the set itself, without a moving shot.
// Only what is drawn changes: the scene and its undo stay as they were
let playing = null;
function playButton(item) {
  const label = () => (playing?.id === item.id ? t('■ Stop') : t('▶ See it move'));
  const button = h('button', {class: 'primary small', type: 'button', onclick: async () => {
    if (playing?.id === item.id) { playing.stop = true; return; }
    if (playing) playing.stop = true;
    const run = playing = {id: item.id, stop: false}, scene = state.scene.id;
    button.textContent = label();
    try {
      const clips = new Map();
      for (const path of [item.moves, item.face_moves].filter(Boolean)) clips.set(path, await motionClip(path));
      const together = item.face_moves && item.face_moves_body && item.moves;
      const body = item.moves ? ((item.moves_to || item.moves_length || 0) - (item.moves_from || 0)) / (item.moves_speed || 1) : 0;
      const face = item.face_moves && !together ? (item.face_moves_length || 0) - (item.face_moves_from || 0) : 0;
      const count = Math.max(3, Math.round(Math.max(body, face, 0.2) * FPS) + 1);
      const camera = {position: [0, 1, 5], target: [0, 1, 0], lens: 35}, key = {objects: [clone(item)], camera};
      const path = shotPath([key, key], count, {clips}), began = performance.now();
      for (;;) {
        const frame = Math.floor((performance.now() - began) / 1000 * FPS);
        if (run.stop || frame >= count || state.scene?.id !== scene || findObject(item.id) !== item || !button.isConnected || $('#dialog').open) break;
        stage.updateObject(path.at(frame).objects[0]);
        await stage.objects.get(item.id)?.ready;
        stage.requestRender();
        await new Promise((resolve) => requestAnimationFrame(resolve));
      }
    } catch (error) { fail(error); } finally {
      if (playing === run) playing = null;
      const now = state.scene?.id === scene && findObject(item.id);
      if (now) stage.updateObject(now, true);
      button.textContent = label();
    }
  }}, label());
  return button;
}

function renderMovesFields(panel, item) {
  panel.append(fieldRow(t('Move like in a video'), h('div', {class: 'actions', style: 'justify-content:flex-start'},
    h('button', {class: 'plain small', type: 'button', onclick: () => movesDialog(item)}, item.moves ? t('Another video…') : t('Choose a video…')),
    h('button', {class: 'plain small', type: 'button', onclick: () => describeMoveDialog(item)}, t('Say it in words…')),
    item.moves_video && item.moves ? h('button', {class: 'plain small', type: 'button', title: t('The video this movement was read from'), onclick: () => openDialog(h('h3', {}, item.moves_name || t('Motion')),
      h('video', {src: api.fileUrl(state.scene.id, item.moves_video), controls: true, autoplay: true, loop: true, muted: true, style: 'width:100%;max-height:60vh;background:#000'}), h('div', {class: 'buttons'}, h('button', {class: 'plain', type: 'button', onclick: closeDialog}, t('Close'))))}, t('Its video')) : null,
    item.moves ? playButton(item) : null,
    item.moves ? h('button', {class: 'plain small', type: 'button', onclick: () => { changeObject(item, {moves: ''}); renderInspector(); }}, t('Take it away')) : null),
    item.moves ? t('In the set it stands still at one moment: see it move here, or film it with «Moving shot»') : t('The figure copies what the person of a video does, with its own body')));
  if (!item.moves) return;
  const length = item.moves_length || 0;
  const show = async (moment, final) => {
    try {
      const clip = await motionClip(item.moves);
      const now = clipMoment(clip, {...item, moves_from: 0, moves_to: length, moves_loop: false, moves_speed: 1}, moment);
      changeObject(item, {moves_at: moment, pose: 'stand', joints: now.joints, lift: round(now.lift, 3)}, final);
    } catch (error) { fail(error); }
  };
  panel.append(h('p', {class: 'note'}, `${item.moves_name || t('Motion')} · ${length.toFixed(1)} s`),
    fieldRow(t('Moment'), slider(item.moves_at || 0, 0, Math.max(0.05, length), 0.04, show, t('seconds'))),
    fieldRow(t('From second'), slider(item.moves_from || 0, 0, length, 0.04, (value, final) => changeObject(item, {moves_from: Math.min(value, (item.moves_to || length) - 0.1)}, final))),
    fieldRow(t('To second'), slider(item.moves_to || length, 0, length, 0.04, (value, final) => changeObject(item, {moves_to: Math.max(value, (item.moves_from || 0) + 0.1)}, final))),
    fieldRow(t('Speed'), slider(item.moves_speed || 1, 0.25, 3, 0.05, (value, final) => changeObject(item, {moves_speed: value}, final), '×')),
    h('div', {class: 'actions', style: 'justify-content:flex-start;flex-wrap:wrap'},
      h('label', {class: 'check', title: t('The part between those seconds, again and again')}, h('input', {type: 'checkbox', checked: Boolean(item.moves_loop), onchange: (event) => changeObject(item, {moves_loop: event.target.checked})}), t('Repeat it')),
      h('label', {class: 'check', title: t('Off: it moves without leaving its place (a treadmill, dancing on the spot)')}, h('input', {type: 'checkbox', checked: item.moves_travel !== false, onchange: (event) => changeObject(item, {moves_travel: event.target.checked})}), t('It goes over the floor'))));
}

// v315: the face too, read by MediaPipe here in the page (face.js), on GNM's face
const dressedFor = (item) => (item.outfit && Object.keys(item.outfit).length ? {} : {outfit: {top: 'tshirt', bottom: 'trousers', shoes: true, hair: item.body === 'woman' || item.girl ? 'long' : 'short'}});
async function faceOfVideo(video, item, {start, seconds, who, calm, mirror, name, status, dialog, body}) {
  const scene = state.scene.id;
  let closed = false;
  dialog?.addEventListener('close', () => { closed = true; }, {once: true});
  const clip = await readFace(video, {modelUrl: api.faceModelUrl, start, seconds, who, calm, mirror, stopped: () => closed,
    onProgress: (done, count) => { status.textContent = count ? t('Reading the face: {done} of {count}', {done, count}) : t('Loading the face reader (the first time it downloads 4 MB)…'); }});
  if (!clip || closed || state.scene.id !== scene) return false;
  const kept = await api.keepFaceMoves(scene, clip);
  const now = findObject(item.id);
  if (!now) return false;
  changeObject(now, {...kept, face_moves_name: name.replace(/\.[^.]+$/, '').slice(0, 60), face_moves_from: 0, face_moves_at: 0, face_acting: '', face_moves_strength: 1, face_moves_head: true, face_moves_body: body,
    face_shape: faceMoment(clip, 0).shape, human: true, gnm: true, plain: false, ...(now.human ? {} : dressedFor(now))});
  await save();
  if (clip.found < clip.looked * 0.7) toast(t('In some moments the face was not seen: there it goes from one expression to the next.'), 'error');
  return true;
}

// v320 (the user: «no way for the face to be realistic like the photo you want?»): the person's real photo making the face the figure makes,
// beside the set. LivePortrait moves the photo itself: its skin and features stay
const acting = {on: false, node: null, shown: '', asked: 0, timer: null, url: ''};
try { acting.on = localStorage.getItem('previs3d:acting') === '1'; } catch { /* off */ }
function setActing(on) {
  acting.on = on;
  try { localStorage.setItem('previs3d:acting', on ? '1' : '0'); } catch { /* not kept */ }
  renderInspector();
}
function hideActing() {
  acting.asked++;
  clearTimeout(acting.timer);
  acting.node?.remove();
  Object.assign(acting, {node: null, shown: ''});
}
function renderActing() {
  const item = state.scene && findSelection();
  if (!acting.on || item?.type !== 'figure' || !(item.face_photo || item.photo) || !state.status?.liveportrait) { hideActing(); return; }
  if (!acting.node) {
    acting.picture = h('img', {alt: t('The photo with the face of the figure')});
    acting.video = h('video', {loop: true, muted: true, playsinline: true, hidden: true});
    acting.note = h('p', {class: 'note'});
    acting.buttons = h('div', {class: 'actions'});
    acting.node = h('div', {class: 'acting-panel'}, h('div', {class: 'acting-head'}, h('b', {}, t('The photo acts')), h('button', {type: 'button', class: 'plain small', title: t('Close'), onclick: () => setActing(false)}, '✕')),
      acting.picture, acting.video, acting.note, acting.buttons);
    $('#viewport').append(acting.node);
  }
  const moment = item.face_moves && item.face_shape && Object.keys(item.face_shape).length ? item.face_moves_at || 0 : null;
  const films = item.face_moves && item.face_acting;
  const showVideo = (on) => {
    acting.video.hidden = !on;
    acting.picture.hidden = on;
    if (on) { const src = api.fileUrl(state.scene.id, item.face_acting); if (!acting.video.src.endsWith(src)) acting.video.src = src; acting.video.currentTime = 0; acting.video.play().catch(() => {}); } else acting.video.pause();
  };
  const making = state.jobs.some((job) => job.kind === 'acting' && ['queued', 'running'].includes(job.status));
  acting.buttons.replaceChildren(...[
    films ? h('button', {type: 'button', class: 'plain small', onclick: () => showVideo(acting.video.hidden)}, t('▶ Video / still')) : null,
    item.face_moves ? h('button', {type: 'button', class: films ? 'plain small' : 'primary small', disabled: making, title: t('The photo does the whole of your video'), onclick: async () => {
      try { await save(); state.jobs.push(await api.photoActs(state.scene.id, item.id)); renderJobs(); pollJobs(); renderActing(); } catch (error) { fail(error); }
    }}, making ? t('Acting…') : films ? t('Make it act again') : t('Make it act the video')) : null,
    h('button', {type: 'button', class: 'plain small', title: t('The realistic picture and the drawing will take this very face. The photo before it can be put back'), onclick: async (event) => {
      event.currentTarget.disabled = true;
      try {
        await save();
        const kept = await api.keepPhotoFace(state.scene.id, item.id, moment);
        changeObject(item, {[item.face_photo ? 'face_photo' : 'photo']: kept.photo, photo_before: item.photo_before || item.face_photo || item.photo, expression: item.expression});
        setActing(false);  // that photo already has the expression: moved again it would have it twice
        toast(t('This face is now the photo of {name}.', {name: item.name}));
      } catch (error) { fail(error); renderActing(); }
    }}, t('Use this face for the picture'))].filter(Boolean));
  const shown = JSON.stringify([state.scene.id, item.id, item.face_photo || item.photo, moment === null ? item.expression || '' : [item.face_moves, moment, item.face_moves_strength, item.face_moves_head]]);
  if (shown === acting.shown) return;
  acting.shown = shown;
  showVideo(false);
  clearTimeout(acting.timer);
  const number = ++acting.asked, scene = state.scene.id;
  acting.note.textContent = t('Posing the photo…');
  acting.timer = setTimeout(async () => {
    try {
      await save();  // the server looks at the figure as it is kept
      const blob = await api.photoFace(scene, item.id, moment);
      if (number !== acting.asked || !acting.node) return;
      if (acting.url) URL.revokeObjectURL(acting.url);
      acting.picture.src = acting.url = URL.createObjectURL(blob);
      acting.note.textContent = moment === null && item.expression && !EXPRESSIONS[item.expression] ? t('An expression in your own words cannot be shown here: choose one of the buttons.') : t('From the angle of the photo. The final picture can still change a little.');
    } catch (error) { if (number === acting.asked && acting.node) { acting.note.textContent = t(error.message); acting.shown = ''; } }
  }, 250);
}

function renderActingFields(panel, item) {
  const ready = state.status?.liveportrait, loading = state.jobs.some((job) => job.label === 'LivePortrait' && ['queued', 'running'].includes(job.status));
  panel.append(fieldRow(t('With the real photo'), h('div', {class: 'actions', style: 'justify-content:flex-start'},
    !ready ? h('button', {class: 'plain small', type: 'button', disabled: loading, onclick: async () => {
      try { state.jobs.push(await api.installLiveportrait(state.scene.id)); renderJobs(); pollJobs(); renderInspector(); } catch (error) { fail(error); }
    }}, loading ? t('Downloading {name}…', {name: 'LivePortrait'}) : t('Download LivePortrait')) : null,
    ready && (item.face_photo || item.photo) ? h('button', {class: acting.on ? 'primary small' : 'plain small', type: 'button', onclick: () => setActing(!acting.on)}, acting.on ? t('Hide it') : t('See it on the photo')) : null,
    ready && !item.face_photo && !item.photo ? h('span', {class: 'note'}, t('Give it a real photo first, in «Who it is»')) : null,
    item.photo_before ? h('button', {class: 'plain small', type: 'button', onclick: () => { changeObject(item, {[item.face_photo ? 'face_photo' : 'photo']: item.photo_before, photo_before: ''}); renderInspector(); }}, t('Put the first photo back')) : null),
    !ready ? t('To see the real photo of the person make this face (downloaded once)') : item.face_photo || item.photo ? t('The real photo of the person makes this face, beside the set') : t('Give it a real photo first, in «Who it is»')));
}

function renderFaceMovesFields(panel, item) {
  panel.append(fieldRow(t('The face of a video'), h('div', {class: 'actions', style: 'justify-content:flex-start'},
    h('button', {class: 'plain small', type: 'button', disabled: !!item.model, onclick: () => faceMovesDialog(item)}, item.face_moves ? t('Another video…') : t('Choose a video…')),
    item.face_moves && !item.moves ? playButton(item) : null,
    item.face_moves ? h('button', {class: 'plain small', type: 'button', onclick: () => { changeObject(item, {face_moves: '', face_shape: {}}); renderInspector(); }}, t('Take it away')) : null),
    item.model ? t('A character made from photos cannot move its face') : item.face_moves ? t('In the set it stands still at one moment: see it move here, or film it with «Moving shot»') : t('Expressions, lips, eyes and head of someone who talks or acts to the camera')));
  if (!item.face_moves) return;
  const length = item.face_moves_length || 0, together = item.face_moves_body && item.moves;
  const show = async (moment, final) => {
    try { changeObject(item, {face_moves_at: moment, face_shape: faceMoment(await motionClip(item.face_moves), moment, item.face_moves_strength ?? 1).shape}, final); } catch (error) { fail(error); }
  };
  panel.append(h('p', {class: 'note'}, `${item.face_moves_name || t('Motion')} · ${length.toFixed(1)} s${together ? ` · ${t('together with the body')}` : ''}`),
    fieldRow(t('Moment'), slider(item.face_moves_at || 0, 0, Math.max(0.05, length), 0.04, show, t('seconds'))),
    ...(together ? [] : [fieldRow(t('From second'), slider(item.face_moves_from || 0, 0, length, 0.04, (value, final) => changeObject(item, {face_moves_from: value}, final)))]),
    fieldRow(t('Expression strength'), slider(item.face_moves_strength ?? 1, 0, 2, 0.05, async (value, final) => {
      changeObject(item, {face_moves_strength: value}, final);
      await show(item.face_moves_at || 0, final);
    }, '×')),
    ...(together ? [] : [h('label', {class: 'check'}, h('input', {type: 'checkbox', checked: item.face_moves_head !== false, onchange: (event) => changeObject(item, {face_moves_head: event.target.checked})}), t('The head too'))]));
}

function faceMovesDialog(item) {
  const video = h('video', {controls: true, muted: true, playsinline: true, hidden: true, style: 'width:100%;max-height:300px;border-radius:4px;background:#000'});
  let start = 0, seconds = 5, calm = 1;
  const parts = h('div', {}), status = h('p', {class: 'note'}, t('It is read here, in the browser: the video is not sent anywhere.'));
  const file = h('input', {type: 'file', accept: 'video/*', onchange: () => {
    if (!file.files?.[0]) return;
    video.src = URL.createObjectURL(file.files[0]);
    video.hidden = false;
  }});
  video.addEventListener('loadedmetadata', () => {
    const length = Number.isFinite(video.duration) ? video.duration : 60;
    start = 0;
    seconds = Math.min(10, length);
    parts.replaceChildren(
      fieldRow(t('Begins at'), slider(0, 0, Math.max(0.1, round(length - 0.5, 1)), 0.1, (value) => { start = value; video.currentTime = value; }, t('seconds'))),
      fieldRow(t('Lasts'), slider(seconds, 0.5, Math.min(60, Math.max(0.6, round(length, 1))), 0.1, (value) => { seconds = value; }, t('seconds'))));
  });
  const who = h('select', {}, h('option', {value: 0}, t('The largest one')), [1, 2, 3, 4].map((number) => h('option', {value: number}, t('Number {n} from the left, when it begins', {n: number}))));
  const mirror = h('input', {type: 'checkbox'});
  openDialog(h('h3', {}, t('The face of a video: {name}', {name: item.name})),
    h('p', {class: 'note'}, t('Best close and from the front, with even light. You can record yourself with the phone acting the scene.')),
    fieldRow(t('Video'), file), video, parts, fieldRow(t('Which person'), who),
    h('label', {class: 'check'}, mirror, t('It is a mirrored selfie: swap left and right')),
    fieldRow(t('Take out the shaking'), slider(1, 0, 3, 0.1, (value) => { calm = value; })), status,
    item.human && item.gnm ? null : h('p', {class: 'note'}, t('The figure will take the realistic body whose face moves.')),
    h('div', {class: 'buttons'}, h('button', {class: 'plain', type: 'button', onclick: closeDialog}, t('Cancel')), h('button', {class: 'primary', type: 'button', onclick: async (event) => {
      if (!file.files?.[0]) { toast(t('Choose the video first.'), 'error'); return; }
      const button = event.currentTarget;
      button.disabled = true;
      try {
        if (await faceOfVideo(video, item, {start, seconds, who: +who.value, calm, mirror: mirror.checked, name: file.files[0].name, status, dialog: button.closest('dialog'), body: false})) {
          closeDialog();
          renderInspector();
          toast(t('The face is ready: press «See it move». To film it, capture a close frame and open «Moving shot».'));
        }
      } catch (error) { fail(error); status.textContent = ''; button.disabled = false; }
    }}, t('Read the face'))));
}

// v321: the movement said in words: H3 makes a plain video of it, and the figure copies it
function describeMoveDialog(item) {
  const text = h('textarea', {class: 'field', style: 'min-height:80px', placeholder: t('E.g. walks three steps, stops, looks behind and starts running')});
  const chips = h('div', {class: 'chips'}, [t('Walks calmly forward'), t('Sits down on the floor and gets up again'), t('Dances salsa on the spot'), t('Greets with one hand, then crosses the arms'), t('Throws two punches and a kick')]
    .map((idea) => h('button', {type: 'button', onclick: () => { text.value = idea; }}, idea)));
  let seconds = 5, rate = 8;
  const cost = h('p', {class: 'note'});
  const tell = () => { cost.textContent = t('First H3 makes a small video of it; then {count} of its pictures are read.', {count: Math.round(seconds * rate)}); };
  const often = h('select', {onchange: () => { rate = +often.value; tell(); }}, [[5, t('5 a second: calm movements')], [8, t('8 a second: walking, gestures')], [12, t('12 a second: running, dancing')], [24, t('24 a second: kicks and spins (slow)')]]
    .map(([value, label]) => h('option', {value, selected: value === rate}, label)));
  const view = h('select', {}, [['three', t('Three-quarters (reads best)')], ['front', t('From the front')], ['side', t('From the side')]].map(([value, label]) => h('option', {value}, label)));
  const quick = h('input', {type: 'checkbox'});
  tell();
  openDialog(h('h3', {}, t('Say how {name} moves', {name: item.name})), text, chips,
    fieldRow(t('Lasts'), slider(5, 4.5, 15, 0.5, (value) => { seconds = value; tell(); }, t('seconds'))), fieldRow(t('Read'), often), fieldRow(t('Seen'), view),
    h('label', {class: 'check', title: t('The video is made at half speed, so that arms and legs come out whole, and the figure does it at normal speed: it lasts half as long')}, quick, t('Quick action: make it in slow motion')), cost,
    h('div', {class: 'buttons'}, h('button', {class: 'plain', type: 'button', onclick: closeDialog}, t('Cancel')), h('button', {class: 'primary', type: 'button', onclick: async (event) => {
      if (text.value.trim().length < 3) { toast(t('Say what the person does.'), 'error'); return; }
      const button = event.currentTarget;
      button.disabled = true;
      try {
        await save();
        state.jobs.push(await api.describedMove(state.scene.id, item.id, {text: text.value.trim(), seconds, rate, view: view.value, quick: quick.checked}));
        closeDialog();
        renderJobs();
        pollJobs();
        toast(t('Making the movement: it is done in the background.'));
      } catch (error) { fail(error); button.disabled = false; }
    }}, t('Make the movement'))));
}

function movesDialog(item) {
  const video = h('video', {controls: true, muted: true, playsinline: true, hidden: true, style: 'width:100%;max-height:300px;border-radius:4px;background:#000'});
  let start = 0, seconds = 5, rate = 8;
  const cost = h('p', {class: 'note'});
  const tell = () => { cost.textContent = t('{count} pictures will be read, one by one. The first time, WanGP downloads SAM 3D Body.', {count: Math.round(seconds * rate)}); };
  const parts = h('div', {});
  const file = h('input', {type: 'file', accept: 'video/*', onchange: () => {
    const chosen = file.files?.[0];
    if (!chosen) return;
    video.src = URL.createObjectURL(chosen);
    video.hidden = false;
  }});
  video.addEventListener('loadedmetadata', () => {
    const length = Number.isFinite(video.duration) ? video.duration : 60;
    start = 0;
    seconds = Math.min(5, length);
    parts.replaceChildren(
      fieldRow(t('Begins at'), slider(0, 0, Math.max(0.1, round(length - 0.5, 1)), 0.1, (value) => { start = value; video.currentTime = value; }, t('seconds'))),
      fieldRow(t('Lasts'), slider(seconds, 0.5, Math.min(20, Math.max(0.6, round(length, 1))), 0.1, (value) => { seconds = value; tell(); }, t('seconds'))));
    tell();
  });
  const often = h('select', {onchange: () => { rate = +often.value; tell(); }}, [[5, t('5 a second: calm movements')], [8, t('8 a second: walking, gestures')], [12, t('12 a second: running, dancing')], [24, t('24 a second: kicks and spins (slow)')]]
    .map(([value, label]) => h('option', {value, selected: value === rate}, label)));
  const who = h('select', {}, h('option', {value: 0}, t('The largest one')), [1, 2, 3, 4].map((number) => h('option', {value: number}, t('Number {n} from the left, when it begins', {n: number}))));
  let calm = 1;
  const face = h('input', {type: 'checkbox', disabled: !!item.model});
  tell();
  openDialog(h('h3', {}, t('Move like in a video: {name}', {name: item.name})),
    h('p', {class: 'note'}, t('One person, whole body in view, the camera still and no cuts: so it reads best. A video from your phone is fine.')),
    fieldRow(t('Video'), file), video, parts, fieldRow(t('Read'), often), fieldRow(t('Which person'), who),
    fieldRow(t('Take out the shaking'), slider(1, 0, 3, 0.1, (value) => { calm = value; }), t('More: smoother, but quick movements lose strength')),
    h('label', {class: 'check', title: item.model ? t('A character made from photos cannot move its face') : t('It needs the face to be seen: in a video of the whole body it is small')}, face, t('Its face too')), cost,
    h('div', {class: 'buttons'}, h('button', {class: 'plain', type: 'button', onclick: closeDialog}, t('Cancel')), h('button', {class: 'primary', type: 'button', onclick: async (event) => {
      if (!file.files?.[0]) { toast(t('Choose the video first.'), 'error'); return; }
      const button = event.currentTarget;
      button.disabled = true;
      try {
        if (face.checked) {
          const read = await faceOfVideo(video, item, {start, seconds, who: +who.value, calm, mirror: false, name: file.files[0].name, status: cost, dialog: button.closest('dialog'), body: true}).catch((error) => {
            toast(`${t(error.message)} ${t('The body is read all the same.')}`, 'error');  // no face seen: the body's movement does not need it
            return true;
          });
          if (!read) return;
        }
        await save();
        const job = await api.moveLikeVideo(state.scene.id, item.id, {video: file.files[0], start: String(start), seconds: String(seconds), rate: String(rate), person: who.value, calm: String(calm)});
        state.jobs.push(job);
        closeDialog();
        renderJobs();
        pollJobs();
        toast(t('Reading the movement: it is done in the background.'));
      } catch (error) { fail(error); button.disabled = false; }
    }}, t('Read the movement'))));
}

// v326 (the user: «where is this menu?»): a person who does not exist, all in one window: how they are, their face and body, and the two turns
function inventDialog(first) {
  const id = first.id, look = h('textarea', {class: 'field', style: 'min-height:54px', placeholder: t('E.g. 25 years old, dark skin, curly shoulder-length hair, freckles, a small nose')});
  const clothes = h('textarea', {class: 'field', style: 'min-height:40px', placeholder: t('E.g. a white shirt, jeans and trainers')});
  look.value = first.description || '';
  clothes.value = first.clothes || '';
  const pictures = h('div', {class: 'invented-pictures'}), status = h('p', {class: 'note'});
  const busy = {what: ''};
  const run = async (what, start, done) => {
    busy.what = what;
    draw();
    try {
      await save();
      const job = await start();
      state.jobs.push(job);
      renderJobs();
      pollJobs();
      const ended = await waitForJob(job.id);
      if (ended.status !== 'done') throw new Error(ended.error || t('It could not be made.'));
      await done(ended.result);
    } catch (error) { fail(error); }
    busy.what = '';
    draw();
  };
  const turn = (part) => run(part === 'face' ? t('Turning the face: a few minutes…') : t('Turning the body: a few minutes…'), () => api.inventedTurn(state.scene.id, id, part), (result) => {
    const item = findObject(id);
    if (item) changeObject(item, {invented: {...item.invented, [`${part}_turn`]: result.video}});
    if (result.back_and_forth) toast(t('The video turned back halfway instead of going all the way round: make it again.'), 'error');
  });
  const draw = () => {
    const item = findObject(id), made = item?.invented || {}, off = Boolean(busy.what);
    const url = (path) => api.fileUrl(state.scene.id, path);
    status.textContent = busy.what;
    pictures.replaceChildren(...[
      made.portrait ? h('figure', {}, h('img', {src: url(made.portrait), alt: t('Face')}), h('figcaption', {}, t('Face'))) : null,
      made.body ? h('figure', {}, h('img', {src: url(made.body), alt: t('Body')}), h('figcaption', {}, t('Body'))) : null,
      ...[['face', t('Turn of the face')], ['body', t('Turn of the body')]].map(([part, label]) => (made[part === 'face' ? 'portrait' : 'body'] ? h('figure', {},
        made[`${part}_turn`] ? h('video', {src: url(made[`${part}_turn`]), autoplay: true, loop: true, muted: true, playsinline: true}) : h('div', {class: 'nobody'}, '↻'),
        h('figcaption', {}, h('button', {type: 'button', class: made[`${part}_turn`] ? 'plain small' : 'primary small', disabled: off, onclick: () => turn(part)}, made[`${part}_turn`] ? `${label} ↻` : label))) : null))].filter(Boolean));
    go.disabled = off;
    go.textContent = made.portrait ? t('Invent someone else') : t('Invent them');
    zip.hidden = !made.portrait;
  };
  const go = h('button', {class: 'primary', type: 'button', onclick: () => {
    const item = findObject(id);
    if (item.photo && !invented(item) && !window.confirm(t('The photo of {name} will be changed for the invented person. Go on?', {name: item.name}))) return;
    if (look.value.trim() !== (item.description || '') || clothes.value.trim() !== (item.clothes || '')) changeObject(item, {description: look.value.trim(), clothes: clothes.value.trim()});
    run(t('Inventing the person: first the face, then the whole body…'), () => api.inventPerson(state.scene.id, id, look.value.trim(), clothes.value.trim()), (result) => { const now = findObject(id); if (now) changeObject(now, result.change); });
  }});
  const zip = h('button', {class: 'plain', type: 'button', onclick: () => { const link = h('a', {href: api.inventedZip(state.scene.id, id), download: ''}); document.body.append(link); link.click(); link.remove(); }}, t('Download it all (zip)'));
  openDialog(h('h3', {}, t('Invent someone: {name}', {name: first.name})), h('p', {class: 'note'}, t('A realistic person who does not exist, for this figure. Man, woman, age and hair are the ones of «Body and clothes»; the rest, say it here.')),
    fieldRow(t('How they are'), look), fieldRow(t('What they wear'), clothes), pictures, status,
    h('div', {class: 'buttons'}, h('button', {class: 'plain', type: 'button', onclick: () => { closeDialog(); renderInspector(); }}, t('Close')), zip, go)).classList.add('wide');
  draw();
}

// v319: so many options, in five tabs; the one open stays open for the next figure too
const FIGURE_TABS = () => ({who: t('Who it is'), body: t('Body and clothes'), pose: t('Pose and place'), face: t('Face'), moves: t('Movement')});
try { state.figureTab = localStorage.getItem('previs3d:figure-tab') || 'who'; } catch { state.figureTab = 'who'; }
function renderFigureFields(panel, item, place) {
  if (!FIGURE_TABS()[state.figureTab]) state.figureTab = 'who';
  const who = h('div'), body = h('div'), pose = h('div'), face = h('div'), moves = h('div');
  const marks = {face: item.face_moves, moves: item.moves || item.animation};
  panel.append(h('div', {class: 'figure-tabs', role: 'tablist'}, Object.entries(FIGURE_TABS()).map(([key, label]) => h('button', {type: 'button', role: 'tab', 'aria-selected': String(state.figureTab === key), class: state.figureTab === key ? 'on' : '',
    onclick: () => { state.figureTab = key; try { localStorage.setItem('previs3d:figure-tab', key); } catch { /* not kept */ } renderInspector(); }}, label, marks[key] ? ' •' : ''))),
    {who, body, pose, face, moves}[state.figureTab]);
  body.append(fieldRow(t('Body'), h('div', {class: 'chips'}, BODIES.map((body) => h('button', {class: (item.body || 'man') === body ? 'on' : '', onclick: () => {
    // A new body keeps a height the user chose for it only when it suits; otherwise the body's usual height.
    const usual = Object.values(BODY_HEIGHTS).some((value) => Math.abs(value - item.height) < 0.011) || Math.abs(item.height - 1.75) < 0.011;
    changeObject(item, {body, ...(usual ? {height: BODY_HEIGHTS[body]} : {})});
    renderInspector();
  }}, BODY_LABELS[body])))));
  body.append(fieldRow(t('Height'), slider(item.height, 0.8, 2.3, 0.01, (value, final) => changeObject(item, {height: value}, final), t('metres'))));
  pose.append(fieldRow(t('Pose'), h('select', {onchange: (event) => {
    const chosen = event.target.value;
    const seat = chosen === 'sit' ? seatBeside(item) : null;  // v313: sitting beside a sofa is sitting on it, not in the air next to it
    const up = chosen !== 'sit' && item.pose === 'sit' ? {lift: 0} : {};
    changeObject(item, {pose: chosen, joints: {}, pose_photo: '', ...up, ...(seat || {})});
    if (seat) renderInspector();
  }},
    POSES.map((pose) => h('option', {value: pose, selected: pose === item.pose}, POSE_LABELS[pose])))));
  // v300: the poses you keep (as Dessindai's pose gallery, but yours), and the portrait studio
  pose.append(fieldRow(t('My poses'), h('div', {class: 'actions', style: 'justify-content:flex-start'},
    h('button', {class: 'plain small', type: 'button', onclick: (event) => myPosesMenu(event.currentTarget, item)}, t('Use one…')),
    h('button', {class: 'plain small', type: 'button', onclick: () => savePoseDialog(item)}, t('Keep this pose…'))),
    t('Poses you kept, for any figure of any set')));
  who.append(fieldRow(t('Invented person'), h('div', {class: 'actions', style: 'justify-content:flex-start'},
    h('button', {class: 'primary small', type: 'button', onclick: () => inventDialog(item)}, item.invented ? t('See them…') : t('Invent someone…'))),
    t('A realistic person who does not exist: face, body and their two turn videos')));
  who.append(fieldRow(t('Portrait studio'), h('div', {class: 'actions', style: 'justify-content:flex-start'},
    h('button', {class: 'plain small', type: 'button', onclick: () => studioDialog(item)}, t('Open the studio…'))),
    t('Alone on a backdrop: front, ¾, profile and back; clay, wireframe or skeleton; pictures to save')));
  pose.append(fieldRow(t('Off the floor'), slider(item.lift || 0, 0, 2, 0.01, (value, final) => changeObject(item, {lift: value}, final), t('metres, for jumps'))));
  const cast = (state.sr.production?.cast || []).filter((member) => !member.place);  // v311: a place plays nobody
  if (cast.length) {
    who.append(fieldRow(t('Played by'), h('select', {onchange: (event) => {
      const member = cast.find((entry) => entry.id === event.target.value);
      if (member) playAs(item, member); else changeObject(item, {cast: ''});
    }}, h('option', {value: ''}, t('Nobody from the cast')), cast.map((member) => h('option', {value: member.id, selected: member.id === item.cast}, member.name))), t('The figure becomes that person: name, photo and look')));
  }
  who.append(fieldRow(t('Looks'), textInput(item.description, (value) => changeObject(item, {description: value}), {multiline: true, placeholder: t('What the realistic picture should show: age, clothes, hair')})));
  // v214: a real photo of the person, given to the realistic picture as her
  const photoInput = h('input', {type: 'file', accept: 'image/*', hidden: true, onchange: async () => {
    const file = photoInput.files?.[0];
    if (!file) return;
    try { changeObject(item, {photo: (await api.uploadPlate(state.scene.id, file)).src, photo_before: '', invented: null}); renderInspector(); } catch (error) { fail(error); }
  }});
  who.append(fieldRow(t('Real photo'), h('div', {class: 'actions', style: 'justify-content:flex-start'},
    item.photo ? h('img', {src: api.fileUrl(state.scene.id, item.photo), alt: '', style: 'max-height:72px;border-radius:4px'}) : null, photoInput,
    h('button', {class: 'plain small', type: 'button', onclick: () => photoInput.click()}, item.photo ? t('Another…') : t('Choose…')),
    item.photo ? h('button', {class: 'plain small', type: 'button', onclick: () => { changeObject(item, {photo: '', photo_before: ''}); renderInspector(); }}, t('Remove')) : null),
    t('Given to the realistic picture as this person')));
  // v327 (the user: «I can choose a photo of the person and of the clothes: why not of the face?»)
  const faceInput = h('input', {type: 'file', accept: 'image/*', hidden: true, onchange: async () => {
    if (!faceInput.files?.[0]) return;
    try { changeObject(item, {face_photo: (await api.uploadPlate(state.scene.id, faceInput.files[0])).src, photo_before: ''}); renderInspector(); } catch (error) { fail(error); }
  }});
  who.append(fieldRow(t('Photo of the face'), h('div', {class: 'actions', style: 'justify-content:flex-start'},
    item.face_photo ? h('img', {src: api.fileUrl(state.scene.id, item.face_photo), alt: '', style: 'max-height:72px;border-radius:4px'}) : null, faceInput,
    h('button', {class: 'plain small', type: 'button', onclick: () => faceInput.click()}, item.face_photo ? t('Another…') : t('Choose…')),
    item.face_photo ? h('button', {class: 'plain small', type: 'button', onclick: () => { changeObject(item, {face_photo: '', photo_before: ''}); renderInspector(); }}, t('Remove')) : null),
    t('The face alone, large. For the drawn styles and «See it on the photo». Without it, the face is taken from the real photo')));
  // v299 (the user: «the face the right one, and the clothes the ones you want or the reference image's»): what the person wears, in words
  // or from a photo of the clothes, instead of the clothes of her own photo
  who.append(fieldRow(t('Clothes'), textInput(item.clothes || '', (value) => changeObject(item, {clothes: value, ...swimOutfit(item, value)}),
    {placeholder: t('E.g. a red bikini; a black suit and tie')}), item.photo ? t('Worn instead of the clothes of her photo; the face stays hers') : t('What she wears in the realistic picture')));
  const clothesInput = h('input', {type: 'file', accept: 'image/*', hidden: true, onchange: async () => {
    const file = clothesInput.files?.[0];
    if (!file) return;
    try { changeObject(item, {clothes_photo: (await api.uploadPlate(state.scene.id, file)).src}); renderInspector(); } catch (error) { fail(error); }
  }});
  who.append(fieldRow(t('Photo of the clothes'), h('div', {class: 'actions', style: 'justify-content:flex-start'},
    item.clothes_photo ? h('img', {src: api.fileUrl(state.scene.id, item.clothes_photo), alt: '', style: 'max-height:72px;border-radius:4px'}) : null, clothesInput,
    h('button', {class: 'plain small', type: 'button', onclick: () => clothesInput.click()}, item.clothes_photo ? t('Another…') : t('Choose…')),
    item.clothes_photo ? h('button', {class: 'plain small', type: 'button', onclick: () => { changeObject(item, {clothes_photo: ''}); renderInspector(); }}, t('Remove')) : null),
    item.photo ? t('The clothes alone, or someone wearing them: only the clothes are taken') : t('Needs a real photo of the person too: then she wears these clothes')));
  // v301 (the user, after PortraitOrbit): the face's expression (for the realistic picture: the 3D face does not move), where the eyes
  // look, and the head turned, nodded and tilted with sliders (the head joint: seen in the set and the studio)
  const expressionText = textInput(EXPRESSIONS[item.expression] ? '' : item.expression || '', (value) => changeObject(item, {expression: value}), {placeholder: t('Or in your words: a shy smile')});
  face.append(fieldRow(t('Expression'), h('div', {},
    h('div', {class: 'chips expressions'}, ...Object.keys(EXPRESSIONS).map((key) => h('button', {type: 'button', class: item.expression === key || (!item.expression && key === 'rest') ? 'on' : '',
      onclick: () => { changeObject(item, {expression: key === 'rest' ? '' : key, face_shape: {}}); renderInspector(); }}, EXPRESSION_LABELS()[key]))),
    expressionText), item.gnm ? t('In 3D (the GNM face) and in the realistic picture') : t('In the realistic picture (the 3D face does not change: tick «Face that moves»)')));
  face.append(fieldRow(t('Eyes'), h('select', {onchange: (event) => changeObject(item, {eyes: event.target.value})},
    h('option', {value: '', selected: item.eyes !== 'camera'}, t('Where the head looks')), h('option', {value: 'camera', selected: item.eyes === 'camera'}, t('At the camera')))));
  const head = poseRotations(item.pose, item.joints || {}).head;
  const turnHead = (axis) => (value, final) => {
    const now = [...poseRotations(item.pose, item.joints || {}).head];
    now[axis] = value;
    changeObject(item, {joints: {...(item.joints || {}), head: now}}, final);
  };
  face.append(fieldRow(t('Head turn'), slider(head[1], -70, 70, 1, turnHead(1), '°')));
  face.append(fieldRow(t('Head nod'), slider(head[0], -45, 45, 1, turnHead(0), t('° (down +)'))));
  face.append(fieldRow(t('Head tilt'), slider(head[2], -40, 40, 1, turnHead(2), '°')));
  // v222: a real human body (MakeHuman's, CC0) instead of the mannequin, with its build
  body.append(fieldRow(t('Realistic body'), h('label', {class: 'check'}, h('input', {type: 'checkbox', checked: !!item.human,
    onchange: (event) => {
      // v235: dressed simply from the start (a bare body pushed the realistic picture towards a bare person)
      const dressed = item.outfit && Object.keys(item.outfit).length ? {} : {outfit: {top: 'tshirt', bottom: 'trousers', shoes: true, hair: item.body === 'woman' || item.girl ? 'long' : 'short'}};
      changeObject(item, {human: event.target.checked, ...(event.target.checked ? dressed : {})}); renderInspector(); }}), t('A human body instead of the mannequin')),
    t('It takes every pose and joint, like the mannequin')));
  if (item.human) {
    // v304 (the user: «in close shots the facial expressions matter a lot»): GNM's body (Google, Apache 2.0): its face takes the expression
    body.append(fieldRow(t('Face that moves'), h('label', {class: 'check'}, h('input', {type: 'checkbox', checked: !!item.gnm,
      onchange: (event) => { changeObject(item, {gnm: event.target.checked}); renderInspector(); }}), t('GNM body: the face takes the expression')),
      t('Google’s body model, with eyes, teeth and tongue: the Expression buttons move its face in 3D')));
    // v242: painted from a photo of the person (its pose read by SAM 3D Body, the photo projected on the body; the back drawn by Qwen)
    body.append(fieldRow(t('Painted from a photo'), h('div', {class: 'actions', style: 'justify-content:flex-start'},
      h('button', {class: 'plain small', type: 'button', onclick: () => paintDialog(item)}, item.skin?.photo ? t('Another photo…') : t('From a photo…')),
      item.skin?.photo ? h('button', {class: 'plain small', type: 'button', onclick: () => { changeObject(item, {skin: null}); renderInspector(); }}, t('Unpaint')) : null),
      item.skin?.photo ? t('It keeps its skeleton: every pose and joint moves it, the colours with it') : t('The body takes the person\u2019s look: face, clothes, shoes')));
    // v232: a person, or (v233) a white sculpture: the same body and face, white, without hair
    body.append(fieldRow(t('Looks like'), h('div', {class: 'chips'},
      h('button', {type: 'button', class: !item.plain ? 'on' : '', onclick: () => { changeObject(item, {plain: false}); renderInspector(); }}, t('A person')),
      h('button', {type: 'button', class: item.plain ? 'on' : '', onclick: () => { changeObject(item, {plain: true}); renderInspector(); }}, t('A white sculpture'))),
      t('A white sculpture keeps the body, the face and the pose, without colours or hair: the realistic picture draws the person from the «Look» and the photo')));
    // v228: its age (the body's proportions change with it: a child's head is larger, its legs shorter), and a child's sex
    const defaultAge = item.body === 'child' ? 8 : 30;
    body.append(fieldRow(t('Age'), h('div', {class: 'row', style: 'align-items:center;gap:8px'},
      h('input', {type: 'number', min: 1, max: 90, step: 1, value: item.age || defaultAge, style: 'width:70px',
        onchange: (event) => {
          const age = Math.max(1, Math.min(90, Math.round(+event.target.value || defaultAge)));
          const body = age < 14 ? 'child' : (item.body === 'child' ? (item.girl ? 'woman' : 'man') : item.body);
          changeObject(item, {age, body, height: typicalHeight(age, body === 'woman' || (body === 'child' && item.girl))});
          renderInspector();
        }}), h('span', {class: 'muted'}, t('years'))),
      t('Its height follows the age; change it after if you like')));
    if (item.body === 'child') {
      body.append(fieldRow(t('Child'), h('div', {class: 'chips'},
        h('button', {type: 'button', class: !item.girl ? 'on' : '', onclick: () => { changeObject(item, {girl: false}); renderInspector(); }}, t('Boy')),
        h('button', {type: 'button', class: item.girl ? 'on' : '', onclick: () => { changeObject(item, {girl: true}); renderInspector(); }}, t('Girl')))));
    }
    for (const [key, label] of [['weight', t('Weight')], ['muscle', t('Muscle')]]) {
      const value = item.physique?.[key] ?? 0;
      body.append(fieldRow(label, h('input', {type: 'range', min: -1, max: 1, step: 0.05, value,
        onchange: (event) => changeObject(item, {physique: {...(item.physique || {}), [key]: +event.target.value}})})));
    }    // v223: its clothes, shoes and hair, each with its colour
    const outfit = item.outfit || {};
    const setOutfit = (change) => changeObject(item, {outfit: {...(item.outfit || {}), ...change}});
    const colour = (key) => h('input', {type: 'color', value: outfit[`${key}_color`] || OUTFIT_COLORS[key], style: 'width:38px;padding:0;margin-left:6px',
      onchange: (event) => setOutfit({[`${key}_color`]: event.target.value})});
    for (const key of ['top', 'bottom', 'hair']) {
      const select = h('select', {onchange: () => setOutfit({[key]: select.value})}, OUTFIT[key].map((value) => h('option', {value}, OUTFIT_LABELS()[key][value])));
      select.value = outfit[key] || 'none';
      body.append(fieldRow(OUTFIT_LABELS()[key].title, h('div', {class: 'row'}, select, colour(key))));
    }
    body.append(fieldRow(t('Shoes'), h('div', {class: 'row'}, h('label', {class: 'check'}, h('input', {type: 'checkbox', checked: !!outfit.shoes,
      onchange: (event) => setOutfit({shoes: event.target.checked})}), t('With shoes')), colour('shoes'))));
    body.append(h('p', {class: 'note'}, t('Shapes only, for the camera and the realistic picture: the «Look» and the photo say the rest.')));
  }
  // v216: a character made from photos on this figure
  renderMovesFields(moves, item);  // v314
  renderActingFields(face, item);  // v320
  renderFaceMovesFields(face, item);  // v315
  // v227: its motion from a video (ActionMesh V2), and the moment of it shown
  moves.append(fieldRow(t('A moving 3D model'), h('div', {class: 'actions', style: 'justify-content:flex-start'},
    h('button', {class: 'plain small', type: 'button', onclick: () => motionDialog(item)}, item.animation ? t('Another video…') : t('From a video…')),
    item.animation ? h('button', {class: 'plain small', type: 'button', onclick: () => { changeObject(item, {animation: '', animation_length: 0, moment: 0}); renderInspector(); }}, t('Back to the mannequin')) : null),
    item.animation ? t('It shows one moment of the motion: choose it below. Its pose and joints do not move it.') : t('ActionMesh V2 makes it from the video\u2019s first frame and gives it the motion')));
  if (item.animation) {
    const length = Number(item.animation_length) || 0;
    const value = h('span', {class: 'muted'}, `${(+item.moment || 0).toFixed(2)} s`);
    moves.append(fieldRow(t('Moment'), h('div', {class: 'row', style: 'align-items:center;gap:8px'},
      h('input', {type: 'range', min: 0, max: Math.max(length, 0.01), step: 0.02, value: item.moment || 0,
        oninput: (event) => { value.textContent = `${(+event.target.value).toFixed(2)} s`; },
        onchange: (event) => changeObject(item, {moment: +event.target.value})}), value),
      length ? t('Of {seconds} s', {seconds: length.toFixed(2)}) : ''));
  }
  pose.append(fieldRow(t('Pose from a photo'), h('div', {class: 'actions', style: 'justify-content:flex-start'},
    h('button', {class: 'plain small', type: 'button', onclick: () => posePhotoDialog(item)}, t('Like in a photo…'))),
    item.pose_photo ? t('Taken from a photo. Choosing a pose or moving a joint changes it.') : t('SAM 3D Body reads the pose of the person in the photo')));
  who.append(fieldRow(t('3D character'), h('div', {class: 'actions', style: 'justify-content:flex-start'},
    h('button', {class: 'plain small', type: 'button', onclick: () => characterDialog(item)}, item.model ? t('Make it again…') : t('From photos…')),
    item.model ? h('button', {class: 'plain small', type: 'button', onclick: () => { changeObject(item, {model_turn: item.model_turn ? 0 : 180}); }}, t('Turn the character round')) : null,
    // v237: a character tied to a standing mannequin does not move its arms if its photo had them elsewhere: tie it in its photo's pose
    item.model ? h('button', {class: 'plain small', type: 'button', title: t('If moving the joints does not move its arms or legs: SAM 3D Body reads the pose of the photo it was made from, and the character is tied to the mannequin in that pose'),
      onclick: async () => {
        try { await save(); const job = await api.characterPose(state.scene.id, item.id); state.jobs.push(job); renderJobs(); pollJobs(); toast(t('Reading the character\u2019s pose in its photo…')); } catch (error) { fail(error); }
      }}, t('Tie it in its photo\u2019s pose')) : null,
    item.model ? h('button', {class: 'plain small', type: 'button', onclick: () => { changeObject(item, {model: ''}); renderInspector(); }}, t('Back to the mannequin')) : null),
    item.model ? t('On the mannequin\u2019s skeleton: the pose and the joints move it') : t('One photo, or four: front, right, back, left')));
  pose.append(h('div', {class: 'actions'}, h('button', {class: 'plain', title: t('Click a chair, sofa or bed: the person sits or lies on it; the floor: she stands there'), onclick: () => {
    toast(t('Click where the person goes: on a chair, sofa or bed she sits or lies on it; on the floor she stands there (Esc: never mind).'));
    stage.startPlacing(({id, point}) => {
      const target = asSeat(state.scene.objects.find((entry) => entry.id === id));
      if (target && (SEATED.includes(target.shape) || target.shape === 'bed')) {
        const place = personOn(target, {height: item.height, pose: item.pose === 'lying' || target.shape === 'bed' ? 'lying' : 'sit'});
        changeObject(item, {position: place.position, rotation: place.rotation, pose: place.pose, lift: place.lift, joints: {}, room: target.room || item.room, level: target.level ?? item.level});
      } else if (point) {
        changeObject(item, {position: [round(point[0], 3), round(point[1], 3), round(point[2], 3)], lift: 0, ...(item.pose === 'sit' || item.pose === 'lying' ? {pose: 'stand', joints: {}} : {})});
      }
      renderInspector();
    });
  }}, t('Put on a seat or a spot…'))));

  const section = h('div', {class: 'section'});
  section.append(h('div', {class: 'actions'},
    h('button', {class: `plain${state.poseMode ? ' on' : ''}`, title: t('Click a limb in the view, then turn it with the rings (P)'), onclick: togglePoseMode}, state.poseMode ? t('Posing joints') : t('Pose joints')),
    Object.keys(item.joints || {}).length ? h('button', {class: 'plain', onclick: () => { changeObject(item, {joints: {}}); }}, t('Back to the pose')) : null));
  if (state.poseMode) {
    section.append(fieldRow(t('Joint'), h('select', {onchange: (event) => { state.joint = event.target.value; stage.setPoseJoint(state.joint); renderInspector(); }},
      h('option', {value: ''}, t('Click a limb')), JOINTS.map((joint) => h('option', {value: joint, selected: joint === state.joint}, JOINT_LABELS[joint])))));
    if (state.joint) {
      const entry = stage.objects.get(item.id);
      const node = entry?.figure?.joints[state.joint];
      const current = node ? [node.rotation.x, node.rotation.y, node.rotation.z].map((value) => round(value * 180 / Math.PI, 1)) : [0, 0, 0];
      [t('Bend'), t('Twist'), t('Side')].forEach((label, axis) => {
        section.append(fieldRow(label, slider(current[axis], -180, 180, 1, (value, final) => {
          const rotation = [...(item.joints?.[state.joint] || current)];
          rotation[axis] = value;
          changeObject(item, {joints: {...(item.joints || {}), [state.joint]: rotation}}, final);
        }, t('degrees'))));
      });
    }
  }
  pose.append(section, place);
}

// How the clay shape looks beyond its size: a bed's headboard, a wardrobe's doors... (STYLES in furniture.js).
const STYLE_LABELS = () => ({headboard: t('Headboard'), padded: t('Padded'), base: t('Base'), doors: t('Doors'), drawers: t('Drawers'),
  fluted: t('Vertical slats'), fronts: t('Fronts'), count: t('How many'), body: t('Body'), tiers: t('Tiers'), legs: t('Legs'), top: t('Top'),
  arms: t('Arms'), form: t('Form'), mount: t('Mounted'), built_in: t('Built in'), ledge: t('Sill'), blind: t('Blind'),
  panes: t('Panes'), rail: t('Middle rail')});
const STYLE_VALUES = () => ({auto: t('From the size'), tall: t('Tall'), low: t('Low'), none: t('None'), no: t('No'), yes: t('Yes'), legs: t('Legs'),
  plinth: t('Solid to the floor'), drawers: t('Drawers'), doors: t('Doors'), drawer: t('Closed, with a drawer'), open: t('Open shelves'),
  thin: t('Thin'), deep: t('Wide, for pots'), four: t('Four legs'), pedestal: t('One pedestal'), square: t('Square'), round: t('Round'), wall: t('On the wall'), stand: t('On a foot'),
  grid: t('Many small panes (industrial)'), large: t('Big panes (a glass partition)'), linear: t('A long bar'), dome: t('A dome shade')});

function renderStyleFields(panel, item, shape) {
  const options = STYLES[shape];
  if (!options) return;
  const current = styleFor(shape, item.style);
  for (const [key, values] of Object.entries(options)) {
    panel.append(fieldRow(STYLE_LABELS()[key] || key, h('select', {onchange: (event) => changeObject(item, {style: {...(item.style || {}), [key]: event.target.value}})},
      values.map((value) => h('option', {value, selected: current[key] === value}, STYLE_VALUES()[value] || value)))));
  }
}

// Clay from the photo: the real piece's silhouette, from the room's photos, filling the same box.
function renderPhotoModel(panel, item) {
  // a piece of a room can always be marked on a photo, its own or one the user uploads (v56)
  // v248: any piece can take a photo of its own (a car, a tree, a building Deepy laid out), not only a room's from photos
  if (['wall', 'plane', 'figure', 'camera', 'light'].includes(item.type)) return;
  // v94: a painting, a screen, a rug, a door or a window is flat: no 3D model of it (the server refused with an old message about
  // Restore). Its look comes from «Canvas picture» (or Texture), above.
  if (['picture', 'tv', 'rug', 'window', 'door'].includes(shapeFor(item)) && item.type === 'box') {
    const faceRow = {picture: 'Canvas picture', tv: 'Screen picture', door: 'Door picture'}[shapeFor(item)];
    panel.append(h('div', {class: 'section'}, h('p', {class: 'note'}, faceRow
      ? t('It is flat, so it has no 3D model: put its picture on it with «{row}» → Crop a photo (mark its four corners with Lines).', {row: t(faceRow)})
      : t('It is flat, so it has no 3D model: give it its look with Colour or Texture.'))));
    return;
  }
  const job = state.jobs.find((entry) => entry.kind === 'model' && entry.result === null && ['queued', 'running'].includes(entry.status) && entry.label.endsWith(item.name));
  const section = h('div', {class: 'section'});
  if (item.fit === 'stretch') {
    section.append(fieldRow(t('Turn the model'), h('select', {onchange: (event) => changeObject(item, {model_turn: Number(event.target.value)})},
      [0, 90, 180, 270].map((value) => h('option', {value, selected: (item.model_turn || 0) === value}, `${value}°`))), t('If it came out facing the wrong way')));
  }
  if (item.fit === 'stretch' && item.image) {
    section.append(h('img', {class: 'thumb', src: api.fileUrl(state.scene.id, item.image), alt: '', title: t('The picture the model of {name} was made from', {name: item.name})}),
      h('p', {class: 'note'}, t('Not the right thing? Mark it in a photo: its clay is made again from there.')));
  }
  section.append(h('div', {class: 'actions'},
    h('button', {class: 'plain', disabled: Boolean(job), title: t('Choose the photo where it is seen well and drag a box around it: its picture alone and its clay are made from there'),
      onclick: () => markForClay(item)}, t('Mark it in a photo')),
    h('button', {class: 'plain', disabled: Boolean(job), title: t('From where it is marked in the photos (or, if it is not, Deepy finds it): it is drawn alone and whole, and its 3D shape fills this box'), onclick: () => photoModel(item)},
      job ? t('Making the model…') : item.fit === 'stretch' ? t('Clay from the photo again') : t('Clay from the photo')),
    // v250: a building is better made like a scanned place (Grog3D) from its piece of the photo than like an object (big things go so by themselves)
    h('button', {class: 'plain', disabled: Boolean(job), title: t('For a building or anything big: its marked piece of the photo is scanned like a place (Grog3D), as Scan a place does, and fills this box'),
      onclick: () => photoModel(item, 'place')}, t('Like a scanned place')),
    // v253: the pieces around it (its porch, its columns, its sign) take their look from the same photo
    h('button', {class: 'plain', disabled: Boolean(job), title: t('The pieces around it (a porch, a column, a sign…) take their material and colour from the same photo: Deepy finds in it the part that is each one, or the most like it'),
      onclick: () => styleFromPhotoDialog(item)}, t('Its photo\'s style to other pieces…')),
    // v91: the user read «Torna a la forma de fang» as "make the clay" and lost the mesh each time (the box then shows its picture alone
    // in front only: a black front on a white box). Named for what it does, asked first, and the meshes stay below to go back to.
    item.fit === 'stretch' ? h('button', {class: 'plain', title: t('Takes the 3D model off and leaves the plain clay box. The model is kept: you can put it back from the list'),
      onclick: () => {
        if (!window.confirm(t('Take the 3D model off {name} and leave the plain clay box? You can put it back later from «Its 3D models».', {name: item.name}))) return;
        changeObject(item, {type: 'box', src: '', image: '', fit: '', model_turn: 0});
        renderInspector();
      }}, t('Take the 3D model off')) : null));
  // v91: a clay box that had models made from the photo lists them, to put one back without making it again
  if (item.type === 'box') {
    const meshes = h('div', {class: 'mesh-list'});
    api.objectMeshes(state.scene.id, item.id).then(({meshes: found}) => {
      if (!found?.length) return;
      section.append(fieldRow(t('Its 3D models'), meshes));
      const ago = (time) => {
        const minutes = Math.max(0, Math.round((Date.now() / 1000 - time) / 60));
        return minutes < 60 ? t('{count} min ago', {count: minutes}) : minutes < 60 * 48 ? t('{count} h ago', {count: Math.round(minutes / 60)}) : t('{count} days ago', {count: Math.round(minutes / 1440)});
      };
      meshes.replaceChildren(...found.slice(0, 8).map((entry) => h('div', {class: 'mesh-row'},
        h('span', {}, ago(entry.time)),
        h('span', {class: entry.textured ? 'badge done' : 'badge'}, entry.textured ? t('with texture') : t('no texture')),
        h('button', {class: 'plain small', type: 'button', onclick: async () => {
          changeObject(item, {type: 'asset', src: entry.path, fit: 'stretch', prompt: item.prompt || item.name});
          await save();
          renderInspector();
          toast(t('The 3D model is back.'));
        }}, t('Put it back')))));
    }).catch(() => {});
  }
  panel.append(section);
}

// Mark where a piece is in the room's photos from the inspector (v52), then make its clay from there
async function markForClay(item) {
  let found;
  try { found = await api.objectPhotos(state.scene.id, item.id); } catch (error) { fail(error); return; }
  const panel = photoPicker({name: item.name, hint: item.shape || '', objectId: item.id, photos: found.photos, hidden: found.hidden || [], spot: found.spot, onCancel: closeDialog,
    onUse: async (photo, picked) => {
      await api.setLook(state.scene.id, item.id, photo, picked);
      closeDialog();
      await photoModel(item);
      toast(t('Marked. Its picture alone and its clay are being made from there.'));
    }});
  const dialog = openDialog(h('h3', {}, t('Clay from the photo: {name}', {name: item.name})), panel);
  dialog.classList.add('wide');
  dialog.addEventListener('close', () => dialog.classList.remove('wide'), {once: true});
}

// v253 (the user: «select several objects and give them the style of the real photo»): the pieces near a thing marked in a photo, to tick
function styleFromPhotoDialog(source) {
  const [sx, , sz] = source.position;
  const reach = Math.max(source.size?.w || 0, source.size?.d || 0) / 2;
  const near = state.scene.objects.filter((item) => item.id !== source.id && ['box', 'asset', 'cylinder', 'sphere', 'wall', 'plane', 'stairs'].includes(item.type)
    && (item.level || 0) === (source.level || 0) && item.id !== 'floor')
    .map((item) => ({item, distance: Math.max(0, Math.hypot(item.position[0] - sx, item.position[2] - sz) - reach)}))
    .filter((entry) => entry.distance < 15).sort((a, b) => a.distance - b.distance).slice(0, 40);
  if (!near.length) { toast(t('There is nothing near it to give the style to.'), 'error'); return; }
  const boxes = near.map(({item, distance}) => ({item, box: h('input', {type: 'checkbox', checked: distance < 4})}));
  const shapes = h('input', {type: 'checkbox'});
  openDialog(h('h3', {}, t('{name}: its photo\'s style to other pieces', {name: source.name})),
    h('p', {class: 'note'}, t('Tick the pieces that belong to it or stand by it. Deepy finds in its photo the part that is each one (or the most like it, anywhere in the photo): that part becomes its material and colour.')),
    h('div', {style: 'max-height:320px;overflow:auto'}, ...boxes.map(({item, box}, index) => h('label', {class: 'check', style: 'display:block'}, box, ' ',
      `${item.name || item.shape || item.type} (${t('{metres} m away', {metres: near[index].distance.toFixed(1)})})`))),
    h('label', {class: 'check'}, shapes, ' ', t('Also its 3D shape from the photo, piece by piece (slower)')),
    h('div', {class: 'buttons'}, h('button', {class: 'plain', onclick: closeDialog}, t('Cancel')),
      h('button', {class: 'primary', onclick: async () => {
        const chosen = boxes.filter((entry) => entry.box.checked).map((entry) => entry.item.id);
        if (!chosen.length) { toast(t('Choose the pieces that take the photo\'s style.'), 'error'); return; }
        if (!state.status?.deepy?.available) { toast(state.status?.deepy?.reason || t('Deepy is not available.'), 'error'); return; }
        try {
          await save();
          const job = await api.styleFromPhoto(state.scene.id, source.id, chosen, shapes.checked);
          closeDialog();
          state.jobs.push(job);
          renderJobs();
          pollJobs();
        } catch (error) { fail(error); }
      }}, t('Give them the style'))));
}

async function photoModel(item, how = 'auto') {
  try {
    await save();
    const job = await api.photoModel(state.scene.id, item.id, how);
    state.jobs.push(job);
    renderJobs();
    renderInspector();
    pollJobs();
  } catch (error) { fail(error); }
}

// v152: a Grog3D scan of a room: to real scale and straight, so that the scans of the rooms can be put together and the plan made
function renderScanMeshFields(panel, item) {
  const ceiling = h('input', {type: 'number', class: 'field', min: 2, max: 6, step: 0.05, value: item.scan_ceiling || 2.6, style: 'width:90px'});
  const busy = h('span', {class: 'note'});
  const section = h('div', {class: 'section'},
    h('h4', {}, t('Scan of a room')),
    h('p', {class: 'note'}, item.scan_ceiling
      ? t('At real scale ({height} m to the ceiling) and straight. Move and turn it until it meets the other rooms; then make the plan from the scans.', {height: item.scan_ceiling})
      : t('A Grog3D scan has no real size. Give the room\'s height to the ceiling: the scan is scaled to it, turned so that its walls run straight and stood on the floor.')),
    fieldRow(t('Height to the ceiling (m)'), ceiling),
    h('div', {class: 'actions'}, h('button', {class: 'plain', onclick: async (event) => {
      event.target.disabled = true;
      busy.textContent = t('Working…');
      try {
        const result = await serverChange(() => api.straightenScan(state.scene.id, item.id, {ceiling: ceiling.value}));
        toast(t('Scaled ×{factor} and turned {turn}°.', {factor: result.factor, turn: result.turn}));
        renderInspector();
      } catch (error) { fail(error); } finally { event.target.disabled = false; busy.textContent = ''; }
    }}, item.scan_ceiling ? t('Again to scale and straight') : t('To real scale and straight')), busy,
    h('button', {class: 'plain', onclick: () => scansPlanDialog()}, t('Plan from the scans'))));
  // v281: the scan split into the things in it (the chairs, the table, each plant, the pool…), each its own object
  const splitWords = h('input', {type: 'text', class: 'field', placeholder: t('Optional: more things to look for, e.g. hammock, barbecue')});
  const splitNote = h('span', {class: 'note'});
  const splitButton = h('button', {class: 'plain', disabled: !item.mesh_cameras, onclick: async () => {
    splitButton.disabled = true;
    splitNote.textContent = t('Finding the things in the first photo (Magic Mask)…');
    try {
      await save();
      const job = await api.splitScan(state.scene.id, item.id, splitWords.value.trim());
      state.jobs.push(job);
      renderJobs();
      pollJobs();
      const done = await waitForJob(job.id);
      if (done.status !== 'done') throw new Error(done.error || t('The scan could not be split.'));
      adoptServerScene(done.result.scene);
      toast(t('Split into {count}: {names}', {count: done.result.names.length, names: done.result.names.join(', ')})
        + (done.result.reused?.length ? ' ' + t('Pictures alone kept from the objects you already had: {list}', {list: done.result.reused.join('; ')}) : ''));
    } catch (error) { splitNote.textContent = ''; fail(error); }
    splitButton.disabled = false;
  }}, t('Split it into objects'));
  // v294: the scan at its real size (people standing in it at theirs): MoGe-2 on its first photo, or its height said
  if (item.mesh_cameras && (item.sources || []).length) {
    const realHeight = h('input', {type: 'number', class: 'field', min: 0.5, max: 200, step: 0.1, placeholder: t('e.g. 7.2'), style: 'width:90px'});
    const scaleNote = h('span', {class: 'note'});
    const toScale = (height) => async (event) => {
      event.target.disabled = true;
      scaleNote.textContent = height ? '' : t('MoGe-2 is reading the photo in metres…');
      try {
        await save();
        const job = await api.scanToScale(state.scene.id, item.id, height || 0);
        state.jobs.push(job); renderJobs(); pollJobs();
        const done = await waitForJob(job.id);
        if (done.status !== 'done') throw new Error(done.error || t('The scan could not be put to scale.'));
        adoptServerScene(done.result.scene);
        scaleNote.textContent = '';
        toast(t('The scan is ×{factor} now: {height} m tall. Its photo cameras still match. Put the people again if they were placed before.', {factor: done.result.factor, height: done.result.height}));
      } catch (error) { scaleNote.textContent = ''; fail(error); }
      event.target.disabled = false;
    };
    panel.append(h('div', {class: 'section'},
      h('h4', {}, t('Real size')),
      h('p', {class: 'note'}, t('Now {height} m tall. A scan is made at no real size: if people look too big or too small in it, put it to scale.', {height: round(Number(item.size?.h) || 0, 2)})),
      h('div', {class: 'actions'}, h('button', {class: 'plain', onclick: toScale(0)}, t('To real scale with MoGe-2')), scaleNote),
      h('div', {class: 'actions', style: 'align-items:center'}, h('span', {}, t('Or its real height (m)')), realHeight,
        h('button', {class: 'plain', onclick: (event) => { const value = Number(realHeight.value); if (!(value > 0)) { toast(t('Write the height in metres.'), 'error'); return; } toScale(value)(event); }}, t('Apply')))));
  }
  // v287: a camera where each of the scan's photos was taken, the photo as its frames' background
  if (item.mesh_cameras && (item.sources || []).length) {
    const ticks = item.sources.map((source, index) => ({source, box: h('input', {type: 'checkbox', checked: index === 0})}));
    const camerasButton = h('button', {class: 'plain', onclick: async () => {
      const photos = ticks.filter((entry) => entry.box.checked).map((entry) => entry.source.name);
      if (!photos.length) { toast(t('Tick at least one photo.')); return; }
      camerasButton.disabled = true;
      try {
        await save();
        const result = await api.photoCameras(state.scene.id, item.id, photos);
        adoptServerScene(result.scene);
        setView(result.cameras[0]);
        toast(t('{count} cameras where the photos were taken: look through one and put people and things in front of its photo.', {count: result.cameras.length}));
      } catch (error) { fail(error); }
      camerasButton.disabled = false;
    }}, t('Make the cameras'));
    panel.append(h('div', {class: 'section'},
      h('h4', {}, t('The scan\'s photos as backgrounds')),
      h('p', {class: 'note'}, t('A camera exactly where each ticked photo was taken, with the photo as the background of its frames: put 3D people and things over it, look closer, sharpen it, and make it more real.')),
      h('div', {style: 'display:flex;flex-wrap:wrap;gap:6px'}, ...ticks.map(({source, box}) => h('label', {class: 'check', style: 'display:flex;flex-direction:column;align-items:center;gap:2px'},
        h('img', {src: api.fileUrl(state.scene.id, source.path), alt: '', style: 'height:44px;border-radius:3px'}), h('span', {}, box, ' ', source.name.replace('photo', t('photo')))))),
      h('div', {class: 'actions'}, camerasButton)));
  }
  panel.append(h('div', {class: 'section'},
    h('h4', {}, t('The things in the scan')),
    h('p', {class: 'note'}, item.mesh_cameras
      ? t('Each chair, table, plant, the pool… becomes its own object, where it stands (the scan\'s first photo says where each one is). Then «Review object by object» finds each one, and you can give each its own photo, move it or remove it.')
      : t('This scan was made before version 281 and does not keep its cameras: make it again with Scan a place to split it.')),
    fieldRow(t('Also look for'), splitWords),
    h('div', {class: 'actions'}, splitButton, splitNote)));
}

function scansPlanDialog() {
  const level = currentLevel();
  const scans = state.scene.objects.filter((entry) => entry.type === 'asset' && (entry.scan_mesh || String(entry.src || '').startsWith('scans/')) && (entry.level || 0) === level && !entry.hidden);
  const ceiling = h('input', {type: 'number', class: 'field', min: 2, max: 6, step: 0.05, value: scans.find((entry) => entry.scan_ceiling)?.scan_ceiling || 2.6, style: 'width:90px'});
  const unscaled = scans.filter((entry) => !entry.scan_ceiling);
  openDialog(h('h3', {}, t('Plan from the scans')),
    h('p', {class: 'note'}, t('The Grog3D scans on this storey, seen from above as they stand in the set, give the plan: the spaces (named after their scan), their walls, doors and windows, and the furniture. The house review opens with it, to name the furniture and put things right before the house is built.')),
    h('p', {class: 'note'}, scans.length ? t('{count} scans: {names}', {count: scans.length, names: scans.map((entry) => entry.name).join(', ')}) : t('There is no Grog3D scan on this storey.')),
    unscaled.length ? h('p', {class: 'note', style: 'color:var(--tape)'}, t('Not yet to real scale and straight: {names}. Do it in their inspector first, or the plan will not be in metres.', {names: unscaled.map((entry) => entry.name).join(', ')})) : null,
    fieldRow(t('Height to the ceiling (m)'), ceiling),
    h('div', {class: 'buttons'}, h('button', {class: 'plain', onclick: closeDialog}, t('Cancel')), h('button', {class: 'primary', disabled: !scans.length, onclick: async () => {
      try {
        await save();
        state.houseParams = {notes: ''};
        const job = await api.scansPlan(state.scene.id, {level, ceiling: ceiling.value, language: LANGUAGE});
        closeDialog();
        state.jobs.push(job);
        showBusy(job);
        pollJobs();
      } catch (error) { fail(error); }
    }}, t('Make the plan'))));
}

function renderAssetFields(panel, item) {
  if (item.scan_mesh || String(item.src || '').startsWith('scans/')) renderScanMeshFields(panel, item);
  const section = h('div', {class: 'section'});
  section.append(fieldRow(t('Looks like'), textInput(item.prompt, (value) => changeObject(item, {prompt: value || item.name}), {multiline: true, placeholder: t('What the object is, for its 3D model')})));
  const job = state.jobs.find((entry) => entry.kind === 'model' && entry.result === null && ['queued', 'running'].includes(entry.status) && entry.label.endsWith(item.name));
  if (item.image && item.fit !== 'stretch') section.append(h('img', {class: 'thumb', src: api.fileUrl(state.scene.id, item.image), alt: t('The picture the model of {name} was made from', {name: item.name})}));
  section.append(h('p', {class: 'note'}, item.src ? t('The model fits inside the size above.') : t('No 3D model yet: the dashed box holds its place.')));
  // A piece made from the room's photos is remade from them (Clay from the photo, below), not from its text: that drew a bed from a
  // bedside table's picture
  if (item.fit !== 'stretch') {
    section.append(h('div', {class: 'actions'}, h('button', {class: 'plain', disabled: Boolean(job), onclick: () => generateModel(item)}, job ? t('Making the model…') : item.src ? t('Make a new model') : t('Make the model'))));
  }
  // v76: every mesh made for it, with or without a texture of its own: a mesh made again can come out without one, and the one before
  // (with its SUPRA-Tex texture) is still there to go back to
  if (item.src) {
    const meshes = h('div', {class: 'mesh-list'}, h('span', {class: 'muted small'}, t('Looking for its meshes…')));
    section.append(fieldRow(t('Its meshes'), meshes));
    api.objectMeshes(state.scene.id, item.id).then(({meshes: found}) => {
      if (!found?.length) { meshes.replaceChildren(); return; }
      const current = found.find((entry) => entry.current);
      const ago = (time) => {
        const minutes = Math.max(0, Math.round((Date.now() / 1000 - time) / 60));
        return minutes < 60 ? t('{count} min ago', {count: minutes}) : minutes < 60 * 48 ? t('{count} h ago', {count: Math.round(minutes / 60)}) : t('{count} days ago', {count: Math.round(minutes / 1440)});
      };
      meshes.replaceChildren(...[
        current && !current.textured ? h('div', {}, h('p', {class: 'note warn'}, t('This mesh has no texture of its own: its picture is laid over it. Go back to one with a texture, or give it one.')),
          h('button', {class: 'plain small', type: 'button', title: t('The Texturer paints this mesh from its picture, without making its shape again'), onclick: async () => {
            try {
              const job = await api.textureMesh(state.scene.id, item.id);
              state.jobs.push(job);
              renderJobs();
              pollJobs();
              toast(t('Texturing the mesh: it is put on when done.'));
            } catch (error) { fail(error); }
          }}, t('Texture this mesh'))) : null,
        ...found.slice(0, 8).map((entry) => h('div', {class: `mesh-row${entry.current ? ' on' : ''}`},
          h('span', {}, ago(entry.time)),
          h('span', {class: entry.textured ? 'badge done' : 'badge'}, entry.textured ? t('with texture') : t('no texture')),
          entry.current ? h('span', {class: 'muted small'}, t('in use')) : h('button', {class: 'plain small', type: 'button', onclick: async () => { changeObject(item, {src: entry.path}); await save(); renderInspector(); }}, t('Use this one'))))].filter(Boolean));
    }).catch(() => meshes.replaceChildren());
  }
  panel.append(section);
}

function scanMessage(result) {
  if (result.aligned === false) return t('The scan is in place. It has a relative scale: measure something you know to give it its real size.');
  if (result.metric) return t('The scan stands on the floor, in metres.');
  return t('The scan stands on the floor. Its size is estimated from the photos being taken at eye level (1.55 m): check it with Measure.');
}

async function alignScan(item) {
  try {
    await save();
    const result = await api.align(state.scene.id, item.id);
    adoptServerScene(result.scene);
    stage.frameAll();
    toast(scanMessage({...result, metric: item.metric}));
  } catch (error) { fail(error); }
}

function renderScanFields(panel, item) {
  const section = h('div', {class: 'section'});
  section.append(h('p', {class: 'note'}, item.metric ? t('Reconstructed in metres.') : t('Reconstructed at a relative scale: measure something you know (a door, a person) and set its real length.')));
  section.append(fieldRow(t('Point size'), slider(item.point_size || 0.02, 0.002, 0.2, 0.002, (value, final) => changeObject(item, {point_size: value}, final))));
  const clipped = typeof item.clip_top === 'number';
  section.append(h('label', {class: 'check', title: t('Only while editing: captured frames keep the ceiling')},
    h('input', {type: 'checkbox', checked: clipped, onchange: (event) => changeObject(item, {clip_top: event.target.checked ? 2.2 : null})}), t('Hide the ceiling')));
  if (clipped) section.append(fieldRow(t('Above'), slider(item.clip_top, 0.5, 6, 0.05, (value, final) => changeObject(item, {clip_top: value}, final), t('metres'))));
  if (item.splats) {
    section.append(h('label', {class: 'check', title: t('Splats look like photos; the points stay for the depth map and the cuts')},
      h('input', {type: 'checkbox', checked: item.show_splats !== false, onchange: (event) => changeObject(item, {show_splats: event.target.checked})}), t('Show as splats')));
    section.append(fieldRow(t('Ghost cleanup'), slider(item.splat_cleanup || 0, 0, 1, 0.05, (value, final) => { changeObject(item, {splat_cleanup: value}, final); stage.requestRender(); }),
      t('Hides faint splats: the see-through double of a wall or a picture that some reconstructions leave. Too high also thins the edges.')));
  }
  section.append(h('div', {class: 'actions'},
    h('button', {class: 'plain', title: t('Find the real floor, level the scan on the set’s floor and centre it'), onclick: () => alignScan(item)}, t('Stand on the floor')),
    h('button', {class: 'plain', onclick: () => toggleMeasure(true)}, t('Measure to scale it'))));
  panel.append(section);
}

function renderCameraInspector(panel, camera) {
  panel.append(h('h3', {}, camera.name), h('div', {class: 'sub'}, t('Shot camera')));
  panel.append(fieldRow(t('Name'), textInput(camera.name, (value) => changeCamera(camera, {name: value || camera.name}))));
  panel.append(fieldRow(t('Lens'), slider(camera.lens, 12, 200, 1, (value, final) => changeCamera(camera, {lens: value}, final), t('mm, full frame'))));
  panel.append(h('div', {class: 'chips'}, [18, 24, 28, 35, 50, 85, 135].map((lens) => h('button', {class: Math.round(camera.lens) === lens ? 'on' : '', onclick: () => changeCamera(camera, {lens})}, `${lens}`))));
  panel.append(h('div', {style: 'height:10px'}));
  panel.append(fieldRow(t('Position'), vectorInput(camera.position, (value, final) => changeCamera(camera, {position: value}, final), {step: 0.05})));
  panel.append(fieldRow(t('Looks at'), vectorInput(camera.target, (value, final) => changeCamera(camera, {target: value}, final), {step: 0.05})));
  panel.append(fieldRow(t('Roll'), slider(camera.roll || 0, -45, 45, 1, (value, final) => changeCamera(camera, {roll: value}, final), t('degrees'))));
  // The cuts are planes fixed in the set (the walls): moving the camera closer does not move them into the room. The slider shows how far
  // in front of the camera the first one is now, and moves every cut along its own wall when changed.
  const cutEntry = stage.cameras.get(camera.id);
  const planes = camera.cut_planes || [];
  const cutNow = planes.length ? Math.round(stage.cutDistance(cutEntry) * 100) / 100 : 0;
  panel.append(fieldRow(t('Cut in front'), slider(cutNow, 0, 12, 0.05, (value, final) => {
    if (value <= 0) return changeCamera(camera, {cut_planes: [], cut: 0}, final);
    if (!planes.length) return changeCamera(camera, {cut_planes: [stage.planeInFront(camera.id, value)], cut: 0}, final);
    const delta = value - stage.cutDistance(cutEntry);  // a plane moves away from the camera when its constant goes down
    changeCamera(camera, {cut_planes: camera.cut_planes.map((plane) => ({...plane, constant: Math.round((plane.constant - delta) * 1e4) / 1e4})), cut: 0}, final);
  }, t('metres')), t('Nothing between the camera and these walls is drawn, in the view and in frames. The cuts stay where the walls are when the camera moves.')));
  // Taking out what is in the way, in any room: clay objects are hidden for this camera, scans and room models are cut along the
  // surfaces in the way. The automatic search keeps what the camera looks at; a click takes out exactly what is clicked.
  const hidden = (camera.hide_objects || []).filter((id) => findObject(id));
  panel.append(h('div', {class: 'actions'},
    h('button', {class: 'plain', title: t('Find what stands between the camera and what it looks at (walls, a corner, a partition, a wardrobe, a ceiling seen from above) and take it out'), onclick: () => clearView(camera)}, t('Take out what is in the way')),
    h('button', {class: `plain${state.removing === camera.id ? ' on' : ''}`, title: t('Look through the camera and click what you want out of the view'), onclick: () => toggleRemoving(camera)}, state.removing === camera.id ? t('Done clicking') : t('Click what to take out')),
    planes.length || hidden.length ? h('button', {class: 'plain', onclick: () => { changeCamera(camera, {cut_planes: [], hide_objects: [], cut: 0}); renderInspector(); }}, t('Show everything')) : null));
  if (state.soloRoom) panel.append(h('div', {class: 'actions'}, h('button', {class: 'plain', title: t('The frames of this camera show only this room, cut at its walls, as the free view does now'),
    onclick: () => { cameraOnlyRoom(camera, state.soloRoom); renderInspector(); }}, t('Only {room} in this camera', {room: state.soloRoom}))));
  if (hidden.length) {
    panel.append(fieldRow(t('Left out'), h('div', {class: 'chips'}, hidden.map((id) => h('button', {title: t('Show it again in this camera'), onclick: () => {
      changeCamera(camera, {hide_objects: camera.hide_objects.filter((value) => value !== id)});
      renderInspector();
    }}, `${findObject(id).name} ×`)))));
  }
  panel.append(h('p', {class: 'note'}, t('The camera looks at its "Looks at" point: what stands before it is taken out. Put that point on what you want to see.')));
  // A reference picture over the view, to trace the set on: match the camera to it, then move and scale the objects onto it.
  const plateSection = h('div', {class: 'section'}, h('h2', {}, t('Picture to trace')));
  const choosePlate = () => {
    const input = h('input', {type: 'file', accept: 'image/*'});
    input.addEventListener('change', async () => {
      const file = input.files[0];
      if (!file) return;
      try {
        const {src} = await api.uploadPlate(state.scene.id, file);
        changeCamera(camera, {plate: src});
        if (state.view !== camera.id) setView(camera.id);
        refreshPlate();
        renderInspector();
      } catch (error) { fail(error); }
    });
    input.click();
  };
  // v287: the picture as the frames' own background (a scan photo's camera, matched exactly): 3D figures and things over it
  if (camera.plate) {
    plateSection.append(h('label', {class: 'check', title: t('The picture is the background of this camera\'s view and of its frames. A scan (Grog3D) is not drawn: it only hides what stands behind it in the picture. Put 3D people and things over it, capture, and then make it more real so that it is all one photo.')},
      h('input', {type: 'checkbox', checked: Boolean(camera.plate_background), onchange: (event) => {
        changeCamera(camera, {plate_background: event.target.checked, ...(event.target.checked ? {plate_opacity: 1, plate_scale: 1, plate_x: 0, plate_y: 0} : {plate_zoom: 1})});
        if (state.view !== camera.id) setView(camera.id);
        refreshPlate(); stage.requestRender(); renderInspector();
      }}), t('The picture is the background of the frames (3D figures over it)')));
  }
  if (camera.plate && camera.plate_background) {
    const redraw = () => { stage.placeCamera?.(stage.cameras.get(camera.id)); stage.requestRender(); };
    plateSection.append(fieldRow(t('Closer'), slider(camera.plate_zoom || 1, 1, 4, 0.05, (value, final) => { changeCamera(camera, {plate_zoom: value}, final); redraw(); if (final) renderInspector(); }), t('1: the whole picture')));
    if ((camera.plate_zoom || 1) > 1) {
      plateSection.append(fieldRow(t('Left / right'), slider(camera.plate_cx ?? 0.5, 0, 1, 0.005, (value, final) => { changeCamera(camera, {plate_cx: value}, final); redraw(); })));
      plateSection.append(fieldRow(t('Up / down'), slider(camera.plate_cy ?? 0.5, 0, 1, 0.005, (value, final) => { changeCamera(camera, {plate_cy: value}, final); redraw(); })));
    }
    const sharpen = (factor) => async (event) => {
      event.target.disabled = true;
      try {
        const job = await api.sharpenPlate(state.scene.id, camera.id, factor);
        state.jobs.push(job); renderJobs(); pollJobs();
        const done = await waitForJob(job.id);
        if (done.status !== 'done') throw new Error(done.error || t('The picture could not be sharpened.'));
        adoptServerScene(done.result.scene);
        toast(t('The picture is sharper now (×{factor}).', {factor}));
      } catch (error) { fail(error); }
      event.target.disabled = false;
    };
    const faithful = (factor) => async (event) => {  // v293: WinkyUpscaler 2, nothing invented
      if (!state.status?.winky) { toast(t('Download WinkyUpscaler 2 first: Models → Faithful enlarging.'), 'error'); return; }
      event.target.disabled = true;
      try {
        const job = await api.sharpenPlate(state.scene.id, camera.id, factor, 'winky');
        state.jobs.push(job); renderJobs(); pollJobs();
        const done = await waitForJob(job.id);
        if (done.status !== 'done') throw new Error(done.error || t('The picture could not be enlarged.'));
        adoptServerScene(done.result.scene);
        toast(t('The picture is ×{factor} larger now, nothing invented.', {factor}));
      } catch (error) { fail(error); }
      event.target.disabled = false;
    };
    plateSection.append(h('div', {class: 'actions'},
      h('button', {class: 'plain', onclick: faithful(2)}, t('Larger ×2, faithful (WinkyUpscaler)')),
      h('button', {class: 'plain', onclick: faithful(4)}, t('×4, faithful'))),
      h('div', {class: 'actions'},
      h('button', {class: 'plain', onclick: sharpen(2)}, t('Larger and sharper ×2 (ImageSR)')),
      h('button', {class: 'plain', onclick: sharpen(1)}, t('Sharper, same size (ImageSR)'))));
    plateSection.append(h('p', {class: 'note'}, t('The camera stands exactly where the photo was taken. Do not move it or change its lens: look closer with «Closer». Put people and things in front: the scan hides them where something of the photo stands before them. Capture, then «Realistic» or «Make it more real» joins them into one photo.')));
  }
  if (camera.plate && !camera.plate_background) {
    plateSection.append(fieldRow(t('Opacity'), slider(camera.plate_opacity ?? 0.5, 0, 1, 0.05, (value, final) => { changeCamera(camera, {plate_opacity: value}, final); refreshPlate(); })));
    plateSection.append(fieldRow(t('Size'), slider(camera.plate_scale || 1, 0.2, 3, 0.01, (value, final) => { changeCamera(camera, {plate_scale: value}, final); refreshPlate(); }), t('1: as large as fits the frame')));
    plateSection.append(fieldRow(t('Left / right'), slider(camera.plate_x || 0, -0.5, 0.5, 0.005, (value, final) => { changeCamera(camera, {plate_x: value}, final); refreshPlate(); })));
    plateSection.append(fieldRow(t('Up / down'), slider(camera.plate_y || 0, -0.5, 0.5, 0.005, (value, final) => { changeCamera(camera, {plate_y: value}, final); refreshPlate(); })));
    // Camera projection: the photo thrown from this camera onto the clay, so the set takes the real colours (and frames carry them).
    plateSection.append(h('label', {class: 'check', title: t('Once the camera and the picture match the set, the picture is thrown from this camera onto the walls, floor and furniture it sees, as a projector would. Frames then show the real colours, and Restore the capture invents much less. Up to 4 cameras.')},
      h('input', {type: 'checkbox', checked: Boolean(camera.project), onchange: (event) => { changeCamera(camera, {project: event.target.checked}); renderInspector(); }}),
      t('Project the picture onto the clay')));
    if ((camera.plate_scale || 1) !== 1 || camera.plate_x || camera.plate_y) {
      plateSection.append(h('div', {class: 'actions'}, h('button', {class: 'plain', onclick: () => { changeCamera(camera, {plate_scale: 1, plate_x: 0, plate_y: 0}); refreshPlate(); renderInspector(); }}, t('Back to its size'))));
    }
    plateSection.append(h('div', {class: 'actions'}, h('button', {class: 'plain', onclick: choosePlate}, t('Another picture…')),
      h('button', {class: 'plain', onclick: () => { changeCamera(camera, {plate: ''}); refreshPlate(); renderInspector(); }}, t('Remove the picture'))));
  } else if (!camera.plate) {
    plateSection.append(h('div', {class: 'actions'}, h('button', {class: 'plain', onclick: choosePlate}, t('Choose a picture…'))));
  }
  if (!camera.plate_background) plateSection.append(h('p', {class: 'note'}, t('Look through the camera with the picture over it. First match the camera: change the lens, the position and "Looks at" until the floor, the walls and the corners fall on the picture’s. Then move and scale the objects onto it. The picture never goes into frames.')));
  panel.append(plateSection);
  // v305: the shot's notes, for the storyboard (Previs's own «Where …» notes of a tour are not shown here)
  const ownNotes = (camera.notes || '').startsWith('Where ') ? '' : camera.notes || '';
  panel.append(fieldRow(t('Notes for the storyboard'), h('textarea', {class: 'field', rows: 2, style: 'min-height:48px', placeholder: t('What happens in this shot, the action, the sound…'),
    onchange: (event) => changeCamera(camera, {notes: event.target.value.trim()})}, ownNotes)));
  const shots = state.sr.production?.shots || [];
  if (shots.length) {
    panel.append(fieldRow(t('For shot'), h('select', {onchange: (event) => {
      const shot = shots.find((entry) => entry.id === event.target.value);
      changeCamera(camera, {shot: event.target.value, ...(shot && /^Camera \d+$/.test(camera.name) ? {name: shotName(shot)} : {})});
      if (shot) { state.scene.link.shot = shot.id; renderBar(); }
    }}, h('option', {value: ''}, t('No shot')), shots.map((shot, index) => h('option', {value: shot.id, selected: shot.id === camera.shot}, `${index + 1}. ${shotName(shot)}`)))));
  }
  const looking = state.view === camera.id;
  panel.append(h('div', {class: 'actions'},
    h('button', {class: `plain${looking ? ' on' : ''}`, onclick: () => setView(looking ? 'editor' : camera.id)}, looking ? t('Back to free view') : t('Look through')),
    h('button', {class: 'plain', title: t('Put this camera where you are looking from'), disabled: looking, onclick: () => changeCamera(camera, stage.viewAsCamera())}, t('Match my view')),
    h('button', {class: 'plain', title: t('Figures floating or sunk, hands or feet inside furniture, heads cut by the frame or hidden: before making it realistic'),
      onclick: () => shotCheckDialog(camera)}, t('Check the shot'))));
  panel.append(h('p', {class: 'note'}, looking ? t('Drag in the view to move this camera; scroll to dolly in or out.') : t('Double-click a camera in the list to look through it.')));
  panel.append(h('div', {class: 'actions'}, h('button', {class: 'plain', onclick: duplicateSelection}, t('Duplicate')), h('button', {class: 'plain danger', onclick: removeSelection}, t('Delete'))));
}

function renderSceneInspector(panel) {
  const scene = state.scene;
  panel.append(h('h3', {}, t('The set')), h('div', {class: 'sub'}, t('{objects} objects, {cameras} cameras', {objects: scene.objects.length, cameras: scene.cameras.length})));
  panel.append(fieldRow(t('Title'), textInput(scene.title, (value) => { scene.title = value || scene.title; commit(); renderBar(); })));
  // The floors of a house: name and height of each floor's level.
  const cast = castSection();  // v313
  if (cast) panel.append(cast);
  panel.append(studioRow(null));  // v310
  const levelsSection = h('div', {class: 'section'}, h('h2', {}, t('Floors')));
  for (const level of sceneLevels()) {
    const name = h('input', {type: 'text', value: level.name, placeholder: levelName({...level, name: ''})});
    name.addEventListener('change', () => { scene.levels = sceneLevels().map((entry) => entry.id === level.id ? {...entry, name: name.value.trim()} : entry); commit(); renderPanels(); });
    const height = h('input', {type: 'number', step: 0.05, value: level.elevation, style: 'width:80px', title: t('Height of this floor, in metres')});
    height.addEventListener('change', () => {
      // The floor's objects go up or down with it.
      const value = Number(height.value) || 0, delta = value - level.elevation;
      scene.levels = sceneLevels().map((entry) => entry.id === level.id ? {...entry, elevation: value} : entry);
      for (const item of scene.objects.filter((entry) => (entry.level || 0) === level.id)) { item.position = [item.position[0], round(item.position[1] + delta, 3), item.position[2]]; stage.updateObject(item); }
      commit();
      renderPanels();
    });
    levelsSection.append(h('div', {class: 'field-row'}, h('label', {}, levelName({...level, name: ''})), h('div', {style: 'display:flex;gap:6px'}, name, height)));
  }
  levelsSection.append(h('div', {class: 'actions'}, h('button', {class: 'plain', onclick: addLevel}, t('Add a floor'))));
  panel.append(levelsSection);
  panel.append(fieldRow(t('Frame'), h('select', {onchange: (event) => { scene.aspect = event.target.value; stage.aspect = scene.aspect; stage.load(scene); commit(); }},
    Object.keys(ASPECTS).map((aspect) => h('option', {value: aspect, selected: aspect === scene.aspect}, aspect)))));
  panel.append(fieldRow(t('Sun from'), slider(scene.lighting.sun_azimuth, -180, 180, 1, (value, final) => { scene.lighting.sun_azimuth = value; stage.applyLighting(scene.lighting); if (final) commit(); }, t('degrees around the set'))));
  panel.append(fieldRow(t('Sun height'), slider(scene.lighting.sun_elevation, 5, 90, 1, (value, final) => { scene.lighting.sun_elevation = value; stage.applyLighting(scene.lighting); if (final) commit(); }, t('degrees above the horizon'))));
  panel.append(h('div', {class: 'actions'},
    h('label', {class: 'check'}, h('input', {type: 'checkbox', checked: scene.lighting.ground, onchange: (event) => { scene.lighting.ground = event.target.checked; stage.applyLighting(scene.lighting); commit(); }}), t('Endless floor')),
    h('label', {class: 'check', title: t('Rooms made from photos take the colours of their photos: each wall, piece, door and painting (its picture too). Off: all grey clay.')},
      h('input', {type: 'checkbox', checked: scene.lighting.photo_colors !== false, onchange: (event) => { scene.lighting.photo_colors = event.target.checked; stage.applyLighting(scene.lighting); commit(); }}), t('Photo colours')),
    h('label', {class: 'check', title: t('Draw scans in clay grey instead of their colours')}, h('input', {type: 'checkbox', checked: stage.clayScans, onchange: (event) => stage.setClayScans(event.target.checked)}), t('Scans in clay'))));
  panel.append(h('div', {class: 'section'}, h('p', {class: 'note'}, t('Click something to change it. W, E and R move, turn and scale; P poses a figure; C looks through the camera; Space captures a frame; Ctrl+Z undoes.'))));
}

// Viewport tools ----------------------------------------------------------------------------------------------------------------------------

function renderTools() {
  const tools = $('#tools');
  tools.replaceChildren();
  if (!state.scene) return;
  const views = h('select', {title: t('Look from'), onchange: (event) => setView(event.target.value)},
    h('option', {value: 'editor', selected: state.view === 'editor'}, t('Free view')),
    state.scene.cameras.map((camera) => h('option', {value: camera.id, selected: state.view === camera.id}, t('Through {name}', {name: camera.name}))));
  const modes = h('div', {class: 'groupbox'}, [['translate', t('Move'), 'W'], ['rotate', t('Turn'), 'E'], ['scale', t('Scale'), 'R']].map(([mode, label, key]) =>
    h('button', {class: state.mode === mode ? 'on' : '', title: t('{label} ({key})', {label, key}), onclick: () => setMode(mode)}, label)));
  const toggles = h('div', {class: 'groupbox'},
    h('button', {class: state.snap ? 'on' : '', title: t('Snap to 10 cm and 15°'), onclick: () => { state.snap = !state.snap; stage.setSnap(state.snap); renderTools(); }}, t('Snap')),
    h('button', {class: state.measuring ? 'on' : '', title: t('Click two points to measure (M)'), onclick: () => toggleMeasure()}, t('Measure')),
    h('button', {title: t('Show the whole set'), onclick: () => { if (state.view !== 'editor') setView('editor'); stage.frameAll(); }}, t('Frame all')),
    // v112: the house's plans on their floors, like sheets of paper, to see where one is (never in a captured frame)
    (state.scene.plan_sheets || []).length ? h('button', {class: state.planSheets ? 'on' : '', title: t('Show each storey’s plan on its floor, to see where you are (it never shows in a frame)'),
      onclick: () => { state.planSheets = !state.planSheets; try { localStorage.setItem('previs3d:plan-sheets', state.planSheets ? '1' : '0'); } catch { /* not kept */ } applyPlanSheets(); renderTools(); }}, t('Plan')) : null);
  const history = h('div', {class: 'groupbox'},
    h('button', {title: t('Undo (Ctrl+Z)'), disabled: state.history.length < 2, onclick: undo}, t('Undo')),
    h('button', {title: t('Redo (Ctrl+Shift+Z)'), disabled: !state.future.length, onclick: redo}, t('Redo')));
  tools.append(views, modes, toggles, history);
  updateLensLabel();
}

function setMode(mode) {
  state.mode = mode;
  stage.setMode(mode);
  renderTools();
}

function togglePoseMode() {
  if (!state.poseMode) state.figureTab = 'pose';  // v319: its joints are in that tab
  const item = findSelection();
  if (!item || item.type !== 'figure') return;
  state.poseMode = !state.poseMode;
  state.joint = null;
  stage.setPoseMode(state.poseMode);
  renderInspector();
}

function toggleMeasure(on = !state.measuring) {
  state.measuring = on;
  const panel = $('#measure');
  if (on) {
    stage.startMeasure();
    panel.hidden = false;
    panel.replaceChildren(h('span', {}, t('Click two points.')), h('button', {class: 'plain', onclick: () => toggleMeasure(false)}, t('Done')));
  } else {
    stage.stopMeasure();
    panel.hidden = true;
  }
  renderTools();
}

function clearView(camera) {
  const found = stage.clearView(camera.id);
  if (!found.hide.length && !found.planes.length) {
    toast(t('Nothing found in the way of this camera. Put "Looks at" on what you want to see, or click what is in the way.'), 'error');
    return;
  }
  changeCamera(camera, {hide_objects: [...new Set([...(camera.hide_objects || []), ...found.hide])], cut_planes: [...(camera.cut_planes || []), ...found.planes].slice(0, 8), cut: 0});
  const names = found.hide.map((id) => findObject(id)?.name).filter(Boolean);
  const parts = [];
  if (names.length) parts.push(names.join(', '));
  if (found.planes.length) parts.push(found.planes.length > 1 ? t('{count} cuts along the surfaces in the way', {count: found.planes.length}) : t('1 cut along the surface in the way'));
  toast(t('Taken out of this camera: {what}. If something is still in the way, click it.', {what: parts.join('; ')}));
  renderInspector();
}

function toggleRemoving(camera, on = state.removing !== camera?.id) {
  state.removing = on && camera ? camera.id : null;
  stage.removing = state.removing;
  stage.host.classList.toggle('removing', !!state.removing);
  const panel = $('#measure');
  if (state.removing) {
    if (state.measuring) toggleMeasure(false);
    if (state.view !== camera.id) setView(camera.id);
    panel.hidden = false;
    panel.replaceChildren(h('span', {}, t('Click what is in the way: a clay object is left out of this camera, a scan is cut along the surface you click.')), h('button', {class: 'plain', onclick: () => toggleRemoving(camera, false)}, t('Done')));
  } else {
    panel.hidden = true;
  }
  renderInspector();
}

function onRemove(result) {
  const camera = findCamera(state.removing);
  if (!camera) return;
  if (!result) { toast(t('Nothing there to take out.'), 'error'); return; }
  if (result.hide) {
    changeCamera(camera, {hide_objects: [...new Set([...(camera.hide_objects || []), result.hide])]});
    toast(t('{name} is left out of this camera.', {name: result.name}));
  } else if (!result.keepsTarget) {
    toast(t('That cut would take out what the camera looks at too. Click nearer to the camera, or move "Looks at".'), 'error');
    return;
  } else if ((camera.cut_planes || []).length >= 8) {
    toast(t('This camera already has 8 cuts. Use "Show everything" and start again.'), 'error');
    return;
  } else {
    changeCamera(camera, {cut_planes: [...(camera.cut_planes || []), result.plane], cut: 0});
    toast(t('Cut along the surface you clicked. Undo takes it back.'));
  }
  renderInspector();
}

function onMeasure(distance) {
  const panel = $('#measure');
  if (distance === null) {
    panel.replaceChildren(h('span', {}, t('Click the second point.')), h('button', {class: 'plain', onclick: () => toggleMeasure(false)}, t('Done')));
    return;
  }
  const item = state.selection?.kind === 'object' ? findObject(state.selection.id) : null;
  const scalable = item && ['scan', 'asset', 'box', 'cylinder', 'sphere', 'cone', 'wall', 'stairs', 'plane', 'gable', 'slope'].includes(item.type);
  const wanted = h('input', {type: 'number', step: 0.01, min: 0.01, value: round(distance, 2)});
  panel.replaceChildren(h('strong', {}, `${round(distance, 2)} m`),
    scalable ? h('span', {}, t('Should be')) : h('span', {class: 'note'}, t('Select a scan or a model to scale it from a measurement.')),
    scalable ? wanted : null, scalable ? h('span', {}, 'm') : null,
    scalable ? h('button', {class: 'primary', onclick: () => {
      const factor = (+wanted.value) / distance;
      if (!Number.isFinite(factor) || factor <= 0) return;
      changeObject(item, {scale: item.scale.map((value) => round(value * factor, 4))});
      toast(t('{name} scaled by {factor}.', {name: item.name, factor: round(factor, 3)}));
      toggleMeasure(false);
    }}, t('Scale {name}', {name: item.name})) : null,
    h('button', {class: 'plain', onclick: () => toggleMeasure(false)}, t('Done')));
}

function updateLensLabel() {
  const camera = state.view !== 'editor' ? findCamera(state.view) : null;
  $('#lens-label').textContent = camera ? t('{camera}, {lens} mm, {aspect}', {camera: camera.name, lens: Math.round(camera.lens), aspect: state.scene.aspect}) : '';
}

function onFrameRect(rect) {
  const guide = $('#frame-guide');
  guide.hidden = !rect;
  if (rect) Object.assign(guide.style, {left: `${rect.x}px`, top: `${rect.y}px`, width: `${rect.width}px`, height: `${rect.height}px`});
  refreshPlate();
}

// The reference picture of the camera looked through, over its view (see the camera inspector).
function refreshPlate() {
  const plate = $('#plate');
  if (!plate) return;
  const camera = state.view !== 'editor' ? findCamera(state.view) : null;
  const src = camera?.plate && !camera.plate_background ? api.fileUrl(state.scene.id, camera.plate) : '';  // v287: a background is drawn by the set
  plate.hidden = !src;
  if (src && plate.dataset.src !== src) { plate.src = src; plate.dataset.src = src; }
  if (src) {
    plate.style.opacity = String(camera.plate_opacity ?? 0.5);
    plate.style.transform = `translate(${(camera.plate_x || 0) * 100}%, ${(camera.plate_y || 0) * 100}%) scale(${camera.plate_scale || 1})`;
  }
}

// Layout by Deepy ---------------------------------------------------------------------------------------------------------------------------

function shotContext() {
  const production = state.sr.production;
  const shot = production?.shots?.find((entry) => entry.id === state.scene.link?.shot);
  if (!shot) {  // v313: with no shot chosen, the people of the production all the same
    const people = castPeople();
    return people.length ? `Cast of the production (put only the people the description mentions; set each figure's cast field to its id and its name to the person's): ${people.map((member) => `${member.name} [id ${member.id}]${member.description ? `: ${member.description}` : ''}`).join('; ')}` : '';
  }
  const cast = (production.cast || []).filter((member) => (shot.cast || []).includes(member.id));
  return [`Shot: ${shotName(shot)}`, shot.intent ? `What happens: ${shot.intent}` : '', shot.camera ? `Camera: ${shot.camera}` : '', shot.duration_s ? `Length: ${shot.duration_s} s` : '',
    cast.length ? `Cast (set each figure's cast field to its id): ${cast.map((member) => `${member.name} [id ${member.id}]${member.description ? `: ${member.description}` : ''}`).join('; ')}` : ''].filter(Boolean).join('\n');
}

// v254 (the user: «put the photos of the characters, as in Showrunner's cast, and have them applied to the 3D figures»): the people of the
// description, each with a photo, a name and a body; Deepy lays out one figure for each, named so, and each takes her photo
const briefPeople = {people: [], paint: true};

function renderBriefPeople() {
  const count = $('#brief-people-count');
  if (count) count.textContent = briefPeople.people.length ? `(${briefPeople.people.length})` : '';
}

function briefPeopleDialog() {
  const list = h('div', {});
  const bodyLabels = {woman: t('Woman'), man: t('Man'), child: t('Boy or girl')};
  const show = () => list.replaceChildren(...briefPeople.people.map((person, index) => h('div', {class: 'actions', style: 'margin:6px 0;align-items:center'},
    h('img', {src: person.thumb, style: 'width:56px;height:56px;object-fit:cover;border-radius:6px', alt: person.name}),
    h('input', {type: 'text', class: 'field', value: person.name, placeholder: t('Name'), style: 'width:10em', oninput: (event) => { person.name = event.target.value; }}),
    h('select', {onchange: (event) => { person.body = event.target.value; }}, Object.entries(bodyLabels).map(([value, label]) => h('option', {value, selected: value === person.body}, label))),
    h('button', {class: 'plain small danger', type: 'button', onclick: () => { briefPeople.people.splice(index, 1); show(); renderBriefPeople(); }}, '✕'))));
  const fromFiles = () => {
    const input = h('input', {type: 'file', accept: 'image/*', multiple: true, style: 'display:none'});
    document.body.append(input);
    input.addEventListener('change', () => {
      input.remove();
      for (const file of input.files) {
        if (briefPeople.people.length >= 12) break;
        briefPeople.people.push({file, thumb: URL.createObjectURL(file), name: file.name.replace(/\.[^.]+$/, '').replace(/[_-]+/g, ' ').slice(0, 40), body: 'woman'});
      }
      show();
      renderBriefPeople();
    });
    input.click();
  };
  const cast = (state.sr.production?.cast || []).filter((member) => member.master && !member.place);
  const fromCast = (event) => popover(event.currentTarget, cast.map((member) => [member.name, () => {
    if (briefPeople.people.some((person) => person.member === member.id) || briefPeople.people.length >= 12) return;
    briefPeople.people.push({member: member.id, url: showrunner.fileUrl(state.scene.link.production, member.master), thumb: showrunner.fileUrl(state.scene.link.production, member.master),
      name: member.name, body: /\b(man|home|hombre|boy|noi)\b/i.test(member.description || '') ? 'man' : 'woman'});
    show();
    renderBriefPeople();
  }]));
  const paint = h('input', {type: 'checkbox', checked: briefPeople.paint, onchange: (event) => { briefPeople.paint = event.target.checked; }});
  show();
  openDialog(h('h3', {}, t('The people of the scene')),
    h('p', {class: 'note'}, t('A photo of each person, with the name you use for her in the description. Deepy lays out one figure for each, with that name; then each figure takes her photo.')),
    list,
    h('div', {class: 'actions'}, h('button', {class: 'plain', type: 'button', onclick: fromFiles}, t('+ A person with a photo')),
      cast.length ? h('button', {class: 'plain', type: 'button', onclick: fromCast}, t('From the cast…')) : null),
    h('label', {class: 'check'}, paint, ' ', t('Paint each figure with her photo (a realistic body, SAM 3D Body; in the pose Deepy gives her)')),
    h('p', {class: 'note'}, t('Without it, the photo is only for the realistic picture.')),
    h('div', {class: 'buttons'}, h('button', {class: 'primary', onclick: closeDialog}, t('Done'))));
}

// v313 (the user: «that each figure already has the photo of the person of the cast, and that figure is understood to be that person»)
const castLook = () => localStorage.getItem('previs3d:cast-look') !== '0';
const bodyOf = (member) => {
  const words = `${member.role || ''} ${member.description || ''}`.toLowerCase();
  const says = (list) => new RegExp(`(^|[^\\p{L}])(${list})($|[^\\p{L}])`, 'u').test(words);
  if (says('boy|girl|child|kid|toddler|nen|nena|niño|niña')) return 'child';
  if (says('woman|girlfriend|lady|she|her|female|mother|wife|dona|noia|mujer|chica|senyora|mare')) return 'woman';
  if (says('man|guy|he|his|male|father|husband|home|noi|hombre|chico|senyor|pare')) return 'man';
  return '';
};
const castPeople = () => (state.sr.production?.cast || []).filter((member) => !member.place);

// The figure is this person: her name, her words and her photo, and (when wanted) her look painted on a realistic 3D body
async function playAs(item, member, paint = castLook()) {
  const body = bodyOf(member);
  const same = item.cast === member.id;
  changeObject(item, {cast: member.id, name: member.name || item.name, ...(same && item.description ? {} : {description: member.description || ''}),
    ...(body && body !== item.body ? {body, height: BODY_HEIGHTS[body]} : {})});
  renderPanels();
  if (!member.master) { toast(t('{name} has no picture in Showrunner yet: only the name and the description were taken.', {name: member.name}), 'error'); return; }
  try {
    const picture = await fetch(showrunner.fileUrl(state.scene.link.production, member.master));
    if (!picture.ok) throw new Error(t('The picture of {name} could not be read.', {name: member.name}));
    const blob = await picture.blob();
    const file = new File([blob], `cast.${({'image/jpeg': 'jpg', 'image/webp': 'webp'})[blob.type] || 'png'}`, {type: blob.type || 'image/png'});
    await save();
    const given = await api.castPhoto(state.scene.id, item.id, file, member.name || '', body, paint);
    const fresh = await api.scene(state.scene.id);
    adoptServerScene(fresh.scene);
    if (given.job) { state.jobs.push(given.job); renderJobs(); pollJobs(); }
    toast(given.job ? t('{name}: photo given. Her look on the 3D figure takes a moment.', {name: member.name}) : t('{name}: photo given. The realistic picture will draw this person.', {name: member.name}));
  } catch (error) { fail(error); }
}

// Figures that Deepy laid out for someone of the cast (their cast field) and have no photo yet: they get it by themselves
async function castToFigures() {
  for (const member of castPeople()) {
    const figure = state.scene?.objects.find((item) => item.type === 'figure' && item.cast === member.id && !item.photo);
    if (figure && member.master) await playAs(figure, member);
  }
}

// Showrunner's cast beside the set: who is in it, and who can be put in it
function castSection() {
  const people = castPeople();
  if (!people.length) return null;
  const shot = state.sr.production.shots?.find((entry) => entry.id === state.scene.link?.shot);
  const inShot = new Set(shot?.cast || []);
  const look = h('input', {type: 'checkbox', checked: castLook(), onchange: () => localStorage.setItem('previs3d:cast-look', look.checked ? '1' : '0')});
  const row = (member) => {
    const figure = state.scene.objects.find((item) => item.type === 'figure' && item.cast === member.id);
    const free = state.scene.objects.filter((item) => item.type === 'figure' && !item.cast);
    const put = (event) => popover(event.currentTarget, [[t('A new figure'), () => {
      addObject('figure');
      const added = findSelection();
      if (added?.type === 'figure') playAs(added, member);
    }], ...free.map((item) => [t('It is «{name}»', {name: item.name}), () => playAs(item, member)])]);
    return h('div', {class: 'cast-row'}, member.master ? h('img', {src: showrunner.fileUrl(state.scene.link.production, member.master), alt: ''}) : h('span', {class: 'cast-none'}, '?'),
      h('span', {class: 'cast-name', title: member.description || ''}, member.name, inShot.has(member.id) ? h('em', {}, ` · ${t('in this shot')}`) : null),
      figure ? h('button', {class: 'plain small', type: 'button', onclick: () => select({kind: 'object', id: figure.id})}, t('In the set')) : h('button', {class: 'plain small', type: 'button', onclick: put}, t('Put in the set…')),
      figure ? h('button', {class: 'plain small', type: 'button', title: t('Take the picture and the words again from Showrunner'), onclick: () => playAs(figure, member)}, '↻') : null);
  };
  return h('div', {class: 'section'}, h('h2', {}, t('The cast of «{title}»', {title: state.sr.production.title || ''})), [...people].sort((a, b) => inShot.has(b.id) - inShot.has(a.id)).map(row),
    h('label', {class: 'check', title: t('A realistic body painted from the photo (SAM 3D Body and Qwen Image 2.1)')}, look, t('With their look in 3D')));
}

// once Deepy has laid out the set: the photos to the figures named so
async function giveBriefPeople(jobId, people, paint) {
  const done = await waitForJob(jobId);
  if (done.status !== 'done') return;
  try {
    const photos = [];
    for (const person of people) photos.push(person.file || new File([await (await fetch(person.url)).blob()], `${person.name || 'person'}.png`, {type: 'image/png'}));
    const result = await api.castPhotos(state.scene.id, photos, people.map(({name, body}) => ({name, body})), paint);
    for (const job of result.jobs || []) state.jobs.push(job);
    const fresh = await api.scene(state.scene.id);
    adoptServerScene(fresh.scene);
    renderJobs();
    pollJobs();
    toast(result.missing?.length ? t('Photos given to {count} figures; no figure for {names}.', {count: result.matched.length, names: result.missing.join(', ')})
      : t('Photos given to {count} figures.', {count: result.matched.length}));
  } catch (error) { fail(error); }
}

async function layOut(event) {
  event?.preventDefault();
  if (!state.scene) return showSets();
  const request = $('#brief-text').value.trim();
  if (!request) { toast(t('Describe the set first: the place, who is in it and what they do.'), 'error'); $('#brief-text').focus(); return; }
  if (!state.status?.deepy?.available) { toast(state.status?.deepy?.reason || t('Deepy is not available.'), 'error'); return; }
  const keep = state.scene.objects.length > 0;
  if (keep && !window.confirm(t('Deepy will rework the set from your description and keep the objects you placed unless the description changes them. Continue?'))) return;
  try {
    await save();
    const people = briefPeople.people.filter((person) => person.name.trim());
    const cast = people.length ? `\n\nThe people in this set (one figure for each, named exactly so, with this body): ${people.map((person) => `${person.name.trim()} (${person.body === 'child' ? 'a child' : `a ${person.body}`})`).join('; ')}.` : '';
    const job = await api.build(state.scene.id, request + cast, shotContext(), $('#brief-models').checked, keep);
    state.jobs.push(job);
    showBusy(job);
    pollJobs();
    if (people.length) giveBriefPeople(job.id, [...people], briefPeople.paint);
  } catch (error) { fail(error); }
}

function showBusy(job) {
  const busy = $('#busy');
  if (!job) { busy.hidden = true; return; }
  busy.hidden = false;
  busy.replaceChildren(h('div', {class: 'card', role: 'status'},
    h('strong', {}, job.label?.startsWith('Room from photos') ? t('Deepy is building the room from the photos') : t('Deepy is laying out the set')),
    h('div', {class: 'note'}, tServer(job.text)),
    h('progress', {max: 1, value: job.progress || 0, style: 'width:100%;accent-color:#f2c230'}),
    h('div', {class: 'actions'}, h('button', {class: 'plain', onclick: () => api.cancelJob(job.id).catch(fail)}, t('Stop')))));
}

// Models, imports and scans -----------------------------------------------------------------------------------------------------------------

async function generateModel(item) {
  try {
    await save();
    const job = await api.makeModel(state.scene.id, item.id);
    state.jobs.push(job);
    renderJobs();
    renderInspector();
    pollJobs();
  } catch (error) { fail(error); }
}

function openDialog(...content) {
  const dialog = $('#dialog');
  dialog.replaceChildren(h('div', {class: 'inner'}, ...content));
  if (!dialog.open) dialog.showModal();
  return dialog;
}

function closeDialog() { $('#dialog').close(); }

// v297 (the user: «a guide-tutorial for the people who use Previs»): GUIA.md / GUIDE.md, the same text as on GitHub, shown here in the
// chosen language. A small Markdown reader: headings, paragraphs, lists, tables, bold, italics, code and links (the index jumps inside it).
const guideSlug = (text) => text.toLowerCase().replace(/[^\p{L}\p{N}\s-]/gu, '').trim().replace(/\s/g, '-');

function guideInline(text) {
  const escape = (value) => value.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  return escape(text)
    .replace(/`([^`]+)`/g, '<code>$1</code>')
    .replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>')
    .replace(/(^|[^*])\*([^*]+)\*/g, '$1<em>$2</em>')
    .replace(/\[([^\]]+)\]\(([^)\s]+)\)/g, (all, label, href) => `<a href="${href.replace(/"/g, '')}">${label}</a>`);
}

function guideHtml(markdown) {
  const lines = markdown.replace(/\r/g, '').split('\n');
  const out = [];
  let list = null, paragraph = [];
  const flush = () => {
    if (paragraph.length) { out.push(`<p>${guideInline(paragraph.join(' '))}</p>`); paragraph = []; }
    if (list) { out.push(`</${list}>`); list = null; }
  };
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i];
    const heading = line.match(/^(#{1,4})\s+(.*)$/);
    if (heading) {
      flush();
      const level = Math.min(heading[1].length + 1, 5);
      out.push(`<h${level} id="guide-${guideSlug(heading[2])}">${guideInline(heading[2])}</h${level}>`);
      continue;
    }
    if (/^\s*\|.*\|\s*$/.test(line)) {
      flush();
      const rows = [];
      while (i < lines.length && /^\s*\|.*\|\s*$/.test(lines[i])) rows.push(lines[i++]);
      i--;
      const cells = (row) => row.trim().replace(/^\||\|$/g, '').split('|').map((cell) => cell.trim());
      const body = rows.filter((row, index) => !(index === 1 && /^[\s|:-]+$/.test(row)));
      out.push('<table>' + body.map((row, index) => '<tr>' + cells(row).map((cell) =>
        index === 0 ? `<th>${guideInline(cell)}</th>` : `<td>${guideInline(cell)}</td>`).join('') + '</tr>').join('') + '</table>');
      continue;
    }
    if (/^---+\s*$/.test(line)) { flush(); continue; }  // each section has its own line above it
    const item = line.match(/^(\s*)([-*]|\d+\.)\s+(.*)$/);
    if (item) {
      if (paragraph.length) { out.push(`<p>${guideInline(paragraph.join(' '))}</p>`); paragraph = []; }
      const kind = /\d/.test(item[2]) ? 'ol' : 'ul';
      const nested = item[1].length >= 2;
      if (!nested && list !== kind) { if (list) out.push(`</${list}>`); out.push(`<${kind}>`); list = kind; }
      let text = item[3];
      while (i + 1 < lines.length && /^\s{2,}\S/.test(lines[i + 1]) && !/^\s*([-*]|\d+\.)\s/.test(lines[i + 1])) text += ' ' + lines[++i].trim();
      out.push(`<li${nested ? ' class="nested"' : ''}>${guideInline(text)}</li>`);
      continue;
    }
    if (!line.trim()) { flush(); continue; }
    if (list) { out.push(`</${list}>`); list = null; }
    paragraph.push(line.trim());
  }
  flush();
  return out.join('\n');
}

async function guideDialog(language = LANGUAGE) {
  if (typeof language !== 'string') language = LANGUAGE;  // a click event when opened by the button
  let text = '';
  try { text = (await api.guide(language)).text; } catch (error) { fail(error); return; }
  if (!text) { toast(t('The guide is missing from the plugin folder.')); return; }
  const body = h('div', {class: 'guide'});
  body.innerHTML = guideHtml(text);
  body.addEventListener('click', (event) => {
    const link = event.target.closest('a');
    if (!link) return;
    const href = link.getAttribute('href') || '';
    event.preventDefault();
    if (href.startsWith('#')) body.querySelector(`#guide-${CSS.escape(decodeURIComponent(href.slice(1)))}`)?.scrollIntoView({behavior: 'smooth', block: 'start'});
    else if (/^https?:/.test(href)) window.open(href, '_blank', 'noopener');
    else if (/GUIDE\.md$/.test(href)) guideDialog('en');
    else if (/GUIA\.md$/.test(href)) guideDialog('ca');
  });
  openDialog(body, h('div', {class: 'buttons'}, h('button', {type: 'button', class: 'primary', onclick: closeDialog}, t('Close'))));
}

// v214 (the user: «a woman sitting on the desk's chair: I say where on the 3D mesh, and give her a real photo of the woman»): a person
// said in words (who, doing what, where) or clicked onto the mesh: on a chair or a sofa she sits on its seat facing its front, on a bed she
// lies on it, elsewhere she stands where the click was facing the camera. Her photo is kept with her and given to the realistic picture.
const W = (words) => new RegExp(`(?<!\\p{L})(${words})(?!\\p{L})`, 'iu');  // whole words, accents included
const PERSON_BODY = [[W('dona|senyora|noia|mujer|señora|chica|woman|lady|girl'), 'woman'], [W('nen|nena|infant|criatura|niño|niña|child|kid|boy'), 'child'],
  [W('home|senyor|noi|hombre|señor|chico|man|guy'), 'man']];
const PERSON_POSE = [[W('nedant|nedar|neda|nada|nadando|nadar|swimming|swims|swim'), 'swim'],  // v295: before «in the pool» says anything
  [W('surant|flotant|flotando|flota|floating|floats'), 'lying'],
  [W('asseguda|assegut|sentada|sentado|sitting|seated|sits'), 'sit'], [W('estirada|estirat|ajaguda|ajagut|dormint|tumbada|tumbado|acostada|acostado|lying|asleep'), 'lying'],
  [W('caminant|caminando|walking'), 'walk'], [W('corrent|corriendo|running'), 'run'], [W('agenollada|agenollat|arrodillada|arrodillado|kneeling'), 'kneel'],
  [W('ajupida|ajupit|agachada|agachado|crouching'), 'crouch'], [W('saludant|saludando|waving'), 'wave'], [W('assenyalant|señalando|pointing'), 'point'],
  [W('braços creuats|braços plegats|brazos cruzados|arms crossed'), 'arms_crossed'], [W('dret|dreta|de peu|de pie|standing'), 'stand']];
const PERSON_SEATS = [[W('cadira|silla|chair'), ['chair']], [W('sofà|sofa|couch'), ['sofa']], [W('butaca|sillón|armchair'), ['armchair']],
  [W('tamboret|taburete|stool'), ['stool']], [W('banc|banco|bench'), ['bench']], [W('llit|cama|bed'), ['bed']], [W('gandula|tumbona|lounger'), ['lounger']]];
const SEATED = ['chair', 'sofa', 'armchair', 'stool', 'bench', 'lounger', 'pouf'];

// v313: a box that is a sofa by its name alone is a seat too (its shape is not written, only drawn)
const asSeat = (target) => (target && !target.shape && target.type === 'box' ? {...target, shape: shapeFor(target)} : target);

// The seat a figure is on or beside (less than a step from it), if any
function seatBeside(item) {
  const near = state.scene.objects.map(asSeat).filter((entry) => SEATED.includes(entry.shape) && (entry.level || 0) === (item.level || 0)).map((entry) => {
    const turn = (entry.rotation?.[1] || 0) * Math.PI / 180, dx = item.position[0] - entry.position[0], dz = item.position[2] - entry.position[2];
    const across = Math.abs(dx * Math.cos(turn) - dz * Math.sin(turn)) - (entry.size?.w || 0.5) * (entry.scale?.[0] || 1) / 2;
    const along = Math.abs(dx * Math.sin(turn) + dz * Math.cos(turn)) - (entry.size?.d || 0.5) * (entry.scale?.[2] || 1) / 2;
    return {entry, away: Math.hypot(Math.max(0, across), Math.max(0, along)), slide: dx * Math.cos(turn) - dz * Math.sin(turn), turn};
  }).filter((found) => found.away < 0.6).sort((a, b) => a.away - b.away)[0];
  if (!near) return null;
  const place = personOn(near.entry, {height: item.height, pose: 'sit'});
  // on a long seat she stays where she was along it, within its arms
  const free = Math.max(0, (near.entry.size?.w || 0.5) * (near.entry.scale?.[0] || 1) / 2 - 0.42);
  const slide = Math.max(-free, Math.min(free, near.slide));
  return {...place, position: [round(place.position[0] + Math.cos(near.turn) * slide, 3), place.position[1], round(place.position[2] - Math.sin(near.turn) * slide, 3)]};
}

// The top of a seat or a bed, from how furniture.js builds it
function seatHeight(target) {
  const {h, d} = target.size || {h: 0.9, d: 0.5};
  const sy = target.scale?.[1] || 1;
  const top = {chair: Math.min(0.47, h * 0.52), armchair: Math.min(0.45, h * 0.5), sofa: Math.min(0.46, h * 0.54), lounger: Math.min(0.35, h * 0.4),
    stool: h, bench: h, pouf: h, bed: h}[target.shape];
  return (top ?? Math.min(0.47, h * 0.52)) * sy + (d ? 0 : 0);
}

// Where a person goes on (or by) a thing: [position, rotation, pose, lift]. Her base is where her hips are over (the stage grounds her
// on her lowest point); sitting, her seat is about a quarter of her height off her feet, lying, her body is off the floor by her depth.
function personOn(target, person) {
  const turn = (target.rotation?.[1] || 0) * Math.PI / 180;
  const along = (back) => [target.position[0] + Math.sin(turn) * back, target.position[2] + Math.cos(turn) * back];  // +: towards its front
  const d = (target.size?.d || 0.5) * (target.scale?.[2] || 1);
  const floor = target.position[1];
  if (target.shape === 'bed' || (person.pose === 'lying' && ['sofa', 'lounger', 'bench'].includes(target.shape))) {
    const [x, z] = along(0);
    return {position: [x, floor, z], rotation: [0, round(((target.rotation?.[1] || 0) + 180 + 540) % 360 - 180, 1), 0], pose: 'lying', lift: round(seatHeight(target) + 0.01, 3)};
  }
  // the hips over the back of the seat, the thighs along it; on a deep one (a sofa) further forward, or the lower legs would go through it
  const thigh = 0.25 * (person.height || 1.7);
  const [x, z] = along(Math.max(-d / 2 + Math.min(0.2, d * 0.35), d / 2 + 0.07 - thigh));
  const natural = 0.255 * (person.height || 1.7);  // the seat of the mannequin sitting, its feet on the floor
  return {position: [x, floor, z], rotation: [0, round(target.rotation?.[1] || 0, 1), 0], pose: 'sit', lift: round(Math.max(0, seatHeight(target) - natural), 3)};
}

// v223: the clothes, shoes and hair of a realistic body, from the words that describe the person (none said: plain everyday clothes)
const OUTFIT_WORDS = [
  ['swim', 'bikini', 'bikini|biquini|biquinis|bikinis'],  // v299: swimwear
  ['swim', 'swimsuit', 'banyador|bañador|traje de baño|swimsuit|swimming costume|swim trunks|trunks|speedo'],
  ['bottom', 'shorts', 'pantalons curts|pantalón corto|pantalones cortos|shorts|bermudes|bermudas'],
  ['bottom', 'longskirt', 'faldilla llarga|falda larga|long skirt|maxi'],
  ['bottom', 'skirt', 'faldilla|falda|skirt|minifaldilla|minifalda'],
  ['bottom', 'trousers', 'pantalons|pantalon|pantalón|pantalones|texans|vaquers|vaqueros|jeans|trousers|pants|malles|mallas|leggings'],
  ['top', 'jacket', 'jaqueta|americana|abric|chaqueta|abrigo|jacket|coat|blazer|gavardina|cazadora|anorac'],
  ['top', 'tank', 'samarreta de tirants|camiseta de tirantes|tirants|tirantes|tank top'],
  ['top', 'tshirt', 'samarreta|camiseta|t-shirt|tshirt|polo'],
  ['top', 'longsleeve', 'jersei|jersey|suèter|sueter|sweater|camisa|shirt|blusa|brusa|dessuadora|sudadera|hoodie|bata'],
  ['dress', 'skirt', 'vestit|vestido|dress'],
  ['hair', 'none', 'calb|calba|calvo|calva|bald|rapat|rapada'],
  ['hair', 'ponytail', 'cua|coleta|ponytail'],
  ['hair', 'bun', 'monyo|moño|bun|recollit|recogido'],
  ['hair', 'long', 'cabell llarg|cabells llargs|pelo largo|melena|long hair|cabellera'],
  ['hair', 'short', 'cabell curt|pelo corto|short hair'],
  ['shoes', true, 'sabates|sabatilles|botes|zapatos|zapatillas|botas|shoes|sneakers|boots|bambes|calçat'],
].map(([part, value, words]) => [part, value, W(words)]);
const COLOUR_WORDS = [['#1d1d1f', 'negre|negra|negres|negro|negros|negras|black'], ['#eeeeea', 'blanc|blanca|blancs|blanques|blanco|blancos|blancas|white'],
  ['#b3262c', 'vermell|vermella|vermells|vermelles|roig|roja|rojo|rojos|rojas|red'], ['#2f4f8f', 'blau|blava|blaus|blaves|azul|azules|blue'],
  ['#3d4f78', 'texà|texana|denim|vaquer'], ['#3f7a45', 'verd|verda|verds|verdes|verde|green'], ['#8a8a88', 'gris|grisa|grisos|grises|grey|gray'],
  ['#6b4a2f', 'marró|marrons|marrón|marrones|brown|castany|castanya'], ['#d9b53a', 'groc|groga|grocs|grogues|amarillo|amarilla|yellow'],
  ['#e39ab2', 'rosa|roses|pink'], ['#cdb894', 'beix|beige|crema|cream'], ['#d9bf74', 'ros|rossa|rubio|rubia|blond|blonde'],
  ['#e0e0dc', 'canós|canosa|cano|cana|white-haired'], ['#9b3d1e', 'pèl-roig|pèl-roja|pelirrojo|pelirroja|redhead|taronja|naranja|orange']]
  .map(([colour, words]) => [colour, new RegExp(`^(${words})$`, 'iu')]);

// v228: the age said of a person («de 6 anys», «una nena», «un avi», «a baby»), and whether a child is a girl
function ageFrom(text, body) {
  const lower = (text || '').toLowerCase();
  const said = lower.match(/(\d{1,2})\s*(?:anys|any|años|año|years?|-year|yo\b)/);
  let age = said ? Number(said[1]) : null;
  if (age === null) {
    if (W('bebè|bebé|nadó|baby|infant|beba').test(lower)) age = 1;
    else if (W('adolescent|adolescente|teenager|teen').test(lower)) age = 15;
    else if (W('avi|àvia|avia|vell|vella|ancià|anciana|anciano|abuelo|abuela|elderly|old man|old woman|gent gran|jubilat|jubilada').test(lower)) age = 75;
    else if (body === 'child') age = 8;
  }
  const girl = W('nena|niña|girl|filla|hija|daughter|noieta').test(lower) || (body === 'woman' && age !== null && age < 14);
  return {age, girl};
}

// v299: clothes written as swimwear dress the realistic body for it (other clothes leave its outfit as it is)
function swimOutfit(item, text) {
  if (!item.human || !/(?<!\p{L})(bikini|biquini|bikinis|biquinis|banyador|bañador|swimsuit|trunks)(?!\p{L})/iu.test(text || '')) return {};
  const found = outfitFrom(text, item.body === 'woman' || item.girl ? 'woman' : 'man');
  const outfit = {...(item.outfit || {})};
  for (const key of ['top', 'bottom', 'shoes', 'top_color', 'bottom_color']) {
    if (found[key] !== undefined) outfit[key] = found[key]; else delete outfit[key];
  }
  return {outfit};
}

function outfitFrom(text, body) {
  const outfit = {top: 'tshirt', bottom: 'trousers', shoes: true, hair: body === 'woman' ? 'long' : 'short'};
  const words = (text || '').toLowerCase().split(/[^\p{L}-]+/u).filter(Boolean);
  const colourNear = (index, length) => {  // «jaqueta negra», «black jacket»: the colour just after the garment, or just before
    const after = /^(de|color|colour|of|en)$/.test(words[index + length] || '') ? index + length + 1 : index + length;
    const english = /^(black|white|red|blue|green|grey|gray|brown|yellow|pink|beige|cream|blond|blonde|orange|denim)$/;
    for (const at of [after, index - 1]) {
      if (at === index - 1 && !english.test(words[at] || '')) continue;  // only English puts the colour first
      const hit = COLOUR_WORDS.find(([, pattern]) => pattern.test(words[at] || ''));
      if (hit) return hit[0];
    }
    return '';
  };
  let taken = (text || '').toLowerCase();
  for (const [part, value, pattern] of OUTFIT_WORDS) {
    const match = pattern.exec(taken);
    if (!match) continue;
    taken = taken.replace(match[0], ' '.repeat(match[0].length));  // «faldilla llarga» is not a «faldilla» too
    const first = match[0].split(/\s+/), index = words.findIndex((word, i) => first.every((piece, k) => words[i + k] === piece));
    const colour = index >= 0 ? colourNear(index, first.length) : '';
    if (part === 'dress') {
      if (body === 'man') { outfit.top = 'jacket'; outfit.bottom = 'trousers'; if (colour) outfit.top_color = outfit.bottom_color = colour; }
      else { outfit.top = 'tank'; outfit.bottom = 'longskirt'; if (colour) outfit.top_color = outfit.bottom_color = colour; }
      continue;
    }
    if (part === 'swim') {  // a bikini; a woman's swimsuit in one piece, a man's or a boy's swimming trunks
      const man = body === 'man';
      outfit.top = value === 'bikini' ? 'bikini' : man ? 'none' : 'swimsuit';
      outfit.bottom = value === 'bikini' ? 'briefs' : man ? 'shorts' : 'none';
      outfit.shoes = false;
      if (colour) { outfit.top_color = colour; outfit.bottom_color = colour; }
      continue;
    }
    if (part === 'shoes') { outfit.shoes = true; if (colour) outfit.shoes_color = colour; continue; }
    outfit[part] = value;
    if (colour) outfit[`${part}_color`] = colour;
    else if (/texans|vaquers|vaqueros|jeans/.test(match[0])) outfit.bottom_color = '#3d4f78';
  }
  if (!outfit.hair_color) {  // «rossa», «pèl-roja», «canós» said of the person
    const hairColour = words.map((word) => COLOUR_WORDS.slice(-3).find(([, pattern]) => pattern.test(word))).find(Boolean);
    if (hairColour) outfit.hair_color = hairColour[0];
  }
  return outfit;
}

function personDialog() {
  const said = h('textarea', {class: 'field', style: 'min-height:56px', placeholder: t('E.g. a woman sitting on the desk chair; a man standing by the window; a child lying on the sofa')});
  const looks = h('textarea', {class: 'field', style: 'min-height:48px', placeholder: t('What the realistic picture should show: age, clothes, hair')});
  const clothes = h('input', {type: 'text', class: 'field', placeholder: t('E.g. a red bikini; a black suit and tie')});  // v299
  let body = 'woman', pose = 'stand', photo = null, poseChosen = false, clothesPhoto = null;
  const clothesPreview = h('img', {hidden: true, style: 'max-height:90px;border-radius:6px;margin-top:6px', alt: ''});
  const clothesInput = h('input', {type: 'file', accept: 'image/*', onchange: () => {
    clothesPhoto = clothesInput.files?.[0] || null; clothesPreview.src = clothesPhoto ? URL.createObjectURL(clothesPhoto) : ''; clothesPreview.hidden = !clothesPhoto; }});
  const bodyChips = h('div', {class: 'chips'});
  const poseSelect = h('select', {onchange: () => { pose = poseSelect.value; poseChosen = true; }}, POSES.map((key) => h('option', {value: key}, POSE_LABELS[key])));
  // v296: a pose the list does not have, from the sentence itself (a person drawn in it, its pose read by SAM 3D Body)
  const wordsPose = h('input', {type: 'checkbox', checked: true});
  const drawChips = () => bodyChips.replaceChildren(...BODIES.map((key) => h('button', {type: 'button', class: key === body ? 'on' : '', onclick: () => { body = key; drawChips(); }}, BODY_LABELS[key])));
  const photoInput = h('input', {type: 'file', accept: 'image/*', onchange: () => { photo = photoInput.files?.[0] || null; preview.src = photo ? URL.createObjectURL(photo) : ''; preview.hidden = !photo; }});
  const preview = h('img', {hidden: true, style: 'max-height:120px;border-radius:6px;margin-top:6px', alt: ''});
  const found = h('p', {class: 'note'});
  said.addEventListener('input', () => {  // who and how, as soon as it is said
    const text = said.value;
    const who = PERSON_BODY.find(([pattern]) => pattern.test(text));
    if (who) { body = who[1]; drawChips(); }
    const how = PERSON_POSE.find(([pattern]) => pattern.test(text));
    if (how) { pose = how[1]; poseSelect.value = pose; }
    const seat = PERSON_SEATS.find(([pattern]) => pattern.test(text));
    found.textContent = seat ? t('«Put her there» looks for that {what}; or click the one you mean.', {what: seat[0].exec(text)[0]}) : '';
  });
  drawChips();
  poseSelect.value = pose;

  const make = async (target, point, given = null) => {
    const person = {body, height: BODY_HEIGHTS[body], pose};
    let place = {position: point ? [round(point[0], 3), round(point[1], 3), round(point[2], 3)] : placeOnFloor(), pose, lift: 0, rotation: null};
    if (target && (SEATED.includes(target.shape) || target.shape === 'bed') && ['sit', 'lying', 'stand'].includes(pose)) {
      place = personOn(target, {...person, pose: pose === 'stand' ? (target.shape === 'bed' ? 'lying' : 'sit') : pose});
    } else if (target?.type === 'plane' || !target) {
      place.position[1] = point ? round(point[1], 3) : place.position[1];
    } else if (point) {
      place.position[1] = round(Math.max(target.position?.[1] || 0, point[1] > (target.position?.[1] || 0) + 0.3 ? target.position[1] : point[1]), 3);
    }
    if (given) place = {...place, ...given};  // v288: where a sentence put her in a background photo
    let path = '', clothesPath = '';
    if (photo) {
      try { path = (await api.uploadPlate(state.scene.id, photo)).src; } catch (error) { fail(error); }
    }
    if (clothesPhoto) {
      try { clothesPath = (await api.uploadPlate(state.scene.id, clothesPhoto)).src; } catch (error) { fail(error); }
    }
    const count = state.scene.objects.filter((item) => item.type === 'figure').length + 1;
    const name = (said.value.trim().split(/[,.;]/)[0] || t('Person {count}', {count})).slice(0, 60);
    const {age, girl} = ageFrom(`${said.value} ${looks.value}`, body);
    const grown = age !== null && age < 14 ? 'child' : body;  // «un nen de 6 anys», «a baby»: a child's body
    const female = grown === 'woman' || (grown === 'child' && girl);
    const extra = {name, body: grown, height: age !== null ? typicalHeight(age, female) : BODY_HEIGHTS[grown], pose: place.pose, lift: place.lift,
      description: looks.value.trim(), photo: path, human: true, age: age ?? undefined, girl: grown === 'child' ? girl : undefined,
      clothes: clothes.value.trim(), clothes_photo: clothesPath,
      outfit: outfitFrom(`${said.value} ${looks.value} ${clothes.value}`, female ? 'woman' : 'man'),
      position: place.position, room: target?.room || state.activeRoom || '', level: target?.level ?? currentLevel()};
    const data = addObject('figure', extra);
    if (place.rotation) changeObject(data, {rotation: place.rotation});
    closeDialog();
    // v296: no listed pose said, nor one chosen: the sentence's own pose, a few seconds later
    const sentence = said.value.trim();
    if (wordsPose.checked && sentence && !poseChosen && !PERSON_POSE.some(([pattern]) => pattern.test(sentence)) && !given?.pose) {
      (async () => {
        try {
          toast(t('Working out the pose «{text}»: a few seconds (a picture drawn, its pose read).', {text: sentence.slice(0, 60)}));
          const job = await api.poseFromWords(state.scene.id, sentence, grown);
          state.jobs.push(job); renderJobs(); pollJobs();
          const done = await waitForJob(job.id);
          if (done.status !== 'done') throw new Error(done.error || t('The pose could not be worked out: pose her by hand (P).'));
          const still = state.scene.objects.find((entry) => entry.id === data.id);
          if (!still) return;
          changeObject(still, {pose: 'stand', joints: done.result.joints});
          toast(t('{name} takes the pose «{text}». Fix any joint by hand (P).', {name, text: sentence.slice(0, 60)}));
        } catch (error) { fail(error); }
      })();
    }
    toast(place.pose === 'sit' ? t('Sitting on {what}. Move her with the arrows if needed; «Off the floor» raises or lowers her.', {what: target?.name || ''})
      : t('{name} is in the set.', {name}));
  };
  const clickWhere = () => {
    closeDialog(false);
    toast(t('Click where the person goes: on a chair, sofa or bed she sits or lies on it; on the floor she stands there (Esc: never mind).'));
    const cancel = (event) => { if (event.key === 'Escape') { stage.startPlacing(null); document.removeEventListener('keydown', cancel, true); reopen(); } };
    document.addEventListener('keydown', cancel, true);
    stage.startPlacing(({id, point}) => {
      document.removeEventListener('keydown', cancel, true);
      const target = state.scene.objects.find((entry) => entry.id === id);
      // v289: on a background photo's scan, with a place said, she goes where clicked, turned to that place and sat on its edge
      const camera = state.view !== 'editor' ? findCamera(state.view) : null;
      if (point && camera?.plate_background && target?.scan_mesh && said.value.trim()) {
        reopen(async () => { if (!(await placeInPhoto(point))) make(target, point); });
        return;
      }
      reopen(() => make(target, point));
    });
  };
  // v288: looking through a camera whose photo is the background, the place said (the pool, a tree, the lawn) is found in that photo
  // (SAM 3) and the person stands, sits or lies there on the scan: by its edge (facing it, her hips at the edge's height so her legs go
  // over it), in it, on it or in front of it
  // `clicked` (v289): the point the user clicked: she goes exactly there, the sentence still turning her to the place and sitting her on
  // its edge
  const placeInPhoto = async (clicked = null) => {
    const camera = state.view !== 'editor' ? findCamera(state.view) : null;
    if (!camera?.plate || !camera.plate_background) return false;
    found.textContent = t('Looking for the place in the photo (SAM 3)…');
    try {
      const job = await api.placeInPhoto(state.scene.id, camera.plate, said.value);
      state.jobs.push(job); renderJobs(); pollJobs();
      const done = await waitForJob(job.id);
      if (done.status !== 'done') throw new Error(done.error || t('The place was not found in the photo: click where.'));
      const {spot, centre, how, place} = done.result;
      const at = clicked ? {point: clicked} : await stage.pointOnPicture(camera.id, spot[0], spot[1]);
      const middle = await stage.pointOnPicture(camera.id, centre[0], centre[1]);
      if (!at) throw new Error(t('The place was not found in the photo: click where.'));
      const given = {};
      const facing = middle && how !== 'inside' ? [middle.point[0] - at.point[0], middle.point[2] - at.point[2]] : null;
      if (facing && Math.hypot(...facing) > 0.05) given.rotation = [0, round(Math.atan2(facing[0], facing[1]) * 180 / Math.PI, 1), 0];
      const inWater = pose === 'swim' || (pose === 'lying' && W('surant|flotant|flotando|flota|floating|floats|aigua|agua|water').test(said.value));
      if (inWater && (how === 'inside' || clicked)) {  // v295: on the water, half under it, along the place's long side
        const height = BODY_HEIGHTS[body] || 1.7;
        given.lift = round(-(pose === 'swim' ? 0.14 : 0.1) * height / 1.7, 3);
        delete given.rotation;
      }
      if ((how === 'edge' || (clicked && how !== 'inside')) && pose === 'sit' && W('vora|vorera|borde|orilla|edge|banda|lado|side|peus|pies|feet|cames|piernas|legs').test(said.value)) {
        // sitting on the border: the hips at its height, a little back from it, the legs over it
        const height = BODY_HEIGHTS[body] || 1.7;
        const back = facing && Math.hypot(...facing) > 0.05 ? facing.map((value) => -value / Math.hypot(...facing) * 0.12) : [0, 0];
        given.position = [round(at.point[0] + back[0], 3), round(at.point[1], 3), round(at.point[2] + back[1], 3)];
        given.lift = round(-0.255 * height + 0.03, 3);
        given.pose = 'sit';
      }
      found.textContent = '';
      await make(null, at.point, given);
      toast(t('Put by the {place} seen in the photo ({how}). Move her with the arrows if needed.', {place, how: ({edge: t('by its edge'), inside: t('in it'), on: t('on it'), front: t('in front of it')})[how] || how}));
    } catch (error) {
      found.textContent = '';
      if (clicked) await make(null, clicked);  // clicked: where clicked, even when the place said is not found in the photo
      else fail(error);
    }
    return true;
  };
  const findSaid = async () => {  // the thing named, the one by a desk or a table when it says so, else the one nearest the view
    const text = said.value;
    const seat = PERSON_SEATS.find(([pattern]) => pattern.test(text));
    const seats = seat ? state.scene.objects.filter((item) => seat[1].includes(item.shape)) : [];
    if (!seats.length && await placeInPhoto()) return;
    if (!seat) { toast(t('Say on what (a chair, a sofa, a bed…) or click where.'), 'error'); return; }
    let options = state.scene.objects.filter((item) => seat[1].includes(item.shape) && (item.level ?? 0) === currentLevel());
    if (!options.length) options = state.scene.objects.filter((item) => seat[1].includes(item.shape));
    if (!options.length) { toast(t('There is no {what} in the set: click where.', {what: seat[0].exec(text)[0]}), 'error'); return; }
    const taken = state.scene.objects.filter((item) => item.type === 'figure').map((item) => item.position);
    const free = options.filter((item) => !taken.some((p) => Math.hypot(p[0] - item.position[0], p[2] - item.position[2]) < 0.35));
    if (free.length) options = free;  // a seat nobody is on yet
    const near = W('escriptori|taula|escritorio|mesa|desk|table|despatx').test(text)
      ? state.scene.objects.filter((item) => ['desk', 'table'].includes(item.shape)) : [];
    const eye = stage.activeCamera().position;
    const score = (item) => (near.length ? Math.min(...near.map((desk) => Math.hypot(desk.position[0] - item.position[0], desk.position[2] - item.position[2]))) * 10 : 0)
      + Math.hypot(eye.x - item.position[0], eye.z - item.position[2]);
    const target = options.reduce((best, item) => (score(item) < score(best) ? item : best));
    make(target, null);
  };
  let body0 = null;
  const reopen = (then) => { open(); if (then) then(); };
  const open = () => {
    body0 = openDialog(h('h3', {}, t('A person, described')),
      fieldRow(t('Who and how'), said, t('Who, doing what, where: the body and the pose are picked from it')),
      fieldRow(t('Body'), bodyChips), fieldRow(t('Pose'), poseSelect),
      h('label', {class: 'check', title: t('When the sentence describes a pose the list does not have (leaning on the railing with one elbow, taking a photo with the phone…), a person is drawn in it and SAM 3D Body reads the pose: the figure takes it a few seconds later.')},
        wordsPose, t('Any other pose, from the sentence')),
      fieldRow(t('Looks'), looks, t('In English is best')),
      fieldRow(t('Real photo of the person'), h('div', {}, photoInput, preview), t('Kept with her and given to the realistic picture as her face (and her clothes, unless you choose others)')),
      fieldRow(t('Clothes'), clothes, t('Optional: what she wears instead of the clothes of her photo')),
      fieldRow(t('Photo of the clothes'), h('div', {}, clothesInput, clothesPreview), t('Optional: the clothes alone, or someone wearing them')),
      found,
      h('div', {class: 'actions'}, h('button', {class: 'plain', onclick: () => closeDialog()}, t('Cancel')),
        h('button', {class: 'plain', onclick: clickWhere}, t('Click where on the 3D…')),
        h('button', {class: 'primary', onclick: findSaid}, t('Put her there'))));
  };
  open();
  void body0;
}

// v224: poses from a photo (SAM 3D Body, WanGP 24): one figure takes a person's pose, or everyone in the photo becomes a figure
function paintDialog(item) {
  const photo = poseFilePicker();
  const back = h('input', {type: 'checkbox', checked: true});
  const go = () => {
    if (!photo.file()) { toast(t('Choose a photo first.'), 'error'); return; }
    startPoseJob(() => api.paintPhoto(state.scene.id, item.id, photo.file(), back.checked), t('Painting the body from the photo: it shows when it is ready.'));
  };
  openDialog(h('h3', {}, t('{name}, painted from a photo', {name: item.name})),
    h('p', {class: 'note'}, t('A photo of the person, the whole body, facing the camera. SAM 3D Body reads the pose and where each joint is; the realistic body takes that pose and the photo is laid on it. The figure keeps its skeleton, so it bends cleanly in any pose. The clothes are painted, without volume of their own.')),
    photo.input, photo.preview,
    h('label', {class: 'check'}, back, t('Draw the back too (Qwen Image 2.1 makes the same person from behind)')),
    h('div', {class: 'actions'}, h('button', {class: 'plain', onclick: closeDialog}, t('Cancel')), h('button', {class: 'primary', onclick: go}, t('Paint it'))));
}

function motionDialog(item) {
  const input = h('input', {type: 'file', accept: 'video/*'});
  const preview = h('video', {hidden: true, muted: true, controls: true, style: 'max-height:200px;max-width:100%;border-radius:4px;display:block;margin-top:6px'});
  input.addEventListener('change', () => { const file = input.files?.[0]; preview.hidden = !file; if (file) preview.src = URL.createObjectURL(file); });
  const frames = h('select', {}, [16, 31, 46, 61, 91, 121, 181, 301].map((count) => h('option', {value: count, selected: count === 46}, String(count))));
  const step = h('input', {type: 'number', min: 1, max: 10, step: 1, value: 1, style: 'width:70px'});
  const own = h('input', {type: 'checkbox', checked: false, disabled: !item.model});
  const go = () => {
    const file = input.files?.[0];
    if (!file) { toast(t('Choose a video first.'), 'error'); return; }
    startPoseJob(() => api.motionVideo(state.scene.id, item.id, file, +frames.value, +step.value || 1, own.checked),
      t('Making the motion: the figure shows it when it is ready (it takes a while).'));
  };
  openDialog(h('h3', {}, t('{name}, moving like in a video', {name: item.name})),
    h('p', {class: 'note'}, t('A video of one subject, whole in the picture from start to end, filmed by a still camera, ideally on a plain background. The first frame decides its look: sharp, the subject large. Its mesh is made from that frame and painted by the Texturer chosen in «Models» (SUPRA-Tex if none).')),
    input, preview,
    fieldRow(t('Frames'), frames, t('How many frames of the video it reads (16, 31, 46…: each pass adds 15)')),
    fieldRow(t('Frame step'), step, t('1: every frame; 2: one in two, to cover twice the time')),
    h('label', {class: 'check'}, own, item.model ? t('Use its own 3D character (the video must start in the same pose)') : t('It has no 3D character of its own: the mesh is made from the video')),
    h('p', {class: 'note'}, t('ActionMesh V2 and what it makes are for non-commercial use only.')),
    h('div', {class: 'actions'}, h('button', {class: 'plain', onclick: closeDialog}, t('Cancel')), h('button', {class: 'primary', onclick: go}, t('Make the motion'))));
}

function poseFilePicker() {
  const input = h('input', {type: 'file', accept: 'image/*'});
  const preview = h('img', {hidden: true, alt: '', style: 'max-height:200px;max-width:100%;border-radius:4px;display:block;margin-top:6px'});
  input.addEventListener('change', () => { const file = input.files?.[0]; preview.hidden = !file; if (file) preview.src = URL.createObjectURL(file); });
  return {input, preview, file: () => input.files?.[0]};
}

async function startPoseJob(make, message) {
  try {
    await save();
    const job = await make();
    closeDialog();
    state.jobs.push(job);
    renderJobs();
    pollJobs();
    toast(message);
  } catch (error) { fail(error); }
}

function posePhotoDialog(item) {
  const photo = poseFilePicker();
  const person = h('input', {type: 'number', min: 0, max: 20, step: 1, value: 0, style: 'width:70px'});
  const go = () => {
    if (!photo.file()) { toast(t('Choose a photo first.'), 'error'); return; }
    startPoseJob(() => api.posePhoto(state.scene.id, item.id, photo.file(), Number(person.value) || 0),
      t('Reading the pose: the figure takes it when it is ready.'));
  };
  openDialog(h('h3', {}, t('{name}, posed like in a photo', {name: item.name})),
    h('p', {class: 'note'}, t('Any photo where the whole body shows: the figure takes the pose of its arms, legs, back, head and hands. It stays where it is and keeps the way it faces.')),
    photo.input, photo.preview,
    fieldRow(t('Who'), person, t('0: the biggest person in the photo; 1, 2, 3…: counting from the left')),
    h('div', {class: 'actions'}, h('button', {class: 'plain', onclick: closeDialog}, t('Cancel')), h('button', {class: 'primary', onclick: go}, t('Take the pose'))));
}

// v225: the furniture of one photo, piece by piece (Magic Mask finds it, SAM 3D Objects makes it where it stands)
function viewSpot(distance = 3.5) {
  const camera = stage.activeCamera();
  const ahead = new THREE.Vector3();
  camera.getWorldDirection(ahead);
  ahead.y = 0;
  if (ahead.lengthSq() < 1e-6) ahead.set(0, 0, -1);
  ahead.normalize();
  const spot = camera.position.clone().addScaledVector(ahead, distance);
  return {x: +spot.x.toFixed(3), z: +spot.z.toFixed(3), level: currentLevel(), facing: +(Math.atan2(-ahead.x, -ahead.z) * 180 / Math.PI).toFixed(1)};
}

function furniturePhotoDialog() {
  const photo = poseFilePicker();
  const words = h('input', {type: 'text', placeholder: t('piano, aquarium, coat rack')});
  const camera = h('input', {type: 'checkbox', checked: true});
  const go = () => {
    if (!photo.file()) { toast(t('Choose a photo first.'), 'error'); return; }
    startPoseJob(() => api.furniturePhoto(state.scene.id, photo.file(), {...viewSpot(4), words: words.value.trim(), camera: camera.checked}),
      t('Finding and making each piece: they appear in front of this view when they are ready.'));
  };
  openDialog(h('h3', {}, t('Furniture from a photo')),
    h('p', {class: 'note'}, t('One photo of a room: each piece of furniture becomes an object of its own, with its shape and colours, where it stands and turned as in the photo, in metres (from what such things usually measure). Move, turn or remove each one as you like.')),
    photo.input, photo.preview,
    fieldRow(t('Also look for'), words, t('Things it may not look for by itself, in Catalan or English, separated by commas. It already looks for sofas, chairs, tables, beds, wardrobes, shelves, lamps, plants…')),
    h('label', {class: 'check'}, camera, t('Add the photo\u2019s camera too, with the photo over its view')),
    h('div', {class: 'actions'}, h('button', {class: 'plain', onclick: closeDialog}, t('Cancel')), h('button', {class: 'primary', onclick: go}, t('Make the furniture'))));
}

function peoplePhotoDialog() {
  const photo = poseFilePicker();
  const go = () => {
    if (!photo.file()) { toast(t('Choose a photo first.'), 'error'); return; }
    // they stand in front of the view's camera, some 3.5 m away, facing it as they faced the photo's camera
    startPoseJob(() => api.peoplePhoto(state.scene.id, photo.file(), viewSpot(3.5)),
      t('Finding the people in the photo: they appear in front of this view when they are ready.'));
  };
  openDialog(h('h3', {}, t('People from a photo')),
    h('p', {class: 'note'}, t('Everyone in the photo becomes a figure, with their pose, where they stand among the others and the way they face, in front of the view you have now. Their bodies are realistic, dressed simply: change the clothes, the hair or the body of each one in its panel.')),
    photo.input, photo.preview,
    h('div', {class: 'actions'}, h('button', {class: 'plain', onclick: closeDialog}, t('Cancel')), h('button', {class: 'primary', onclick: go}, t('Put them in the set'))));
}

// v216: a figure's 3D character from its photos: one, or four views 90° apart (front, right, back, left) for Pixal3D Multi-View
function characterDialog(item) {
  const slots = [t('Front'), t('Right side'), t('Back'), t('Left side')].map((label) => {
    const input = h('input', {type: 'file', accept: 'image/*'});
    const preview = h('img', {hidden: true, alt: '', style: 'max-height:110px;border-radius:4px;display:block;margin-top:4px'});
    input.addEventListener('change', () => { const file = input.files?.[0]; preview.hidden = !file; if (file) preview.src = URL.createObjectURL(file); });
    return {label, input, preview};
  });
  // v241: from one photo, the person is first stood with the arms away from the body: a hand on the hip joins the arm to the body
  const apart = h('input', {type: 'checkbox', checked: true});
  // v262 (OpenPersonGS's turnaround): from the front photo, a video of the person turning round on the spot; its frames a quarter turn
  // apart fill the four views, to look at (and change) before the character is made
  const turnNote = h('p', {class: 'note'});
  const setFile = (slot, file) => {
    const list = new DataTransfer();
    list.items.add(file);
    slot.input.files = list.files;
    slot.preview.src = URL.createObjectURL(file);
    slot.preview.hidden = false;
  };
  const turnButton = h('button', {class: 'plain', type: 'button', onclick: async () => {
    const front = slots[0].input.files?.[0];
    if (!front) { toast(t('The front photo is needed.'), 'error'); return; }
    turnButton.disabled = true;
    turnNote.textContent = t('Turning the person round in a video (FastH3 / H3): a few minutes…');
    try {
      await save();
      const job = await api.turnaround(state.scene.id, front);
      state.jobs.push(job);
      renderJobs();
      pollJobs();
      const done = await waitForJob(job.id);
      if (done.status !== 'done' || !done.result?.views) throw new Error(done.error || t('The turnaround video could not be made.'));
      if (done.result.back_and_forth) toast(t('The video turned back halfway instead of going all the way round: the side views may repeat. Make it again, or try another video model.'), 'error');  // v303
      const views = done.result.views;
      for (let index = 1; index < 4; index++) {
        const blob = await (await fetch(api.fileUrl(state.scene.id, views[index]))).blob();
        setFile(slots[index], new File([blob], views[index].split('/').pop(), {type: 'image/png'}));
      }
      apart.checked = false;
      turnNote.replaceChildren(t('The four views are from the video: check that each is the right side (swap a photo if not), then make the character.'), ' ',
        h('a', {href: api.fileUrl(state.scene.id, done.result.video), target: '_blank'}, t('See the video')));
    } catch (error) { turnNote.textContent = ''; fail(error); }
    turnButton.disabled = false;
  }}, t('The other three views from a turnaround video…'));
  const go = async () => {
    const files = slots.map((slot) => slot.input.files?.[0]).filter(Boolean);
    if (!slots[0].input.files?.[0]) { toast(t('The front photo is needed.'), 'error'); return; }
    if (files.length !== 1 && files.length !== 4) { toast(t('One photo (the front), or all four.'), 'error'); return; }
    try {
      await save();
      const job = await api.character(state.scene.id, item.id, files, apart.checked);
      closeDialog();
      state.jobs.push(job);
      renderJobs();
      pollJobs();
      toast(t('Making the character: it shows on the figure when it is ready.'));
    } catch (error) { fail(error); }
  };
  openDialog(h('h3', {}, t('3D character from photos: {name}', {name: item.name})),
    h('p', {class: 'note'}, t('Whole body, standing straight, the arms a little away from the body, on a plain background, the same distance in every photo. With the four views (90° apart) the back and the sides are made from them (Pixal3D Multi-View); with the front alone they are guessed (the shape model chosen in «Models»).')),
    h('div', {class: 'actions', style: 'justify-content:flex-start;align-items:flex-start;gap:14px'},
      ...slots.map((slot) => h('label', {style: 'display:flex;flex-direction:column;gap:4px;max-width:180px'}, h('strong', {}, slot.label), slot.input, slot.preview))),
    h('p', {class: 'note'}, t('The mesh is put on the mannequin\u2019s skeleton: every pose and joint moves it. It is an automatic skinning: where an arm touches the body in the photos, they may stretch together.')),
    h('div', {class: 'actions', style: 'justify-content:flex-start'}, turnButton), turnNote,
    h('label', {class: 'check'}, apart, t('With the front photo alone: first stand the person with the arms away from the body (recommended: a hand on the hip or in a pocket joins the arm to the body, and bending it tears the mesh)')),
    h('div', {class: 'actions'}, h('button', {class: 'plain', onclick: closeDialog}, t('Cancel')), h('button', {class: 'primary', onclick: go}, t('Make the character'))));
}

function describedObjectDialog() {
  const name = h('input', {type: 'text', placeholder: t('Old sedan car')});
  const prompt = h('textarea', {class: 'field', style: 'min-height:70px', placeholder: t('A dusty 1970s four-door sedan, rounded headlights')});
  const size = {w: 1, h: 1, d: 1};
  const sizeRow = vectorInput([1, 1, 1], ([w, height, d]) => Object.assign(size, {w, h: height, d}), {step: 0.1, min: 0.05});
  const now = h('input', {type: 'checkbox', checked: true});
  openDialog(h('h3', {}, t('A described object')),
    h('p', {class: 'note'}, t('It holds its place as a dashed box until its clay model is made from your description (a picture by H3-Image, then a mesh). The model is fitted inside the size.')),
    fieldRow(t('Name'), name), fieldRow(t('Looks like'), prompt), fieldRow(t('Size (m)'), sizeRow, t('Width, height, depth')),
    h('label', {class: 'check'}, now, t('Make the model now')),
    h('div', {class: 'buttons'}, h('button', {class: 'plain', onclick: closeDialog}, t('Cancel')), h('button', {class: 'primary', onclick: () => {
      const label = name.value.trim() || prompt.value.trim().slice(0, 30) || t('Object');
      closeDialog();
      const item = addObject('asset', {name: label, prompt: prompt.value.trim() || label, size: {...size}});
      if (now.checked && item) generateModel(item);
    }}, t('Add'))));
  name.focus();
}

function importModel() {
  const input = h('input', {type: 'file', accept: '.glb,.gltf,.ply'});
  input.addEventListener('change', async () => {
    const file = input.files[0];
    if (!file) return;
    try {
      const {src} = await api.upload(state.scene.id, file);
      const name = file.name.replace(/\.[^.]+$/, '');
      if (src.endsWith('.ply')) addObject('scan', {name, src, metric: false, point_size: 0.02, cameras_file: ''});
      else {
        const size = await stage.assetSize(src).catch(() => ({w: 1, h: 1, d: 1}));
        addObject('asset', {name, prompt: name, src, size});
      }
      toast(t('{file} added. If its size is wrong, measure something on it and set the real length.', {file: file.name}));
    } catch (error) { fail(error); }
  });
  input.click();
}

function scanDialog() {
  const models = state.status?.recon_models || [];
  const files = h('input', {type: 'file', multiple: true, accept: 'image/*,video/*'});
  const model = h('select', {}, models.map((entry) => h('option', {value: entry.id, selected: entry.id === state.status.config.recon_model}, t(entry.label))));
  const size = h('select', {}, [['room', t('One room (32 video frames, 1 million points)')], ['home', t('A flat or a house (256 frames, 3 million points)')],
    ['large', t('A large house or several floors (1024 frames, 4 million points)')]].map(([value, label]) => h('option', {value}, label)));
  const sizeRow = fieldRow(t('Size of the place'), size, t('How many frames of the video are read and how many points are kept'));
  const advice = h('p', {class: 'note'});
  const name = h('input', {type: 'text', value: t('Location scan')});
  // v278: Grog3D's own choices: a building seen from outside, more detail, and the photos' own pixels put on its mesh
  const grogScene = h('select', {}, h('option', {value: 'indoor'}, t('A room or an object')), h('option', {value: 'outdoor'}, t('A building or a place seen from outside')));
  const grogDetail = h('input', {type: 'checkbox'});
  const grogPhotos = h('input', {type: 'checkbox', checked: true});
  const grogEnlarge = h('input', {type: 'checkbox', checked: Boolean(state.status?.winky), disabled: !state.status?.winky});  // v293
  const grogRow = h('div', {},
    fieldRow(t('Scene'), grogScene),
    h('label', {class: 'check'}, grogDetail, ' ', t('More detail (24 steps and a 4096 texture: slower)')),
    h('label', {class: 'check'}, grogPhotos, ' ', t('Put the photos\' own pixels on the mesh, where they see it (much sharper; what no photo sees keeps Grog3D\'s texture)')),
    h('label', {class: 'check', title: state.status?.winky ? '' : t('Download WinkyUpscaler 2 first: Models → Faithful enlarging.')}, grogEnlarge, ' ',
      t('And each photo ×2 first, faithfully (WinkyUpscaler): a sharper texture with «More detail»')));
  const refresh = () => {
    const lingbot = model.value === 'lingbot_map2', mirror = model.value === 'worldmirror_2';
    grogRow.hidden = model.value !== 'grog3d';
    sizeRow.hidden = !lingbot && !mirror;
    advice.textContent = lingbot && size.value !== 'room'
      ? t('For a whole home, record one continuous video at walking pace: go through every room and doorway, come back to where you started, keep lights on and doors open, and avoid pointing at blank walls. A slow 3 to 10 minute walk works well.')
      : mirror ? t('WorldMirror 2.0 makes Gaussian splats: seen from a new angle, the place looks like a photo instead of a cloud of dots, so the realistic pictures keep it far better. It reads up to 24 views for a room, 48 for a flat, 64 for a house.')
      : '';
  };
  model.addEventListener('change', refresh);
  size.addEventListener('change', refresh);
  refresh();
  // v273 (OpenPersonGS's idea, for a building): from one photo, a video model moves the camera round the house. v275: 720p or 1080p,
  // and the frames taken from it (6, 8 or 16, no repeats) shown to keep, remove or add to, and sent instead of the video
  const orbitPhoto = h('input', {type: 'file', accept: 'image/*'});
  const orbitWay = h('select', {}, h('option', {value: 'arc'}, t('A quarter turn each way (only what the photo shows: more faithful)')),
    h('option', {value: 'full'}, t('A whole turn (the sides and back are invented)')));
  const orbitSize = h('select', {}, ['720p', '1080p'].map((value) => h('option', {value, selected: value === (state.status?.config?.turnaround_resolution || '720p')}, value)));
  const orbitCount = h('select', {}, [6, 8, 16].map((value) => h('option', {value, selected: value === 8}, t('{n} photos', {n: value}))));  // how many each time (added)
  const orbitNote = h('p', {class: 'note'});
  const orbitGallery = h('div', {style: 'display:flex;flex-wrap:wrap;gap:6px;margin-top:6px'});
  const orbitAdd = h('input', {type: 'file', multiple: true, accept: 'image/*', hidden: true});
  const useVideo = h('input', {type: 'checkbox'});
  const orbit = {video: '', picks: []};  // picks: {file, url}
  const showPicks = () => {
    orbitGallery.replaceChildren(...orbit.picks.map((pick, index) => h('div', {style: 'position:relative'},
      h('img', {src: pick.url, alt: '', style: 'height:78px;border-radius:4px;display:block'}),
      h('button', {type: 'button', class: 'plain', title: t('Remove'), style: 'position:absolute;top:2px;right:2px;padding:0 6px;line-height:20px',
        onclick: () => { orbit.picks.splice(index, 1); showPicks(); }}, '✕'))),
      h('button', {type: 'button', class: 'plain', style: 'height:78px', onclick: () => orbitAdd.click()}, '+ ' + t('Add photos')));
    orbitPickNote.textContent = orbit.picks.length ? t('{n} photos will be reconstructed. Remove any repeated or blurred one with ✕.', {n: orbit.picks.length}) : '';
    // v277: the photos kept from the video are remembered by the scene (found again when this dialog opens)
    if (orbit.video) api.orbitKeep(state.scene.id, orbit.video, orbit.picks.filter((pick) => pick.view).map((pick) => pick.view)).catch(() => {});
  };
  const orbitPickNote = h('p', {class: 'note'});
  orbitAdd.addEventListener('change', () => {
    for (const file of orbitAdd.files) orbit.picks.push({file, url: URL.createObjectURL(file)});
    orbitAdd.value = '';
    showPicks();
  });
  // v276: frames are added to the photos already there (never replace them); each keeps its place in the video, in order
  const addPicks = async (views) => {
    const added = await Promise.all(views.map(async (view) => {
      const blob = await (await fetch(api.fileUrl(state.scene.id, view))).blob();
      const frame = Number(view.match(/_f(\d+)_/)?.[1] ?? -1);
      return {file: new File([blob], view.split('/').pop(), {type: 'image/jpeg'}), url: URL.createObjectURL(blob), frame, view};
    }));
    const own = orbit.picks.filter((pick) => !(pick.frame >= 0));
    orbit.picks = [...orbit.picks.filter((pick) => pick.frame >= 0), ...added].sort((a, b) => a.frame - b.frame).concat(own);
    showPicks();
  };
  const taken = () => orbit.picks.filter((pick) => pick.frame >= 0).map((pick) => pick.frame);
  const againButton = h('button', {type: 'button', class: 'plain', hidden: true, onclick: async () => {
    try {
      againButton.disabled = true;
      await addPicks((await api.orbitFrames(state.scene.id, orbit.video, Number(orbitCount.value), taken())).views);
    } catch (error) { fail(error); }
    againButton.disabled = false;
  }}, t('Add more from the video'));
  const showVideo = (video) => {
    orbit.video = video;
    againButton.hidden = false;
    orbitNote.replaceChildren(t('Look at the video first: if the house changes shape, make it again. Then choose LingBot or WorldMirror and press Reconstruct.'), ' ',
      h('a', {href: api.fileUrl(state.scene.id, video), target: '_blank'}, t('See the video')));
  };
  // v277: a video being made is followed to its end even if this dialog is closed meanwhile; its photos are kept by the scene
  const followOrbit = async (jobId, photoName = '') => {
    orbitButton.disabled = true;
    orbitNote.textContent = t('The camera goes round the building in a video (FastH3 / H3): a few minutes…');
    try {
      const done = await waitForJob(jobId);
      if (done.status !== 'done' || !done.result?.video) throw new Error(done.error || t('The video could not be made.'));
      if (!orbitBox.isConnected) {  // closed meanwhile: an open Scan a place (opened again) follows the same video itself
        if (!state.orbitBox?.isConnected) toast(t('The video of the building is ready: open Scan a place to see its photos.'));
        return;
      }
      if (photoName && name.value === t('Location scan')) name.value = photoName.replace(/\.[^.]+$/, '');
      orbit.picks = orbit.picks.filter((pick) => !(pick.frame >= 0));  // a new video: its frames instead of the old video's
      showVideo(done.result.video);
      grogScene.value = 'outdoor';
      if (done.result.back_and_forth) toast(t('The video turned back halfway instead of going all the way round: the side views may repeat. Make it again, or try another video model.'), 'error');  // v303
      await addPicks(done.result.views || []);
    } catch (error) { orbitNote.textContent = ''; fail(error); }
    orbitButton.disabled = false;
  };
  const orbitButton = h('button', {class: 'plain', type: 'button', onclick: async () => {
    const photo = orbitPhoto.files?.[0];
    if (!photo) { toast(t('Choose the photo of the building first.'), 'error'); return; }
    try {
      await save();
      const job = await api.turnaround(state.scene.id, photo, orbitWay.value, orbitSize.value, Number(orbitCount.value));
      state.jobs.push(job);
      renderJobs();
      pollJobs();
      await followOrbit(job.id, photo.name);
    } catch (error) { fail(error); }
  }}, t('Make the video'));
  const orbitBox = h('details', {}, h('summary', {}, t('Only one photo of a building? A video model goes round it for you')),
    h('p', {class: 'note'}, t('As OpenPersonGS does with people: the video model (the one in Models → «Turnaround video model») moves the camera round the house of the photo, and the video gives LingBot or WorldMirror many views. Best with a photo of a corner, two sides in view.')),
    fieldRow(t('Photo of the building'), orbitPhoto), fieldRow(t('Camera'), orbitWay), fieldRow(t('Video'), orbitSize),
    fieldRow(t('Photos from the video'), h('div', {}, orbitCount, ' ', againButton)),
    h('div', {}, orbitButton), orbitNote, orbitGallery, orbitAdd, orbitPickNote,
    h('label', {class: 'check'}, useVideo, ' ', t('Send the whole video instead of these photos')));
  state.orbitBox = orbitBox;
  api.orbitLast(state.scene.id).then(async (last) => {  // v277: the last video and its photos, or the one still being made
    if (!orbitBox.isConnected) return;
    if (last.job) { orbitBox.open = true; followOrbit(last.job); return; }
    if (!last.video) return;
    orbitBox.open = true;
    showVideo(last.video);
    grogScene.value = 'outdoor';
    await addPicks(last.views || []);
  }).catch(() => {});
  openDialog(h('h3', {}, t('Scan a place')),
    h('p', {class: 'note'}, t('Give overlapping photos of one place, taken while walking around it, or a slow video of it. Nothing in the place should move. The scan becomes a point cloud you can build the set around; a relative-scale scan needs one measurement to get its real size.')),
    orbitBox, fieldRow(t('Photos or video'), files), fieldRow(t('Reconstruction'), model), grogRow, sizeRow, advice, fieldRow(t('Name'), name),
    h('div', {class: 'buttons'}, h('button', {class: 'plain', onclick: closeDialog}, t('Cancel')), h('button', {class: 'primary', onclick: async () => {
      let chosen = [...files.files];
      if (orbit.video && useVideo.checked) {  // v275: the orbit video itself
        const blob = await (await fetch(api.fileUrl(state.scene.id, orbit.video))).blob();
        chosen = [new File([blob], orbit.video.split('/').pop(), {type: blob.type || 'video/mp4'}), ...chosen];
      } else if (orbit.picks.length) chosen = [...orbit.picks.map((pick) => pick.file), ...chosen];
      if (!chosen.length) { toast(t('Choose the photos or the video first.'), 'error'); return; }
      try {
        await save();
        const job = await api.scan(state.scene.id, chosen, model.value, name.value, size.value,
          {scene: grogScene.value, detail: grogDetail.checked, photos: grogPhotos.checked, enlarge: grogEnlarge.checked && grogPhotos.checked});
        closeDialog();
        state.jobs.push(job);
        renderJobs();
        pollJobs();
      } catch (error) { fail(error); }
    }}, t('Reconstruct'))));
}

// A room from real photos: Deepy rebuilds it in clay (walls, doors, windows and the furniture as clay shapes), beside the rooms already
// there, with a camera matched to the first photo and the photo over it to trace on.
function roomFromPhotosDialog(given = [], roomName = '') {  // v311: the pictures of a Showrunner place, given
  const files = h('input', {type: 'file', multiple: true, accept: 'image/*'});
  const plan = h('input', {type: 'file', accept: 'image/*'});
  // For each photo, where it was taken from and what it faces: this is what keeps Deepy from swapping one wall for another.
  const captionList = h('div', {class: 'photo-captions'});
  const captionInputs = [];
  files.addEventListener('change', () => {
    captionInputs.length = 0;
    captionList.replaceChildren(...[...files.files].slice(0, 6).map((file, index) => {
      const input = h('input', {type: 'text', placeholder: index ? t('from the bed, looking at the TV wall') : t('from the door, looking at the bed')});
      captionInputs.push(input);
      const thumb = h('img', {src: URL.createObjectURL(file), alt: ''});
      return h('label', {class: 'photo-caption'}, thumb, h('span', {}, t('Photo {n}, taken (optional)', {n: index + 1})), input);
    }));
  });
  if (given.length) {
    const box = new DataTransfer();
    for (const file of given) box.items.add(file);
    files.files = box.files;
    files.dispatchEvent(new Event('change'));
  }
  const rooms = sceneRooms();
  const name = h('input', {type: 'text', value: roomName || state.soloRoom || state.activeRoom || '', list: 'photo-room-names', placeholder: t('Living room, kitchen, bedroom 1…')});
  const level = h('select', {}, sceneLevels().map((entry) => h('option', {value: entry.id, selected: currentLevel() === entry.id}, levelName(entry))));
  const what = h('select', {}, h('option', {value: ''}, t('Walls, doors, windows and furniture')), h('option', {value: '1'}, t('Only walls, doors and windows')));
  const notes = h('textarea', {rows: 2, placeholder: t('Optional: what Deepy should know (the room is 4 x 5 m, the bed is 1.60, the window looks onto the garden…)')});
  const review = h('input', {type: 'checkbox', checked: true});
  openDialog(h('h3', {}, t('A room from photos')),
    h('p', {class: 'note'}, t('Deepy looks at real photos of one room and rebuilds it in clay: the walls with their doors and windows and each piece of furniture as a clay shape, with sizes guessed from the photos. The first photo becomes the background of a new camera: look through it and move each piece onto the photo to put the guesses right. A room with the same name is replaced; a new one goes beside the others on its floor (move it into place with Move).')),
    fieldRow(t('Photos of the room'), files, t('One to six. The first one, taken from a corner with most of the room in view, sets the camera. Choose photos that show each wall whole, with both its corners, and that agree with each other.')),
    captionList,
    fieldRow(t('Plan (seen from above)'), plan, t('Optional, and the best help: a floor plan, a drawing or a hand sketch of the room seen from above, with measurements if you have them. Deepy takes the walls, doors, windows and where each piece stands from it; the photos tell it what each piece is and how high. It also becomes the background of a camera looking down, to trace on.')),
    fieldRow(t('Room'), h('div', {}, name, h('datalist', {id: 'photo-room-names'}, rooms.map((room) => h('option', {value: room}))))),
    fieldRow(t('Storey'), level), fieldRow(t('Build'), what), fieldRow(t('Notes'), notes),
    h('label', {class: 'check'}, review, ' ', t('Show me what Deepy found before building, to put it right')),
    (() => {  // v106: a review closed without building comes back as it was left
      const saved = savedRoomReview();
      if (!saved?.job?.result?.spec) return null;
      const minutes = Math.max(0, Math.round((Date.now() - (saved.at || 0)) / 60000));
      return h('p', {class: 'note'}, h('button', {class: 'plain', type: 'button', onclick: () => { closeDialog(); setTimeout(() => roomReviewDialog(saved.job, saved), 0); }},
        t('Get back the review of {room} ({minutes} min ago)', {room: saved.params?.room || '', minutes})));
    })(),
    h('div', {class: 'buttons'}, h('button', {class: 'plain', onclick: closeDialog}, t('Cancel')), h('button', {class: 'primary', onclick: async () => {
      if (!files.files.length && !plan.files.length) { toast(t('Choose the photos first.'), 'error'); return; }
      if (!name.value.trim()) { toast(t('Give the room a name.'), 'error'); name.focus(); return; }
      if (!state.status?.deepy?.available) { toast(state.status?.deepy?.reason || t('Deepy is not available.'), 'error'); return; }
      if (rooms.includes(name.value.trim()) && !window.confirm(t('{room} is already in the set: Deepy will replace it. Continue?', {room: name.value.trim()}))) return;
      try {
        await save();
        const params = {room: name.value.trim(), level: Number(level.value), wallsOnly: what.value === '1', notes: notes.value, captions: captionInputs.map((input) => input.value)};
        const job = await api.roomFromPhotos(state.scene.id, [...files.files].slice(0, 6), params.room, params.level, params.wallsOnly, params.notes, plan.files[0], params.captions,
          {lookOnly: review.checked, language: LANGUAGE});
        if (review.checked) state.roomReviews[job.id] = params;
        closeDialog();
        state.jobs.push(job);
        showBusy(job);
        pollJobs();
      } catch (error) { fail(error); }
    }}, t('Build the room'))));
}

// What Deepy found in the photos, as a table: the room's size, its doors and windows, and every piece with its size and place. The user puts
// the sizes right (a tape measure beats a guess from a photo) and the room is built from this table, without asking Deepy again.
const BUILT_IN = /encast|empotr|built[- ]?in|fitted|integrat|integrad|de paret|a ras/i;  // as in service.py
// The walls as on the plan seen from above (the keys stay back, left, right, front: back is the top of the plan).
const WALL_NAMES = () => ({back: '↑ ' + t('Top wall'), left: '← ' + t('Left wall'), right: '→ ' + t('Right wall'), front: '↓ ' + t('Bottom wall'), none: t('Free')});
const CORNERS = {back: ['left', 'right'], front: ['left', 'right'], left: ['back', 'front'], right: ['back', 'front']};

// v106: the room's review is kept in the browser while it is open and after it closes without building (a click outside it closed it
// and the user's corrections were lost): «Get the review back» in the room dialog opens it again as it was left.
const roomReviewKey = () => `previs3d:room-review:${state.scene?.id || ''}`;
function savedRoomReview() {
  try { return JSON.parse(localStorage.getItem(roomReviewKey()) || 'null'); } catch { return null; }
}

function roomReviewDialog(job, restored = null) {
  const params = restored ? restored.params : state.roomReviews[job.id];
  delete state.roomReviews[job.id];
  if (!params) return;
  const {pictures, plan, inventory = '', observations = []} = job.result;
  // What Deepy saw in each photo, to read and put right: the wall each photo faces, and each thing with its wall and its box.
  const views = JSON.parse(JSON.stringify(restored?.views || observations));
  let written = restored?.written ?? inventory;  // Deepy's inventory, which the user may also edit
  const spec = JSON.parse(JSON.stringify(restored?.spec || job.result.spec));
  spec.room = {width: 4, depth: 4, height: 2.6, ...(spec.room || {})};
  spec.openings = Array.isArray(spec.openings) ? spec.openings : [];
  spec.items = Array.isArray(spec.items) ? spec.items : [];
  const num = (value, onchange, step = 0.05) => numberInput(Number(value) || 0, (number) => onchange(number), {step, min: 0});
  const select = (options, value, onchange) => h('select', {onchange: (event) => onchange(event.target.value)},
    options.map(([key, label]) => h('option', {value: key, selected: key === value}, label)));
  const wallOptions = (withFree) => Object.entries(WALL_NAMES()).filter(([key]) => withFree || key !== 'none');
  const body = h('div', {class: 'review'});

  const draw = () => {
    const names = WALL_NAMES();
    const room = h('div', {class: 'review-room'},
      h('label', {}, t('Width'), num(spec.room.width, (v) => { spec.room.width = v; }, 0.1)),
      h('label', {}, t('Depth'), num(spec.room.depth, (v) => { spec.room.depth = v; }, 0.1)),
      h('label', {}, t('Height'), num(spec.room.height, (v) => { spec.room.height = v; }, 0.1)),
      h('span', {class: 'note'}, t('Width is the Back and Front walls; depth is the Left and Right walls.')));

    const openings = h('table', {class: 'review-table'},
      h('tr', {}, ['Wall', 'Kind', 'From the corner', 'Starts', 'Width', 'Sill', 'Top', 'Wide sill', 'Blind', ''].map((label) => h('th', {}, label ? t(label) : ''))),
      spec.openings.map((opening, index) => {
        const wall = opening.wall in CORNERS ? opening.wall : 'back';
        const corners = CORNERS[wall];
        if (!corners.includes(opening.corner)) opening.corner = corners[0];
        return h('tr', {class: opening._synced ? 'synced' : '', title: opening._synced || ''},
          h('td', {}, select(wallOptions(false), wall, (v) => { opening.wall = v; opening._fixed = true; draw(); })),
          h('td', {}, select([['door', t('Door')], ['window', t('Window')], ['passage', t('Passage')]], opening.kind || 'door', (v) => { opening.kind = v; draw(); })),
          h('td', {}, select(corners.map((key) => [key, names[key]]), opening.corner, (v) => { opening.corner = v; opening._fixed = true; })),
          h('td', {}, num(opening.start, (v) => { opening.start = v; })),
          h('td', {}, num(opening.width, (v) => { opening.width = v; })),
          h('td', {}, opening.kind === 'window' ? num(opening.sill, (v) => { opening.sill = v; }) : ''),
          h('td', {}, num(opening.top, (v) => { opening.top = v; })),
          h('td', {}, opening.kind === 'window' ? h('input', {type: 'checkbox', title: t('A wide sill inside, to stand pots on'), checked: opening.ledge === 'deep',
            onchange: (event) => { opening.ledge = event.target.checked ? 'deep' : 'thin'; }}) : ''),
          h('td', {}, opening.kind === 'window' ? h('input', {type: 'checkbox', checked: opening.blind === 'yes',
            onchange: (event) => { opening.blind = event.target.checked ? 'yes' : 'no'; }}) : ''),
          h('td', {}, h('button', {class: 'plain', title: t('Delete'), onclick: () => {
            dismissed.add(`${opening.kind === 'window' ? 'window' : 'door'}:${opening.wall}`); spec.openings.splice(index, 1); draw();
          }}, '×')));
      }));

    const shapes = [['box', t('Block')], ...SHAPES.map((shape) => [shape, SHAPE_LABELS()[shape] || shape])];
    const items = h('table', {class: 'review-table'},
      h('tr', {}, ['Name', 'Shape', 'Built in', 'Wall', 'From the corner', 'Distance', 'Depth in the room (free)', 'Width', 'Height', 'Depth', 'Bottom', ''].map((label) => h('th', {}, label ? t(label) : ''))),
      spec.items.map((item, index) => {
        const wall = ['back', 'left', 'right', 'front'].includes(item.wall) ? item.wall : 'none';
        const free = wall === 'none';
        const corners = free ? [] : CORNERS[wall];
        if (!free && !corners.includes(item.corner)) item.corner = corners[0];
        return h('tr', {class: item._synced ? 'synced' : '', title: item._synced || ''},
          h('td', {}, h('input', {type: 'text', value: item.what || '', oninput: (event) => { item.what = event.target.value; }})),
          h('td', {}, select(shapes, item.shape || 'box', (v) => { item.shape = v; draw(); })),
          h('td', {}, item.shape === 'wardrobe' && !free ? h('input', {type: 'checkbox', title: t('Set into the wall, its doors flush with it'),
            checked: item.style?.built_in === 'yes' || (item.style?.built_in === undefined && BUILT_IN.test(item.what || '')),
            onchange: (event) => { item.style = {...(item.style || {}), built_in: event.target.checked ? 'yes' : 'no'}; }}) : ''),
          h('td', {}, select(wallOptions(true), wall, (v) => { item.wall = v; item._fixed = true; draw(); })),
          h('td', {}, free ? '' : select(corners.map((key) => [key, names[key]]), item.corner, (v) => { item.corner = v; item._fixed = true; })),
          h('td', {}, free ? num(item.x, (v) => { item.x = v; }) : num(item.along, (v) => { item.along = v; })),
          h('td', {}, free ? num(item.z, (v) => { item.z = v; }) : ''),
          h('td', {}, num(item.w, (v) => { item.w = v; })),
          h('td', {}, num(item.h, (v) => { item.h = v; })),
          h('td', {}, num(item.d, (v) => { item.d = v; })),
          h('td', {}, num(item.bottom, (v) => { item.bottom = v; })),
          h('td', {}, h('button', {class: 'plain', title: t('Delete'), onclick: () => { spec.items.splice(index, 1); draw(); }}, '×')));
      }));
    tables.replaceChildren(
      views.length ? h('div', {class: 'sync-bar'},
        h('button', {class: 'plain', title: t('Each door, window and piece goes on the wall the photos show it on, at the end of the wall the photos show it at'),
          onclick: () => { syncFromPhotos(); draw(); }}, t('Put the tables in line with the photos')),
        synced.length ? h('ul', {class: 'note'}, synced.map((line) => h('li', {}, line))) : h('span', {class: 'note'}, t('The tables agree with the photos.'))) : null,
      h('h4', {}, t('Room')), room,
      h('h4', {}, t('Doors and windows')), h('div', {class: 'review-scroll'}, openings),
      h('button', {class: 'plain', onclick: () => { spec.openings.push({wall: 'back', kind: 'door', corner: 'left', start: 0.3, width: 0.9, top: 2.1}); draw(); }}, t('Add an opening')),
      h('h4', {}, t('What Deepy found')), h('div', {class: 'review-scroll'}, items),
      h('button', {class: 'plain', onclick: () => { spec.items.push({what: t('New piece'), shape: 'box', w: 0.6, h: 0.6, d: 0.6, wall: 'back', corner: 'left', along: 1, bottom: 0}); draw(); }}, t('Add a piece')));
  };

  // The photos with what Deepy saw in them. Each box can be moved (drag it), resized (its corner), renamed and given another wall, or
  // deleted; dragging on an empty part of a photo marks something Deepy missed. "Rewrite" then writes the room again from these.
  const WALL_COLORS = {back: '#e0b030', left: '#4aa3df', right: '#d96a6a', front: '#5cc48a', floor: '#b48be0'};
  const seenWalls = () => [['', '?'], ...Object.entries(WALL_NAMES()).filter(([key]) => key !== 'none'), ['floor', t('Floor')]];
  const colorOf = (wall) => WALL_COLORS[wall] || '#ddd';
  const boxStyle = (entry) => `left:${entry.box[0] / 10}%;top:${entry.box[1] / 10}%;width:${(entry.box[2] - entry.box[0]) / 10}%;`
    + `height:${(entry.box[3] - entry.box[1]) / 10}%;border-color:${colorOf(entry.wall)}`;
  const photos = h('div', {class: 'review-photos'});
  const NS = 'http://www.w3.org/2000/svg';
  const svgEl = (tag, attrs, text) => { const node = document.createElementNS(NS, tag); for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v); if (text) node.textContent = text; return node; };

  // The walls each photo shows, left to right (view.walls), and the corner lines between them (view.splits: where each crosses the top
  // and the bottom of the photo, 0 to 1000). Each thing takes the wall seen behind it, so one corner put right puts right everything.
  const lineX = (split, y) => split.top + (split.bottom - split.top) * y / 1000;
  const bandOf = (view, x, y = 500) => {
    const walls = view.walls || [], splits = view.splits || [];
    for (let index = 0; index < splits.length; index++) if (x < lineX(splits[index], y)) return walls[index];
    return walls[walls.length - 1] || '';
  };
  const settle = (view) => {
    if (!view.walls?.length) return;
    for (const entry of view.seen) {
      if (entry.manual || entry.wall === 'floor') continue;
      entry.wall = bandOf(view, (entry.box[0] + entry.box[2]) / 2, (entry.box[1] + entry.box[3]) / 2);
    }
    view.faces = bandOf(view, 500) || view.faces;
  };
  views.forEach(settle);

  // The tables put in line with the photos: the plugin works out from them, not Deepy, which wall each door, window and piece is on
  // (the walls the photos paint behind it) and at which end of its wall (left of a wall in a photo is its left end seen from inside, so
  // between two corners in a photo its place across the band says which end it is nearer). Rows the user set by hand are left alone.
  const LEFT_END = {back: 'left', front: 'right', left: 'front', right: 'back'};
  const RIGHT_END = {back: 'right', front: 'left', left: 'back', right: 'front'};
  const SIDES = ['back', 'left', 'right', 'front'];
  const KINDS = [['window', /finestr|ventan|window/i], ['wardrobe', /armari|armario|wardrobe|closet|ropero/i], ['door', /porta|puerta|door/i],
    ['tv', /\btele|televis|\btv\b|screen/i], ['lamp', /\bllum|l[aà]mpada|l[aá]mpara|\blamp/i], ['plant', /planta|orqu[ií]d|\bplant|olivera|bonsai|maceta|\bflors?\b/i],
    ['picture', /quadre|retrat|cuadro|picture|portrait|painting|klimt|bes[oó]\b|\bkiss|p[oò]ster|l[aà]mina|mirall|espejo|mirror/i],
    ['nightstand', /tauleta|mesita|nightstand|bedside|catifa?i?xa|calaixet/i],
    ['cabinet', /calaixera|c[oó]moda|dresser|chest of drawers|sideboard|aparador|moble baix|moble de|low.?board|safata|bufet|credenza/i],
    ['bed', /\bllit|\bcama\b|\bbed\b/i], ['pouf', /\bpuf|pouf|ottoman/i], ['desk', /escriptori|escritorio|\bdesk/i], ['sofa', /sof[aà]|couch/i],
    ['chair', /cadira|silla|butaca|chair/i], ['shelf', /prestatg|estanter|shelf|bookcase/i], ['table', /\btaula\b|\bmesa\b|\btable\b/i]];
  const SHAPE_KIND = {wardrobe: 'wardrobe', nightstand: 'nightstand', cabinet: 'cabinet', bed: 'bed', tv: 'tv', picture: 'picture', plant: 'plant',
    lamp: 'lamp', pouf: 'pouf', desk: 'desk', sofa: 'sofa', chair: 'chair', armchair: 'chair', shelf: 'shelf', table: 'table', door: 'door', window: 'window'};
  const kindOf = (label) => {  // the thing a label names: the word that comes first wins ("moble baix de la tele" is a cabinet)
    let best = '', at = Infinity;
    for (const [kind, pattern] of KINDS) { const match = pattern.exec(label || ''); if (match && match.index < at) { best = kind; at = match.index; } }
    if (best === 'door' && /armari|armario|wardrobe|closet|ropero/i.test(label || '')) return 'wardrobe';  // a wardrobe's door is the wardrobe
    return best;
  };
  const lengthOf = (wall) => (wall === 'back' || wall === 'front' ? Number(spec.room.width) : Number(spec.room.depth)) || 4;
  const elementsOf = () => [
    ...spec.openings.map((ref) => ({ref, opening: true, kind: ref.kind === 'window' ? 'window' : 'door', name: ref.kind === 'window' ? t('Window') : t('Door')})),
    ...spec.items.map((ref) => ({ref, opening: false, kind: SHAPE_KIND[ref.shape] || kindOf(ref.what), name: ref.what || ''}))]
    .filter((element) => element.kind && SIDES.includes(element.ref.wall));
  const centreOf = (element) => {  // where along its wall, 0 at its left end (seen from inside) and 1 at its right end
    const length = lengthOf(element.ref.wall), half = element.opening ? (Number(element.ref.width) || 0.9) / 2 : 0;
    const value = (Number(element.opening ? element.ref.start : element.ref.along) || 0) + half;
    return (element.ref.corner === RIGHT_END[element.ref.wall] ? length - value : value) / length;
  };
  const placeAt = (element, fraction) => {  // put it at a place along its wall, measured from its left end
    const length = lengthOf(element.ref.wall), half = element.opening ? (Number(element.ref.width) || 0.9) / 2 : 0;
    element.ref.corner = LEFT_END[element.ref.wall];
    const centre = Math.min(length - half, Math.max(half, fraction * length));
    if (element.opening) element.ref.start = Math.round((centre - half) * 100) / 100;
    else element.ref.along = Math.round(centre * 100) / 100;
  };
  const acrossBand = (view, entry) => {  // its place across its wall in a photo, if the photo shows both of that wall's corners
    const walls = view.walls || [], splits = view.splits || [];
    const x = (entry.box[0] + entry.box[2]) / 2, y = (entry.box[1] + entry.box[3]) / 2;
    const band = walls.findIndex((wall, index) => index === walls.length - 1 || x < lineX(splits[index], y));
    if (band <= 0 || band >= walls.length - 1) return null;
    const left = lineX(splits[band - 1], y), right = lineX(splits[band], y);
    return right - left > 20 ? (x - left) / (right - left) : null;
  };
  // Each row of the table with its box in a photo ("look": {picture, box}): where the plugin takes its colour (and, for a painting, a
  // screen, a door, a wardrobe, its picture). Things of one kind on one wall are paired in order with the boxes of the photo that shows
  // them best; a thing standing free takes the largest box of its kind.
  const attachLooks = () => {
    const area = (entry) => (entry.box[2] - entry.box[0]) * (entry.box[3] - entry.box[1]);
    for (const ref of [...spec.openings, ...spec.items]) delete ref.look;
    const all = elementsOf();
    for (const kind of new Set(all.map((element) => element.kind))) {
      for (const wall of SIDES) {
        const here = all.filter((element) => element.kind === kind && element.ref.wall === wall).sort((a, b) => centreOf(a) - centreOf(b));
        if (!here.length) continue;
        let best = null;
        for (const view of views) {
          const spots = view.seen.filter((entry) => entry.wall === wall && kindOf(entry.label) === kind).sort((a, b) => (a.box[0] + a.box[2]) - (b.box[0] + b.box[2]));
          if (!spots.length) continue;
          const score = (spots.length === here.length ? 1e7 : 0) + spots.reduce((sum, entry) => sum + area(entry), 0);
          if (!best || score > best.score) best = {score, view, spots};
        }
        if (!best) continue;
        here.forEach((element, index) => {
          const entry = best.spots.length === here.length ? best.spots[index] : best.spots.reduce((a, b) => (area(b) > area(a) ? b : a));
          element.ref.look = {picture: best.view.picture, box: entry.box.map(Math.round)};
        });
      }
    }
    for (const ref of spec.items.filter((item) => !SIDES.includes(item.wall))) {
      const kind = SHAPE_KIND[ref.shape] || kindOf(ref.what);
      let best = null;
      for (const view of views) for (const entry of view.seen) if (kind && kindOf(entry.label) === kind && (!best || area(entry) > area(best.entry))) best = {view, entry};
      if (best) ref.look = {picture: best.view.picture, box: best.entry.box.map(Math.round)};
    }
  };
  let synced = [];
  const dismissed = new Set();  // doors and windows the user deleted from the table: not added again from the photos
  const syncFromPhotos = () => {
    const names = WALL_NAMES(), lines = synced;  // what was changed stays listed until the review closes
    const elements = elementsOf();
    for (const kind of new Set(elements.map((element) => element.kind))) {
      const mine = elements.filter((element) => element.kind === kind);
      const votes = {};
      for (const view of views) for (const entry of view.seen) if (SIDES.includes(entry.wall) && kindOf(entry.label) === kind) votes[entry.wall] = (votes[entry.wall] || 0) + 1;
      const seenOn = Object.keys(votes).sort((a, b) => votes[b] - votes[a]);
      if (!seenOn.length) continue;
      // The wall: a thing on a wall no photo shows it on goes to a wall the photos show it on (one not taken by another of its kind).
      const used = new Set(mine.filter((element) => seenOn.includes(element.ref.wall)).map((element) => element.ref.wall));
      const shown = new Set(views.flatMap((view) => view.walls || []));  // walls some photo shows: only there can a thing be missing
      for (const element of mine) {
        if (element.ref._fixed || seenOn.includes(element.ref.wall) || !shown.has(element.ref.wall)) continue;
        const target = seenOn.find((wall) => !used.has(wall)) || seenOn[0];
        const was = element.ref.wall;
        element.ref.wall = target;
        used.add(target);
        placeAt(element, 0.5);
        element.moved = true;  // its place along the new wall comes from the photos below, if one shows both its corners
        element.ref._synced = t('{name}: from {from} to {to}, as in the photos', {name: element.name, from: names[was], to: names[target]});
        lines.push(element.ref._synced);
      }
      // The end of the wall: things of a kind on one wall, in order, against the same things in a photo that shows both its corners.
      for (const wall of SIDES) {
        const here = mine.filter((element) => element.ref.wall === wall).sort((a, b) => centreOf(a) - centreOf(b));
        if (!here.length) continue;
        const found = here.map(() => []);
        for (const view of views) {
          const spots = view.seen.filter((entry) => entry.wall === wall && kindOf(entry.label) === kind).map((entry) => acrossBand(view, entry));
          if (spots.length !== here.length || spots.some((spot) => spot === null)) continue;
          spots.sort((a, b) => a - b).forEach((spot, index) => found[index].push(spot));
        }
        here.forEach((element, index) => {
          if (element.ref._fixed || !found[index].length) return;
          const spot = found[index].reduce((sum, value) => sum + value, 0) / found[index].length;
          const now = centreOf(element);
          if (element.moved) { placeAt(element, spot); element.placed = true; return; }
          if ((now - 0.5) * (spot - 0.5) < 0 && Math.abs(spot - 0.5) > 0.12) {
            placeAt(element, 1 - now);
            const line = t('{name}: to the other end of the wall, as in the photos', {name: element.name});
            element.ref._synced = element.ref._synced ? `${element.ref._synced}; ${line}` : line;
            if (!lines.includes(line)) lines.push(line);
          }
        });
      }
    }
    // Moved to a wall where no photo shows both its corners: next to the thing it is beside in a photo, on the side the photo shows.
    for (const element of elements.filter((entry) => entry.moved)) {
      delete element.moved;
      if (!element.placed) besideInPhotos(element, elementsOf());
      delete element.placed;
    }
    // A door or window the photos show on a wall where the table has none of them: added.
    for (const kind of ['door', 'window']) {
      const votes = {};
      for (const view of views) for (const entry of view.seen) if (SIDES.includes(entry.wall) && kindOf(entry.label) === kind) votes[entry.wall] = (votes[entry.wall] || 0) + 1;
      const have = new Set(spec.openings.filter((opening) => (opening.kind === 'window' ? 'window' : 'door') === kind).map((opening) => opening.wall));
      for (const wall of Object.keys(votes).filter((side) => !have.has(side) && !dismissed.has(`${kind}:${side}`))) {
        const ref = kind === 'door' ? {wall, kind: 'door', corner: LEFT_END[wall], start: 0, width: 0.85, top: 2.1}
          : {wall, kind: 'window', corner: LEFT_END[wall], start: 0, width: 1.2, sill: 0.9, top: 2.1};
        spec.openings.push(ref);
        const element = {ref, opening: true, kind, name: kind === 'door' ? t('Door') : t('Window')};
        const spot = views.map((view) => view.seen.filter((entry) => entry.wall === wall && kindOf(entry.label) === kind).map((entry) => acrossBand(view, entry)))
          .find((spots) => spots.length === 1 && spots[0] !== null);
        placeAt(element, 0.5);
        if (spot) placeAt(element, spot[0]); else besideInPhotos(element, elementsOf());
        ref._synced = t('{name}: added on {wall}, as in the photos', {name: element.name, wall: names[wall]});
        if (!lines.includes(ref._synced)) lines.push(ref._synced);
      }
    }
    // A door running into a piece against its wall (a sideboard, a TV at its height): beside that piece, on the side the photos show.
    for (const door of elementsOf().filter((element) => element.opening && element.kind === 'door' && !element.ref._fixed)) {
      const length = lengthOf(door.ref.wall), middle = centreOf(door) * length, half = widthOf(door) / 2;
      const hit = elementsOf().find((other) => !other.opening && other.ref.wall === door.ref.wall && !['picture', 'plant', 'lamp'].includes(other.kind)
        && (Number(other.ref.bottom) || 0) < 1.9 && Math.abs(centreOf(other) * length - middle) < half + widthOf(other) / 2 - 0.02);
      if (!hit) continue;
      for (const view of views) {
        const me = view.seen.find((entry) => entry.wall === door.ref.wall && kindOf(entry.label) === 'door');
        const it = view.seen.find((entry) => entry.wall === door.ref.wall && kindOf(entry.label) === hit.kind);
        if (!me || !it) continue;
        const side = (me.box[0] + me.box[2]) < (it.box[0] + it.box[2]) ? -1 : 1;
        placeAt(door, (centreOf(hit) * length + side * (widthOf(hit) / 2 + 0.1 + half)) / length);
        const line = t('{name}: beside the {other}, as in the photos', {name: door.name, other: hit.name});
        door.ref._synced = line;
        if (!lines.includes(line)) lines.push(line);
        break;
      }
    }
    return lines;
  };
  const widthOf = (element) => Number(element.opening ? element.ref.width : element.ref.w) || 0.8;
  const besideInPhotos = (element, all) => {
    const wall = element.ref.wall, length = lengthOf(wall);
    const others = all.filter((other) => other.ref !== element.ref && other.ref.wall === wall);
    for (const view of views) {
      const me = view.seen.find((entry) => entry.wall === wall && kindOf(entry.label) === element.kind);
      if (!me) continue;
      const x = (me.box[0] + me.box[2]) / 2;
      let best = null;
      for (const entry of view.seen) {
        if (entry === me || entry.wall !== wall) continue;
        const matches = others.filter((other) => other.kind === kindOf(entry.label));
        if (matches.length !== 1) continue;
        const gap = Math.abs((entry.box[0] + entry.box[2]) / 2 - x);
        if (!best || gap < best.gap) best = {gap, other: matches[0], side: x < (entry.box[0] + entry.box[2]) / 2 ? -1 : 1};
      }
      if (!best) continue;
      const centre = centreOf(best.other) * length + best.side * (widthOf(best.other) / 2 + 0.1 + widthOf(element) / 2);
      placeAt(element, centre / length);
      return;
    }
  };
  syncFromPhotos();

  // Turning the plan a quarter: every wall becomes the next one clockwise (the top wall goes to the right), in the photos and the tables.
  let planTurns = 0;
  const TURN = {back: 'right', right: 'front', front: 'left', left: 'back'};
  const turned = (wall) => TURN[wall] || wall;
  const turnPlan = () => {
    planTurns = (planTurns + 1) % 4;
    for (const view of views) {
      view.faces = turned(view.faces);
      view.walls = (view.walls || []).map(turned);
      for (const entry of view.seen) entry.wall = turned(entry.wall);
    }
    for (const opening of spec.openings) { opening.wall = turned(opening.wall); opening.corner = turned(opening.corner); }
    const {width, depth} = spec.room;
    for (const item of spec.items) {
      item.wall = turned(item.wall); item.corner = turned(item.corner); if (item.faces) item.faces = turned(item.faces);
      if (!['back', 'left', 'right', 'front'].includes(item.wall)) {
        const x = Number(item.x) || 0, z = Number(item.z) || 0;
        item.x = Math.round((depth - z) * 100) / 100; item.z = Math.round(x * 100) / 100;
      }
    }
    if (spec.camera) { const x = Number(spec.camera.x) || 0, z = Number(spec.camera.z) || 0; spec.camera.x = Math.round((depth - z) * 100) / 100; spec.camera.z = x; }
    spec.room.width = depth; spec.room.depth = width;
    drawPhotos(); draw();
  };

  // The plan seen from above: the reference for every wall's name. The room's own plan inside it if there is one.
  const wallPlan = h('div', {class: 'review-plan'});
  const drawPlan = () => {
    const names = WALL_NAMES();
    const svg = svgEl('svg', {viewBox: '-30 0 300 220', width: 300, height: 220});
    if (plan) {
      const image = svgEl('image', {href: api.fileUrl(state.scene.id, plan), x: 50, y: 40, width: 140, height: 140, preserveAspectRatio: 'none', opacity: 0.55,
        transform: `rotate(${planTurns * 90} 120 110)`});
      svg.append(image);
    }
    const lines = {back: [50, 40, 190, 40], front: [50, 180, 190, 180], left: [50, 40, 50, 180], right: [190, 40, 190, 180]};
    const labels = {back: [120, 30, 'middle'], front: [120, 200, 'middle'], left: [44, 114, 'end'], right: [196, 114, 'start']};
    for (const [wall, [x1, y1, x2, y2]] of Object.entries(lines)) {
      svg.append(svgEl('line', {x1, y1, x2, y2, stroke: colorOf(wall), 'stroke-width': 7, 'stroke-linecap': 'round'}));
      const [x, y, anchor] = labels[wall];
      svg.append(svgEl('text', {x, y, 'text-anchor': anchor, 'font-size': 12, 'font-weight': 600, fill: colorOf(wall)}, names[wall]));
    }
    const towards = {back: [0, -1], front: [0, 1], left: [-1, 0], right: [1, 0]};
    views.forEach((view, index) => {
      const dir = towards[view.faces];
      if (!dir) return;
      const spread = (index - (views.length - 1) / 2) * 14;
      const cx = 120 - dir[0] * 40 + (dir[1] ? spread : 0), cy = 110 - dir[1] * 40 + (dir[0] ? spread : 0);
      const ex = cx + dir[0] * 38, ey = cy + dir[1] * 38;
      svg.append(svgEl('line', {x1: cx, y1: cy, x2: ex, y2: ey, stroke: 'currentColor', 'stroke-width': 1.5}));
      svg.append(svgEl('polygon', {points: `${ex + dir[0] * 7},${ey + dir[1] * 7} ${ex - dir[1] * 5},${ey + dir[0] * 5} ${ex + dir[1] * 5},${ey - dir[0] * 5}`, fill: 'currentColor'}));
      svg.append(svgEl('circle', {cx, cy, r: 8, fill: 'var(--panel, #222)', stroke: 'currentColor'}));
      svg.append(svgEl('text', {x: cx, y: cy + 4, 'text-anchor': 'middle', 'font-size': 10, fill: 'currentColor'}, String(index + 1)));
    });
    wallPlan.replaceChildren(svg, h('div', {},
      h('p', {class: 'note'}, t('The walls are named as on the plan seen from above: ↑ Top, ↓ Bottom, ← Left and → Right. In each photo, every wall is painted in its colour; drag the corner lines (their ends, at the top and the bottom of the photo) onto the room\'s real corners and choose each wall\'s name under the photo. Each thing takes the wall painted behind it. The arrows on the plan are where each photo looks.')),
      h('button', {class: 'plain', title: t('Every wall becomes the next one clockwise, in the photos and the tables'), onclick: turnPlan}, t('Turn the plan 90°'))));
  };

  // The wall colours over a photo: one see-through band per wall, between its corner lines.
  const paintBands = (svg, view) => {
    svg.replaceChildren();
    const walls = view.walls || [], splits = view.splits || [];
    walls.forEach((wall, index) => {
      const left = index ? splits[index - 1] : {top: 0, bottom: 0}, right = index < splits.length ? splits[index] : {top: 1000, bottom: 1000};
      svg.append(svgEl('polygon', {points: `${left.top / 10},0 ${right.top / 10},0 ${right.bottom / 10},100 ${left.bottom / 10},100`, fill: colorOf(wall), 'fill-opacity': 0.28}));
    });
    for (const split of splits) svg.append(svgEl('line', {x1: split.top / 10, y1: 0, x2: split.bottom / 10, y2: 100, stroke: '#fff', 'stroke-width': 0.5, 'stroke-dasharray': '2 1'}));
  };

  const drawPhotos = (focus) => {
    const names = WALL_NAMES();
    drawPlan();
    syncFromPhotos(); draw();  // a correction in a photo goes straight to the tables
    photos.replaceChildren(...views.map((view, index) => {
      const bands = svgEl('svg', {class: 'seen-bands', viewBox: '0 0 100 100', preserveAspectRatio: 'none'});
      paintBands(bands, view);
      const frame = h('div', {class: 'seen-frame', title: t('Drag on the photo to mark something Deepy missed')},
        h('img', {src: api.fileUrl(state.scene.id, view.picture), alt: '', draggable: 'false'}), bands);
      const handles = (view.splits || []).flatMap((split, at) => ['top', 'bottom'].map((end) => {
        const handle = h('div', {class: `split-handle ${end}`, title: t('Drag onto the corner of the room'), style: `left:${split[end] / 10}%`});
        handle.dataset.at = at; handle.dataset.end = end;
        return handle;
      }));
      frame.append(...handles);
      const rows = h('div', {class: 'seen-list'});
      const boxes = view.seen.map((entry, at) => {
        const label = h('span', {style: `background:${colorOf(entry.wall)}`}, entry.label);
        const handle = h('div', {class: 'seen-handle', style: `background:${colorOf(entry.wall)}`});
        const box = h('div', {class: 'seen-box', style: boxStyle(entry)}, label, handle);
        box.dataset.at = at;
        const input = h('input', {type: 'text', value: entry.label, oninput: (event) => { entry.label = event.target.value; label.textContent = entry.label; }});
        const row = h('div', {class: 'seen-row'},
          h('i', {class: 'swatch', style: `background:${colorOf(entry.wall)}`}), input,
          select(seenWalls(), entry.wall || '', (v) => { entry.wall = v; entry.manual = Boolean(v) && v !== 'floor'; drawPhotos(); }),
          h('button', {class: 'plain', title: t('Delete'), onclick: () => { view.seen.splice(at, 1); drawPhotos(); }}, '×'));
        const light = (on) => { box.classList.toggle('active', on); row.classList.toggle('active', on); };
        for (const element of [box, row]) {
          element.addEventListener('pointerenter', () => light(true));
          element.addEventListener('pointerleave', () => light(false));
        }
        rows.append(row);
        if (focus === entry) requestAnimationFrame(() => { input.focus(); input.select(); });
        return box;
      });
      frame.append(...boxes);
      // Moving the corner lines, and moving, resizing and drawing boxes, in thousandths of the photo like Deepy's.
      frame.addEventListener('pointerdown', (event) => {
        if (event.button !== 0) return;
        const rect = frame.getBoundingClientRect();
        const at = (e) => [Math.min(1000, Math.max(0, (e.clientX - rect.left) / rect.width * 1000)), Math.min(1000, Math.max(0, (e.clientY - rect.top) / rect.height * 1000))];
        const start = at(event);
        const corner = event.target.closest('.split-handle');
        event.preventDefault();
        frame.setPointerCapture(event.pointerId);
        if (corner) {
          const index = Number(corner.dataset.at), end = corner.dataset.end, split = view.splits[index];
          const low = index ? view.splits[index - 1][end] + 10 : 0, high = index < view.splits.length - 1 ? view.splits[index + 1][end] - 10 : 1000;
          const moveLine = (e) => { split[end] = Math.round(Math.min(high, Math.max(low, at(e)[0]))); corner.style.left = `${split[end] / 10}%`; paintBands(bands, view); };
          const doneLine = () => {
            frame.removeEventListener('pointermove', moveLine); frame.removeEventListener('pointerup', doneLine); frame.removeEventListener('pointercancel', doneLine);
            settle(view); drawPhotos();
          };
          frame.addEventListener('pointermove', moveLine); frame.addEventListener('pointerup', doneLine); frame.addEventListener('pointercancel', doneLine);
          return;
        }
        const box = event.target.closest('.seen-box');
        let entry, mode;
        if (box) {
          entry = view.seen[Number(box.dataset.at)];
          mode = event.target.classList.contains('seen-handle') ? 'size' : 'move';
        } else {
          entry = {label: t('New thing'), wall: bandOf(view, start[0], start[1]) || view.faces || '', box: [start[0], start[1], start[0], start[1]]};
          view.seen.push(entry);
          mode = 'draw';
          frame.append(h('div', {class: 'seen-box active', style: boxStyle(entry)}));
        }
        const before = [...entry.box];
        const element = box || frame.lastChild;
        const moveTo = (e) => {
          const [x, y] = at(e), dx = x - start[0], dy = y - start[1];
          if (mode === 'move') {
            const w = before[2] - before[0], hgt = before[3] - before[1];
            const left = Math.min(1000 - w, Math.max(0, before[0] + dx)), top = Math.min(1000 - hgt, Math.max(0, before[1] + dy));
            entry.box = [left, top, left + w, top + hgt];
          } else if (mode === 'size') {
            entry.box = [before[0], before[1], Math.max(before[0] + 10, Math.min(1000, before[2] + dx)), Math.max(before[1] + 10, Math.min(1000, before[3] + dy))];
          } else {
            entry.box = [Math.min(start[0], x), Math.min(start[1], y), Math.max(start[0], x), Math.max(start[1], y)];
          }
          element.setAttribute('style', boxStyle(entry));
        };
        const done = (e) => {
          frame.removeEventListener('pointermove', moveTo);
          frame.removeEventListener('pointerup', done);
          frame.removeEventListener('pointercancel', done);
          entry.box = entry.box.map(Math.round);
          const small = entry.box[2] - entry.box[0] < 15 || entry.box[3] - entry.box[1] < 15;
          if (mode === 'draw' && (small || e.type === 'pointercancel')) { view.seen.pop(); element.remove(); return; }
          settle(view);
          drawPhotos(mode === 'draw' ? entry : null);
        };
        frame.addEventListener('pointermove', moveTo);
        frame.addEventListener('pointerup', done);
        frame.addEventListener('pointercancel', done);
      });
      // The walls the photo shows, left to right: a name for each, a corner to add or take away.
      const wallChoices = Object.entries(names).filter(([key]) => key !== 'none');
      const wallBar = h('div', {class: 'wall-bar'}, h('span', {class: 'note'}, t('Walls, left to right:')),
        ...(view.walls || []).flatMap((wall, at) => [
          at ? h('button', {class: 'plain corner-x', title: t('Take this corner away'), onclick: () => {
            view.splits.splice(at - 1, 1); view.walls.splice(at, 1); settle(view); drawPhotos();
          }}, '⟩×') : null,
          h('span', {class: 'wall-chip', style: `border-color:${colorOf(wall)}`},
            select(wallChoices, wall, (v) => { view.walls[at] = v; settle(view); drawPhotos(); }))]),
        h('button', {class: 'plain', title: t('Add a corner of the room in this photo'), onclick: () => {
          if (!view.walls?.length) { view.walls = [view.faces || 'back']; view.splits = []; }
          else {  // in the middle of the widest wall, the next wall clockwise beyond it
            const edges = [0, ...view.splits.map((split) => (split.top + split.bottom) / 2), 1000];
            let widest = 0;
            for (let k = 1; k < edges.length - 1; k++) if (edges[k + 1] - edges[k] > edges[widest + 1] - edges[widest]) widest = k;
            const line = Math.round((edges[widest] + edges[widest + 1]) / 2);
            view.splits.splice(widest, 0, {top: line, bottom: line});
            view.walls.splice(widest + 1, 0, ({back: 'right', right: 'front', front: 'left', left: 'back'})[view.walls[widest]] || 'back');
          }
          settle(view); drawPhotos();
        }}, view.walls?.length ? t('+ corner') : t('Paint the walls')));
      const from = h('input', {type: 'text', value: view['from'] || '', placeholder: t('from where'), oninput: (event) => { view['from'] = event.target.value; }});
      // This photo looked at again on its own, with a note about it: the others and the tables stay as they are.
      const note = h('input', {type: 'text', value: view.note || '', placeholder: t('What Deepy got wrong in this photo (optional)'), oninput: (event) => { view.note = event.target.value; }});
      const again = h('button', {class: 'plain', disabled: Boolean(view.looking), onclick: async () => {
        view.looking = true; drawPhotos();
        try {
          let job2 = await api.roomFromPhotos(state.scene.id, [], params.room, params.level, params.wallsOnly, params.notes, null, params.captions,
            {language: LANGUAGE, keptPictures: pictures, keptPlan: plan, inventory: written, lookPhoto: index, photoNote: view.note || ''});
          while (['queued', 'running'].includes(job2.status)) { await new Promise((resolve) => setTimeout(resolve, 1200)); job2 = await api.job(job2.id); }
          if (job2.status === 'error') throw new Error(job2.error);
          if (job2.status === 'done' && job2.result?.observation) {
            const fresh = job2.result.observation;
            settle(fresh);
            views[index] = {...fresh, note: view.note};
          }
        } catch (error) { fail(error); }
        finally { delete view.looking; delete views[index].looking; drawPhotos(); }
      }}, view.looking ? t('Looking…') : t('Look at this photo again'));
      return h('figure', {}, frame, wallBar, h('div', {class: 'seen-row'}, note, again),
        h('figcaption', {}, h('div', {class: 'seen-row'}, h('b', {}, t('Photo {n}', {n: index + 1})), t('faces'),
          select([['', t('wall not understood')], ...wallChoices], view.faces || '', (v) => { view.faces = v; drawPlan(); }), from)),
        rows);
    }));
  };
  const inventoryBox = h('textarea', {class: 'review-text field', rows: 14, oninput: (event) => { written = event.target.value; }}, inventory);
  const tables = h('div');
  body.replaceChildren(
    views.length ? h('h4', {}, t('What Deepy sees in each photo')) : null, views.length ? wallPlan : null, views.length ? photos : null,
    views.length ? h('p', {class: 'note'}, t('Read what Deepy understood and put it right: change the wall a photo faces, rename a box or give it another wall (the colour), drag a box to move it or its corner to resize it, × to remove it, and drag on an empty part of a photo to mark something it missed. Then press Rewrite: Deepy writes the room again from your corrections, without looking at the photos again.')) : null,
    tables,
    inventory ? h('details', {}, h('summary', {}, t('What Deepy wrote about the photos (you can edit it)')), inventoryBox) : null);
  drawPhotos();
  draw();

  const notesBox = h('textarea', {rows: 2, class: 'field', style: 'min-height:54px', placeholder: t('Notes for Deepy (used when you press Look again or Rewrite)')}, params.notes || '');
  // look: 'again' (Deepy looks at the photos again), 'rewrite' (it writes the room again from the corrected photos, without looking) or
  // '' (build from the tables).
  const send = async (look) => {
    try {
      if (look) params.notes = notesBox.value;
      else { syncFromPhotos(); attachLooks(); }
      const clean = JSON.parse(JSON.stringify(spec, (key, value) => (key.startsWith('_') ? undefined : value)));
      const job2 = await api.roomFromPhotos(state.scene.id, [], params.room, params.level, params.wallsOnly, params.notes, null, params.captions,
        {lookOnly: Boolean(look), language: LANGUAGE, keptPictures: pictures, keptPlan: plan, spec: look ? null : clean,
          checked: views.length ? views : null, inventory: look === 'rewrite' ? written : ''});
      if (look) state.roomReviews[job2.id] = params;
      built = !look;  // built: nothing to get back; looked again: the new review takes its place
      closeDialog();
      state.jobs.push(job2);
      showBusy(job2);
      pollJobs();
    } catch (error) { fail(error); }
  };
  let built = false;
  const keep = () => {
    try {
      if (built) localStorage.removeItem(roomReviewKey());
      else localStorage.setItem(roomReviewKey(), JSON.stringify({job: {id: job.id, kind: job.kind, result: job.result}, params: {...params, notes: notesBox.value},
        spec, views, written, at: Date.now()}));
    } catch { /* not kept */ }
  };
  const dialog = openDialog(h('h3', {}, t('What Deepy found: {room}', {room: params.room})),
    h('p', {class: 'note'}, t('Put right what is wrong, above all the sizes: measure the room and the furniture if you can. Distances are measured from the corner you choose, to the middle of the piece. The room is built from this table.')),
    body, notesBox,
    h('div', {class: 'buttons'}, h('button', {class: 'plain', onclick: closeDialog}, t('Cancel')),
      h('button', {class: 'plain', title: t('Deepy looks at the photos again, with your corrections and notes'), onclick: () => send('again')}, t('Look again')),
      inventory ? h('button', {class: 'plain', title: t('Deepy writes the room again from your corrections, without looking at the photos: much faster'), onclick: () => send('rewrite')}, t('Rewrite')) : null,
      h('button', {class: 'primary', onclick: () => send(false)}, t('Build the room'))));
  dialog.classList.add('wide');
  // v106: a click outside it or Escape does not close it (only its buttons do), and what it holds is kept
  dialog.dataset.sticky = '1';
  const stay = (event) => event.preventDefault();
  dialog.addEventListener('cancel', stay);
  keep();
  const autosave = setInterval(keep, 5000);
  dialog.addEventListener('close', () => {
    clearInterval(autosave);
    keep();
    dialog.classList.remove('wide');
    delete dialog.dataset.sticky;
    dialog.removeEventListener('cancel', stay);
  }, {once: true});
}

// v107: a whole house from a floor plan. Deepy reads the plan into rooms (inner rectangles, metres from the plan's top-left corner) and doors
// and windows (points on the walls); the table is put right here, drawn beside the plan; then every room is built joined, each its own room.
const houseReviewKey = () => `previs3d:house-review:${state.scene?.id || ''}`;
function savedHouseReview() {
  try { return JSON.parse(localStorage.getItem(houseReviewKey()) || 'null'); } catch { return null; }
}

// v143: a model the plan reading can use, with a Download button while it is not in the plugin. The download is a job (in the jobs list,
// with its progress); when it ends, every row still on screen is drawn again from the server's status.
const planModelRenders = new Set();
function refreshPlanModels() {
  for (const render of [...planModelRenders]) render();
}

function planModelRow(box, key, text) {
  const row = h('div', {class: 'plan-model'});
  let missing = false;
  const render = () => {
    if (row.dataset.shown && !row.isConnected) { planModelRenders.delete(render); return; }  // its dialog was closed
    row.dataset.shown = '1';
    const info = state.status?.plan_models?.[key];
    const usable = info && info.present && !info.needs_ultralytics;
    if (info && !usable) { box.checked = false; box.disabled = true; missing = true; }
    else if (missing) { box.checked = true; box.disabled = false; missing = false; }
    const running = info && state.jobs.find((job) => job.kind === 'weights' && job.label === info.label && ['queued', 'running'].includes(job.status));
    const extra = [];
    if (info && !info.present) {
      extra.push(running
        ? h('span', {class: 'note'}, t('Downloading… {percent}%', {percent: Math.round(100 * (running.progress || 0))}))
        : h('button', {class: 'plain', type: 'button', onclick: async () => {
          try {
            const job = await api.downloadPlanModel(state.scene.id, key);
            state.jobs.push(job); renderJobs(); pollJobs(); render();
          } catch (error) { fail(error); }
        }}, t('Download ({mb} MB)', {mb: info.mb})));
      if (info.licence) extra.push(h('span', {class: 'note'}, t('Licence {licence}: personal, non-commercial use', {licence: info.licence})));
    } else if (info?.needs_ultralytics) {
      extra.push(h('span', {class: 'note'}, t('Downloaded, but it needs Ultralytics, which this WanGP does not have')));
    } else if (info) {
      extra.push(h('span', {class: 'note'}, t('✓ downloaded')));
    }
    row.replaceChildren(h('label', {class: 'check'}, box, ' ', text), ...(extra.length ? [' ', ...extra] : []));
  };
  planModelRenders.add(render);
  render();
  return row;
}

// v181 (the user's idea): the walls drawn by hand in Photoshop, on a layer of their own over the plan, built just as they are drawn.
// The plugin fills each wall, squares it up and finds the gaps; the user says which gap is a door, a window, a way through or nothing
// (a click on it), gives the house's width if the doors' guess is wrong, and builds.
// v205: the Photoshop files «A house from the plans» left for each storey (its walls; its furniture), to download, put right and bring back
function houseLayersRow(kind) {
  const row = h('p', {class: 'note', hidden: true});
  const storey = (level) => ({'-1': t('Basement'), 0: t('Ground floor'), 1: t('First floor'), 2: t('Second floor'), 3: t('Third floor')}[level] || String(level));
  api.houseLayers(state.scene.id).then(({layers}) => {
    const files = (layers || []).filter((entry) => entry[kind]);
    if (!files.length) return;
    row.hidden = false;
    row.replaceChildren(h('span', {}, kind === 'walls'
      ? t('The house built from the plans left its walls on a Photoshop file, over each plan. Download it, put it right and choose it in «File»: it takes the place of those walls, where they are.')
      : t('The house built from the plans left its furniture on a Photoshop file, a layer for each kind, over each plan. Download it, put it right and choose it in «File»: it takes the place of that furniture, where it is.')),
      ' ', ...files.map((entry) => h('a', {href: api.fileUrl(state.scene.id, entry[kind]), download: entry[kind].split('/').pop(), class: 'button', style: 'display:inline-block;margin:4px 8px 0 0'},
        t('Download: {storey}', {storey: storey(entry.level)}))));
  }).catch(() => {});
  return row;
}

function drawnWallsDialog() {
  let read = null, planImage = null;
  // v183: a gap the plugin took for an opening and is none (the foot of the stairs): left empty, or closed with wall
  const kinds = ['door', 'window', 'opening', 'none', 'wall'];
  const colours = {door: '#f08c00', window: '#1e78ff', opening: '#2fbf5a', none: 'rgba(120,120,120,0.35)', wall: '#7a0a22'};
  const file = h('input', {type: 'file', accept: '.psd,.png,.webp,.jpg,.jpeg'});
  const levelOf = h('select', {}, ...[[-1, t('Basement')], [0, t('Ground floor')], [1, t('First floor')], [2, t('Second floor')], [3, t('Third floor')]]
    .map(([value, label]) => h('option', {value}, label)));
  levelOf.value = String(Math.max(0, ...(state.scene.levels || []).map((entry) => Number(entry.id) || 0).filter((value) => value >= 0).slice(-1)));
  const heightOf = h('input', {type: 'number', step: '0.05', min: '2', max: '6', value: '2.6', style: 'width:6em'});
  const widthOf = h('input', {type: 'number', step: '0.05', min: '1', max: '60', style: 'width:6em'});
  const depthNote = h('span', {class: 'note small'});
  const counts = h('p', {class: 'note'});
  // v192: the deck and the pool alone, for a storey already built (and touched up): its walls are left as they are
  const outdoorOnly = h('input', {type: 'checkbox'});
  const outdoorRow = h('label', {class: 'check', hidden: true}, outdoorOnly, h('span', {}, t('Only the terrace and the pool: leave the walls already built as they are')));
  outdoorOnly.addEventListener('change', () => draw());
  const canvas = h('canvas', {width: 900, height: 600, style: 'display:block;margin:0 auto;max-width:100%;max-height:58vh;width:auto;height:auto;background:#fff;border-radius:6px;cursor:pointer', hidden: true});
  const status = h('p', {class: 'note'}, t('Choose the Photoshop file (.psd) with the walls on a layer of their own over the plan, called «Murs» (or «Parets», «Walls»). Outline each wall, paint it solid or draw it as a thick line; leave a gap where each door and window is. A picture (.png) of that layer alone also works.'));
  const span = () => read ? (read.extent[2] - read.extent[0]) : 1;
  const scale = () => (Number(widthOf.value) > 0 ? Number(widthOf.value) / span() : read?.metres_per_pixel || 0);
  const draw = () => {
    if (!read) return;
    const [w, hgt] = read.size;
    canvas.hidden = false;
    canvas.width = 900; canvas.height = Math.round(900 * hgt / w);
    const k = canvas.width / w, c = canvas.getContext('2d');
    c.fillStyle = '#fff'; c.fillRect(0, 0, canvas.width, canvas.height);
    if (planImage?.naturalWidth) { c.globalAlpha = 0.55; c.drawImage(planImage, 0, 0, canvas.width, canvas.height); c.globalAlpha = 1; }
    // v192: the deck and the pool under the walls
    for (const [key, colour] of [['terrace', 'rgba(185,138,85,0.75)'], ['pool', 'rgba(74,168,216,0.85)']]) {
      c.fillStyle = colour;
      for (const [x0, z0, x1, z1] of read.outdoor?.[key] || []) c.fillRect(x0 * k, z0 * k, (x1 - x0) * k, (z1 - z0) * k);
    }
    c.fillStyle = 'rgba(200, 20, 50, 0.72)';
    for (const [x0, z0, x1, z1] of read.walls) c.fillRect(x0 * k, z0 * k, (x1 - x0) * k, (z1 - z0) * k);
    read.gaps.forEach((gap) => {
      const [x0, z0, x1, z1] = gap.box;
      c.fillStyle = colours[gap.kind] || colours.none;
      c.fillRect(x0 * k, z0 * k, (x1 - x0) * k, (z1 - z0) * k);
      if (gap.kind === 'none') {  // left empty: its outline, to find it again
        c.save(); c.strokeStyle = '#555'; c.lineWidth = 1.5; c.setLineDash([4, 3]); c.strokeRect(x0 * k, z0 * k, (x1 - x0) * k, (z1 - z0) * k); c.restore();
      }
    });
    const m = scale();
    const tally = (kind) => read.gaps.filter((gap) => gap.kind === kind).length;
    depthNote.textContent = m ? t('{depth} m deep', {depth: ((read.extent[3] - read.extent[1]) * m).toFixed(2).replace('.', ',')}) : '';
    counts.textContent = t('{walls} pieces of wall, {doors} doors, {windows} windows, {openings} ways through. Click a gap to change it: door → window → way through (no door) → empty (nothing there) → wall (closed).',
      {walls: read.walls.length, doors: tally('door'), windows: tally('window'), openings: tally('opening')})
      + (read.outdoor && (read.outdoor.terrace?.length || read.outdoor.pool?.length) ? ' ' + t('Terrace and pool too (brown and blue).') : '');
    const hasOutdoor = Boolean(read.outdoor && (read.outdoor.terrace?.length || read.outdoor.pool?.length));
    if (outdoorRow.hidden && hasOutdoor) {  // v194: the storey already built (and maybe touched up): only the terrace and pool, by default
      outdoorOnly.checked = state.scene.objects.some((entry) => entry.drawn_walls === Number(levelOf.value) && entry.type === 'wall');
    }
    outdoorRow.hidden = !hasOutdoor;
    buildButton.textContent = hasOutdoor && outdoorOnly.checked ? t('Put in the terrace and the pool') : t('Build the walls');
  };
  canvas.addEventListener('click', (event) => {
    if (!read) return;
    const rect = canvas.getBoundingClientRect(), k = canvas.width / read.size[0];
    const x = (event.clientX - rect.left) * canvas.width / rect.width / k, z = (event.clientY - rect.top) * canvas.height / rect.height / k;
    const reach = 6 / k;
    const gap = read.gaps.find(({box}) => x >= box[0] - reach && x <= box[2] + reach && z >= box[1] - reach && z <= box[3] + reach);
    if (!gap) return;
    gap.kind = kinds[(kinds.indexOf(gap.kind) + 1) % kinds.length];
    draw();
  });
  widthOf.addEventListener('input', draw);
  const show = (result) => {
    read = result;
    if (read.house_level !== undefined) {  // v205: a house's own walls file, put right: its storey, height and scale as built
      levelOf.value = String(read.house_level);
      heightOf.value = String(read.house_height || 2.6);
    }
    widthOf.value = (span() * read.metres_per_pixel).toFixed(2);
    // v259: a storey over one already built from a plan of the same size: its scale too (the same house), and the next storey up
    const same = (read.storeys || []).filter((entry) => !entry.from_house && JSON.stringify(entry.size) === JSON.stringify(read.size));
    if (read.house_level === undefined && same.length) {
      const built = new Set((read.storeys || []).map((entry) => entry.level));
      if (!guessedLevel && built.has(Number(levelOf.value))) levelOf.value = String(Math.max(...built) + 1);
      const near = same.reduce((best, entry) => Math.abs(entry.level - Number(levelOf.value)) < Math.abs(best.level - Number(levelOf.value)) ? entry : best);
      if (near.level !== Number(levelOf.value) && near.metres_per_pixel) {
        widthOf.value = (span() * near.metres_per_pixel).toFixed(2);
        sameNote.textContent = t('Same scale and place as the storey «{storey}» already built: it goes on top of it.', {storey: levelName({id: near.level})});
      }
    }
    planImage = null;
    if (read.plan) { planImage = new Image(); planImage.onload = draw; planImage.src = api.fileUrl(state.scene.id, read.plan); }
    status.textContent = read.house_level !== undefined ? t('The walls of the house built from the plans, as you left them on the file: they go where the house\'s walls are, at its scale, in their place. Its furniture stays.')
      : read.layer_name ? t('Walls read from the layer «{layer}». The width comes from the doors (about 0.85 m each): put it right if you know it.', {layer: read.layer_name})
      : t('Walls read from the picture. The width comes from the doors (about 0.85 m each): put it right if you know it.');
    draw();
  };
  // v183: the storey from the file's name (baixa, primera, segona, soterrani...)
  let guessedLevel = false;
  const sameNote = h('p', {class: 'note'});
  const next = h('div', {class: 'note', hidden: true, style: 'border:1px solid #c9a227;border-radius:8px;padding:8px 10px;margin:6px 0'});
  // v261 (the user: «the furniture of the first storey it let me, of the other no»): every storey built from drawn walls, each with
  // its furniture from its own plan, whenever the dialog is open (not only the one just built)
  const storeysRow = h('div', {style: 'display:flex;flex-wrap:wrap;gap:6px;margin-top:6px'});
  const furnish = async (entry) => {
    try {
      const blob = await (await fetch(api.fileUrl(state.scene.id, entry.plan))).blob();
      const job = await api.furniturePlan(state.scene.id, new File([blob], `planol_planta_${entry.level}.png`, {type: blob.type || 'image/png'}), entry.level);
      closeDialog();
      state.jobs.push(job);
      showBusy(job);
      pollJobs();
    } catch (error) { fail(error); }
  };
  const showStoreys = async (just = null) => {
    let storeys = [];
    try { storeys = (await api.wallsDrawingStoreys(state.scene.id)).storeys || []; } catch { storeys = []; }
    storeys = storeys.filter((entry) => entry.plan).sort((a, b) => a.level - b.level);
    if (!storeys.length) return;
    const furnished = new Set(state.scene.objects.filter((entry) => entry.drawn_furniture !== undefined).map((entry) => entry.drawn_furniture));
    storeysRow.replaceChildren(h('span', {}, t('Furniture from its plan:')), ...storeys.map((entry) => h('button', {class: entry.level === just ? 'primary small' : 'plain small', type: 'button',
      onclick: () => furnish(entry)}, `${levelName({id: entry.level})}${furnished.has(entry.level) ? ' ✓' : ''}`)),
      h('button', {class: 'plain small', type: 'button', onclick: () => closeDialog()}, t('Done: close')));
    if (!next.contains(storeysRow)) next.append(storeysRow);
    // v264: opened again, the storey proposed is the next one up from those built (the file's name may still say otherwise)
    if (just === null && !read) levelOf.value = String(Math.max(...storeys.map((entry) => entry.level)) + 1);
    if (just === null && !next.dataset.intro) next.dataset.intro = '1', next.prepend(h('span', {}, t('Storeys already built: add another below, or put in the furniture of one.')), h('br'));
    next.hidden = false;
  };
  const guessLevel = (name) => {
    const words = String(name || '').toLowerCase();
    const found = [[/soterr|sotan|basement|semis/, -1], [/baix|ground|planta.?0|\bpb\b|bajo/, 0], [/primer|first|planta.?1|\bp1\b/, 1],
      [/segon|second|planta.?2|\bp2\b/, 2], [/tercer|third|planta.?3|\bp3\b/, 3]].find(([pattern]) => pattern.test(words));
    guessedLevel = Boolean(found);
    sameNote.textContent = '';
    if (found) levelOf.value = String(found[1]);
  };
  const forget = () => { read = null; planImage = null; canvas.hidden = true; counts.textContent = ''; depthNote.textContent = ''; proposal.replaceChildren(); };
  const clearer = (input) => h('button', {type: 'button', class: 'plain small', title: t('Choose none'), onclick: () => { input.value = ''; forget(); }}, '×');
  file.addEventListener('change', async () => {
    if (!file.files[0]) return;
    planFile.value = '';
    guessLevel(file.files[0].name);
    status.textContent = t('Reading the walls…');
    proposal.replaceChildren();
    try { show(await api.wallsDrawing(state.scene.id, file.files[0])); } catch (error) { status.textContent = ''; fail(error); }
  });
  // v182: no layer drawn yet: the plugin finds the walls on the plan and makes the Photoshop file, «Murs» over the plan, to put right
  const planFile = h('input', {type: 'file', accept: '.png,.jpg,.jpeg,.webp'});
  const proposal = h('p', {class: 'note'});
  planFile.addEventListener('change', async () => {
    if (!planFile.files[0]) return;
    file.value = '';
    guessLevel(planFile.files[0].name);
    status.textContent = t('Finding the walls on the plan…');
    try {
      const result = await api.wallsDrawingPropose(state.scene.id, planFile.files[0]);
      show(result);
      const name = `${(planFile.files[0].name || 'planol').replace(/\.[^.]+$/, '')}_murs.psd`;
      proposal.replaceChildren(h('a', {href: api.fileUrl(state.scene.id, result.psd), download: name, class: 'button primary', style: 'display:inline-block;margin-right:8px'}, t('Download the Photoshop file')),
        t('The walls the plugin found are on the layer «Murs», in red over the plan; the doors on «Portes» (orange) and the windows on «Finestres» (blue). In Photoshop: rub out with the eraser what is not a wall (words, a handrail) and paint in red what it missed; a door or window wrong, rub it out on its layer or paint it on the other. Save it and choose it above, in «File». If it is right as it is, build it straight away.'));
    } catch (error) { status.textContent = ''; fail(error); }
  });
  const buildButton = h('button', {class: 'primary', onclick: () => build()}, t('Build the walls'));
  const build = async () => {
    if (!read) { toast(t('Choose the file with the walls first.'), 'error'); return; }
    // v259: building on a storey that has its walls already replaces them: said first (the user meant the next storey up)
    const level = Number(levelOf.value);
    const outdoor = outdoorOnly.checked && !outdoorRow.hidden;
    if (!outdoor && read.house_level === undefined && state.scene.objects.some((entry) => entry.drawn_walls === level && entry.type === 'wall')
        && !window.confirm(t('The storey «{storey}» has its walls already: they will be replaced by these. For another storey, choose it in «Storey».', {storey: levelName({id: level})}))) return;
    try {
      await save();
      const done = await api.wallsDrawingBuild(state.scene.id, {read: {...read, gaps: read.gaps.filter((gap) => gap.kind !== 'none')},
        metres_per_pixel: scale(), level: Number(levelOf.value), height: Number(heightOf.value) || 2.6, outdoor_only: outdoorOnly.checked && !outdoorRow.hidden});
      const fresh = await api.scene(state.scene.id);
      adoptServerScene(fresh.scene);
      // v186: the storey just built, on its own; v259: with two or more storeys, the whole house, to see them together
      state.levelFilter = new Set(state.scene.objects.filter((entry) => entry.drawn_walls !== undefined && entry.type === 'wall').map((entry) => entry.drawn_walls)).size > 1 ? 'all' : done.level;
      renderAll();
      if (done.terrace !== undefined) { closeDialog(); toast(t('Terrace and pool put in: {terrace} pieces of deck, {pool} pool.', {terrace: done.terrace, pool: done.pool})); return; }
      const summary = t('Walls built: {walls} pieces, {doors} doors, {windows} windows; {width} × {depth} m.', {walls: done.walls, doors: done.doors, windows: done.windows,
        width: String(done.width).replace('.', ','), depth: String(done.depth).replace('.', ',')});
      toast(summary);
      // v260 (the user: «it does not let me add another one, and then it should go on with the furniture»): the dialog stays, to go on
      const plan = read.plan;
      const storey = done.level;
      forget();
      file.value = ''; planFile.value = '';
      levelOf.value = String(storey + 1);
      guessedLevel = false;
      sameNote.textContent = '';
      next.replaceChildren(h('strong', {}, t('«{storey}» is built.', {storey: levelName({id: storey})})), ' ', summary, h('br'),
        t('Another storey: choose its file or its plan below (the storey is already the next one up). Or go on with this one\'s furniture.'));
      await showStoreys(storey);
      next.hidden = false;
    } catch (error) { fail(error); }
  };
  const dialog = openDialog(h('h3', {}, t('Walls drawn on the plan')), next, status, houseLayersRow('walls'),
    h('div', {class: 'field'}, h('label', {}, t('File')), file, clearer(file)),
    h('div', {class: 'field'}, h('label', {}, t('No layer yet? The plan')), planFile, clearer(planFile)),
    proposal,
    h('div', {class: 'actions', style: 'align-items:center;gap:10px;justify-content:flex-start'},
      h('label', {}, t('Storey')), levelOf, h('label', {}, t('Wall height (m)')), heightOf,
      h('label', {}, t('House width (m)')), widthOf, depthNote),
    sameNote,
    canvas, counts, outdoorRow,
    h('p', {class: 'note small'}, h('span', {style: `color:${colours.door}`}, '■ '), t('door'), '  ', h('span', {style: `color:${colours.window}`}, '■ '), t('window'), '  ',
      h('span', {style: `color:${colours.opening}`}, '■ '), t('way through'), '  ', h('span', {style: 'color:#999'}, '□ '), t('empty'), '  ',
      h('span', {style: 'color:#c81432'}, '■ '), t('wall'), '  ', h('span', {style: `color:${colours.wall}`}, '■ '), t('gap closed with wall')),
    h('div', {class: 'actions'}, h('button', {class: 'plain', onclick: closeDialog}, t('Cancel')), buildButton));
  dialog.classList.add('wide');
  dialog.addEventListener('close', () => dialog.classList.remove('wide'), {once: true});
  showStoreys();
}

// v187 (the user: «the real picture of the façade … join the two windows below and make them bigger, as like as it can»): a photo of
// one side, marked in Photoshop: «Façana» the whole face corner to corner, «Finestres» each pane, «Portes» each door. The plugin
// straightens the face and lays the openings on that side of the house, in metres.
function facadePhotoDialog(given = null) {
  let read = null, photo = null;
  const file = h('input', {type: 'file', accept: '.psd'});
  // v267: no PSD yet: the photo itself, marked by Magic Mask (and DeepBump's relief, when downloaded), to check here or in Photoshop
  const photoFile = h('input', {type: 'file', accept: '.png,.jpg,.jpeg,.webp'});
  photoFile.addEventListener('change', async () => {
    if (!photoFile.files[0]) return;
    try {
      await save();
      const job = await api.facadePhotoPropose(state.scene.id, photoFile.files[0]);
      closeDialog();
      state.jobs.push(job);
      showBusy(job);
      pollJobs();
    } catch (error) { fail(error); }
  });
  const download = h('p', {class: 'note'});
  const side = h('select', {}, ...[['bottom', t('The bottom of the plan')], ['top', t('The top of the plan')], ['left', t('The left of the plan')], ['right', t('The right of the plan')]]
    .map(([value, label]) => h('option', {value}, label)));
  const status = h('p', {class: 'note'}, t('Choose the Photoshop file of the photo. On a layer «Murs» (or «Façana») outline or paint the whole face of the house, corner to corner (from an angle it slants: mark it as it is; the house\'s side may show too), and the frame\'s recesses. On «Finestres» each pane of glass, as far as it goes; on «Fustes» the wood panels; on «Portes», each door. Outlines or painted, both are read.'));
  const pictures = h('div', {style: 'display:grid;grid-template-columns:1fr 1fr;gap:10px;align-items:start'});
  const shot = h('canvas', {width: 640, height: 360, style: 'width:100%;height:auto;border-radius:6px;background:#111', hidden: true});
  const face = h('canvas', {width: 640, height: 360, style: 'width:100%;height:auto;border-radius:6px;background:#fff;cursor:pointer', hidden: true});
  pictures.append(shot, face);
  const counts = h('p', {class: 'note'});
  const colours = {window: '#1e78ff', door: '#f08c00', wood: '#a8784c', recess: 'rgba(255,255,255,0.85)', none: 'rgba(120,120,120,0.35)', 'no-wood': 'rgba(120,120,120,0.35)', 'no-recess': 'rgba(120,120,120,0.2)'};
  // v271 (the user: «what do these options mean, if I do not see the plan?»): the house seen from above, its walls, the side chosen in
  // yellow and an eye where the photo was taken from; a click near a side chooses it
  const map = h('canvas', {width: 240, height: 240, style: 'background:#1d1b17;border-radius:8px;cursor:pointer;display:block', title: t('Click the side of the house that the photo shows')});
  const mapNote = h('span', {class: 'note'}, t('Seen from above. Yellow: the side the photo shows; the eye: where it was taken from. Click a side to choose it.'));
  const walls = state.scene.objects.filter((item) => item.type === 'wall' && (item.level || 0) === Math.min(...state.scene.objects.filter((entry) => entry.type === 'wall').map((entry) => entry.level || 0)));
  const footprint = (() => {
    let x0 = Infinity, z0 = Infinity, x1 = -Infinity, z1 = -Infinity;
    for (const item of walls) {
      const turned = Math.abs(((item.rotation?.[1] || 0) % 180 + 180) % 180 - 90) < 45;
      const w = (turned ? item.size.d : item.size.w) / 2, d = (turned ? item.size.w : item.size.d) / 2;
      x0 = Math.min(x0, item.position[0] - w); x1 = Math.max(x1, item.position[0] + w);
      z0 = Math.min(z0, item.position[2] - d); z1 = Math.max(z1, item.position[2] + d);
    }
    return Number.isFinite(x0) ? {x0, z0, x1, z1} : null;
  })();
  const drawMap = () => {
    const c = map.getContext('2d');
    c.clearRect(0, 0, map.width, map.height);
    if (!footprint) { c.fillStyle = '#aaa'; c.font = '12px sans-serif'; c.fillText(t('No walls yet'), 70, 120); return; }
    const pad = 40, span = Math.max(footprint.x1 - footprint.x0, footprint.z1 - footprint.z0) || 1;
    const k = (map.width - 2 * pad) / span;
    const ox = pad + ((map.width - 2 * pad) - (footprint.x1 - footprint.x0) * k) / 2, oz = pad + ((map.height - 2 * pad) - (footprint.z1 - footprint.z0) * k) / 2;
    const X = (x) => ox + (x - footprint.x0) * k, Z = (z) => oz + (z - footprint.z0) * k;
    c.fillStyle = '#d8d2c4';
    for (const item of walls) {
      const turned = Math.abs(((item.rotation?.[1] || 0) % 180 + 180) % 180 - 90) < 45;
      const w = (turned ? item.size.d : item.size.w) / 2, d = (turned ? item.size.w : item.size.d) / 2;
      c.fillRect(X(item.position[0] - w), Z(item.position[2] - d), Math.max(1.5, 2 * w * k), Math.max(1.5, 2 * d * k));
    }
    const [a, b, eye] = {bottom: [[footprint.x0, footprint.z1], [footprint.x1, footprint.z1], [0, 1]], top: [[footprint.x0, footprint.z0], [footprint.x1, footprint.z0], [0, -1]],
      left: [[footprint.x0, footprint.z0], [footprint.x0, footprint.z1], [-1, 0]], right: [[footprint.x1, footprint.z0], [footprint.x1, footprint.z1], [1, 0]]}[side.value];
    c.strokeStyle = '#ffd23c'; c.lineWidth = 6; c.beginPath(); c.moveTo(X(a[0]), Z(a[1])); c.lineTo(X(b[0]), Z(b[1])); c.stroke();
    const mx = (X(a[0]) + X(b[0])) / 2 + eye[0] * 26, mz = (Z(a[1]) + Z(b[1])) / 2 + eye[1] * 26;
    c.font = '20px sans-serif'; c.textAlign = 'center'; c.textBaseline = 'middle'; c.fillText('👁', mx, mz);
    c.fillStyle = '#9a9488'; c.font = '11px sans-serif';
    c.fillText(t('Plan\'s top'), map.width / 2, 10); c.fillText(t('Plan\'s bottom'), map.width / 2, map.height - 8);
  };
  map.addEventListener('click', (event) => {
    const rect = map.getBoundingClientRect();
    const x = (event.clientX - rect.left) / rect.width - 0.5, y = (event.clientY - rect.top) / rect.height - 0.5;
    side.value = Math.abs(x) > Math.abs(y) ? (x > 0 ? 'right' : 'left') : (y > 0 ? 'bottom' : 'top');
    drawMap();
  });
  side.addEventListener('change', drawMap);
  const depthOf = h('input', {type: 'number', step: '0.05', min: '0.05', max: '1', value: '0.3', style: 'width:6em'});
  // v189: the top storey narrower than the one below in the photo: made as wide as the photo shows it
  const fitTop = h('input', {type: 'checkbox', checked: true});
  const fitRow = h('label', {class: 'check', hidden: true}, fitTop, h('span', {}, ''));
  // v191: the top storey's side that shows in the photo, with its marks
  const sideToo = h('input', {type: 'checkbox', checked: true});
  const sideRow = h('label', {class: 'check', hidden: true}, sideToo, h('span', {}, ''));
  const draw = () => {
    if (!read) return;
    shot.hidden = face.hidden = false;
    const [w, hgt] = read.size;
    shot.height = Math.round(shot.width * hgt / w);
    const c = shot.getContext('2d'), k = shot.width / w;
    if (photo?.naturalWidth) c.drawImage(photo, 0, 0, shot.width, shot.height); else { c.fillStyle = '#222'; c.fillRect(0, 0, shot.width, shot.height); }
    c.strokeStyle = '#ffd23c'; c.lineWidth = 3; c.beginPath();
    (read.outline?.length > 3 ? read.outline : read.corners).forEach(([x, y], i) => (i ? c.lineTo(x * k, y * k) : c.moveTo(x * k, y * k))); c.closePath(); c.stroke();
    // the face straightened, with its openings where they will go
    face.height = Math.round(face.width * 0.55);
    const f = face.getContext('2d');
    f.fillStyle = '#fff'; f.fillRect(0, 0, face.width, face.height);
    const pad = 16, fw = face.width - 2 * pad, fh = face.height - 2 * pad;
    f.fillStyle = 'rgba(200, 20, 50, 0.6)'; f.fillRect(pad, pad, fw, fh);
    if (read.top_storey) {  // v189: beyond the top storey's ends, up to the floor between them, there is no wall
      const top = read.openings.filter((o) => o.kind === 'recess').map((o) => o.v[1]).sort((a, b) => a - b)[0] ?? 0.45;
      f.fillStyle = '#fff';
      f.fillRect(pad, pad, read.top_storey[0] * fw, top * fh);
      f.fillRect(pad + read.top_storey[1] * fw, pad, (1 - read.top_storey[1]) * fw, top * fh);
    }
    // v188: the recesses first (the frame stands out round them), then the wood and the glass set back in them
    const rank = {recess: 0, 'no-recess': 0, wood: 1, 'no-wood': 1};
    [...read.openings].sort((a, b) => (rank[a.kind] ?? 2) - (rank[b.kind] ?? 2)).forEach((o) => {
      f.fillStyle = colours[o.kind] || colours.none;
      f.clearRect(pad + o.u[0] * fw, pad + o.v[0] * fh, (o.u[1] - o.u[0]) * fw, (o.v[1] - o.v[0]) * fh);
      f.fillRect(pad + o.u[0] * fw, pad + o.v[0] * fh, (o.u[1] - o.u[0]) * fw, (o.v[1] - o.v[0]) * fh);
    });
    const tally = (kind) => read.openings.filter((o) => o.kind === kind).length;
    counts.textContent = t('{windows} windows and {doors} doors on the face. Click one on the right to change it: window → door → leave it out.', {windows: tally('window'), doors: tally('door')})
      + (read.volume ? ' ' + t('{recesses} recesses with {wood} wood panels: the frame stands out round them (click a panel to leave it out).', {recesses: tally('recess'), wood: tally('wood')}) : '');
  };
  face.addEventListener('click', (event) => {
    if (!read) return;
    const rect = face.getBoundingClientRect(), pad = 16;
    const x = ((event.clientX - rect.left) * face.width / rect.width - pad) / (face.width - 2 * pad);
    const y = ((event.clientY - rect.top) * face.height / rect.height - pad) / (face.height - 2 * pad);
    const inside = (o) => x >= o.u[0] && x <= o.u[1] && y >= o.v[0] && y <= o.v[1];
    const hit = read.openings.find((o) => inside(o) && ['window', 'door', 'none'].includes(o.kind))
      || read.openings.find((o) => inside(o) && ['wood', 'no-wood'].includes(o.kind));
    if (!hit) return;
    const next = {window: 'door', door: 'none', none: 'window', wood: 'no-wood', 'no-wood': 'wood'};
    hit.kind = next[hit.kind] || hit.kind;
    draw();
  });
  const showRead = (result) => {
      read = result;
      photo = null;
      if (read.photo) { photo = new Image(); photo.onload = draw; photo.src = api.fileUrl(state.scene.id, read.photo); }
      status.textContent = t('Left: the face you painted (yellow). Right: it straightened, with the openings where they will go on the house. Say which side of the plan the photo shows.');
      fitRow.hidden = !read.top_storey;
      sideRow.hidden = !read.side;
      if (read.side) sideRow.lastChild.textContent = t('The top storey\'s side shows in the photo too ({count} marks on it): build it as well', {count: read.side.openings.filter((o) => o.kind !== 'recess').length});
      if (read.top_storey) fitRow.lastChild.textContent = t('The top storey is narrower in the photo ({share} % of the one below): make it that size (its plan\'s shape kept)', {share: Math.round((read.top_storey[1] - read.top_storey[0]) * 100)});
      if (read.psd) {
        download.replaceChildren(h('a', {href: api.fileUrl(state.scene.id, read.psd), download: read.psd.split('/').pop(), class: 'button'}, t('Download the Photoshop file')), ' ',
          t('Marked by Magic Mask{relief}: put it right in Photoshop if needed and choose it above.', {relief: read.relief ? t(' and DeepBump') : ''}),
          read.doubtful ? ' ' + t('{count} windows or doors that do not sit back in the wall (a sign, a reflection?) are on the layer «Dubtoses», not built: paint them on «Finestres» if they are.', {count: read.doubtful}) : '',
          // v268: what MoGe-2 measured in 3D
          read.measured ? h('div', {}, t('MoGe-2 read it in 3D: the façade is {width} × {height} m{recess}{added}.', {width: String(read.measured.width_m).replace('.', ','),
            height: String(read.measured.height_m).replace('.', ','),
            recess: read.measured.recess_m ? t('; its glass sits {metres} m back', {metres: String(read.measured.recess_m).replace('.', ',')}) : '',
            added: read.measured.added ? t('; {count} openings found by their depth', {count: read.measured.added}) : ''})) : '');
        if (read.measured?.recess_m) depthOf.value = String(read.measured.recess_m);
      }
      draw();
  };
  file.addEventListener('change', async () => {
    if (!file.files[0]) return;
    status.textContent = t('Reading the photo…');
    try {
      showRead(await api.facadePhoto(state.scene.id, file.files[0]));
    } catch (error) { status.textContent = ''; fail(error); }
  });
  const apply = async () => {
    if (!read) { toast(t('Choose the photo first.'), 'error'); return; }
    try {
      await save();
      const done = await api.facadePhotoApply(state.scene.id, {side: side.value, depth: Number(depthOf.value) || 0.3,
        top_storey: read.top_storey && fitTop.checked ? read.top_storey : null,
        side_face: read.side && sideToo.checked ? read.side : null,
        openings: read.openings.filter((o) => ['window', 'door', 'wood', 'recess'].includes(o.kind))});
      const fresh = await api.scene(state.scene.id);
      adoptServerScene(fresh.scene);
      state.levelFilter = 'all';
      renderAll();
      closeDialog();
      toast(t('Façade built again: {count} openings on {floors} floors.', {count: done.levels.reduce((sum, entry) => sum + entry.openings, 0), floors: done.levels.length}));
    } catch (error) { fail(error); }
  };
  const dialog = openDialog(h('h3', {}, t('Façade from a photo')), status,
    h('div', {class: 'field'}, h('label', {}, t('File')), file),
    h('div', {class: 'field'}, h('label', {}, t('No PSD yet? The photo (Magic Mask marks it)')), photoFile), download,
    h('div', {class: 'field'}, h('label', {}, t('Side of the house')), side),
    h('div', {style: 'display:flex;gap:12px;align-items:center'}, map, mapNote),
    h('div', {class: 'field'}, h('label', {}, t('How far the glass and wood sit back (m)')), depthOf),
    fitRow, sideRow,
    pictures, counts,
    h('div', {class: 'actions'}, h('button', {class: 'plain', onclick: closeDialog}, t('Cancel')), h('button', {class: 'primary', onclick: apply}, t('Build this side again'))));
  dialog.classList.add('wide');
  dialog.addEventListener('close', () => dialog.classList.remove('wide'), {once: true});
  drawMap();
  if (given) showRead(given);
}

// v192 (the user: «from the mesh, pick a thing and tell it: a window goes here»): the next click on the wall says where; a small form
// says how big; the wall is cut round it and the window or door put in.
function placeOpening(item, kind) {
  toast(t('Click on the wall where the {what} goes (Esc: never mind).', {what: kind === 'door' ? t('door') : t('window')}));
  const cancel = (event) => { if (event.key === 'Escape') { stage.startPlacing(null); document.removeEventListener('keydown', cancel, true); } };
  document.addEventListener('keydown', cancel, true);
  stage.startPlacing(({id, point}) => {
    document.removeEventListener('keydown', cancel, true);
    const target = state.scene.objects.find((entry) => entry.id === id);
    if (!target || !(target.type === 'wall' || /^paret/i.test(target.name || ''))) { toast(t('That is not a wall: choose the button again and click on a wall.'), 'error'); return; }
    const door = kind === 'door';
    const width = h('input', {type: 'number', step: '0.05', min: '0.3', max: '8', value: door ? '0.85' : '1.2', style: 'width:6em'});
    const height = h('input', {type: 'number', step: '0.05', min: '0.3', max: '5', value: door ? '2.1' : '1.2', style: 'width:6em'});
    const sill = h('input', {type: 'number', step: '0.05', min: '0', max: '4', value: door ? '0' : '0.9', style: 'width:6em', disabled: door});
    const go = async () => {
      try {
        await save();
        await api.wallOpening(state.scene.id, {object_id: id, point, kind, width: Number(width.value), height: Number(height.value), sill: Number(sill.value)});
        const fresh = await api.scene(state.scene.id);
        adoptServerScene(fresh.scene);
        renderAll();
        closeDialog();
        toast(door ? t('Door put in.') : t('Window put in.'));
      } catch (error) { fail(error); }
    };
    openDialog(h('h3', {}, door ? t('A door here') : t('A window here')),
      h('p', {class: 'note'}, t('Centred where you clicked; the wall is cut round it (and the pieces of wall in line with it there).')),
      h('div', {class: 'actions', style: 'gap:10px;justify-content:flex-start;align-items:center'},
        h('label', {}, t('Width (m)')), width, h('label', {}, t('Height (m)')), height, h('label', {}, t('From the floor (m)')), sill),
      h('div', {class: 'actions'}, h('button', {class: 'plain', onclick: closeDialog}, t('Cancel')), h('button', {class: 'primary', onclick: go}, t('Put it in'))));
  });
  void item;
}

// v193 (the user: «pick two walls in 3D and say: between this wall and this one goes a window»): the second wall clicked, what goes in
// the gap chosen; its width is the gap's.
function fillBetween(item) {
  toast(t('Click the other wall, on the other side of the gap (Esc: never mind).'));
  const cancel = (event) => { if (event.key === 'Escape') { stage.startPlacing(null); document.removeEventListener('keydown', cancel, true); } };
  document.addEventListener('keydown', cancel, true);
  stage.startPlacing(({id}) => {
    document.removeEventListener('keydown', cancel, true);
    const other = state.scene.objects.find((entry) => entry.id === id);
    if (!other || other.id === item.id || !(other.type === 'wall' || /^paret/i.test(other.name || ''))) { toast(t('That is not another wall: choose the button again and click the wall across the gap.'), 'error'); return; }
    const kind = h('select', {}, ...[['window', t('Window')], ['glazing', t('Glass from floor to ceiling')], ['door', t('Door')], ['opening', t('A way through (nothing in it)')]]
      .map(([value, label]) => h('option', {value}, label)));
    const height = h('input', {type: 'number', step: '0.05', min: '0.3', max: '5', value: '1.2', style: 'width:6em'});
    const sill = h('input', {type: 'number', step: '0.05', min: '0', max: '4', value: '0.9', style: 'width:6em'});
    const fit = () => {
      const value = kind.value;
      sill.disabled = value !== 'window';
      height.disabled = value === 'glazing';
      if (value === 'door' || value === 'opening') height.value = '2.1';
      if (value === 'window') height.value = '1.2';
    };
    kind.addEventListener('change', fit);
    const go = async () => {
      try {
        await save();
        const done = await api.betweenWalls(state.scene.id, {first_id: item.id, second_id: other.id, kind: kind.value, height: Number(height.value), sill: Number(sill.value)});
        const fresh = await api.scene(state.scene.id);
        adoptServerScene(fresh.scene);
        renderAll();
        closeDialog();
        toast(t('Put in: {width} m wide, {height} m high.', {width: String(done.width).replace('.', ','), height: String(done.height).replace('.', ',')}));
      } catch (error) { fail(error); }
    };
    openDialog(h('h3', {}, t('Between these two walls')),
      h('p', {class: 'note'}, t('It fills the gap between them, as wide as the gap; what stood in it before goes.')),
      h('div', {class: 'actions', style: 'gap:10px;justify-content:flex-start;align-items:center'},
        h('label', {}, t('What goes')), kind, h('label', {}, t('Height (m)')), height, h('label', {}, t('From the floor (m)')), sill),
      h('div', {class: 'actions'}, h('button', {class: 'plain', onclick: closeDialog}, t('Cancel')), h('button', {class: 'primary', onclick: go}, t('Put it in'))));
    fit();
  });
}

// v195 (the user: «shall we go to the furniture and objects?» — Deepy proposes, the user puts it right in Photoshop): the furniture of a
// storey from its plan's PSD (a layer per piece named with what it is, or «Mobles» with a name in each rectangle), placed on the walls
// already built. Names can be put right here too, and a piece left out.
function furniturePlanDialog(given = null) {
  let read = given, planImage = null;
  const file = h('input', {type: 'file', accept: '.psd'});
  const planFile = h('input', {type: 'file', accept: '.png,.jpg,.jpeg,.webp'});
  const levelOf = h('select', {}, ...[[-1, t('Basement')], [0, t('Ground floor')], [1, t('First floor')], [2, t('Second floor')], [3, t('Third floor')]]
    .map(([value, label]) => h('option', {value}, label)));
  levelOf.value = String(given?.level ?? 0);
  const guess = (name) => {
    const words = String(name || '').toLowerCase();
    const found = [[/soterr|sotan|basement/, -1], [/baix|ground|bajo/, 0], [/primer|first/, 1], [/segon|second/, 2], [/tercer|third/, 3]].find(([pattern]) => pattern.test(words));
    if (found) levelOf.value = String(found[1]);
  };
  const status = h('p', {class: 'note'}, t('Choose the plan\'s Photoshop file with the furniture: a layer per piece named with what it is («Llit», «Sofà», «Taula»…) and the piece drawn on it; or a layer «Mobles» with a rectangle per piece and its name written inside with the text tool. Or, below, the plan\'s picture: Deepy proposes the furniture and makes that file for you to put right.'));
  const canvas = h('canvas', {width: 900, height: 600, style: 'display:block;margin:0 auto;max-width:100%;max-height:52vh;width:auto;height:auto;background:#fff;border-radius:6px', hidden: true});
  const list = h('div', {class: 'furniture-list', style: 'max-height:26vh;overflow:auto;display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:4px 12px'});
  const download = h('p', {class: 'note'});
  const draw = () => {
    if (!read) return;
    const [w, hgt] = read.size;
    canvas.hidden = false;
    canvas.width = 900; canvas.height = Math.round(900 * hgt / w);
    const k = canvas.width / w, c = canvas.getContext('2d');
    c.fillStyle = '#fff'; c.fillRect(0, 0, canvas.width, canvas.height);
    if (planImage?.naturalWidth) { c.globalAlpha = 0.6; c.drawImage(planImage, 0, 0, canvas.width, canvas.height); c.globalAlpha = 1; }
    c.font = '12px sans-serif'; c.textAlign = 'center';
    read.pieces.forEach((piece) => {
      if (piece.keep === false) return;
      c.fillStyle = 'rgba(210,60,160,0.28)'; c.strokeStyle = '#c0307f'; c.lineWidth = 2;
      c.beginPath(); piece.corners.forEach(([x, y], i) => (i ? c.lineTo(x * k, y * k) : c.moveTo(x * k, y * k))); c.closePath(); c.fill(); c.stroke();
      const [cx, cy] = piece.centre, [fx, fy] = piece.front;  // its front, a short line
      c.beginPath(); c.moveTo(cx * k, cy * k); c.lineTo((cx + fx * piece.depth / 2) * k, (cy + fy * piece.depth / 2) * k); c.stroke();
      c.fillStyle = '#111'; c.fillText(piece.name, cx * k, cy * k - 4);
    });
  };
  const fillList = () => {
    list.replaceChildren(...read.pieces.map((piece) => {
      const keep = h('input', {type: 'checkbox', checked: piece.keep !== false, onchange: () => { piece.keep = keep.checked; draw(); }});
      const name = h('input', {type: 'text', value: piece.name, style: 'width:9em', oninput: () => { piece.name = name.value; draw(); }});
      // a quarter turn: its front a quarter round (a sofa in the middle of a room has no wall to say which way it faces)
      const turn = h('button', {type: 'button', class: 'plain small', title: t('Turn it a quarter (its front)'), onclick: (event) => {
        event.preventDefault();
        const [fx, fy] = piece.front;
        piece.front = [-fy, fx];
        [piece.width, piece.depth] = [piece.depth, piece.width];
        const [cx, cy] = piece.centre, [nx, ny] = piece.front, sx = ny, sy = -nx, hw = piece.width / 2, hd = piece.depth / 2;
        piece.corners = [[-1, -1], [1, -1], [1, 1], [-1, 1]].map(([a, b]) => [cx + sx * a * hw + nx * b * hd, cy + sy * a * hw + ny * b * hd]);
        fillList(); draw();
      }}, '↻');
      return h('label', {class: 'check'}, keep, name, turn, h('span', {class: 'small muted'}, ` ${(piece.width * scaleOf()).toFixed(2).replace('.', ',')} × ${(piece.depth * scaleOf()).toFixed(2).replace('.', ',')} m`));
    }));
  };
  let metres = 0;
  const scaleOf = () => metres || 0.02;
  const show = (result) => {
    read = result;
    metres = result.metres_per_pixel || 0;
    planImage = null;
    if (read.plan) { planImage = new Image(); planImage.onload = draw; planImage.src = api.fileUrl(state.scene.id, read.plan); }
    status.textContent = t('{count} pieces. Each faces away from the nearest wall (the short line is its front). Put a name right or leave a piece out below; or put it right in Photoshop and choose the file again.', {count: read.pieces.length})
      + (read.unknown?.length ? ' ' + t('Not known, built as a cabinet: {names}.', {names: read.unknown.join(', ')}) : '');
    download.replaceChildren(...(read.psd ? [h('a', {href: api.fileUrl(state.scene.id, read.psd), download: read.psd.split('/').pop(), class: 'button'}, t('Download the Photoshop file'))] : []));
    fillList();
    draw();
  };
  file.addEventListener('change', async () => {
    if (!file.files[0]) return;
    guess(file.files[0].name);
    status.textContent = t('Reading the furniture…');
    try { show(await api.furniturePlan(state.scene.id, file.files[0], Number(levelOf.value))); } catch (error) { status.textContent = ''; fail(error); }
  });
  planFile.addEventListener('change', async () => {
    if (!planFile.files[0]) return;
    guess(planFile.files[0].name);
    try {  // v199: the furniture detector first, Deepy for the rest (the server says if neither is there)
      const job = await api.furniturePlan(state.scene.id, planFile.files[0], Number(levelOf.value));
      closeDialog();
      state.jobs.push(job);
      showBusy(job);
      pollJobs();
    } catch (error) { fail(error); }
  });
  const build = async () => {
    if (!read) { toast(t('Choose the file with the furniture first.'), 'error'); return; }
    try {
      await save();
      const done = await api.furniturePlanBuild(state.scene.id, {pieces: read.pieces, level: Number(levelOf.value)});
      const fresh = await api.scene(state.scene.id);
      adoptServerScene(fresh.scene);
      state.levelFilter = done.level;
      renderAll();
      closeDialog();
      toast(t('Furniture put in: {count} pieces.', {count: done.pieces}));
      // v264 (the user: «once the furniture is in, the window goes and I cannot go back to the other storey»): a house built from drawn
      // walls goes back to its storeys, to build the next one or furnish another
      if (state.scene.objects.some((entry) => entry.drawn_walls !== undefined && entry.type === 'wall')) drawnWallsDialog();
    } catch (error) { fail(error); }
  };
  const dialog = openDialog(h('h3', {}, t('Furniture from the plan')), status, given ? null : houseLayersRow('furniture'),
    h('div', {class: 'actions', style: 'align-items:center;gap:10px;justify-content:flex-start'}, h('label', {}, t('Storey')), levelOf),
    h('div', {class: 'field'}, h('label', {}, t('File')), file),
    h('div', {class: 'field'}, h('label', {}, t('No layers yet? The plan (Deepy proposes)')), planFile),
    download, canvas, list,
    h('div', {class: 'actions'}, h('button', {class: 'plain', onclick: closeDialog}, t('Cancel')), h('button', {class: 'primary', onclick: build}, t('Put the furniture in'))));
  dialog.classList.add('wide');
  dialog.addEventListener('close', () => dialog.classList.remove('wide'), {once: true});
  if (given) show(given);
}

function houseFromPlanDialog() {
  // v110: every plan of the house at once, one per storey; each storey chosen here or left to Deepy, which reads the plan's title
  const plans = h('input', {type: 'file', accept: 'image/*', multiple: true});
  const storeyOptions = () => [['', t('Automatic (Deepy reads it)')], ['-1', t('Basement')], ['0', t('Ground floor')], ['1', t('Floor 1')], ['2', t('Floor 2')]];
  const list = h('div', {class: 'photo-captions'});
  let choices = [];
  let files = [];  // v252: the plans as chosen, a sketch replaced by its clean plan when the user takes it
  // v252: a hand sketch redrawn as a clean plan (Qwen Image), shown beside it; the user takes it or keeps the sketch
  const cleanRow = (index, row) => async (event) => {
    const button = event.currentTarget;
    button.disabled = true;
    button.textContent = t('Redrawing…');
    try {
      await save();
      const job = await api.cleanSketch(state.scene.id, files[index]);
      state.jobs.push(job);
      renderJobs();
      pollJobs();
      const done = await waitForJob(job.id);
      if (done.status !== 'done' || !done.result?.clean) throw new Error(done.error || t('The sketch could not be redrawn.'));
      const url = api.fileUrl(state.scene.id, done.result.clean);
      const preview = h('div', {class: 'sketch-clean', style: 'display:flex;gap:8px;align-items:flex-start;margin:6px 0'},
        h('img', {src: URL.createObjectURL(files[index]), style: 'width:45%;border:1px solid #555', alt: t('Sketch')}),
        h('img', {src: url, style: 'width:45%;border:1px solid #555', alt: t('Clean plan')}));
      const take = h('button', {class: 'primary small', type: 'button', onclick: async () => {
        const blob = await (await fetch(url)).blob();
        files[index] = new File([blob], done.result.clean.split('/').pop(), {type: blob.type || 'image/png'});
        take.disabled = true;
        take.textContent = t('The clean plan is the one read');
        row.querySelector('.plan-name').textContent = files[index].name;
      }}, t('Use the clean plan'));
      row.after(h('div', {}, preview, h('div', {class: 'actions'}, take,
        h('span', {class: 'note'}, t('Check that the measurements and rooms are the sketch\'s: the model may misread a number.')))));
      button.textContent = t('Redraw again');
    } catch (error) { fail(error); button.textContent = t('Clean the sketch'); }
    button.disabled = false;
  };
  plans.addEventListener('change', () => {
    files = [...plans.files];
    choices = files.map(() => '');
    list.replaceChildren(...files.map((file, index) => {
      const row = h('div', {class: 'actions', style: 'margin:4px 0'},
        h('span', {class: 'plan-name', style: 'min-width:14em;overflow:hidden;text-overflow:ellipsis;white-space:nowrap'}, file.name),
        h('select', {onchange: (event) => { choices[index] = event.target.value; }}, storeyOptions().map(([value, label]) => h('option', {value}, label))));
      row.append(h('button', {class: 'plain small', type: 'button', title: t('A plan drawn by hand: Qwen Image redraws it clean (straight walls, doors, windows, each room with its name and measurements), to read instead of the sketch'),
        onclick: cleanRow(index, row)}, t('Clean the sketch')));
      return row;
    }));
  });
  const notes = h('textarea', {rows: 3, placeholder: t('Optional: what Deepy should know (the ground floor ceilings are 3.0 m, upstairs 2.7 m…)')});
  const saved = savedHouseReview();
  // v118: the key to the plan's symbols (doors, windows, stairs...) given to Deepy with each plan
  const legend = h('input', {type: 'checkbox', checked: true});
  const check = h('input', {type: 'checkbox', checked: true});
  const zoom = h('input', {type: 'checkbox', checked: true});  // v127: the furniture read on enlarged parts of the plan
  const lines = h('input', {type: 'checkbox', checked: true});  // v131: the plan's faint grey lines made black for Deepy
  const cubicasa = h('input', {type: 'checkbox', checked: true});  // v140: CubiCasa5K for the walls, doors and windows
  const furniture = h('input', {type: 'checkbox', checked: true});  // v141: a detector for the furniture
  // v146 (the user's idea): first the walls, rooms, doors and windows, checked; then the furniture, in a second pass
  let firstRooms = true;
  try { firstRooms = localStorage.getItem('previs3d:plan-phase') !== 'all'; } catch { /* the default */ }
  const phaseChoice = h('select', {onchange: (event) => { firstRooms = event.target.value === 'rooms'; try { localStorage.setItem('previs3d:plan-phase', firstRooms ? 'rooms' : 'all'); } catch { /* this time only */ } }},
    h('option', {value: 'rooms', selected: firstRooms}, t('In two passes: first walls and rooms, then the furniture (recommended)')),
    h('option', {value: 'all', selected: !firstRooms}, t('All at once')));
  const real = photoCaptionPicker(t('The room as the plan names it, or «garden façade»'));  // v167, v168
  const structure = h('input', {type: 'checkbox', checked: true});  // v142: RT-DETR (Architect-Ant) for the walls, doors and windows  // v121: Deepy looks again at what it read, drawn over the plan
  openDialog(h('h3', {}, t('A house from its plans')),
    h('p', {class: 'note'}, t('Give every floor plan of the home at once, one per storey (basement, ground floor, upstairs…). Deepy reads each one, with its measurements, into its rooms, doors and windows; you put the tables right, seen drawn over each plan; then the whole house is built, each storey on its floor and one above the other. Each room is a room of its own: «Only this room», «Sizes» and a later «A room from photos» with the same name (to add the furniture) work on each.')),
    fieldRow(t('Floor plans'), plans, t('Drawings or pictures of the plans seen from above, best with their measurements. Crop away what is not the house (the garden, the garage). Rooms are rectangles: an L-shaped room comes as two joined by an opening.')),
    list,
    fieldRow(t('Notes'), notes),
    fieldRow(t('Real photos'), h('div', {}, real.picker, real.grid), t('Optional: photos of the real house, from outside and inside, each with what it is. Once the house is built, Deepy checks it against them: how each storey sits on the one below, and the doors and windows.')),
    fieldRow(t('How'), phaseChoice, t('In two passes, you check the walls, rooms, doors and windows first; the furniture is read afterwards, into the rooms you confirmed.')),
    h('label', {class: 'check'}, legend, ' ', t('Give Deepy the legend of plan symbols (doors, windows, stairs…)')),
    h('label', {class: 'check'}, check, ' ', t('Deepy checks its reading drawn over the plan (a second look, twice as long)')),
    h('label', {class: 'check'}, zoom, ' ', t('Deepy looks at the furniture closer, part by part (a large plan: 4 to 9 more looks)')),
    h('label', {class: 'check'}, lines, ' ', t('Make the plan\'s faint grey lines black for Deepy (furniture drawn in light grey)')),
    planModelRow(cubicasa, 'cubicasa', t('CubiCasa finds the walls, doors and windows')),
    planModelRow(structure, 'structure', t('RT-DETR finds the walls, doors and windows')),
    planModelRow(furniture, 'furniture', t('A detector puts the furniture where it is drawn')),
    h('p', {class: 'note'}, t('The legend is a sheet of the usual symbols. The symbols of your own plans can be explained, one line each, in legend/plan_legend.txt in the plugin\'s folder.')),
    saved?.floors?.length ? h('p', {class: 'note'}, h('button', {class: 'plain', type: 'button', onclick: () => { closeDialog(); setTimeout(() => houseReviewDialog(saved.floors, saved.params || {}), 0); }},
      t('Get back the house table ({minutes} min ago)', {minutes: Math.max(0, Math.round((Date.now() - (saved.at || 0)) / 60000))}))) : null,
    h('div', {class: 'buttons'}, h('button', {class: 'plain', onclick: closeDialog}, t('Cancel')),
      // v177 (the user's idea): no reading: the plans as they are, to trace the walls by hand over them
      h('button', {class: 'plain', title: t('No reading: each plan opens empty, and you trace its walls over it with straight lines; the walls get their standard thickness and you see it in 3D.'), onclick: async () => {
        if (!files.length) { toast(t('Choose the floor plans first.'), 'error'); return; }
        try {
          await save();
          const result = await api.houseTrace(state.scene.id, {plans: [...files], levels: JSON.stringify(choices.map((value) => (value === '' ? null : Number(value))))});
          state.houseParams = {notes: '', phase: 'rooms'};
          closeDialog();
          setTimeout(() => houseReviewDialog(result.floors, {phase: 'rooms', trace: true}), 0);
        } catch (error) { fail(error); }
      }}, t('Trace it myself')),
      h('button', {class: 'primary', onclick: async () => {
      if (!files.length) { toast(t('Choose the floor plans first.'), 'error'); return; }
      if (!state.status?.deepy?.available) { toast(state.status?.deepy?.reason || t('Deepy is not available.'), 'error'); return; }
      try {
        await save();
        state.houseParams = {notes: notes.value, phase: firstRooms ? 'rooms' : 'all', legend: legend.checked, lines: lines.checked, furniture: furniture.checked};
        state.pendingCheck = real.photos.length ? [...real.photos] : null;  // v167: checked once the house is built
        const job = await api.houseFromPlan(state.scene.id, {phase: firstRooms ? 'rooms' : '', plans: [...files], levels: JSON.stringify(choices.map((value) => (value === '' ? null : Number(value)))),
          notes: notes.value, language: LANGUAGE, look_only: '1', legend: legend.checked ? '1' : '0', check: check.checked ? '1' : '0', zoom: zoom.checked ? '1' : '0', lines: lines.checked ? '1' : '0', cubicasa: cubicasa.checked ? '1' : '0', furniture: furniture.checked ? '1' : '0', structure: structure.checked ? '1' : '0'});
        closeDialog();
        state.jobs.push(job);
        showBusy(job);
        pollJobs();
      } catch (error) { fail(error); }
    }}, t('Read the plans'))));
}

// v133: a home designed by Deepy from the user's words: its plans drawn, then the same review as a house read from plans
function houseDesignDialog() {
  const brief = h('textarea', {rows: 5, class: 'field', style: 'min-height:110px',
    placeholder: t('A modern house with 3 bedrooms, 2 bathrooms, a terrace, the dining room with the kitchen and a garage')});
  // v174: a house like the one in a photo (its façade): Deepy builds one like it, storeys, glass and terrace as the photo shows them
  const pictures = [];
  const strip = h('div', {class: 'house-photos'});
  const show = () => strip.replaceChildren(...pictures.map((entry, index) => h('div', {class: 'house-photo'}, h('img', {src: entry.url, alt: entry.file.name}),
    h('button', {class: 'plain small danger', type: 'button', onclick: () => { URL.revokeObjectURL(entry.url); pictures.splice(index, 1); show(); }}, '✕'))));
  const picker = h('input', {type: 'file', accept: 'image/*', multiple: true, onchange: (event) => {
    for (const file of event.target.files) if (pictures.length < 4) pictures.push({file, url: URL.createObjectURL(file)});
    event.target.value = '';
    show();
  }});
  const dress = h('input', {type: 'checkbox', checked: true});
  const dialog = openDialog(h('h3', {}, t('A house from a description')),
    h('p', {class: 'note'}, t('Deepy designs the home: its rooms, doors, windows and furniture, and draws its plans. You see them in the house review, where you can move anything, before it is built.')),
    fieldRow(t('The home'), brief),
    fieldRow(t('Like this house'), h('div', {}, picker, strip, h('label', {class: 'check'}, dress, ' ', t('Once built, its façade in the materials of the first photo'))),
      t('Optional: photos of a house from outside. Deepy makes one like it: its storeys and how they sit on each other, its big glass and windows, its terrace and pool; the rooms inside are laid out by Deepy.')),
    h('div', {class: 'buttons'}, h('button', {class: 'plain', onclick: closeDialog}, t('Cancel')), h('button', {class: 'primary', onclick: async () => {
      if (!brief.value.trim() && !pictures.length) { toast(t('Write the home you want, or add a photo of a house like it.'), 'error'); return; }
      if (!state.status?.deepy?.available) { toast(state.status?.deepy?.reason || t('Deepy is not available.'), 'error'); return; }
      try {
        await save();
        state.houseParams = {notes: ''};
        state.dressFacade = pictures.length && dress.checked;  // v174: the façade from the first photo, once the house is built
        const job = await api.houseDesign(state.scene.id, {brief: brief.value, language: LANGUAGE, pictures: pictures.map((entry) => entry.file)});
        pictures.forEach((entry) => URL.revokeObjectURL(entry.url));
        closeDialog();
        state.jobs.push(job);
        showBusy(job);
        pollJobs();
      } catch (error) { fail(error); }
    }}, t('Design it'))));
  dialog.classList.add('wide');
  dialog.addEventListener('close', () => dialog.classList.remove('wide'), {once: true});
}

// v150 (the user's request): the floor plan of a real home from photos of it (20 or more): Deepy looks at each photo alone, then
// draws one plan that agrees with all of them; the house review follows, as for a designed home
// v163: change the built house with words and pictures (the user: «on the terrace there is a glass wall with a sliding door: change
// the wall as you see it in this picture»). Deepy sees the references, the view of the set and the storey's walls, and proposes the
// doors, windows and openings to add, change or take away; the list is checked before the rooms are made again.
// v164: the house's outside in its real materials, from a photo of it: Deepy marks a patch of each storey's material, the user checks
// or moves the patches, and a thin skin with that texture goes on the outside of every outside wall (the rooms stay clean inside).
function facadeDialog() {
  let file = null;
  const preview = h('img', {style: 'max-width:100%;max-height:300px;border-radius:6px;display:none'});
  const picker = h('input', {type: 'file', accept: 'image/*', onchange: (event) => {
    file = event.target.files[0] || null;
    if (file) { preview.src = URL.createObjectURL(file); preview.style.display = 'block'; }
  }});
  const notes = h('input', {type: 'text', class: 'field', placeholder: t('e.g. ground floor grey render, upper floor oak slats')});
  const start = async (useDeepy) => {
    if (!file) { toast(t('Add a photo of the house from outside.'), 'error'); return; }
    if (useDeepy && !state.status?.deepy?.available) { toast(state.status?.deepy?.reason || t('Deepy is not available.'), 'error'); return; }
    try {
      await save();
      const job = await api.facadeRead(state.scene.id, {photo: file, use_deepy: useDeepy, notes: notes.value, language: LANGUAGE});
      closeDialog();
      state.jobs.push(job);
      showBusy(job);
      pollJobs();
    } catch (error) { fail(error); }
  };
  openDialog(h('h3', {}, t('Façade')),
    h('p', {class: 'note'}, t('A photo of the house from outside (a real one, or the look you want). Deepy says what the outside walls of each storey are made of and marks a patch of each material on the photo; you check them, and the material goes on the outside of the walls, repeated, so that the house looks real. Inside, the walls stay as they are.')),
    picker, preview,
    fieldRow(t('Notes'), notes),
    h('div', {class: 'buttons'}, h('button', {class: 'plain', onclick: closeDialog}, t('Cancel')),
      h('button', {class: 'plain', onclick: () => start(false)}, t('I will mark it myself')),
      h('button', {class: 'primary', onclick: () => start(true)}, t('Deepy reads the materials'))));
}

function facadeReviewDialog(result) {
  const materials = (result.materials || []).map((entry) => ({...entry, keep: entry.keep !== false}));
  let selected = 0;
  const image = new Image();
  image.src = api.fileUrl(state.scene.id, result.picture);
  const canvas = h('canvas', {style: 'width:100%;border-radius:6px;cursor:crosshair;background:#111'});
  const colours = ['#f5c328', '#4fc3f7', '#ef5350', '#66bb6a', '#ab47bc'];
  const draw = () => {
    if (!image.naturalWidth) return;
    canvas.width = image.naturalWidth; canvas.height = image.naturalHeight;
    const c = canvas.getContext('2d');
    c.drawImage(image, 0, 0);
    materials.forEach((entry, index) => {
      const [a, b, cc, d] = entry.box;
      c.strokeStyle = colours[index % colours.length];
      c.lineWidth = Math.max(2, image.naturalWidth / (index === selected ? 220 : 400));
      c.setLineDash(entry.keep ? [] : [10, 8]);
      c.strokeRect(a * canvas.width, b * canvas.height, (cc - a) * canvas.width, (d - b) * canvas.height);
    });
    rows.forEach((row, index) => { row.style.outline = index === selected ? `2px solid ${colours[index % colours.length]}` : 'none'; });
  };
  image.addEventListener('load', draw);
  let from = null;
  const at = (event) => {
    const box = canvas.getBoundingClientRect();
    return [Math.min(1, Math.max(0, (event.clientX - box.left) / box.width)), Math.min(1, Math.max(0, (event.clientY - box.top) / box.height))];
  };
  canvas.addEventListener('pointerdown', (event) => { if (!materials.length) return; from = at(event); canvas.setPointerCapture(event.pointerId); });
  canvas.addEventListener('pointermove', (event) => {
    if (!from) return;
    const to = at(event);
    materials[selected].box = [Math.min(from[0], to[0]), Math.min(from[1], to[1]), Math.max(from[0], to[0]), Math.max(from[1], to[1])];
    draw();
  });
  canvas.addEventListener('pointerup', () => { from = null; });
  const storeyOptions = [['all', t('The whole house')], ['ground', t('Ground floor')], ['upper', t('The floors above')]];
  const list = h('div');
  let rows = [];
  const render = () => {
    rows = materials.map((entry, index) => {
      const keep = h('input', {type: 'checkbox', checked: entry.keep, onchange: (event) => { entry.keep = event.target.checked; draw(); }});
      const storey = h('select', {onchange: (event) => { entry.storey = event.target.value; }},
        storeyOptions.map(([value, label]) => h('option', {value, selected: entry.storey === value}, label)));
      const name = h('input', {type: 'text', class: 'field', value: entry.material || '', placeholder: t('Material'), oninput: (event) => { entry.material = event.target.value; }});
      const tile = h('input', {type: 'number', min: 0.1, max: 6, step: 0.1, value: entry.tile || 1, style: 'width:70px',
        title: t('How many metres of wall the marked patch covers across'), oninput: (event) => { entry.tile = Number(event.target.value) || 1; }});
      const flat = h('input', {type: 'checkbox', checked: Boolean(entry.colour_only), onchange: (event) => { entry.colour_only = event.target.checked; }});
      const row = h('div', {style: 'display:flex;gap:8px;align-items:center;flex-wrap:wrap;padding:6px;border-radius:6px;margin:4px 0;cursor:pointer',
        onclick: (event) => { if (event.target.tagName !== 'INPUT' && event.target.tagName !== 'SELECT') { selected = index; draw(); } }},
        keep, h('span', {style: `width:12px;height:12px;border-radius:3px;background:${colours[index % colours.length]}`}), storey, name,
        h('label', {class: 'small'}, t('patch'), ' ', tile, ' m'),
        h('label', {class: 'check small'}, flat, ' ', t('only its colour')),
        h('button', {class: 'plain small', type: 'button', onclick: () => { selected = index; draw(); }}, t('Mark it again')));
      return row;
    });
    list.replaceChildren(...rows);
    draw();
  };
  const dialog = openDialog(h('h3', {}, t('Façade')),
    h('p', {class: 'note'}, t('Each material is the patch marked on the photo, repeated over the outside of its walls. Choose a material (its row) and drag on the photo to mark its patch again: a flat piece of that material alone, with no window, plant or shadow edge.')),
    canvas, list,
    h('div', {class: 'actions'}, h('button', {class: 'plain small', type: 'button', onclick: () => {
      materials.push({storey: 'all', material: '', box: [0.4, 0.4, 0.6, 0.6], tile: 1, keep: true});
      selected = materials.length - 1;
      render();
    }}, t('+ Material'))),
    h('div', {class: 'buttons'}, h('button', {class: 'plain', onclick: closeDialog}, t('Cancel')),
      h('button', {class: 'primary', onclick: async () => {
        try {
          await save();
          const done = await api.facadeApply(state.scene.id, result.picture, materials);
          closeDialog();
          const fresh = await api.scene(state.scene.id);
          adoptServerScene(fresh.scene);
          renderAll();
          if (!stage.photoColors) toast(t('Turn on «Colours from the photos» to see the materials in the set.'));
          toast(t('The façade is on: {count} walls.', {count: done.skins}));
        } catch (error) { fail(error); }
      }}, t('Put it on the house'))));
  dialog.classList.add('wide');
  dialog.addEventListener('close', () => dialog.classList.remove('wide'), {once: true});
  render();
}

async function wordsEditDialog() {
  // v165: the wall selected is «this wall»: Deepy changes that one
  let target = null;
  const chosen = state.selection?.kind !== 'camera' ? findSelection() : null;
  if (chosen) {
    try { target = (await api.wallOf(state.scene.id, chosen.id)).wall; } catch { target = null; }
  }
  const onTarget = h('input', {type: 'checkbox', checked: true});
  const pictures = [];
  const strip = h('div', {class: 'house-photos'});
  const show = () => strip.replaceChildren(...pictures.map((entry, index) => h('div', {class: 'house-photo'},
    h('img', {src: entry.url, alt: entry.file.name}),
    h('button', {class: 'plain small danger', type: 'button', onclick: () => { URL.revokeObjectURL(entry.url); pictures.splice(index, 1); show(); }}, '✕'))));
  const picker = h('input', {type: 'file', accept: 'image/*', multiple: true, onchange: (event) => {
    for (const file of event.target.files) if (pictures.length < 5) pictures.push({file, url: URL.createObjectURL(file)});
    event.target.value = '';
    show();
  }});
  const request = h('textarea', {rows: 3, class: 'field', placeholder: target ? t('e.g. This wall has a very large window, as in the picture') : t('e.g. The wall from the living room to the terrace is all glass, with a wide sliding door, as in the picture')});
  const withView = h('input', {type: 'checkbox', checked: true});
  const level = target ? target.level : currentLevel();
  const wallWords = {back: t('back wall'), front: t('front wall'), left: t('left wall'), right: t('right wall')};
  const beyondWords = (text) => (text || '').replace(/^outside$/, t('outside')).replace(/ \(outdoors\)/g, '');
  const dialog = openDialog(h('h3', {}, t('Change with words')),
    target ? h('label', {class: 'check', style: 'margin-bottom:8px'}, onTarget, ' ',
      t('This wall: the {wall} of {room} (beyond it: {beyond}, {length} long)', {wall: wallWords[target.wall] || target.wall, room: target.room,
        beyond: beyondWords(target.beyond), length: `${Number(target.length).toFixed(2).replace('.', ',')} m`})) : null,
    h('p', {class: 'note'}, t('Say what to change in the house, and add pictures of how it should be if you have them. Deepy finds the walls (by what is beyond them and in the pictures) and proposes the doors, windows and openings to add, change or take away on this storey. You check the list before anything changes.')),
    fieldRow(t('What to change'), request),
    h('div', {class: 'actions', style: 'align-items:center'}, picker, h('span', {class: 'note'}, t('Pictures of how it should be (optional, up to 5)'))),
    strip,
    h('label', {class: 'check'}, withView, ' ', t('Show Deepy the view of the set as it is now')),
    h('div', {class: 'buttons'}, h('button', {class: 'plain', onclick: () => { pictures.forEach((entry) => URL.revokeObjectURL(entry.url)); closeDialog(); }}, t('Cancel')),
      h('button', {class: 'primary', onclick: async () => {
        if (!request.value.trim()) { toast(t('Write what to change.'), 'error'); return; }
        if (!state.status?.deepy?.available) { toast(state.status?.deepy?.reason || t('Deepy is not available.'), 'error'); return; }
        try {
          await save();
          const files = pictures.map((entry) => entry.file);
          if (withView.checked) {
            const view = await new Promise((resolve) => {
              try { stage.render(); stage.renderer.domElement.toBlob((blob) => resolve(blob), 'image/jpeg', 0.88); } catch { resolve(null); }
            });
            if (view) files.push(new File([view], 'view.jpg', {type: 'image/jpeg'}));
          }
          const job = await api.wordsEdit(state.scene.id, {request: request.value.trim(), level, language: LANGUAGE, pictures: files,
            object_id: target && onTarget.checked ? chosen.id : ''});
          pictures.forEach((entry) => URL.revokeObjectURL(entry.url));
          closeDialog();
          state.jobs.push(job);
          showBusy(job);
          pollJobs();
        } catch (error) { fail(error); }
      }}, t('Ask Deepy'))));
  dialog.classList.add('wide');
  dialog.addEventListener('close', () => dialog.classList.remove('wide'), {once: true});
}

// v167: photos of the real house, each with what it is (the garden façade, the living room...), for checking a house built from plans
function photoCaptionPicker(placeholder) {
  const photos = [];  // {file, caption, url}
  const grid = h('div', {class: 'house-photos'});
  const show = () => grid.replaceChildren(...photos.map((entry, index) => h('div', {class: 'house-photo'},
    h('img', {src: entry.url, alt: entry.file.name, title: entry.file.name}),
    h('input', {type: 'text', class: 'field', value: entry.caption, placeholder, oninput: (event) => { entry.caption = event.target.value; }}),
    h('button', {class: 'plain small danger', type: 'button', title: t('Leave this photo out'), onclick: () => {
      URL.revokeObjectURL(entry.url); photos.splice(index, 1); show(); }}, '✕'))));
  const picker = h('input', {type: 'file', accept: 'image/*', multiple: true, onchange: (event) => {
    for (const file of event.target.files) if (photos.length < 30) photos.push({file, caption: '', url: URL.createObjectURL(file)});
    event.target.value = '';
    show();
  }});
  return {photos, picker, grid, release: () => photos.forEach((entry) => URL.revokeObjectURL(entry.url))};
}

async function startPhotoCheck(photos) {
  const job = await api.photoCheck(state.scene.id, {photos: photos.map((entry) => entry.file),
    captions: JSON.stringify(photos.map((entry) => entry.caption.trim())), language: LANGUAGE});
  state.jobs.push(job);
  showBusy(job);
  pollJobs();
}

function photoCheckDialog() {
  const chosen = photoCaptionPicker(t('What it is: the garden façade, the living room…'));
  const dialog = openDialog(h('h3', {}, t('Check the house with photos')),
    h('p', {class: 'note'}, t('Photos of the real house, from outside and inside; under each one, say what it is («the façade to the garden», «the kitchen from the door»). Deepy compares each one with the house as it is built and with its plans: from outside, how each storey sits on the one below (set back, flush, sticking out) and the windows of each façade; from inside, the doors, windows and glass of each room. You check the list before anything changes.')),
    chosen.picker, chosen.grid,
    h('div', {class: 'buttons'}, h('button', {class: 'plain', onclick: () => { chosen.release(); closeDialog(); }}, t('Cancel')),
      h('button', {class: 'primary', onclick: async () => {
        if (!chosen.photos.length) { toast(t('Add a photo of the house.'), 'error'); return; }
        if (!state.status?.deepy?.available) { toast(state.status?.deepy?.reason || t('Deepy is not available.'), 'error'); return; }
        try {
          await save();
          await startPhotoCheck(chosen.photos);
          chosen.release();
          closeDialog();
        } catch (error) { fail(error); }
      }}, t('Check'))));
  dialog.classList.add('wide');
  dialog.addEventListener('close', () => dialog.classList.remove('wide'), {once: true});
}

function openingText(opening) {
  const wallName = {back: t('back wall'), front: t('front wall'), left: t('left wall'), right: t('right wall')}[opening.wall] || '';
  const kind = opening.kind === 'window' ? (Number(opening.sill) === 0 ? t('glass to the floor') : t('window')) : opening.kind === 'passage' ? t('opening') : t('door');
  const style = {sliding: t('sliding'), folding: t('folding'), double: t('double'), garage: t('garage')}[opening.style] || '';
  const metres = (value) => `${Number(value).toFixed(2).replace('.', ',')} m`;
  return [style ? `${kind} ${style}` : kind, wallName, opening.width != null ? t('{w} wide', {w: metres(opening.width)}) : '',
    opening.start != null ? t('at {s} from the left', {s: metres(opening.start)}) : '', opening.top != null ? t('{h} high', {h: metres(opening.top)}) : ''].filter(Boolean).join(', ');
}

function photoCheckReviewDialog(result) {
  const shifts = (result.shifts || []).map((shift) => ({...shift, keep: shift.keep !== false}));
  const edits = (result.edits || []).map((edit) => ({...edit, keep: edit.keep !== false}));
  const photos = result.photos || [];
  const photoName = (index) => photos[index]?.caption || t('photo {n}', {n: index + 1});
  const side = (name) => ({back: t('At the back (top of the plan)'), front: t('At the front (bottom of the plan)'), left: t('On the left'), right: t('On the right')}[name] || name);
  const edge = (relation) => relation.edge === 'flush' ? t('flush with the storey below') : relation.edge === 'set back'
    ? t('set back {m} from the storey below', {m: `${Number(relation.metres).toFixed(2).replace('.', ',')} m`})
    : t('sticking out {m} past the storey below', {m: `${Number(relation.metres).toFixed(2).replace('.', ',')} m`});
  const storeyName = (level) => ({0: t('Ground floor'), 1: t('Floor 1'), 2: t('Floor 2'), '-1': t('Basement')}[level] ?? t('Storey {n}', {n: level}));
  const metres = (value) => `${Math.abs(Number(value)).toFixed(2).replace('.', ',')} m`;
  const shiftRows = shifts.map((shift) => {
    const moves = [shift.dx ? t('{m} to the {way}', {m: metres(shift.dx), way: shift.dx > 0 ? t('right') : t('left')}) : '',
      shift.dz ? t('{m} to the {way}', {m: metres(shift.dz), way: shift.dz > 0 ? t('front') : t('back')}) : ''].filter(Boolean).join(t(' and '));
    return h('label', {class: 'check', style: 'display:flex;gap:8px;align-items:flex-start;margin:6px 0'},
      h('input', {type: 'checkbox', checked: shift.keep, onchange: (event) => { shift.keep = event.target.checked; }}),
      h('span', {}, h('strong', {}, storeyName(shift.level)), ' · ', t('moves {moves}', {moves}),
        shift.big ? h('div', {class: 'small', style: 'color:#f5c328'}, t('A large move, read from a photo: tick it only if the photo really shows it.')) : null,
        h('div', {class: 'muted small'}, (shift.why || []).map((relation) => t('{side}: {edge} («{photo}»)', {side: side(relation.on), edge: edge(relation), photo: photoName(relation.photo)})).join(' · '))));
  });
  const editRows = edits.map((edit) => {
    const what = edit.action === 'add' ? t('Add: {what}', {what: openingText(edit.opening)})
      : edit.action === 'remove' ? t('Take away: {what}', {what: openingText(edit.was || {})})
      : t('Change {was} → {what}', {was: openingText(edit.was || {}), what: openingText({...(edit.was || {}), ...edit.opening})});
    return h('label', {class: 'check', style: 'display:flex;gap:8px;align-items:flex-start;margin:6px 0'},
      h('input', {type: 'checkbox', checked: edit.keep, onchange: (event) => { edit.keep = event.target.checked; }}),
      h('span', {}, h('strong', {}, edit.room), ' · ', what, h('span', {class: 'muted small'}, ` («${photoName(edit.photo)}»)`)));
  });
  const furnish = (result.furnish || []).filter((group) => group.pictures?.length);
  const thenFurnish = h('input', {type: 'checkbox', checked: furnish.length > 0});
  const dialog = openDialog(h('h3', {}, t('Check the house with photos')),
    shiftRows.length ? h('div', {}, h('h4', {}, t('How the storeys sit')), ...shiftRows) : null,
    editRows.length ? h('div', {}, h('h4', {}, t('Doors, windows and openings')), ...editRows) : null,
    !shiftRows.length && !editRows.length ? h('p', {}, t('Deepy found nothing in the photos that differs from the house as it is built.')) : null,
    (result.notes || []).length ? h('div', {}, h('h4', {}, t('What Deepy saw')), ...(result.notes || []).map((note) => h('p', {class: 'note'}, h('strong', {}, `«${photoName(note.photo)}» `), note.text))) : null,
    furnish.length ? h('div', {}, h('h4', {}, t('Then the furniture')),
      h('label', {class: 'check'}, thenFurnish, ' ', t('Then furnish these rooms from the same photos: {rooms}', {rooms: furnish.map((group) => `${[group.room, ...(group.with || [])].join(' + ')} (${group.pictures.length})`).join(', ')})),
      h('p', {class: 'note'}, t('The pieces read from the plan take the kind and the look the photos show, and what the plan lacks (a plant, a bicycle) is proposed. You check room by room.'))) : null,
    h('p', {class: 'note'}, t('The storeys are moved first; then the rooms with a change are made again (what you placed in them stays). Deepy\'s replies are in the set\'s deepy folder (check_reply_N.txt).')),
    h('div', {class: 'buttons'}, h('button', {class: 'plain', onclick: closeDialog}, t('Cancel')),
      shiftRows.length || editRows.length || furnish.length ? h('button', {class: 'primary', onclick: async () => {
        try {
          await save();
          const done = await api.photoCheckApply(state.scene.id, shifts.filter((shift) => shift.keep), edits.filter((edit) => edit.keep),
            thenFurnish.checked ? furnish : []);
          closeDialog();
          const fresh = await api.scene(state.scene.id);
          adoptServerScene(fresh.scene);
          renderAll();
          for (const job of done.jobs || []) state.jobs.push(job);
          if (done.jobs?.length) { showBusy(done.jobs[0]); pollJobs(); }
          toast(t('Put right: {count} storeys moved, rooms made again: {rooms}', {count: done.moved || 0, rooms: (done.rooms || []).join(', ') || '—'}));
        } catch (error) { fail(error); }
      }}, t('Make the ticked changes')) : null));
  dialog.classList.add('wide');
  dialog.addEventListener('close', () => dialog.classList.remove('wide'), {once: true});
}

function wordsReviewDialog(result) {
  const edits = (result.edits || []).map((edit) => ({...edit, keep: edit.keep !== false}));
  const wallName = (wall) => ({back: t('back wall'), front: t('front wall'), left: t('left wall'), right: t('right wall')}[wall] || wall);
  const kindName = (opening) => {
    const kind = opening.kind === 'window' ? (Number(opening.sill) === 0 ? t('glass to the floor') : t('window')) : opening.kind === 'passage' ? t('opening') : t('door');
    const style = {sliding: t('sliding'), folding: t('folding'), double: t('double'), garage: t('garage')}[opening.style] || '';
    return style ? `${kind} ${style}` : kind;
  };
  const metres = (value) => `${Number(value).toFixed(2).replace('.', ',')} m`;
  const describe = (opening) => [kindName(opening), opening.wall ? wallName(opening.wall) : '', opening.width != null ? t('{w} wide', {w: metres(opening.width)}) : '',
    opening.start != null ? t('at {s} from the left', {s: metres(opening.start)}) : '', opening.top != null ? t('{h} high', {h: metres(opening.top)}) : ''].filter(Boolean).join(', ');
  const rows = edits.map((edit) => {
    const keep = h('input', {type: 'checkbox', checked: edit.keep, onchange: (event) => { edit.keep = event.target.checked; }});
    const what = edit.action === 'add' ? t('Add: {what}', {what: describe(edit.opening)})
      : edit.action === 'remove' ? t('Take away: {what}', {what: describe(edit.was || {})})
      : t('Change {was} → {what}', {was: describe(edit.was || {}), what: describe(edit.opening)});
    return h('label', {class: 'check', style: 'display:flex;gap:8px;align-items:flex-start;margin:6px 0'}, keep, h('span', {}, h('strong', {}, edit.room), ' · ', what));
  });
  openDialog(h('h3', {}, t('Change with words')),
    h('p', {class: 'note'}, `«${result.request || ''}»`),
    result.note ? h('p', {}, result.note) : null,
    result.cannot ? h('p', {class: 'note', style: 'color:#f5c328'}, t('What Deepy cannot do: {why}', {why: result.cannot})) : null,
    edits.length ? h('div', {}, ...rows) : h('p', {}, t('Deepy found nothing to change. Try saying which wall (by the room on each side) or add a picture.')),
    h('p', {class: 'note'}, t('The rooms with a ticked change are made again with it; what you placed in them stays where it is.')),
    h('div', {class: 'buttons'}, h('button', {class: 'plain', onclick: closeDialog}, t('Cancel')),
      edits.length ? h('button', {class: 'primary', onclick: async () => {
        try {
          await save();
          const done = await api.wordsApply(state.scene.id, edits.filter((edit) => edit.keep));
          closeDialog();
          for (const job of done.jobs || []) state.jobs.push(job);
          if (done.jobs?.length) { showBusy(done.jobs[0]); pollJobs(); }
          toast(t('Making again: {rooms}', {rooms: (done.rooms || []).join(', ')}));
        } catch (error) { fail(error); }
      }}, t('Make the ticked changes')) : null));
}

function housePhotosDialog() {
  const photos = [];  // {file, caption, url}
  const grid = h('div', {class: 'house-photos'});
  const count = h('span', {class: 'note'});
  const show = () => {
    grid.replaceChildren(...photos.map((entry, index) => h('div', {class: 'house-photo'},
      h('img', {src: entry.url, alt: entry.file.name, title: entry.file.name}),
      h('input', {type: 'text', class: 'field', value: entry.caption, placeholder: t('Which room (optional)'),
        oninput: (event) => { entry.caption = event.target.value; }}),
      h('button', {class: 'plain small danger', type: 'button', title: t('Leave this photo out'), onclick: () => {
        URL.revokeObjectURL(entry.url); photos.splice(index, 1); show(); }}, '✕'))));
    count.textContent = photos.length ? t('{count} photos', {count: photos.length}) : '';
  };
  const picker = h('input', {type: 'file', accept: 'image/*', multiple: true, onchange: (event) => {
    for (const file of event.target.files) photos.push({file, caption: '', url: URL.createObjectURL(file)});
    event.target.value = '';
    show();
  }});
  const notes = h('textarea', {rows: 3, class: 'field', placeholder: t('What you know: storeys, total area, real sizes of some rooms, which rooms are open to each other…')});
  const dialog = openDialog(h('h3', {}, t('A house plan from photos')),
    h('p', {class: 'note'}, t('Photos of a real home, inside and out (20 or more is fine). Deepy looks at each one alone and says what it shows: the room, its size, what is on each wall, the doors and windows and where they lead, the furniture. Then it draws one plan that agrees with all of them, and the house review opens with it. The sizes are judged from things of known size (doors, beds, counters): put the real ones you know in the notes.')),
    h('div', {class: 'actions', style: 'align-items:center'}, picker, count),
    h('p', {class: 'note'}, t('Under each photo you can say which room it is (or leave it to Deepy).')),
    grid,
    fieldRow(t('Notes'), notes),
    h('div', {class: 'buttons'}, h('button', {class: 'plain', onclick: () => { photos.forEach((entry) => URL.revokeObjectURL(entry.url)); closeDialog(); }}, t('Cancel')),
      h('button', {class: 'primary', onclick: async () => {
        if (!photos.length) { toast(t('Add the photos of the home.'), 'error'); return; }
        if (!state.status?.deepy?.available) { toast(state.status?.deepy?.reason || t('Deepy is not available.'), 'error'); return; }
        try {
          await save();
          state.houseParams = {notes: notes.value};
          const job = await api.houseFromPhotos(state.scene.id, {photos: photos.map((entry) => entry.file),
            captions: JSON.stringify(photos.map((entry) => entry.caption.trim())), notes: notes.value, language: LANGUAGE});
          photos.forEach((entry) => URL.revokeObjectURL(entry.url));
          closeDialog();
          state.jobs.push(job);
          showBusy(job);
          pollJobs();
        } catch (error) { fail(error); }
      }}, t('Draw the plan'))));
  dialog.classList.add('wide');
  dialog.addEventListener('close', () => dialog.classList.remove('wide'), {once: true});
}

// 3.66 m -> 12'-0": a plan in feet and inches writes its sizes so (v112)
const feet = (metres) => {
  const inches = Math.round((+metres || 0) / 0.0254);
  return `${Math.floor(inches / 12)}'-${inches % 12}"`;
};

function houseReviewDialog(floorsIn, params = {}) {
  const floors = JSON.parse(JSON.stringify(floorsIn || []));
  floors.forEach((floor) => { floor.house = floor.house || {height: 2.6, rooms: [], openings: []}; floor.house.rooms ||= []; floor.house.openings ||= []; floor.house.items ||= []; });
  if (!floors.length) return;
  let current = 0;
  let built = false;
  const keep = () => {
    try {
      if (built) localStorage.removeItem(houseReviewKey());
      else localStorage.setItem(houseReviewKey(), JSON.stringify({floors, params: {...params, notes: notesBox.value}, at: Date.now()}));
    } catch { /* not kept */ }
  };
  const storeyName = (level) => ({'-1': t('Basement'), 0: t('Ground floor'), 1: t('Floor 1'), 2: t('Floor 2')}[level] ?? t('Storey {n}', {n: level}));
  const canvas = h('canvas', {width: 640, height: 480, style: 'width:100%;background:#1d1c1a;border-radius:6px'});
  const overlay = h('canvas', {width: 640, height: 480, style: 'width:100%;border-radius:6px;background:#fff'});
  // v178 (the user: «the plan is very, very small, nothing can be made precise»): the plan zoomed with the wheel (round the pointer),
  // moved by dragging with the middle button or with Space held, and made as wide as the window
  let planZoom = 1, planBig = Boolean(params.trace), panning = null, spaceHeld = false;  // tracing: the large plan from the start
  const planView = h('div', {class: 'plan-view'}, overlay);
  const zoomTo = (zoom, cx, cy) => {
    const box = planView.getBoundingClientRect();
    const fx = cx ?? box.left + box.width / 2, fy = cy ?? box.top + box.height / 2;
    const rect = overlay.getBoundingClientRect();
    const u = (fx - rect.left) / Math.max(1, rect.width), v = (fy - rect.top) / Math.max(1, rect.height);
    planZoom = Math.min(8, Math.max(1, Math.round(zoom * 100) / 100));
    draw();
    const after = overlay.getBoundingClientRect();
    planView.scrollLeft += after.left + u * after.width - fx;
    planView.scrollTop += after.top + v * after.height - fy;
    zoomLabel.textContent = `${Math.round(planZoom * 100)} %`;
  };
  const zoomLabel = h('span', {class: 'small muted', style: 'min-width:3.5em;text-align:center'}, '100 %');
  const planBar = h('div', {class: 'actions', style: 'margin:0 0 4px;align-items:center;gap:4px'},
    h('button', {class: 'plain small', type: 'button', title: t('Zoom out'), onclick: () => zoomTo(planZoom / 1.4)}, '−'), zoomLabel,
    h('button', {class: 'plain small', type: 'button', title: t('Zoom in'), onclick: () => zoomTo(planZoom * 1.4)}, '+'),
    h('button', {class: 'plain small', type: 'button', onclick: () => zoomTo(1)}, t('Whole plan')),
    h('button', {class: planBig ? 'plain small active' : 'plain small', type: 'button', title: t('The plan as wide as the window (the tables go below it)'), onclick: (event) => {
      planBig = !planBig;
      planView.closest('.house-review')?.classList.toggle('plan-big', planBig);
      planView.closest('.dialog, dialog')?.classList.toggle('full', planBig);  // the whole window for the plan
      event.currentTarget.classList.toggle('active', planBig);
      draw();
    }}, t('Large plan')),
    h('span', {class: 'note small'}, t('Wheel: zoom · middle button or Space + drag: move')));
  planView.addEventListener('wheel', (event) => {
    event.preventDefault();
    zoomTo(planZoom * (event.deltaY < 0 ? 1.2 : 1 / 1.2), event.clientX, event.clientY);
  }, {passive: false});
  planView.addEventListener('pointerdown', (event) => {
    if (event.button === 1 || (event.button === 0 && spaceHeld)) {
      event.preventDefault(); event.stopPropagation();
      panning = {x: event.clientX, y: event.clientY, left: planView.scrollLeft, top: planView.scrollTop};
      planView.setPointerCapture(event.pointerId);
    }
  }, true);
  planView.addEventListener('pointermove', (event) => {
    if (!panning) return;
    planView.scrollLeft = panning.left - (event.clientX - panning.x);
    planView.scrollTop = panning.top - (event.clientY - panning.y);
  });
  planView.addEventListener('pointerup', () => { panning = null; });
  const spaceKey = (event) => { if (event.code === 'Space' && !/INPUT|TEXTAREA|SELECT/.test(event.target.tagName)) { spaceHeld = event.type === 'keydown'; if (spaceHeld) event.preventDefault(); planView.style.cursor = spaceHeld ? 'grab' : ''; } };
  document.addEventListener('keydown', spaceKey, true);
  document.addEventListener('keyup', spaceKey, true);
  const images = floors.map((floor) => { if (!floor.plan) return null; const image = new Image(); image.onload = () => draw(); image.src = api.fileUrl(state.scene.id, floor.plan); return image; });
  let selected = null;  // ['room', i] | ['opening', i] | ['item', i]
  let overlayScale = 0;  // canvas pixels per metre on the plan
  // v113: the lines put right by hand on the plan: drag a room's side to move that wall, a room, a door or window, or a piece of furniture
  let drag = null;
  const pointer = (event) => {
    const rect = overlay.getBoundingClientRect();
    return [(event.clientX - rect.left) * overlay.width / rect.width, (event.clientY - rect.top) * overlay.height / rect.height];
  };
  const pick = ([px, pz]) => {
    const k = overlayScale, near = 10;
    const hit = house().openings.findIndex((o) => Math.hypot(o.x * k - px, o.z * k - pz) < 12);
    if (hit >= 0) return {kind: 'opening', index: hit};
    const inside = (r) => px >= r.x * k && px <= (r.x + r.width) * k && pz >= r.z * k && pz <= (r.z + r.depth) * k;
    // v114: furniture in its own frame (turned by its spin): its handle turns it, its sides resize it, its middle moves it
    const local = (item) => {
      const cx = (item.x + item.width / 2) * k, cz = (item.z + item.depth / 2) * k, a = (item.spin || 0) * Math.PI / 180;
      const dx = px - cx, dz = pz - cz;
      return [dx * Math.cos(a) - dz * Math.sin(a), dx * Math.sin(a) + dz * Math.cos(a)];
    };
    if (selected?.[0] === 'item' && house().items[selected[1]]) {
      const item = house().items[selected[1]];
      const [lx, lz] = local(item), w = item.width * k, d = item.depth * k;
      const [fx, fz] = {up: [0, -1], down: [0, 1], left: [-1, 0], right: [1, 0]}[item.faces] || [0, 1];
      const reach = (fx ? w : d) / 2 + 16;
      if (Math.hypot(lx - fx * reach, lz - fz * reach) < 10) return {kind: 'item', index: selected[1], side: 'turn'};
    }
    const order = house().items.map((item, index) => index);
    if (selected?.[0] === 'item') order.sort((a, b) => (b === selected[1]) - (a === selected[1]));
    for (const index of order) {
      const item = house().items[index];
      const [lx, lz] = local(item), w = item.width * k / 2, d = item.depth * k / 2;
      if (Math.abs(lx) > w + 7 || Math.abs(lz) > d + 7) continue;
      if (Math.abs(lx + w) < 7) return {kind: 'item', index, side: 'left'};
      if (Math.abs(lx - w) < 7) return {kind: 'item', index, side: 'right'};
      if (Math.abs(lz + d) < 7) return {kind: 'item', index, side: 'top'};
      if (Math.abs(lz - d) < 7) return {kind: 'item', index, side: 'bottom'};
      return {kind: 'item', index, side: 'move'};
    }
    const rooms = house().rooms.map((r, index) => ({r, index}));
    if (selected?.[0] === 'room') rooms.sort((a, b) => (b.index === selected[1]) - (a.index === selected[1]));  // the chosen one first
    for (const {r, index} of rooms) {
      const within = (a, lo, hi) => a >= lo - near && a <= hi + near;
      if (within(pz, r.z * k, (r.z + r.depth) * k)) {
        if (Math.abs(px - r.x * k) < near) return {kind: 'room', index, side: 'left'};
        if (Math.abs(px - (r.x + r.width) * k) < near) return {kind: 'room', index, side: 'right'};
      }
      if (within(px, r.x * k, (r.x + r.width) * k)) {
        if (Math.abs(pz - r.z * k) < near) return {kind: 'room', index, side: 'top'};
        if (Math.abs(pz - (r.z + r.depth) * k) < near) return {kind: 'room', index, side: 'bottom'};
      }
    }
    const room = rooms.filter(({r}) => inside(r)).sort((a, b) => a.r.width * a.r.depth - b.r.width * b.r.depth)[0];
    return room ? {kind: 'room', index: room.index, side: 'move'} : null;
  };
  // v130: tools on the plan, as in a paint program: move (as before), the magic wand (click inside a piece's drawing: its outline
  // becomes the piece; Shift+click adds the next part to it), a box drawn by dragging, and the front (click the piece's front edge)
  let tool = 'edit';
  const wandCache = new Map();
  const wandPixels = (image) => {  // the plan's paper (1) and ink (0), at up to 2400 pixels
    if (wandCache.has(image)) return wandCache.get(image);
    const scale = Math.min(1, 2400 / Math.max(image.naturalWidth, image.naturalHeight));
    const w = Math.round(image.naturalWidth * scale), hgt = Math.round(image.naturalHeight * scale);
    const work = document.createElement('canvas');
    work.width = w; work.height = hgt;
    const c = work.getContext('2d', {willReadFrequently: true});
    c.drawImage(image, 0, 0, w, hgt);
    const rgba = c.getImageData(0, 0, w, hgt).data;
    const paper = new Uint8Array(w * hgt);
    for (let i = 0; i < w * hgt; i++) paper[i] = (rgba[i * 4] * 0.299 + rgba[i * 4 + 1] * 0.587 + rgba[i * 4 + 2] * 0.114) >= 245 ? 1 : 0;  // furniture is drawn in light grey
    const out = {w, h: hgt, scale, paper};
    wandCache.set(image, out);
    return out;
  };
  const wand = (at, adding) => {
    const image = images[current], info = house().plan_image;
    if (!image?.naturalWidth || !info?.metres_per_pixel) return;
    const {w, h: hgt, scale, paper} = wandPixels(image);
    let x = Math.round(at[0] / overlay.width * w), y = Math.round(at[1] / overlay.height * hgt);
    if (!paper[y * w + x]) {  // on a line: the nearest paper
      let found = false;
      for (let r = 1; r < 8 && !found; r++) for (let dy = -r; dy <= r && !found; dy++) for (let dx = -r; dx <= r && !found; dx++) {
        const xx = x + dx, yy = y + dy;
        if (xx >= 0 && yy >= 0 && xx < w && yy < hgt && paper[yy * w + xx]) { x = xx; y = yy; found = true; }
      }
      if (!found) return;
    }
    const metres = info.metres_per_pixel / scale;  // metres per pixel here
    const limit = Math.round(8 / (metres * metres));  // at most 8 m2: past that the outline is open and it ran into the room
    // the paper reached from the click, walled by the lines; a line with a small break is closed by treating paper within gap pixels of
    // ink as ink (tried with no gap first)
    const fill = (gap) => {
      const clear = (q) => {
        if (!paper[q]) return false;
        if (!gap) return true;
        const qx = q % w, qy = (q - qx) / w;
        for (let dy = -gap; dy <= gap; dy++) for (let dx = -gap; dx <= gap; dx++) {
          const xx = qx + dx, yy = qy + dy;
          if (xx >= 0 && yy >= 0 && xx < w && yy < hgt && !paper[yy * w + xx]) return false;
        }
        return true;
      };
      if (!clear(y * w + x)) return null;
      const seen = new Uint8Array(w * hgt), queue = new Int32Array(limit + 4);
      let head = 0, tail = 0, x0 = x, x1 = x, y0 = y, y1 = y;
      queue[tail++] = y * w + x; seen[y * w + x] = 1;
      while (head < tail) {
        const p = queue[head++], px = p % w, py = (p - px) / w;
        if (px < x0) x0 = px; if (px > x1) x1 = px; if (py < y0) y0 = py; if (py > y1) y1 = py;
        for (const q of [p - 1, p + 1, p - w, p + w]) {
          if (q < 0 || q >= w * hgt || Math.abs((q % w) - px) > 1 || seen[q]) continue;
          seen[q] = 1;
          if (!clear(q)) continue;
          if (tail >= limit) return null;
          queue[tail++] = q;
        }
      }
      if ((x1 - x0) * metres > 6 || (y1 - y0) * metres > 6) return null;
      return [x0 - gap, y0 - gap, x1 + gap, y1 + gap];
    };
    let found = null;
    for (const gap of [0, 1, 2, 3]) { found = fill(gap); if (found) break; }
    if (!found) {
      toast(t('That drawing is not closed all round: draw its box with the Draw a box tool.'), 'error');
      return;
    }
    const [x0, y0, x1, y1] = found;
    const area = (x1 - x0) * (y1 - y0) * metres * metres;
    const isRoom = house().rooms.some((r) => {  // what it filled is a room's floor (the click missed the piece)
      const ix = Math.max(0, Math.min(r.x + r.width, x1 * metres) - Math.max(r.x, x0 * metres));
      const iz = Math.max(0, Math.min(r.z + r.depth, y1 * metres) - Math.max(r.z, y0 * metres));
      return ix * iz > 0.6 * r.width * r.depth || ix * iz > 0.6 * area && area > 0.6 * r.width * r.depth;
    });
    if (isRoom) {
      toast(t('That is the floor of the room: click inside the drawing of the piece, or draw its box with the Draw a box tool.'), 'error');
      return;
    }
    const pad = 2;  // its outline's line
    const box = {x: (x0 - pad) * metres, z: (y0 - pad) * metres, width: (x1 - x0 + 2 * pad) * metres, depth: (y1 - y0 + 2 * pad) * metres};
    const r3 = (v) => Math.round(v * 1000) / 1000;
    const item = selected?.[0] === 'item' ? house().items[selected[1]] : null;
    // v148: with a piece chosen, a click inside its drawing (within half a metre of its box) gives it the drawing's exact size, and
    // it keeps its name, shape and facing (Deepy's boxes are often 30-50 cm off); elsewhere, a new piece as before
    const near = item && box.x + box.width > item.x - 0.5 && box.x < item.x + item.width + 0.5
      && box.z + box.depth > item.z - 0.5 && box.z < item.z + item.depth + 0.5;
    if (near && !adding) {
      Object.assign(item, {x: r3(box.x), z: r3(box.z), width: r3(box.width), depth: r3(box.depth)});
      item.spin = 0;
    } else if (adding && item) {  // Shift: the next part of the same piece (a sofa's cushions, a bed's pillows)
      const left = Math.min(item.x, box.x), top = Math.min(item.z, box.z);
      const right = Math.max(item.x + item.width, box.x + box.width), bottom = Math.max(item.z + item.depth, box.z + box.depth);
      Object.assign(item, {x: r3(left), z: r3(top), width: r3(right - left), depth: r3(bottom - top)});
    } else {
      house().items.push({what: t('Piece'), shape: '', faces: 'down', spin: 0, x: r3(box.x), z: r3(box.z), width: r3(box.width), depth: r3(box.depth)});
      selected = ['item', house().items.length - 1];
    }
    render();
    keep();
  };
  const frontAt = (at) => {  // the piece under the pointer looks to the side of it nearest the click
    const target = pick(at);
    if (target?.kind !== 'item') return;
    const item = house().items[target.index], k = overlayScale;
    const dx = at[0] - (item.x + item.width / 2) * k, dz = at[1] - (item.z + item.depth / 2) * k;
    const faces = Math.abs(dx) / (item.width * k) >= Math.abs(dz) / (item.depth * k) ? (dx > 0 ? 'right' : 'left') : (dz > 0 ? 'down' : 'up');
    item.faces = faces;
    item.spin = 0;
    item.faced = true;  // set by hand: the plugin's own turning (seats to their table) leaves it
    selected = ['item', target.index];
    render();
    keep();
  };
  // v177 (the user's idea): the plan traced by hand, wall by wall, with straight lines; the walls get their standard thickness when the
  // rooms are found between them («Find the rooms by the walls»), and the doors and windows are clicked onto them
  let chain = null, traceHover = null, measure = null, measureHover = null, downs = [null, null];
  const snapTrace = (at, free) => {
    const k = overlayScale;
    let x = at[0] / k, z = at[1] / k;
    if (chain && !free) { if (Math.abs(x - chain[0]) >= Math.abs(z - chain[1])) z = chain[1]; else x = chain[0]; }
    const reach = 12 / k;
    const ends = (house().traced || []).flatMap(([x0, z0, x1, z1]) => [[x0, z0], [x1, z1]]);
    const end = ends.find(([ex, ez]) => Math.hypot(ex - x, ez - z) < reach);
    if (end) return [end[0], end[1]];
    const xs = ends.map((e) => e[0]), zs = ends.map((e) => e[1]);
    const nearX = xs.reduce((best, v) => (Math.abs(v - x) < Math.abs(best - x) ? v : best), Infinity);
    const nearZ = zs.reduce((best, v) => (Math.abs(v - z) < Math.abs(best - z) ? v : best), Infinity);
    if (Math.abs(nearX - x) < reach && !(chain && !free && x === chain[0])) x = nearX;
    if (Math.abs(nearZ - z) < reach && !(chain && !free && z === chain[1])) z = nearZ;
    return [Math.round(x * 1000) / 1000, Math.round(z * 1000) / 1000];
  };
  // v180 (the user: «can't I just draw straight lines and that's it?»): the lines drawn round a room and back to where they started
  // are that room, in its exact shape (an L, a bay): no other tool needed; the lines stay as its walls
  let run = null;
  const same = (a, b) => Math.abs(a[0] - b[0]) < 1e-3 && Math.abs(a[1] - b[1]) < 1e-3;
  const traceAt = (at, free) => {
    const point = snapTrace(at, free);
    if (!chain) { run = [point]; chain = point; draw(); return; }
    if (!same(point, chain)) {
      (house().traced ||= []).push([chain[0], chain[1], point[0], point[1]]);
      keep();
      run = [...(run || [chain]), point];
      const back = run.findIndex((p) => same(p, point));
      if (back < run.length - 1 && run.length - 1 - back >= 3) {  // back on a corner of this line: the shape is closed
        const corners = run.slice(back, -1);
        chain = null; traceHover = null; run = null;
        roomFromPoints(corners);
        return;
      }
    }
    chain = point;
    draw();
  };
  const drawTraced = () => {
    const lines = house().traced || [];
    if (!lines.length && !chain && !measure) return;
    const k = overlayScale, c = overlay.getContext('2d');
    c.save();
    c.lineCap = 'square';
    c.strokeStyle = 'rgba(20, 20, 20, 0.55)'; c.lineWidth = Math.max(3, Math.min(0.15 * k, 14));
    for (const [x0, z0, x1, z1] of lines) { c.beginPath(); c.moveTo(x0 * k, z0 * k); c.lineTo(x1 * k, z1 * k); c.stroke(); }
    if (chain && traceHover) {
      c.strokeStyle = 'rgba(224, 17, 157, 0.9)'; c.lineWidth = 2; c.setLineDash([6, 4]);  // thin: the plan stays visible under it
      c.beginPath(); c.moveTo(chain[0] * k, chain[1] * k); c.lineTo(traceHover[0] * k, traceHover[1] * k); c.stroke();
      c.setLineDash([]);
      c.fillStyle = '#e0119d'; c.font = '12px sans-serif';
      c.fillText(`${Math.hypot(traceHover[0] - chain[0], traceHover[1] - chain[1]).toFixed(2).replace('.', ',')} m`, traceHover[0] * k + 8, traceHover[1] * k - 8);
    }
    if (chain) { c.fillStyle = '#e0119d'; c.beginPath(); c.arc(chain[0] * k, chain[1] * k, 4, 0, Math.PI * 2); c.fill(); }
    if (measure?.length) {
      const end = measure[1] || measureHover;
      c.strokeStyle = '#1e88e5'; c.lineWidth = 3;
      if (end) { c.beginPath(); c.moveTo(measure[0][0] * k, measure[0][1] * k); c.lineTo(end[0] * k, end[1] * k); c.stroke(); }
    }
    c.restore();
  };
  const scaleAt = (at) => {
    const point = [at[0] / overlayScale, at[1] / overlayScale];
    if (!measure || measure.length === 2) { measure = [point]; draw(); toolHint.textContent = t('Now click the wall\'s other end.'); return; }
    measure.push(point);
    draw();
    const drawn = Math.hypot(measure[1][0] - measure[0][0], measure[1][1] - measure[0][1]);
    const metres = h('input', {type: 'number', min: 0.1, step: 0.01, value: drawn.toFixed(2), style: 'width:6em'});
    const apply = () => {
      const real = Number(metres.value);
      if (!(real > 0) || drawn <= 0) return;
      const ratio = real / drawn;
      const sized = (thing, keys) => keys.forEach((key) => { if (typeof thing[key] === 'number') thing[key] = Math.round(thing[key] * ratio * 1000) / 1000; });
      house().rooms.forEach((r) => sized(r, ['x', 'z', 'width', 'depth']));
      house().openings.forEach((o) => sized(o, ['x', 'z', 'width']));
      (house().items || []).forEach((item) => sized(item, ['x', 'z', 'width', 'depth']));
      house().traced = (house().traced || []).map((line) => line.map((value) => Math.round(value * ratio * 1000) / 1000));
      if (house().plan_image) house().plan_image.metres_per_pixel *= ratio;
      measure = null;
      render(); keep();
      toast(t('Scaled: that wall is {m} m.', {m: real.toFixed(2).replace('.', ',')}));
    };
    toolHint.replaceChildren(t('Its real length:'), ' ', metres, ' m ', h('button', {class: 'primary small', type: 'button', onclick: apply}, t('Apply')));
    metres.focus(); metres.select();
    metres.addEventListener('keydown', (event) => { if (event.key === 'Enter') apply(); });
  };
  const openingAt = (at, kind) => {  // on the nearest traced wall (or where clicked)
    const k = overlayScale;
    let best = null, near = 16;
    for (const [x0, z0, x1, z1] of house().traced || []) {
      const ax = x0 * k, az = z0 * k, dx = (x1 - x0) * k, dz = (z1 - z0) * k;
      const u = Math.max(0, Math.min(1, ((at[0] - ax) * dx + (at[1] - az) * dz) / Math.max(1e-9, dx * dx + dz * dz)));
      const px = ax + u * dx, pz = az + u * dz, d = Math.hypot(at[0] - px, at[1] - pz);
      if (d < near) { near = d; best = [px / k, pz / k]; }
    }
    const [x, z] = best || [at[0] / k, at[1] / k];
    house().openings.push({kind, x: Math.round(x * 1000) / 1000, z: Math.round(z * 1000) / 1000, width: kind === 'door' ? 0.9 : 1.2});
    selected = ['opening', house().openings.length - 1];
    render(); keep();
  };
  // v171 (the user's idea): a room drawn by hand, corner by corner, in its exact shape (an L, a bedroom with its wardrobe bay): the plan
  // has rectangles only, so the shape is cut into rectangles, one space with no wall between them; drawn over the box Deepy read, it
  // takes that box's place and its name
  let outline = null, outlineHover = null;
  const snapCorner = (at) => {
    const k = overlayScale;
    let x = at[0] / k, z = at[1] / k;
    if (outline?.length) {  // straight across or up and down from the last corner
      const [lx, lz] = outline[outline.length - 1];
      if (Math.abs(x - lx) >= Math.abs(z - lz)) z = lz; else x = lx;
    }
    const reach = 12 / k;  // within 12 pixels: onto a wall already drawn (another room's side, an earlier corner)
    const xs = [...house().rooms.flatMap((r) => [r.x, r.x + r.width]), ...(outline || []).map((p) => p[0])];
    const zs = [...house().rooms.flatMap((r) => [r.z, r.z + r.depth]), ...(outline || []).map((p) => p[1])];
    const last = outline?.[outline.length - 1];
    const along = !last ? 'both' : last[1] === z ? 'x' : 'z';  // the coordinate that is free to snap
    if (along !== 'z') { const near = xs.reduce((best, v) => (Math.abs(v - x) < Math.abs(best - x) ? v : best), Infinity); if (Math.abs(near - x) < reach) x = near; }
    if (along !== 'x') { const near = zs.reduce((best, v) => (Math.abs(v - z) < Math.abs(best - z) ? v : best), Infinity); if (Math.abs(near - z) < reach) z = near; }
    return [Math.round(x * 1000) / 1000, Math.round(z * 1000) / 1000];
  };
  const outlineAt = (at) => {
    const point = snapCorner(at);
    if (outline?.length >= 3) {
      const [fx, fz] = outline[0];
      if (Math.hypot((point[0] - fx) * overlayScale, (point[1] - fz) * overlayScale) < 14) { closeOutline(); return; }
    }
    if (!outline) outline = [];
    const last = outline[outline.length - 1];
    if (!last || last[0] !== point[0] || last[1] !== point[1]) outline.push(point);
    draw();
  };
  const drawOutline = () => {
    if (!outline?.length) return;
    const k = overlayScale, c = overlay.getContext('2d');
    c.save();
    c.strokeStyle = '#e0119d'; c.fillStyle = 'rgba(224, 17, 157, 0.12)'; c.lineWidth = 3;
    c.beginPath();
    outline.forEach(([x, z], index) => (index ? c.lineTo(x * k, z * k) : c.moveTo(x * k, z * k)));
    if (outlineHover) c.lineTo(outlineHover[0] * k, outlineHover[1] * k);
    c.stroke();
    c.fill();
    c.fillStyle = '#e0119d';
    for (const [x, z] of outline) { c.beginPath(); c.arc(x * k, z * k, 4, 0, Math.PI * 2); c.fill(); }
    c.restore();
  };
  const closeOutline = () => {
    const points = outline.slice();
    outline = null; outlineHover = null;
    roomFromPoints(points);
  };
  // v180: a room from the corners of a closed shape (drawn with «Draw the room», or a loop of straight lines closed with «Lines»)
  const roomFromPoints = (corners) => {
    let points = corners.slice();
    const first = points[0], last = points[points.length - 1];
    if (last[0] !== first[0] && last[1] !== first[1]) points.push([last[0], first[1]]);  // the last line squared to the first corner
    points = withoutJogs(points);  // v172: the little steps a line caught on a wall's thickness: not parts of the room
    const rects = rectanglesOf(points);
    if (!rects.length) { toast(t('That shape has no inside: draw it again along the walls.'), 'error'); draw(); return; }
    // the rooms it is drawn over (most of their floor inside it) go; it takes the name of the largest of them
    const inside = (r) => {
      const area = rects.reduce((sum, q) => sum + Math.max(0, Math.min(r.x + r.width, q.x + q.width) - Math.max(r.x, q.x)) * Math.max(0, Math.min(r.z + r.depth, q.z + q.depth) - Math.max(r.z, q.z)), 0);
      return area / Math.max(0.01, r.width * r.depth);
    };
    const rooms = house().rooms;
    const under = rooms.filter((r) => inside(r) > 0.5).sort((a, b) => b.width * b.depth - a.width * a.depth);
    const base = (under[0]?.room || `${t('Room')} ${rooms.length + 1}`).replace(/ \(\d+\)$/, '');
    const kept = under[0] ? Object.fromEntries(Object.entries(under[0]).filter(([key]) => ['outdoor', 'ground', 'floor_level', 'ceiling', 'void'].includes(key))) : {};
    const gone = new Set(under.map((r) => r.room));
    house().rooms = rooms.filter((r) => !gone.has(r.room));
    house().joins = (house().joins || []).filter((join) => !gone.has(join.a) && !gone.has(join.b));
    rects.sort((a, b) => b.width * b.depth - a.width * a.depth);
    const names = rects.map((q, index) => (index ? `${base} (${index + 1})` : base));
    rects.forEach((q, index) => house().rooms.push({room: names[index], x: q.x, z: q.z, width: q.width, depth: q.depth, placed: true, keep_walls: true, drawn: true, ...kept}));
    for (let i = 0; i < rects.length; i += 1) for (let j = i + 1; j < rects.length; j += 1) {  // the parts that touch: one space
      const a = rects[i], b = rects[j];
      const touchX = Math.abs(a.x + a.width - b.x) < 0.002 || Math.abs(b.x + b.width - a.x) < 0.002;
      const touchZ = Math.abs(a.z + a.depth - b.z) < 0.002 || Math.abs(b.z + b.depth - a.z) < 0.002;
      const overZ = Math.min(a.z + a.depth, b.z + b.depth) - Math.max(a.z, b.z), overX = Math.min(a.x + a.width, b.x + b.width) - Math.max(a.x, b.x);
      if ((touchX && overZ > 0.05) || (touchZ && overX > 0.05)) house().joins.push({a: names[i], b: names[j], open: true});
    }
    selected = ['room', house().rooms.length - rects.length];
    // v179: the window stays on the plan (the rows rebuilt and the name field focused moved it down to the table)
    const holders = [];
    for (let node = planView; node; node = node.parentElement) holders.push([node, node.scrollLeft, node.scrollTop]);
    const hold = () => holders.forEach(([node, left, top]) => { node.scrollLeft = left; node.scrollTop = top; });
    render(); keep();
    hold(); requestAnimationFrame(hold); setTimeout(hold, 60);
    if (!under.length) {  // v172: a new room: its name straight away (the photos find their room by it)
      const input = rows.querySelector(`tr[data-sel="room:${selected[1]}"] input[type=text]`);
      if (input) { input.focus({preventScroll: true}); input.select(); }
    }
    hold();
    toast(rects.length > 1 ? t('{room}: drawn in {count} parts, one space.', {room: base, count: rects.length}) : t('{room}: drawn.', {room: base}));
  };
  const roomAt = async (at) => {  // v136: the room clicked, grown to its walls on the server (the plan's wall mask)
    if (!floors[current].plan) return;
    const k = overlayScale, x = at[0] / k, z = at[1] / k;
    const rooms = house().rooms;
    // the room it is for: the one selected in the list (the tool goes through them in turn), else a new one
    const index = selected?.[0] === 'room' && rooms[selected[1]] ? selected[1] : -1;
    try {
      const {room} = await api.roomAt(state.scene.id, floors[current].plan, house(), x, z, index);
      if (index >= 0) Object.assign(rooms[index], room, {placed: true});
      else { rooms.push({room: `${t('Room')} ${rooms.length + 1}`, ...room, placed: true}); }
      const next = rooms.findIndex((r) => !r.placed);  // on to the next room not placed yet
      selected = next >= 0 ? ['room', next] : null;
      render();
      keep();
      roomHint();
    } catch (error) { fail(error); }
  };
  const roomHint = () => {  // which room the next click is for
    if (tool !== 'room') return;
    const rooms = house().rooms;
    if (!(selected?.[0] === 'room' && rooms[selected[1]])) {
      const next = rooms.findIndex((r) => !r.placed);
      if (next >= 0) { selected = ['room', next]; draw(); }
    }
    const room = selected?.[0] === 'room' ? rooms[selected[1]] : null;
    toolHint.textContent = room ? t('Now click on the plan where this room is: {room}. (Choose another in the list; with none chosen, the click makes a new room.)', {room: room.room})
      : t('All the rooms are placed. A click on the plan makes a new room.');
  };
  const toolButtons = [['edit', t('Move')], ['trace', t('Lines')], ['scale', t('Scale')], ['door', t('Door')], ['window', t('Window')], ['outline', t('Draw the room')], ['room', t('Room')], ['wand', t('Magic wand')], ['box', t('Draw a box')], ['front', t('Front')]].map(([key, label]) =>
    h('button', {class: 'plain small', type: 'button', 'data-tool': key, onclick: () => { tool = key; outline = null; chain = null; measure = null; toolButtons.forEach((b) => b.classList.toggle('active', b.dataset.tool === key));
      overlay.style.cursor = key === 'edit' ? 'default' : 'crosshair'; toolHint.textContent = toolHints[key]; roomHint(); }}, label));
  toolButtons[0].classList.add('active');
  const toolHints = {edit: t('Drag a room, a door, a window or a piece; its sides resize it; R turns it; Delete removes it.'),
    wand: t('Click inside the drawing of a piece of furniture: with that piece chosen, it takes the drawing\'s exact size; otherwise the outline becomes a new piece. Shift+click adds the next part of it.'),
    box: t('Drag over the plan to draw a piece of furniture.'), front: t('Click the edge of a piece that is its front.'),
    room: t('Click inside a room on the plan: it is drawn up to its walls (the room under the click, or a new one). Click the rooms one by one.'),
    trace: t('Click corner by corner along the walls of a room: each click is a straight line (across or up and down; Shift: any angle). Back on the first corner (or Enter), the lines are that room, in its exact shape; over a room Deepy read, it takes its place and its name. Esc stops a line; Backspace takes back the last one; right-click a line to remove it.'),
    scale: t('Click the two ends of a wall whose length you know, then write its length: the whole storey is scaled to it.'),
    door: t('Click on a traced wall where a door is (0.9 m; drag its ends in the table to size it).'),
    window: t('Click on a traced wall where a window is (1.2 m).'),
    outline: t('Click the room\'s corners in turn, along its walls (each line goes straight across or up and down; it catches on the walls already drawn). Click the first corner again, or double-click, to close it. Backspace takes back a corner, Esc starts again. Drawn over a room Deepy read, it takes that room\'s place and its name.')};
  const toolHint = h('span', {class: 'note', style: 'margin-left:8px'}, toolHints.edit);
  overlay.addEventListener('pointerdown', (event) => {
    if (!overlayScale) return;
    const at = pointer(event);
    if (tool === 'wand') { wand(at, event.shiftKey); return; }
    if (tool === 'front') { frontAt(at); return; }
    if (tool === 'room') { roomAt(at); return; }
    if (tool === 'outline') { outlineAt(at); overlay.focus({preventScroll: true}); return; }
    if (tool === 'trace') {
      if (event.button === 2) return;
      downs = [downs[1], at];  // v177: the last two clicks, for a double-click on one spot
      traceAt(at, event.shiftKey); overlay.focus({preventScroll: true}); return;
    }
    if (tool === 'scale') { scaleAt(at); return; }
    if (tool === 'door' || tool === 'window') { openingAt(at, tool); return; }
    if (tool === 'box') { drag = {kind: 'newbox', start: at, end: at}; overlay.setPointerCapture(event.pointerId); return; }
    const target = pick(at);
    if (!target) return;
    const list = {room: house().rooms, opening: house().openings, item: house().items}[target.kind];
    drag = {...target, start: at, was: {...list[target.index]}};
    overlay.focus({preventScroll: true});
    selected = [target.kind, target.index];
    overlay.setPointerCapture(event.pointerId);
    draw();
  });
  overlay.addEventListener('pointermove', (event) => {
    if (!overlayScale) return;
    const at = pointer(event);
    if (drag?.kind === 'newbox') {  // v130: the box being drawn
      drag.end = at;
      draw();
      const c = overlay.getContext('2d');
      c.save(); c.strokeStyle = '#f5a000'; c.lineWidth = 3; c.setLineDash([8, 5]);
      c.strokeRect(Math.min(drag.start[0], at[0]), Math.min(drag.start[1], at[1]), Math.abs(at[0] - drag.start[0]), Math.abs(at[1] - drag.start[1]));
      c.restore();
      return;
    }
    if (!drag && tool === 'outline' && outline?.length) { outlineHover = snapCorner(at); draw(); return; }
    if (!drag && tool === 'trace' && chain) { traceHover = snapTrace(at, event.shiftKey); draw(); return; }
    if (!drag && tool === 'scale' && measure?.length === 1) { measureHover = [at[0] / overlayScale, at[1] / overlayScale]; draw(); return; }
    if (!drag) {
      if (tool !== 'edit') return;
      const target = pick(at);
      overlay.style.cursor = !target ? 'default' : target.side === 'turn' ? 'grab' : target.side && target.side !== 'move' ? (['left', 'right'].includes(target.side) ? 'ew-resize' : 'ns-resize') : 'move';
      return;
    }
    const dx = (at[0] - drag.start[0]) / overlayScale, dz = (at[1] - drag.start[1]) / overlayScale, was = drag.was;
    const thing = {room: house().rooms, opening: house().openings, item: house().items}[drag.kind][drag.index];
    const r3 = (v) => Math.round(v * 1000) / 1000;
    if (drag.kind === 'item' && drag.side === 'turn') {  // v114: towards the pointer, in steps of 15 degrees (Shift: free)
      const cx = (was.x + was.width / 2) * overlayScale, cz = (was.z + was.depth / 2) * overlayScale;
      let degrees = Math.atan2(at[0] - cx, at[1] - cz) * 180 / Math.PI;
      if (!event.shiftKey) degrees = Math.round(degrees / 15) * 15;
      Object.assign(thing, was);
      setTurn(thing, degrees);
      thing.faced = true;
    } else if (drag.kind === 'item' && drag.side !== 'move') {  // its sides, in its own frame
      const a = (was.spin || 0) * Math.PI / 180;
      const lx = dx * Math.cos(a) - dz * Math.sin(a), lz = dx * Math.sin(a) + dz * Math.cos(a);
      let {width, depth} = was, sx = 0, sz = 0;
      if (drag.side === 'left') { width = Math.max(0.1, was.width - lx); sx = -(width - was.width) / 2; }
      if (drag.side === 'right') { width = Math.max(0.1, was.width + lx); sx = (width - was.width) / 2; }
      if (drag.side === 'top') { depth = Math.max(0.1, was.depth - lz); sz = -(depth - was.depth) / 2; }
      if (drag.side === 'bottom') { depth = Math.max(0.1, was.depth + lz); sz = (depth - was.depth) / 2; }
      // the side opposite stays: the middle moves half the change, turned back into the plan
      const cx = was.x + was.width / 2 + sx * Math.cos(a) + sz * Math.sin(a), cz = was.z + was.depth / 2 - sx * Math.sin(a) + sz * Math.cos(a);
      thing.width = r3(width); thing.depth = r3(depth);
      thing.x = r3(cx - width / 2); thing.z = r3(cz - depth / 2);
    } else if (drag.kind === 'room' && drag.side !== 'move') {
      if (drag.side === 'left') { thing.x = r3(Math.min(was.x + dx, was.x + was.width - 0.3)); thing.width = r3(was.x + was.width - thing.x); }
      if (drag.side === 'right') thing.width = r3(Math.max(0.3, was.width + dx));
      if (drag.side === 'top') { thing.z = r3(Math.min(was.z + dz, was.z + was.depth - 0.3)); thing.depth = r3(was.z + was.depth - thing.z); }
      if (drag.side === 'bottom') thing.depth = r3(Math.max(0.3, was.depth + dz));
    } else {
      thing.x = r3(was.x + dx);
      thing.z = r3(was.z + dz);
    }
    draw();
  });
  overlay.addEventListener('pointerup', () => {
    if (drag?.kind === 'newbox') {
      const k = overlayScale, [ax, az] = drag.start, [bx, bz] = drag.end, r3 = (v) => Math.round(v * 1000) / 1000;
      drag = null;
      const width = Math.abs(bx - ax) / k, depth = Math.abs(bz - az) / k;
      if (width >= 0.15 && depth >= 0.15) {
        house().items.push({what: t('Piece'), shape: '', faces: 'down', spin: 0, x: r3(Math.min(ax, bx) / k), z: r3(Math.min(az, bz) / k), width: r3(width), depth: r3(depth)});
        selected = ['item', house().items.length - 1];
      }
      render();
      keep();
      return;
    }
    if (drag) { drag = null; render(); keep(); }
  });
  overlay.tabIndex = 0;
  overlay.addEventListener('dblclick', () => {
    if (tool === 'outline' && outline?.length >= 3) closeOutline();
    // two quick clicks far apart are two walls, not the end of the line
    if (tool === 'trace' && downs[0] && downs[1] && Math.hypot(downs[1][0] - downs[0][0], downs[1][1] - downs[0][1]) < 8) { chain = null; traceHover = null; run = null; draw(); }
  });
  overlay.addEventListener('contextmenu', (event) => {  // v177: a traced wall taken away
    if (tool !== 'trace') return;
    event.preventDefault();
    const at = pointer(event), k = overlayScale, lines = house().traced || [];
    let best = -1, near = 10;
    lines.forEach(([x0, z0, x1, z1], index) => {
      const ax = x0 * k, az = z0 * k, bx = x1 * k, bz = z1 * k, dx = bx - ax, dz = bz - az;
      const u = Math.max(0, Math.min(1, ((at[0] - ax) * dx + (at[1] - az) * dz) / Math.max(1e-9, dx * dx + dz * dz)));
      const d = Math.hypot(at[0] - (ax + u * dx), at[1] - (az + u * dz));
      if (d < near) { near = d; best = index; }
    });
    if (best >= 0) { lines.splice(best, 1); draw(); keep(); }
  });
  overlay.addEventListener('keydown', (event) => {  // v114: R turns the chosen piece a quarter (Shift+R the other way)
    if (tool === 'trace' && event.key === 'Enter' && run?.length >= 3) {  // v180: the line closed back to its start: a room
      const corners = run.slice(); chain = null; traceHover = null; run = null;
      const [sx, sz] = corners[0], [lx, lz] = corners[corners.length - 1];
      (house().traced ||= []).push([lx, lz, sx, sz]);
      event.preventDefault(); event.stopPropagation(); roomFromPoints(corners); return;
    }
    if (tool === 'trace' && (event.key === 'Escape' || event.key === 'Enter')) { chain = null; traceHover = null; run = null; event.preventDefault(); event.stopPropagation(); draw(); return; }
    if (tool === 'trace' && event.key === 'Backspace') {  // v177: the last wall back
      const lines = house().traced || [];
      if (lines.length) { const [x0, z0] = lines.pop(); chain = chain ? [x0, z0] : null; if (run?.length > 1) run.pop(); }
      event.preventDefault(); draw(); keep(); return;
    }
    if (tool === 'outline' && outline) {  // v171: take back a corner, or start again
      if (event.key === 'Backspace') { outline.pop(); if (!outline.length) outline = null; event.preventDefault(); draw(); return; }
      if (event.key === 'Escape') { outline = null; event.preventDefault(); event.stopPropagation(); draw(); return; }
      if (event.key === 'Enter' && outline.length >= 3) { closeOutline(); event.preventDefault(); return; }
    }
    if (event.key.toLowerCase() !== 'r' || selected?.[0] !== 'item') return;
    const item = house().items[selected[1]];
    if (!item) return;
    setTurn(item, turnOf(item) + (event.shiftKey ? 90 : -90));
    item.faced = true;
    event.preventDefault();
    render();
    keep();
  });
  const house = () => floors[current].house;
  // the house drawn back over the plan, at the scale read from it (its sizes against its boxes): where they part, a number is wrong
  const drawOverlay = () => {
    const image = images[current];
    overlay.hidden = !image;
    if (!image?.naturalWidth) return;
    // v178: zoomed in, the canvas is drawn larger (sharp) and the view scrolls over it
    const across = Math.round(900 * planZoom);
    if (overlay.width !== across) overlay.width = across;
    overlay.height = Math.round(across * image.naturalHeight / image.naturalWidth);
    const whole = `min(100%, calc((${planBig ? '92vh' : '88vh'} - 70px) * ${(image.naturalWidth / image.naturalHeight).toFixed(4)}))`;  // v149: whole on screen
    overlay.style.maxWidth = planZoom > 1 ? 'none' : whole;
    overlay.style.width = planZoom > 1 ? `calc(${whole} * ${planZoom})` : '100%';
    const c = overlay.getContext('2d');
    c.drawImage(image, 0, 0, overlay.width, overlay.height);
    const info = house().plan_image;
    if (!info?.metres_per_pixel) { overlayScale = 0; return; }
    const k = overlay.width / info.width / info.metres_per_pixel;  // canvas pixels per metre
    overlayScale = k;
    // v180: the parts of one room (an L drawn in two rectangles, joined open) shown as one shape: the line between them left out,
    // and all of it lit when one part is chosen
    const rooms = house().rooms, baseOf = (name) => String(name || '').replace(/ \(\d+\)$/, '');
    const openPair = new Set((house().joins || []).filter((j) => j.open).flatMap((j) => [`${j.a}|${j.b}`, `${j.b}|${j.a}`]));
    const chosen = selected?.[0] === 'room' ? rooms[selected[1]] : null;
    rooms.forEach((r, i) => {
      const on = chosen && (chosen === r || (r.drawn && chosen.drawn && baseOf(chosen.room) === baseOf(r.room)));
      const partners = rooms.filter((q, j) => j !== i && openPair.has(`${r.room}|${q.room}`) && r.drawn && q.drawn && baseOf(q.room) === baseOf(r.room));
      if (on) { c.fillStyle = 'rgba(245,195,40,0.25)'; c.fillRect(r.x * k, r.z * k, r.width * k, r.depth * k); }
      c.strokeStyle = on ? 'rgba(245,160,0,1)' : 'rgba(255,120,0,0.75)';
      c.lineWidth = on ? 6 : 3;
      const edges = [[r.x, r.z, r.x + r.width, r.z], [r.x, r.z + r.depth, r.x + r.width, r.z + r.depth], [r.x, r.z, r.x, r.z + r.depth], [r.x + r.width, r.z, r.x + r.width, r.z + r.depth]];
      for (const [x0, z0, x1, z1] of edges) {
        const across = z0 === z1;  // the edge runs along x
        let pieces = [[across ? x0 : z0, across ? x1 : z1]];
        for (const q of partners) {  // the stretch a partner shares on this same line is no wall: cut out
          const lines = across ? [[q.z, q.x, q.x + q.width], [q.z + q.depth, q.x, q.x + q.width]] : [[q.x, q.z, q.z + q.depth], [q.x + q.width, q.z, q.z + q.depth]];
          for (const [at, a, b] of lines) {
            if (Math.abs(at - (across ? z0 : x0)) > 0.005) continue;
            pieces = pieces.flatMap(([p0, p1]) => [[p0, Math.min(p1, a)], [Math.max(p0, b), p1]]).filter(([p0, p1]) => p1 - p0 > 0.005);
          }
        }
        for (const [p0, p1] of pieces) {
          c.beginPath();
          if (across) { c.moveTo(p0 * k, z0 * k); c.lineTo(p1 * k, z0 * k); } else { c.moveTo(x0 * k, p0 * k); c.lineTo(x0 * k, p1 * k); }
          c.stroke();
        }
      }
    });
    house().openings.forEach((o, i) => {
      const on = selected?.[0] === 'opening' && selected[1] === i;
      c.fillStyle = on ? '#f5a000' : (o.kind === 'glass' || o.glass) ? '#00c8d7' : {door: '#e05a00', window: '#1e88e5', passage: '#2e9e44'}[o.kind] || '#e05a00';
      c.beginPath();
      c.arc(o.x * k, o.z * k, on ? 10 : 7, 0, Math.PI * 2);
      c.fill();
    });
    house().items.forEach((item, i) => drawItem(c, item, (x) => x * k, (z) => z * k, k, selected?.[0] === 'item' && selected[1] === i, true));
  };
  // a piece of furniture: its outline, and a mark on the side its front looks to
  const drawItem = (c, item, px, pz, scale, on, light) => {
    c.strokeStyle = on ? '#f5a000' : light ? 'rgba(140,60,200,0.85)' : '#c99bf0';
    c.lineWidth = on ? 4 : 2;
    const mx = px(item.x + item.width / 2), mz = pz(item.z + item.depth / 2);
    const w = item.width * scale, d = item.depth * scale;
    c.save();
    c.translate(mx, mz);
    c.rotate(-(item.spin || 0) * Math.PI / 180);  // v114: set at an angle (canvas turns clockwise; a turn in the set, the other way)
    c.strokeRect(-w / 2, -d / 2, w, d);
    const [fx, fz] = {up: [0, -1], down: [0, 1], left: [-1, 0], right: [1, 0]}[item.faces] || [0, 1];
    if (item.shape === 'stairs' || item.shape === 'stairs_down') {  // v118: its treads across, and an arrow the way it climbs
      const along = fz ? d : w, across = fz ? w : d, count = Math.max(2, Math.min(30, item.steps || Math.round(along / (0.27 * scale))));
      c.save();
      c.lineWidth = 1;
      if (item.shape === 'stairs_down') c.setLineDash([3, 3]);
      for (let k = 1; k < count; k++) {
        const at = -along / 2 + along * k / count;
        c.beginPath();
        if (fz) { c.moveTo(-across / 2, at); c.lineTo(across / 2, at); } else { c.moveTo(at, -across / 2); c.lineTo(at, across / 2); }
        c.stroke();
      }
      c.setLineDash([]);
      c.lineWidth = 2;
      c.beginPath();
      c.moveTo(-fx * along * 0.4, -fz * along * 0.4);
      c.lineTo(fx * along * 0.4, fz * along * 0.4);
      c.stroke();
      c.restore();
    }
    c.fillStyle = c.strokeStyle;
    c.beginPath();
    c.arc(fx * w * 0.4, fz * d * 0.4, on ? 5 : 3.5, 0, Math.PI * 2);
    c.fill();
    if (on && light) {  // the handle to turn it, past its front
      const reach = (fx ? w : d) / 2 + 16;
      c.beginPath();
      c.moveTo(fx * (fx ? w : d) / 2, fz * (fz ? d : w) / 2);
      c.lineTo(fx * reach, fz * reach);
      c.stroke();
      c.beginPath();
      c.arc(fx * reach, fz * reach, 7, 0, Math.PI * 2);
      c.fillStyle = '#fff';
      c.fill();
      c.stroke();
    }
    c.restore();
  };
  // v114: a piece's total turn in degrees (0: its front looks down the plan; 90: right; 180: up; -90: left), and back
  const baseTurn = {down: 0, right: 90, up: 180, left: -90};
  const turnOf = (item) => (baseTurn[item.faces] ?? 0) + (item.spin || 0);
  const setTurn = (item, degrees) => {
    const wrapped = ((degrees + 180) % 360 + 360) % 360 - 180;
    const faces = Object.entries(baseTurn).sort(([, a], [, b]) => Math.abs(((wrapped - a + 540) % 360) - 180) - Math.abs(((wrapped - b + 540) % 360) - 180))[0][0];
    const across = (value) => value === 'up' || value === 'down';
    if (across(faces) !== across(item.faces)) {  // a quarter more: its outline on the plan turns, round its middle
      const cx = item.x + item.width / 2, cz = item.z + item.depth / 2;
      [item.width, item.depth] = [item.depth, item.width];
      item.x = Math.round((cx - item.width / 2) * 1000) / 1000;
      item.z = Math.round((cz - item.depth / 2) * 1000) / 1000;
    }
    item.faces = faces;
    item.spin = Math.round((((wrapped - baseTurn[faces] + 540) % 360) - 180) * 10) / 10;
  };
  // v117: rooms that touch (as the server finds them) and whether they are one open space (no wall between them)
  const pairsOf = (rooms) => {  // v126: the same rule as the server's room_pairs (sides within 0.9 m, apart or overlapping)
    const out = [], reach = 0.9;
    rooms.forEach((a, i) => rooms.forEach((b, j) => {
      if (i === j) return;
      let lo = Math.max(a.z, b.z), hi = Math.min(a.z + a.depth, b.z + b.depth), gap = b.x - (a.x + a.width);
      if (hi - lo > 0.2 && gap >= -reach && gap < reach && -gap < 0.4 * Math.min(a.width, b.width) && a.x + a.width / 2 < b.x + b.width / 2)
        out.push({a: a.room, b: b.room, upright: true, line: (a.x + a.width + b.x) / 2, lo, hi});
      lo = Math.max(a.x, b.x); hi = Math.min(a.x + a.width, b.x + b.width); gap = b.z - (a.z + a.depth);
      if (hi - lo > 0.2 && gap >= -reach && gap < reach && -gap < 0.4 * Math.min(a.depth, b.depth) && a.z + a.depth / 2 < b.z + b.depth / 2)
        out.push({a: a.room, b: b.room, upright: false, line: (a.z + a.depth + b.z) / 2, lo, hi});
    }));
    return out;
  };
  const joinOf = (pair) => (house().joins ||= []).find((join) => (join.a === pair.a && join.b === pair.b) || (join.a === pair.b && join.b === pair.a));
  const drawOpen = (c, px, pz) => {
    c.save();
    c.strokeStyle = '#2fbf5a';
    c.lineWidth = 6;
    c.setLineDash([10, 7]);
    const byName = Object.fromEntries(house().rooms.map((r) => [r.room, r]));
    const partsOfOne = (pair) => byName[pair.a]?.drawn && byName[pair.b]?.drawn && pair.a.replace(/ \(\d+\)$/, '') === pair.b.replace(/ \(\d+\)$/, '');
    for (const pair of pairsOf(house().rooms)) {
      if (!joinOf(pair)?.open || partsOfOne(pair)) continue;  // v180: inside one room drawn in parts there is nothing to show
      c.beginPath();
      if (pair.upright) { c.moveTo(px(pair.line), pz(pair.lo)); c.lineTo(px(pair.line), pz(pair.hi)); }
      else { c.moveTo(px(pair.lo), pz(pair.line)); c.lineTo(px(pair.hi), pz(pair.line)); }
      c.stroke();
    }
    // v145: the stretches of each room's sides the plan draws no wall along: left open (unless the room keeps its walls)
    c.strokeStyle = '#19b3a6';
    c.lineWidth = 4;
    c.setLineDash([4, 5]);
    for (const r of house().rooms) {
      if (r.keep_walls) continue;
      for (const side of r.open || []) {
        c.beginPath();
        if (side.side === 'back' || side.side === 'front') {
          const z = side.side === 'back' ? r.z : r.z + r.depth;
          c.moveTo(px(r.x + side.from), pz(z)); c.lineTo(px(r.x + Math.min(side.to, r.width)), pz(z));
        } else {
          const x = side.side === 'left' ? r.x : r.x + r.width;
          c.moveTo(px(x), pz(r.z + side.from)); c.lineTo(px(x), pz(r.z + Math.min(side.to, r.depth)));
        }
        c.stroke();
      }
    }
    c.restore();
  };
  const draw = () => {
    drawOverlay();
    if (overlayScale) drawOpen(overlay.getContext('2d'), (x) => x * overlayScale, (z) => z * overlayScale);
    if (overlayScale) drawOutline();
    if (overlayScale) drawTraced();
    const c = canvas.getContext('2d');
    c.clearRect(0, 0, canvas.width, canvas.height);
    const rooms = house().rooms, openings = house().openings;
    if (!rooms.length) return;
    const xs = [...rooms.flatMap((r) => [r.x, r.x + r.width]), ...openings.map((o) => o.x)];
    const zs = [...rooms.flatMap((r) => [r.z, r.z + r.depth]), ...openings.map((o) => o.z)];
    const [x0, x1, z0, z1] = [Math.min(...xs), Math.max(...xs), Math.min(...zs), Math.max(...zs)];
    const scale = Math.min((canvas.width - 40) / Math.max(0.5, x1 - x0), (canvas.height - 40) / Math.max(0.5, z1 - z0));
    const px = (x) => 20 + (x - x0) * scale, pz = (z) => 20 + (z - z0) * scale;
    c.font = '13px sans-serif';
    rooms.forEach((r, i) => {
      const on = selected?.[0] === 'room' && selected[1] === i;
      c.fillStyle = on ? 'rgba(245,195,40,0.25)' : 'rgba(255,255,255,0.06)';
      c.strokeStyle = on ? '#f5c328' : '#d8d4cc';
      c.lineWidth = on ? 3 : 2;
      c.fillRect(px(r.x), pz(r.z), r.width * scale, r.depth * scale);
      c.strokeRect(px(r.x), pz(r.z), r.width * scale, r.depth * scale);
      c.fillStyle = '#f0ede6';
      c.textAlign = 'center';
      c.fillText(r.room, px(r.x + r.width / 2), pz(r.z + r.depth / 2));
      c.fillStyle = '#a9a49b';
      c.fillText(`${(+r.width).toFixed(2)} x ${(+r.depth).toFixed(2)} m`, px(r.x + r.width / 2), pz(r.z + r.depth / 2) + 16);
      c.fillText(`${feet(r.width)} x ${feet(r.depth)}`, px(r.x + r.width / 2), pz(r.z + r.depth / 2) + 31);  // v112: as plans in feet write it
    });
    openings.forEach((o, i) => {
      const on = selected?.[0] === 'opening' && selected[1] === i;
      c.fillStyle = on ? '#f5c328' : (o.kind === 'glass' || o.glass) ? '#00c8d7' : {door: '#e07b39', window: '#4aa3df', passage: '#8fd18f'}[o.kind] || '#e07b39';
      const half = (o.width / 2) * scale;
      c.beginPath();
      c.arc(px(o.x), pz(o.z), Math.max(4, Math.min(9, half / 2)), 0, Math.PI * 2);
      c.fill();
      // along the wall it is on: the nearest side of a room, upright (left, right) or level (top, bottom)
      let upright = false, best = Infinity;
      for (const r of rooms) {
        const level = Math.min(Math.abs(o.z - r.z), Math.abs(o.z - r.z - r.depth)), side = Math.min(Math.abs(o.x - r.x), Math.abs(o.x - r.x - r.width));
        if (level < best) { best = level; upright = false; }
        if (side < best) { best = side; upright = true; }
      }
      if (upright) c.fillRect(px(o.x) - 2.5, pz(o.z) - half, 5, half * 2);
      else c.fillRect(px(o.x) - half, pz(o.z) - 2.5, half * 2, 5);
    });
    house().items.forEach((item, i) => drawItem(c, item, px, pz, scale, selected?.[0] === 'item' && selected[1] === i, false));
    drawOpen(c, px, pz);
    // v149: the chosen thing's row lit, and brought into view beside the plan (the plan stays put on the left)
    const key = selected ? `${selected[0]}:${selected[1]}` : '';
    let lit = null;
    for (const row of rows.querySelectorAll('tr[data-sel]')) {
      const on = row.dataset.sel === key;
      row.classList.toggle('on', on);
      if (on) lit = row;
    }
    if (lit && lit !== shownRow) lit.scrollIntoView({block: 'nearest'});
    shownRow = lit;
  };
  let shownRow = null;
  const tabs = h('div', {class: 'chips'});
  const rows = h('div', {});
  const heightBox = h('div', {});
  const num = (value, set, step = 0.05) => numberInput(Number(value) || 0, (number, final) => { set(number); draw(); if (final) keep(); }, {step});
  const render = () => {
    tabs.replaceChildren(...floors.map((floor, index) => h('button', {type: 'button', class: index === current ? 'on' : '', onclick: () => { current = index; selected = null; render(); }},
      `${storeyName(floor.level)} · ${floor.house.rooms.length}`)));
    const level = h('select', {onchange: (event) => { floors[current].level = Number(event.target.value); render(); keep(); }},
      [-2, -1, 0, 1, 2, 3].map((value) => h('option', {value, selected: value === floors[current].level}, storeyName(value))));
    // v172: plans with no sizes on them are each scaled on their own (from their beds and baths), so two storeys of one house can come
    // out at different scales: this storey drawn at another storey's scale (the same drawing scale, as the plans of one house are)
    const sameScale = floors.map((floor, index) => ({floor, index})).filter(({floor, index}) => index !== current
      && floor.house?.plan_image?.metres_per_pixel && house().plan_image?.metres_per_pixel
      && Math.abs(floor.house.plan_image.metres_per_pixel / house().plan_image.metres_per_pixel - 1) > 0.01).map(({floor}) =>
      h('button', {class: 'plain small', type: 'button', title: t('Draws this storey at that storey\'s scale: for plans of one house drawn at the same scale, when their sizes came out different'),
        onclick: () => {
          const ratio = floor.house.plan_image.metres_per_pixel / house().plan_image.metres_per_pixel;
          const sized = (thing, keys) => keys.forEach((key) => { if (typeof thing[key] === 'number') thing[key] = Math.round(thing[key] * ratio * 1000) / 1000; });
          house().rooms.forEach((r) => sized(r, ['x', 'z', 'width', 'depth']));
          house().openings.forEach((o) => sized(o, ['x', 'z', 'width']));
          (house().items || []).forEach((item) => sized(item, ['x', 'z', 'width', 'depth']));
          house().plan_image.metres_per_pixel = floor.house.plan_image.metres_per_pixel;
          render(); keep();
          toast(t('This storey is now at the scale of {storey} (× {ratio}).', {storey: storeyName(floor.level), ratio: ratio.toFixed(3).replace('.', ',')}));
        }}, t('Same scale as {storey}', {storey: storeyName(floor.level)})));
    heightBox.replaceChildren(fieldRow(t('Storey'), level), sameScale.length ? h('div', {class: 'actions'}, ...sameScale) : '', fieldRow(t('Ceiling height (m)'), num(house().height || 2.6, (v) => { house().height = v; })),
      floors[current].plan && house().plan_image ? h('div', {class: 'actions'},
        h('button', {class: 'plain', type: 'button', title: t('Each side of each room moves onto the nearest wall drawn on the plan'), onclick: async () => {
          try {
            const result = await api.houseSnap(state.scene.id, floors[current].plan, house());
            floors[current].house = result.house;
            render();
            keep();
            toast(t('Fitted to the plan’s walls.'));
          } catch (error) { fail(error); }
        }}, t('Fit to the plan’s walls')),
        // v175: the rooms found by the plugin from the plan's walls, in their exact shapes; Deepy's reading only names them
        h('button', {class: 'primary', type: 'button', title: t('The plugin finds each room between the walls drawn on the plan, in its exact shape (an L is two parts, one space), and gives it the name of the room Deepy read there. Terraces, pools and rooms you drew by hand stay.'), onclick: async () => {
          try {
            const before = JSON.parse(JSON.stringify(house()));
            const result = await api.houseRoomsWalls(state.scene.id, floors[current].plan, house());
            floors[current].house = result.house;
            floors[current].beforeWalls = before;
            render();
            keep();
            toast(t('{count} rooms found between the walls.', {count: result.found}) + ' ' + (result.traced ? t('(the walls you traced)') : result.from_models ? t('(the walls CubiCasa found)') : t('(the walls of the drawing: read the plan again with CubiCasa ticked for cleaner walls)')) + (result.missing?.length ? ' ' + t('Not found (draw them): {list}', {list: result.missing.join(', ')}) : ''));
          } catch (error) { fail(error); }
        }}, t('Find the rooms by the walls')),
        // v212: the structure on Photoshop layers, put right there before the house is built, then brought back
        h('button', {class: 'plain', type: 'button', title: t('Walls, limits (edges of rooms with no wall), doors, windows and glass partitions on layers over the plan. Put them right in Photoshop and bring the file back with the next button.'), onclick: async () => {
          try {
            const result = await api.houseStructurePsd(state.scene.id, floors[current].plan, house());
            const link = h('a', {href: api.fileUrl(state.scene.id, result.path), download: result.path.split('/').pop()});
            document.body.append(link); link.click(); link.remove();
            toast(t('Put right «Murs» (walls), «Límits» (a line where one room ends and the next begins with no wall: open), «Portes», «Finestres» and «Mampares», save, and bring the file back with «Structure put right».'));
          } catch (error) { fail(error); }
        }}, t('Structure in Photoshop')),
        (() => {
          const input = h('input', {type: 'file', accept: '.psd', hidden: true, onchange: async () => {
            const file = input.files?.[0];
            if (!file) return;
            try {
              const before = JSON.parse(JSON.stringify(house()));
              const result = await api.houseStructureRead(state.scene.id, floors[current].plan, house(), file);
              floors[current].house = result.house;
              floors[current].beforeWalls = before;
              render(); keep();
              const counted = result.openings || {};
              toast(t('From your file: {rooms} rooms, {doors} doors, {windows} windows, {glass} glass partitions.', {rooms: result.found, doors: counted.door ?? '–', windows: counted.window ?? '–', glass: counted.glass ?? '–'})
                + (result.missing?.length ? ' ' + t('Not found (draw them): {list}', {list: result.missing.join(', ')}) : ''));
            } catch (error) { fail(error); }
            input.value = '';
          }});
          return h('span', {}, input, h('button', {class: 'plain', type: 'button', title: t('The structure file put right: its walls and limits become this storey\u2019s, its marks the doors, windows and glass, and the rooms are found between them.'), onclick: () => input.click()}, t('Structure put right…')));
        })(),
        // v258 (the user: «I want the 3D walls exactly as the red of the PSD, the rooms do not matter»): the walls built as drawn
        h('button', {class: 'plain', type: 'button', title: t('The walls of the PSD built exactly as they are drawn in red (its doors and windows from its layers), with no rooms found: the furniture comes after'),
          onclick: () => drawnWallsDialog()}, t('Only the PSD\'s walls, as drawn…')),
        floors[current].beforeWalls ? h('button', {class: 'plain', type: 'button', onclick: () => {
          floors[current].house = floors[current].beforeWalls;
          delete floors[current].beforeWalls;
          render(); keep();
        }}, t('Back to Deepy’s rooms')) : null,
        h('span', {class: 'note'}, t('Or drag on the plan: a room’s side moves that wall, the middle moves the room; doors, windows and furniture move too. A piece of furniture: its sides resize it, the white handle past its front turns it (Shift: free), R turns it a quarter.'))) : null);
    const roomRows = house().rooms.map((r, i) => {
      const name = h('input', {type: 'text', value: r.room, style: 'width:11em'});
      name.addEventListener('input', () => { r.room = name.value; draw(); });
      name.addEventListener('change', keep);
      return h('tr', {'data-sel': `room:${i}`, onclick: () => { selected = ['room', i]; draw(); }},
        h('td', {}, name), h('td', {}, num(r.x, (v) => { r.x = v; })), h('td', {}, num(r.z, (v) => { r.z = v; })),
        h('td', {}, num(r.width, (v) => { r.width = v; })), h('td', {}, num(r.depth, (v) => { r.depth = v; })),
        // v122: open to the sky (a patio, a terrace, a balcony): a low wall round it, no ceiling
        // v123: what kind of space: indoors, outside (a low wall round it, its ground) or open to the storey below (no floor)
        h('td', {}, h('select', {title: t('Outside: a patio, a terrace or a balcony (a low wall round it)'), onchange: (event) => {
          const value = event.target.value; r.outdoor = value === 'outdoor'; r.void = value === 'void'; keep(); render(); }},
          [['', t('Indoors')], ['outdoor', t('Outside')], ['void', t('Open to below')]].map(([key, label]) => h('option', {value: key, selected: key === (r.void ? 'void' : r.outdoor ? 'outdoor' : '')}, label)))),
        // v124: its floor's level (a few steps up or down) and a sloped roof over it (an attic)
        h('td', {}, num(r.floor_level || 0, (v) => { r.floor_level = v; })),
        h('td', {}, h('select', {onchange: (event) => {
          const [roof, side] = event.target.value.split('-');
          delete r.roof; delete r.ridge; delete r.low;
          if (roof === 'gable') Object.assign(r, {roof, ridge: side});
          if (roof === 'shed') Object.assign(r, {roof, low: side});
          keep(); }},
          [['', t('Flat')], ['gable-x', t('Two slopes, ridge ↔')], ['gable-z', t('Two slopes, ridge ↕')], ['shed-up', t('One slope, low ↑')], ['shed-down', t('One slope, low ↓')],
           ['shed-left', t('One slope, low ←')], ['shed-right', t('One slope, low →')]].map(([key, label]) => h('option', {value: key,
            selected: key === (r.roof === 'gable' ? `gable-${r.ridge || 'x'}` : r.roof === 'shed' ? `shed-${r.low || 'up'}` : '')}, label)))),
        // v145: its sides open where the plan draws no wall (dashed in blue-green), or all its walls built
        h('td', {}, (r.open || []).length ? h('label', {class: 'check', title: t('Where the plan draws no wall along this room (dashed blue-green), no wall is built. Untick it to build all its walls.')},
          h('input', {type: 'checkbox', checked: !r.keep_walls, onchange: (event) => { if (event.target.checked) delete r.keep_walls; else r.keep_walls = true; draw(); keep(); }}),
          t('{count} open', {count: r.open.length})) : ''),
        h('td', {}, r.outdoor ? h('select', {onchange: (event) => { r.ground = event.target.value; keep(); }},
          [['', t('Paving')], ['grass', t('Grass')], ['deck', t('Deck')], ['gravel', t('Gravel')], ['sand', t('Sand')], ['water', t('Water')]].map(([key, label]) => h('option', {value: key, selected: key === (r.ground === 'paving' ? '' : r.ground || '')}, label))) : ''),
        h('td', {style: 'white-space:nowrap'},
          // v169: a room that is not one rectangle (an L, the wardrobe bay of a bedroom): another part of it, one space with it
          h('button', {class: 'plain small', type: 'button', title: t('Add a part to this room: for a room that is not one rectangle (an L, a bay). Drag it into place on the plan; it is one space with the room.'),
            onclick: (event) => {
              event.stopPropagation();
              const rooms = house().rooms;
              const base = r.room.replace(/ \(\d+\)$/, '');
              let n = 2;
              while (rooms.some((other) => other.room === `${base} (${n})`)) n += 1;
              const part = {room: `${base} (${n})`, x: r.x + r.width, z: r.z, width: 1, depth: r.depth, ...(r.outdoor ? {outdoor: r.outdoor} : {})};
              rooms.push(part);
              (house().joins ||= []).push({a: r.room, b: part.room, open: true});
              selected = ['room', rooms.length - 1];
              render(); keep();
            }}, t('+ Part')),
          // v173: the stairs here: a flight filling this room, climbing along its long side (the «Front» tool turns it, its sides size it)
          h('button', {class: 'plain small', type: 'button', title: t('A flight of stairs filling this room, climbing along its long side. With the «Front» tool click the end it climbs to; drag its sides to its real size. For stairs that turn (a U), draw each flight with «Draw a box» and make it «Stairs going up».'),
            onclick: (event) => {
              event.stopPropagation();
              const items = (house().items ||= []);
              const margin = 0.05;
              items.push({what: t('Stairs'), shape: 'stairs', x: r.x + margin, z: r.z + margin, width: Math.max(0.6, r.width - 2 * margin),
                depth: Math.max(0.6, r.depth - 2 * margin), faces: r.depth >= r.width ? 'up' : 'right', faced: true, spin: 0});
              selected = ['item', items.length - 1];
              render(); keep();
              toast(t('Stairs put in {room}: with «Front», click the end they climb to.', {room: r.room}));
            }}, t('Stairs')),
          h('button', {class: 'plain small danger', type: 'button', onclick: (event) => { event.stopPropagation(); house().rooms.splice(i, 1); selected = null; render(); keep(); }}, '✕')));
    });
    const openingRows = house().openings.map((o, i) => {
      // v209: a glass partition too (from the floor to the ceiling, big panes in black steel), chosen here before the house is built
      const glassy = o.kind === 'glass' || o.glass === true;
      const kind = h('select', {onchange: (event) => {
        const value = event.target.value;
        if (value === 'glass') Object.assign(o, {kind: 'glass', glass: true});
        else { o.kind = value; if (glassy) { delete o.glass; delete o.sill; delete o.top; delete o.panes; } }
        render(); keep();
      }}, [['door', t('Door')], ['passage', t('Opening without a door')], ['window', t('Window')], ['glass', t('Glass partition')]]
        .map(([key, label]) => h('option', {value: key, selected: key === 'glass' ? glassy : !glassy && key === o.kind}, label)));
      // v169: a door left open (its leaf turned into the room) or shut
      const open = o.kind === 'door' ? h('input', {type: 'checkbox', checked: Boolean(o.open), title: t('Built open: its leaf turned into the room'),
        onclick: (event) => event.stopPropagation(), onchange: (event) => { o.open = event.target.checked; keep(); }}) : '';
      return h('tr', {'data-sel': `opening:${i}`, onclick: () => { selected = ['opening', i]; draw(); }},
        h('td', {}, kind), h('td', {}, num(o.x, (v) => { o.x = v; })), h('td', {}, num(o.z, (v) => { o.z = v; })), h('td', {}, num(o.width, (v) => { o.width = v; })),
        h('td', {}, open),
        h('td', {}, h('button', {class: 'plain small danger', type: 'button', onclick: (event) => { event.stopPropagation(); house().openings.splice(i, 1); selected = null; render(); keep(); }}, '✕')));
    });
    const itemRows = house().items.map((item, i) => {
      const what = h('input', {type: 'text', value: item.what, style: 'width:10em'});
      what.addEventListener('input', () => { item.what = what.value; });
      what.addEventListener('change', keep);
      const shape = h('select', {onchange: (event) => { item.shape = event.target.value; keep(); }},
        h('option', {value: '', selected: !item.shape}, t('Block')), ...SHAPES.filter((key) => !['door', 'window', 'car'].includes(key)).map((key) => h('option', {value: key, selected: key === item.shape}, SHAPE_LABELS()[key] || key)),
        // v118: a flight going up from this storey (built up to the next floor) and the one from below seen from above (not built)
        h('option', {value: 'stairs', selected: item.shape === 'stairs'}, t('Stairs going up')), h('option', {value: 'stairs_down', selected: item.shape === 'stairs_down'}, t('Stairs going down (not built)')),
        h('option', {value: 'column', selected: item.shape === 'column'}, t('Column')),
        // v123: the garden's things
        ...[['tree', t('Tree')], ['shrub', t('Shrub')], ['hedge', t('Hedge')], ['pool', t('Pool')], ['fence', t('Fence')]].map(([key, label]) => h('option', {value: key, selected: item.shape === key}, label)));
      const faces = h('select', {onchange: (event) => { item.faces = event.target.value; item.faced = true; draw(); keep(); }},
        [['up', '↑'], ['down', '↓'], ['left', '←'], ['right', '→']].map(([key, label]) => h('option', {value: key, selected: key === item.faces}, label)));
      const spin = numberInput(item.spin || 0, (value, final) => { item.spin = Math.max(-45, Math.min(45, value)); draw(); if (final) keep(); }, {step: 5, min: -45, max: 45});
      return h('tr', {'data-sel': `item:${i}`, onclick: () => { selected = ['item', i]; draw(); }},
        h('td', {}, what), h('td', {}, shape), h('td', {}, faces), h('td', {}, spin),
        h('td', {}, num(item.x, (v) => { item.x = v; })), h('td', {}, num(item.z, (v) => { item.z = v; })),
        h('td', {}, num(item.width, (v) => { item.width = v; })), h('td', {}, num(item.depth, (v) => { item.depth = v; })),
        h('td', {}, h('button', {class: 'plain small danger', type: 'button', onclick: (event) => { event.stopPropagation(); house().items.splice(i, 1); selected = null; render(); keep(); }}, '✕')));
    });
    rows.replaceChildren(
      // v169: what the lines on the plan are
      h('p', {class: 'note'}, t('On the plan: an orange side is a wall (built); dashed green or blue-green, no wall (open); a blue dot, a window; an orange dot, a door (a door always stands in a wall, even on an open side).')),
      h('p', {class: 'note'}, t('A turquoise dot is a glass partition, floor to ceiling: put a window with «Window» on the side and choose «Glass partition» in its row; its width is how long the glass runs. On an open side the glass stands there and the rest stays open.')),
      h('p', {class: 'note'}, t('The Photoshop files of the walls and the furniture come when the house is built: then download them in «Walls drawn on the plan» and «Furniture from the plan».')),
      h('h4', {}, t('Rooms')),
      h('table', {class: 'review-table'}, h('tr', {}, ...[t('Room'), 'x (m)', 'z (m)', t('Width (m)'), t('Depth (m)'), t('Space'), t('Level (m)'), t('Ceiling'), t('No wall'), t('Ground'), ''].map((label) => h('th', {}, label))), ...roomRows),
      h('button', {class: 'plain small', type: 'button', onclick: () => { const rooms = house().rooms, last = rooms[rooms.length - 1]; rooms.push({room: t('Room {n}', {n: rooms.length + 1}), x: last ? last.x + last.width + 0.12 : 0, z: last ? last.z : 0, width: 3, depth: 3}); render(); keep(); }}, t('+ Room')),
      ...(() => {  // v117: the rooms that touch: one open space (no wall between them) or apart
        const pairs = pairsOf(house().rooms);
        if (!pairs.length) return [];
        return [h('h4', {}, t('Rooms that touch')),
          h('p', {class: 'note'}, t('Ticked: one open space, no wall between them (dashed green on the plan). Read from the plan: where it draws no wall, they are open.')),
          h('div', {class: 'chips', style: 'flex-wrap:wrap'}, ...pairs.map((pair) => {
            const box = h('input', {type: 'checkbox', checked: Boolean(joinOf(pair)?.open), onchange: (event) => {
              const join = joinOf(pair);
              if (join) join.open = event.target.checked; else house().joins.push({a: pair.a, b: pair.b, open: event.target.checked});
              draw(); keep();
            }});
            return h('label', {class: 'check', style: 'margin-right:14px'}, box, ` ${pair.a} ↔ ${pair.b}`);
          }))];
      })(),
      h('h4', {}, t('Doors and windows')),
      h('table', {class: 'review-table'}, h('tr', {}, ...[t('What'), 'x (m)', 'z (m)', t('Width (m)'), t('Open'), ''].map((label) => h('th', {}, label))), ...openingRows),
      h('button', {class: 'plain small', type: 'button', onclick: () => { house().openings.push({kind: 'door', x: 0, z: 0, width: 0.8}); render(); keep(); }}, t('+ Door or window')),
      h('h4', {}, t('Furniture')),
      h('table', {class: 'review-table'}, h('tr', {}, ...[t('What'), t('Shape'), t('Facing'), t('Turn (°)'), 'x (m)', 'z (m)', t('Width (m)'), t('Depth (m)'), ''].map((label) => h('th', {}, label))), ...itemRows),
      h('button', {class: 'plain small', type: 'button', onclick: () => { house().items.push({what: t('Thing'), shape: '', faces: 'down', x: 0.5, z: 0.5, width: 0.8, depth: 0.6}); render(); keep(); }}, t('+ Piece of furniture')));
    draw();
  };
  const notesBox = h('textarea', {rows: 2, class: 'field', style: 'min-height:54px', placeholder: t('Notes for Deepy (to read the plans again: choose them again in «A house from its plans»)')}, params.notes || '');
  const send = async () => {
    const levels = floors.map((floor) => floor.level);
    if (new Set(levels).size !== levels.length) { toast(t('Two plans are on the same storey: choose another storey for one of them.'), 'error'); return; }
    if (floors.some((floor) => !floor.house.rooms.length)) { toast(t('The house has no rooms.'), 'error'); return; }
    try {
      const job = await api.houseFromPlan(state.scene.id, {notes: notesBox.value, language: LANGUAGE, look_only: '0', floors: JSON.stringify(floors)});
      built = true;
      closeDialog();
      state.jobs.push(job);
      showBusy(job);
      pollJobs();
    } catch (error) { fail(error); }
  };
  // v146: after the first pass (walls and rooms), the furniture is read into the rooms as they are now
  const readFurniture = async () => {
    const levels = floors.map((floor) => floor.level);
    if (new Set(levels).size !== levels.length) { toast(t('Two plans are on the same storey: choose another storey for one of them.'), 'error'); return; }
    if (floors.some((floor) => !floor.house.rooms.length)) { toast(t('The house has no rooms.'), 'error'); return; }
    if (!state.status?.deepy?.available) { toast(state.status?.deepy?.reason || t('Deepy is not available.'), 'error'); return; }
    try {
      keep();
      const job = await api.houseFurniture(state.scene.id, {floors: JSON.stringify(floors), notes: notesBox.value, language: LANGUAGE,
        legend: params.legend === false ? '0' : '1', lines: params.lines === false ? '0' : '1', furniture: params.furniture === false ? '0' : '1'});
      state.houseParams = {...params, notes: notesBox.value, phase: 'furniture'};
      closeDialog();
      state.jobs.push(job);
      showBusy(job);
      pollJobs();
    } catch (error) { fail(error); }
  };
  const firstPass = params.phase === 'rooms';
  const dialog = openDialog(h('h3', {}, params.trace ? t('Trace the plan') : firstPass ? t('The house Deepy read: walls and rooms') : t('The house Deepy read')),
    params.trace ? h('p', {class: 'note', style: 'color:var(--tape)'}, t('1. «Scale»: click both ends of a wall you know and write its length. 2. «Lines»: go round each room corner by corner along its walls and back to the first corner: that is the room, in its exact shape; write its name in the list. 3. «Door» and «Window»: click on the walls. 4. «Build it without furniture» to see it in 3D; the furniture can be read afterwards.'))
      : firstPass ? h('p', {class: 'note', style: 'color:var(--tape)'}, t('First pass: only the walls, the rooms, the doors, the windows and the stairs. Put them right here; then «The rooms are right: read the furniture» reads the furniture into them (or build the house without it).')) : null,
    h('p', {class: 'note'}, t('Each room is its inside rectangle, in metres from the plan’s top-left corner (x to the right, z downwards); each door or window is the point in its middle, on the wall. Click a row to see it drawn. Rooms that share a wall are a wall’s thickness apart (12 cm); closer ones are joined.')),
    h('p', {class: 'note'}, t('Over the plan, in orange, the rooms as they will be built: where an outline does not follow the plan, its numbers are wrong.')),
    tabs,
    h('div', {class: 'actions', style: 'margin:4px 0;align-items:center;flex-wrap:wrap'}, ...toolButtons, toolHint),
    // v149 (the user's idea): the plan on the left stays in view; the drawing, the tables and the notes scroll on the right
    h('div', {class: 'house-review'}, h('div', {class: 'house-review-plan'}, planBar, planView),
      h('div', {class: 'house-review-side'}, canvas, heightBox, rows, notesBox)),
    h('div', {class: 'buttons'}, h('button', {class: 'plain', onclick: closeDialog}, t('Cancel')),
      firstPass ? h('button', {class: params.trace ? 'primary' : 'plain', onclick: send}, t('Build it without furniture')) : null,
      firstPass ? h('button', {class: 'primary', onclick: readFurniture}, t('The rooms are right: read the furniture'))
        : h('button', {class: 'primary', onclick: send}, floors.length > 1 ? t('Build the whole house') : t('Build the house'))));
  dialog.classList.add('wide', 'widest');
  if (planBig) { dialog.classList.add('full'); dialog.querySelector('.house-review')?.classList.add('plan-big'); }
  dialog.addEventListener('close', () => {  // v178: Space no longer moves the plan once the review is shut
    dialog.classList.remove('full');
    document.removeEventListener('keydown', spaceKey, true);
    document.removeEventListener('keyup', spaceKey, true);
  }, {once: true});
  dialog.dataset.sticky = '1';
  const stay = (event) => event.preventDefault();
  dialog.addEventListener('cancel', stay);
  render();
  keep();
  // v138: Delete (or Backspace) removes what is chosen on the plan or in the lists: a piece, a door or window, a room
  const onDelete = (event) => {
    if (!['Delete', 'Backspace'].includes(event.key) || !selected) return;
    const target = event.target;
    if (target && (['INPUT', 'TEXTAREA', 'SELECT'].includes(target.tagName) || target.isContentEditable)) return;  // typing: as it is
    const list = {item: house().items, opening: house().openings, room: house().rooms}[selected[0]];
    if (!list || !list[selected[1]]) return;
    event.preventDefault();
    event.stopPropagation();
    list.splice(selected[1], 1);
    selected = null;
    render();
    keep();
  };
  document.addEventListener('keydown', onDelete, true);
  dialog.addEventListener('close', () => {
    keep();
    dialog.classList.remove('wide', 'widest');
    delete dialog.dataset.sticky;
    dialog.removeEventListener('cancel', stay);
    document.removeEventListener('keydown', onDelete, true);
  }, {once: true});
}

// v116: a room of the house completed from its real photos, one room at a time (the user's idea). Deepy lists what each photo shows; the
// plugin matches it to the room's pieces of the same kind and proposes the ones it lacks; the user keeps what is right.
function furnishDialog(room) {
  const photos = h('input', {type: 'file', accept: 'image/*', multiple: true});
  const notes = h('textarea', {rows: 2, placeholder: t('Optional: what Deepy should know (the sofa is dark green velvet…)')});
  openDialog(h('h3', {}, t('Photos of {room}', {room})),
    h('p', {class: 'note'}, t('Up to 8 real photos of this room, from different sides. Deepy lists what each one shows; each piece the room already has takes its description and is marked on a photo (for its close-up, its picture alone and its colours), and the ones it lacks are proposed as new. You choose what to keep before anything changes.')),
    fieldRow(t('Photos'), photos), fieldRow(t('Notes'), notes),
    h('div', {class: 'buttons'}, h('button', {class: 'plain', onclick: closeDialog}, t('Cancel')), h('button', {class: 'primary', onclick: async () => {
      if (!photos.files.length) { toast(t('Add photos of the room first.'), 'error'); return; }
      if (!state.status?.deepy?.available) { toast(state.status?.deepy?.reason || t('Deepy is not available.'), 'error'); return; }
      try {
        await save();
        const job = await api.furnish(state.scene.id, {room, notes: notes.value, photos: [...photos.files].slice(0, 8)});
        closeDialog();
        state.jobs.push(job);
        showBusy(job);
        pollJobs();
      } catch (error) { fail(error); }
    }}, t('Look at the photos'))));
}

// v172: a drawn outline without its little steps (shorter than «least» metres): the step goes, the line after it is put back on the
// line before it, and corners in a straight line go
function withoutJogs(points, least = 0.25) {
  let p = points.map((point) => point.slice());
  const same = (a, b) => Math.abs(a - b) < 1e-6;
  const tidy = () => {  // no repeated corners, no corner in the middle of a straight line
    p = p.filter((point, i) => { const q = p[(i + p.length - 1) % p.length]; return !(same(point[0], q[0]) && same(point[1], q[1])); });
    p = p.filter((point, i) => {
      const a = p[(i + p.length - 1) % p.length], b = p[(i + 1) % p.length];
      return !((same(a[0], point[0]) && same(point[0], b[0])) || (same(a[1], point[1]) && same(point[1], b[1])));
    });
  };
  tidy();
  for (let guard = 0; guard < 100 && p.length > 4; guard += 1) {
    const i = p.findIndex((point, k) => { const q = p[(k + 1) % p.length]; return Math.hypot(q[0] - point[0], q[1] - point[1]) < least; });
    if (i < 0) break;
    const b = p[i], c = p[(i + 1) % p.length], d = p[(i + 2) % p.length];
    if (same(b[0], c[0])) { c[1] = b[1]; d[1] = b[1]; } else { c[0] = b[0]; d[0] = b[0]; }  // the line after the step onto the one before
    tidy();
  }
  return p;
}

// v171: a shape drawn with straight lines across and up and down, cut into as few rectangles as it takes (largest strips first)
function rectanglesOf(points) {
  const xs = [...new Set(points.map((p) => p[0]))].sort((a, b) => a - b);
  const zs = [...new Set(points.map((p) => p[1]))].sort((a, b) => a - b);
  const inside = (x, z) => {  // even-odd rule
    let hit = false;
    for (let i = 0, j = points.length - 1; i < points.length; j = i, i += 1) {
      const [xi, zi] = points[i], [xj, zj] = points[j];
      if ((zi > z) !== (zj > z) && x < (xj - xi) * (z - zi) / (zj - zi) + xi) hit = !hit;
    }
    return hit;
  };
  const cell = zs.slice(0, -1).map((z0, j) => xs.slice(0, -1).map((x0, i) => inside((x0 + xs[i + 1]) / 2, (z0 + zs[j + 1]) / 2)));
  const used = cell.map((row) => row.map(() => false));
  const rects = [];
  for (let j = 0; j < cell.length; j += 1) {
    for (let i = 0; i < cell[j].length; i += 1) {
      if (!cell[j][i] || used[j][i]) continue;
      let i1 = i;
      while (i1 + 1 < cell[j].length && cell[j][i1 + 1] && !used[j][i1 + 1]) i1 += 1;
      let j1 = j;
      const rowFree = (row) => { for (let a = i; a <= i1; a += 1) if (!cell[row][a] || used[row][a]) return false; return true; };
      while (j1 + 1 < cell.length && rowFree(j1 + 1)) j1 += 1;
      for (let b = j; b <= j1; b += 1) for (let a = i; a <= i1; a += 1) used[b][a] = true;
      const r = (v) => Math.round(v * 1000) / 1000;
      rects.push({x: r(xs[i]), z: r(zs[j]), width: r(xs[i1 + 1] - xs[i]), depth: r(zs[j1 + 1] - zs[j])});
    }
  }
  return rects.filter((q) => q.width > 0.05 && q.depth > 0.05);
}

// v168: the rooms furnished from the house's real photos, checked one after the other
function furnishChain(results) {
  const queue = (results || []).filter((entry) => entry?.furnish);
  const failed = (results || []).filter((entry) => entry?.error).map((entry) => `${entry.room}: ${entry.error}`);
  if (failed.length) toast(t('Not furnished: {list}', {list: failed.join('; ')}), 'error');
  const next = () => {
    const result = queue.shift();
    if (!result) { toast(t('Every room with photos has been checked.')); return; }
    furnishReviewDialog(result);
    $('#dialog').addEventListener('close', () => setTimeout(next, 400), {once: true});
  };
  next();
}

function furnishReviewDialog(result) {
  // v157: what the server proposes ticked stays ticked; a new piece the room may already have (under another name) comes unticked
  const proposals = (result.proposals || []).map((proposal) => ({...proposal, keep: proposal.keep !== false}));
  // v157: the piece in its photo, large enough to tell: the object itself cut out and enlarged, the whole photo with its box beside it,
  // and either one opens the photo at full size
  const images = new Map();
  const imageOf = (picture) => {
    if (!images.has(picture)) {
      const image = new Image();
      image.src = api.fileUrl(state.scene.id, picture);
      images.set(picture, image);
    }
    return images.get(picture);
  };
  const whenLoaded = (image, draw) => { if (image.complete && image.naturalWidth) draw(); else image.addEventListener('load', draw, {once: true}); };
  const zoom = (proposal) => {
    const image = imageOf(proposal.picture);
    const canvas = h('canvas', {style: 'max-width:94vw;max-height:84vh;border-radius:8px;background:#111;display:block;margin:auto'});
    whenLoaded(image, () => {
      canvas.width = image.naturalWidth;
      canvas.height = image.naturalHeight;
      const c = canvas.getContext('2d');
      c.drawImage(image, 0, 0);
      const [a, b, cc, d] = proposal.box;
      c.strokeStyle = '#f5c328';
      c.lineWidth = Math.max(3, image.naturalWidth / 250);
      c.strokeRect(a * image.naturalWidth, b * image.naturalHeight, (cc - a) * image.naturalWidth, (d - b) * image.naturalHeight);
    });
    // inside the dialog: a modal dialog is drawn over everything outside it
    const layer = h('div', {style: 'position:fixed;inset:0;background:rgba(0,0,0,.82);z-index:1000;display:flex;flex-direction:column;justify-content:center;gap:8px;cursor:zoom-out'},
      canvas, h('div', {style: 'color:#fff;text-align:center'}, `${proposal.name} — ${t('click to close')}`));
    const close = () => { layer.remove(); document.removeEventListener('keydown', onKey, true); };
    const onKey = (event) => { if (event.key === 'Escape') { event.preventDefault(); event.stopPropagation(); close(); } };
    layer.addEventListener('click', close);
    document.addEventListener('keydown', onKey, true);
    $('#dialog').append(layer);
  };
  const crop = (proposal) => {
    const canvas = h('canvas', {width: 170, height: 170, title: t('Click to see the whole photo'), style: 'border-radius:6px;background:#111;cursor:zoom-in'});
    const image = imageOf(proposal.picture);
    whenLoaded(image, () => {
      const c = canvas.getContext('2d'), W = image.naturalWidth, H = image.naturalHeight;
      const [a, b, cc, d] = proposal.box;
      // the object with a little of what is around it
      const pad = 0.12, x0 = Math.max(0, (a - (cc - a) * pad) * W), y0 = Math.max(0, (b - (d - b) * pad) * H);
      const x1 = Math.min(W, (cc + (cc - a) * pad) * W), y1 = Math.min(H, (d + (d - b) * pad) * H);
      const scale = Math.min(170 / (x1 - x0), 170 / (y1 - y0)), w = (x1 - x0) * scale, hh = (y1 - y0) * scale;
      c.drawImage(image, x0, y0, x1 - x0, y1 - y0, (170 - w) / 2, (170 - hh) / 2, w, hh);
    });
    canvas.addEventListener('click', () => zoom(proposal));
    return canvas;
  };
  const thumb = (proposal) => {
    const canvas = h('canvas', {width: 250, height: 170, title: t('Click to see the whole photo'), style: 'border-radius:6px;background:#111;cursor:zoom-in'});
    const image = imageOf(proposal.picture);
    whenLoaded(image, () => {
      const c = canvas.getContext('2d'), scale = Math.min(250 / image.naturalWidth, 170 / image.naturalHeight);
      const w = image.naturalWidth * scale, hh = image.naturalHeight * scale, x0 = (250 - w) / 2, y0 = (170 - hh) / 2;
      c.drawImage(image, x0, y0, w, hh);
      const [a, b, cc, d] = proposal.box;
      c.strokeStyle = '#f5c328';
      c.lineWidth = 3;
      c.strokeRect(x0 + a * w, y0 + b * hh, (cc - a) * w, (d - b) * hh);
    });
    canvas.addEventListener('click', () => zoom(proposal));
    return canvas;
  };
  const rows = proposals.map((proposal) => {
    const keep = h('input', {type: 'checkbox', checked: proposal.keep, onchange: (event) => { proposal.keep = event.target.checked; }});
    const text = h('input', {type: 'text', value: proposal.description, style: 'width:100%'});
    text.addEventListener('input', () => { proposal.description = text.value; });
    const labels = {...SHAPE_LABELS(), pool: t('Pool'), tree: t('Tree'), shrub: t('Shrub'), other: t('Something else (make its model)')};  // v159: a garden's things too
    const kind = proposal.action === 'update' && proposal.was && proposal.was !== proposal.shape
      ? t('{was} → {now}', {was: labels[proposal.was] || proposal.was, now: labels[proposal.shape] || proposal.shape})
      : labels[proposal.shape] || proposal.shape;
    return h('div', {style: 'display:grid;grid-template-columns:auto 170px 250px 1fr;gap:10px;align-items:center;margin:10px 0'},
      keep, crop(proposal), thumb(proposal),
      h('div', {}, h('strong', {}, proposal.action === 'update' ? t('{name}: takes this look', {name: proposal.name}) : t('New: {name}', {name: proposal.name})),
        h('div', {class: 'muted small'}, kind), text));
  });
  const unseen = (result.unseen || []).map((entry) => entry.name).filter(Boolean);
  openDialog(h('h3', {}, t('What the photos of {room} show', {room: result.room})),
    h('p', {class: 'note'}, t('Untick what is wrong. The pieces already in the room keep their place and only take their look; only what the room lacks is added, in a free spot against a wall (move it if needed). A new piece comes unticked when the room has pieces the photos did not match: it may be one of them. Click a picture to see it large.')),
    proposals.length ? h('div', {}, ...rows) : h('p', {}, t('Deepy saw nothing it could tell in these photos.')),
    unseen.length ? h('p', {class: 'note'}, t('Not seen in the photos (left as they are): {names}', {names: unseen.join(', ')})) : null,
    result.pool_room ? h('p', {class: 'note'}, t('The pool in the photos is «{room}», already there: not added again.', {room: result.pool_room})) : null,
    h('div', {class: 'buttons'}, h('button', {class: 'plain', onclick: closeDialog}, t('Cancel')), h('button', {class: 'primary', onclick: async () => {
      try {
        await save();
        const done = await api.furnishApply(state.scene.id, result.room, proposals.filter((proposal) => proposal.keep));
        closeDialog();
        const fresh = await api.scene(state.scene.id);
        adoptServerScene(fresh.scene);
        renderAll();
        toast(t('{updated} pieces took their look and {added} were added.', {updated: done.updated, added: done.added}));
      } catch (error) { fail(error); }
    }}, t('Keep the ticked ones'))));
  $('#dialog').classList.add('wide');
  $('#dialog').addEventListener('close', () => $('#dialog').classList.remove('wide'), {once: true});
}

// Frames ------------------------------------------------------------------------------------------------------------------------------------

async function captureFrame() {
  if (!state.scene) return;
  const camera = state.view === 'editor' ? freeViewCamera() : activeCaptureCamera();
  if (!camera) { toast(t('Add a camera first: frames are captured from a shot camera.'), 'error'); return; }
  const button = $('#capture');
  button.disabled = true;
  try {
    const {clay, depth, mask, ids, idsLegend, figures, place, solos} = await stage.capture(camera.id);
    const viewport = $('#viewport');
    const flash = h('div', {class: 'flash'});
    viewport.append(flash);
    setTimeout(() => flash.remove(), 400);
    const count = state.frames.filter((frame) => frame.camera === camera.id).length + 1;
    await save();  // v66: the set saved first, so the frame's snapshot has the camera (the free view's moves with every capture) where it was
    const frame = await api.capture(state.scene.id, clay, depth, mask, {camera: camera.id, camera_name: camera.name, camera_data: JSON.parse(JSON.stringify(camera)),
      label: t('{camera}, frame {count}', {camera: camera.name, count}), figures, ids_legend: idsLegend, solos: solos.map((one) => one.id), statues: solos.filter((one) => one.statue).map((one) => one.id)}, ids, place, solos.map((one) => one.blob), solos.filter((one) => one.statue).map((one) => one.statue));
    state.frames.push(frame);
    renderFrames();
  } catch (error) { fail(error); } finally { button.disabled = false; }
}

function renderFrames() {
  const strip = $('#frames');
  strip.replaceChildren();
  if (!state.scene) return;
  if (!state.frames.length) {
    strip.append(h('div', {class: 'frames-empty'}, t('Frames you capture from a shot camera appear here. Make them realistic, then send them to a Showrunner shot as its start or end picture.')));
    return;
  }
  for (const frame of [...state.frames].reverse()) {
    const real = frame.realistic?.[frame.realistic.length - 1];
    const src = api.fileUrl(state.scene.id, real || frame.clay);
    const working = state.jobs.some((job) => job.kind === 'realistic' && ['queued', 'running'].includes(job.status) && job.label.endsWith(frame.label || frame.camera_name || 'frame'));
    strip.append(h('div', {class: 'frame'},
      h('div', {class: 'pics'},
        h('img', {src, alt: real ? t('Realistic picture of {label}', {label: frame.label}) : t('Clay frame {label}', {label: frame.label}), onclick: () => compareDialog(frame)}),
        h('span', {class: `tag${real ? ' real' : ''}`}, real && drawnAs(frame, real) && drawnAs(frame, real) !== 'film' ? t('Drawing') : real ? (frame.realistic.length > 1 ? t('Realistic {count}', {count: frame.realistic.length}) : t('Realistic')) : t('Clay'))),
      h('div', {class: 'meta'},
        h('span', {class: 'label', title: frame.label}, frame.label),
        h('button', {disabled: working, title: t('Make a realistic picture of this frame'), onclick: () => realisticDialog(frame)}, working ? t('Painting…') : t('Realistic')),
        h('button', {disabled: working, title: t('This frame in a style, with fixed characters: anime, comic, watercolour, or like a film'), onclick: () => drawDialog(frame)}, t('Style')),
        h('button', {title: t('Send to the Showrunner shot as its start or end picture'), onclick: (event) => sendMenu(event, frame)}, t('Send')),
        h('button', {title: t('More'), onclick: (event) => frameMenu(event, frame)}, '…'))));
  }
}

function popover(anchor, items) {
  document.querySelector('.popover')?.remove();
  const rect = anchor.getBoundingClientRect();
  const menu = h('div', {class: 'popover', style: `position:fixed;left:${Math.min(rect.left, window.innerWidth - 220)}px;bottom:${window.innerHeight - rect.top + 6}px;z-index:30;display:flex;flex-direction:column;min-width:200px;padding:4px;background:#36322d;border:1px solid #4b453d;border-radius:4px;box-shadow:0 8px 22px rgba(0,0,0,.4)`},
    items.map(([label, action, disabled]) => h('button', {class: 'plain', style: 'border:0;text-align:left;background:none', disabled, onclick: () => { menu.remove(); action(); }}, label)));
  // An open dialog sits in the browser's top layer: a menu for it must live inside it, or it would be hidden underneath.
  ($('#dialog').open ? $('#dialog') : document.body).append(menu);
  setTimeout(() => document.addEventListener('click', function away(event) { if (!menu.contains(event.target)) { menu.remove(); document.removeEventListener('click', away); } }), 0);
}

function frameMenu(event, frame) {
  popover(event.currentTarget, [
    [t('Compare clay and realistic'), () => compareDialog(frame)],
    [t('A moving shot from this frame…'), () => filmDialog(frame.id)],
    [t('Put the set back as in this frame'), () => restoreFrame(frame)],
    [t('Download the clay frame'), () => download(frame.clay)],
    [t('Download the depth map'), () => download(frame.depth), !frame.depth],
    [t('Download the realistic picture'), () => download(frame.realistic?.[frame.realistic.length - 1]), !frame.realistic?.length],
    [t('Delete this frame'), () => deleteFrame(frame)],
  ]);
}

// v306 (from the article the user shared: look for what is wrong): the shot checked before it is made realistic (stage.reviewShot)
const JOINT_WORDS = () => ({head: t('the head'), l_wrist: t('the left hand'), r_wrist: t('the right hand'), l_elbow: t('the left elbow'), r_elbow: t('the right elbow'),
  l_knee: t('the left knee'), r_knee: t('the right knee'), l_ankle: t('the left foot'), r_ankle: t('the right foot')});
function issueText(issue) {
  const who = issue.name;
  switch (issue.kind) {
    case 'floats': return t('{who} floats {cm} cm above what is under it', {who, cm: issue.cm});
    case 'sinks': return t('{who} sinks {cm} cm into what is under it', {who, cm: issue.cm});
    case 'inside': return t('{who}: {part} goes into «{object}»', {who, part: JOINT_WORDS()[issue.joint] || issue.joint, object: issue.object});
    case 'head_cut': return t('{who}: the top of the frame cuts the head', {who});
    case 'cut_knees': return t('{who}: the bottom of the frame cuts at the knees (frame a little higher or lower)', {who});
    case 'cut_ankles': return t('{who}: the bottom of the frame cuts at the ankles (show the feet or frame higher)', {who});
    case 'half_out': return t('{who} is half out of the frame at one side', {who});
    case 'hidden': return t('{who}: the head is hidden behind «{object}»', {who, object: issue.object || t('something')});
    default: return who;
  }
}

async function shotCheckDialog(camera) {
  const issues = stage.reviewShot(camera.id);
  let shot = '';
  try {
    const clay = (await stage.capture(camera.id, 960)).clay;
    shot = clay instanceof Blob ? URL.createObjectURL(clay) : clay;
  } catch (error) { console.warn('Previs 3D: the shot could not be drawn', error); }
  const inside = (value) => Math.min(0.97, Math.max(0.03, value));  // a mark of something out of the frame stays at its edge
  const marks = h('div', {style: 'position:absolute;inset:0;pointer-events:none'}, ...issues.map((issue, index) => h('div', {
    style: `position:absolute;left:calc(${inside(issue.x) * 100}% - 18px);top:calc(${inside(issue.y) * 100}% - 18px);width:36px;height:36px;border:3px solid #ff3b30;border-radius:50%;`
      + 'color:#fff;font:700 13px sans-serif;display:flex;align-items:center;justify-content:center;text-shadow:0 0 3px #000'}, String(index + 1))));
  const picture = shot ? h('div', {style: 'position:relative;margin-bottom:8px'}, h('img', {src: shot, alt: '', style: 'width:100%;display:block;border-radius:6px'}), marks) : null;
  const list = issues.length ? h('ol', {class: 'review-list'}, ...issues.map((issue) => h('li', {}, h('button', {type: 'button', class: 'link', onclick: () => {
    closeDialog();
    if (findObject(issue.id)) select({kind: 'object', id: issue.id});
  }}, issueText(issue))))) : h('p', {class: 'note'}, t('Nothing to fix: every figure stands on something, nothing goes into the furniture and the frame cuts no one badly.'));
  const dialog = openDialog(h('h3', {}, t('Check the shot: {name}', {name: camera.name})), picture, list,
    issues.length ? h('p', {class: 'note'}, t('Click a line to select that figure. Some may be on purpose (a hand resting inside a cushion, a close-up that crops the head).')) : null,
    h('div', {class: 'buttons'}, h('button', {type: 'button', class: 'primary', onclick: closeDialog}, t('Close'))));
  if (shot.startsWith('blob:')) dialog.addEventListener('close', () => URL.revokeObjectURL(shot), {once: true});
}

// v308 (the article: «a badly drawn red circle … give me B with only that changed»): paint over the part to redo, say what is wrong
function fixRegionDialog(frame, version) {
  const picture = h('img', {src: api.fileUrl(state.scene.id, frame.realistic[version]), alt: '', style: 'width:100%;display:block;border-radius:6px;user-select:none', draggable: false});
  const canvas = h('canvas', {style: 'position:absolute;inset:0;width:100%;height:100%;opacity:0.5;cursor:crosshair;touch-action:none'});
  const board = h('div', {style: 'position:relative'}, picture, canvas);
  let brush = 40, erasing = false, drawing = false, painted = false;
  picture.addEventListener('load', () => {
    const scale = Math.min(1, 1600 / Math.max(picture.naturalWidth, picture.naturalHeight));
    canvas.width = Math.round(picture.naturalWidth * scale);
    canvas.height = Math.round(picture.naturalHeight * scale);
  }, {once: true});
  const paint = (event) => {
    const box = canvas.getBoundingClientRect();
    const x = (event.clientX - box.left) * canvas.width / box.width, y = (event.clientY - box.top) * canvas.height / box.height;
    const context = canvas.getContext('2d');
    context.globalCompositeOperation = erasing ? 'destination-out' : 'source-over';
    context.fillStyle = '#ff3b30';
    context.beginPath();
    context.arc(x, y, brush * canvas.width / box.width / 2, 0, Math.PI * 2);
    context.fill();
    if (!erasing) painted = true;
  };
  canvas.addEventListener('pointerdown', (event) => { drawing = true; canvas.setPointerCapture(event.pointerId); paint(event); });
  canvas.addEventListener('pointermove', (event) => { if (drawing) paint(event); });
  canvas.addEventListener('pointerup', () => { drawing = false; });
  const text = h('textarea', {class: 'field', rows: 2, placeholder: t('What is wrong there, or how it should be: «this hand has six fingers», «the painting is a seascape»…')});
  const reference = h('input', {type: 'file', accept: 'image/*'});
  const eraser = h('button', {type: 'button', class: 'plain small', onclick: () => { erasing = !erasing; eraser.classList.toggle('on', erasing); }}, t('Eraser'));
  const go = async (button) => {
    if (!painted) { toast(t('Paint over the part to redo first.'), 'error'); return; }
    if (!text.value.trim()) { toast(t('Say what is wrong there, or how it should be.'), 'error'); return; }
    button.disabled = true;
    // the mask: white where painted, black elsewhere
    const mask = document.createElement('canvas');
    mask.width = canvas.width; mask.height = canvas.height;
    const context = mask.getContext('2d');
    context.fillStyle = '#000'; context.fillRect(0, 0, mask.width, mask.height);
    const pixels = canvas.getContext('2d').getImageData(0, 0, canvas.width, canvas.height);
    const out = context.getImageData(0, 0, mask.width, mask.height);
    for (let i = 3; i < pixels.data.length; i += 4) if (pixels.data[i] > 20) out.data[i - 3] = out.data[i - 2] = out.data[i - 1] = 255;
    context.putImageData(out, 0, 0);
    const blob = await new Promise((resolve) => mask.toBlob(resolve, 'image/png'));
    try {
      const job = await api.fixRegion(state.scene.id, frame.id, version, new File([blob], 'mask.png', {type: 'image/png'}), text.value.trim(), reference.files?.[0] || null);
      state.jobs.push(job); renderJobs(); pollJobs();
      closeDialog();
      toast(t('Redoing only the painted part…'));
      const done = await waitForJob(job.id);
      if (done.status !== 'done') throw new Error(done.error || t('It could not be redone.'));
      const fresh = await api.scene(state.scene.id);
      state.frames = fresh.frames;
      renderFrames();
      compareDialog(state.frames.find((entry) => entry.id === frame.id) || frame);
    } catch (error) { fail(error); button.disabled = false; }
  };
  openDialog(h('h3', {}, t('Fix only this')),
    h('p', {class: 'note'}, t('Paint over the part that is wrong (a little beyond it). Only that part is redone; the rest of the picture stays exactly as it is, and the new version can be compared with the slider.')),
    board,
    h('div', {class: 'row', style: 'gap:10px;align-items:center;flex-wrap:wrap;margin:8px 0'},
      h('span', {class: 'note'}, t('Brush')), h('input', {type: 'range', min: 8, max: 160, value: brush, oninput: (event) => { brush = +event.target.value; }}),
      eraser, h('button', {type: 'button', class: 'plain small', onclick: () => { canvas.getContext('2d').clearRect(0, 0, canvas.width, canvas.height); painted = false; }}, t('Clear'))),
    fieldRow(t('What is wrong'), text),
    fieldRow(t('How it should look (optional)'), reference, t('A photo of the right thing: only how it looks is taken from it')),
    h('div', {class: 'buttons'}, h('button', {type: 'button', class: 'plain', onclick: closeDialog}, t('Cancel')),
      h('button', {type: 'button', class: 'primary', onclick: (event) => go(event.currentTarget)}, t('Redo only this'))));
}

// v307 (the article's «independent reviewer»): a realistic picture compared with its clay by SAM 3 (service.check_realistic)
async function checkRealisticDialog(frame, version) {
  let job;
  try { job = await api.checkRealistic(state.scene.id, frame.id, version); } catch (error) { fail(error); return; }
  state.jobs.push(job); renderJobs(); pollJobs();
  openDialog(h('h3', {}, t('Check it')), h('p', {class: 'note'}, t('SAM 3 looks for the people and the main objects in the realistic picture (the first time it downloads it)…')));
  const done = await waitForJob(job.id);
  if (done.status !== 'done') { closeDialog(); fail(new Error(done.error || t('The check could not be done.'))); return; }
  const result = done.result;
  const words = (issue) => issue.kind === 'missing_person' ? t('{name} is missing or moved', {name: issue.name})
    : issue.kind === 'extra_person' ? t('A person who is not in the set') : t('«{name}» is missing or changed', {name: issue.name});
  const boxes = h('div', {style: 'position:absolute;inset:0;pointer-events:none'}, ...result.issues.map((issue, index) => h('div', {
    style: `position:absolute;left:${issue.box[0] * 100}%;top:${issue.box[1] * 100}%;width:${(issue.box[2] - issue.box[0]) * 100}%;height:${(issue.box[3] - issue.box[1]) * 100}%;`
      + 'border:3px solid #ff3b30;border-radius:4px;color:#fff;font:700 14px sans-serif;text-shadow:0 0 3px #000;padding:2px 5px'}, String(index + 1))));
  openDialog(h('h3', {}, t('Check it')),
    h('div', {style: 'position:relative;margin-bottom:8px'}, h('img', {src: api.fileUrl(state.scene.id, result.picture), alt: '', style: 'width:100%;display:block;border-radius:6px'}), boxes),
    h('p', {class: 'note'}, t('{people} people in the picture, {figures} figures in the set.', {people: result.people, figures: result.figures})),
    result.issues.length ? h('ol', {class: 'review-list'}, ...result.issues.map((issue) => h('li', {}, words(issue))))
      : h('p', {}, t('Everything is there: every figure has its person and every large object is in its place.')),
    result.issues.length ? h('p', {class: 'note'}, t('To fix it: «Make another version», «Review object by object», or «Respect the positions» in «Make it realistic».')) : null,
    h('div', {class: 'buttons'}, h('button', {type: 'button', class: 'primary', onclick: closeDialog}, t('Close'))));
}

// v305 (Storyboarder's idea): every frame on A4 pages, as a PDF to pass round (service.storyboard)
function storyboardDialog() {
  if (!state.scene) return;
  if (!state.frames?.length) { toast(t('Capture some frames first.'), 'error'); return; }
  let which = 'both', columns = 3;
  const chips = (values, get, set) => {
    const row = h('div', {class: 'chips'});
    const draw = () => row.replaceChildren(...values.map(([value, label]) => h('button', {type: 'button', class: get() === value ? 'on' : '', onclick: () => { set(value); draw(); }}, label)));
    draw();
    return row;
  };
  openDialog(h('h3', {}, t('Storyboard')),
    h('p', {class: 'note'}, t('Every frame on A4 pages, in order and numbered, with its shot, lens, camera height, the people in it and the camera’s notes (write them in the camera’s «Shot» and «Notes»).')),
    fieldRow(t('Picture'), chips([['both', t('Realistic, with the clay in a corner')], ['realistic', t('Realistic')], ['clay', t('Clay')]], () => which, (value) => { which = value; })),
    fieldRow(t('Per row'), chips([[2, '2'], [3, '3'], [4, '4']], () => columns, (value) => { columns = value; })),
    h('div', {class: 'buttons'}, h('button', {type: 'button', class: 'plain', onclick: closeDialog}, t('Cancel')),
      h('button', {type: 'button', class: 'primary', onclick: () => {
        const link = h('a', {href: `./api/scenes/${state.scene.id}/storyboard?which=${which}&columns=${columns}&t=${Date.now()}`, download: ''});
        document.body.append(link); link.click(); link.remove(); closeDialog();
        toast(t('Making the storyboard…'));
      }}, t('Download the PDF'))));
}

// v310: the studio's buttons: the thing alone, its room, or (with nothing selected) the whole set. Scans stay out (they are places, not things).
function studioRow(item) {
  const shown = (one) => one.type !== 'scan' && !one.hidden_in_frames;
  const room = String(item?.room || '').trim();
  const inRoom = room ? state.scene.objects.filter((one) => shown(one) && one.room === room && (one.level || 0) === (item.level || 0)) : [];
  return fieldRow(t('Object studio'), h('div', {class: 'actions', style: 'justify-content:flex-start'},
    item ? h('button', {class: 'plain small', type: 'button', onclick: () => studioDialog(item)}, t('Open the studio…')) : null,
    inRoom.length > 1 ? h('button', {class: 'plain small', type: 'button', onclick: () => studioDialog({name: room, items: inRoom})}, t('Its whole room…')) : null,
    item ? null : h('button', {class: 'plain small', type: 'button', onclick: () => studioDialog({name: state.scene.title || t('The set'), items: state.scene.objects.filter(shown)})}, t('The whole set…'))),
  t('Alone on a backdrop: every side and from above; as it is, clay or wireframe; pictures to save'));
}

// v312: a moving shot of the clay (motion.js, stage.film): from a captured frame to another, or a camera move from one frame. It gives a clay
// video and its depth map, which H3 follows to make the realistic one; any other model that takes a guide video can use them too.
const MOVE_LABELS = () => ({still: t('The camera does not move'), in: t('Comes closer'), out: t('Goes back'), left: t('Slides to the left'), right: t('Slides to the right'),
  orbit_left: t('Goes round to the left'), orbit_right: t('Goes round to the right'), up: t('Rises'), pan_left: t('Turns to the left'), pan_right: t('Turns to the right')});

function filmSize(long) {  // the frame's shape in multiples of 16, as large as a 16:9 of this width
  const aspect = {'16:9': 16 / 9, '9:16': 9 / 16, '1:1': 1, '4:3': 4 / 3, '3:4': 3 / 4, '21:9': 21 / 9}[state.scene.aspect] || 16 / 9;
  const area = long * long * 9 / 16;
  const even = (value) => Math.max(64, Math.round(value / 16) * 16);
  return {width: even(Math.sqrt(area * aspect)), height: even(Math.sqrt(area / aspect))};
}

async function filmDialog(firstId = '') {
  if (!state.scene) return;
  const scene = state.scene.id;
  const usable = state.frames.filter((frame) => frame.snapshot?.objects && frameCamera(frame));
  if (!usable.length) { toast(t('Capture a frame first: a moving shot starts from it.'), 'error'); return; }
  const from = usable.find((frame) => frame.id === firstId) || usable[Math.max(0, usable.length - 2)];
  const plan = {slow: 1, via: new Set(), from: from.id, to: usable[usable.length - 1] !== from ? usable[usable.length - 1].id : 'move:in', count: 124, walk: true, amount: 1};
  const canvas = h('canvas', {width: 640, height: 360});
  const status = h('p', {class: 'note'}, t('Press «Preview» to see it move.'));
  const bar = h('progress', {max: 1, value: 0, hidden: true});
  const list = h('div', {});
  let running = 0, closed = false, playing = 0;

  const names = (selected, extra = []) => h('select', {}, extra, usable.map((frame) => h('option', {value: frame.id, selected: frame.id === selected}, frame.label)));
  const start = names(plan.from);
  const end = h('select', {}, h('optgroup', {label: t('To another captured frame')}, usable.map((frame) => h('option', {value: frame.id, selected: frame.id === plan.to}, frame.label))),
    h('optgroup', {label: t('Only the camera moves')}, CAMERA_MOVES.map((move) => h('option', {value: `move:${move}`, selected: plan.to === `move:${move}`}, MOVE_LABELS()[move]))));
  const length = h('select', {onchange: () => { plan.count = +length.value; }}, LENGTHS.map((count) => h('option', {value: count, selected: count === plan.count}, t('{seconds} seconds', {seconds: (count / FPS).toFixed(1)}))));
  const walk = h('input', {type: 'checkbox', checked: true, onchange: () => { plan.walk = walk.checked; }});
  const slow = h('input', {type: 'checkbox', onchange: () => { plan.slow = slow.checked ? 2 : 1; }});
  // the motions of the figures that copy a video (as the figures are now: no new capture is needed after changing their speed)
  const clipsOf = async (list) => {
    const clips = new Map();
    for (const key of list) for (const one of key.objects) if (one.type === 'figure' && one.moves && !clips.has(one.moves)) clips.set(one.moves, await motionClip(one.moves));
    for (const key of list) for (const one of key.objects) if (one.type === 'figure' && one.face_moves && !clips.has(one.face_moves)) clips.set(one.face_moves, await motionClip(one.face_moves));
    return clips;
  };
  const amount = slider(1, 0.3, 2, 0.05, (value) => { plan.amount = value; });
  const amountRow = fieldRow(t('How much'), amount);
  // frames on the way (round a table, through a door), in the order they were captured
  const via = h('div', {class: 'chips'});
  const viaRow = fieldRow(t('Passing by'), via, t('Frames on the way, in the order you captured them: for example, to go round a table'));
  const drawVia = () => {
    const others = plan.to.startsWith('move:') ? [] : usable.filter((frame) => frame.id !== plan.from && frame.id !== plan.to);
    viaRow.hidden = !others.length;
    via.replaceChildren(...others.map((frame) => h('button', {type: 'button', class: plan.via.has(frame.id) ? 'on' : '', 'aria-pressed': String(plan.via.has(frame.id)), onclick: () => {
      if (!plan.via.delete(frame.id)) plan.via.add(frame.id);
      drawVia();
    }}, frame.label)));
  };
  const sync = () => { plan.from = start.value; plan.to = end.value; drawVia(); amountRow.hidden = !plan.to.startsWith('move:') || plan.to === 'move:still'; };
  start.addEventListener('change', sync);
  end.addEventListener('change', sync);
  sync();

  const keys = () => {
    const first = usable.find((frame) => frame.id === plan.from);
    const a = {objects: withMoves(first.snapshot.objects), camera: frameCamera(first)};
    if (plan.to.startsWith('move:')) return {first, last: null, keys: [a, {objects: a.objects, camera: movedCamera(a.camera, plan.to.slice(5), plan.amount)}]};
    const last = usable.find((frame) => frame.id === plan.to);
    if (last === first) return null;
    return {first, last, keys: [a, ...usable.filter((frame) => plan.via.has(frame.id) && frame !== first && frame !== last), last]
      .map((frame) => (frame === a ? a : {objects: withMoves(frame.snapshot.objects), camera: frameCamera(frame)}))};
  };
  const ready = () => {
    const made = keys();
    if (!made) toast(t('Choose two different frames, or a camera move.'), 'error');
    return made;
  };

  const preview = h('button', {class: 'plain', type: 'button', onclick: async () => {
    if (running) { running = 0; return; }
    const made = ready();
    if (!made) return;
    const turn = running = Date.now();
    let path;
    try { path = shotPath(made.keys, plan.count, {walk: plan.walk, slow: plan.slow, clips: await clipsOf(made.keys)}); } catch (error) { running = 0; fail(error); return; }
    const {width, height} = filmSize(480);
    const pictures = [];
    const step = 3;  // eight pictures a second are enough to judge it
    const frames = Array.from({length: Math.ceil(plan.count / step)}, (_, index) => Math.min(plan.count - 1, index * step));
    preview.textContent = t('Stop');
    make.disabled = true;
    bar.hidden = false;
    clearInterval(playing);
    Object.assign(canvas, {width, height});
    const context = canvas.getContext('2d');
    try {
      await stage.film(path, {width, height, frames, depth: false, stopped: () => closed || running !== turn, onFrame: async (index, clay) => {
        const picture = await createImageBitmap(clay);
        pictures.push(picture);
        context.drawImage(picture, 0, 0);
        bar.value = pictures.length / frames.length;
      }});
      let shown = 0;
      if (!closed && pictures.length > 1) playing = setInterval(() => { context.drawImage(pictures[shown], 0, 0); shown = (shown + 1) % pictures.length; }, 1000 * step / FPS);
      status.textContent = t('This is how it moves. If you like it, press «Make the shot».');
    } catch (error) { fail(error); }
    running = 0;
    bar.hidden = true;
    make.disabled = false;
    preview.textContent = t('Preview');
  }}, t('Preview'));

  const make = h('button', {class: 'primary', type: 'button', onclick: async () => {
    if (running) { running = 0; return; }
    const made = ready();
    if (!made) return;
    const turn = running = Date.now();
    let path;
    try { path = shotPath(made.keys, plan.count, {walk: plan.walk, slow: plan.slow, clips: await clipsOf(made.keys)}); } catch (error) { running = 0; fail(error); return; }
    clearInterval(playing);
    preview.disabled = true;
    make.textContent = t('Stop');
    bar.hidden = false;
    let take = null;
    try {
      const a = path.at(0).camera, b = path.at(plan.count - 1).camera;
      take = await api.beginTake(scene, {label: made.last ? `${made.first.label} → ${made.last.label}` : `${made.first.label}: ${MOVE_LABELS()[plan.to.slice(5)]}`, count: plan.count, fps: FPS,
        slow: plan.slow, first: made.first.id, last: made.last?.id || '', camera: moveWords(a, b)});
      let waiting = [], sending = Promise.resolve(), drawn = 0;
      const flush = () => { const files = waiting; waiting = []; if (files.length) sending = sending.then(() => api.takeFrames(scene, take.id, files)); return sending; };
      const {width, height} = filmSize(1280);
      Object.assign(canvas, {width, height});
      const context = canvas.getContext('2d');
      const whole = await stage.film(path, {width, height, stopped: () => closed || running !== turn, onFrame: async (index, clay, depth) => {
        waiting.push(new File([clay], `clay_${index}.jpg`), new File([depth], `depth_${index}.jpg`));
        if (waiting.length >= 24) await flush();
        context.drawImage(await createImageBitmap(clay), 0, 0);
        bar.value = ++drawn / plan.count;
        status.textContent = t('Drawing frame {n} of {count}', {n: drawn, count: plan.count});
      }});
      if (!whole) { await api.removeTake(scene, take.id); status.textContent = t('Stopped.'); }
      else {
        await flush();
        status.textContent = t('Joining the frames…');
        await api.finishTake(scene, take.id);
        status.textContent = t('Done: it is below, with its depth map.');
        await renderTakes();
      }
    } catch (error) {
      fail(error);
      if (take) api.removeTake(scene, take.id).catch(() => {});
    }
    running = 0;
    bar.hidden = true;
    preview.disabled = false;
    make.textContent = t('Make the shot');
  }}, t('Make the shot'));

  const save = (path, name) => h('a', {class: 'plain small', href: api.fileUrl(scene, path), download: name}, t('Download'));
  const renderTakes = async () => {
    let takes = [];
    try { takes = (await api.takes(scene)).takes; } catch (error) { fail(error); }
    list.replaceChildren(...takes.map((take) => h('div', {class: 'take'},
      h('div', {class: 'ref-head'}, h('strong', {}, `${take.label} · ${(take.count / take.fps).toFixed(1)} s${take.slow > 1 ? ` · ${t('slow motion')}` : ''}`), h('button', {class: 'plain small danger', type: 'button', onclick: async () => {
        if (!window.confirm(t('Delete this shot and its videos?'))) return;
        try { await api.removeTake(scene, take.id); await renderTakes(); } catch (error) { fail(error); }
      }}, t('Delete'))),
      h('div', {class: 'take-videos'},
        [...take.videos].reverse().map((video) => h('div', {}, h('video', {src: api.fileUrl(scene, video.path), controls: true, loop: true, preload: 'metadata'}),
          h('div', {class: 'actions'}, h('span', {class: 'note'}, `${t('Realistic')} · ${video.size}`), save(video.path, `${take.id}_realistic.mp4`)))),
        [['clay', t('Clay')], ['depth', t('Depth map')]].filter(([key]) => take[key]).map(([key, label]) => h('div', {}, h('video', {src: api.fileUrl(scene, take[key]), controls: true, loop: true, preload: 'metadata'}),
          h('div', {class: 'actions'}, h('span', {class: 'note'}, label), save(take[key], `${take.id}_${key}.mp4`))))),
      h('div', {class: 'actions'}, h('button', {class: 'plain', type: 'button', onclick: () => realForm(take)}, t('Make it realistic with H3…'))))));
  };

  const realForm = (take) => {
    if (running) { toast(t('Wait for the shot to be drawn, or stop it.')); return; }
    clearInterval(playing);
    const pictureOf = (id) => { const frame = state.frames.find((entry) => entry.id === id); return frame?.realistic?.[frame.realistic.length - 1] || ''; };
    const first = pictureOf(take.first), last = pictureOf(take.last);
    // v316: drawn when its first picture is a drawing. A shot cannot begin as one thing and end as another
    const styleOf = (id, path) => drawnAs(state.frames.find((entry) => entry.id === id), path);
    const firstStyle = first ? styleOf(take.first, first) : last ? styleOf(take.last, last) : '';
    const mixed = Boolean(first && last && styleOf(take.first, first) !== styleOf(take.last, last));
    const look = h('select', {}, [['', t('Realistic')], ...Object.entries(DRAW_STYLES()).filter(([key]) => key !== 'film')].map(([value, label]) => h('option', {value, selected: value === (firstStyle === 'film' ? '' : firstStyle)}, label)));
    const useLast = h('input', {type: 'checkbox', checked: Boolean(last) && !mixed});
    const text = h('textarea', {class: 'field', style: 'min-height:70px', placeholder: t('What happens and how it looks: a woman crosses the kitchen and stops at the window; morning light')});
    text.value = state.scene.prompt || '';
    const sound = h('input', {type: 'text', class: 'field', placeholder: t('Steps on wood, birds outside (optional)')});
    const quality = h('select', {}, h('option', {value: 'fast'}, t('Fast (8 steps)')), h('option', {value: 'full'}, t('Full (20 steps, slower)')));
    const faces = state.scene.objects.some((one) => one.type === 'figure' && one.face_moves);
    const follow = h('select', {}, [['depth', t('The volumes (depth)')], ['lines', t('The fine lines of the clay: close shots, faces that talk')]].map(([value, label]) => h('option', {value, selected: (value === 'lines') === faces}, label)));
    const size = h('select', {}, h('option', {value: '480p'}, t('480p, to try it')), h('option', {value: '720p'}, '720p'));
    let strength = 1;
    openDialog(h('h3', {}, t('Realistic: {label}', {label: take.label})),
      h('p', {class: 'note'}, t('MiniMax H3 follows the depth map of the shot: the camera, the places and the movement are those of the set.')),
      h('div', {class: 'preview-pair'}, first ? h('img', {src: api.fileUrl(scene, first), alt: t('Its first frame')}) : null, last ? h('img', {src: api.fileUrl(scene, last), alt: t('Its last frame')}) : null),
      first ? h('p', {class: 'note'}, t('It starts on the realistic picture of its first frame, and takes its look from it.'))
        : h('p', {class: 'note warning'}, t('Its first frame has no realistic picture yet: the look will come only from the words. Better make that frame realistic first.')),
      last ? h('label', {class: 'check'}, useLast, t('End on the realistic picture of its last frame')) : null,
      mixed ? h('p', {class: 'note warning'}, t('Its first and last pictures are in different styles: draw or paint both the same way to end on the last one.')) : null,
      fieldRow(t('Style'), look),
      fieldRow(t('What happens'), text), fieldRow(t('Sound'), sound), fieldRow(t('Quality'), quality), fieldRow(t('Size'), size),
      fieldRow(t('What it follows'), follow),
      fieldRow(t('Follow the set'), slider(1, 0.2, 1.5, 0.05, (value) => { strength = value; }), t('Lower: freer shapes. Higher: exactly as in the clay')),
      h('p', {class: 'note'}, t('The first time, WanGP downloads the model (MiniMax H3 Pruned with its control branch).')),
      h('div', {class: 'buttons'}, h('button', {class: 'plain', type: 'button', onclick: () => filmDialog(take.first)}, t('Back to the shots')),
        h('button', {class: 'primary', type: 'button', onclick: async (event) => {
          event.currentTarget.disabled = true;
          try {
            const job = await api.filmTake(scene, take.id, {text: text.value.trim(), sound: sound.value.trim(), first, last: last && useLast.checked ? last : '', strength, quality: quality.value, size: size.value, follow: follow.value, style: look.value});
            state.jobs.push(job);
            closeDialog();
            renderJobs();
            pollJobs();
          } catch (error) { fail(error); event.target.disabled = false; }
        }}, t('Make it realistic'))));
  };

  const dialog = openDialog(h('h3', {}, t('Moving shot')),
    h('div', {class: 'film'}, h('div', {class: 'film-view'}, canvas, bar, status),
      h('div', {class: 'film-controls'},
        fieldRow(t('From'), start), viaRow, fieldRow(t('To'), end), amountRow, fieldRow(t('Length'), length),
        h('label', {class: 'check'}, walk, t('Whoever changes place walks there')),
        h('label', {class: 'check', title: t('Filmed at half speed and brought to its own by the realistic step: a shot of 5 seconds gives 2.5. Quick arms and legs come out whole')}, slow, t('Quick action: film it in slow motion')),
        h('p', {class: 'note'}, t('For people to move, capture a frame, change where they are and their pose, and capture another. The camera also goes from one frame’s to the other’s.')),
        h('div', {class: 'actions'}, preview, make))),
    list, h('div', {class: 'buttons'}, h('button', {class: 'plain', type: 'button', onclick: closeDialog}, t('Close'))));
  dialog.addEventListener('close', () => { closed = true; clearInterval(playing); }, {once: true});
  await renderTakes();
}

// A captured frame's objects, with the video motions its figures have now
function withMoves(objects) {
  const now = new Map(state.scene.objects.map((item) => [item.id, item]));
  return objects.map((item) => {
    const own = item.type === 'figure' && now.get(item.id);
    if (!own || (!own.moves && !item.moves && !own.face_moves && !item.face_moves)) return item;
    const face = own.face_moves ? {human: own.human, gnm: own.gnm, model: own.model, outfit: own.outfit || item.outfit} : {};
    return {...item, ...face, ...Object.fromEntries(['moves', 'moves_length', 'moves_from', 'moves_to', 'moves_speed', 'moves_loop', 'moves_travel', 'face_moves', 'face_moves_length', 'face_moves_from', 'face_moves_strength', 'face_moves_head', 'face_moves_body'].map((key) => [key, own[key]]))};
  });
}

// The camera a frame was captured from, as it was then
function frameCamera(frame) {
  const camera = frame.camera_data || (frame.snapshot?.cameras || []).find((entry) => entry.id === frame.camera);
  return camera?.position && camera?.target ? {...camera, lens: Number(camera.lens) || 35} : null;
}

// v300 (the user, after PortraitOrbit and Dessindai): the portrait studio of one figure (studio.js)
// v310: with a thing, or several ({name, items}: a room, the whole set), the same studio at their size
function studioDialog(item) {
  const several = item.items;
  const thing = Boolean(several) || item.type !== 'figure';
  const entries = (several || [item]).map((one) => ({data: one, node: stage.objects.get(one.id)?.node})).filter((entry) => entry.node);
  if (!entries.length) { toast(thing ? t('There is nothing here to show in the studio.') : t('This figure is not in the set yet.'), 'error'); return; }
  const over = several ? entries.filter((entry) => overhead(entry.data)).map((entry) => entry.node) : [];
  const host = h('div', {class: thing ? 'studio-view thing' : 'studio-view'});
  const studio = new Studio(host, several ? entries.map((entry) => entry.node) : entries[0].node, {width: 640, height: 800, thing, over});
  if (thing) studio.set({format: 'landscape', turn: 0, noRoof: false, lens: 50, view: several ? 'aerial' : 'three_quarter', ...(over.length && over.length < entries.length ? {noRoof: true} : {})});
  const VIEW_LABELS = thing ? {front: t('Front view'), three_quarter: t('¾ right'), profile: t('Right side'), back: t('Back view'), three_quarter_left: t('¾ left'), profile_left: t('Left side'), aerial: t('From above, at an angle'), top: t('From above')} : {front: t('Front view'), three_quarter: t('¾ right'), profile: t('Profile right'), back: t('Back view'), three_quarter_left: t('¾ left'), profile_left: t('Profile left')};
  const MODE_LABELS = {real: t('As it is'), clay: t('White clay'), wire: t('Wireframe'), ...(thing ? {} : {skeleton: t('Skeleton')})};
  const BACKDROP_LABELS = {grey: t('Grey'), white: t('White'), black: t('Black'), green: t('Green (to cut out)'), none: t('Transparent')};
  const chips = (key, labels) => {
    const row = h('div', {class: 'chips'});
    const draw = () => row.replaceChildren(...Object.entries(labels).map(([value, label]) =>
      h('button', {type: 'button', class: studio.state[key] === value ? 'on' : '', onclick: () => { studio.set({[key]: value}); draw(); }}, label)));
    draw();
    return row;
  };
  const lens = h('select', {onchange: () => studio.set({lens: +lens.value})}, [24, 35, 50, 85, 135].map((mm) => h('option', {value: mm, selected: mm === studio.state.lens}, `${mm} mm`)));
  const range = (key, min, max) => h('input', {type: 'range', min, max, step: 1, value: studio.state[key], oninput: (event) => studio.set({[key]: +event.target.value})});
  const check = (key, label) => h('label', {class: 'check'}, h('input', {type: 'checkbox', checked: studio.state[key], onchange: (event) => studio.set({[key]: event.target.checked})}), label);
  const allModes = h('input', {type: 'checkbox'});
  const safe = (text) => String(text || 'figure').normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/[^A-Za-z0-9_-]+/g, '_').replace(/^_|_$/g, '').slice(0, 40) || 'figure';
  const saveBlob = (blob, name) => {
    const link = h('a', {href: URL.createObjectURL(blob), download: name});
    document.body.append(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(link.href), 4000);
  };
  const saveOne = async () => saveBlob(await studio.picture(), `${safe(item.name)}_${studio.state.view}_${studio.state.mode}.png`);
  const saveAll = async (button) => {
    button.disabled = true;
    const before = {view: studio.state.view, mode: studio.state.mode};
    try {
      const files = [];
      for (const mode of allModes.checked ? Object.keys(MODE_LABELS) : [studio.state.mode]) {
        for (const view of Object.keys(VIEW_LABELS)) {
          studio.set({view, mode});
          files.push({name: `${safe(item.name)}_${view}_${mode}.png`, blob: await studio.picture()});
        }
      }
      saveBlob(await zipFiles(files), `${safe(item.name)}_views.zip`);
      toast(t('{count} pictures saved in one zip.', {count: files.length}));
    } catch (error) { fail(error); } finally {
      studio.set(before);
      button.disabled = false;
    }
  };
  const allButton = h('button', {type: 'button', class: 'plain', onclick: (event) => saveAll(event.currentTarget)}, t('Save every view (zip)'));
  const dialog = openDialog(h('h3', {}, thing ? t('Object studio: {name}', {name: item.name}) : t('Portrait studio: {name}', {name: item.name})),
    h('div', {class: 'studio'},
      host,
      h('div', {class: 'studio-controls'},
        fieldRow(t('View'), chips('view', VIEW_LABELS)),
        fieldRow(t('Framing'), chips('framing', thing ? {body: t('Whole'), close: t('A closer view')} : {body: t('Whole body'), head: t('Head and shoulders')})),
        thing ? fieldRow(t('Picture shape'), chips('format', {wide: '16:9', landscape: '4:3', square: '1:1', tall: '4:5'})) : null,
        fieldRow(t('How it looks'), chips('mode', MODE_LABELS)),
        fieldRow(t('Backdrop'), chips('backdrop', BACKDROP_LABELS)),
        fieldRow(t('Lens'), lens),
        fieldRow(t('Light from'), range('light', -180, 180), thing ? t('Degrees round it, 0 = from the front') : t('Degrees round her, 0 = from the front')),
        fieldRow(t('Light height'), range('lightHeight', 5, 85)),
        h('div', {class: 'row', style: 'gap:14px;flex-wrap:wrap'}, check('rim', t('Rim light')), check('floor', t('Shadow on the floor')),
          over.length && over.length < entries.length ? check('noRoof', t('Without roofs or ceilings')) : null,
          thing ? h('button', {type: 'button', class: 'plain small', title: t('If its front is on another side, a quarter turn at a time (the set does not change)'), onclick: () => studio.set({turn: ((studio.state.turn || 0) + 90) % 360})}, t('Its front is on another side')) : null),
        h('p', {class: 'note'}, thing ? t('Drag to turn round it, scroll to come closer, right button to move. The set does not change.') : t('Drag to turn round her, scroll to come closer. The figure is as it stands in the set: change its pose there and open the studio again.')),
        h('label', {class: 'check'}, allModes, t('Every view in every way of seeing it ({count} pictures)', {count: Object.keys(VIEW_LABELS).length * Object.keys(MODE_LABELS).length})))),
    h('div', {class: 'buttons'},
      h('button', {type: 'button', class: 'plain', onclick: saveOne}, t('Save this view')), allButton,
      h('button', {type: 'button', class: 'primary', onclick: closeDialog}, t('Close'))));
  dialog.addEventListener('close', () => studio.dispose(), {once: true});
}

// v300: the poses the user keeps (the server's poses.json), for any figure of any set
async function myPosesMenu(anchor, item) {
  let poses = [];
  try { poses = (await api.myPoses()).poses || []; } catch (error) { fail(error); return; }
  if (!poses.length) { toast(t('No poses kept yet: pose a figure and press «Keep this pose…».')); return; }
  popover(anchor, [...poses.map((pose) => [pose.name, () => changeObject(item, {pose: pose.pose || 'stand', joints: pose.joints || {}, lift: pose.lift || 0, pose_photo: ''})]),
    [t('Forget one…'), () => popover(anchor, poses.map((pose) => [`✕ ${pose.name}`, async () => {
      try { await api.forgetPose(pose.name); toast(t('«{name}» forgotten.', {name: pose.name})); } catch (error) { fail(error); }
    }]))]]);
}

function savePoseDialog(item) {
  const name = h('input', {type: 'text', class: 'field', value: item.name && !/^Figure \d+$/.test(item.name) ? item.name : '', placeholder: t('E.g. leaning on the railing')});
  const go = async () => {
    if (!name.value.trim()) { toast(t('Give it a name.'), 'error'); return; }
    try {
      await api.keepPose({name: name.value.trim(), pose: item.pose || 'stand', joints: item.joints || {}, lift: item.lift || 0});
      closeDialog();
      toast(t('Pose kept: «Use one…» puts it on any figure.'));
    } catch (error) { fail(error); }
  };
  openDialog(h('h3', {}, t('Keep this pose')), fieldRow(t('Name'), name),
    h('div', {class: 'buttons'}, h('button', {type: 'button', class: 'plain', onclick: closeDialog}, t('Cancel')), h('button', {type: 'button', class: 'primary', onclick: go}, t('Keep it'))));
  name.focus();
}

function download(path) {
  if (!path) return;
  const link = h('a', {href: api.fileUrl(state.scene.id, path), download: path.split('/').pop()});
  document.body.append(link);
  link.click();
  link.remove();
}

function restoreFrame(frame) {
  if (!frame.snapshot) return;
  state.scene.objects = clone(frame.snapshot.objects);
  state.scene.cameras = clone(frame.snapshot.cameras);
  stage.load(state.scene);
  select(null);
  commit();
  renderTools();
  toast(t('The set is back as it was in this frame. Undo brings your changes back.'));
}

async function deleteFrame(frame) {
  if (!window.confirm(t('Delete the frame {label} and its realistic pictures?', {label: frame.label}))) return;
  try {
    state.frames = (await api.removeFrame(state.scene.id, frame.id)).frames;
    renderFrames();
  } catch (error) { fail(error); }
}

function sendMenu(event, frame) {
  const production = state.scene.link?.production, shotId = state.scene.link?.shot;
  if (!state.sr.available) { toast(t('Showrunner is not available in this WanGP.'), 'error'); return; }
  const places = showrunner.official ? (state.sr.production?.cast || []).filter((card) => card.place) : [];  // v311
  if (!production || (!shotId && !places.length)) { toast(t('Choose the production and the shot in the bar at the top first.'), 'error'); return; }
  const real = frame.realistic?.[frame.realistic.length - 1];
  const shot = state.sr.production?.shots?.find((entry) => entry.id === shotId);
  const own = places.find((card) => card.id === state.scene.link.card);
  const anchor = event.currentTarget;
  const others = places.filter((card) => card !== own);
  const toPlace = (card) => [
    [t('To the place «{name}»', {name: card.name}), () => sendToPlace(frame, card, false)],
    ...(card.master ? [[t('To the place «{name}», as its main picture', {name: card.name}), () => sendToPlace(frame, card, true)]] : [])];
  popover(anchor, [
    ...(shotId ? [[t('Start of {shot}', {shot: shot ? shotName(shot) : t('the shot')}), () => sendToShot(frame, 'start')],
      [t('End of {shot}', {shot: shot ? shotName(shot) : t('the shot')}), () => sendToShot(frame, 'end')]] : []),
    ...(own ? toPlace(own) : []),
    ...(others.length ? [[own ? t('To another place…') : t('To a place…'), () => setTimeout(() => popover(anchor, others.flatMap(toPlace)), 0)]] : []),
    ...(shotId && String(frame.camera_data?.shot || '').startsWith('Tour') && tourFrames().length > 1
      ? [[t('The whole tour, from this shot on (each shot walks from one room to the next)'), () => sendTour()]] : []),
    ...(real ? [] : [[t('(No realistic picture yet: the clay frame is sent)'), () => {}, true]]),
  ]);
}

const sentPath = (frame) => frame.realistic?.[frame.realistic.length - 1] || frame.clay;
const sentName = (frame, at) => `${frame.label.replace(/[^\w-]+/g, '_')}_${at}${sentPath(frame).slice(sentPath(frame).lastIndexOf('.'))}`;

async function sendToShot(frame, role) {
  const production = state.scene.link.production, shotId = state.scene.link.shot;
  try {
    await showrunner.send(production, state.scene.id, sentPath(frame), sentName(frame, role), {shot: shotId, at: role});
    toast(role === 'start' ? t('Sent to the shot as its start picture.') : t('Sent to the shot as its end picture.'));
    await loadProduction(production, false);
  } catch (error) { fail(error); }
}

// v311: a view of the set as a picture of a place's card in Showrunner; main: the one the shots of that place use
async function sendToPlace(frame, card, main) {
  const production = state.scene.link.production;
  try {
    await showrunner.send(production, state.scene.id, sentPath(frame), '', {card: card.id, main});
    toast(main || !card.master ? t('Sent to «{name}»: its shots use this picture now.', {name: card.name}) : t('Sent to «{name}», with its other pictures.', {name: card.name}));
    await loadProduction(production, false);
  } catch (error) { fail(error); }
}

// v311: «Open in Previs 3D» on a place's card in Showrunner opens this page with ?production=…&card=…: the set of that place, or a new one
async function openPlace(production, cardId) {
  if (!showrunner.official) { toast(t('Showrunner is not available in this WanGP.'), 'error'); return false; }
  let card, scenes;
  try {
    const found = await showrunner.production(production);
    card = (found.cast || []).find((entry) => entry.id === cardId);
    if (!card) { toast(t('That place is no longer in the production.'), 'error'); return false; }
    scenes = (await api.scenes()).scenes;
  } catch (error) { fail(error); return false; }
  state.scenes = scenes;
  const own = scenes.filter((scene) => scene.link?.production === production && scene.link?.card === cardId).sort((a, b) => b.updated - a.updated);
  if (own.length) { await openScene(own[0].id); return Boolean(state.scene); }
  placeDialog(production, card, scenes);
  return true;
}

function placeDialog(production, card, scenes) {
  const link = {production, card: card.id};
  const pictures = Array.from({length: Math.min(card.pictures || 0, 6)}, (_, index) => `card:${card.id}:${index}`);
  const create = async (next) => {
    try {
      const scene = await api.createScene(card.name || t('Untitled set'), card.description || '', link);
      closeDialog();
      await openScene(scene.id);
      await next?.();
    } catch (error) { fail(error); }
  };
  const fromPhotos = async () => {
    const files = [];
    for (const [index, path] of pictures.entries()) {
      const answer = await fetch(showrunner.fileUrl(production, path));
      if (!answer.ok) continue;
      const blob = await answer.blob();
      files.push(new File([blob], `${index + 1}.${({'image/jpeg': 'jpg', 'image/webp': 'webp'})[blob.type] || 'png'}`, {type: blob.type}));
    }
    roomFromPhotosDialog(files, card.name);
  };
  const existing = scenes.length ? h('select', {}, h('option', {value: ''}, t('Choose a set…')), scenes.map((scene) => h('option', {value: scene.id}, scene.title))) : null;
  existing?.addEventListener('change', async () => {
    if (!existing.value) return;
    closeDialog();
    await openScene(existing.value);
    if (!state.scene || state.scene.id !== existing.value) return;
    state.scene.link = link;
    commit();
    await loadProduction(production);
  });
  openDialog(h('h3', {}, t('The place «{name}», from Showrunner', {name: card.name})),
    pictures.length ? h('div', {class: 'actions', style: 'justify-content:flex-start'}, pictures.map((path) => h('img', {src: showrunner.fileUrl(production, path), alt: '', style: 'height:84px;border-radius:4px'}))) : null,
    card.description ? h('p', {class: 'note'}, card.description) : null,
    h('p', {}, t('It has no set yet. How do you want to begin?')),
    h('div', {class: 'actions', style: 'justify-content:flex-start'},
      h('button', {class: 'primary', type: 'button', onclick: () => create(() => $('#brief-text').focus())}, t('A new set, with its description')),
      pictures.length ? h('button', {class: 'plain', type: 'button', onclick: () => create(fromPhotos)}, t('A new set, from its pictures…')) : null),
    existing ? fieldRow(t('Or one I already have'), existing) : null,
    h('p', {class: 'note'}, t('The set stays joined to this place: the button in Showrunner opens it again, and «Send» on a frame puts the picture on its card.')),
    h('div', {class: 'buttons'}, h('button', {class: 'plain', type: 'button', onclick: closeDialog}, t('Close'))));
}

// v251: the tour as a walk: shot 1 from room 1 to room 2, shot 2 from room 2 to room 3... from the shot chosen at the top, in the production's order
async function sendTour() {
  const production = state.scene.link.production, shots = state.sr.production?.shots || [];
  const first = shots.findIndex((entry) => entry.id === state.scene.link.shot);
  const frames = tourFrames();
  const needed = frames.length - 1;
  if (first < 0) { toast(t('Choose the production and the shot in the bar at the top first.'), 'error'); return; }
  if (shots.length - first < needed) {
    toast(t('The tour needs {count} shots from the chosen one on ({have} there): add them in Showrunner first.', {count: needed, have: shots.length - first}), 'error');
    return;
  }
  try {
    for (let index = 0; index < needed; index++) {
      const shotId = shots[first + index].id;
      for (const [role, frame] of [['start', frames[index]], ['end', frames[index + 1]]]) {
        await showrunner.send(production, state.scene.id, sentPath(frame), sentName(frame, role), {shot: shotId, at: role});
      }
    }
    toast(t('The tour is in {count} shots: each walks from one room to the next.', {count: needed}));
    await loadProduction(production, false);
  } catch (error) { fail(error); }
}

// v316: a frame drawn instead of photographed: anime, comic, watercolour…, straight from the clay or over a finished version
const DRAW_STYLES = () => ({anime: t('Anime'), anime_simple: t('Simple anime: clean lines, flat colours'), comic: t('Comic'), watercolour: t('Watercolour'), cartoon3d: t('3D cartoon'), film: t('Like a film (realistic)')});
const drawnAs = (frame, path) => frame?.drawn?.[path] || '';
const invented = (item) => String(item.photo || '').startsWith('plates/invented_');  // v323
let refreshCharacters = null;  // v322: the open Draw dialog's characters, when one of them is ready
function drawDialog(frame, version = (frame.realistic || []).length - 1) {
  const remembered = (() => { try { return JSON.parse(localStorage.getItem('previs3d:draw') || '{}'); } catch { return {}; } })();
  const versions = frame.realistic || [];
  let style = DRAW_STYLES()[remembered.style] ? remembered.style : 'anime', from = version >= 0 && drawnAs(frame, versions[version]) ? -1 : version, like = '';
  // the drawings of the other frames: the newest of each, this set's own characters
  const drawings = state.frames.filter((other) => other.id !== frame.id).flatMap((other) => [...(other.realistic || [])].reverse().filter((path) => drawnAs(other, path)).slice(0, 1).map((path) => ({path, style: drawnAs(other, path), label: other.label}))).reverse();
  const styleChips = h('div', {class: 'chips'}), likeRow = h('div', {class: 'style-strip chips'});
  const picture = h('img', {alt: t('What is drawn'), style: 'width:100%;max-height:300px;object-fit:contain;background:#1c1a17;border-radius:4px'});
  const source = h('select', {onchange: () => { from = +source.value; show(); }}, h('option', {value: -1, selected: from < 0}, t('The clay')),
    versions.map((path, index) => h('option', {value: index, selected: index === from}, `${t('Version {count}', {count: index + 1})}${drawnAs(frame, path) ? ` · ${DRAW_STYLES()[drawnAs(frame, path)]}` : ''}`)));
  const sourceNote = h('p', {class: 'note'});
  const show = () => {
    picture.src = api.fileUrl(state.scene.id, from < 0 ? frame.clay : versions[from]);
    sourceNote.textContent = from < 0 ? t('Straight from the clay: the people take the photo, the description and the clothes of their figures.') : t('Over a finished picture: the light, the clothes and the faces are already chosen, so it usually comes out better.');
  };
  const pick = () => {
    styleChips.replaceChildren(...Object.entries(DRAW_STYLES()).map(([key, label]) => h('button', {type: 'button', class: key === style ? 'on' : '', onclick: () => { style = key; suggest(); }}, label)));
    likeRow.replaceChildren(h('button', {type: 'button', class: `chip${like ? '' : ' on'}`, onclick: () => { like = ''; pick(); }}, t('None')),
      ...drawings.map((one) => h('img', {src: api.fileUrl(state.scene.id, one.path), alt: one.label, title: `${one.label} · ${DRAW_STYLES()[one.style]}`, class: one.path === like ? 'on' : '', onclick: () => { like = one.path; style = one.style; pick(); showCharacters(); }})));
  };
  // v322: each person as a character of this style (from their photo): the same face in every shot
  const people = (frame.figures || []).filter((figure) => figure.visible !== false).sort((a, b) => (a.x ?? 0.5) - (b.x ?? 0.5)).map((figure) => figure.id).filter((id, index, all) => all.indexOf(id) === index);
  const characters = h('div', {class: 'draw-characters'});
  const showCharacters = () => {
    if (!characters.isConnected && refreshCharacters === showCharacters && characters.childElementCount) { refreshCharacters = null; return; }
    characters.replaceChildren(...people.map((id) => findObject(id)).filter((item) => item?.type === 'figure').map((item) => {
      const portrait = style === 'film' ? (invented(item) ? item.photo : '') : item.face_photo || item.photo;
      const sheet = item.sheets?.[style], working = state.jobs.some((job) => job.kind === 'sheet' && job.label === `Character: ${item.name || 'figure'}` && ['queued', 'running'].includes(job.status));
      const input = h('input', {type: 'file', accept: 'image/*', hidden: true, onchange: async () => {
        if (!input.files?.[0]) return;
        try { changeObject(item, {face_photo: (await api.uploadPlate(state.scene.id, input.files[0])).src, photo_before: ''}); showCharacters(); } catch (error) { fail(error); }
      }});
      const ready = h('input', {type: 'file', accept: 'image/*', hidden: true, onchange: async () => {  // v328
        const file = ready.files?.[0];
        if (!file) return;
        try {
          const size = await createImageBitmap(file);
          if (size.width < size.height * 1.2) { toast(t('The sheet is one wide picture with the three views side by side: front, three-quarters and profile.'), 'error'); return; }
          changeObject(item, {sheets: {...(item.sheets || {}), [style]: (await api.uploadPlate(state.scene.id, file)).src}});
          showCharacters();
        } catch (error) { fail(error); }
      }});
      return h('div', {class: 'draw-character'},
        sheet ? h('img', {class: 'sheet', src: api.fileUrl(state.scene.id, sheet), alt: item.name, title: t('Open it large'), onclick: () => window.open(api.fileUrl(state.scene.id, sheet), '_blank')})
          : portrait ? h('img', {src: api.fileUrl(state.scene.id, portrait), alt: item.name}) : h('div', {class: 'nobody'}, '?'),
        h('b', {}, item.name), input, ready,
        textInput(item.description || '', (value) => changeObject(item, {description: value}), {placeholder: t('How they are: age, hair, face…')}),
        style === 'film' && !sheet && (item.face_photo || item.photo) && !invented(item) ? h('span', {class: 'note'}, t('In film: someone invented, or your AI character’s sheet. Not real photos.')) : null,
        h('div', {class: 'actions'}, h('button', {type: 'button', class: 'plain small', onclick: () => input.click()}, portrait ? t('Another face…') : t('Photo of the face…')),
          h('button', {type: 'button', class: portrait ? 'plain small' : 'primary small', disabled: working, title: t('A person who does not exist, from those words'), onclick: async () => {
            if (item.photo && !invented(item) && !window.confirm(t('The photo of {name} will be changed for the invented person. Go on?', {name: item.name}))) return;
            try { await save(); state.jobs.push(await api.inventPerson(state.scene.id, item.id, item.description || '')); renderJobs(); pollJobs(); showCharacters(); } catch (error) { fail(error); }
          }}, invented(item) ? t('Invent someone else') : t('Invent someone')),
          style === 'film' && item.body === 'child' ? null : h('button', {type: 'button', class: 'plain small', title: t('A picture of one character seen from the front, three-quarters and in profile, made by you with AI'), onclick: () => {
            if (style === 'film' && !window.confirm(t('In film, only for characters created with AI, like the cast of your series: never the face of a real person (an actor, somebody you know). Is it a character created with AI?'))) return;
            ready.click();
          }}, sheet ? t('Another sheet…') : t('I have their sheet…')),
          portrait ? h('button', {type: 'button', class: sheet ? 'plain small' : 'primary small', disabled: working, onclick: async () => {
            try { await save(); state.jobs.push(await api.characterSheet(state.scene.id, item.id, style, model.value, '')); renderJobs(); pollJobs(); showCharacters(); } catch (error) { fail(error); }
          }}, working ? t('Drawing…') : sheet ? t('Draw it again') : t('Draw the character')) : null,
          sheet ? h('button', {type: 'button', class: 'plain small', title: t('This style without a fixed character'), onclick: () => { const sheets = {...item.sheets}; delete sheets[style]; changeObject(item, {sheets}); showCharacters(); }}, '✕') : null));
    }));
  };
  refreshCharacters = showCharacters;
  const suggest = () => { like = drawings.find((one) => one.style === style)?.path || ''; pick(); showCharacters(); };
  const model = h('select', {}, [['qwen_image_21_turbo_7B', t('Qwen Image 2.1 Turbo (8 steps, fast)')], ['qwen_image_21_7B', t('Qwen Image 2.1 (40 steps, best)')], ['qwen_image_edit_plus2_20B', 'Qwen Image Edit 2511'], ['h3', t('H3-Image (16 megapixels)')]]
    .map(([key, label]) => h('option', {value: key, selected: key === (remembered.model || 'qwen_image_21_turbo_7B')}, label)));
  const text = h('textarea', {class: 'field', style: 'min-height:54px', placeholder: t('E.g. pastel colours, evening light, thicker lines (optional)')});
  suggest();
  show();
  const faces = h('input', {type: 'checkbox', checked: true});
  openDialog(h('h3', {}, t('Draw it: {label}', {label: frame.label})), picture, fieldRow(t('Style'), styleChips), fieldRow(t('It starts from'), source), sourceNote,
    people.length && !frame.statues ? h('p', {class: 'note'}, t('This frame is from an earlier version: capture it again, and the people come out better.')) : null,
    people.length ? h('div', {class: 'field-stack'}, h('span', {}, t('The characters, in this style')), characters, h('p', {class: 'note'}, t('From a photo, or invented from your words, each person becomes a character of this style, seen from the front, three-quarters and in profile: check it here, and every frame will use that face.'))) : null,
    drawings.length ? fieldRow(t('Same hand and characters as'), likeRow, t('Another drawing of this set: so the same person is the same character in every shot')) : h('p', {class: 'note'}, t('This will be the first drawing of the set: the next ones can copy its hand and its characters.')),
    fieldRow(t('More about the look'), text), fieldRow(t('Model'), model),
    h('label', {class: 'check', title: t('A face seen from afar has few pixels: it is painted large, from its character, and put back. One more step for each person with a character')}, faces, t('Then the small faces again, from close up')),
    h('div', {class: 'buttons'}, h('button', {class: 'plain', type: 'button', onclick: closeDialog}, t('Cancel')), h('button', {class: 'primary', type: 'button', onclick: async (event) => {
      const button = event.currentTarget;
      button.disabled = true;
      try {
        try { localStorage.setItem('previs3d:draw', JSON.stringify({style, model: model.value})); } catch { /* not kept */ }
        await save();
        const job = await api.draw(state.scene.id, frame.id, {style, version: from, like, model: model.value, text: text.value.trim(), faces: faces.checked});
        state.jobs.push(job);
        closeDialog();
        renderJobs();
        renderFrames();
        pollJobs();
      } catch (error) { fail(error); button.disabled = false; }
    }}, t('Draw it'))));
}

function compareDialog(frame) {
  const clay = api.fileUrl(state.scene.id, frame.clay);
  const realistic = frame.realistic || [];
  if (!realistic.length) {
    openDialog(h('h3', {}, frame.label), h('img', {src: clay, style: 'width:100%', alt: t('Clay frame')}),
      h('div', {class: 'buttons'}, h('button', {class: 'plain', onclick: closeDialog}, t('Close')), h('button', {class: 'plain', onclick: () => drawDialog(frame, -1)}, t('Draw it…')), h('button', {class: 'primary', onclick: () => realisticDialog(frame)}, t('Make it realistic'))));
    return;
  }
  // Each version with the steps it went through (the room alone, the room with its mannequins...), named after what they show; frames
  // from before steps were kept list their first phases on their own. Every picture can be saved.
  const stepLabel = (path) => {
    const name = path.split('/').pop();
    if (/_difix[_.]/.test(name)) return t('Capture cleaned by Difix');
    if (/_filled[_.]/.test(name)) return t('Clean capture');
    if (/_structure[_.]/.test(name)) return t('Structure (depth map)');
    if (/_anyangle[_.]/.test(name)) return t('Turned photo');
    if (/_posed[_.]/.test(name)) return t('Room with mannequins');
    if (/_pass[_.]/.test(name)) return t('Room');
    const fix = name.match(/_before_fix(\d+)[_.]/);
    if (fix) return fix[1] === '1' ? t('Before the object-by-object check') : t('After repaint {count}', {count: Number(fix[1]) - 1});
    if (/_sketch[_.]/.test(name)) return t('Sketch (lines)');
    if (/_refmap[_.]/.test(name)) return t('Reference map');
    if (/_textured[_.]/.test(name)) return t('Capture with textures');
    if (/_prepared[_.]/.test(name)) return t('Prepared capture');
    if (/_before_polish[_.]/.test(name)) return t('Before “more real”');
    if (/_before_room[_.]/.test(name)) return t('Structure (before the walls)');
    const thing = name.match(/_before_obj(\d+)/);
    if (thing) return t('Before object {count}', {count: Number(thing[1])});
    if (/_objects_done[_.]/.test(name)) return t('Every object (before coherence)');
    const edit = name.match(/_before_edit(\d+)[_.]/);
    if (edit) return edit[1] === '1' ? t('Before the review') : t('After repaint {count}', {count: Number(edit[1]) - 1});
    return t('Step');
  };
  const steps = frame.steps || [];
  const listed = new Set(steps.flat());
  let version = realistic.length - 1;
  let current = realistic[version];
  let currentLabel = t('Final picture');
  const over = h('div', {class: 'over', style: 'clip-path:inset(0 50% 0 0)'}, h('img', {src: clay, alt: t('Clay frame')}));
  const picture = h('img', {src: api.fileUrl(state.scene.id, current), alt: t('Realistic picture')});
  const range = h('input', {type: 'range', min: 0, max: 100, value: 50, 'aria-label': t('Clay on the left, realistic on the right')});
  range.addEventListener('input', () => { over.style.clipPath = `inset(0 ${100 - range.value}% 0 0)`; });
  const show = (path, label) => { current = path; currentLabel = label; picture.src = api.fileUrl(state.scene.id, path); renderChips(); };
  const versionChips = h('div', {class: 'chips'});
  const stepChips = h('div', {class: 'chips'});
  const renderChips = () => {
    versionChips.replaceChildren(...(realistic.length > 1 ? realistic.map((path, number) => h('button', {class: number === version ? 'on' : '', onclick: () => {
      version = number;
      show(path, t('Final picture'));
    }}, t('Version {count}', {count: number + 1}))) : []));
    const own = [...(steps[version] || []).map((path) => [path, stepLabel(path)]), [realistic[version], t('Final picture')]];
    const loose = (frame.structures || []).filter((path) => !listed.has(path)).map((path, number) => [path, `${stepLabel(path)} ${number + 1}`]);
    const others = [...(version === realistic.length - 1 ? loose : []), ...(frame.depth ? [[frame.depth, t('Depth map')]] : [])];
    stepChips.replaceChildren(...[...own, ...others].map(([path, label]) => h('button', {class: path === current ? 'on' : '', onclick: () => show(path, label)}, label)));
  };
  renderChips();
  // A file name that keeps only letters, digits, spaces and . _ - (the desktop app may change anything else when saving).
  const fileName = (label, path) => `${[state.scene.title, frame.label, realistic.length > 1 ? t('Version {count}', {count: version + 1}) : '', label]
    .filter(Boolean).join(' - ').normalize('NFC').replace(/[^\p{L}\p{N} ._-]+/gu, ' ').replace(/\s+/g, ' ').trim()}${path.slice(path.lastIndexOf('.')) || '.png'}`;
  const save = async (path, label) => {
    const blob = await (await fetch(api.fileUrl(state.scene.id, path))).blob();
    const link = h('a', {href: URL.createObjectURL(blob), download: fileName(label, path)});
    document.body.append(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(link.href), 4000);
  };
  const saveAll = async () => {
    for (const [path, label] of [...(steps[version] || []).filter((path) => !/_filled[_.]/.test(path)).map((path) => [path, stepLabel(path)]), [realistic[version], t('Final picture')]]) {
      await save(path, label);
      await new Promise((resolve) => setTimeout(resolve, 400));  // browsers ask once, then take several downloads in a row
    }
  };
  openDialog(h('h3', {}, frame.label), h('div', {class: 'compare'}, picture, over), range, versionChips, stepChips,
    h('p', {class: 'note'}, t('Drag to compare: clay on the left, realistic on the right. Each version shows the steps it went through; the newest final picture is the one sent to shots.')),
    h('div', {class: 'buttons'},
      h('button', {class: 'plain', onclick: () => save(current, currentLabel).catch(fail)}, t('Save this picture')),
      (steps[version] || []).length ? h('button', {class: 'plain', onclick: () => saveAll().catch(fail)}, t('Save every step')) : null,
      frame.ids ? h('button', {class: 'plain', title: t('Go through this version thing by thing, next to its close-up from the photos, and repaint only what does not match'),
        onclick: () => reviewDialog(frame, version)}, t('Review object by object')) : null,
      h('button', {class: 'plain', title: t('One more light pass over this version: one coherent light, shadows and real textures, without moving anything'),
        onclick: () => polishDialog(frame, version)}, t('Make it more real')),
      h('button', {class: 'plain', title: t('Draw this frame: anime, comic, watercolour…'), onclick: () => drawDialog(frame, version)}, t('Draw it…')),
      drawnAs(frame, realistic[version]) ? h('button', {class: 'plain', title: t('Each face painted large, from its character, and put back in its place'), onclick: async () => {
        try { state.jobs.push(await api.closeFaces(state.scene.id, frame.id, version)); closeDialog(); renderJobs(); renderFrames(); pollJobs(); } catch (error) { fail(error); }
      }}, t('Faces from close up')) : null,
      h('button', {class: 'plain', title: t('Paint over the part that is wrong, say what is wrong: only that part is redone, the rest stays as it is'),
        onclick: () => fixRegionDialog(frame, version)}, t('Fix only this')),
      h('button', {class: 'plain', title: t('Compare it with the clay: a person missing or moved, a person too many, a large object missing (SAM 3)'),
        onclick: () => checkRealisticDialog(frame, version)}, t('Check it')),
      h('button', {class: 'plain', title: t('Turn the head a little, open or close the eyes, the brows, the gaze, the lips and the smile, with sliders (LivePortrait)'),
        onclick: () => faceDialog(frame, version)}, t('Retouch the face')),
      h('button', {class: 'plain', title: t('Open this picture as a new image in WanDini (WanGP 24): turn an object inside it in 3D, move it, retouch it'),
        onclick: () => openInWandini(current, `${frame.label || 'Previs 3D'} · v${version + 1}`)}, t('Retouch in WanDini')),
      h('button', {class: 'plain', onclick: closeDialog}, t('Close')), h('button', {class: 'primary', onclick: () => realisticDialog(frame)}, t('Make another version'))));
}

// v302 (the user: «in close shots the facial expressions matter a lot; turning the face, closing the eyes… by prompt is very hard»):
// a face of a realistic version posed with sliders by LivePortrait (faceedit.py). Its own skin and eyes stay: only the face moves.
const FACE_SLIDERS = () => [
  [t('Head'), [['yaw', t('Turn'), -25, 25, 1], ['pitch', t('Up or down'), -15, 15, 1], ['roll', t('Tilt'), -15, 15, 1]]],
  [t('The eyes'), [['eyes', t('Eyes open'), 0, 0.8, 0.01], ['wink', t('Wink'), 0, 39, 0.5], ['eyebrow', t('Brows'), -30, 30, 0.5],
    ['gaze_x', t('Look left or right'), -30, 30, 0.5], ['gaze_y', t('Look up or down'), -63, 63, 1]]],
  [t('Mouth'), [['lips', t('Mouth open'), 0, 0.8, 0.01], ['smile', t('Smile'), -0.3, 1.3, 0.01], ['grin', t('Teeth'), 0, 15, 0.1],
    ['pout', t('Pout'), -0.09, 0.09, 0.005], ['purse', t('Lips pressed or pushed'), -20, 15, 0.5], ['open', t('Jaw'), -90, 120, 1]]],
];
// the figures' expressions as a starting point for the sliders (the same names as the inspector's)
const FACE_PRESETS = {smile: {smile: 0.55}, grin: {smile: 0.9, grin: 6}, laugh: {smile: 1.0, grin: 5, open: 35}, surprise: {eyebrow: 18, eyes: 0.45, open: 45},
  pucker: {pout: 0.06, purse: 10}, frown: {eyebrow: -18}, sad: {smile: -0.3, eyebrow: -8}, angry: {eyebrow: -24, smile: -0.2},
  squint: {eyes: 0.16}, raise: {eyebrow: 22}, closed: {eyes: 0}, scrunch: {eyebrow: -12, eyes: 0.2}};

async function faceDialog(frame, version) {
  if (!state.status?.liveportrait) {
    toast(t('Download LivePortrait first: Models → Faces with sliders.'), 'error');
    return;
  }
  const busy = h('p', {class: 'note'}, t('Finding the faces (the first time LivePortrait loads: a few seconds)…'));
  openDialog(h('h3', {}, t('Retouch the face')), busy);
  let found;
  try { found = await api.faces(state.scene.id, frame.id, version); } catch (error) { closeDialog(); fail(error); return; }
  if (!found.faces.length) { closeDialog(); toast(t('No face found in this picture: it works on faces seen from the front or three-quarters, not too small.'), 'error'); return; }
  const source = api.fileUrl(state.scene.id, frame.realistic[version]);
  let face = found.faces.length === 1 ? 0 : -1;
  const values = {};
  const picture = h('img', {src: source, alt: '', style: 'width:100%;display:block;border-radius:6px'});
  const boxes = h('div', {style: 'position:absolute;inset:0'});
  const view = h('div', {style: 'position:relative'}, picture, boxes);
  const status = h('span', {class: 'note'});
  const sliders = h('div', {class: 'face-sliders'});
  let timer = null, asked = 0, preview = null;
  const own = () => ({eyes: found.faces[face]?.eyes ?? 0.3, lips: found.faces[face]?.lips ?? 0});
  const draw = async () => {
    const number = ++asked;
    status.textContent = t('Posing the face…');
    try {
      const blob = await api.facePreview(state.scene.id, frame.id, version, face, values);
      if (number !== asked) return;
      if (preview) URL.revokeObjectURL(preview);
      preview = URL.createObjectURL(blob);
      picture.src = preview;
      status.textContent = '';
    } catch (error) { status.textContent = ''; fail(error); }
  };
  const later = () => { clearTimeout(timer); timer = setTimeout(draw, 220); };
  const drawBoxes = () => boxes.replaceChildren(...(face < 0 || found.faces.length > 1 ? found.faces.map((entry, index) => h('button', {type: 'button',
    title: t('This face'), onclick: () => { face = index; for (const key of Object.keys(values)) delete values[key]; renderSliders(); drawBoxes(); picture.src = source; },
    style: `position:absolute;left:${entry.box[0] * 100}%;top:${entry.box[1] * 100}%;width:${(entry.box[2] - entry.box[0]) * 100}%;height:${(entry.box[3] - entry.box[1]) * 100}%;`
      + `border:2px solid ${index === face ? '#f2c230' : 'rgba(255,255,255,.7)'};background:transparent;border-radius:6px;cursor:pointer;padding:0`})) : []));
  const renderSliders = () => {
    if (face < 0) { sliders.replaceChildren(h('p', {class: 'note'}, t('Click the face to retouch.'))); return; }
    const start = own();
    sliders.replaceChildren(
      h('div', {class: 'chips expressions'}, ...Object.keys(FACE_PRESETS).map((key) => h('button', {type: 'button', onclick: () => {
        for (const name of Object.keys(values)) delete values[name];
        Object.assign(values, FACE_PRESETS[key]);
        renderSliders();
        later();
      }}, EXPRESSION_LABELS()[key]))),
      ...FACE_SLIDERS().map(([group, rows]) => h('div', {class: 'face-group'}, h('h4', {}, group), ...rows.map(([key, label, min, max, step]) => {
        const value = values[key] ?? (key in start ? start[key] : 0);
        const number = h('span', {class: 'muted'}, (+value).toFixed(step < 0.1 ? 2 : 1));
        return h('label', {class: 'face-row'}, h('span', {}, label), h('input', {type: 'range', min, max, step, value, oninput: (event) => {
          values[key] = +event.target.value;
          number.textContent = (+event.target.value).toFixed(step < 0.1 ? 2 : 1);
          later();
        }}), number);
      }))));
  };
  const keep = async (button) => {
    if (face < 0 || !Object.keys(values).length) { toast(t('Move a slider first.'), 'error'); return; }
    button.disabled = true;
    try {
      await api.keepFace(state.scene.id, frame.id, version, face, values);
      const fresh = await api.scene(state.scene.id);
      state.frames = fresh.frames;
      renderFrames();
      toast(t('The retouched face is a new version.'));
      compareDialog(state.frames.find((entry) => entry.id === frame.id) || frame);
    } catch (error) { fail(error); button.disabled = false; }
  };
  const dialog = openDialog(h('h3', {}, t('Retouch the face')),
    h('div', {class: 'studio'}, h('div', {class: 'face-view'}, view, status), h('div', {class: 'studio-controls'}, sliders,
      h('p', {class: 'note'}, t('Small turns of the head look best (bigger ones bend the face: turn the figure\u2019s head instead). It works on the picture\u2019s own face: its skin and eyes stay.')))),
    h('div', {class: 'buttons'},
      h('button', {type: 'button', class: 'plain', onclick: () => { for (const key of Object.keys(values)) delete values[key]; renderSliders(); picture.src = source; }}, t('Reset')),
      h('button', {type: 'button', class: 'plain', onpointerdown: () => { picture.src = source; }, onpointerup: () => { if (preview) picture.src = preview; },
        title: t('Hold to see the picture as it was')}, t('Before')),
      h('button', {type: 'button', class: 'plain', onclick: closeDialog}, t('Close')),
      h('button', {type: 'button', class: 'primary', onclick: (event) => keep(event.currentTarget)}, t('Keep it as a new version'))));
  dialog.addEventListener('close', () => { if (preview) URL.revokeObjectURL(preview); }, {once: true});
  renderSliders();
  drawBoxes();
}

// v337 (the user: «put a photo of good quality, move the eyes as I like, and save it with the same quality»): any photo, with no set and no
// figure. LivePortrait only says where each thing moves: the pixels are the photo's (faceedit.keep_detail).
function photoDialog() {
  if (!state.status?.liveportrait) {
    toast(t('Download LivePortrait first: Models → Faces with sliders.'), 'error');
    return;
  }
  let opened = null, name = 'photo', face = 0, timer = null, asked = 0, before = null, after = null;
  const values = {};
  const clear = () => { for (const key of Object.keys(values)) delete values[key]; };
  const drop = () => { for (const url of [before, after]) if (url) URL.revokeObjectURL(url); before = after = null; };
  const picture = h('img', {alt: '', hidden: true, style: 'width:100%;display:block;border-radius:6px'});
  const status = h('p', {class: 'note'}, t('Choose a photo: the face seen from the front or three-quarters. It is not sent anywhere: it stays on this computer.'));
  const faces = h('div', {class: 'chips'});
  const sliders = h('div', {class: 'face-sliders'});
  const show = (blob, first) => {
    const url = URL.createObjectURL(blob);
    if (first) { drop(); before = url; } else { if (after) URL.revokeObjectURL(after); after = url; }
    picture.src = url;
    picture.hidden = false;
  };
  const draw = async () => {
    const number = ++asked;
    const first = !Object.keys(values).length;
    status.textContent = t('Posing the face…');
    try {
      const blob = await api.editPhoto(opened.id, face, values);
      if (number !== asked) return;
      show(blob, first);
      status.textContent = t('{width} × {height} pixels', {width: opened.width, height: opened.height});
    } catch (error) { if (number === asked) status.textContent = ''; fail(error); }
  };
  const later = () => { clearTimeout(timer); timer = setTimeout(draw, 220); };
  const start = (index) => { clearTimeout(timer); face = index; clear(); render(); draw(); };
  const render = () => {
    if (!opened) { faces.replaceChildren(); sliders.replaceChildren(); return; }
    faces.replaceChildren(...(opened.faces.length > 1 ? opened.faces.map((_, index) => h('button', {type: 'button', class: index === face ? 'on' : '',
      onclick: () => start(index)}, t('Face {count}', {count: index + 1}))) : []));
    const own = opened.faces[face];
    const [head, eyes, mouth] = FACE_SLIDERS();
    sliders.replaceChildren(...[eyes, head, mouth].map(([group, rows]) => h('div', {class: 'face-group'}, h('h4', {}, group),
      // the gaze first: it is what this is for
      ...[...rows].sort((a, b) => b[0].startsWith('gaze') - a[0].startsWith('gaze')).map(([key, label, min, max, step]) => {
        const value = values[key] ?? own[key] ?? 0;
        const number = h('span', {class: 'muted'}, (+value).toFixed(step < 0.1 ? 2 : 1));
        return h('label', {class: 'face-row'}, h('span', {}, label), h('input', {type: 'range', min, max, step, value, 'data-key': key, oninput: (event) => {
          values[key] = +event.target.value;
          number.textContent = (+event.target.value).toFixed(step < 0.1 ? 2 : 1);
          later();
        }}), number);
      }))));
  };
  const open = async (file) => {
    clearTimeout(timer);
    asked += 1;
    opened = null;
    clear(); render(); drop();
    picture.hidden = true;
    status.textContent = t('Finding the faces (the first time LivePortrait loads: a few seconds)…');
    try {
      const found = await api.openPhoto(file);
      if (!found.faces.length) { status.textContent = t('No face found in this picture: it works on faces seen from the front or three-quarters, not too small.'); return; }
      opened = found;
      name = file.name.replace(/\.[^.]+$/, '') || 'photo';
      const size = (one) => (one.box[2] - one.box[0]) * (one.box[3] - one.box[1]);
      start(found.faces.reduce((best, one, index) => size(one) > size(found.faces[best]) ? index : best, 0));
    } catch (error) { status.textContent = ''; fail(error); }
  };
  const save = async (button) => {
    if (!opened || !Object.keys(values).length) { toast(t(opened ? 'Move a slider first.' : 'Choose a photo first.'), 'error'); return; }
    button.disabled = true;
    try {
      const url = URL.createObjectURL(await api.editPhoto(opened.id, face, values, true));
      h('a', {href: url, download: `${name}_${LANGUAGE === 'ca' ? 'retocada' : 'retouched'}.png`}).click();
      setTimeout(() => URL.revokeObjectURL(url), 60000);
      toast(t('Saved in your downloads, as large as it was (PNG).'));
    } catch (error) { fail(error); }
    button.disabled = false;
  };
  const dialog = openDialog(h('h3', {}, t('Retouch a photo')),
    h('div', {class: 'studio'},
      h('div', {class: 'face-view'}, h('label', {class: 'review-add'}, t('Choose a photo…'), h('input', {type: 'file', id: 'loose-photo', accept: 'image/png,image/jpeg,image/webp', hidden: true,
        onchange: (event) => { const file = event.target.files[0]; event.target.value = ''; if (file) open(file); }})), faces, picture, status),
      h('div', {class: 'studio-controls'}, sliders,
        h('p', {class: 'note'}, t('What does not move is not touched: it stays exactly as in your photo. Small movements look best.')))),
    h('div', {class: 'buttons'},
      h('button', {type: 'button', class: 'plain', onclick: () => { if (opened) start(face); }}, t('Reset')),
      h('button', {type: 'button', class: 'plain', onpointerdown: () => { if (before) picture.src = before; }, onpointerup: () => { if (after) picture.src = after; },
        onpointerleave: () => { if (after) picture.src = after; }, title: t('Hold to see the picture as it was')}, t('Before')),
      h('button', {type: 'button', class: 'plain', onclick: closeDialog}, t('Close')),
      h('button', {type: 'button', class: 'primary', onclick: (event) => save(event.currentTarget)}, t('Save the photo'))));
  dialog.addEventListener('close', () => { clearTimeout(timer); asked += 1; drop(); }, {once: true});
}

// v227: a realistic picture as a new WanDini image (WanGP 24's image editor, its own plugin, at /wandini on the same server): its picture
// uploaded as an asset, a project with that one layer, then WanDini opened on it in a new tab. "Turn objects in 3D" is there.
async function openInWandini(path, title) {
  const tab = window.open('about:blank', '_blank');  // opened now, while the click still counts, or the browser blocks it
  try {
    const base = new URL('../wandini/', window.location.href);
    const picture = await (await fetch(api.fileUrl(state.scene.id, path))).blob();
    const upload = new FormData();
    upload.append('file', picture, 'previs.png');
    const sent = await fetch(new URL('api/assets', base), {method: 'POST', body: upload});
    if (sent.status === 404) throw new Error(t('WanDini is not in this WanGP: update WanGP (version 24 or later).'));
    if (!sent.ok) throw new Error(`WanDini: ${(await sent.text()).slice(0, 200)}`);
    const asset = await sent.json();
    const id = () => Array.from(crypto.getRandomValues(new Uint8Array(16)), (b) => b.toString(16).padStart(2, '0')).join('');
    const doc = {title: String(title).slice(0, 100), width: asset.width, height: asset.height,
      layers: [{id: id(), kind: 'image', name: 'Previs 3D', asset: asset.asset, x: 0, y: 0, w: asset.width, h: asset.height}]};
    const saved = await fetch(new URL('api/projects', base), {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({doc})});
    if (!saved.ok) throw new Error(`WanDini: ${(await saved.text()).slice(0, 200)}`);
    const project = await saved.json();
    const where = new URL(`#${project.id}`, base).href;
    if (tab) tab.location.href = where; else window.open(where, '_blank');
    toast(t('The picture is open in WanDini, in a new tab. To turn an object: select it, then «Quick 3D» or «Textured 3D».'));
  } catch (error) {
    if (tab) tab.close();
    fail(error);
  }
}

// v68, make it more real (the user's idea): one more light pass over a version that is almost real already. v70: a session over one
// starting picture: try, look at it next to the starting one, try again from the start or go back to it, and only when it is right,
// "OK, keep it": the next try starts from that one.
// v83: a row to choose the photo whose look (light, colour, grain) a pass takes: none, the room's photos, or one of the user's own
function styleChooser(initial, onChange) {
  let style = initial || '';
  let photos = [];
  const row = h('div', {class: 'style-strip chips'});
  const render = () => {
    const upload = h('label', {class: 'review-add', title: t('Any photo with the light and look you like, even of another place')}, t('+ Your photo'),
      h('input', {type: 'file', accept: 'image/png,image/jpeg,image/webp', hidden: true, onchange: async (event) => {
        const file = event.target.files[0];
        event.target.value = '';
        if (!file) return;
        try {
          const added = await api.addStylePhoto(state.scene.id, file);
          photos = [added.photo, ...photos];
          style = added.photo;
          onChange(style);
          render();
        } catch (error) { fail(error); }
      }}));
    row.replaceChildren(
      h('button', {type: 'button', class: `chip${!style ? ' on' : ''}`, onclick: () => { style = ''; onChange(style); render(); }}, t('None')),
      ...photos.map((path) => h('img', {src: api.fileUrl(state.scene.id, path), alt: '', class: path === style ? 'on' : '', title: t('Take the look of this photo'),
        onclick: () => { style = path; onChange(style); render(); }})),
      upload);
  };
  render();
  api.stylePhotos(state.scene.id).then((result) => { photos = result.photos || []; render(); }).catch(() => {});
  return row;
}

const polishAfter = new Map();  // job id → {base, change, model, style}
// v95: the scene's conditions in a few words, added to any text, the minimal one too (the user: "it is night, the lights are on"). Only
// the light and the moment change; the chips write it in English, which the models follow best. Remembered for every frame.
const MOOD_CHIPS = [
  ['Night', 'night, dark outside the windows'],
  ['Lights on', 'the lamps in the room are on, warm artificial light'],
  ['Golden hour', 'late afternoon golden hour, warm low sunlight through the windows'],
  ['Overcast day', 'overcast day, soft diffuse daylight'],
  ['Morning', 'early morning, soft cool daylight'],
  ['Curtains drawn', 'the curtains and blinds are closed'],
];
function moodField() {
  const box = h('input', {type: 'text', class: 'field', placeholder: t('E.g. night, the bedside lamps are on (any language: Deepy puts it in English)')});
  try { box.value = localStorage.getItem('previs3d:mood') || ''; } catch { /* none */ }
  const keep = () => { try { localStorage.setItem('previs3d:mood', box.value.trim()); } catch { /* not kept */ } };
  box.addEventListener('change', keep);
  const chips = h('div', {class: 'chips'}, ...MOOD_CHIPS.map(([label, words]) => h('button', {type: 'button', class: 'plain small', title: words,
    onclick: () => {
      const now = box.value.trim().replace(/[,.\s]+$/, '');
      if (!now.toLowerCase().includes(words)) box.value = now ? `${now}, ${words}` : words;
      keep();
    }}, t(label))),
    h('button', {type: 'button', class: 'plain small', onclick: () => { box.value = ''; keep(); }}, t('Clear')));
  const row = h('div', {class: 'field-stack'}, h('span', {}, t('Scene details')), box, chips,
    h('p', {class: 'note'}, t('Added to the text, the minimal one too: only the light and the time of day change, nothing is added or moved. Keep it short.')));
  return {row, value: () => box.value.trim()};
}

// v280: a button that downloads Anything2Real 2601 into WanGP's LoRA folder for Qwen Image Edit and sets it as the 2511's realism LoRA
function realismLoraButton(onReady) {
  const note = h('span', {class: 'muted small'});
  const button = h('button', {type: 'button', class: 'plain', onclick: async () => {
    button.disabled = true;
    note.textContent = t('Downloading Anything2Real (614 MB)…');
    try {
      const job = await api.installRealismLora(state.scene.id);
      state.jobs.push(job);
      renderJobs();
      pollJobs();
      const done = await waitForJob(job.id);
      if (done.status !== 'done') throw new Error(done.error || t('Anything2Real could not be downloaded.'));
      state.status.config = done.result.config;
      note.textContent = t('Ready: {file} is in WanGP’s LoRA folder for Qwen Image Edit and is used from now on.', {file: done.result.config.realism_lora});
      onReady?.(done.result.config.realism_lora);
      button.hidden = true;
    } catch (error) { note.textContent = ''; fail(error); }
    button.disabled = false;
  }}, t('Download Anything2Real and use it'));
  api.realismLora().then((found) => {
    if (found.installed) button.textContent = t('Use Anything2Real (already downloaded)');
    if (found.installed && state.status?.config?.realism_lora === found.file) { button.hidden = true; note.textContent = t('Anything2Real is in use.'); }
  }).catch(() => {});
  return h('div', {class: 'actions', style: 'margin:4px 0 0'}, button, note);
}

function polishDialog(frame, base, tried = null, last = {}) {
  let change = last.change ?? 0.4;
  // v71: the style of one photo (its light, colour, grain), never its content: a photo of the room, or any photo of the user's own
  let style = last.style || '';
  // v279: what the photo gives: its look only (light, colour, grain), or how the place really is (its things copied, at this framing)
  const styleUse = h('select', {}, h('option', {value: 'look', selected: last.styleUse !== 'content'}, t('Only its look: light, colour and grain')),
    h('option', {value: 'content', selected: last.styleUse === 'content'}, t('How it really is: a photo of this same place, its materials, windows and details are copied')));
  const styleNote = h('p', {class: 'note'});
  const syncStyleUse = () => {
    styleNote.textContent = styleUse.value === 'content'
      ? t('A real photo of this same place: each thing takes the look it really has in the photo (materials, frames, wood, glass), while the camera, the framing and where each thing stands stay this picture\'s. Qwen Image Edit 2511 follows it best (it edits the whole picture: no change to set); with another model give it a higher change (0.55 to 0.75) so that it can redraw the details.')
      : t('One photo whose light, colour and grain it takes, never its content: a photo of the room, or any photo you like. Keep the change low (0.3 to 0.45) so that it cannot copy what is in it.');
  };
  styleUse.addEventListener('change', syncStyleUse);
  syncStyleUse();
  const styleRow = h('div', {class: 'style-strip'});
  let stylePhotos = [];
  const renderStyles = () => {
    const none = h('button', {type: 'button', class: `chip${!style ? ' on' : ''}`, onclick: () => { style = ''; renderStyles(); }}, t('None'));
    const thumbs = stylePhotos.map((path) => h('img', {src: api.fileUrl(state.scene.id, path), alt: '', class: path === style ? 'on' : '', title: t('Take the look of this photo'),
      onclick: () => { style = path; renderStyles(); }}));
    const upload = h('label', {class: 'review-add', title: t('Any photo with the light and look you like, even of another place')}, t('+ Your photo'),
      h('input', {type: 'file', accept: 'image/png,image/jpeg,image/webp', hidden: true, onchange: async (event) => {
        const file = event.target.files[0];
        event.target.value = '';
        if (!file) return;
        try {
          const added = await api.addStylePhoto(state.scene.id, file);
          stylePhotos = [added.photo, ...stylePhotos];
          style = added.photo;
          renderStyles();
        } catch (error) { fail(error); }
      }}));
    styleRow.replaceChildren(none, ...thumbs, upload);
    styleRow.classList.add('chips');
  };
  renderStyles();
  api.stylePhotos(state.scene.id).then((result) => { stylePhotos = result.photos || []; renderStyles(); }).catch(() => {});
  const value = h('input', {type: 'number', min: 0.15, max: 0.9, step: 0.01, value: change.toFixed(2), class: 'number-small'});
  const range = h('input', {type: 'range', min: 0.15, max: 0.9, step: 0.01, value: change});
  range.addEventListener('input', () => { change = +range.value; value.value = change.toFixed(2); });
  value.addEventListener('change', () => { change = Math.max(0.15, Math.min(0.9, +value.value || 0.4)); range.value = change; value.value = change.toFixed(2); });
  const model = h('select', {},
    [['qwen_image_21_turbo_7B', t('Qwen Image 2.1 Turbo (8 steps, fast)')], ['qwen_image_21_7B', t('Qwen Image 2.1 (40 steps, best)')],
      ['qwen_image_edit_plus2_20B', t('Qwen Image Edit 2511 (+ the realism LoRA, if set)')], ['ideogram4_6', t('Ideogram 4.6 (an edit by instructions)')]]
      .map(([key, label]) => h('option', {value: key, selected: key === (last.model || state.status?.config?.repaint_model || 'qwen_image_21_turbo_7B')}, label)));
  let simple = last.simple ?? (localStorage.getItem('previs3d:simple-text') !== '0');
  const simpleRow = h('label', {class: 'plain', title: t('Only “make it photorealistic, keep everything, add nothing”: no room description, no list of materials, so the model does not add what the picture does not have')},
    h('input', {type: 'checkbox', checked: simple, onchange: (event) => { simple = event.target.checked; try { localStorage.setItem('previs3d:simple-text', simple ? '1' : '0'); } catch { /* not kept */ } }}),
    ` ${t('Minimal text (more faithful: it invents nothing)')}`);
  const mood = moodField();
  // v101: corrections in words (the user: "take away the lamp; the wardrobe is wood, it does not reflect"), and the LoRAs' weight
  const fixBox = h('textarea', {class: 'field', style: 'min-height:54px', placeholder: t('E.g. remove the lamp on the right; the wardrobe is matt wood, not glass: no reflections on it (any language: Deepy puts it in English)')});
  fixBox.value = last.fix ?? '';
  const fixRow = h('div', {class: 'field-stack'}, h('span', {}, t('Corrections')), fixBox,
    h('p', {class: 'note'}, t('Things to change or take away. The edit models (Qwen Image Edit 2511, Ideogram) follow them best; the Qwen 2.1 passes, with little change, can hardly take things away.')));
  let loraScale = last.lora_scale ?? (() => { try { return +(localStorage.getItem('previs3d:lora-scale') ?? 1); } catch { return 1; } })();
  if (!Number.isFinite(loraScale)) loraScale = 1;
  const loraRange = h('input', {type: 'range', min: 0, max: 1.5, step: 0.05, value: loraScale});
  const loraValue = h('input', {type: 'number', class: 'number', min: 0, max: 150, step: 5, value: Math.round(loraScale * 100)});
  const loraEffect = h('span', {class: 'muted small'});
  const setLoraScale = (value) => {
    loraScale = Math.max(0, Math.min(1.5, value));
    loraRange.value = loraScale;
    loraValue.value = Math.round(loraScale * 100);
    try { localStorage.setItem('previs3d:lora-scale', String(loraScale)); } catch { /* not kept */ }
    showLoras();
  };
  loraRange.addEventListener('input', () => setLoraScale(+loraRange.value));
  loraValue.addEventListener('change', () => setLoraScale((+loraValue.value || 0) / 100));
  // v105: the 2511's realism LoRA can be chosen here too (it was only in the Realistic dialog: with none set, the slider never showed)
  const editLora = h('input', {type: 'text', class: 'field', value: state.status?.config?.realism_lora || '', placeholder: t('File name in WanGP’s LoRA folder for Qwen Image Edit, or a URL')});
  editLora.addEventListener('change', () => api.saveSettings({realism_lora: editLora.value.trim()}).then((saved) => { state.status.config = saved; showLoras(); }).catch(fail));
  const editLoraRow = h('div', {class: 'field-stack'}, h('span', {}, t('Realism LoRA (Qwen Image Edit 2511)')), editLora,
    realismLoraButton((file) => { editLora.value = file; showLoras(); }),
    h('p', {class: 'note'}, t('Empty: the 2511 works without a LoRA. For example Anything2Real for Qwen Edit 2511, in WanGP’s LoRA folder for Qwen Image Edit.')));
  const loraScaleRow = h('div', {class: 'field-stack'},
    h('label', {class: 'field'}, h('span', {}, t('Weight of the LoRAs (%)')), loraRange, loraValue),
    loraEffect,
    h('p', {class: 'note'}, t('100 % is the weight in the settings; lower it if the LoRA invents lights or reflections; 0 = without LoRA.')));
  // v79: Ideogram 4.6 has no strength: the change slider gives way to Snapback (copy back the pixels it left alone)
  let snapback = last.snapback ?? false;
  const snapRow = h('label', {class: 'plain', title: t('Ideogram copies back the pixels it did not edit: safer, but it may keep more of the old look')},
    h('input', {type: 'checkbox', checked: snapback, onchange: (event) => { snapback = event.target.checked; }}), ` ${t('Snapback: keep the pixels it does not edit')}`);
  const changeRow = h('label', {class: 'field'}, h('span', {}, t('How much it may change')), range, value);
  const ideogramNote = h('p', {class: 'note'}, t('Ideogram 4.6 edits by instructions and has no “how much it may change”: it is told to change only the look and keep every thing.'));
  const loraNote = h('p', {class: 'note'});
  // v87: the finish has its own LoRAs (a phase of its own: a film texture LoRA, for example), kept in the settings
  const polishLoras = h('input', {type: 'text', class: 'field', value: state.status?.config?.polish_loras || '', placeholder: 'krea2_film_texture_qwen21_r64_000002500.safetensors:0.8'});
  polishLoras.addEventListener('change', () => api.saveSettings({polish_loras: polishLoras.value.trim()}).then((saved) => { state.status.config = saved; }).catch(fail));
  const polishLoraRow = h('div', {class: 'field-stack'}, h('span', {}, t('LoRAs of the finish (Qwen Image 2.1)')), polishLoras,
    h('p', {class: 'note'}, t('Only for this phase (and the finish of “All at once”), apart from those of Texture + realism. Files, separated by commas, each with :strength. Empty: none.')));
  const showLoras = () => {
    const config = state.status?.config || {};
    polishLoraRow.hidden = !model.value.startsWith('qwen_image_21');
    const loras = model.value === 'qwen_image_edit_plus2_20B' ? config.realism_lora : '';
    loraNote.textContent = loras ? t('LoRAs: {loras}', {loras}) : '';
    loraNote.hidden = !loras;
    // v101: what the slider makes of each LoRA's weight in this run
    const scaled = (text) => String(text || '').split(/,\s*(?=\S)/).filter((part) => part.trim()).map((part) => {
      const match = part.trim().match(/^(.*?):(\d+(?:\.\d+)?)$/);
      const [name, weight] = match ? [match[1], +match[2]] : [part.trim(), 1];
      return `${name.split(/[\\/]/).pop()}: ${(weight * loraScale).toFixed(2)}`;
    }).join(', ');
    const list = model.value === 'qwen_image_edit_plus2_20B'
      ? (config.realism_lora ? scaled(`${config.realism_lora}:${config.realism_lora_strength || 0.85}`) : '')
      : model.value.startsWith('qwen_image_21') ? scaled(config.polish_loras) : '';
    const edit = model.value === 'qwen_image_edit_plus2_20B';
    editLoraRow.hidden = !edit;
    loraScaleRow.hidden = !list && !edit;
    loraRange.disabled = loraValue.disabled = !list;
    loraEffect.textContent = list ? (loraScale < 0.02 ? t('This run: without LoRA') : t('This run: {loras}', {loras: list}))
      : edit ? t('No realism LoRA is set: this run is without LoRA. Write its file above to use one.') : '';
  };
  const syncModel = () => {
    const ideogram = model.value === 'ideogram4_6';
    changeRow.hidden = ideogram || model.value === 'qwen_image_edit_plus2_20B';  // v84: a plain edit, no strength
    showLoras();
    snapRow.hidden = ideogramNote.hidden = !ideogram;
  };
  model.addEventListener('change', syncModel);
  const realistic = frame.realistic || [];
  const start = realistic[base];
  const made = tried !== null ? realistic[tried] : null;
  // the starting picture and the try, one at a time (click to swap)
  let showing = made ? 'tried' : 'base';
  const picture = h('img', {alt: '', style: 'width:100%;border-radius:6px;cursor:pointer'});
  const which = h('div', {class: 'chips'});
  const show = () => {
    picture.src = api.fileUrl(state.scene.id, showing === 'tried' ? made : start);
    which.replaceChildren(...[
      h('button', {class: showing === 'base' ? 'on' : '', onclick: () => { showing = 'base'; show(); }}, t('Starting picture (version {count})', {count: base + 1})),
      made ? h('button', {class: showing === 'tried' ? 'on' : '', onclick: () => { showing = 'tried'; show(); }}, t('More real (version {count})', {count: tried + 1})) : null].filter(Boolean));
  };
  picture.addEventListener('click', () => { if (made) { showing = showing === 'tried' ? 'base' : 'tried'; show(); } });
  show();
  // v226: sharpened at the end, at its own size (Kandinsky ImageSR 2.0 Flash ×1, WanGP 24)
  const remembered = (() => { try { return JSON.parse(localStorage.getItem('previs3d.sharpen') || '{}'); } catch { return {}; } })();
  // v292: the people with a real photo kept as they were (their faces), laid back over the new picture
  const withPhotoPeople = (frame.snapshot?.objects || []).some((item) => item.type === 'figure' && item.photo);
  const keepPeople = h('input', {type: 'checkbox', checked: true});
  const keepPeopleRow = withPhotoPeople ? h('label', {class: 'check', title: t('The people who have a real photo stay as the picture before had them (their faces right): they are laid back over the new picture, faded in at their edges.')},
    keepPeople, t('Keep the people as they were (their faces)')) : null;
  const finish = h('input', {type: 'checkbox', checked: !!remembered.on});
  const creativity = h('input', {type: 'range', min: 0, max: 8, step: 1, value: remembered.creativity ?? 3});
  const creativityValue = h('span', {class: 'muted'}, String(creativity.value));
  const remember = () => { creativityValue.textContent = creativity.value; try { localStorage.setItem('previs3d.sharpen', JSON.stringify({on: finish.checked, creativity: +creativity.value})); } catch { /* private window */ } };
  finish.addEventListener('change', remember);
  creativity.addEventListener('input', remember);
  const sharpenRow = h('div', {class: 'field-stack'},
    keepPeopleRow,
    h('label', {class: 'check'}, finish, t('Then sharpen it at its own size (ImageSR 2.0 Flash ×1)')),
    h('div', {class: 'row', style: 'align-items:center;gap:8px'}, h('span', {}, t('Creativity')), creativity, creativityValue),
    h('p', {class: 'note'}, t('Finer real detail (skin, fabric, wood) without changing the size. Low creativity keeps small text and thin lines as they are; high may invent texture. It needs WanGP 24.')),
    h('button', {class: 'plain small', type: 'button', onclick: async () => {
      try {
        const job = await api.sharpen(state.scene.id, frame.id, base, +creativity.value);
        closeDialog();
        state.jobs.push(job);
        renderJobs();
        renderFrames();
        pollJobs();
        toast(t('Sharpening version {count}: it becomes a new version.', {count: base + 1}));
      } catch (error) { fail(error); }
    }}, t('Only sharpen this one')),
    // v293: faithful enlarging of this version (WinkyUpscaler 2)
    h('div', {class: 'actions'}, ...[2, 4].map((factor) => h('button', {class: 'plain small', type: 'button', onclick: async () => {
      if (!state.status?.winky) { toast(t('Download WinkyUpscaler 2 first: Models → Faithful enlarging.'), 'error'); return; }
      try {
        const job = await api.enlarge(state.scene.id, frame.id, base, factor);
        closeDialog(); state.jobs.push(job); renderJobs(); renderFrames(); pollJobs();
        toast(t('Enlarging version {count} ×{factor}, nothing invented: it becomes a new version.', {count: base + 1, factor}));
      } catch (error) { fail(error); }
    }}, t('Only enlarge this one ×{factor}, faithful (WinkyUpscaler)', {factor})))));
  const run = async () => {
    try {
      const job = await api.polish(state.scene.id, frame.id, base, change, model.value, state.scene.prompt || '', style, snapback, simple, mood.value(), fixBox.value.trim(), loraScale, finish.checked, +creativity.value, style ? styleUse.value : 'look', keepPeople.checked);
      polishAfter.set(job.id, {base, change, model: model.value, style, styleUse: styleUse.value, snapback, simple, fix: fixBox.value, lora_scale: loraScale});
      closeDialog();
      state.jobs.push(job);
      renderJobs();
      renderFrames();
      pollJobs();
      toast(t('Making version {count} more real: when it is done you see it next to the starting one.', {count: base + 1}));
    } catch (error) { fail(error); }
  };
  const discard = async () => {  // the try is not kept: it goes, so the versions stay clean
    const updated = await api.removeVersion(state.scene.id, frame.id, tried);
    Object.assign(frame, updated);
    const stored = state.frames.find((entry) => entry.id === frame.id);
    if (stored) Object.assign(stored, updated);
    renderFrames();
  };
  const buttons = made
    ? [h('button', {class: 'plain', title: t('This try is not kept: back to the starting picture'),
        onclick: async () => { try { await discard(); closeDialog(); polishDialog(frame, base, null, {change, model: model.value, style, styleUse: styleUse.value, snapback, simple}); } catch (error) { fail(error); } }}, t('Back to the starting one')),
      h('button', {class: 'plain', title: t('This try is not kept: another one from the starting picture, with the change set here'),
        onclick: async () => { try { await discard(); await run(); } catch (error) { fail(error); } }}, t('Try again from the start')),
      h('button', {class: 'plain', onclick: closeDialog, title: t('Keep it as a version and close')}, t('Close')),
      h('button', {class: 'primary', title: t('Keep this one: the next try starts from it'),
        onclick: () => { closeDialog(); polishDialog(frame, tried, null, {change, model: model.value, style, styleUse: styleUse.value, snapback, simple}); }}, t('OK, keep it'))]
    : [h('button', {class: 'plain', onclick: closeDialog}, t('Cancel')), h('button', {class: 'primary', onclick: run}, t('Make it more real'))];
  openDialog(h('h3', {}, t('Make it more real'), h('span', {class: 'muted'}, ` · ${t('from version {count}', {count: base + 1})}`)),
    picture, which,
    h('p', {class: 'note'}, made
      ? t('Click the picture to swap between the starting one and the try. Not right: try again from the start (you can change how much it may change) or go back to the starting one. Right: OK, keep it, and the next try starts from this one.')
      : t('One more pass over this picture, starting from it: one coherent light across the picture, soft shadows and contact shadows, real textures, seamless edges. Low change keeps everything; above 0.55 small things may start to change.')),
    changeRow,
    h('label', {class: 'field'}, h('span', {}, t('Model')), model),
    ideogramNote, snapRow, loraNote, editLoraRow, loraScaleRow, polishLoraRow, simpleRow, mood.row, fixRow, sharpenRow,
    h('div', {class: 'field-stack'}, h('span', {}, t('Style from')), styleRow,
      h('label', {class: 'field'}, h('span', {}, t('What it takes')), styleUse), styleNote),
    h('div', {class: 'buttons'}, ...buttons));
  syncModel();
}

// The review of a realistic picture, object by object (v45). The frame's object-id map says which object each pixel shows: click a thing
// on the picture (or its row) to see it outlined, next to the close-up of it from the room's photos. Tick what does not match, say how it
// should be, and it is repainted alone, inside its own mask; an area drawn on the picture (something that should not be there) is
// repainted too. The automatic check's findings come ticked.
// A colour in plain English for a prompt ("#efede8" -> "off-white"), as the server's colour_words does
function colourName(hex) {
  const [r, g, b] = [1, 3, 5].map((at) => parseInt(hex.slice(at, at + 2), 16) / 255);
  const max = Math.max(r, g, b), min = Math.min(r, g, b), light = (max + min) / 2, delta = max - min;
  const saturation = delta === 0 ? 0 : delta / (1 - Math.abs(2 * light - 1));
  if (light > 0.84 && saturation < 0.45) return saturation > 0.08 ? 'off-white' : 'white';
  const shade = light < 0.18 ? 'very dark ' : light < 0.38 ? 'dark ' : light > 0.72 ? 'light ' : '';
  if (saturation < 0.12) return light < 0.12 ? 'black' : `${shade}grey`;
  let hue = max === r ? ((g - b) / delta) % 6 : max === g ? (b - r) / delta + 2 : (r - g) / delta + 4;
  hue = (hue * 60 + 360) % 360;
  let name = hue < 15 || hue >= 345 ? 'red' : hue < 40 ? 'orange' : hue < 65 ? 'yellow' : hue < 170 ? 'green' : hue < 260 ? 'blue' : hue < 300 ? 'purple' : 'pink';
  if (['orange', 'red', 'yellow'].includes(name) && light < 0.66 && saturation < 0.65) name = 'brown';
  else if (['orange', 'yellow'].includes(name) && saturation < 0.6) name = 'beige';
  return `${shade}${name}`;
}

// Where a thing is in the room's photos, marked by hand (v47; v52 also from the inspector; v56 freehand and by name): choose the photo
// where it is seen best, then a box around it, its outline drawn freehand, or its name for SAM 3 (WanGP's Magic Mask), which outlines
// every one it finds: click the one you mean. onUse(photo, choice) gets {box} in thousandths, {points} as shares, or {found, color};
// it may throw: the error is shown and the picker stays open.
function photoPicker({name, hint = '', objectId, photos, hidden = [], spot, overlay = false, title = '', onUse, onCancel, others = [], onUseMany = null}) {
  photos = [...photos];
  hidden = [...hidden];
  let photo = spot?.picture && photos.includes(spot.picture) ? spot.picture : photos[0] || null;
  let tool = 'box';
  let choice = null;  // {box: [x0, y0, x1, y1] as shares} | {points} | {found, color, box}
  let finds = null;   // SAM 3's answer for this photo: {finds (path), found: [{color, box, share}], pixels (ImageData)}
  const fromSpot = (path) => (spot?.picture === path ? {box: spot.box.map((value) => value / 1000)} : null);
  choice = fromSpot(photo);
  const image = h('img', {alt: ''});
  const marks = h('canvas', {class: 'review-overlay drawing'});
  const context = () => marks.getContext('2d');
  const paint = () => {
    const c = context();
    c.clearRect(0, 0, marks.width, marks.height);
    c.lineWidth = Math.max(2, marks.width / 300);
    c.lineJoin = 'round';
    if (finds?.pixels) {  // every find tinted, the chosen one in yellow
      const tint = new ImageData(marks.width, marks.height);
      const source = finds.pixels.data;
      for (let at = 0; at < source.length; at += 4) {
        if (!source[at] && !source[at + 1] && !source[at + 2]) continue;
        const mine = choice?.color && Math.abs(source[at] - choice.color[0]) <= 8 && Math.abs(source[at + 1] - choice.color[1]) <= 8 && Math.abs(source[at + 2] - choice.color[2]) <= 8;
        tint.data[at] = mine ? 245 : source[at]; tint.data[at + 1] = mine ? 195 : source[at + 1]; tint.data[at + 2] = mine ? 40 : source[at + 2];
        tint.data[at + 3] = mine ? 150 : 70;
      }
      c.putImageData(tint, 0, 0);
    }
    if (!choice) return;
    c.strokeStyle = 'rgb(245, 195, 40)';
    c.fillStyle = 'rgba(245, 195, 40, 0.18)';
    if (choice.points) {
      c.beginPath();
      const drawn = choice.open && hover ? [...choice.points, hover] : choice.points;
      drawn.forEach(([x, y], index) => (index ? c.lineTo(x * marks.width, y * marks.height) : c.moveTo(x * marks.width, y * marks.height)));
      if (!choice.open) { c.closePath(); c.fill(); }
      c.stroke();
      if (choice.open) {  // the first corner: click it again to close the outline
        const [x, y] = choice.points[0];
        c.beginPath();
        c.arc(x * marks.width, y * marks.height, Math.max(5, marks.width / 120), 0, Math.PI * 2);
        c.fillStyle = 'rgb(245, 195, 40)';
        c.fill();
      }
    } else if (choice.box && !choice.found) {
      const [x0, y0, x1, y1] = choice.box;
      c.fillRect(x0 * marks.width, y0 * marks.height, (x1 - x0) * marks.width, (y1 - y0) * marks.height);
      c.strokeRect(x0 * marks.width, y0 * marks.height, (x1 - x0) * marks.width, (y1 - y0) * marks.height);
    }
  };
  const loadFinds = (path) => new Promise((resolve) => {
    const picture = new Image();
    picture.onload = () => {
      const canvas = h('canvas', {width: marks.width, height: marks.height});
      const c = canvas.getContext('2d', {willReadFrequently: true});
      c.imageSmoothingEnabled = false;
      c.drawImage(picture, 0, 0, marks.width, marks.height);
      resolve(c.getImageData(0, 0, marks.width, marks.height));
    };
    picture.src = `${api.fileUrl(state.scene.id, path)}&v=${Date.now()}`;
  });
  const thumbnailOf = (path) => {
    const thumbnail = h('img', {src: api.fileUrl(state.scene.id, path), alt: '', 'data-photo': path});
    thumbnail.addEventListener('click', () => { photo = path; choice = fromSpot(path); finds = null; findNote.textContent = ''; showAssign(); show(); });
    // v57: a photo that shows things that are not so is put aside: no longer offered, nor used for close-ups (it can come back)
    const aside = h('button', {class: 'thumb-aside', type: 'button', title: t('This photo shows things that are not so: put it aside')}, '×');
    aside.addEventListener('click', async (event) => {
      event.stopPropagation();
      if (!objectId) return;
      try {
        await api.hidePhoto(state.scene.id, objectId, path, true);
        photos = photos.filter((entry) => entry !== path);
        hidden.push(path);
        holder.remove();
        renderHidden();
        if (photo === path) { photo = photos[0] || null; choice = fromSpot(photo); finds = null; show(); }
      } catch (error) { fail(error); }
    });
    const holder = h('span', {class: 'thumb-holder'}, thumbnail, objectId ? aside : null);
    return holder;
  };
  const hiddenRow = h('div', {class: 'review-hidden'});
  const renderHidden = () => {
    hiddenRow.replaceChildren(...(hidden.length ? [h('span', {class: 'muted'}, t('Put aside:')), ...hidden.map((path) => {
      const back = h('button', {class: 'plain small', type: 'button', title: t('Use this photo again')}, h('img', {src: api.fileUrl(state.scene.id, path), alt: ''}), ' ↩');
      back.addEventListener('click', async () => {
        try {
          await api.hidePhoto(state.scene.id, objectId, path, false);
          hidden = hidden.filter((entry) => entry !== path);
          photos.push(path);
          upload.before(thumbnailOf(path));
          renderHidden();
        } catch (error) { fail(error); }
      });
      return back;
    })] : []));
  };
  // Any photo of the user's own (v53): kept with the room's photos, to mark the thing on
  const upload = h('label', {class: 'review-add', title: t('A photo of your own where it is seen clearly: it is kept with the room\'s photos')}, t('+ Your photo'),
    h('input', {type: 'file', accept: 'image/png,image/jpeg,image/webp', hidden: true, onchange: async (event) => {
      const file = event.target.files[0];
      event.target.value = '';
      if (!file) return;
      try {
        const added = await api.addRoomPhoto(state.scene.id, objectId, file);
        photos.push(added.photo);
        upload.before(thumbnailOf(added.photo));
        photo = added.photo;
        choice = null;
        finds = null;
        show();
      } catch (error) { fail(error); }
    }}));
  const strip = h('div', {class: 'review-strip'}, ...photos.map(thumbnailOf), objectId ? upload : null);
  const show = () => {
    if (!photo) return;
    image.onload = () => { marks.width = image.naturalWidth; marks.height = image.naturalHeight; paint(); };
    image.src = api.fileUrl(state.scene.id, photo);
    strip.querySelectorAll('img[data-photo]').forEach((node) => node.classList.toggle('on', node.dataset.photo === photo));
  };

  // Tools: a box, freehand outline, by name (SAM 3)
  const findText = h('input', {type: 'text', value: hint, placeholder: t('In Catalan or English, e.g. bed, wardrobe, lamp'), title: t('SAM 3 understands names in English: what you write is put into English for it')});
  const findButton = h('button', {class: 'plain', type: 'button'}, t('Find'));
  const findNote = h('span', {class: 'muted'});
  const findRow = h('div', {class: 'review-find', hidden: true}, findText, findButton, findNote);
  const toolButtons = [['box', t('Box (area)')], ['lines', t('Lines')], ['free', t('Freehand')], ['name', t('By name (SAM 3)')]].map(([key, label]) => {
    const button = h('button', {class: 'plain', type: 'button', 'data-tool': key,
      title: key === 'lines' ? t('Click corner by corner around it; click the first corner again (or double-click, or Enter) to close it. Backspace takes back a corner, Esc starts again') : ''}, label);
    button.addEventListener('click', () => setTool(key));
    return button;
  });
  const setTool = (key) => {
    tool = key;
    toolButtons.forEach((button) => button.classList.toggle('on', button.dataset.tool === key));
    findRow.hidden = key !== 'name';
    marks.classList.toggle('drawing', key !== 'name');
    if (key !== 'name' && choice?.found) choice = null;
    if (key !== 'name') finds = null;
    if (choice?.open) choice = null;
    hover = null;
    paint();
  };
  const find = async () => {
    const words = findText.value.trim();
    if (!words || !photo) return;
    findButton.disabled = true;
    findNote.textContent = t('Looking…');
    try {
      let job = await api.findInPhoto(state.scene.id, photo, words);
      while (['queued', 'running'].includes(job.status)) { await new Promise((resolve) => setTimeout(resolve, 1000)); job = await api.job(job.id); }
      if (job.status === 'error') throw new Error(job.error);
      const result = job.result || {};
      if (result.picture !== photo) return;
      finds = {...result, pixels: await loadFinds(result.finds)};
      choice = result.found.length ? {found: result.finds, color: result.found[0].color, box: result.found[0].box.map((value) => value / 1000)} : null;
      findNote.textContent = !result.found.length ? t('Nothing found: try another word, or draw it') : result.found.length === 1 ? t('Found one') : t('Found {count}: click the one you mean', {count: result.found.length});
      if (result.written && result.text && result.text.toLowerCase() !== result.written.toLowerCase()) findNote.textContent += ` (${t('SAM 3 looked for «{word}»', {word: result.text})})`;
      showAssign();
      paint();
    } catch (error) { findNote.textContent = ''; fail(error); }
    findButton.disabled = false;
  };
  findButton.addEventListener('click', find);
  findText.addEventListener('keydown', (event) => { if (event.key === 'Enter') { event.preventDefault(); find(); } });

  let from = null, hover = null;
  const at = (event) => {
    const rect = marks.getBoundingClientRect();
    return [Math.max(0, Math.min(1, (event.clientX - rect.left) / rect.width)), Math.max(0, Math.min(1, (event.clientY - rect.top) / rect.height))];
  };
  marks.addEventListener('pointerdown', (event) => {
    const here = at(event);
    if (tool === 'name') {  // pick the find under the pointer
      if (!finds?.pixels) return;
      const index = (Math.min(marks.height - 1, Math.floor(here[1] * marks.height)) * marks.width + Math.min(marks.width - 1, Math.floor(here[0] * marks.width))) * 4;
      const colour = [...finds.pixels.data.slice(index, index + 3)];
      const picked = finds.found.find((entry) => Math.max(...entry.color.map((value, channel) => Math.abs(value - colour[channel]))) <= 8);
      if (picked) { choice = {found: finds.finds, color: picked.color, box: picked.box.map((value) => value / 1000)}; paint(); }
      return;
    }
    if (tool === 'lines') {  // v65: corner by corner, as in the review's areas
      if (!choice?.points || !choice.open) choice = {points: [here], open: true};
      else {
        const [fx, fy] = choice.points[0];
        if (choice.points.length >= 3 && Math.hypot(here[0] - fx, here[1] - fy) < 0.02) choice.open = false;
        else choice.points.push(here);
      }
      paint();
      return;
    }
    marks.setPointerCapture(event.pointerId);
    from = here;
    choice = tool === 'free' ? {points: [here]} : {box: [...here, ...here]};
    paint();
  });
  marks.addEventListener('dblclick', () => { if (tool === 'lines' && choice?.open && choice.points.length >= 3) { choice.open = false; paint(); } });
  const onLinesKey = (event) => {
    if (tool !== 'lines' || !choice?.open || !panel.isConnected) return;
    if (event.key === 'Enter' && choice.points.length >= 3) { event.preventDefault(); choice.open = false; paint(); }
    else if (event.key === 'Backspace') { event.preventDefault(); choice.points.pop(); if (!choice.points.length) choice = null; paint(); }
    else if (event.key === 'Escape') { event.preventDefault(); event.stopPropagation(); choice = null; paint(); }
  };
  document.addEventListener('keydown', onLinesKey, true);
  marks.addEventListener('pointermove', (event) => {
    if (tool === 'lines' && choice?.open) { hover = at(event); paint(); return; }
    if (!from) return;
    const [x, y] = at(event);
    if (tool === 'free') {
      const [lx, ly] = choice.points[choice.points.length - 1];
      if (Math.hypot(x - lx, y - ly) > 0.003) choice.points.push([x, y]);
    } else choice.box = [Math.min(from[0], x), Math.min(from[1], y), Math.max(from[0], x), Math.max(from[1], y)];
    paint();
  });
  marks.addEventListener('pointerup', () => { from = null; });

  // v285 (the user: «SAM 3 finds 3 tables in different colours: how could I give all three at once, each to its own?»): with two
  // finds or more, one row each (its colour and where it is) and which object it is; «Give them all» marks each object with its own
  const assignBox = h('div', {class: 'review-assign', hidden: true});
  const showAssign = () => {
    assignBox.replaceChildren();
    const found = finds?.found || [];
    if (!onUseMany || found.length < 2) { assignBox.hidden = true; return; }
    const people = [{id: objectId, name}, ...others.filter((entry) => entry.id !== objectId)];
    const sideOf = (box) => { const middle = (box[0] + box[2]) / 2000; return middle < 0.36 ? t('on the left') : middle > 0.64 ? t('on the right') : t('in the middle'); };
    const ordered = [...found].sort((a, b) => (a.box[0] + a.box[2]) - (b.box[0] + b.box[2]));
    const selects = ordered.map((entry, index) => {
      const select = h('select', {}, h('option', {value: ''}, t('— none —')),
        ...people.map((person) => h('option', {value: person.id}, person.name)));
      // a guess: the one marked now for this object, the others in the list's order
      const mine = choice?.color && choice.color.every((value, k) => Math.abs(value - entry.color[k]) <= 8);
      select.value = mine ? objectId : '';
      select.dataset.index = String(index);
      return select;
    });
    const used = new Set(selects.map((select) => select.value).filter(Boolean));
    let next = 0;
    selects.forEach((select) => {
      if (select.value) return;
      while (next < people.length && used.has(people[next].id)) next += 1;
      if (next < people.length) { select.value = people[next].id; used.add(people[next].id); }
    });
    const give = h('button', {class: 'primary', type: 'button'}, t('Give them all'));
    give.addEventListener('click', async () => {
      const chosen = selects.map((select, index) => ({objectId: select.value, payload: {found: finds.finds, color: ordered[index].color}})).filter((entry) => entry.objectId);
      const ids = chosen.map((entry) => entry.objectId);
      if (!chosen.length) { toast(t('Choose which object each find is.')); return; }
      if (new Set(ids).size !== ids.length) { toast(t('Two finds are given to the same object: choose a different one for each.')); return; }
      give.disabled = true;
      try { await onUseMany(photo, chosen); } catch (error) { fail(error); }
      give.disabled = false;
    });
    assignBox.append(h('p', {class: 'note'}, t('SAM 3 found {count}: say which object each one is, and give them all at once.', {count: found.length})),
      ...ordered.map((entry, index) => h('div', {class: 'actions', style: 'align-items:center;margin:2px 0'},
        h('span', {style: `display:inline-block;width:18px;height:18px;border-radius:4px;background:rgb(${entry.color.join(',')});border:1px solid #0006`}),
        h('span', {class: 'muted', style: 'min-width:150px'}, t('Find {number}, {side}', {number: index + 1, side: sideOf(entry.box)})), selects[index])),
      h('div', {class: 'actions'}, give));
    assignBox.hidden = false;
  };
  const use = h('button', {class: 'primary', type: 'button'}, t('Use this'));
  use.addEventListener('click', async () => {
    let payload = null;
    if (choice?.found) payload = {found: choice.found, color: choice.color};
    else if (choice?.points && choice.points.length >= 3) { choice.open = false; payload = {points: choice.points.map(([x, y]) => [+x.toFixed(4), +y.toFixed(4)])}; }
    else if (choice?.box && choice.box[2] - choice.box[0] >= 0.01 && choice.box[3] - choice.box[1] >= 0.01) payload = {box: choice.box.map((value) => Math.round(value * 1000))};
    if (!payload) { toast(t('Mark the object first: a box, its outline, or find it by name.')); return; }
    use.disabled = true;
    try { await onUse(photo, payload); } catch (error) { fail(error); }
    use.disabled = false;
  });
  const panel = h('div', {class: overlay ? 'review-pick' : 'review-pick inline'},
    h('h4', {}, title || t('Where is {name}? Choose the photo where it is seen best (or upload one of yours) and mark the whole of it: a box, its outline in lines or freehand, or by name.', {name})),
    strip, hiddenRow,
    h('div', {class: 'review-tools'}, h('span', {class: 'muted'}, t('Mark it:')), ...toolButtons),
    findRow, assignBox,
    h('div', {class: 'review-picture'}, image, marks),
    h('div', {class: 'buttons'}, h('button', {class: 'plain', type: 'button', onclick: onCancel}, t('Cancel')), use));
  setTool('box');
  renderHidden();
  show();
  return panel;
}

async function reviewDialog(frame, version) {
  let data;
  try { data = await api.review(state.scene.id, frame.id, version); } catch (error) { fail(error); return; }
  const load = (src) => new Promise((resolve, reject) => { const image = new Image(); image.onload = () => resolve(image); image.onerror = reject; image.src = src; });
  let picture, ids;
  try { [picture, ids] = await Promise.all([load(api.fileUrl(state.scene.id, data.picture)), load(api.fileUrl(state.scene.id, data.ids))]); } catch (error) { fail(error); return; }
  const width = ids.naturalWidth, height = ids.naturalHeight;
  const reader = h('canvas', {width, height});
  const readerContext = reader.getContext('2d', {willReadFrequently: true});
  readerContext.drawImage(ids, 0, 0);
  const codes = readerContext.getImageData(0, 0, width, height).data;
  const byId = new Map(data.objects.map((entry) => [entry.id, entry]));
  const objectAt = (x, y) => {
    const at = (Math.min(height - 1, Math.floor(y * height)) * width + Math.min(width - 1, Math.floor(x * width))) * 4;
    return data.objects.find((entry) => Math.max(...entry.color.map((value, channel) => Math.abs(value - codes[at + channel]))) <= 12) || null;
  };
  // v64, the reference map: every object in view numbered (things first, as in the list), its number where the region is thickest
  // along its middle row, and its share of the frame (the larger ones are painted first)
  const MAP_TINTS = ['#e6463c', '#3c96e6', '#5abe5a', '#f0b428', '#aa5ad2', '#28bebe', '#f078aa', '#967846', '#78a028', '#e68232',
    '#5064dc', '#c83c78', '#3c8c6e', '#beaa78', '#6e6e6e', '#d25a28'];
  const numberOf = new Map(data.objects.map((entry, index) => [entry.id, index + 1]));
  const tintOf = (entry) => MAP_TINTS[(numberOf.get(entry.id) - 1) % MAP_TINTS.length];
  const spots = new Map();
  {
    const rows = new Map(data.objects.map((entry) => [entry.id, {count: new Uint32Array(height), sum: new Float64Array(height), total: 0}]));
    for (let y = 0; y < height; y += 1) {
      for (let x = 0; x < width; x += 1) {
        const at = (y * width + x) * 4;
        const entry = data.objects.find((item) => Math.abs(item.color[0] - codes[at]) <= 12 && Math.abs(item.color[1] - codes[at + 1]) <= 12 && Math.abs(item.color[2] - codes[at + 2]) <= 12);
        if (!entry) continue;
        const row = rows.get(entry.id);
        row.count[y] += 1; row.sum[y] += x; row.total += 1;
      }
    }
    for (const [id, row] of rows) {
      if (!row.total) continue;
      let seen = 0, y = 0;
      while (y < height - 1 && seen + row.count[y] < row.total / 2) { seen += row.count[y]; y += 1; }
      while (y < height - 1 && !row.count[y]) y += 1;
      spots.set(id, {x: row.sum[y] / Math.max(1, row.count[y]) / width, y: y / height, share: row.total / (width * height)});
    }
  }
  let showNumbers = true;
  const masks = new Map();
  const maskOf = (entry) => {
    if (!masks.has(entry.id)) {
      const image = new ImageData(width, height);
      for (let at = 0; at < codes.length; at += 4) {
        if (Math.abs(codes[at] - entry.color[0]) <= 12 && Math.abs(codes[at + 1] - entry.color[1]) <= 12 && Math.abs(codes[at + 2] - entry.color[2]) <= 12) {
          image.data[at] = 245; image.data[at + 1] = 195; image.data[at + 2] = 40; image.data[at + 3] = 120;
        }
      }
      masks.set(entry.id, image);
    }
    return masks.get(entry.id);
  };
  // ref: what the thing should look like. "alone": the object drawn alone and whole (as Clay from the photo draws it before the mesh,
  // or a picture of the user's own), "crop": the close-up from the room's photos, "none"
  const paintedBefore = (() => { try { return new Set(JSON.parse(localStorage.getItem(`previs3d:painted:${state.scene.id}:${frame.id}`) || '[]')); } catch { return new Set(); } })();
  const choices = new Map(data.objects.map((entry) => [entry.id, {on: entry.off !== null && entry.off !== undefined && !paintedBefore.has(entry.id),
    text: entry.description || entry.words.replace(/^the /, ''), ref: entry.alone ? 'alone' : entry.look ? 'crop' : 'none', busy: false}]));
  const stamp = Date.now();
  // the things already painted in this frame's review (step by step): marked, so the user sees what is left
  const paintedKey = `previs3d:painted:${state.scene.id}:${frame.id}`;
  let painted = new Set();
  try { painted = new Set(JSON.parse(localStorage.getItem(paintedKey) || '[]')); } catch { /* storage may be off */ }
  const savePainted = () => { try { localStorage.setItem(paintedKey, JSON.stringify([...painted])); } catch { /* storage may be off */ } };
  // Drawn areas (v47): a box, straight lines (click corner by corner, close on the first one, or double-click) or freehand. Each one
  // takes away what is inside it (bare wall and floor), or is filled with a thing of the room (its picture alone or its close-up): the
  // wardrobe that should reach the whole wall, a thing the realistic pass made up.
  const zones = [];
  let selected = null, tool = '', start = null, dragging = null, hover = null;
  const things = data.objects.filter((entry) => entry.kind === 'thing');

  const overlay = h('canvas', {class: 'review-overlay', width, height});
  const context = overlay.getContext('2d');
  const outline = (zone) => zone.points || [[zone.box[0], zone.box[1]], [zone.box[2], zone.box[1]], [zone.box[2], zone.box[3]], [zone.box[0], zone.box[3]]];
  const draw = () => {
    context.clearRect(0, 0, width, height);
    if (selected && byId.has(selected)) context.putImageData(maskOf(byId.get(selected)), 0, 0);
    if (showNumbers) {
      const radius = Math.max(9, height / 34);
      context.font = `bold ${Math.round(radius * 1.15)}px sans-serif`;
      context.textAlign = 'center';
      context.textBaseline = 'middle';
      for (const entry of data.objects) {
        const spot = spots.get(entry.id);
        if (!spot || spot.share < 0.002) continue;
        context.beginPath();
        context.arc(spot.x * width, spot.y * height, radius, 0, Math.PI * 2);
        context.fillStyle = tintOf(entry);
        context.fill();
        context.lineWidth = 2;
        context.strokeStyle = 'white';
        context.stroke();
        context.fillStyle = 'white';
        context.fillText(String(numberOf.get(entry.id)), spot.x * width, spot.y * height + 1);
      }
      context.textAlign = 'start';
      context.textBaseline = 'alphabetic';
    }
    context.lineWidth = Math.max(2, width / 400);
    context.lineJoin = 'round';
    for (const [number, zone] of zones.entries()) {
      const points = outline(zone);
      context.beginPath();
      points.forEach(([x, y], index) => (index ? context.lineTo(x * width, y * height) : context.moveTo(x * width, y * height)));
      context.closePath();
      context.fillStyle = zone.fill ? 'rgba(60, 150, 230, 0.28)' : 'rgba(230, 70, 60, 0.25)';
      context.strokeStyle = zone.fill ? 'rgb(60, 150, 230)' : 'rgb(230, 70, 60)';
      context.fill();
      context.stroke();
      const [lx, ly] = points.reduce(([ax, ay], [x, y]) => [Math.min(ax, x), Math.min(ay, y)], [1, 1]);
      context.fillStyle = context.strokeStyle;
      context.font = `bold ${Math.round(height / 22)}px sans-serif`;
      context.fillText(String(number + 1), lx * width + 6, ly * height + height / 20);
    }
    if (dragging) {  // the area being drawn
      const points = dragging.box ? outline(dragging) : [...dragging.points, ...(tool === 'lines' && hover ? [hover] : [])];
      context.beginPath();
      points.forEach(([x, y], index) => (index ? context.lineTo(x * width, y * height) : context.moveTo(x * width, y * height)));
      if (tool !== 'lines') context.closePath();
      context.strokeStyle = 'rgb(245, 195, 40)';
      context.setLineDash([10, 6]);
      context.stroke();
      context.setLineDash([]);
      if (tool === 'lines' && dragging.points.length) {
        const [x, y] = dragging.points[0];
        context.beginPath();
        context.arc(x * width, y * height, width / 120, 0, Math.PI * 2);
        context.fillStyle = 'rgb(245, 195, 40)';
        context.fill();
      }
    }
  };
  const point = (event) => {
    const box = overlay.getBoundingClientRect();
    return [Math.max(0, Math.min(1, (event.clientX - box.left) / box.width)), Math.max(0, Math.min(1, (event.clientY - box.top) / box.height))];
  };
  const area = (points) => Math.abs(points.reduce((sum, [x, y], index) => { const [nx, ny] = points[(index + 1) % points.length]; return sum + x * ny - nx * y; }, 0)) / 2;
  const finish = (zone) => {
    if (zone && area(outline(zone)) > 0.0004) zones.push({...zone, text: '', fill: '', ref: 'alone'});
    dragging = null;
    hover = null;
    setTool('');
    renderRows();
    draw();
  };
  overlay.addEventListener('pointerdown', (event) => {
    start = point(event);
    if (tool === 'box') { overlay.setPointerCapture(event.pointerId); dragging = {box: [...start, ...start]}; }
    else if (tool === 'free') { overlay.setPointerCapture(event.pointerId); dragging = {points: [start]}; }
  });
  overlay.addEventListener('pointermove', (event) => {
    const [x, y] = point(event);
    if (tool === 'lines' && dragging) { hover = [x, y]; draw(); return; }
    if (!dragging) return;
    if (tool === 'box') dragging.box = [Math.min(start[0], x), Math.min(start[1], y), Math.max(start[0], x), Math.max(start[1], y)];
    else if (tool === 'free') {
      const [lx, ly] = dragging.points[dragging.points.length - 1];
      if (Math.hypot(x - lx, y - ly) > 0.004) dragging.points.push([x, y]);
    }
    draw();
  });
  overlay.addEventListener('pointerup', (event) => {
    const here = point(event);
    if (tool === 'box' || tool === 'free') { finish(dragging); return; }
    if (tool === 'lines') {
      dragging = dragging || {points: []};
      const first = dragging.points[0];
      if (first && dragging.points.length >= 3 && Math.hypot(here[0] - first[0], here[1] - first[1]) < 0.02) { finish(dragging); return; }
      dragging.points.push(here);
      draw();
      return;
    }
    if (!start) return;
    const entry = objectAt(...here);
    selected = entry ? entry.id : null;
    renderRows();
    draw();
    if (entry) list.querySelector(`[data-id="${CSS.escape(entry.id)}"]`)?.scrollIntoView({block: 'nearest', behavior: 'smooth'});
  });
  overlay.addEventListener('dblclick', () => { if (tool === 'lines' && dragging?.points.length >= 3) finish(dragging); });
  const onKey = (event) => {
    if (tool !== 'lines' || !dragging) return;
    if (event.key === 'Enter' && dragging.points.length >= 3) { event.preventDefault(); finish(dragging); }
    if (event.key === 'Escape') { event.preventDefault(); event.stopPropagation(); dragging = null; hover = null; draw(); }
    if (event.key === 'Backspace') { event.preventDefault(); dragging.points.pop(); draw(); }
  };
  document.addEventListener('keydown', onKey, true);

  // A thumbnail of a part of the picture (where the thing came out) and the close-up from the photos (how it should look)
  const thumb = (box) => {
    const [x0, y0, x1, y1] = box;
    const sw = Math.max(1, (x1 - x0) * picture.naturalWidth), sh = Math.max(1, (y1 - y0) * picture.naturalHeight);
    const scale = Math.min(110 / sw, 80 / sh);
    const canvas = h('canvas', {width: Math.max(8, Math.round(sw * scale)), height: Math.max(8, Math.round(sh * scale)), title: t('How it came out')});
    canvas.getContext('2d').drawImage(picture, x0 * picture.naturalWidth, y0 * picture.naturalHeight, sw, sh, 0, 0, canvas.width, canvas.height);
    return canvas;
  };
  const kindWords = {thing: '', wall: t('wall'), floor: t('floor')};
  const list = h('div', {class: 'review-list'});
  const repaintButton = h('button', {class: 'primary'}, t('Repaint the ticked ones'));
  const renderRows = () => {
    const rows = data.objects.map((entry) => {
      const choice = choices.get(entry.id);
      const box = h('input', {type: 'checkbox', checked: choice.on, 'aria-label': t('Repaint {name}', {name: entry.name})});
      box.addEventListener('change', () => { choice.on = box.checked; renderButton(); });
      const text = h('input', {type: 'text', value: choice.text, placeholder: entry.words, title: t('How it should be: the words win over the colour guide (for example: a black leather pouf)')});
      text.addEventListener('input', () => { choice.text = text.value; if (!choice.on) { choice.on = true; box.checked = true; renderButton(); } });
      text.addEventListener('change', () => keepDescription(entry, text.value));
      // What it should look like: the picture shown next to how it came out, and where it comes from
      const shown = choice.ref === 'alone' && entry.alone ? entry.alone : choice.ref === 'crop' && entry.look ? entry.look : null;
      const reference = shown
        ? h('img', {class: `review-look${choice.ref === 'alone' ? ' alone' : ''}`, src: `${api.fileUrl(state.scene.id, shown)}&v=${stamp}`, alt: '',
          title: choice.ref === 'alone' ? t('The object alone: this is how it should look') : t('Close-up from the photos of the room')})
        : choice.busy ? h('span', {class: 'review-look none'}, t('drawing…'))
          // v65: the empty spot takes a picture of the user's own, things and walls alike
          : h('span', {class: 'review-look none choose'}, t('no picture'),
            h('label', {class: 'upload', title: t('A picture of your own of how it should look')}, t('+ upload one'),
              h('input', {type: 'file', accept: 'image/png,image/jpeg,image/webp', hidden: true, onchange: (event) => uploadAlone(entry, choice, event.target.files[0])})),
            // v69: or a piece of any photo, marked by hand (a texture, a thing)
            h('button', {type: 'button', class: 'link', title: t('Mark the piece you want on any photo (yours too): a box, lines, freehand or by name'),
              onclick: (event) => { event.stopPropagation(); cropFromPhoto(entry, choice); }}, t('✂ crop a photo')));
      // v61: what a wall or the floor really is, in one click; the colour is also kept in the set for the next captures
      const finishes = entry.kind === 'wall' ? [[t('White wall'), '#efede8', 'a plain white painted wall, smooth matt plaster, bare'],
        [t('Dark wood panelling'), '#3a2c24', 'dark brown wood panelling, vertical boards, bare'], [t('Light grey wall'), '#c9c7c2', 'a plain light grey painted wall, bare']]
        : entry.kind === 'floor' ? [[t('Light wooden floor'), '#c9a27a', 'a light oak wooden floor with long planks'],
          [t('Dark wooden floor'), '#5a3f2c', 'a dark walnut wooden floor with long planks'], [t('Tiled floor'), '#d8d4cc', 'a light grey tiled floor']] : [];
      const setFinish = (colour, words) => {
        choice.text = words;
        choice.on = true;
        keepDescription(entry, words);
        if (colour) choice.colour = colour;
        const item = state.scene.objects.find((object) => object.id === entry.id);
        if (item && colour) changeObject(item, {color: colour});
        renderRows();
        renderButton();
      };
      const swatch = h('input', {type: 'color', value: state.scene.objects.find((object) => object.id === entry.id)?.color || '#b4b0a8',
        title: t('Its real colour: kept in the set for the next captures')});
      swatch.addEventListener('change', () => setFinish(swatch.value, entry.kind === 'thing' ? choice.text : `a plain ${colourName(swatch.value)} ${entry.kind === 'floor' ? 'floor' : 'painted wall'}, bare`));
      const finishRow = entry.kind !== 'thing' ? h('div', {class: 'review-refs'},
        ...finishes.map(([label, colour, words]) => h('button', {type: 'button', class: `chip${choice.text === words ? ' on' : ''}`, onclick: () => setFinish(colour, words)}, label)), swatch,
        entry.alone ? h('button', {type: 'button', class: `chip${choice.ref === 'alone' ? ' on' : ''}`, title: t('Use the picture you uploaded'),
          onclick: () => { choice.ref = choice.ref === 'alone' ? 'none' : 'alone'; choice.on = true; renderRows(); renderButton(); }}, t('Its picture')) : null,
        h('button', {type: 'button', class: 'plain small', title: t('Mark a piece of any photo as its texture (the wood, the tiles…)'), onclick: () => cropFromPhoto(entry, choice)}, t('Crop a photo')),
        h('label', {class: 'plain small upload', title: t('A photo of this wall or floor (its wood, its tiles…)')}, t('Upload'),
          h('input', {type: 'file', accept: 'image/png,image/jpeg,image/webp', hidden: true, onchange: (event) => uploadAlone(entry, choice, event.target.files[0])}))) : null;
      const refs = entry.kind === 'thing' ? h('div', {class: 'review-refs'},
        ...[['alone', t('Alone'), Boolean(entry.alone)], ['crop', t('Photo close-up'), Boolean(entry.look)], ['none', t('None'), true]].map(([key, label, ready]) =>
          h('button', {type: 'button', class: `chip${choice.ref === key ? ' on' : ''}`, disabled: !ready,
            onclick: () => { choice.ref = key; renderRows(); }}, label)),
        entry.kind === 'thing' ? h('button', {type: 'button', class: 'plain small', title: t('Mark by hand where it is in the room\'s photos: its close-up and the picture of it alone come from there'),
          onclick: () => pickInPhotos(entry, choice)}, t('Mark it in a photo')) : null,
        entry.look ? h('button', {type: 'button', class: 'plain small', disabled: choice.busy,
          title: t('Draw it alone and whole from its close-up, as Clay from the photo does before the mesh (Qwen Image, about a minute)'),
          onclick: () => drawAlone(entry, choice)}, choice.busy ? t('Drawing…') : entry.alone ? t('Draw it again') : t('Draw it alone')) : null,
        entry.alone ? h('button', {type: 'button', class: 'plain small', title: t('Its picture alone came out from the side or tilted? Mark the four corners of its front and it becomes a straight front'),
          onclick: () => straightenAlone(entry, choice)}, t('Straighten it')) : null,
        entry.alone ? h('button', {type: 'button', class: 'plain small', title: t('Go back to one of its earlier pictures alone (the last four are kept)'),
          onclick: () => earlierAlone(entry, choice)}, t('Earlier ones')) : null,
        h('button', {type: 'button', class: 'plain small', title: t('Mark the piece you want on any photo (yours too): a box, lines, freehand or by name'), onclick: () => cropFromPhoto(entry, choice)}, t('Crop a photo')),
        h('button', {type: 'button', class: 'plain small', title: t('A piece of a photo as its material (the leather, the wood), all over it in the set'), onclick: () => cropFromPhoto(entry, choice, true)}, t('Texture from a photo')),
        h('label', {class: 'plain small upload', title: t('A picture of your own of how it should look')}, t('Upload'),
          h('input', {type: 'file', accept: 'image/png,image/jpeg,image/webp', hidden: true, onchange: (event) => uploadAlone(entry, choice, event.target.files[0])}))) : null;
      const row = h('div', {class: `review-row${entry.id === selected ? ' on' : ''}`, 'data-id': entry.id},
        box, h('span', {class: 'review-number', style: `background:${tintOf(entry)}`, title: t('Its number on the picture')}, String(numberOf.get(entry.id))), thumb(entry.box), reference,
        h('div', {class: 'review-text'},
          h('strong', {}, entry.name, kindWords[entry.kind] ? h('span', {class: 'muted'}, ` · ${kindWords[entry.kind]}`) : null,
            entry.off !== null && entry.off !== undefined ? h('span', {class: 'badge', title: t('The automatic check finds its colour far from the guide')}, t('does not match')) : null,
            painted.has(entry.id) ? h('span', {class: 'badge done'}, t('painted')) : null),
          text, refs, finishRow));
      row.addEventListener('click', (event) => {
        if (event.target.closest('input')) return;
        selected = entry.id;
        list.querySelectorAll('.review-row.on').forEach((node) => node.classList.remove('on'));
        row.classList.add('on');
        draw();
      });
      return row;
    });
    const zoneRows = zones.map((zone, number) => {
      const filled = zone.fill ? byId.get(zone.fill) : null;
      const text = h('input', {type: 'text', value: zone.text,
        placeholder: filled ? t('{name}, filling the whole area', {name: filled.words.replace(/^the /, '')}) : t('Nothing: bare wall and floor, as around it')});
      text.addEventListener('input', () => { zone.text = text.value; });
      const what = h('select', {title: t('What goes in this area')},
        h('option', {value: '', selected: !zone.fill}, t('Take it away (bare wall and floor)')),
        ...things.map((entry) => h('option', {value: entry.id, selected: zone.fill === entry.id}, t('Fill it with: {name}', {name: entry.name}))));
      what.addEventListener('change', () => {
        zone.fill = what.value;
        const entry = byId.get(zone.fill);
        zone.ref = entry?.alone ? 'alone' : entry?.look ? 'crop' : 'none';
        renderRows();
        draw();
      });
      const refs = filled ? h('div', {class: 'review-refs'},
        ...[['alone', t('Alone'), Boolean(filled.alone)], ['crop', t('Photo close-up'), Boolean(filled.look)], ['none', t('None'), true]].map(([key, label, ready]) =>
          h('button', {type: 'button', class: `chip${zone.ref === key ? ' on' : ''}`, disabled: !ready, onclick: () => { zone.ref = key; renderRows(); }}, label))) : null;
      const shown = filled ? (zone.ref === 'alone' ? filled.alone : zone.ref === 'crop' ? filled.look : null) : null;
      return h('div', {class: `review-row zone${filled ? ' fill' : ''}`},
        h('span', {class: 'review-number'}, String(number + 1)),
        shown ? h('img', {class: `review-look${zone.ref === 'alone' ? ' alone' : ''}`, src: `${api.fileUrl(state.scene.id, shown)}&v=${stamp}`, alt: ''}) : h('span'),
        h('div', {class: 'review-text'}, h('strong', {}, t('Drawn area {count}', {count: number + 1})), what, text, refs),
        h('button', {class: 'plain', type: 'button', onclick: () => { zones.splice(number, 1); renderRows(); draw(); }}, t('Remove')));
    });
    list.replaceChildren(...zoneRows, ...rows);
    renderButton();
  };
  const drawAlone = async (entry, choice) => {
    choice.busy = true;
    renderRows();
    try {
      let job = await api.drawAlone(state.scene.id, entry.id);
      while (['queued', 'running'].includes(job.status)) { await new Promise((resolve) => setTimeout(resolve, 1500)); job = await api.job(job.id); }
      if (job.status === 'error') throw new Error(job.error);
      if (job.status === 'done' && job.result?.alone) { entry.alone = job.result.alone; choice.ref = 'alone'; await serverChange(async () => null); }
    } catch (error) { fail(error); }
    choice.busy = false;
    renderRows();
  };
  // Where a thing is in the room's photos, marked by hand (photoPicker), shown over the review
  const pickInPhotos = (entry, choice) => {
    const base = entry.words.replace(/^the /, '').replace(/\s*\(.*\)$/, '');
    const alike = (other) => String(other.words || '').replace(/^the /, '').replace(/\s*\(.*\)$/, '') === base;
    const panel = photoPicker({name: entry.name, hint: base, objectId: entry.id, photos: data.photos || [], spot: entry.spot, overlay: true,
      // v285: the review's other objects, the same kind first, to give several finds at once
      others: [...data.objects.filter((other) => other.id !== entry.id && alike(other)), ...data.objects.filter((other) => other.id !== entry.id && !alike(other))]
        .map((other) => ({id: other.id, name: other.name})),
      onCancel: () => panel.remove(),
      onUse: async (photo, picked) => {
        const result = await serverChange(() => api.setLook(state.scene.id, entry.id, photo, picked));
        entry.look = result.look;
        entry.spot = result.spot;
        entry.alone = null;
        choice.ref = 'crop';
        panel.remove();
        renderRows();
        toast(t('Marked. Now “Draw it alone” makes its picture from there.'));
      },
      onUseMany: async (photo, chosen) => {
        for (const {objectId: id, payload} of chosen) {
          const result = await serverChange(() => api.setLook(state.scene.id, id, photo, payload));
          const other = data.objects.find((item) => item.id === id);
          if (other) {
            other.look = result.look;
            other.spot = result.spot;
            other.alone = null;
            const otherChoice = choices.get(id);
            if (otherChoice) otherChoice.ref = 'crop';
          }
        }
        panel.remove();
        renderRows();
        toast(t('{count} objects marked, each with its own find. Now “Draw it alone” makes each one\'s picture.', {count: chosen.length}));
      }});
    dialog.append(panel);
  };
  // v99: its picture alone drawn from its side (the built-in wardrobe), made a straight front: the four corners of its front marked with
  // Lines on the picture alone are straightened into the front's proportions in the set
  const straightenAlone = (entry, choice) => {
    const item = state.scene.objects.find((object) => object.id === entry.id);
    const size = item?.size || {w: 1, h: 1, d: 1};
    const ratio = Math.max(size.w, size.d) / Math.max(0.05, size.h);
    const panel = photoPicker({name: entry.name, hint: '', objectId: entry.id, photos: [entry.alone], overlay: true,
      title: t('Straighten the picture alone of {name}: mark the four corners of its front with Lines. It becomes a straight front, in the proportions it has in the set.', {name: entry.name}),
      onCancel: () => panel.remove(),
      onUse: async (photo, picked) => {
        if (!picked?.points || picked.points.length !== 4) throw new Error(t('Mark exactly four corners with Lines.'));
        const result = await serverChange(() => api.straightenAlone(state.scene.id, entry.id, picked.points, ratio));
        entry.alone = result.alone;
        choice.ref = 'alone';
        choice.on = true;
        panel.remove();
        renderRows();
        renderButton();
        toast(t('Straightened: it is now a straight front.'));
      }});
    dialog.append(panel);
  };
  // v104: back to one of its earlier pictures alone (the last four are kept): the one drawn from the side can fit its area better
  const earlierAlone = async (entry, choice) => {
    let listed;
    try { listed = await api.alonePictures(state.scene.id, entry.id); } catch (error) { fail(error); return; }
    const panel = h('div', {class: 'review-pick'},
      h('h4', {}, t('The pictures alone of {name}: click the one to use. The newest is first.', {name: entry.name})),
      h('div', {class: 'chips', style: 'flex-wrap:wrap;gap:10px'}, ...listed.pictures.map((path) => h('button', {type: 'button', class: `plain${path === listed.current ? ' on' : ''}`,
        style: `padding:4px;border:2px solid ${path === listed.current ? 'var(--accent, #f5c328)' : 'transparent'}`,
        onclick: async () => {
          try {
            const result = await serverChange(() => api.chooseAlone(state.scene.id, entry.id, path));
            entry.alone = result.alone;
            choice.ref = 'alone';
            choice.on = true;
            panel.remove();
            renderRows();
            renderButton();
          } catch (error) { fail(error); }
        }}, h('img', {src: `${api.fileUrl(state.scene.id, path)}&v=${Date.now()}`, alt: '', style: 'height:140px;display:block'})))),
      h('div', {class: 'buttons'}, h('button', {class: 'plain', type: 'button', onclick: () => panel.remove()}, t('Cancel'))));
    dialog.append(panel);
  };
  // v72: what the user writes of a thing is kept as its description in the set (not when it is only its name)
  const keepDescription = (entry, value) => {
    const words = String(value || '').trim();
    const item = state.scene.objects.find((object) => object.id === entry.id);
    if (!item || words === (item.description || '') || words === entry.words.replace(/^the /, '')) return;
    changeObject(item, {description: words});
    entry.description = words;
  };
  // v69: a piece of any photo as its picture (a thing alone, or a wall's or the floor's texture)
  const cropFromPhoto = (entry, choice, asTexture = false) => {
    const texture = asTexture || entry.kind !== 'thing';
    const panel = photoPicker({name: entry.name, hint: entry.words.replace(/^the /, '').replace(/\s*\(.*\)$/, ''), objectId: entry.id, photos: data.photos || [], overlay: true,
      title: texture ? t('A texture for {name}: choose a photo (or upload one of yours) and mark the piece you want, a box, lines or freehand. It is used as it is.', {name: entry.name})
        : t('A picture for {name}: choose a photo (or upload one of yours) and mark it, a box, its outline in lines or freehand, or by name. Only what is inside is kept.', {name: entry.name}),
      onCancel: () => panel.remove(),
      onUse: async (photo, picked) => {
        const result = await serverChange(() => api.cropPicture(state.scene.id, entry.id, photo, {...picked, as_texture: asTexture}));
        if (result.alone) { entry.alone = result.alone; choice.ref = 'alone'; }
        choice.on = true;
        panel.remove();
        renderRows();
        toast(asTexture ? t('Its texture is on it in the set: update the textures before Texture + realism.') : texture ? t('Kept as its texture.') : t('Kept as its picture.'));
      }});
    dialog.append(panel);
  };
  const uploadAlone = async (entry, choice, file) => {
    if (!file) return;
    try {
      const result = await serverChange(() => api.uploadAlone(state.scene.id, entry.id, file));
      entry.alone = result.alone;
      choice.ref = 'alone';
      choice.on = true;
      renderRows();
    } catch (error) { fail(error); }
  };
  // v64: "each picture in its region": every thing that has a picture (alone or the close-up), the largest first, plus the walls and
  // the floor that are ticked; one go, with the reference map as its first step
  const mapButton = h('button', {class: 'primary', title: t('Every thing with a picture is repainted inside its own outline from its picture (number 1 from its picture, number 2 from its own…), on this version; the walls and floor only if ticked. Compare shows the map first.')});
  const mapItems = () => data.objects
    .filter((entry) => spots.has(entry.id) && (entry.kind === 'thing' ? (choices.get(entry.id).ref === 'alone' && entry.alone) || (choices.get(entry.id).ref === 'crop' && entry.look) : choices.get(entry.id).on))
    .sort((a, b) => (a.kind === 'thing') - (b.kind === 'thing') || spots.get(b.id).share - spots.get(a.id).share);
  const renderButton = () => {
    const count = [...choices.values()].filter((choice) => choice.on).length + zones.length;
    repaintButton.disabled = !count;
    repaintButton.textContent = count ? t('Repaint {count}', {count}) : t('Repaint the ticked ones');
    const many = mapItems().length;
    mapButton.disabled = !many;
    mapButton.textContent = t('Each picture in its region ({count})', {count: many});
  };
  mapButton.addEventListener('click', async () => {
    for (const entry of mapItems()) keepDescription(entry, choices.get(entry.id).text);
    const items = mapItems().slice(0, 16).map((entry) => ({object: entry.id, number: numberOf.get(entry.id), text: choices.get(entry.id).text, ref: choices.get(entry.id).ref, color: choices.get(entry.id).colour || ''}));
    mapButton.disabled = true;
    try {
      const job = await api.repaint(state.scene.id, frame.id, data.version, items, repaintModel.value, true);
      for (const item of items) painted.add(item.object);
      savePainted();
      reviewAfter.add(job.id);
      closeDialog();
      state.jobs.push(job);
      renderJobs();
      renderFrames();
      pollJobs();
      toast(t('Painting {count} regions, each from its picture: when it is done the review opens again on the new version.', {count: items.length}));
    } catch (error) { fail(error); renderButton(); }
  });
  const numbersBox = h('label', {class: 'plain small', title: t('Show each thing\'s number on the picture')},
    h('input', {type: 'checkbox', checked: true, onchange: (event) => { showNumbers = event.target.checked; draw(); }}), ` ${t('Numbers')}`);
  const tools = [['box', t('Box (area)'), t('Drag a box on the picture')],
    ['lines', t('Lines'), t('Click corner by corner around it; click the first corner again (or double-click, or Enter) to close it. Backspace takes back a corner, Esc starts again')],
    ['free', t('Freehand'), t('Draw around it holding the button down')]].map(([key, label, help]) => {
    const button = h('button', {class: 'plain', type: 'button', title: help}, label);
    button.addEventListener('click', () => setTool(tool === key ? '' : key));
    button.dataset.tool = key;
    return button;
  });
  const toolHelp = h('span', {class: 'note review-help'});
  const setTool = (key) => {
    tool = key;
    dragging = null;
    hover = null;
    tools.forEach((button) => button.classList.toggle('on', button.dataset.tool === key));
    overlay.classList.toggle('drawing', Boolean(key));
    toolHelp.textContent = key ? tools.find((button) => button.dataset.tool === key).title : '';
    draw();
  };
  const drawButton = h('div', {class: 'review-tools'}, numbersBox, h('span', {class: 'muted'}, t('Draw an area:')), ...tools);
  // The model that repaints (v50): Qwen Image 2.1 Turbo by default, kept in the plugin's settings
  const repaintModel = h('select', {class: 'review-model', title: t('The model that repaints each thing')},
    [['qwen_image_21_turbo_7B', t('Qwen Image 2.1 Turbo (8 steps, fast)')], ['qwen_image_21_7B', t('Qwen Image 2.1 (40 steps, best)')],
      ['h3', t('H3-Image (cut out, redrawn, pasted inside its outline)')], ['minimax_p_h3_image', t('P-H3-Image (photorealism; cut out and pasted)')]]
      .map(([value, label]) => h('option', {value, selected: value === (state.status?.config?.repaint_model || 'qwen_image_21_turbo_7B')}, label)));
  repaintModel.addEventListener('change', async () => {
    try { state.status.config = await api.saveSettings({repaint_model: repaintModel.value}); } catch (error) { fail(error); }
  });
  repaintButton.addEventListener('click', async () => {
    for (const entry of data.objects) if (choices.get(entry.id).on) keepDescription(entry, choices.get(entry.id).text);
    const items = [
      ...data.objects.filter((entry) => choices.get(entry.id).on).map((entry) => ({object: entry.id, text: choices.get(entry.id).text, ref: choices.get(entry.id).ref, color: choices.get(entry.id).colour || ''})),
      ...zones.map((zone) => ({...(zone.points ? {points: zone.points} : {box: zone.box}), text: zone.text, fill: zone.fill || '', ref: zone.ref})),
    ];
    repaintButton.disabled = true;
    try {
      const job = await api.repaint(state.scene.id, frame.id, data.version, items, repaintModel.value);
      for (const item of items) if (item.object) painted.add(item.object);
      savePainted();
      reviewAfter.add(job.id);
      closeDialog();
      state.jobs.push(job);
      renderJobs();
      renderFrames();
      pollJobs();
      toast(t('Repainting {count}: when it is done the review opens again on the new version.', {count: items.length}));
    } catch (error) { fail(error); renderButton(); }
  });
  renderRows();
  draw();
  const dialog = openDialog(h('h3', {}, t('{frame}: object by object', {frame: frame.label}), h('span', {class: 'muted'}, ` · ${t('Version {count}', {count: data.version + 1})}`)),
    h('p', {class: 'note'}, t('Click a thing on the picture or in the list to see it outlined. Tick what does not match and say how it should be; under it, choose what it should look like: the object alone (draw it from the photos or upload a picture), the close-up from the photos, or none. Only that is repainted, inside its own mask, and the result is a new version. The ones the automatic check finds wrong come ticked.')),
    h('div', {class: 'review'}, h('div', {}, h('div', {class: 'review-picture'}, h('img', {src: picture.src, alt: t('Realistic picture')}), overlay), drawButton, toolHelp), list),
    h('div', {class: 'buttons'}, repaintModel,
      data.version > 0 ? h('button', {class: 'plain', title: t('The last repaint is not good: go back to the version before it and paint from there'),
        onclick: () => { closeDialog(); reviewDialog(frame, data.version - 1); }}, t('← Version {count}', {count: data.version})) : null,
      h('button', {class: 'plain', onclick: closeDialog}, t('Close')), mapButton, repaintButton));
  dialog.classList.add('wide');
  dialog.addEventListener('close', () => { dialog.classList.remove('wide'); document.removeEventListener('keydown', onKey, true); }, {once: true});
}

// Realistic pictures ------------------------------------------------------------------------------------------------------------------------

const MAX_REFERENCES = 12;  // H3-Image takes 16 pictures: the clay frame and up to 12 references keep it quick
const REFERENCE_KINDS = ['person', 'place', 'object', 'style', 'aspects'];  // v309: aspects = only its light, colours, material or atmosphere

function where(x) {
  return x < 0.38 ? 'on the left' : x > 0.62 ? 'on the right' : 'in the centre';
}

// The pose in more words, for the passes that turn a mannequin into a person: models drift to "standing, looking at the camera".
const POSE_DETAILS = {
  sit: 'sitting upright on top of the seat, the thighs level on it and the lower legs down, both legs fully visible',
  lying: 'lying flat on the back on top of the bedding, fully stretched out, the head resting down, both legs straight and fully visible down to the feet, not under the covers, not propped up on the elbows and not sitting up',
  crouch: 'crouching low, knees fully bent',
  kneel: 'kneeling on one knee',
  walk: 'walking, mid-stride',
  run: 'running, mid-stride',
  arms_crossed: 'standing with the arms crossed over the chest',
  hands_up: 'standing with both hands raised above the head',
  point: 'pointing with an outstretched arm',
  wave: 'waving with one raised hand',
};

// How a figure holds its legs and arms, measured when the frame was taken (older frames do not say).
function limbWords(figure) {
  const words = [];
  if (typeof figure.legs === 'number') words.push(figure.legs >= 18 ? `the legs apart in a V, about ${Math.round(figure.legs / 5) * 5}° between them` : 'the legs together');
  if (typeof figure.arms === 'number') words.push(figure.arms >= 70 ? 'the arms raised or held far out from the body' : figure.arms >= 25 ? `the arms held out from the body, about ${Math.round(figure.arms / 5) * 5}° from it` : 'the arms along the body');
  return words.join(', ');
}

// Where a figure looks, from its head (frames captured before this was kept fall back on the pose: someone lying down looks up).
function gazeWords(frame, figure) {
  const pose = (frame.snapshot?.objects || []).find((item) => item.id === figure.id)?.pose;
  const eyes = (state.scene?.objects || []).find((item) => item.id === figure.id)?.eyes;  // v301: «At the camera» chosen
  const gaze = eyes === 'camera' ? 'camera' : figure.gaze || (pose === 'lying' ? 'up' : figure.facing === 'towards the camera' ? '' : 'away');
  return {camera: 'looking straight at the camera', up: 'looking up, not at the camera', down: 'looking down, not at the camera',
    left: 'looking towards the left of the frame, not at the camera', right: 'looking towards the right of the frame, not at the camera',
    away: 'looking away from the camera'}[gaze] || '';
}

const POSE_WORDS = {stand: 'standing', walk: 'walking', run: 'running', guard: 'in a fighting guard', punch: 'throwing a punch', kick: 'kicking',
  sit: 'sitting', crouch: 'crouching', kneel: 'kneeling', jump: 'jumping', lying: 'lying down', swim: 'swimming', point: 'pointing', wave: 'waving',
  arms_crossed: 'with arms crossed', hands_up: 'with hands up', fall: 'falling'};

// A figure as the prompts name it: its body, its pose and where it is in the frame ("the man sitting, in the centre, the further left of
// the two"), so that two people near each other are never confused. Body and pose come from the set as it was when the frame was taken.
function figureLabel(frame, figure) {
  const data = (frame.snapshot?.objects || []).find((item) => item.id === figure.id) || {};
  const noun = personWord({body: figure.body || data.body});
  const pose = POSE_WORDS[data.pose] || '';
  const visible = (frame.figures || []).filter((other) => other.visible);
  let place = where(figure.x);
  const same = visible.filter((other) => where(other.x) === place).sort((a, b) => a.x - b.x);
  if (same.length === 2) place += same[0].id === figure.id ? ', the further left of the two' : ', the further right of the two';
  else if (same.length > 2) place += figure.distance < Math.min(...same.map((other) => other.distance)) + 0.3 ? ', nearest the camera' : '';
  return `the ${noun}${pose ? ` ${pose}` : ''} (${place})`;
}

function pictureList(numbers) {
  const names = numbers.map((number) => `<Picture ${number}>`);
  return names.length < 2 ? names[0] : `${names.slice(0, -1).join(', ')} and ${names[names.length - 1]}`;
}

// The prompt, in English (H3-Image follows English best). <Picture 1> is the clay frame; references follow in their order.
// The first pass of the structured mode: Z-Image draws a photo following the frame's depth map, so it only needs what things look like.
// What a figure is, in the prompts: the mannequin's body (frames captured before bodies existed say "person").
// v301: the expressions (as PortraitOrbit's), the words the realistic picture gets for each; any other text is the user's own words
const EXPRESSIONS = {rest: '', smile: 'a soft closed-mouth smile', grin: 'a broad smile showing the teeth', laugh: 'laughing, the mouth open',
  surprise: 'surprised, the eyebrows raised and the mouth open', pucker: 'puckered lips', frown: 'frowning, the brows drawn together',
  sad: 'a sad face, the corners of the mouth turned down', angry: 'an angry face', squint: 'squinting', raise: 'the eyebrows raised',
  closed: 'the eyes closed', scrunch: 'the nose scrunched up'};
const EXPRESSION_LABELS = () => ({rest: t('Neutral'), smile: t('Smile'), grin: t('Big smile'), laugh: t('Laughing'), surprise: t('Surprised'),
  pucker: t('Pucker'), frown: t('Frown'), sad: t('Sad'), angry: t('Angry'), squint: t('Squint'), raise: t('Brows up'), closed: t('Eyes closed'), scrunch: t('Scrunch')});
function faceOf(figure) {
  const now = (state.scene?.objects || []).find((item) => item.id === figure?.id);
  const said = String((now ? now.expression : figure?.expression) || '').trim().replace(/\.$/, '');
  return EXPRESSIONS[said] ?? said;
}

// v299: the clothes a figure wears, written in its inspector (as it is now, so no new capture is needed); '' when not said
function clothesOf(figure) {
  const now = (state.scene?.objects || []).find((item) => item.id === figure?.id);
  return String((now ? now.clothes : figure?.clothes) || '').trim().replace(/\.$/, '');
}
const wearing = (figure, fromPhoto = false) => (clothesOf(figure) ? `, wearing ${clothesOf(figure)}${fromPhoto ? ' instead of the clothes in that photo' : ''}` : '')
  + (faceOf(figure) ? `, with ${faceOf(figure)}` : '');  // v301: and the expression
const sameAsPhoto = (figure) => (clothesOf(figure) ? `the same face, hair and body, wearing ${clothesOf(figure)} instead of the clothes in that photo` : 'the same face, hair, body and clothes')
  + (faceOf(figure) ? `, with ${faceOf(figure)}` : '');

const personWord = (figure) => ({man: 'man', woman: 'woman', child: 'child'})[figure.body] || 'person';

function structurePrompt(frame, look) {
  const scanned = (frame.snapshot?.objects || []).some((item) => item.type === 'scan');
  const people = (frame.figures || []).filter((figure) => figure.visible)
    .map((figure) => {
      const pose = POSE_DETAILS[(frame.snapshot?.objects || []).find((item) => item.id === figure.id)?.pose];
      return `a ${figureLabel(frame, figure).slice(4)}${pose ? `, ${pose}` : ''}${gazeWords(frame, figure) ? `, ${gazeWords(frame, figure)}` : ''}${figure.description ? ` (${figure.description})` : ''}`;
    });
  // Z-Image Turbo takes no negative prompt: what it should not invent is said as what the picture is. A noisy scan's depth map has
  // bumps and specks everywhere; told that the place is tidy with plain surfaces, the model reads them as flat walls, not clutter.
  const subject = look ? look.replace(/^(A|An|The) /, (word) => word.toLowerCase()).replace(/\.$/, '') : 'a real place';
  return [`A photorealistic cinematic film still of ${subject}.`,
    people.length ? `In the frame: ${people.join('; ')}.` : '',
    scanned ? 'A finished, fully furnished, tidy interior: every shape in the frame is a piece of furniture, a wall, a door or the floor of the room, with plain finished walls and nothing lying around.' : '',
    'Real materials and textures, natural light, sharp detail, true-to-life colours, no text, no watermark.'].filter(Boolean).join('\n');
}

function realisticPrompt(frame, references, look, fromPhoto = false, turned = false, scanColours = false) {
  if (fromPhoto) return photoEditPrompt(frame, references, look, turned, scanColours);
  const scanned = (frame.snapshot?.objects || []).some((item) => item.type === 'scan');
  const lines = [scanned
    ? 'Turn <Picture 1>, a rough previsualization render (grey clay shapes and a sparse coloured point-cloud scan of the real place), into a photorealistic cinematic film still.'
    : 'Turn <Picture 1>, a grey clay previsualization render, into a photorealistic cinematic film still.',
  'Keep exactly the same camera position, lens, framing and perspective, the same layout, sizes and positions of every object, and the same pose and direction of every figure.',
  scanned ? 'Fill the gaps and holes of the point cloud with solid, continuous real surfaces, and replace the clay with real materials and natural light.'
    : 'Replace the clay with real materials, textures and natural lighting that suit the place.'];
  if (look) lines.push(`The scene: ${look}`);
  const numbered = references.map((reference, index) => ({...reference, picture: index + 2}));
  const places = numbered.filter((reference) => reference.kind === 'place');
  if (places.length) {
    lines.push(`${pictureList(places.map((reference) => reference.picture))} ${places.length > 1 ? 'are real photos' : 'is a real photo'} of this place${places.some((reference) => reference.source.type === 'scan') ? ', taken from nearby viewpoints' : ''}: copy ${places.length > 1 ? 'their' : 'its'} architecture, materials, colours, textures, signs, details and light onto the matching surfaces, but keep the framing, camera and layout of <Picture 1>.`);
  }
  const visible = (frame.figures || []).filter((figure) => figure.visible);
  const sameSide = (figure) => visible.filter((other) => where(other.x) === where(figure.x)).length > 1;
  for (const figure of visible) {
    const reference = numbered.find((entry) => entry.kind === 'person' && entry.figure === figure.id);
    const place = sameSide(figure) ? `${where(figure.x)}, ${figure.distance < 4 ? 'nearer the camera' : 'further back'}` : where(figure.x);
    const description = figure.description ? ` (${figure.description})` : '';
    if (reference) lines.push(`The figure ${place}, facing ${figure.facing.replace('in profile', 'sideways')}, is the person in <Picture ${reference.picture}>${figure.name ? `, ${figure.name}` : ''}: ${sameAsPhoto(figure)}${description}.`);
    else lines.push(`The figure ${place} is a real ${personWord(figure)}${description || (figure.name ? `, ${figure.name}` : '')}${wearing(figure)}.`);
  }
  for (const reference of numbered.filter((entry) => entry.kind === 'person' && !visible.some((figure) => figure.id === entry.figure))) {
    lines.push(`The person in <Picture ${reference.picture}>${reference.note ? ` (${reference.note})` : ''} appears in the scene, with the same face, hair, body and clothes.`);
  }
  for (const reference of numbered.filter((entry) => entry.kind === 'object')) {
    lines.push(`The ${reference.note || 'object'} in the scene looks exactly like the one in <Picture ${reference.picture}>.`);
  }
  const styles = numbered.filter((entry) => entry.kind === 'style');
  if (styles.length) lines.push(`Match the colour grading, light and photographic look of ${pictureList(styles.map((reference) => reference.picture))}, not ${styles.length > 1 ? 'their' : 'its'} content.`);
  lines.push(...roleLines(numbered, (n) => `<Picture ${n}>`));  // v309
  lines.push(`No clay, no grey mannequins,${scanned ? ' no floating points, no holes,' : ''} no tape marks on the floor, no text, no watermark.`);
  return lines.join('\n');
}

// The second pass of the structured mode: <Picture 1> is already a photo with everything in place; H3-Image only changes how things look.
// scanColours: <Picture 2> is the coloured scan seen from this very camera (the clay frame of a scan), aligned with <Picture 1> pixel for
// pixel. It carries the real colours, materials and artworks in the right places, and never pulls the framing, as photos taken from
// elsewhere do.
function photoEditPrompt(frame, references, look, turned = false, scanColours = false) {
  const places = references.some((reference) => reference.kind === 'place');
  const lines = ['Edit <Picture 1>, a photo. Keep exactly its composition, camera, framing and perspective, and the position, size and shape of the walls, the floor, every large piece of furniture and every person.',
    places ? 'Change how things look. Small loose objects, debris or clutter in <Picture 1> that the real place does not have are removed, leaving clean surfaces.' : 'Change only how things look.'];
  if (look) lines.push(`The scene: ${look}`);
  if (turned) lines.push('Grey mannequins or statue-like figures in <Picture 1>, if any, are real people in the same poses.');
  if (scanColours === 'clay') {  // a room made from photos, its clay in the photos' colours: the same camera, so it lines up exactly
    lines.push('<Picture 2> is a colour guide of the real room: a simple 3D model of it, seen from exactly the same camera, with every wall, the floor and every piece of furniture in the flat colour it has in the real photos, and the paintings, the screen and the doors showing their own pictures. It lines up with <Picture 1> pixel for pixel. Give every wall, the floor and every piece of furniture in <Picture 1> the colour and material found at the same spot in <Picture 2>, and put each painting, photo or screen picture of <Picture 2> on the wall at the same spot, once.');
    lines.push('The shapes, edges, light, shadows and photographic detail come from <Picture 1>; <Picture 2> only gives colours, materials and pictures. Do not copy its flat, blocky 3D look.');
  } else if (scanColours) {
    lines.push('<Picture 2> is a blurry colour guide of the real place, made from a 3D scan seen from exactly the same camera: it lines up with <Picture 1> pixel for pixel. Give every wall, the floor, the ceiling and every piece of furniture in <Picture 1> the real colours, materials, patterns and wood grain found at the same spot in <Picture 2>, and put each painting, poster or photo of <Picture 2> on the wall at the same spot, once.');
    lines.push('The shapes, edges, sharpness and lighting come from <Picture 1>; <Picture 2> only gives colours and materials. Do not copy its smears, blur or broken shapes.');
  }
  const numbered = references.map((reference, index) => ({...reference, picture: index + (scanColours ? 3 : 2)}));
  const placeRefs = numbered.filter((reference) => reference.kind === 'place');
  if (placeRefs.length && scanColours === 'clay') {
    // Both: the guide says WHERE each thing is (same camera), the photos WHAT it looks like (taken from elsewhere: never their layout).
    const photos = pictureList(placeRefs.map((reference) => reference.picture));
    lines.push(`${photos} ${placeRefs.length > 1 ? 'are real photos' : 'is a real photo'} of the same room, taken from other places: use ${placeRefs.length > 1 ? 'them' : 'it'} only for how each thing really looks (the wood and its grain, the bedding, the lamps, the exact paintings and photos, the walls and the floor), at photographic quality.`);
    lines.push(`Where each thing is comes only from <Picture 2>, never from ${photos}: each piece of furniture, painting, photo, screen, door and window of the real room appears exactly once, only at the spot where <Picture 2> shows it, with the size and shape it has in <Picture 1>. Do not add any furniture, screen or painting that <Picture 2> does not have there, and do not repeat any.`);
  } else if (placeRefs.length) lines.push(`Make the walls, floor, furniture, materials, colours and light look like the real place in ${pictureList(placeRefs.map((reference) => reference.picture))}, giving each surface of <Picture 1> the look of its counterpart there. Each artwork, picture or object of the real place appears at most once, only where <Picture 1> has a matching shape in the same place.`);
  const visible = (frame.figures || []).filter((figure) => figure.visible);
  for (const reference of numbered.filter((entry) => entry.kind === 'person')) {
    const figure = visible.find((entry) => entry.id === reference.figure);
    lines.push(figure ? `The ${figureLabel(frame, figure).slice(4)} becomes the person in <Picture ${reference.picture}>: ${sameAsPhoto(figure)}, in the same pose and place.`
      : `The person in <Picture ${reference.picture}>${reference.note ? ` (${reference.note})` : ''} appears in the scene, with the same face, hair, body and clothes.`);
  }
  for (const reference of numbered.filter((entry) => entry.kind === 'object')) lines.push(`The ${reference.note || 'object'} looks exactly like the one in <Picture ${reference.picture}>.`);
  const styles = numbered.filter((entry) => entry.kind === 'style');
  if (styles.length) lines.push(`Match the colour grading, light and photographic look of ${pictureList(styles.map((reference) => reference.picture))}, not ${styles.length > 1 ? 'their' : 'its'} content.`);
  lines.push(...roleLines(numbered, (n) => `<Picture ${n}>`));  // v309
  lines.push('Photorealistic, no text, no watermark.');
  return lines.join('\n');
}

// Restoring a scan's capture: <image 1> is the capture (holes filled), right in framing and positions but rough; the place photos say
// what each thing really looks like. The model redraws each thing where the capture has it, with the look the photos show, and invents
// as little as it can. Qwen Image 2.1 calls the pictures <imageN>, H3-Image <Picture N>.
function restorePrompt(frame, references, look, model, peopleLater = false) {
  const tag = model.startsWith('qwen') ? (n) => `<image${n}>` : (n) => `<Picture ${n}>`;
  const list = (numbers) => numbers.map(tag).join(numbers.length > 2 ? ', ' : ' and ').replace(/, (?=[^,]*$)/, ' and ');
  const numbered = references.map((reference, index) => ({...reference, picture: index + 2}));
  const places = numbered.filter((reference) => reference.kind === 'place');
  const scanned = (frame.snapshot?.objects || []).some((item) => item.type === 'scan');
  const lines = [scanned ? `${tag(1)} is a low-quality render of a 3D scan of a real place, seen from the camera of this shot: blurry, smeared, with holes, stray specks and flat grey areas where the scan saw nothing. Restore it into a sharp, clean photograph of the same place from exactly the same camera.`
    : (frame.snapshot?.objects || []).some((item) => item.color) && frame.snapshot?.lighting?.photo_colors !== false
      ? `${tag(1)} is a crude, flat, untextured 3D render of a real room, seen from the camera of this shot: every wall, door, window, piece of furniture, lamp, plant and painting is a simple block at its real place and size, painted in one flat colour taken from the photos (the paintings, screen and doors show a rough cut of their picture). It is only a layout and colour guide, not the look to keep. Turn it into a real photograph of that room from exactly the same camera: real materials and textures (wood grain, fabric and its folds, plaster, glass, metal), real soft light from the windows and lamps, shadows, reflections and depth, so that it looks like a photo taken in the room, not a 3D render.`
      : `${tag(1)} is a plain grey clay model of a real room, seen from the camera of this shot: every wall, door, window, piece of furniture, lamp, plant and painting is an untextured grey shape at its real place and size. Turn it into a sharp, natural photograph of that real room from exactly the same camera.`,
    `Keep exactly the framing, perspective and lens of ${tag(1)}, and the position, size and shape of every wall, window, door, piece of furniture, lamp and painting as they are in ${tag(1)}. Move nothing, and add no furniture that is not in ${tag(1)}.`];
  if (places.length) {
    lines.push(`${list(places.map((reference) => reference.picture))} ${places.length > 1 ? 'are real photos' : 'is a real photo'} of the same place from other viewpoints. Use ${places.length > 1 ? 'them' : 'it'} only to know what each thing really looks like (the bed and its bedding, the paintings and posters, the wood, the floor, the walls, the lamps, the plants) and redraw each one at its own place in ${tag(1)}, with its real colours, materials, patterns and details. Do not take ${places.length > 1 ? 'their' : 'its'} framing or camera angle. Each painting, poster or object appears once, only where it is in ${tag(1)}.`);
    if (!scanned) lines.push(`Each grey shape takes the look of the thing at that place in the photos: a wall panel keeps its colour and material, a built-in wardrobe its doors and wood, a painting its exact picture, flat on the wall in its frame. The colours of the room come from the photos, never from the grey of the clay.`);
  }
  if (look) lines.push(`The place: ${look}`);
  const visible = (frame.figures || []).filter((figure) => figure.visible);
  if (visible.length && peopleLater && frame.mask) {
    // The mannequins are pasted back after this pass and become the people in the next one: this one is the room alone.
    lines.push(`The grey mannequins in ${tag(1)} are placeholders for people added later: leave them out, and show the empty place behind and under them (the bed and its bedding, the floor, the furniture), as if nobody were there.`);
  } else if (visible.length) lines.push(`Each grey mannequin in ${tag(1)} is a real person in exactly the same pose, place, size and direction: ${visible.length} ${visible.length > 1 ? 'people' : 'person'} in all, no more and no fewer.`);
  for (const reference of numbered.filter((entry) => entry.kind === 'person')) {
    const figure = visible.find((entry) => entry.id === reference.figure);
    lines.push(figure ? `The grey mannequin of ${figureLabel(frame, figure)} becomes the person in ${tag(reference.picture)}: the same face, hair, skin and build, in that same pose and place${figure.description ? ` (${figure.description})` : ''}${wearing(figure, true)}.`
      : `The person in ${tag(reference.picture)}${reference.note ? ` (${reference.note})` : ''} appears in the scene, with the same face, hair, body and clothes.`);
  }
  for (const figure of visible.filter((entry) => !(peopleLater && frame.mask) && !numbered.some((reference) => reference.kind === 'person' && reference.figure === entry.id))) {
    const pose = POSE_DETAILS[(frame.snapshot?.objects || []).find((item) => item.id === figure.id)?.pose];
    const look = gazeWords(frame, figure);
    lines.push(`The grey mannequin of ${figureLabel(frame, figure)} is a real ${personWord(figure)}${figure.description ? ` (${figure.description})` : ''}${wearing(figure)}${pose || look ? `, ${[pose, look].filter(Boolean).join(', ')}` : ''}${peopleLater ? ', with a natural, plain look' : ''}.`);
  }
  for (const reference of numbered.filter((entry) => entry.kind === 'object')) lines.push(`The ${reference.note || 'object'} looks exactly like the one in ${tag(reference.picture)}.`);
  const styles = numbered.filter((entry) => entry.kind === 'style');
  if (styles.length) lines.push(`Match the colour grading and light of ${list(styles.map((reference) => reference.picture))}, not ${styles.length > 1 ? 'their' : 'its'} content.`);
  lines.push(...roleLines(numbered, tag));  // v309
  const lit = numbered.some((reference) => reference.kind === 'aspects' && (reference.aspects || []).some((aspect) => aspect === 'light' || aspect === 'mood'));
  lines.push(`Where ${tag(1)} shows holes or grey emptiness, continue the surfaces around them naturally. Photorealistic, ${lit ? '' : 'natural light, '}no text, no watermark.`);
  return lines.join('\n');
}

// The second pass of a restore with people: <image1> is the restored photo with real but unknown people in place; each person takes the
// face of their picture. Nothing else changes, so the model has one simple job.
function peoplePrompt(frame, people, model, mannequins = true) {
  const tag = model.startsWith('qwen') ? (n) => `<image${n}>` : (n) => `<Picture ${n}>`;
  const visible = (frame.figures || []).filter((figure) => figure.visible);
  if (frame.mask && model.startsWith('qwen')) {
    // With the figures' mask, Qwen repaints only where the people are: <image1> masked, <image2> the same picture unmasked.
    const masked = [`Edit ${tag(1)} only inside its masked area, where the ${mannequins ? 'grey mannequins are' : 'people are'}. Everything outside it stays exactly as it is: the room, the furniture, the bedding, the paintings, the light and the framing.`,
      `${tag(2)} is the same picture, unmasked: ${mannequins ? 'each grey mannequin in it shows exactly where a person is, how big, and in which pose' : 'it shows exactly where each person is, how big, and in which pose'}.`];
    people.forEach((reference, index) => {
      const figure = visible.find((entry) => entry.id === reference.figure);
      const pose = POSE_DETAILS[(frame.snapshot?.objects || []).find((item) => item.id === figure?.id)?.pose];
      const look = figure ? [limbWords(figure), gazeWords(frame, figure)].filter(Boolean).join(', ') : '';
      masked.push(figure ? `The ${mannequins ? 'grey mannequin of the ' : ''}${figureLabel(frame, figure).slice(4)}${pose || look ? `, ${[pose, look].filter(Boolean).join(', ')},` : ''} becomes a real ${personWord(figure)}: the person in ${tag(index + 3)}, with the same face, hair, skin and build${figure.description ? ` (${figure.description})` : ''}${wearing(figure, true)}, in exactly the ${mannequins ? 'mannequin’s' : 'same'} pose, place, size and direction.`
        : `The person in ${tag(index + 3)}${reference.note ? ` (${reference.note})` : ''} is one of the people there, with the same face, hair and skin.`);
    });
    masked.push('Each person is whole, from head to feet, as long as the mannequin, and on top of the bed, seat or floor, never under the covers. Their legs and arms lie exactly along the mannequin’s, and their hands and feet end where the mannequin’s do. Where the mannequin was and the person is not, show only the bed, seat or floor, clean, with no trace of the mannequin. Blend the light and the shadows around each person naturally. Photorealistic, natural skin, no text, no watermark.');
    return masked.join('\n');
  }
  const lines = [`Edit ${tag(1)}, a photo. Keep everything else exactly as it is: the room, the framing, the light, and every person's pose, place, size, direction and clothes${people.some((reference) => clothesOf(visible.find((entry) => entry.id === reference.figure))) ? ' (except the clothes said below)' : ''}. Add no one and remove no one.`,
    'Only change who the people are.'];
  lines.push(`Every person or mannequin in ${tag(1)} keeps exactly its pose, limb by limb: the angle of the head, the torso, the arms, the hands and the legs, and where it looks. If ${tag(1)} still shows grey mannequins, each becomes a real person in exactly that pose; do not stand them up, sit them up or turn them towards the camera.`);
  people.forEach((reference, index) => {
    const figure = visible.find((entry) => entry.id === reference.figure);
    const pose = POSE_DETAILS[(frame.snapshot?.objects || []).find((item) => item.id === figure?.id)?.pose];
    const look = figure ? [limbWords(figure), gazeWords(frame, figure)].filter(Boolean).join(', ') : '';
    lines.push(figure ? `The ${figureLabel(frame, figure).slice(4)} in ${tag(1)}${pose || look ? `, ${[pose, look].filter(Boolean).join(', ')},` : ''} becomes the person in ${tag(index + 2)}: the same face, hair, skin and build${figure.description ? ` (${figure.description})` : ''}${wearing(figure, true)}, in that exact pose.`
      : `The person in ${tag(index + 2)}${reference.note ? ` (${reference.note})` : ''} is one of the people in ${tag(1)}, with the same face, hair and skin.`);
  });
  lines.push('Each face appears once. Photorealistic, natural skin, no text, no watermark.');
  return lines.join('\n');
}

// The photos and video frames a scan in the frame was made from, the nearest to the frame's camera first. Each scan's cameras file
// gives every source view's pose in the scan's own space; the scan's place in the set (as it was when the frame was captured) moves
// them into the set, where they are compared with the frame's camera by direction and distance.
async function scanViews(frame) {
  const snapshot = frame.snapshot || {};
  const camera = (snapshot.cameras || []).find((entry) => entry.id === frame.camera);
  if (!camera) return [];
  const eye = new THREE.Vector3(...camera.position);
  const forward = new THREE.Vector3(...camera.target).sub(eye).normalize();
  const views = [];
  for (const scan of (snapshot.objects || []).filter((item) => item.type === 'scan' && item.cameras_file)) {
    const current = findObject(scan.id) || scan;  // the source list is the scan's, whatever the frame kept
    const hasSource = (name) => (/^photo \d+$/.test(name) && (current.sources || []).some((entry) => entry.name === name)) || (/^frame \d+$/.test(name) && Boolean(current.video));
    let data;
    try { data = await (await fetch(api.fileUrl(state.scene.id, scan.cameras_file))).json(); } catch { continue; }
    const placement = new THREE.Matrix4().compose(new THREE.Vector3(...scan.position),
      new THREE.Quaternion().setFromEuler(new THREE.Euler(...scan.rotation.map((value) => value * Math.PI / 180))), new THREE.Vector3(...scan.scale));
    for (const view of data.cameras || []) {
      if (!hasSource(view.source) || !Array.isArray(view.camera_to_world)) continue;
      const pose = placement.clone().multiply(new THREE.Matrix4().set(...view.camera_to_world.flat()));
      views.push({scan: current, source: view.source, position: new THREE.Vector3().setFromMatrixPosition(pose),
        direction: new THREE.Vector3(0, 0, -1).transformDirection(pose)});
    }
  }
  if (!views.length) return [];
  const spread = Math.max(0.5, ...views.map((view) => view.position.distanceTo(eye)));
  for (const view of views) {
    view.angle = Math.round(view.direction.angleTo(forward) * 180 / Math.PI);
    view.score = view.angle + 60 * view.position.distanceTo(eye) / spread;
  }
  views.sort((first, second) => first.score - second.score);
  // Neighbouring video frames show nearly the same thing: keep views that differ a little from the ones before them.
  const kept = [];
  for (const view of views) {
    if (kept.some((other) => other.direction.angleTo(view.direction) < 0.08 && other.position.distanceTo(view.position) < spread * 0.03)) continue;
    kept.push(view);
  }
  return kept;
}

async function waitForJob(jobId) {
  for (;;) {
    const job = await api.job(jobId);
    if (!['queued', 'running'].includes(job.status)) return job;
    await new Promise((resolve) => setTimeout(resolve, 1500));
  }
}

// The share of empty pixels (0) in a depth map.
async function emptyShare(url) {
  const image = new Image();
  image.src = url;
  await image.decode();
  const width = 320, height = Math.max(1, Math.round(320 * image.naturalHeight / image.naturalWidth));
  const canvas = Object.assign(document.createElement('canvas'), {width, height});
  const context = canvas.getContext('2d', {willReadFrequently: true});
  context.drawImage(image, 0, 0, width, height);
  const data = context.getImageData(0, 0, width, height).data;
  let empty = 0;
  for (let index = 0; index < data.length; index += 4) if (data[index] < 2) empty++;
  return empty / (width * height);
}

async function referenceFile(reference) {
  const source = reference.source;
  if (source.type === 'file') return source.file;
  if (source.type === 'plate') {  // a picture kept in the set's folder: a photo a room was made from
    const blob = await (await fetch(api.fileUrl(state.scene.id, source.path))).blob();
    return new File([blob], source.path.split('/').pop(), {type: blob.type || 'image/jpeg'});
  }
  const url = source.type === 'cast' ? showrunner.fileUrl(state.scene.link.production, source.member.master) : api.scanViewUrl(state.scene.id, source.scan.id, source.view);
  const blob = await (await fetch(url)).blob();
  const name = source.type === 'cast' ? `${source.member.name.replace(/\W+/g, '_')}${({'image/jpeg': '.jpg', 'image/webp': '.webp'})[blob.type] || '.png'}` : `${source.view.replace(/\W+/g, '_')}.jpg`;
  return new File([blob], name, {type: blob.type || 'image/jpeg'});
}

// Areas drawn on a picture (v57; the review draws its own the same way): a box, straight lines (click corner by corner, close on the first
// one, double-click or Enter) or freehand. Each one is "nothing here" (bare wall and floor) or "this thing fills it". zones is the
// array it fills in place: [{box | points, fill}] with shares of the picture.
function zoneDrawer({src, things, zones, onChange = () => {}}) {
  const image = h('img', {src, alt: ''});
  const canvas = h('canvas', {class: 'review-overlay'});
  const list = h('div', {class: 'zone-list'});
  let tool = '', start = null, dragging = null, hover = null;
  const outline = (zone) => zone.points || [[zone.box[0], zone.box[1]], [zone.box[2], zone.box[1]], [zone.box[2], zone.box[3]], [zone.box[0], zone.box[3]]];
  const draw = () => {
    const c = canvas.getContext('2d');
    c.clearRect(0, 0, canvas.width, canvas.height);
    c.lineWidth = Math.max(2, canvas.width / 400);
    c.lineJoin = 'round';
    const trace = (points, close) => {
      c.beginPath();
      points.forEach(([x, y], index) => (index ? c.lineTo(x * canvas.width, y * canvas.height) : c.moveTo(x * canvas.width, y * canvas.height)));
      if (close) c.closePath();
    };
    zones.forEach((zone, number) => {
      trace(outline(zone), true);
      c.fillStyle = zone.fill ? 'rgba(60, 150, 230, 0.3)' : 'rgba(230, 70, 60, 0.3)';
      c.strokeStyle = zone.fill ? 'rgb(60, 150, 230)' : 'rgb(230, 70, 60)';
      c.fill();
      c.stroke();
      const [lx, ly] = outline(zone).reduce(([ax, ay], [x, y]) => [Math.min(ax, x), Math.min(ay, y)], [1, 1]);
      c.fillStyle = c.strokeStyle;
      c.font = `bold ${Math.round(canvas.height / 18)}px sans-serif`;
      c.fillText(String(number + 1), lx * canvas.width + 6, ly * canvas.height + canvas.height / 16);
    });
    if (dragging) {
      trace(dragging.box ? outline(dragging) : [...dragging.points, ...(tool === 'lines' && hover ? [hover] : [])], tool !== 'lines');
      c.strokeStyle = 'rgb(245, 195, 40)';
      c.setLineDash([10, 6]);
      c.stroke();
      c.setLineDash([]);
    }
  };
  image.addEventListener('load', () => { canvas.width = image.naturalWidth; canvas.height = image.naturalHeight; draw(); });
  const at = (event) => {
    const rect = canvas.getBoundingClientRect();
    return [Math.max(0, Math.min(1, (event.clientX - rect.left) / rect.width)), Math.max(0, Math.min(1, (event.clientY - rect.top) / rect.height))];
  };
  const area = (points) => Math.abs(points.reduce((sum, [x, y], index) => { const [nx, ny] = points[(index + 1) % points.length]; return sum + x * ny - nx * y; }, 0)) / 2;
  const finish = (zone) => {
    if (zone && area(outline(zone)) > 0.0004) zones.push({...(zone.points ? {points: zone.points.map(([x, y]) => [+x.toFixed(4), +y.toFixed(4)])} : {box: zone.box}), fill: ''});
    dragging = null;
    hover = null;
    setTool('');
    renderList();
    onChange();
  };
  canvas.addEventListener('pointerdown', (event) => {
    start = at(event);
    if (tool === 'box') { canvas.setPointerCapture(event.pointerId); dragging = {box: [...start, ...start]}; }
    else if (tool === 'free') { canvas.setPointerCapture(event.pointerId); dragging = {points: [start]}; }
  });
  canvas.addEventListener('pointermove', (event) => {
    const [x, y] = at(event);
    if (tool === 'lines' && dragging) { hover = [x, y]; draw(); return; }
    if (!dragging) return;
    if (tool === 'box') dragging.box = [Math.min(start[0], x), Math.min(start[1], y), Math.max(start[0], x), Math.max(start[1], y)];
    else if (tool === 'free') { const [lx, ly] = dragging.points[dragging.points.length - 1]; if (Math.hypot(x - lx, y - ly) > 0.004) dragging.points.push([x, y]); }
    draw();
  });
  canvas.addEventListener('pointerup', (event) => {
    if (tool === 'box' || tool === 'free') { finish(dragging); return; }
    if (tool !== 'lines') return;
    const here = at(event);
    dragging = dragging || {points: []};
    const first = dragging.points[0];
    if (first && dragging.points.length >= 3 && Math.hypot(here[0] - first[0], here[1] - first[1]) < 0.02) { finish(dragging); return; }
    dragging.points.push(here);
    draw();
  });
  canvas.addEventListener('dblclick', () => { if (tool === 'lines' && dragging?.points.length >= 3) finish(dragging); });
  canvas.tabIndex = 0;
  canvas.addEventListener('keydown', (event) => {
    if (tool !== 'lines' || !dragging) return;
    if (event.key === 'Enter' && dragging.points.length >= 3) { event.preventDefault(); finish(dragging); }
    if (event.key === 'Backspace') { event.preventDefault(); dragging.points.pop(); draw(); }
  });
  const buttons = [['box', t('Box (area)')], ['lines', t('Lines')], ['free', t('Freehand')]].map(([key, label]) => {
    const button = h('button', {class: 'plain', type: 'button', 'data-tool': key}, label);
    button.addEventListener('click', () => { setTool(tool === key ? '' : key); canvas.focus(); });
    return button;
  });
  const setTool = (key) => {
    tool = key;
    dragging = null;
    buttons.forEach((button) => button.classList.toggle('on', button.dataset.tool === key));
    canvas.classList.toggle('drawing', Boolean(key));
    draw();
  };
  const renderList = () => {
    list.replaceChildren(...zones.map((zone, number) => {
      const what = h('select', {},
        h('option', {value: '', selected: !zone.fill}, t('Nothing here (bare wall and floor)')),
        ...things.map((thing) => h('option', {value: thing.id, selected: zone.fill === thing.id}, t('Fill it with: {name}', {name: thing.name}))));
      what.addEventListener('change', () => { zone.fill = what.value; renderList(); onChange(); });
      return h('div', {class: `review-row zone${zone.fill ? ' fill' : ''}`},
        h('span', {class: 'review-number'}, String(number + 1)), what,
        h('button', {class: 'plain', type: 'button', onclick: () => { zones.splice(number, 1); renderList(); onChange(); }}, t('Remove')));
    }));
    draw();
  };
  renderList();
  return h('div', {class: 'zone-drawer'}, h('div', {class: 'review-picture'}, image, canvas),
    h('div', {class: 'review-tools'}, h('span', {class: 'muted'}, t('Draw an area:')), ...buttons), list);
}

// v251 (the user's video: a camera route through the house, a photo of each room, then a video walking through it)
async function houseTour() {
  try {
    await save();
    toast(t('Placing a camera in each room…'));
    const made = await api.houseTour(state.scene.id);
    const fresh = await api.scene(state.scene.id);
    adoptServerScene(fresh.scene);
    await new Promise((resolve) => setTimeout(resolve, 2500));  // the models of the rooms loaded before the pictures are taken
    let count = 0;
    for (const id of made.cameras) {
      const camera = findCamera(id);
      if (!camera) continue;
      const {clay, depth, mask, ids, idsLegend, figures, place, solos} = await stage.capture(camera.id);
      const frame = await api.capture(state.scene.id, clay, depth, mask, {camera: camera.id, camera_name: camera.name, camera_data: JSON.parse(JSON.stringify(camera)),
        label: camera.name, figures, ids_legend: idsLegend, solos: solos.map((one) => one.id), statues: solos.filter((one) => one.statue).map((one) => one.id)}, ids, place, solos.map((one) => one.blob), solos.filter((one) => one.statue).map((one) => one.statue));
      state.frames.push(frame);
      count += 1;
      renderFrames();
    }
    toast(t('The tour: {count} rooms, a camera and a frame each ({rooms}). Make the first one realistic and tick «The same for every room of the tour».',
      {count, rooms: made.rooms.join(' → ')}));
  } catch (error) { fail(error); }
}

// v251: the frames of the house tour (one per room), in the order of the walk
function tourFrames() {
  const number = (frame) => Number(String(frame.camera_data?.shot || '').replace(/^Tour\s*/, '')) || 0;
  const latest = new Map();
  for (const frame of state.frames) if (String(frame.camera_data?.shot || '').startsWith('Tour')) latest.set(frame.camera, frame);
  return [...latest.values()].sort((a, b) => number(a) - number(b));
}

async function realisticDialog(frame) {
  const tourAll = String(frame.camera_data?.shot || '').startsWith('Tour') && tourFrames().length > 1
    ? h('input', {type: 'checkbox', checked: true}) : null;
  const cast = (state.sr.production?.cast || []).filter((member) => member.master);
  const figures = (frame.figures || []).filter((figure) => figure.visible);
  const references = [];
  let views = [];
  const add = (reference) => {
    if (references.length >= MAX_REFERENCES) { toast(t('Up to {count} reference pictures.', {count: MAX_REFERENCES}), 'error'); return false; }
    references.push({note: '', figure: '', aspects: ['light'], on: '', avoid: '', ...reference, key: uid('ref')});
    return true;
  };
  for (const figure of figures) {  // figures played by someone in the cast start with that person's picture
    const member = cast.find((entry) => entry.id === figure.cast);
    if (member) add({kind: 'person', figure: figure.id, source: {type: 'cast', member}, thumb: showrunner.fileUrl(state.scene.link.production, member.master)});
  }
  for (const figure of figures) {  // v214: a person given a real photo of her starts with it
    const photo = (frame.snapshot?.objects || []).find((item) => item.id === figure.id)?.photo || state.scene.objects.find((item) => item.id === figure.id)?.photo;
    if (photo && !references.some((reference) => reference.figure === figure.id)) add({kind: 'person', figure: figure.id, source: {type: 'plate', path: photo}, thumb: api.fileUrl(state.scene.id, photo)});
  }
  for (const path of [...new Set((frame.snapshot?.objects || []).flatMap((item) => item.photos || []))].slice(0, 4)) {
    add({kind: 'place', source: {type: 'plate', path}, thumb: api.fileUrl(state.scene.id, path)});
  }

  // v313: the set is a place of the production: its picture gives the light, the colours, the materials and the atmosphere (never where things are)
  const home = (state.sr.production?.cast || []).find((member) => member.id === state.scene.link?.card && member.master);
  if (home) add({kind: 'aspects', aspects: ['light', 'colours', 'material', 'mood'], source: {type: 'cast', member: home}, thumb: showrunner.fileUrl(state.scene.link.production, home.master)});

  const look = h('textarea', {class: 'field', style: 'min-height:60px', placeholder: t('A rain-soaked concrete arena at dusk, warm sodium lights, light haze')});
  look.value = state.scene.prompt || '';
  const prompt = h('textarea', {class: 'field'});
  const structureText = h('textarea', {class: 'field', style: 'min-height:90px'});
  const list = h('div', {class: 'ref-list'});
  const tip = h('p', {class: 'note'});
  const scanButton = h('button', {class: 'plain', hidden: true, onclick: (event) => scanMenu(event)}, t('From the scan…'));
  // Three ways: 'structure' draws a photo on the depth map (Z-Image), 'anyangle' turns the real photo nearest to the camera to the
  // frame's angle (Qwen Image 2.1 + AnyAngle), 'free' lets H3-Image work from the clay frame. People and looks are added by H3-Image after.
  const scannedFrame = (frame.snapshot?.objects || []).some((item) => item.type === 'scan');
  // A room made from photos: its clay pieces keep the photos they came from. Restoring the clay capture with them gives the room its
  // real look (the dark panel, the black bed, the white nightstands) where everything already is.
  const roomPhotos = [...new Set((frame.snapshot?.objects || []).flatMap((item) => item.photos || []))];
  const clayRoom = !scannedFrame && roomPhotos.length > 0;
  // A scan's capture already has every position and the real colours: restoring it with the place photos invents the least.
  // A room in its photos' colours: Keep positions, with the capture as a colour guide that lines up (the depth holds every position).
  const colouredCapture = clayRoom && (frame.snapshot?.objects || []).some((item) => item.color) && frame.snapshot?.lighting?.photo_colors !== false;
  let method = scannedFrame ? 'restore' : colouredCapture && frame.depth ? 'structure' : clayRoom ? 'restore' : frame.depth ? 'structure' : 'free';
  let methodChosen = false;
  let sourceView = null;
  const isStructure = () => method === 'structure';
  const isRestore = () => method === 'restore';
  // Turbo first (v51); the choice is remembered in the plugin's settings
  let restoreModel = ['qwen_image_21_turbo_7B', 'qwen_image_21_7B', 'h3'].includes(state.status?.config?.edit_model) ? state.status.config.edit_model : 'qwen_image_21_turbo_7B';
  const restoreSelect = h('select', {}, [['qwen_image_21_turbo_7B', t('Qwen Image 2.1 Turbo (8 steps, faster)')], ['qwen_image_21_7B', t('Qwen Image 2.1 (40 steps, best)')], ['h3', t('H3-Image (16 megapixels)')],
    ['qwen_image_edit_plus2_20B', t('Qwen Image Edit 2511 (+ the realism LoRA, if set)')], ['minimax_p_h3_image', t('P-H3-Image (photorealism, 8 pictures; Texture + realism)')]]
    .map(([value, label]) => h('option', {value, selected: value === restoreModel}, label)));
  restoreSelect.addEventListener('change', () => {
    restoreModel = restoreSelect.value;
    rebuild();
    api.saveSettings({edit_model: restoreModel}).then((saved) => { state.status.config = saved; }).catch(() => {});
  });
  const peopleHead = h('h2', {style: 'margin-top:10px', hidden: true}, t('Prompt for the people (second pass)'));
  const peopleText = h('textarea', {class: 'field', style: 'min-height:90px', hidden: true});
  // With people in a restore, the room is restored first (mannequins become unknown people) and the faces are given in a second pass.
  // v215: Texture + realism too: its pass takes no pictures, so the people's photos go in a pass of their own after it
  const restorePeople = () => isRestore() || (isStructure() && (pipeline === 'texture' || editReferences().length > editReferences().filter((reference) => reference.kind === 'person').length || useScanColours()))
    ? editReferences().filter((reference) => reference.kind === 'person') : [];
  const restoreFirst = () => editReferences().filter((reference) => !restorePeople().includes(reference));
  // The editing model, for Restore and for the second pass of Keep positions. Qwen Image 2.1 calls the pictures <imageN>.
  const modelRow = fieldRow(t('Model'), restoreSelect, t('For the look, the people and the second pass'));
  const asModel = (text) => restoreModel.startsWith('qwen') ? text.replace(/<Picture (\d+)>/g, '<image$1>') : text;
  // NVIDIA Difix cleans the capture (holes, smears, floating bits) guided by the nearest real photo, before the room pass.
  let useDifix = Boolean(state.status?.difix);
  const difixRow = h('div');
  const renderDifix = () => {
    const working = state.jobs.some((job) => job.kind === 'difix' && ['queued', 'running'].includes(job.status));
    difixRow.replaceChildren(state.status?.difix
      ? h('label', {class: 'check', title: t('A single-step model made to clean views of 3D reconstructions, guided by the nearest real photo. Research and non-commercial use only.')},
        h('input', {type: 'checkbox', checked: useDifix, onchange: (event) => { useDifix = event.target.checked; }}), t('Clean the capture with Difix first (NVIDIA, non-commercial)'))
      : h('div', {class: 'actions'}, h('button', {class: 'plain', disabled: working, onclick: async () => {
        try { const job = await api.installDifix(state.scene.id); state.jobs.push(job); renderJobs(); pollJobs(); renderDifix(); } catch (error) { fail(error); }
      }}, working ? t('Downloading Difix…') : t('Download Difix (NVIDIA)')), h('span', {class: 'note'}, t('Cleans the capture before restoring it. About 5 GB, once. Research and non-commercial use only.'))));
  };
  renderDifix();
  // How much of the room pass starts from the capture itself: a capture of splats already looks like a photo, so the model only has to
  // improve it and cannot move anything; a capture of points (blocks and holes) is better redrawn freely.
  const splatFrame = (frame.snapshot?.objects || []).some((item) => item.type === 'scan' && item.splats && item.show_splats !== false);
  let fidelity = splatFrame ? 0.3 : 0;  // tested on real splat scans: more keeps the scan's blur, less lets things move; clay in the photos' colours: 0
  const fidelityRow = fieldRow(t('Fidelity to the capture'), slider(fidelity, 0, 1, 0.05, (value) => { fidelity = value; }),
    t('0: the model redraws the room freely (it may move things). Higher: it starts from the capture itself and only improves its look, so nothing moves. Best with splat scans.'));
  const restoreBlock = clayRoom ? h('div', {}, fidelityRow,
    h('p', {class: 'note'}, t('Picture 1 is your clay capture: the walls, doors, windows and furniture stay where they are. The photos of the room, added for you, say what each thing really looks like (the walls, the bed, the paintings, the wood), so the model paints the clay with the real room instead of inventing one. Keep fidelity low: the clay is grey and has to change a lot.')),
    h('p', {class: 'note warning'}, t('With the photos\' colours on the clay, keep fidelity between 0 and 0.2: higher, the model starts from the flat render and keeps its look, so it hardly becomes a photo.')))
    : h('div', {}, difixRow, fidelityRow,
    h('p', {class: 'note'}, t('Picture 1 is your capture, with its holes filled: positions and framing come from it. The place photos only say what each thing looks like (the bed, the paintings, the wood), so the model draws them where the capture has them instead of inventing them. Add the photos that show the things in the frame.')),
    h('p', {class: 'note warning'}, t('For close shots, where the scan breaks into blocks and grey gaps, use Keep positions: the depth map holds the framing, which a broken capture cannot.')));
  const isAnyangle = () => method === 'anyangle' && sourceView;
  // A scan's depth map is noisy: followed too closely, its specks become objects. Clay sets are clean and can be followed closely.
  let strength = (frame.snapshot?.objects || []).some((item) => item.type === 'scan') ? 0.8 : 0.8;
  const modeChips = h('div', {class: 'chips'});
  const strengthRow = fieldRow(t('Structure strength'), slider(strength, 0.5, 1.1, 0.05, (value) => { strength = value; }), t('How closely the photo follows the depth map'));
  const copyPlaceSlot = h('div');  // filled below, once the place-photo choice exists
  // v54: the second pass paints over the structure photo itself (image to image) instead of drawing the room again: the framing and
  // every position cannot move. The user's frame came out as a wide shot of the whole room from a close capture.
  let lockFraming = true;
  const lockBox = h('input', {type: 'checkbox', checked: true});
  lockBox.addEventListener('change', () => { lockFraming = lockBox.checked; });
  const lockRow = h('label', {class: 'check', title: t('The second pass paints over the structure photo (made from the depth map) instead of drawing the room again: it changes the look, never where things are. Off: freer, but the model can reframe the room after the references')},
    lockBox, t('Lock the framing (paint over the structure photo)'));
  // v55: how the look is made after the structure photo. "objects": each thing inpainted alone inside its mask from its picture alone,
  // then one light pass for coherence; "": everything in one pass with all the references (up to v54).
  let pipeline = null;  // chosen on the first rebuild, when the dialog knows whether the capture is a room's coloured clay
  let coherence = 0.3;
  const pipelineChips = h('div', {class: 'chips'});
  const coherenceValue = h('span', {class: 'muted'});
  const coherenceSlider = h('input', {type: 'range', min: 0, max: 0.5, step: 0.05, value: coherence});
  coherenceSlider.addEventListener('input', () => { coherence = +coherenceSlider.value; coherenceValue.textContent = coherence.toFixed(2); });
  coherenceValue.textContent = coherence.toFixed(2);
  const coherenceRow = h('label', {class: 'field', title: t('How much the last pass may change the finished picture to make it one coherent photo (light, shadows, edges). 0: no last pass. Above 0.4 it can start to change things')},
    h('span', {}, t('Final coherence')), coherenceSlider, coherenceValue);
  const pipelineNote = h('p', {class: 'note'});
  // v57: said before painting, kept per frame: areas of the capture (nothing there, or a thing fills them) and things that are not so
  const notesKey = `previs3d:before:${state.scene.id}:${frame.id}`;
  let before = {zones: [], absent: ''};
  try { before = {...before, ...JSON.parse(localStorage.getItem(notesKey) || '{}')}; } catch { /* storage may be off */ }
  const saveBefore = () => { try { localStorage.setItem(notesKey, JSON.stringify(before)); } catch { /* storage may be off */ } };
  const frameThings = (frame.snapshot?.objects || []).filter((item) => !['wall', 'plane', 'figure', 'scan', 'camera'].includes(item.type));
  const absentText = h('textarea', {rows: 2, placeholder: t('One per line, e.g. no window on the left wall'), value: before.absent});
  absentText.value = before.absent;
  absentText.addEventListener('input', () => { before.absent = absentText.value; saveBefore(); });
  const beforeBlock = h('div', {class: 'before-block'},
    h('h2', {style: 'margin-top:10px'}, t('Before painting: what is not so')),
    h('p', {class: 'note'}, t('Draw on the capture where there is nothing (bare wall and floor), or where a thing reaches (the wardrobe fills the whole wall). Anything that is no thing of the set is painted as wall anyway.')),
    zoneDrawer({src: api.fileUrl(state.scene.id, frame.clay), things: frameThings, zones: before.zones, onChange: saveBefore}),
    h('label', {class: 'field-stack'}, h('span', {}, t('Not in this room')), absentText));
  let snapback = true;
  const snapbackBox = h('input', {type: 'checkbox', checked: true});
  snapbackBox.addEventListener('change', () => { snapback = snapbackBox.checked; });
  const snapbackRow = h('label', {class: 'check', title: t('Ideogram copies back the pixels of image 1 that the edit did not change, so they stay exact. Off if the whole picture should change its look')},
    snapbackBox, t('Snapback (keep what the edit did not change)'));
  // v63: what Z-Image's ControlNet follows. The sketch (every object's outline from the capture's object-id map and the clay's edges)
  // shows the paintings, the window and the doors, which a depth map cannot: they are flat on their wall.
  let control = null;
  const controlChips = h('div', {class: 'chips'});
  const controlNote = h('p', {class: 'note'});
  const controlRow = h('div', {}, h('h2', {style: 'margin-top:10px'}, t('The structure follows')), controlChips, controlNote);
  // v66, Texture + realism (the user's idea): the set's capture with every thing in its own picture and colour, made a photo by one light
  // pass that starts from it. "Change" is how much that pass may change it; the textures can be taken again from the frame's camera.
  let change = 0.85;
  // v68: in hundredths (0.86, 0.87…), with a box to type it
  const changeValue = h('input', {type: 'number', min: 0.3, max: 1, step: 0.01, value: change.toFixed(2), class: 'number-small'});
  const changeSlider = h('input', {type: 'range', min: 0.3, max: 1, step: 0.01, value: change});
  changeSlider.addEventListener('input', () => { change = +changeSlider.value; changeValue.value = change.toFixed(2); });
  changeValue.addEventListener('change', () => { change = Math.max(0.3, Math.min(1, +changeValue.value || 0.85)); changeSlider.value = change; changeValue.value = change.toFixed(2); });
  const changeRow = h('label', {class: 'field', title: t('Low (0.5): the capture almost as it is, it still looks like a render. 0.9: a photo, the layout kept. 1: the model redraws it freely as a photo (most real, may change small things)')},
    h('span', {}, t('How much it may change')), changeSlider, changeValue);
  const texturedThumb = h('img', {class: 'textured-thumb', alt: ''});
  const showTextured = () => {
    const prepared = typeof usePrepared !== 'undefined' && usePrepared && !chain && frame.prepared;
    texturedThumb.src = `${api.fileUrl(state.scene.id, prepared ? frame.prepared : frame.textured || frame.clay)}&v=${Date.now()}`;
  };
  // the camera as it was when the frame was taken (the free view's camera moves with every capture), else as it is now
  const camera = frame.camera_data || (frame.snapshot?.cameras || []).find((entry) => entry.id === frame.camera) || state.scene.cameras.find((entry) => entry.id === frame.camera);
  const refreshButton = h('button', {class: 'plain', type: 'button', disabled: !camera,
    title: camera ? t('Take this camera\'s capture again with the set as it is now: the pictures alone, the colours and the textured models given since') : t('The camera of this frame is no longer in the set')}, t('Update the textures'));
  refreshButton.addEventListener('click', async () => {
    if (state.scene.lighting?.photo_colors === false) { toast(t('Turn on “Photo colours” in the set first: without them the capture is grey clay.'), 'error'); return; }
    refreshButton.disabled = true;
    refreshButton.textContent = t('Capturing…');
    try {
      await new Promise((resolve) => setTimeout(resolve, 400));  // the textures that are still loading
      const {clay, depth, ids, idsLegend} = await stage.captureAs(camera);
      const updated = await api.textured(state.scene.id, frame.id, clay, depth, ids, idsLegend);
      frame.textured = updated.textured;
      Object.assign(frame, {depth: updated.depth, ids: updated.ids, ids_legend: updated.ids_legend});
      const synced = state.frames.find((entry) => entry.id === frame.id);
      if (synced) Object.assign(synced, {textured: updated.textured, depth: updated.depth, ids: updated.ids, ids_legend: updated.ids_legend});
      frame.prepared = '';
      usePrepared = false;
      usePreparedRow.hidden = true;
      const stored = state.frames?.find?.((entry) => entry.id === frame.id);
      if (stored) stored.textured = updated.textured;
      showTextured();
      toast(t('Textures updated: this is what the pass starts from.'));
    } catch (error) { fail(error); }
    refreshButton.disabled = !camera;
    refreshButton.textContent = t('Update the textures');
  });
  // v81: the minimal text (the user's idea): nothing named, nothing invented; remembered
  let simpleText = localStorage.getItem('previs3d:simple-text') !== '0';
  const simpleRow = h('label', {class: 'plain', title: t('Only “make it photorealistic, keep everything, add nothing”: no room description, no list of materials, so the model does not add what the picture does not have')},
    h('input', {type: 'checkbox', checked: simpleText, onchange: (event) => { simpleText = event.target.checked; try { localStorage.setItem('previs3d:simple-text', simpleText ? '1' : '0'); } catch { /* not kept */ } }}),
    ` ${t('Minimal text (more faithful: it invents nothing)')}`);
  const textureMood = moodField();
  // v84, the capture described in detail (the user's idea; Anything2Real's template "change the picture 1 to realistic photograph,
  // [description]"): Deepy writes every visible thing, the user corrects it; with text here it is what is sent
  const captureText = h('textarea', {class: 'field', style: 'min-height:90px', placeholder: t('Empty: the minimal text. Or let Deepy describe the capture, and correct it')});
  try { captureText.value = localStorage.getItem(`previs3d:capture-text:${frame.id}`) || ''; } catch { /* none */ }
  captureText.addEventListener('input', () => { try { localStorage.setItem(`previs3d:capture-text:${frame.id}`, captureText.value); } catch { /* not kept */ } });
  const captureButton = h('button', {class: 'plain', type: 'button', title: t('Deepy looks at the capture with its textures and writes every thing that is visible, where it is, its colour and material, and nothing else')},
    t('Describe the capture (Deepy)'));
  captureButton.addEventListener('click', async () => {
    captureButton.disabled = true;
    captureButton.textContent = t('Deepy is describing the capture…');
    try {
      const job = await api.describeCapture(state.scene.id, frame.id);
      state.jobs.push(job);
      renderJobs();
      pollJobs();
      const done = await waitForJob(job.id);
      if (done.status === 'done' && done.result?.text) {
        captureText.value = done.result.text;
        captureText.dispatchEvent(new Event('input'));
      } else if (done.status === 'error') toast(tServer(done.error), 'error');
    } catch (error) { fail(error); } finally {
      captureButton.disabled = false;
      captureButton.textContent = t('Describe the capture (Deepy)');
    }
  });
  const captureRow = h('div', {class: 'field-stack'}, h('span', {}, t('The capture, described in detail')), captureText,
    h('div', {class: 'actions', style: 'margin:4px 0 0'}, captureButton,
      h('span', {class: 'note'}, t('With text here, this is what is sent: “change the picture 1 to a realistic photograph, …”, every visible thing told. Only what is in the capture: nothing to invent.'))));
  // v84: the realism LoRA of Qwen Image Edit 2511 (Anything2Real, Reality Transform…), kept in the settings
  const loraInput = h('input', {type: 'text', class: 'field', value: state.status?.config?.realism_lora || '', placeholder: t('File name in WanGP’s LoRA folder for Qwen Image Edit, or a URL')});
  const loraStrength = h('input', {type: 'number', class: 'number-small', min: 0.1, max: 1.5, step: 0.05, value: state.status?.config?.realism_lora_strength ?? 0.85});
  const saveLora = () => api.saveSettings({realism_lora: loraInput.value.trim(), realism_lora_strength: +loraStrength.value || 0.85}).then((saved) => { state.status.config = saved; }).catch(fail);
  loraInput.addEventListener('change', saveLora);
  loraStrength.addEventListener('change', saveLora);
  const realismLoraRow = h('div', {class: 'field-stack'}, h('span', {}, t('Realism LoRA (Qwen Image Edit 2511)')), h('div', {class: 'actions', style: 'margin:0'}, loraInput, loraStrength),
    realismLoraButton((file) => { loraInput.value = file; }),
    h('p', {class: 'note'}, t('For example Anything2Real for Qwen Edit 2511 (Civitai): put its file in WanGP’s LoRA folder for Qwen Image Edit and write its name here. Recommended strength 0.75 to 1.')));
  // v85: LoRAs for Qwen Image 2.1 (Anything2Real for Qwen 2.1, the Consistency LoRA…), several with their strengths
  const qwen21Loras = h('input', {type: 'text', class: 'field', value: state.status?.config?.qwen21_loras || '',
    placeholder: 'Qwen2.1_Anything2RealCharacters.safetensors:0.9, qwen-image-2.1-consistency.safetensors:1'});
  qwen21Loras.addEventListener('change', () => api.saveSettings({qwen21_loras: qwen21Loras.value.trim()}).then((saved) => { state.status.config = saved; }).catch(fail));
  const qwen21LoraRow = h('div', {class: 'field-stack'}, h('span', {}, t('LoRAs for Qwen Image 2.1')), qwen21Loras,
    h('p', {class: 'note'}, t('Files in WanGP’s LoRA folder for Qwen Image 2.1 (or URLs), separated by commas, each with :strength. For example Anything2Real for Qwen 2.1 at 0.9 and the Qwen Image 2.1 Consistency LoRA at 1 (it keeps everything in its place). Also used by “make it more real”. Empty: none.')));
  // v86: a sample first (the user's idea): AnyAngle redraws a real photo of the room from this camera, and the pass takes its look
  let samplePhoto = '';
  let sampleStrength = 1;
  const sampleLora = h('div', {class: 'actions', style: 'margin:0'});
  const renderSampleLora = () => {
    sampleLora.replaceChildren();
    if (state.status?.anyangle_lora) return;
    const working = state.jobs.some((job) => job.kind === 'lora' && ['queued', 'running'].includes(job.status));
    sampleLora.append(h('button', {class: 'plain', disabled: working, onclick: async () => {
      try { const job = await api.installAnyangle(state.scene.id); state.jobs.push(job); renderJobs(); pollJobs(); renderSampleLora(); } catch (error) { fail(error); }
    }}, working ? t('Downloading the AnyAngle LoRA…') : t('Download the AnyAngle LoRA')), h('span', {class: 'note'}, t('Needed once. It goes to Qwen Image 2.1’s LoRA folder.')));
  };
  renderSampleLora();
  const sampleRow = h('div', {class: 'field-stack'}, h('span', {}, t('First a sample with AnyAngle')),
    styleChooser('', (value) => { samplePhoto = value; checkLimit(); }),
    h('label', {class: 'field'}, h('span', {}, t('Angle strength')), slider(sampleStrength, 0.5, 1.5, 0.05, (value) => { sampleStrength = value; }),
      t('Higher follows the frame’s camera more and the photo’s framing less')),
    sampleLora,
    h('p', {class: 'note'}, t('Choose a real photo of the room: AnyAngle redraws it from this camera (a sample of how it would look, with the room’s real light), and the pass takes its look while the capture keeps every thing in its place. It is in place of the style photo. None: no sample. The sample is a step in Compare.')));
  // v87, phase 0: the capture prepared before any model (shadows from the depth map, a real photo's colour, grain), and the way to go:
  // step by step (prepare it here, look, then make it realistic, then "make it more real") or all at once (every phase in one go)
  const prepare = {shadows: true, grain: true, colour: ''};
  let usePrepared = Boolean(frame.prepared);
  let chain = localStorage.getItem('previs3d:chain') === '1';
  let finishChange = 0.3;
  const check = (label, key, title) => h('label', {class: 'plain', title}, h('input', {type: 'checkbox', checked: prepare[key], onchange: (event) => { prepare[key] = event.target.checked; }}), ` ${label}`);
  const usePreparedBox = h('input', {type: 'checkbox', checked: usePrepared, onchange: (event) => { usePrepared = event.target.checked; showTextured(); }});
  const usePreparedRow = h('label', {class: 'plain', hidden: !frame.prepared}, usePreparedBox, ` ${t('Start from the prepared capture')}`);
  const prepareButton = h('button', {class: 'plain', type: 'button'}, t('Prepare it now (step by step)'));
  prepareButton.addEventListener('click', async () => {
    prepareButton.disabled = true;
    try {
      const updated = await api.prepareCapture(state.scene.id, frame.id, prepare);
      frame.prepared = updated.prepared;
      const stored = state.frames.find((entry) => entry.id === frame.id);
      if (stored) stored.prepared = updated.prepared;
      usePrepared = true;
      usePreparedBox.checked = true;
      usePreparedRow.hidden = false;
      showTextured();
      toast(t('The capture is prepared: this is what the realism pass starts from.'));
    } catch (error) { fail(error); }
    prepareButton.disabled = false;
  });
  const prepareRow = h('div', {class: 'field-stack'}, h('span', {}, t('Prepare the capture (no model: nothing can be invented)')),
    h('div', {class: 'actions', style: 'margin:0;flex-wrap:wrap'},
      check(t('Shadows in corners and under things'), 'shadows', t('From the depth map: the corners, the edges where things meet and the gaps under the furniture get their shadow')),
      check(t('Grain and vignette'), 'grain', t('A little photographic grain and darker edges'))),
    h('div', {class: 'field-stack'}, h('span', {class: 'muted small'}, t('The colour of a real photo')), styleChooser('', (value) => { prepare.colour = value; })),
    h('div', {class: 'actions', style: 'margin:4px 0 0'}, prepareButton, usePreparedRow));
  const finishValue = h('input', {type: 'number', min: 0, max: 0.8, step: 0.01, value: finishChange.toFixed(2), class: 'number-small'});
  const finishSlider = h('input', {type: 'range', min: 0, max: 0.8, step: 0.01, value: finishChange});
  finishSlider.addEventListener('input', () => { finishChange = +finishSlider.value; finishValue.value = finishChange.toFixed(2); });
  finishValue.addEventListener('change', () => { finishChange = Math.max(0, Math.min(0.8, +finishValue.value || 0)); finishSlider.value = finishChange; finishValue.value = finishChange.toFixed(2); });
  const finishRow = h('label', {class: 'field', title: t('The last phase: “make it more real” with its own LoRAs. 0: none')}, h('span', {}, t('Finish at the end')), finishSlider, finishValue);
  const chainNote = h('p', {class: 'note'});
  const chainChips = h('div', {class: 'chips'});
  const renderChain = () => {
    chainChips.replaceChildren(
      h('button', {type: 'button', class: chain ? '' : 'on', onclick: () => { chain = false; localStorage.setItem('previs3d:chain', '0'); renderChain(); showTextured(); }}, t('Step by step')),
      h('button', {type: 'button', class: chain ? 'on' : '', onclick: () => { chain = true; localStorage.setItem('previs3d:chain', '1'); renderChain(); showTextured(); }}, t('All at once')));
    finishRow.hidden = !chain;
    prepareButton.hidden = chain;
    usePreparedRow.hidden = chain || !frame.prepared;
    chainNote.textContent = chain
      ? t('All at once: one job prepares the capture (as ticked above), makes the AnyAngle sample if one is chosen, the realism pass and the finish. Every phase is a step in Compare.')
      : t('Step by step: prepare the capture here and look at it; Make it realistic starts from it; then, in the version, Make it more real, the review… you decide at every step.');
  };
  renderChain();
  const chainRow = h('div', {class: 'field-stack'}, h('span', {}, t('How to go')), chainChips, finishRow, chainNote);
  let textureStyle = '';
  const textureStyleRow = h('div', {class: 'field-stack'}, h('span', {}, t('Style from')), styleChooser('', (value) => { textureStyle = value; checkLimit(); }),
    h('p', {class: 'note'}, t('One photo whose light, colour and grain it takes, never its content: a photo of the room, or any photo you like.')));
  const textureBlock = h('div', {class: 'texture-block'},
    h('div', {class: 'textured-row'}, texturedThumb, h('div', {},
      h('p', {class: 'note'}, t('This is what the pass starts from: the set with every thing in its own picture and colour (the pictures alone of the review, the textured models, the wall colours). The better it looks, the less the model has to change. If the camera moved or you gave pictures since the capture, update it.')),
      refreshButton)),
    prepareRow, chainRow, changeRow, simpleRow, textureMood.row, captureRow, realismLoraRow, qwen21LoraRow, sampleRow, textureStyleRow);
  const pipelineRow = h('div', {}, controlRow, h('h2', {style: 'margin-top:10px'}, t('How the look is made')), pipelineChips, pipelineNote, textureBlock, snapbackRow, coherenceRow, beforeBlock);
  const structureTextBlock = h('div', {}, h('h2', {style: 'margin-top:10px'}, t('Prompt for the structure')), structureText,
    h('p', {class: 'note'}, t('Z-Image draws a photo on the frame’s depth map: walls, furniture and people stay exactly where the set puts them.')));
  const structureBlock = h('div', {}, strengthRow, pipelineRow, lockRow, copyPlaceSlot, structureTextBlock);
  const sourceThumb = h('img', {alt: ''});
  const sourceLabel = h('div', {class: 'ref-label'});
  const loraRow = h('div', {class: 'actions'});
  let angleStrength = 1.0;
  const qualitySelect = h('select', {}, [['qwen_image_21_7B', t('Qwen Image 2.1 (40 steps, best)')], ['qwen_image_21_turbo_7B', t('Qwen Image 2.1 Turbo (8 steps, faster)')]]
    .map(([value, label]) => h('option', {value, selected: value === state.status?.config?.anyangle_model}, label)));
  qualitySelect.addEventListener('change', async () => {
    try { state.status.config = await api.saveSettings({anyangle_model: qualitySelect.value}); } catch (error) { fail(error); }
  });
  const coverageNote = h('p', {class: 'note warning', hidden: true});
  const anyangleBlock = h('div', {},
    h('h2', {style: 'margin-top:10px'}, t('Real photo to turn')),
    h('div', {class: 'ref-row'}, sourceThumb, h('div', {class: 'ref-fields'}, sourceLabel), h('button', {class: 'plain', onclick: (event) => sourceMenu(event)}, t('Change…'))),
    fieldRow(t('Model'), qualitySelect),
    fieldRow(t('Angle strength'), slider(angleStrength, 0.5, 1.5, 0.05, (value) => { angleStrength = value; }), t('Higher follows the frame’s camera more and the photo’s framing less')),
    loraRow,
    h('p', {class: 'note'}, t('Qwen Image 2.1 with the AnyAngle LoRA redraws this real photo from the frame’s camera: what you see comes from the photo, the angle from the scan. Place references are not needed.')));
  const renderLora = () => {
    loraRow.replaceChildren();
    if (state.status?.anyangle_lora) return;
    const working = state.jobs.some((job) => job.kind === 'lora' && ['queued', 'running'].includes(job.status));
    loraRow.append(h('button', {class: 'plain', disabled: working, onclick: async () => {
      try { const job = await api.installAnyangle(state.scene.id); state.jobs.push(job); renderJobs(); pollJobs(); renderLora(); } catch (error) { fail(error); }
    }}, working ? t('Downloading the AnyAngle LoRA…') : t('Download the AnyAngle LoRA')), h('span', {class: 'note'}, t('Needed once. It goes to Qwen Image 2.1’s LoRA folder.')));
  };
  // Deepy describes the place from its photos (the scan's nearest views, or the place references): with the depth map giving the shapes,
  // the description tells the structure model what each one is.
  const describeButton = h('button', {class: 'plain', onclick: async () => {
    const pictures = [];
    try {
      const chosen = references.filter((reference) => reference.kind === 'place').slice(0, 3);
      for (const reference of chosen) pictures.push(await referenceFile(reference));
      if (!pictures.length && sourceView) pictures.push(await referenceFile({source: {type: 'scan', scan: sourceView.scan, view: sourceView.source}}));
      if (!pictures.length) { toast(t('Add photos of the place first: From the scan or From my computer, as Place.'), 'error'); return; }
      describeButton.disabled = true;
      describeButton.textContent = t('Deepy is describing the place…');
      const job = await api.describe(state.scene.id, pictures);
      state.jobs.push(job);
      renderJobs();
      pollJobs();
      const done = await waitForJob(job.id);
      if (done.status === 'done' && done.result?.text) {
        look.value = done.result.text;
        state.scene.prompt = done.result.text;
        commit();
        rebuild();
      } else if (done.status === 'error') toast(tServer(done.error), 'error');
    } catch (error) { fail(error); } finally {
      describeButton.disabled = false;
      describeButton.textContent = t('Describe it from the photos');
    }
  }}, t('Describe it from the photos'));
  const editHead = h('h2', {style: 'margin-top:10px'}, t('Prompt'));
  const editNote = h('p', {class: 'note'});
  // v81: with the minimal text the descriptions are not sent: they are hidden, and a note says so (seen, they looked used)
  const placeRow = fieldRow(t('The place'), look, t('Materials, light, weather, time of day'));
  const placeActions = h('div', {class: 'actions', style: 'margin-top:-4px'}, describeButton,
    h('span', {class: 'note'}, t('Deepy writes what is in the photos, so that the structure model knows what each shape is.')));
  const simpleNote = h('p', {class: 'note warn'}, t('Minimal text is on: the descriptions of the room and of each thing are not sent. The model is only told “make it photorealistic, keep everything, add nothing”. Untick it below to use them.'));
  const syncSimple = () => {
    const hide = isStructure() && pipeline === 'texture' && simpleText;
    placeRow.hidden = placeActions.hidden = editHead.hidden = prompt.hidden = editNote.hidden = hide;
    simpleNote.hidden = !hide;
  };
  simpleRow.querySelector('input').addEventListener('change', () => syncSimple());
  // H3-Image, given photos of the place, tends to copy their framing and moves things. After a first pass that fixed every position,
  // place photos go to it only when asked; the description of the place gives the look instead.
  let copyPlace = false;  // a room in its photos' colours turns it on below: the capture then says where, the photos what
  // A frame of a scan is the real place in colour, seen from this camera: the second pass takes its colours, without moving anything.
  const scanFrame = (frame.snapshot?.objects || []).some((item) => item.type === 'scan');
  // A room made from photos, its clay in their colours: its capture is the colour guide, as a scan's is (same camera, moves nothing).
  const colourClay = !scanFrame && (frame.snapshot?.objects || []).some((item) => item.color) && frame.snapshot?.lighting?.photo_colors !== false;
  let scanColours = scanFrame || colourClay;
  // Object by object (v44): instead of the whole photos (whose other furniture the model copies in), a close-up of each thing in view,
  // and then each thing checked and repainted alone if it went wrong. Needs a frame captured with its object-id map.
  let byObject = colourClay && Boolean(frame.ids);
  if (colourClay && !byObject) copyPlace = true;
  const scanColoursBox = h('input', {type: 'checkbox', checked: scanColours});
  scanColoursBox.addEventListener('change', () => { scanColours = scanColoursBox.checked; rebuild(); });
  const scanColoursRow = h('label', {class: 'check', title: colourClay ? t('The edit takes the colours, materials and paintings from your capture in the photos\' colours, seen from this very camera: it lines up with the structure photo, so nothing moves')
    : t('H3-Image takes the real colours, materials and paintings from the scan seen from this very camera: it lines up with the structure photo, so nothing moves')},
    scanColoursBox, colourClay ? t('Take the colours from the capture (same angle, moves nothing)') : t('Take the colours from the scan (same angle, moves nothing)'));
  const useScanColours = () => isStructure() && (scanFrame || colourClay) && scanColours && (colourClay ? 'clay' : 'scan');
  const useObjects = () => isStructure() && Boolean(frame.ids) && pipeline === 'objects';
  const useByObject = () => isStructure() && colourClay && Boolean(frame.ids) && scanColours && byObject && !useObjects();
  const placesUnused = () => isAnyangle() || (isStructure() && (!copyPlace || useByObject() || pipeline === 'texture'));
  // v309: the ways that paint from each thing's own picture take no reference pictures but the people
  const looksUnused = () => isStructure() && (pipeline === 'steps' || pipeline === 'ideogram' || (pipeline === 'objects' && restoreModel !== 'h3')) && Boolean(frame.ids);
  const editReferences = () => placesUnused() ? references.filter((reference) => reference.kind !== 'place') : references;
  const copyPlaceBox = h('input', {type: 'checkbox', checked: copyPlace});
  copyPlaceBox.addEventListener('change', () => { copyPlace = copyPlaceBox.checked; renderList(); rebuild(); });
  const copyPlaceRow = h('label', {class: 'check', title: t('H3-Image then copies materials, artworks and colours from the photos, but it can move things to match their framing')},
    copyPlaceBox, t('Copy the look of the place photos (can move things)'));
  const byObjectBox = h('input', {type: 'checkbox', checked: byObject});
  byObjectBox.addEventListener('change', () => { byObject = byObjectBox.checked; renderList(); rebuild(); });
  const byObjectRow = h('label', {class: 'check', title: t('The set knows which object each pixel shows: each thing in view gets its own close-up from the photos, and after the edit each one is checked and repainted alone with a mask if it went missing or something appeared on a bare wall')},
    byObjectBox, t('Object by object (close-ups from the photos, then check and repaint each thing)'));
  const byObjectNote = h('p', {class: 'note', hidden: true});
  copyPlaceSlot.append(scanColoursRow, byObjectRow, byObjectNote, copyPlaceRow);
  const rebuild = () => {
    if (pipeline === null) pipeline = frame.ids && !scanFrame && (frame.textured || frame.snapshot?.lighting?.photo_colors !== false) ? 'texture' : colourClay && frame.ids ? 'objects' : '';
    if (control === null) control = frame.ids && !scanFrame ? 'lines' : 'depth';
    structureText.value = structurePrompt(frame, look.value.trim());
    const fromPhoto = isStructure() || isAnyangle();
    prompt.value = isStructure() ? asModel(realisticPrompt(frame, restorePeople().length ? restoreFirst() : editReferences(), look.value.trim(), true, false, useScanColours()))
      : realisticPrompt(frame, editReferences(), look.value.trim(), fromPhoto, Boolean(isAnyangle()), useScanColours());
    if (useObjects() || (isStructure() && pipeline === 'texture')) prompt.value = look.value.trim() || 'a lived-in room, natural daylight';  // for the model: English
    modelRow.hidden = !(isRestore() || isStructure());
    scanColoursRow.hidden = !isStructure() || !(scanFrame || colourClay);
    structureBlock.hidden = !isStructure();
    restoreBlock.hidden = !isRestore();
    const people = restorePeople();
    if (isRestore()) prompt.value = restorePrompt(frame, restoreFirst(), look.value.trim(), restoreModel, people.length > 0);
    peopleHead.hidden = peopleText.hidden = !people.length;
    if (people.length) peopleText.value = peoplePrompt(frame, people, restoreModel, isRestore() || pipeline === 'texture');  // v215: its mannequins are put back first
    pipelineChips.replaceChildren(
      h('button', {class: pipeline === 'texture' ? 'on' : '', disabled: Boolean(scanFrame), onclick: () => { pipeline = 'texture'; renderList(); rebuild(); }}, t('Texture + realism')),
      h('button', {class: pipeline === 'objects' ? 'on' : '', disabled: !frame.ids, title: frame.ids ? '' : t('Capture this frame again to work object by object: frames captured before v44 do not know which object each pixel shows.'),
        onclick: () => { pipeline = 'objects'; renderList(); rebuild(); }}, t('Object by object (inpainting)')),
      h('button', {class: pipeline === 'steps' ? 'on' : '', disabled: !frame.ids, onclick: () => { pipeline = 'steps'; renderList(); rebuild(); }}, t('Step by step (you choose each thing)')),
      h('button', {class: pipeline === 'ideogram' ? 'on' : '', disabled: !frame.ids, onclick: () => { pipeline = 'ideogram'; renderList(); rebuild(); }}, t('Ideogram 4.6 (references)')),
      h('button', {class: !pipeline ? 'on' : '', onclick: () => { pipeline = ''; renderList(); rebuild(); }}, t('All in one pass')));
    controlChips.replaceChildren(
      h('button', {class: control === 'lines' ? 'on' : '', disabled: Boolean(scanFrame), onclick: () => { control = 'lines'; rebuild(); }}, t('A sketch (lines)')),
      h('button', {class: control !== 'lines' ? 'on' : '', onclick: () => { control = 'depth'; rebuild(); }}, t('The depth map')));
    controlNote.textContent = control === 'lines'
      ? t('A line drawing of the capture: the exact outline of every object (frames, window, doors, furniture, walls) and the edges of the clay. It shows what is flat on a wall, which the depth map cannot.')
      : t('How far each point is: good for volumes and walls, blind to what is flat on a wall (paintings, windows, doors).');
    snapbackRow.hidden = !(pipeline === 'ideogram' && frame.ids);
    const texture = pipeline === 'texture';
    textureBlock.hidden = !texture;
    realismLoraRow.hidden = restoreModel !== 'qwen_image_edit_plus2_20B';
    qwen21LoraRow.hidden = !restoreModel.startsWith('qwen_image_21');
    controlRow.hidden = strengthRow.hidden = structureTextBlock.hidden = texture;
    if (texture) showTextured();
    pipelineNote.textContent = texture
      ? t('The capture with its textures is made a photo in one light pass that starts from it: with little change the model has no room to move, add or take away anything, only to give materials, light and shadows. From any camera. One generation. Then the review fixes what is left.')
      : pipeline === 'ideogram' && frame.ids
      ? t('One edit by Ideogram 4.6: the structure photo is image 1 (every thing in its place) and each thing\'s picture alone (or its close-up) is image 2, 3…; the plugin writes Ideogram\'s own edit instruction, naming each thing, where it is and which image it comes from. Then the review fixes what is left. Needs Ideogram 4.6 in WanGP (non-commercial licence).')
      : pipeline === 'steps' && frame.ids
      ? t('Only the structure photo is made (every thing in its place). Then the review opens: tick one thing, repaint it, see it, and go on; if one comes out wrong, go back a version. Nothing is painted that you have not chosen.')
      : useObjects()
      ? (restoreModel === 'h3' ? t('Object by object needs Qwen Image 2.1: choose it above.')
        : t('On the structure photo, inside the masks the set gives: first the walls and floor in the capture\'s colours, then each thing alone from its picture alone (or its close-up), the largest first; nothing outside a mask can change. Then one light pass makes it one coherent photo. One generation per thing.'))
      : t('Everything in one pass with all the references: faster, but the model can duplicate or move things.');
    coherenceRow.hidden = !useObjects();
    beforeBlock.hidden = !useObjects();
    lockRow.hidden = useObjects() || pipeline === 'steps' || pipeline === 'ideogram' || texture;
    copyPlaceRow.hidden = !isStructure() || !references.some((reference) => reference.kind === 'place') || useByObject() || useObjects() || texture;
    byObjectRow.hidden = !isStructure() || !colourClay || !scanColours || !frame.ids || useObjects() || texture;
    scanColoursRow.hidden = scanColoursRow.hidden || texture;
    byObjectNote.hidden = useObjects() || !isStructure() || !colourClay || !scanColours || (Boolean(frame.ids) && !(useByObject() && restoreModel === 'h3'));
    byObjectNote.textContent = !frame.ids ? t('Capture this frame again to work object by object: frames captured before v44 do not know which object each pixel shows.')
      : t('With H3-Image the close-ups are used, but the check and the repainting of each thing need Qwen Image 2.1.');
    anyangleBlock.hidden = !isAnyangle();
    if (isAnyangle()) {
      sourceThumb.src = api.scanViewUrl(state.scene.id, sourceView.scan.id, sourceView.source);
      sourceLabel.textContent = t('{view}, {angle}° from this camera', {view: sourceView.source, angle: sourceView.angle});
      renderLora();
    }
    const edit = !fromPhoto || editReferences().length > 0 || useScanColours() || isRestore();
    editHead.hidden = prompt.hidden = !edit;
    editHead.textContent = useObjects() || (isStructure() && pipeline === 'texture') ? t('The room, in a few words (for the walls and the last pass)') : fromPhoto ? t('Prompt for the references') : t('Prompt');
    editNote.textContent = isRestore() ? t('You can change the prompt freely; Rebuild writes it again.') : !fromPhoto ? t('Made with H3-Image at about 16 megapixels. You can change the prompt freely; Rebuild writes it again from the set.')
      : edit ? t('Then the model gives that photo the look of your references, without moving anything.')
      : isAnyangle() ? t('Without people or other references, the turned photo is the result.') : t('Without reference pictures, the structure photo is the result.');
    modeChips.replaceChildren(...[
      scannedFrame || clayRoom ? h('button', {class: isRestore() ? 'on' : '', title: t('Restore your capture with the real photos of the place: nothing moves, little is invented'), onclick: () => { method = 'restore'; methodChosen = true; renderList(); rebuild(); }}, t('Restore the capture')) : null,
      h('button', {class: isStructure() ? 'on' : '', disabled: !frame.depth, title: frame.depth ? '' : t('This frame has no depth map: capture it again.'), onclick: () => { method = 'structure'; methodChosen = true; renderList(); rebuild(); }}, t('Keep positions')),
      views.length ? h('button', {class: isAnyangle() ? 'on' : '', title: t('Turn the nearest real photo of the scan to this camera'), onclick: () => { method = 'anyangle'; methodChosen = true; renderList(); rebuild(); }}, t('From the real photos')) : null,
      h('button', {class: method === 'free' ? 'on' : '', onclick: () => { method = 'free'; methodChosen = true; renderList(); rebuild(); }}, t('Freer'))].filter(Boolean));
    if (typeof syncSimple === 'function') syncSimple();
    checkLimit();
  };
  const sourceMenu = (event) => popover(event.currentTarget, views.slice(0, 10).map((view) => [t('{view}, {angle}° from this camera', {view: view.source, angle: view.angle}), () => { sourceView = view; rebuild(); }]));
  look.addEventListener('change', rebuild);

  const addView = (view) => add({kind: 'place', source: {type: 'scan', scan: view.scan, view: view.source}, thumb: api.scanViewUrl(state.scene.id, view.scan.id, view.source)});
  // v309: which part of the look a picture gives, on what its material goes, and what must not be taken from it
  const things = [...new Set((frame.snapshot?.objects || []).filter((item) => !['figure', 'scan', 'camera', 'light'].includes(item.type)).map((item) => String(item.name || '').trim()).filter(Boolean))].slice(0, 80);
  const thingNames = h('datalist', {id: uid('things')}, things.map((name) => h('option', {value: name})));
  const roleFields = (reference) => {
    if (reference.kind === 'person') return [];
    const fields = [];
    if (reference.kind === 'aspects') {
      fields.push(h('div', {class: 'chips ref-wide', role: 'group', 'aria-label': t('What to take from it')}, LOOK_ASPECTS.map((aspect) => {
        const on = reference.aspects.includes(aspect);
        return h('button', {type: 'button', class: on ? 'on' : '', 'aria-pressed': String(on), onclick: () => {
          if (on && reference.aspects.length === 1) return;  // at least one
          reference.aspects = on ? reference.aspects.filter((other) => other !== aspect) : [...reference.aspects, aspect];
          renderList();
          rebuild();
        }}, t(`aspect:${aspect}`));
      })));
      if (reference.aspects.includes('material')) {
        const target = h('input', {type: 'text', list: thingNames.id, placeholder: t('the sofa, the floor… (empty: where it matches)'), value: reference.on});
        target.addEventListener('change', () => { reference.on = target.value.trim(); renderList(); rebuild(); });
        fields.push(h('label', {class: 'ref-wide ref-line'}, h('span', {}, t('The material goes on')), target));
      }
    }
    const avoid = h('input', {type: 'text', placeholder: t('the furniture, the sign… (optional)'), value: reference.avoid});
    avoid.addEventListener('change', () => { reference.avoid = avoid.value.trim(); rebuild(); });
    fields.push(h('label', {class: 'ref-wide ref-line'}, h('span', {}, t('Do not take')), avoid));
    return fields;
  };
  // how many pictures the model takes besides the capture (Texture + realism; the server keeps the first ones)
  const limitNote = h('p', {class: 'note warning', hidden: true});
  const checkLimit = () => {
    const most = restoreModel === 'qwen_image_edit_plus2_20B' ? 2 : restoreModel === 'minimax_p_h3_image' ? 7 : restoreModel === 'h3' ? 15 : 9;
    const looks = restoreFirst().length + (textureStyle || samplePhoto ? 1 : 0);
    limitNote.hidden = !(isStructure() && pipeline === 'texture' && looks > most);
    limitNote.textContent = t('This model takes {count} reference pictures at most: the last ones will be left out.', {count: most});
  };
  const renderList = () => {
    list.replaceChildren(...references.map((reference, index) => {
      const kind = h('select', {'aria-label': t('What it shows')}, REFERENCE_KINDS.map((value) => h('option', {value, selected: value === reference.kind}, t(`ref:${value}`))));
      kind.addEventListener('change', () => { reference.kind = kind.value; renderList(); rebuild(); });
      let detail = null;
      if (reference.kind === 'person' && figures.length) {
        detail = h('select', {'aria-label': t('Which figure')}, h('option', {value: ''}, t('Not placed in the set')),
          figures.map((figure) => {
            const data = (frame.snapshot?.objects || []).find((item) => item.id === figure.id) || {};
            const what = [BODY_LABELS[figure.body || data.body], POSE_LABELS[data.pose]].filter(Boolean).join(', ').toLowerCase();
            return h('option', {value: figure.id, selected: figure.id === reference.figure}, `${t('{name} {where}', {name: figure.name, where: t(where(figure.x))})}${what ? ` (${what})` : ''}`);
          }));
        detail.addEventListener('change', () => {
          for (const other of references) if (other !== reference && other.kind === 'person' && other.figure === detail.value) other.figure = '';
          reference.figure = detail.value;
          renderList();
          rebuild();
        });
      } else if (reference.kind === 'person' || reference.kind === 'object') {
        detail = h('input', {type: 'text', placeholder: reference.kind === 'person' ? t('Who: name, age, clothes') : t('What: the red motorbike'), value: reference.note});
        detail.addEventListener('change', () => { reference.note = detail.value.trim(); rebuild(); });
      }
      const label = reference.source.type === 'cast' ? reference.source.member.name : reference.source.type === 'scan' ? t('Scan: {view}', {view: reference.source.view})
        : reference.source.type === 'plate' ? t('Photo of the room: {name}', {name: reference.source.path.split('/').pop()}) : reference.source.file.name;
      const unused = (placesUnused() && reference.kind === 'place') || (looksUnused() && reference.kind !== 'person');  // the first pass already placed everything
      // In a restore with people, the people go to the second pass: they are numbered from 2 there.
      const position = restorePeople().length ? (restorePeople().includes(reference) ? restorePeople().indexOf(reference) : restoreFirst().indexOf(reference)) : editReferences().indexOf(reference);
      return h('div', {class: `ref-row${unused ? ' unused' : ''}`},
        h('img', {src: reference.thumb, alt: label, loading: 'lazy'}),
        h('div', {class: 'ref-fields'}, h('div', {class: 'ref-label', title: label}, unused ? t('{name} (not used with this method)', {name: label}) : (isStructure() && pipeline === 'texture') ? label : `${position + 2}. ${label}`), kind, detail, ...roleFields(reference)),
        h('button', {class: 'ref-remove', title: t('Remove'), 'aria-label': t('Remove {name}', {name: label}), onclick: () => { references.splice(index, 1); renderList(); rebuild(); }}, '×'));
    }));
    if (!references.length) list.append(h('p', {class: 'note'}, t('No reference pictures yet: the prompt alone describes people and place.')));
    const unplaced = references.some((reference) => reference.kind === 'person' && !figures.some((figure) => figure.id === reference.figure));
    tip.textContent = unplaced ? t('A person who is not a figure in the set can appear anywhere. Add a figure where they stand and capture the frame again to place them.') : '';
    const shared = sharedAspects(references);  // v309
    if (shared.length) tip.textContent = [tip.textContent, t('Two pictures give the same thing ({what}): the model will mix them.', {what: shared.map((aspect) => t(`aspect:${aspect}`).toLowerCase()).join(', ')})].filter(Boolean).join(' ');
  };

  const castMenu = (event) => {
    if (!cast.length) { toast(t('The linked production has no cast pictures yet.'), 'error'); return; }
    popover(event.currentTarget, cast.map((member) => [member.name, () => {
      const figure = member.place ? null : figures.find((entry) => entry.cast === member.id && !references.some((other) => other.figure === entry.id));
      if (add({kind: member.place ? 'place' : 'person', figure: figure?.id || '', source: {type: 'cast', member}, thumb: showrunner.fileUrl(state.scene.link.production, member.master)})) { renderList(); rebuild(); }
    }]));
  };
  const fileMenu = () => {
    const input = h('input', {type: 'file', accept: 'image/*', multiple: true});
    input.addEventListener('change', () => {
      for (const file of input.files) {
        if (!add({kind: figures.length ? 'person' : 'place', source: {type: 'file', file}, thumb: URL.createObjectURL(file)})) break;
      }
      renderList();
      rebuild();
    });
    input.click();
  };
  const scanMenu = (event) => {
    const taken = new Set(references.filter((reference) => reference.source.type === 'scan').map((reference) => `${reference.source.scan.id}/${reference.source.view}`));
    const free = views.filter((view) => !taken.has(`${view.scan.id}/${view.source}`)).slice(0, 8);
    if (!free.length) { toast(t('Every scan photo near this camera is already a reference.')); return; }
    popover(event.currentTarget, free.map((view) => [t('{view}, {angle}° from this camera', {view: view.source, angle: view.angle}), () => { if (addView(view)) { renderList(); rebuild(); } }]));
  };

  renderList();
  rebuild();
  syncSimple();
  // v235: people with a photo are drawn from it in their figure's pose by the PoseStudio LoRA (Qwen Image 2.1), when it is there
  const withPhotos = (frame.snapshot?.objects || []).filter((item) => item.type === 'figure' && item.photo);
  const poseRow = h('div', {class: 'field-stack'});
  const renderPoseRow = () => {
    poseRow.replaceChildren();
    if (!withPhotos.length) return;
    poseRow.append(h('p', {class: 'note'}, t('{count} people with a photo: at the end, each one is drawn again from the photo (face, hair, clothes) in the exact pose of the figure, and blended into the picture.', {count: withPhotos.length})));
    // v240: which way: AnyAngle turns the photo to the figure's angle (the photo's pose stays), PoseStudio takes the figure's pose
    const method = h('select', {onchange: async () => { try { state.status.config = await api.saveSettings({people_method: method.value}); } catch (error) { fail(error); } }},
      [['auto', t('The best one I have')], ['anyangle', t('AnyAngle LoRA: the photo seen from the figure\u2019s angle (keeps the photo\u2019s pose)')],
        ['posestudio', t('PoseStudio LoRA: the person in the figure\u2019s pose')], ['h3', t('P-H3-Image')]]
        .map(([value, label]) => h('option', {value, selected: value === (state.status?.config?.people_method || 'auto')}, label)));
    poseRow.append(fieldRow(t('People drawn with'), method));
    // v291: both LoRAs shown, each installed or with its button (with AnyAngle here, PoseStudio's button was never shown)
    const busy = state.jobs.some((job) => job.kind === 'lora' && ['queued', 'running'].includes(job.status));
    if (state.status?.anyangle_lora) poseRow.append(h('p', {class: 'note'}, t('AnyAngle LoRA: installed (it keeps the photo\'s pose: for people standing).')));
    else {
      poseRow.append(h('p', {class: 'note'}, t('Best with the AnyAngle LoRA (Qwen Image 2.1, the same as AnyAngle Studio).')),
        h('button', {class: 'plain', disabled: busy, onclick: async () => {
          try { const job = await api.installAnyangle(state.scene.id); state.jobs.push(job); renderJobs(); pollJobs(); renderPoseRow(); } catch (error) { fail(error); }
        }}, busy ? t('Downloading…') : t('Download the AnyAngle LoRA')));
    }
    if (state.status?.pose_lora) {
      poseRow.append(h('p', {class: 'note'}, t('PoseStudio LoRA: installed (it takes the figure\'s pose: sitting, lying…).')));
      return;
    }
    const working = busy;
    poseRow.append(h('p', {class: 'note'}, t('It uses P-H3-Image, as AnyAngle Studio did. Optional: the PoseStudio LoRA (Qwen Image 2.1, about 160 MB), trained on the same body as «Realistic body», follows the pose more closely.')),
      h('button', {class: 'plain', disabled: working, onclick: async () => {
        try { const job = await api.installPoseLora(state.scene.id); state.jobs.push(job); renderJobs(); pollJobs(); renderPoseRow(); } catch (error) { fail(error); }
      }}, working ? t('Downloading the PoseStudio LoRA…') : t('Download the PoseStudio LoRA')));
  };
  renderPoseRow();
  openDialog(h('h3', {}, t('Realistic: {label}', {label: frame.label})),
    poseRow,
    h('div', {class: 'preview-pair'}, h('img', {src: api.fileUrl(state.scene.id, frame.clay), alt: t('Clay frame')}), frame.depth ? h('img', {src: api.fileUrl(state.scene.id, frame.depth), alt: t('Depth map')}) : null),
    coverageNote,
    fieldRow(t('Method'), modeChips),
    placeRow, placeActions, simpleNote,
    h('div', {class: 'ref-head'}, h('h2', {}, t('Reference pictures')),
      h('div', {class: 'actions', style: 'margin:0'},
        state.sr.available && state.scene.link?.production ? h('button', {class: 'plain', onclick: castMenu}, t('From the cast…')) : null,
        scanButton,
        h('button', {class: 'plain', onclick: fileMenu}, t('From my computer…')))),
    h('p', {class: 'note'}, t('People, the real place, an object, a whole look, or only a part of it: the light, the colours, the material or the atmosphere. Your capture always says where everything is.')),
    list, thingNames, limitNote, tip,
    structureBlock, restoreBlock, anyangleBlock, modelRow, editHead, prompt, editNote, peopleHead, peopleText,
    tourAll ? h('label', {class: 'check'}, tourAll, ' ', t('The same for every room of the tour ({count} frames)', {count: tourFrames().length})) : null,
    h('div', {class: 'buttons'}, h('button', {class: 'plain', onclick: rebuild}, t('Rebuild')), h('button', {class: 'plain', onclick: closeDialog}, t('Cancel')),
      h('button', {class: 'primary', onclick: async (event) => {
        const button = event.currentTarget;
        button.disabled = true;
        try {
          if (isAnyangle() && !state.status?.anyangle_lora) { toast(t('Download the AnyAngle LoRA first.'), 'error'); button.disabled = false; return; }
          const files = [];
          const ordered = restorePeople().length ? [...restoreFirst(), ...restorePeople()] : editReferences();
          for (const reference of ordered) files.push(await referenceFile(reference));
          const photo = isAnyangle() ? await referenceFile({source: {type: 'scan', scan: sourceView.scan, view: sourceView.source}}) : null;
          const texturing = isStructure() && pipeline === 'texture';
          const args = [prompt.value, files, isStructure() ? {looks: texturing ? textureLooks(restoreFirst()) : [], prompt: structureText.value, strength, scan_colours: useScanColours(), model: restoreModel, by_object: useByObject(), lock: lockFraming, pipeline: useObjects() ? 'objects' : (pipeline === 'steps' || pipeline === 'ideogram' || pipeline === 'texture') && frame.ids ? pipeline : '', coherence, snapback, control, change, simple: simpleText, mood: pipeline === 'texture' ? textureMood.value() : '', style: textureStyle, chain, use_prepared: usePrepared, prepare, finish_change: finishChange, sample_photo: pipeline === 'texture' ? samplePhoto : '', sample_strength: sampleStrength, description: pipeline === 'texture' ? captureText.value.trim() : '',
        zones: useObjects() ? before.zones : [], absent: useObjects() || pipeline === 'texture' ? before.absent.split('\n').map((line) => line.trim()).filter(Boolean) : []} : null, photo, angleStrength, isRestore() ? restoreModel : '',
            restorePeople().length ? {prompt: peopleText.value, from: restoreFirst().length} : null, isRestore() && scannedFrame && useDifix && Boolean(state.status?.difix),
            isRestore() && restoreModel.startsWith('qwen') ? fidelity : 0, rolePhrases(ordered)];
          const job = await api.realistic(state.scene.id, frame.id, ...args);
          // v251: the same for every other frame of the house tour (each room), queued one after the other
          if (tourAll?.checked) {
            for (const other of tourFrames().filter((entry) => entry.id !== frame.id)) state.jobs.push(await api.realistic(state.scene.id, other.id, ...args));
          }
          if (look.value.trim() && look.value.trim() !== state.scene.prompt) { state.scene.prompt = look.value.trim(); commit(); }
          if (isStructure() && pipeline === 'steps' && frame.ids) reviewAfter.add(job.id);
          closeDialog();
          state.jobs.push(job);
          renderJobs();
          renderFrames();
          pollJobs();
        } catch (error) { fail(error); button.disabled = false; }
      }}, t('Make realistic'))));

  // How much of the frame the scan really shows: empty pixels of the depth map. A camera against a wall or outside the scanned area
  // leaves part of the guide empty, and the models then fall back to a framing of their own.
  if (frame.depth && (frame.snapshot?.objects || []).some((item) => item.type === 'scan')) {
    emptyShare(api.fileUrl(state.scene.id, frame.depth)).then((share) => {
      if (share < 0.12) return;
      coverageNote.hidden = false;
      coverageNote.textContent = t('{percent}% of this frame shows nothing of the scan. The model has nothing to hold on to there and may change the framing: move the camera so that the scanned area fills the frame, then capture again.', {percent: Math.round(share * 100)});
    }).catch(() => {});
  }
  // A frame of a scanned place: the two original photos taken nearest to this camera become references of the place.
  views = await scanViews(frame);
  if (views.length && $('#dialog').open) {
    scanButton.hidden = false;
    sourceView = views[0];  // AnyAngle stays a choice: it keeps the look of the photo but not large changes of angle
    let added = 0;
    for (const view of views) {
      if (added === (isRestore() ? 3 : 2)) break;
      if (addView(view)) added++;
    }
    renderList();
    rebuild();
  } else if ((frame.snapshot?.objects || []).some((item) => item.type === 'scan' && !(item.sources || []).length && !item.video)) {
    tip.textContent = t('This scan was made before its photos were kept: add the photos of the place with From my computer, or scan it again.');
  }
}

// Jobs ----------------------------------------------------------------------------------------------------------------------------------------

function renderJobs() {
  refreshPlanModels();
  const host = $('#jobs');
  host.replaceChildren();
  for (const job of state.jobs.filter((entry) => ['queued', 'running'].includes(entry.status) || (entry.status === 'error' && Date.now() / 1000 - entry.finished < 60))) {
    host.append(h('div', {class: `job${job.status === 'error' ? ' error' : ''}`, title: job.error || job.text},
      h('strong', {}, tServer(job.label)), job.status === 'error' ? h('span', {class: 'text'}, tServer(job.error)) : h('progress', {max: 1, value: job.progress || 0}),
      job.status !== 'error' ? h('span', {class: 'text'}, tServer(job.text)) : null,
      ['queued', 'running'].includes(job.status) ? h('button', {title: t('Stop'), 'aria-label': t('Stop {label}', {label: tServer(job.label)}), onclick: () => api.cancelJob(job.id).catch(fail)}, '×') : null));
  }
}

function pollJobs() {
  if (pollTimer) return;
  const tick = async () => {
    pollTimer = null;
    if (!state.scene) return;
    try {
      const sceneId = state.scene.id;
      const {jobs} = await api.jobs(sceneId);
      if (state.scene?.id !== sceneId) return;
      const before = new Map(state.jobs.map((job) => [job.id, job.status]));
      state.jobs = jobs;
      for (const job of jobs) {
        const was = before.get(job.id);
        if (was && ['queued', 'running'].includes(was) && !['queued', 'running'].includes(job.status)) await finished(job);
      }
      const building = jobs.find((job) => job.kind === 'build' && ['queued', 'running'].includes(job.status));
      showBusy(building);
      renderJobs();
      if (jobs.some((job) => ['queued', 'running'].includes(job.status))) pollTimer = setTimeout(tick, 1200);
    } catch (error) {
      pollTimer = setTimeout(tick, 4000);
    }
  };
  pollTimer = setTimeout(tick, 600);
}

// v58, step by step: the realistic job that only makes the structure photo, and every repaint from the review, open the review again
// on the new version when they finish, so the user paints the things one at a time and sees each one
const reviewAfter = new Set();

async function finished(job) {
  if (job.kind === 'weights') {  // v143: a plan-reading model downloaded (or not)
    try { state.status = await api.status(); } catch { /* the rows keep what they showed */ }
    const info = Object.values(state.status?.plan_models || {}).find((entry) => entry.label === job.label);
    if (job.status === 'done') toast(t('{label} is downloaded: the plan reading will use it.', {label: job.label}));
    else if (job.status === 'error') toast(t('{label} could not be downloaded: {error}. You can download it by hand from {page} and put it in the plugin\'s folder.',
      {label: job.label, error: job.error.replace(/\. You can download it by hand.*$/s, ''), page: info?.page || ''}), 'error');
    else if (job.status === 'cancelled') toast(t('{label} stopped.', {label: job.label}));
    refreshPlanModels();
    return;
  }
  if (job.status === 'error') { toast(`${tServer(job.label)}: ${tServer(job.error)}`, 'error'); }
  if (job.status === 'cancelled') { toast(t('{label} stopped.', {label: tServer(job.label)})); }
  const {scene, frames} = await api.scene(state.scene.id);
  state.frames = frames;
  if (polishAfter.has(job.id)) {  // v70: the try next to its starting picture
    const {base, change, model, style, styleUse, snapback, simple} = polishAfter.get(job.id);
    polishAfter.delete(job.id);
    const frame = frames.find((entry) => entry.id === job.result?.frame);
    if (job.status === 'done' && frame) { renderFrames(); polishDialog(frame, base, (frame.realistic || []).length - 1, {change, model, style, styleUse, snapback, simple}); return; }
  }
  if (reviewAfter.has(job.id)) {
    reviewAfter.delete(job.id);
    const frame = frames.find((entry) => entry.id === job.result?.frame);
    if (job.status === 'done' && frame) { renderFrames(); reviewDialog(frame, (frame.realistic || []).length - 1); return; }
  }
  if (job.kind === 'build' && job.status === 'done' && job.result?.look) { roomReviewDialog(job); return; }
  if (job.kind === 'furnish' && job.status === 'done' && job.result?.furnish_many) { furnishChain(job.result.results); return; }
  if (job.kind === 'furnish' && job.status === 'done' && job.result?.furnish) { furnishReviewDialog(job.result); return; }
  if (job.kind === 'words' && job.status === 'done' && job.result?.words_edit) { wordsReviewDialog(job.result); return; }
  if (job.kind === 'words' && job.status === 'done' && job.result?.photo_check) { photoCheckReviewDialog(job.result); return; }
  if (job.kind === 'facade' && job.status === 'done' && job.result?.facade_photo) { facadePhotoDialog(job.result); return; }  // v267
  if (job.kind === 'facade' && job.status === 'done' && job.result?.facade) { facadeReviewDialog(job.result); return; }
  if (job.kind === 'furniture' && job.status === 'done' && job.result?.furniture) { furniturePlanDialog(job.result); return; }  // v195
  if (job.kind === 'build' && job.status === 'done' && job.result?.house_look) {
    state.pendingFacade = state.dressFacade && job.result.references?.length ? job.result.references[0] : null;  // v174
    state.dressFacade = false;
    houseReviewDialog(job.result.floors, {...(state.houseParams || {}), phase: job.result.phase || 'all'});
    return;
  }
  if (job.kind === 'build' && job.status === 'done' && job.result?.words_done) {  // v163: changed with words: stay where the user is looking
    state.scene = scene;
    stage.load(scene);
    state.history.push(snapshot());
    state.future = [];
    renderAll();
    toast(t('Changed: {rooms}', {rooms: (job.result.rooms || []).join(', ')}));
    return;
  }
  if (job.kind === 'build' && job.status === 'done') {
    setTimeout(() => castToFigures(), 0);  // v313
    state.scene = scene;
    stage.load(scene);
    stage.frameAll();
    state.history.push(snapshot());
    state.future = [];
    renderAll();
    if (job.result?.room && resizingJobs.has(job.id)) {  // a room made again at another size: stay where the user is looking
      resizingJobs.delete(job.id);
      toast(t('{room} has its new size.', {room: job.result.room}));
      if (job.result.resized?.length) toast(t('Sizes Deepy got wrong were brought to sizes that piece can have: {list}', {list: job.result.resized.join('; ')}));
    } else if (job.result?.room) {  // a room from photos: show it alone, then look through its photo to trace
      state.soloRoom = '';
      soloRoom(job.result.room);
      toast(t('{room} is built from the photos. Look through «{camera}» and move each piece onto the photo.', {room: job.result.room, camera: findCamera(job.result.camera)?.name || ''}));
      if (job.result.warnings?.length) toast(t('These pieces overlap, so Deepy probably misread a size or a wall: {list}', {list: job.result.warnings.join(', ')}), 'error');
      if (job.result.resized?.length) toast(t('Sizes Deepy got wrong were brought to sizes that piece can have: {list}', {list: job.result.resized.join('; ')}));
    } else toast(t('The set is laid out. Fix sizes and poses by hand, then capture frames.'));
    if (job.result?.layers?.length) {  // v205: what was built, on Photoshop files over the plans, to put right
      toast(t('The walls and the furniture are on Photoshop files too, over each plan. If something came out wrong, download them in «Walls drawn on the plan» and «Furniture from the plan», put them right and bring them back.'));
    }
    if (job.result?.house && state.pendingFacade) {  // v174: the designed house dressed in the materials of its photo
      const picture = state.pendingFacade;
      state.pendingFacade = null;
      try {
        const facade = await api.facadeRead(state.scene.id, {picture, use_deepy: true, language: LANGUAGE});
        state.jobs.push(facade);
        pollJobs();
        toast(t('Now Deepy reads the façade\'s materials from the photo.'));
      } catch (error) { fail(error); }
    }
    if (job.result?.house && state.pendingCheck?.length) {  // v167: the real photos given with the plans: now the house is built, check it
      const photos = state.pendingCheck;
      state.pendingCheck = null;
      try { await startPhotoCheck(photos); toast(t('Now Deepy checks the house against your photos.')); } catch (error) { fail(error); }
    }
    return;
  }
  if (job.kind === 'scan' && job.status === 'done') {
    // The server stood the scan on the floor, hid the clay floor and may have moved the set's camera: take its version of the set.
    await save();
    const fresh = await api.scene(state.scene.id);
    adoptServerScene(fresh.scene);
    state.frames = fresh.frames;
    const camera = state.scene.cameras.find((entry) => (entry.notes || '').startsWith('Where '));
    if (camera) setView(camera.id);
    else stage.frameAll();
    toast(scanMessage(job.result || {}));
    renderAll();
    return;
  }
  if (job.kind === 'model' && job.status === 'done') {
    // Keep the user's unsaved edits: take only what the job made from the server's version.
    for (const remote of scene.objects) {
      const local = findObject(remote.id);
      if (local && job.kind === 'model' && remote.src && local.src !== remote.src) {
        Object.assign(local, {src: remote.src, image: remote.image, type: remote.type, fit: remote.fit, prompt: remote.prompt});
        stage.updateObject(local);
      }
      if (!local && job.kind === 'scan' && remote.id === job.result?.object) { state.scene.objects.push(remote); stage.addObject(remote); }
    }
    state.scene.revision = scene.revision;
    state.dirty = true;
    commit();
  }
  if (job.kind === 'character' && job.status === 'done') {  // v216: the figure's character, made from its photos
    const remote = scene.objects.find((entry) => entry.id === job.result?.object);
    const local = remote && findObject(remote.id);
    if (local) {
      Object.assign(local, {model: remote.model, model_turn: remote.model_turn, photo: remote.photo, model_photo: remote.model_photo,
        model_pose: remote.model_pose, pose: remote.pose, joints: remote.joints});
      stage.updateObject(local);
      state.scene.revision = scene.revision;
      state.dirty = true;
      commit();
      renderInspector();
    }
    toast(t('The character is on its figure: it takes every pose. If it looks the wrong way, «Turn the character round».'));
  }
  if (job.kind === 'furniture_photo' && job.status === 'done') {  // v225: new objects and the photo's camera: take the server's set
    await save();
    const fresh = await api.scene(state.scene.id);
    adoptServerScene(fresh.scene);
    state.frames = fresh.frames;
    if (job.result?.camera) setView(job.result.camera);
    toast(t('{count} pieces from the photo are in the set.', {count: (job.result?.objects || []).length}) + (job.result?.level === 'camera' ? ' ' + t('The floor could not be found from them: the camera was taken as level.') : ''));
    renderAll();
    return;
  }
  if (job.kind === 'film' && job.status === 'done') { toast(t('The realistic shot is ready: open «Moving shot».')); return; }  // v312
  if (job.kind === 'sheet' && job.status === 'done') {  // v322
    const local = findObject(job.result?.object);
    if (local) changeObject(local, job.result.change);
    refreshCharacters?.();
    toast(job.result?.style ? t('The character is drawn: look at it before drawing the frame.') : t('Here is the invented person: if you like them, press «Draw the character».'));
    return;
  }
  if (job.kind === 'acting' && job.status === 'done') {  // v320
    const local = findObject(job.result?.object);
    if (local && local.face_moves === job.result.of?.face_moves) {
      changeObject(local, {face_acting: job.result.acting});
      if (!acting.on) { acting.on = true; }
      renderInspector();
      if (findSelection() === local && acting.node) [...acting.buttons.children].find((button) => button.textContent === t('▶ Video / still'))?.click();
    }
    toast(job.result?.own ? t('The photo acts your video.') : t('The photo acts it more or less: this face was read before this version. Read the video again and it will follow you much better.'));
    return;
  }
  if (job.kind === 'moves' && job.status === 'done') {  // v314
    const remote = scene.objects.find((entry) => entry.id === job.result?.object), local = remote && findObject(remote.id);
    if (local) {
      Object.assign(local, remote, {position: local.position, rotation: local.rotation});
      stage.updateObject(local);
      state.scene.revision = scene.revision;
      state.dirty = true;
      commit();
      renderInspector();
    }
    toast(t('The movement is ready ({seconds} s). Capture a frame and open «Moving shot» to see it.', {seconds: (job.result?.length || 0).toFixed(1)}));
    if (job.result && job.result.found < job.result.looked * 0.7) toast(t('In some moments the person was not seen well: the movement there is a guess.'), 'error');
    return;
  }
  if (job.kind === 'motion' && job.status === 'done') {  // v227: the figure's motion from a video
    const remote = scene.objects.find((entry) => entry.id === job.result?.object);
    const local = remote && findObject(remote.id);
    if (local) {
      Object.assign(local, {animation: remote.animation, animation_length: remote.animation_length, moment: remote.moment});
      stage.updateObject(local);
      state.scene.revision = scene.revision;
      state.dirty = true;
      commit();
      renderInspector();
    }
    toast(t('The figure moves like the video: choose the moment in its panel.'));
  }
  if ((job.kind === 'pose' || job.kind === 'people') && job.status === 'done') {  // v224: poses from a photo
    for (const remote of scene.objects) {
      const local = findObject(remote.id);
      if (local && job.kind === 'pose' && remote.id === job.result?.object) {
        Object.assign(local, {pose: remote.pose, joints: remote.joints, pose_photo: remote.pose_photo, model_pose: remote.model_pose,
          human: remote.human, plain: remote.plain, skin: remote.skin, height: remote.height, outfit: remote.outfit, photo: remote.photo});
        stage.updateObject(local);
      }
      if (!local && job.kind === 'people' && (job.result?.objects || []).includes(remote.id)) { state.scene.objects.push(remote); stage.addObject(remote); }
    }
    state.scene.revision = scene.revision;
    state.dirty = true;
    commit();
    renderInspector();
    toast(job.kind === 'pose' ? t('The figure has the pose of the photo.') : t('{count} people from the photo are in the set.', {count: (job.result?.objects || []).length}));
  }
  if (job.kind === 'realistic' && job.status === 'done') toast(job.result?.drawn ? t('The drawing is ready.') : t('The realistic picture is ready.'));
  if (job.kind === 'lora' && job.status === 'done') {
    state.status = await api.status();
    toast(t('The AnyAngle LoRA is ready.'));
  }
  if (job.kind === 'weights' && job.label === 'DeepBump' && job.status === 'done') {
    state.status = await api.status();
    stage.setReliefSource(reliefSource());
    toast(t('DeepBump is ready: choose it in Models → Relief of the textures.'));
  }
  if (job.kind === 'difix' && job.status === 'done') {
    state.status = await api.status();
    toast(t('Difix is ready: open Realistic again to use it.'));
  }
  renderAll();
}

// Sets ----------------------------------------------------------------------------------------------------------------------------------------

async function showSets() {
  try { state.scenes = (await api.scenes()).scenes; } catch (error) { fail(error); }
  const title = h('input', {type: 'text', placeholder: t('Rooftop chase')});
  const cards = state.scenes.map((scene) => h('button', {class: 'set-card', type: 'button', onclick: () => { closeDialog(); openScene(scene.id); }},
    h('div', {class: 'poster', style: scene.poster ? `background-image:url('${api.fileUrl(scene.id, scene.poster)}')` : ''}),
    h('div', {class: 'info'}, h('strong', {}, scene.title), h('span', {}, t('{objects} objects, {frames} frames', {objects: scene.objects, frames: scene.frames})))));
  openDialog(h('h3', {}, t('Your sets')),
    cards.length ? h('div', {class: 'set-list'}, cards) : h('p', {class: 'note'}, t('No sets yet.')),
    h('h2', {}, t('A new set')),
    h('div', {style: 'display:flex;gap:8px'}, title, h('button', {class: 'primary', onclick: async () => {
      try {
        const link = state.scene?.link?.production ? {production: state.scene.link.production} : {};
        const scene = await api.createScene(title.value.trim() || t('Untitled set'), '', link);
        closeDialog();
        await openScene(scene.id);
        $('#brief-text').focus();
      } catch (error) { fail(error); }
    }}, t('Create'))),
    state.scene ? h('div', {class: 'buttons'},
      h('button', {class: 'plain danger', onclick: async () => {
        if (!window.confirm(t('Delete the set {title}? It goes to the .trash folder of Previs 3D.', {title: state.scene.title}))) return;
        try { await api.deleteScene(state.scene.id); state.scene = null; history.replaceState(null, '', '#'); stage.load({objects: [], cameras: [], aspect: '16:9', lighting: {}}); renderAll(); showSets(); } catch (error) { fail(error); }
      }}, t('Delete this set')),
      h('button', {class: 'plain', onclick: closeDialog}, t('Close'))) : null);
}

function settingsDialog() {
  const config = state.status?.config || {};
  const fields = {
    image_model: h('input', {type: 'text', value: config.image_model}),
    shape_model: h('select', {}, [['trellis2_shape', t('TRELLIS.2 (keeps thin parts)')], ['hunyuan3d_21_shape', t('Hunyuan3D 2.1')], ['triposg', t('TripoSG')],
      ['flito', t('FLiTo, 1 step (fastest; WanGP 22)')], ['flito_mf4', t('FLiTo, 4 steps MeanFlow (WanGP 22)')], ['flito_fm', t('FLiTo FM, 4 steps DMD (WanGP 22)')]].map(([value, label]) => h('option', {value, selected: value === config.shape_model}, label))),
    shape_texture: h('select', {}, [['supratex', t('SUPRA-Tex PBR (most faithful: keeps colours and print)')], ['hunyuan3d_paint', t('Hunyuan3D 2.1 Paint (all around, blurred print)')],
      ['trellis2_texture', t('TRELLIS.2 Texture (fastest, approximate colours)')], ['flito_pbr', t('FLiTo\u2019s own materials (FLiTo only, experimental)')], ['none', t('None (clay only)')]].map(([value, label]) => h('option', {value, selected: value === (config.shape_texture || 'supratex')}, label))),
    shape_refine: h('select', {}, [['none', t('None')], ['direct3d_v3', t('Direct3D-V3 (WanGP 22): the picture\u2019s fine detail')]]
      .map(([value, label]) => h('option', {value, selected: value === (config.shape_refine || 'none')}, label))),
    shape_refine_level: h('select', {}, [[512, t('512, fast')], [1024, t('1024')], [1536, t('1536, finest')]]
      .map(([value, label]) => h('option', {value, selected: value === +(config.shape_refine_level || 1024)}, label))),
    photo_model: h('select', {}, [['qwen_image_21_turbo_7B', t('Qwen Image 2.1 Turbo (8 steps, faster)')], ['qwen_image_21_7B', t('Qwen Image 2.1 (40 steps, best)')]]
      .map(([value, label]) => h('option', {value, selected: value === (config.photo_model || 'qwen_image_21_turbo_7B')}, label))),
    shape_mode: h('select', {}, [[0, t('512, fast')], [1, t('1024')], [2, t('1024 cascade')], [3, t('1536 cascade, finest')]].map(([value, label]) => h('option', {value, selected: value === +config.shape_mode}, label))),
    recon_model: h('select', {}, (state.status?.recon_models || []).map((entry) => h('option', {value: entry.id, selected: entry.id === config.recon_model}, t(entry.label)))),
    realistic_model: h('input', {type: 'text', value: config.realistic_model}),
    anyangle_model: h('select', {}, [['qwen_image_21_7B', t('Qwen Image 2.1 (40 steps, best)')], ['qwen_image_21_turbo_7B', t('Qwen Image 2.1 Turbo (8 steps, faster)')]].map(([value, label]) => h('option', {value, selected: value === config.anyangle_model}, label))),
    turnaround_model: h('input', {type: 'text', class: 'field', value: config.turnaround_model || 'auto', placeholder: 'auto'}),
    turnaround_resolution: h('select', {}, ['720p', '1080p'].map((value) => h('option', {value, selected: value === (config.turnaround_resolution || '720p')}, value))),
    relief: h('select', {}, [['simple', t('Simple: from the picture\'s light and dark (no download)')], ['deepbump', t('DeepBump: a network that reads the relief (GPL-3, downloaded apart)')]]
      .map(([value, label]) => h('option', {value, selected: value === (config.relief || 'simple')}, label))),
    structure_model: h('select', {}, [['z_image_control2_1', 'Z-Image ControlNet v2.1'], ['z_image_control2_1_8s', 'Z-Image ControlNet v2.1, 8 steps'], ['z_image_control2', 'Z-Image ControlNet v2'], ['z_image_control', 'Z-Image ControlNet v1']].map(([value, label]) => h('option', {value, selected: value === config.structure_model}, label))),
  };
  openDialog(h('h3', {}, t('Models used')), h('div', {class: 'sub'}, `Previs 3D v${VERSION}`),
    fieldRow(t('Object pictures'), fields.image_model, t('WanGP model type that draws an object before its mesh is made')),
    fieldRow(t('Object meshes'), fields.shape_model), fieldRow(t('Mesh detail'), fields.shape_mode, t('TRELLIS.2 only')),
    fieldRow(t('Object alone'), fields.photo_model, t('Draws an object alone and whole from the photos (Draw it alone, Clay from the photo)')),
    fieldRow(t('Mesh detail added'), fields.shape_refine, t('Before the texture: engravings, edges, mouldings')), fieldRow(t('Detail level'), fields.shape_refine_level),
    fieldRow(t('Mesh textures'), fields.shape_texture, t('Painted on the mesh in the same generation, from the same picture. With Photo colours on, the set shows the mesh in these colours')),
    fieldRow(t('Scans'), fields.recon_model), fieldRow(t('Structure'), fields.structure_model, t('Draws a photo on the depth map in Keep positions')), fieldRow(t('Real photos (AnyAngle)'), fields.anyangle_model, t('Turns the real photo of a scan to the frame’s camera')), fieldRow(t('Realistic frames'), fields.realistic_model, t('An image editor that takes reference pictures (H3-Image by default)')),
    fieldRow(t('Turnaround video model'), h('div', {}, fields.turnaround_model, ' ', fields.turnaround_resolution), t('For the views of a 3D character: the person turned round on the spot (as OpenPersonGS). «auto» takes FastH3 Omni 8-Step Ref2VA if this WanGP has it, else MiniMax H3 Ref2VA; or write the name WanGP shows.')),
    fieldRow(t('Relief of the textures'), h('div', {}, fields.relief, state.status?.deepbump ? h('span', {class: 'note'}, ' ', t('DeepBump is downloaded.'))
      : h('button', {class: 'plain small', type: 'button', onclick: async () => {
        if (!state.scene) { toast(t('Open a set first.'), 'error'); return; } try { const job = await api.installDeepbump(state.scene.id); state.jobs.push(job); renderJobs(); pollJobs(); toast(t('Downloading DeepBump…')); } catch (error) { fail(error); }
      }}, t('Download DeepBump'))), t('The relief and shine of a material from a photo (wood, brick, fabric) on the clay. DeepBump is by Hugo Tini, GPL-3: it is not part of the plugin, it is downloaded here apart.')),
    // v293: WinkyUpscaler 2: a faithful enlarger (nothing invented)
    fieldRow(t('Faithful enlarging'), h('div', {}, h('b', {}, 'WinkyUpscaler 2'), ' ',
      state.status?.winky ? h('span', {class: 'note'}, t('installed')) : h('button', {class: 'plain small', type: 'button', onclick: async () => {
        if (!state.scene) { toast(t('Open a set first.'), 'error'); return; }
        try { const job = await api.installWinky(state.scene.id); state.jobs.push(job); renderJobs(); pollJobs(); toast(t('Downloading {name}…', {name: 'WinkyUpscaler 2'})); } catch (error) { fail(error); }
      }}, t('Download'))),
      t('×2 or ×4 without inventing anything (39 MB): the cameras\' background photos, the scan photos on the mesh, and any realistic picture. By Luca Castelli (Winky), Apache-2.0. ImageSR, which adds detail of its own, stays for sharpening.')),
    // v302: LivePortrait, for «Retouch the face»
    fieldRow(t('Faces with sliders'), h('div', {}, h('b', {}, 'LivePortrait'), ' ',
      state.status?.liveportrait ? h('span', {class: 'note'}, t('installed')) : h('button', {class: 'plain small', type: 'button', onclick: async () => {
        if (!state.scene) { toast(t('Open a set first.'), 'error'); return; }
        try { const job = await api.installLiveportrait(state.scene.id); state.jobs.push(job); renderJobs(); pollJobs(); toast(t('Downloading {name}…', {name: 'LivePortrait'})); } catch (error) { fail(error); }
      }}, t('Download'))),
      t('«Retouch the face» on a realistic picture: turn the head a little, eyes, brows, gaze, lips and smile with sliders (about 500 MB). By Kuaishou (KwaiVGI), MIT; its face detector (insightface) is for non-commercial use.')),
    // v291: the people's LoRAs, here too (the realistic dialog shows them only for a frame with people with a photo)
    fieldRow(t('People from their photo'), h('div', {},
      ...[['anyangle_lora', t('AnyAngle LoRA'), (id) => api.installAnyangle(id), t('keeps the photo\'s pose: people standing')],
        ['pose_lora', t('PoseStudio LoRA'), (id) => api.installPoseLora(id), t('takes the figure\'s pose: sitting, lying…')]].map(([key, label, install, what]) =>
        h('div', {style: 'margin:2px 0'}, h('b', {}, label), ' ', h('span', {class: 'note'}, `(${what}) `),
          state.status?.[key] ? h('span', {class: 'note'}, t('installed')) : h('button', {class: 'plain small', type: 'button', onclick: async () => {
            if (!state.scene) { toast(t('Open a set first.'), 'error'); return; }
            try { const job = await install(state.scene.id); state.jobs.push(job); renderJobs(); pollJobs(); toast(t('Downloading {name}…', {name: label})); } catch (error) { fail(error); }
          }}, t('Download'))))),
      t('For the realistic picture of the people who have a real photo: each one is drawn again from the photo. With both, «auto» takes PoseStudio for people not standing.')),
    h('p', {class: 'note'}, t('Deepy: {state}.', {state: state.status?.deepy?.available ? t('ready ({type})', {type: state.status.deepy.type}) : state.status?.deepy?.reason || t('not available')})),
    h('div', {class: 'buttons'}, h('button', {class: 'plain', onclick: closeDialog}, t('Cancel')), h('button', {class: 'primary', onclick: async () => {
      try {
        const saved = await api.saveSettings({image_model: fields.image_model.value.trim(), shape_model: fields.shape_model.value, shape_mode: +fields.shape_mode.value, shape_texture: fields.shape_texture.value,
          shape_refine: fields.shape_refine.value, shape_refine_level: +fields.shape_refine_level.value, photo_model: fields.photo_model.value,
          recon_model: fields.recon_model.value, realistic_model: fields.realistic_model.value.trim(), structure_model: fields.structure_model.value, anyangle_model: fields.anyangle_model.value, relief: fields.relief.value, turnaround_model: fields.turnaround_model.value.trim() || 'auto', turnaround_resolution: fields.turnaround_resolution.value});
        state.status.config = saved;
        if (fields.relief.value === 'deepbump' && !state.status?.deepbump) toast(t('Download DeepBump first: until then the simple relief stays.'));
        stage.setReliefSource(reliefSource());
        closeDialog();
        toast(t('Saved.'));
      } catch (error) { fail(error); }
    }}, t('Save'))));
}

// Showrunner ----------------------------------------------------------------------------------------------------------------------------------

async function loadShowrunner() {
  try {
    const result = await showrunner.state();
    state.sr.available = true;
    state.sr.productions = result.productions || [];
  } catch {
    state.sr.available = false;
  }
}

async function loadProduction(id, render = true) {
  if (!id || !state.sr.available) { state.sr.production = null; if (render) renderAll(); return; }
  try {
    state.sr.production = await showrunner.production(id);
  } catch (error) {
    state.sr.production = null;
    toast(t('Could not open the production: {error}', {error: error.message}), 'error');
  }
  if (render) renderAll();
}

async function linkProduction(id) {
  state.scene.link = {production: id, shot: '', card: ''};
  commit();
  await loadProduction(id);
}

// Keyboard ------------------------------------------------------------------------------------------------------------------------------------

function onKey(event) {
  if ($('#dialog').open) return;
  const typing = ['INPUT', 'TEXTAREA', 'SELECT'].includes(document.activeElement?.tagName);
  const key = event.key.toLowerCase();
  if ((event.ctrlKey || event.metaKey) && key === 'z' && !typing) { event.preventDefault(); event.shiftKey ? redo() : undo(); return; }
  if ((event.ctrlKey || event.metaKey) && key === 'y' && !typing) { event.preventDefault(); redo(); return; }
  if ((event.ctrlKey || event.metaKey) && key === 'd' && !typing) { event.preventDefault(); duplicateSelection(); return; }
  if ((event.ctrlKey || event.metaKey) && key === 'enter' && document.activeElement?.id === 'brief-text') { layOut(event); return; }
  if (typing || event.ctrlKey || event.metaKey || event.altKey || !state.scene) return;
  if (key === 'w') setMode('translate');
  else if (key === 'e') setMode('rotate');
  else if (key === 'r') setMode('scale');
  else if (key === 'p') togglePoseMode();
  else if (key === 'm') toggleMeasure();
  else if (key === 'f') stage.focusSelection();
  else if (key === 'c') { const camera = activeCaptureCamera(); if (camera) setView(state.view === 'editor' ? camera.id : 'editor'); }
  else if (key === ' ') { event.preventDefault(); captureFrame(); }
  else if (key === 'delete' || key === 'backspace') removeSelection();
  else if (key === 'escape') { if (state.measuring) toggleMeasure(false); else select(null); }
}

// Start ---------------------------------------------------------------------------------------------------------------------------------------

let inspectorTimer = null;
function refreshInspectorSoon() {
  clearTimeout(inspectorTimer);
  inspectorTimer = setTimeout(() => {
    const active = document.activeElement;
    if (active && $('#inspector').contains(active)) return;  // the user is typing a value: leave the field alone
    renderInspector();
  }, 120);
}

// The page's fixed texts, and the language switch.
function translatePage() {
  document.documentElement.lang = LANGUAGE;
  for (const node of document.querySelectorAll('[data-i18n]')) node.textContent = t(node.textContent.trim());
  for (const attribute of ['title', 'placeholder', 'aria-label']) {
    for (const node of document.querySelectorAll(`[data-i18n-${attribute}]`)) node.setAttribute(attribute, t(node.getAttribute(`data-i18n-${attribute}`)));
  }
  for (const button of document.querySelectorAll('#language button')) {
    button.classList.toggle('on', button.dataset.language === LANGUAGE);
    button.setAttribute('aria-pressed', String(button.dataset.language === LANGUAGE));
    button.addEventListener('click', async () => {
      if (button.dataset.language === LANGUAGE) return;
      await save();  // nothing is lost when the page reloads in the other language
      setLanguage(button.dataset.language);
    });
  }
}

async function boot() {
  translatePage();
  stage = new Stage($('#stage-host'), {
    onPick: (selection) => select(selection),
    onObjectChanged: () => refreshInspectorSoon(),
    onCameraMoved: () => { refreshInspectorSoon(); updateLensLabel(); },
    onCommit: () => commit(),
    onJoint: (joint) => { state.joint = joint; renderInspector(); },
    onMeasure,
    onRemove,
    onView: (view) => { state.view = view; updateLensLabel(); refreshPlate(); },
    onFrameRect,
    onError: (message) => toast(message, 'error'),
  });
  if (new URLSearchParams(location.search).has('debug')) window.__previsStage = stage;  // v228: for tests
  stage.onMissing = () => refreshInspectorSoon();  // v92: the inspector says when an object's picture is gone
  stage.assetSize = async (src) => {
    const {GLTFLoader} = await import('./../vendor/three/addons/GLTFLoader.js');
    const THREE = await import('three');
    const gltf = await new GLTFLoader().loadAsync(api.fileUrl(state.scene.id, src));
    const size = new THREE.Box3().setFromObject(gltf.scene).getSize(new THREE.Vector3());
    return {w: round(Math.max(0.05, size.x), 2), h: round(Math.max(0.05, size.y), 2), d: round(Math.max(0.05, size.z), 2)};
  };
  renderAddGrid();
  $('#brief').addEventListener('submit', layOut);
  $('#brief-people').addEventListener('click', () => state.scene ? briefPeopleDialog() : showSets());
  const brief = $('#brief-text');
  const fit = () => { brief.style.height = 'auto'; brief.style.height = `${Math.min(120, Math.max(36, brief.scrollHeight + 2))}px`; };
  brief.addEventListener('input', fit);
  window.addEventListener('resize', fit);
  $('#sets-button').addEventListener('click', showSets);
  $('#settings-button').addEventListener('click', settingsDialog);
  $('#guide-button').addEventListener('click', guideDialog);
  $('#photo-button').addEventListener('click', photoDialog);
  $('#storyboard-button').addEventListener('click', storyboardDialog);
  $('#film-button').addEventListener('click', () => filmDialog());
  $('#capture').addEventListener('click', captureFrame);
  // v96: it closes only on a click that both starts and ends outside it, on the dimmed backdrop. Selecting text in a field and letting go
  // past the dialog's edge (the user, choosing words to delete in «Make it more real») gave a click on the dialog itself and closed it.
  const outside = (event) => {
    const box = $('#dialog').getBoundingClientRect();
    return event.target === $('#dialog') && (event.clientX < box.left || event.clientX > box.right || event.clientY < box.top || event.clientY > box.bottom);
  };
  let pressedOutside = false;
  $('#dialog').addEventListener('pointerdown', (event) => { pressedOutside = outside(event); });
  $('#dialog').addEventListener('click', (event) => {
    const close = pressedOutside && outside(event) && !$('#dialog').dataset.sticky;
    pressedOutside = false;
    if (close) closeDialog();
  });
  window.addEventListener('keydown', onKey);
  window.addEventListener('beforeunload', () => { if (state.dirty) save(); });
  try { state.status = await api.status(); } catch (error) { fail(error); }
  // The page is read from disk each time, the Python code only when WanGP starts: after copying a new version in, the old server may
  // still be running, and its new routes then answer "Not found".
  if (state.status && String(state.status.version || '') !== VERSION) {
    const banner = h('div', {class: 'version-banner', role: 'alert'},
      t('Restart WanGP: this page is version {page}, but the plugin\'s server still runs version {server}. Until then, what is new answers "Not found".',
        {page: VERSION, server: state.status.version || t('older than 39')}),
      h('button', {class: 'plain small', onclick: () => banner.remove()}, '×'));
    document.body.append(banner);
  }
  await loadShowrunner();
  const id = decodeURIComponent(location.hash.slice(1));
  const asked = new URLSearchParams(location.search);  // v311: from the button of a place's card in Showrunner
  const production = asked.get('production'), card = asked.get('card');
  if (production && card) {
    for (const key of ['production', 'card']) asked.delete(key);  // once: a reload opens the set, not the card again
    history.replaceState(null, '', `${location.pathname}${asked.size ? `?${asked}` : ''}${location.hash}`);
    renderAll();
  }
  if (production && card && await openPlace(production, card)) return;
  if (id) await openScene(id);
  else {
    renderAll();
    const {scenes} = await api.scenes().catch(() => ({scenes: []}));
    if (scenes.length) await openScene(scenes[0].id);
    else showSets();
  }
}

boot();
