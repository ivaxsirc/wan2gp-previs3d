// Calls to this plugin's web app, and to Showrunner's (served by the same WanGP, behind the same login).
const BASE = './api';
const SHOWRUNNER = '../showrunner/api';

async function call(method, url, body) {
  const options = {method, headers: {}};
  if (body instanceof FormData) options.body = body;
  else if (body !== undefined) {
    options.headers['Content-Type'] = 'application/json';
    options.body = JSON.stringify(body);
  }
  const response = await fetch(url, options);
  let payload = null;
  try { payload = await response.json(); } catch { payload = null; }
  if (!response.ok) {
    const error = new Error(payload?.detail || `${response.status} ${response.statusText}`);
    error.status = response.status;
    error.payload = payload;
    throw error;
  }
  return payload;
}

const form = (fields) => {
  const data = new FormData();
  for (const [key, value] of Object.entries(fields)) {
    if (value === undefined || value === null) continue;
    if (Array.isArray(value)) value.forEach((item) => data.append(key, item, item.name || 'file'));
    else if (value instanceof Blob) data.append(key, value, value.name || `${key}.png`);
    else data.append(key, typeof value === 'object' ? JSON.stringify(value) : String(value));
  }
  return data;
};

export const api = {
  status: () => call('GET', `${BASE}/status`),
  myPoses: () => call('GET', `${BASE}/poses`),  // v300
  keepPose: (pose) => call('POST', `${BASE}/poses`, pose),
  forgetPose: (name) => call('DELETE', `${BASE}/poses?name=${encodeURIComponent(name)}`),
  guide: (language) => call('GET', `${BASE}/guide?language=${encodeURIComponent(language)}`),  // v297
  saveSettings: (settings) => call('POST', `${BASE}/settings`, settings),
  scenes: () => call('GET', `${BASE}/scenes`),
  createScene: (title, prompt = '', link = {}) => call('POST', `${BASE}/scenes`, {title, prompt, link}),
  scene: (id) => call('GET', `${BASE}/scenes/${id}`),
  saveScene: (id, scene, revision) => call('PUT', `${BASE}/scenes/${id}`, {scene, revision}),
  deleteScene: (id) => call('DELETE', `${BASE}/scenes/${id}`),
  roomSize: (id, room) => call('GET', `${BASE}/scenes/${id}/room-size?room=${encodeURIComponent(room)}`),
  resizeRoom: (id, room, width, depth, height) => call('POST', `${BASE}/scenes/${id}/room-size`, {room, width, depth, height}),
  build: (id, request, context, makeModels, keepExisting) => call('POST', `${BASE}/scenes/${id}/build`, {request, context, make_models: makeModels, keep_existing: keepExisting}),
  align: (id, objectId) => call('POST', `${BASE}/scenes/${id}/objects/${objectId}/align`),
  makeModel: (id, objectId) => call('POST', `${BASE}/scenes/${id}/objects/${objectId}/model`),
  photoModel: (id, objectId, how = 'auto') => call('POST', `${BASE}/scenes/${id}/objects/${objectId}/photo-model?how=${how}`),
  upload: (id, file) => call('POST', `${BASE}/scenes/${id}/upload`, form({file})),
  uploadPlate: (id, file) => call('POST', `${BASE}/scenes/${id}/plate`, form({file})),
  scan: (id, files, model, name, size, options = {}) => call('POST', `${BASE}/scenes/${id}/scan`, form({files, model, name, size, options})),
  capture: (id, clay, depth, mask, meta, ids = null, place = null, solos = [], statues = []) => call('POST', `${BASE}/scenes/${id}/frames`, form({clay: new File([clay], 'clay.png', {type: 'image/png'}), depth: new File([depth], 'depth.png', {type: 'image/png'}),
    ...(mask ? {mask: new File([mask], 'mask.png', {type: 'image/png'})} : {}), ...(ids ? {ids: new File([ids], 'ids.png', {type: 'image/png'})} : {}), ...(place ? {place: new File([place], 'place.png', {type: 'image/png'})} : {}), solos: solos.map((blob, index) => new File([blob], `solo${index}.png`, {type: 'image/png'})), statues: statues.map((blob, index) => new File([blob], `statue${index}.png`, {type: 'image/png'})), meta: JSON.stringify(meta)})),
  removeFrame: (id, frameId) => call('DELETE', `${BASE}/scenes/${id}/frames/${frameId}`),
  // v312: moving shots
  takes: (id) => call('GET', `${BASE}/scenes/${id}/takes`),
  beginTake: (id, fields) => call('POST', `${BASE}/scenes/${id}/takes`, fields),
  takeFrames: (id, takeId, files) => { const data = new FormData(); for (const file of files) data.append('frames', file); return call('POST', `${BASE}/scenes/${id}/takes/${takeId}/frames`, data); },
  finishTake: (id, takeId) => call('POST', `${BASE}/scenes/${id}/takes/${takeId}/finish`),
  filmTake: (id, takeId, options) => call('POST', `${BASE}/scenes/${id}/takes/${takeId}/film`, options),
  removeTake: (id, takeId) => call('DELETE', `${BASE}/scenes/${id}/takes/${takeId}`),
  realistic: (id, frameId, prompt, references, structure, photo, angleStrength = 1, restore = '', people = null, difix = false, fidelity = 0, phrases = []) => call('POST', `${BASE}/scenes/${id}/frames/${frameId}/realistic`,
    form({prompt, references, ...(phrases.length ? {phrases: JSON.stringify(phrases)} : {}), ...(structure?.looks?.length ? {looks: JSON.stringify(structure.looks)} : {}), ...(restore ? {restore} : {}), ...(difix ? {difix: '1'} : {}), ...(fidelity > 0 ? {fidelity: String(fidelity)} : {}), ...(people ? {people_prompt: people.prompt, people_from: String(people.from)} : {}), ...(structure ? {structure_prompt: structure.prompt, strength: structure.strength, scan_colours: structure.scan_colours ? '1' : '', edit_model: structure.model || '', by_object: structure.by_object ? '1' : '', lock: structure.lock === false ? 'off' : '1', pipeline: structure.pipeline || '', snapback: structure.snapback === false ? '0' : '1', control: structure.control || 'depth', ...(structure.pipeline === 'texture' ? {change: String(structure.change ?? 0.85), simple: structure.simple === false ? '0' : '1', mood: structure.mood || '', style: structure.style || '', description: structure.description || '', sample_photo: structure.sample_photo || '', sample_strength: String(structure.sample_strength ?? 1), chain: structure.chain ? '1' : '', use_prepared: structure.use_prepared === false ? '0' : '1', prepare: JSON.stringify(structure.prepare || {}), finish_change: String(structure.finish_change ?? 0), absent: (structure.absent || []).join('\n')} : {}), ...(structure.pipeline === 'objects' ? {coherence: String(structure.coherence ?? 0.3), zones: JSON.stringify(structure.zones || []), absent: (structure.absent || []).join('\n')} : {})} : {}), ...(photo ? {photo, angle_strength: angleStrength} : {})})),
  furnish: (id, fields) => call('POST', `${BASE}/scenes/${id}/furnish`, form(fields)),
  furnishApply: (id, room, proposals) => call('POST', `${BASE}/scenes/${id}/furnish-apply`, {room, proposals}),
  houseSnap: (id, plan, house) => call('POST', `${BASE}/scenes/${id}/house-snap`, {plan, house}),
  roomAt: (id, plan, house, x, z, index) => call('POST', `${BASE}/scenes/${id}/room-at`, {plan, house, x, z, index}),  // v136
  houseLayers: (id) => call('GET', `${BASE}/scenes/${id}/house-layers`),  // v205
  houseTour: (id) => call('POST', `${BASE}/scenes/${id}/house-tour`),  // v251
  cleanSketch: (id, file) => call('POST', `${BASE}/scenes/${id}/clean-sketch`, form({sketch: file})),  // v252
  storeyMove: (id, level, dx, dy, dz, scale) => call('POST', `${BASE}/scenes/${id}/storey-move`, form({level, dx, dy, dz, scale})),  // v265
  turnaround: (id, photo, kind = 'person', resolution = '', count = 8) => call('POST', `${BASE}/scenes/${id}/turnaround`, form({photo, kind, resolution, count})),
  orbitLast: (id) => call('GET', `${BASE}/scenes/${id}/orbit-last`),  // v277
  orbitKeep: (id, video, views) => call('POST', `${BASE}/scenes/${id}/orbit-keep`, form({video, views: views.join('|')})),
  orbitFrames: (id, video, count, taken = []) => call('POST', `${BASE}/scenes/${id}/orbit-frames`, form({video, count, taken: taken.join(',')})),  // v275  // v262
  installDeepbump: (id) => call('POST', `${BASE}/scenes/${id}/deepbump`),  // v255
  reliefUrl: (id, path) => `${BASE}/scenes/${id}/relief?path=${encodeURIComponent(path)}`,
  moveLikeVideo: (id, objectId, fields) => call('POST', `${BASE}/scenes/${id}/objects/${encodeURIComponent(objectId)}/moves`, form(fields)),  // v314
  describedMove: (id, objectId, options) => call('POST', `${BASE}/scenes/${id}/objects/${encodeURIComponent(objectId)}/described-move`, options),  // v321
  faceModelUrl: `${BASE}/face-model`,  // v315
  keepFaceMoves: (id, clip) => call('POST', `${BASE}/scenes/${id}/face-moves`, clip),
  castPhoto: (id, objectId, photo, name, body, paint) => call('POST', `${BASE}/scenes/${id}/objects/${encodeURIComponent(objectId)}/cast-photo`, form({photo, name, body, paint: paint ? '1' : '0'})),  // v313
  castPhotos: (id, photos, people, paint) => call('POST', `${BASE}/scenes/${id}/cast-photos`, form({photos, people: JSON.stringify(people), paint: paint ? 'true' : 'false'})),  // v254
  styleFromPhoto: (id, objectId, objects, shapes) => call('POST', `${BASE}/scenes/${id}/objects/${objectId}/style-photo`, form({objects: objects.join(','), shapes: shapes ? 'true' : 'false'})),  // v253
  wallsDrawing: (id, file) => call('POST', `${BASE}/scenes/${id}/walls-drawing`, form({drawing: file})),  // v181
  wallsDrawingPropose: (id, file) => call('POST', `${BASE}/scenes/${id}/walls-drawing/propose`, form({plan: file})),  // v182
  wallOpening: (id, body) => call('POST', `${BASE}/scenes/${id}/wall-opening`, body),  // v192
  betweenWalls: (id, body) => call('POST', `${BASE}/scenes/${id}/between-walls`, body),  // v193
  furniturePlan: (id, file, level) => call('POST', `${BASE}/scenes/${id}/furniture-plan`, form({drawing: file, level: String(level)})),  // v195
  furniturePlanBuild: (id, body) => call('POST', `${BASE}/scenes/${id}/furniture-plan/build`, body),  // v195
  facadePhoto: (id, file) => call('POST', `${BASE}/scenes/${id}/facade-photo`, form({drawing: file})),  // v187
  facadePhotoPropose: (id, file) => call('POST', `${BASE}/scenes/${id}/facade-photo/propose`, form({photo: file})),  // v267
  facadePhotoApply: (id, body) => call('POST', `${BASE}/scenes/${id}/facade-photo/apply`, body),  // v187
  wallsDrawingStoreys: (id) => call('GET', `${BASE}/scenes/${id}/walls-drawing/storeys`),  // v261
  wallsDrawingBuild: (id, body) => call('POST', `${BASE}/scenes/${id}/walls-drawing/build`, body),  // v181
  houseTrace: (id, fields) => call('POST', `${BASE}/scenes/${id}/house-trace`, form(fields)),  // v177
  houseFromPlan: (id, fields) => call('POST', `${BASE}/scenes/${id}/house-from-plan`, form(fields)),
  houseFurniture: (id, fields) => call('POST', `${BASE}/scenes/${id}/house-furniture`, form(fields)),
  houseDesign: (id, fields) => call('POST', `${BASE}/scenes/${id}/house-design`, form(fields)),  // v133
  houseFromPhotos: (id, fields) => call('POST', `${BASE}/scenes/${id}/house-from-photos`, form(fields)),  // v150
  straightenScan: (id, objectId, fields) => call('POST', `${BASE}/scenes/${id}/objects/${objectId}/straighten-scan`, form(fields)),  // v152
  photoCheck: (id, fields) => call('POST', `${BASE}/scenes/${id}/photo-check`, form(fields)),  // v167
  photoCheckApply: (id, shifts, edits, furnish = []) => call('POST', `${BASE}/scenes/${id}/photo-check-apply`, {shifts, edits, furnish}),  // v167, v168
  facadeRead: (id, fields) => call('POST', `${BASE}/scenes/${id}/facade-read`, form(fields)),  // v164
  facadeApply: (id, picture, materials) => call('POST', `${BASE}/scenes/${id}/facade-apply`, {picture, materials}),  // v164
  wordsEdit: (id, fields) => call('POST', `${BASE}/scenes/${id}/words-edit`, form(fields)),  // v163
  motionVideo: (id, objectId, video, frames = 46, step = 1, character = false) => call('POST', `${BASE}/scenes/${id}/objects/${encodeURIComponent(objectId)}/motion-video`, form({video, frames, step, character})),  // v227
  furniturePhoto: (id, photo, place) => call('POST', `${BASE}/scenes/${id}/furniture-photo`, form({photo, ...place})),  // v225
  paintPhoto: (id, objectId, photo, back = true) => call('POST', `${BASE}/scenes/${id}/objects/${encodeURIComponent(objectId)}/paint-photo`, form({photo, back})),  // v242
  characterPose: (id, objectId) => call('POST', `${BASE}/scenes/${id}/objects/${encodeURIComponent(objectId)}/character-pose`),  // v237
  posePhoto: (id, objectId, photo, person = 0) => call('POST', `${BASE}/scenes/${id}/objects/${encodeURIComponent(objectId)}/pose-photo`, form({photo, person})),  // v224
  peoplePhoto: (id, photo, place) => call('POST', `${BASE}/scenes/${id}/people-photo`, form({photo, ...place})),  // v224
  character: (id, objectId, photos, apart = true) => call('POST', `${BASE}/scenes/${id}/objects/${encodeURIComponent(objectId)}/character`, form({photos, apart})),  // v216, v241
  houseStructurePsd: (id, plan, house) => call('POST', `${BASE}/scenes/${id}/house-structure-psd`, {plan, house}),  // v212
  houseStructureRead: (id, plan, house, file) => call('POST', `${BASE}/scenes/${id}/house-structure-read`, form({drawing: file, plan, house})),  // v212
  houseRoomsWalls: (id, plan, house) => call('POST', `${BASE}/scenes/${id}/house-rooms-walls`, {plan, house}),  // v175
  wallOf: (id, objectId) => call('GET', `${BASE}/scenes/${id}/objects/${encodeURIComponent(objectId)}/wall`),  // v165
  wordsApply: (id, edits) => call('POST', `${BASE}/scenes/${id}/words-apply`, {edits}),  // v163
  fillSlabs: (id) => call('POST', `${BASE}/scenes/${id}/slabs`),  // v162
  scansPlan: (id, fields) => call('POST', `${BASE}/scenes/${id}/scans-plan`, form(fields)),  // v152
  roomFromPhotos: (id, pictures, room, level, wallsOnly, notes, plan, captions, more = {}) => call('POST', `${BASE}/scenes/${id}/room-from-photos`, form({pictures, room, level, walls_only: wallsOnly ? '1' : '', notes, plan, captions: JSON.stringify(captions || []),
    inventory: more.inventory || '', look_only: more.lookOnly ? '1' : '', language: more.language || 'en', kept_pictures: JSON.stringify(more.keptPictures || []), kept_plan: more.keptPlan || '', spec: more.spec ? JSON.stringify(more.spec) : '', checked: more.checked ? JSON.stringify(more.checked) : '', look_photo: more.lookPhoto ?? -1, photo_note: more.photoNote || ''})),
  describe: (id, pictures) => call('POST', `${BASE}/scenes/${id}/describe`, form({pictures})),
  installPoseLora: (id) => call('POST', `${BASE}/scenes/${id}/pose-lora`),  // v235
  installAnyangle: (id) => call('POST', `${BASE}/scenes/${id}/anyangle-lora`),
  poseFromWords: (id, text, body) => call('POST', `${BASE}/scenes/${id}/pose-from-words`, form({text, body})),  // v296
  scanToScale: (id, objectId, height = 0) => call('POST', `${BASE}/scenes/${id}/objects/${objectId}/to-scale`, form({height})),  // v294
  placeInPhoto: (id, picture, text) => call('POST', `${BASE}/scenes/${id}/place-in-photo`, form({picture, text})),  // v288
  photoCameras: (id, objectId, photos) => call('POST', `${BASE}/scenes/${id}/objects/${objectId}/photo-cameras`, form({photos: photos.join('|')})),  // v287
  sharpenPlate: (id, cameraId, factor = 2, method = 'imagesr') => call('POST', `${BASE}/scenes/${id}/cameras/${cameraId}/plate-sharpen`, form({factor, method})),
  enlarge: (id, frameId, version, factor = 2) => call('POST', `${BASE}/scenes/${id}/frames/${frameId}/enlarge`, {version, factor}),  // v293
  installWinky: (id) => call('POST', `${BASE}/winky`, {scene: id}),
  installLiveportrait: (id) => call('POST', `${BASE}/liveportrait`, {scene: id}),  // v302
  fixRegion: (id, frameId, version, mask, text, reference) => call('POST', `${BASE}/scenes/${id}/frames/${frameId}/fix`, form({mask, text, version, reference})),  // v308
  checkRealistic: (id, frameId, version) => call('POST', `${BASE}/scenes/${id}/frames/${frameId}/check`, {version}),  // v307
  faces: (id, frameId, version) => call('POST', `${BASE}/scenes/${id}/frames/${frameId}/faces`, {version}),
  keepFace: (id, frameId, version, face, values) => call('POST', `${BASE}/scenes/${id}/frames/${frameId}/face`, {version, face, values, keep: true}),
  photoFace: async (id, objectId, moment) => {  // v320
    const response = await fetch(`${BASE}/scenes/${id}/objects/${objectId}/photo-face`, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({moment})});
    if (!response.ok) throw new Error((await response.json().catch(() => ({}))).detail || `${response.status}`);
    return response.blob();
  },
  keepPhotoFace: (id, objectId, moment) => call('POST', `${BASE}/scenes/${id}/objects/${objectId}/photo-face`, {moment, keep: true}),
  photoActs: (id, objectId) => call('POST', `${BASE}/scenes/${id}/objects/${objectId}/photo-acts`),
  // v337: any photo from the computer, without a set
  openPhoto: (photo) => call('POST', `${BASE}/photo`, form({photo})),
  editPhoto: async (token, face, values, keep = false) => {
    const response = await fetch(`${BASE}/photo/${token}`, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({face, values, keep})});
    if (!response.ok) throw new Error((await response.json().catch(() => ({}))).detail || `${response.status}`);
    return response.blob();
  },
  facePreview: async (id, frameId, version, face, values) => {
    const response = await fetch(`${BASE}/scenes/${id}/frames/${frameId}/face`, {method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({version, face, values, keep: false})});
    if (!response.ok) {
      let detail = `${response.status}`;
      try { detail = (await response.json()).detail || detail; } catch { /* not JSON */ }
      throw new Error(detail);
    }
    return response.blob();
  },
  splitScan: (id, objectId, words = '') => call('POST', `${BASE}/scenes/${id}/objects/${objectId}/split`, form({words})),  // v281
  realismLora: () => call('GET', `${BASE}/realism-lora`),  // v280
  installRealismLora: (id) => call('POST', `${BASE}/scenes/${id}/realism-lora`),
  installDifix: (id) => call('POST', `${BASE}/scenes/${id}/difix`),
  downloadPlanModel: (id, key) => call('POST', `${BASE}/scenes/${id}/plan-models/${key}`),
  job: (jobId) => call('GET', `${BASE}/jobs/${jobId}`),
  jobs: (sceneId) => call('GET', `${BASE}/jobs${sceneId ? `?scene=${encodeURIComponent(sceneId)}` : ''}`),
  cancelJob: (jobId) => call('POST', `${BASE}/jobs/${jobId}/cancel`),
  fileUrl: (id, path) => `${BASE}/scenes/${id}/file?path=${encodeURIComponent(path)}`,
  review: (id, frameId, version = -1) => call('GET', `${BASE}/scenes/${id}/frames/${frameId}/review?version=${version}`),
  drawAlone: (id, objectId) => call('POST', `${BASE}/scenes/${id}/objects/${encodeURIComponent(objectId)}/alone`),
  alonePictures: (id, objectId) => call('GET', `${BASE}/scenes/${id}/objects/${encodeURIComponent(objectId)}/alones`),
  chooseAlone: (id, objectId, picture) => call('POST', `${BASE}/scenes/${id}/objects/${encodeURIComponent(objectId)}/alones`, {picture}),
  straightenAlone: (id, objectId, points, ratio) => call('POST', `${BASE}/scenes/${id}/objects/${encodeURIComponent(objectId)}/alone-straighten`, {picture: '', points, ratio}),
  objectPhotos: (id, objectId) => call('GET', `${BASE}/scenes/${id}/objects/${encodeURIComponent(objectId)}/photos`),
  addRoomPhoto: (id, objectId, file) => call('POST', `${BASE}/scenes/${id}/objects/${encodeURIComponent(objectId)}/room-photo`, form({file})),
  textureMesh: (id, objectId) => call('POST', `${BASE}/scenes/${id}/objects/${encodeURIComponent(objectId)}/texture-mesh`),
  objectMeshes: (id, objectId) => call('GET', `${BASE}/scenes/${id}/objects/${encodeURIComponent(objectId)}/meshes`),
  facePicture: (id, objectId, picture, choice, ratio) => call('POST', `${BASE}/scenes/${id}/objects/${encodeURIComponent(objectId)}/face`, {picture, ...choice, ratio}),
  faceUpload: (id, objectId, picture) => call('POST', `${BASE}/scenes/${id}/objects/${encodeURIComponent(objectId)}/face-upload`, form({picture})),
  uploadTexture: (id, objectId, picture) => call('POST', `${BASE}/scenes/${id}/objects/${encodeURIComponent(objectId)}/texture`, form({picture})),
  cropPicture: (id, objectId, picture, choice) => call('POST', `${BASE}/scenes/${id}/objects/${encodeURIComponent(objectId)}/crop`, {picture, ...choice}),
  setLook: (id, objectId, picture, choice) => call('POST', `${BASE}/scenes/${id}/objects/${encodeURIComponent(objectId)}/look`, {picture, ...choice}),
  hidePhoto: (id, objectId, picture, hidden = true) => call('POST', `${BASE}/scenes/${id}/objects/${encodeURIComponent(objectId)}/hide-photo`, {picture, hidden}),
  findInPhoto: (id, picture, text) => call('POST', `${BASE}/scenes/${id}/find-in-photo`, {picture, text}),
  uploadAlone: (id, objectId, file) => call('POST', `${BASE}/scenes/${id}/objects/${encodeURIComponent(objectId)}/alone-picture`, form({file})),
  removeVersion: (id, frameId, index) => call('DELETE', `${BASE}/scenes/${id}/frames/${frameId}/realistic/${index}`),
  prepareCapture: (id, frameId, options) => call('POST', `${BASE}/scenes/${id}/frames/${frameId}/prepare`, options),
  describeCapture: (id, frameId) => call('POST', `${BASE}/scenes/${id}/frames/${frameId}/describe-capture`),
  closeFaces: (id, frameId, version) => call('POST', `${BASE}/scenes/${id}/frames/${frameId}/close-faces`, {version}),  // v324
  inventPerson: (id, objectId, text, clothes = null) => call('POST', `${BASE}/scenes/${id}/objects/${objectId}/invent`, {text, clothes}),
  inventedTurn: (id, objectId, part) => call('POST', `${BASE}/scenes/${id}/objects/${objectId}/invented-turn`, {part}),  // v326
  inventedZip: (id, objectId) => `${BASE}/scenes/${id}/objects/${objectId}/invented.zip`,  // v323
  characterSheet: (id, objectId, style, model, text) => call('POST', `${BASE}/scenes/${id}/objects/${objectId}/sheet`, {style, model, text}),  // v322
  draw: (id, frameId, options) => call('POST', `${BASE}/scenes/${id}/frames/${frameId}/draw`, options),  // v316
  polish: (id, frameId, version, change, model = '', room = '', style = '', snapback = false, simple = true, mood = '', fix = '', loraScale = 1, finish = false, creativity = 3, styleUse = 'look', keepPeople = true) => call('POST', `${BASE}/scenes/${id}/frames/${frameId}/polish`, {version, change, model, room, style, snapback, simple, mood, fix, lora_scale: loraScale, finish, creativity, style_use: styleUse, keep_people: keepPeople}),
  sharpen: (id, frameId, version, creativity = 3) => call('POST', `${BASE}/scenes/${id}/frames/${frameId}/sharpen`, {version, creativity}),  // v226
  stylePhotos: (id) => call('GET', `${BASE}/scenes/${id}/style-photos`),
  addStylePhoto: (id, picture) => call('POST', `${BASE}/scenes/${id}/style-photos`, form({picture})),
  textured: (id, frameId, picture, depth = null, ids = null, idsLegend = null) => call('POST', `${BASE}/scenes/${id}/frames/${frameId}/textured`,
    form({picture, ...(depth ? {depth} : {}), ...(ids ? {ids, ids_legend: JSON.stringify(idsLegend || [])} : {})})),
  repaint: (id, frameId, version, items, model = '', map = false) => call('POST', `${BASE}/scenes/${id}/frames/${frameId}/repaint`, {version, items, model, map}),
  scanViewUrl: (id, objectId, source) => `${BASE}/scenes/${id}/objects/${encodeURIComponent(objectId)}/view?source=${encodeURIComponent(source)}`,
};

// v311: by Showrunner's API for plugins (WanGP 24.10), through this plugin's server; with an older WanGP, by the web calls of Showrunner's own
// page, as before. A production comes the same from both: cast (master: '' without a picture) and shots (title, intent, cast, duration_s).
export const showrunner = {
  official: false,
  async state() {
    try {
      const found = await call('GET', `${BASE}/showrunner`);
      if (found.available) { showrunner.official = true; return found; }
    } catch { /* this plugin's server is older than its page */ }
    showrunner.official = false;
    return call('GET', `${SHOWRUNNER}/state`);
  },
  async production(id) {
    const own = () => call('GET', `${SHOWRUNNER}/productions/${encodeURIComponent(id)}`);
    if (!showrunner.official) return own();
    // a shot's camera words are not in the API for plugins yet: taken from Showrunner's page call while it has them, for Deepy's layout
    const [found, page] = await Promise.all([call('GET', `${BASE}/showrunner/${encodeURIComponent(id)}`), own().catch(() => null)]);
    for (const shot of found.shots) {
      const camera = page?.shots?.find?.((entry) => entry.id === shot.id)?.camera;
      if (typeof camera === 'string') shot.camera = camera;
    }
    return found;
  },
  fileUrl: (id, path) => {
    const card = /^card:(.+):(\d+)$/.exec(path || '');
    return card ? `${BASE}/showrunner/${encodeURIComponent(id)}/cards/${encodeURIComponent(card[1])}/${card[2]}`
      : `${SHOWRUNNER}/productions/${encodeURIComponent(id)}/file?path=${encodeURIComponent(path)}`;
  },
  // A picture of a set (path) into the production: {shot, at: 'start' | 'end'} or {card, main}. Showrunner copies it.
  async send(id, sceneId, path, name, {shot = '', at = 'start', card = '', main = false}) {
    if (showrunner.official) return call('POST', `${BASE}/showrunner/${encodeURIComponent(id)}/send`, {scene: sceneId, path, shot, at, card, main});
    const blob = await (await fetch(api.fileUrl(sceneId, path))).blob();
    return call('POST', `${SHOWRUNNER}/productions/${encodeURIComponent(id)}/upload`,
      form({file: new File([blob], name, {type: blob.type || 'image/png'}), role: at, target: shot}));
  },
};
