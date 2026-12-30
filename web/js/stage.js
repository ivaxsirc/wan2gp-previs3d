// The 3D stage: builds a scene document into clay, lets the user pick, move and pose things, looks through the shot cameras
// and captures clay and depth frames from them. It owns no state of its own: every change is written back to the document
// through callbacks, and the app decides when to save.
import * as THREE from 'three';
import {OrbitControls} from './../vendor/three/addons/OrbitControls.js';
import {TransformControls} from './../vendor/three/addons/TransformControls.js';
import {GLTFLoader} from './../vendor/three/addons/GLTFLoader.js';
import {dressCharacterHuman, dressFigure, dressHuman, loadHuman} from './character.js';
import {PLYLoader} from './../vendor/three/addons/PLYLoader.js';
import {applyPose, buildFigure, clampJoint, ground, jointRotation} from './figure.js';
import {faceFor, furnitureGeometry, needsTurn, seatsFor, shapeFor} from './furniture.js';
import {t} from './i18n.js';
import {Projection, withProjection} from './projection.js';

const DEG = Math.PI / 180;
const CLAY = 0xbcb7ae;
const GROUND = 0xa9a49b;
const SKY = 0xb4b1ab;
const TAPE = 0xf2c230;
export const ASPECTS = {'16:9': 16 / 9, '9:16': 9 / 16, '1:1': 1, '4:3': 4 / 3, '3:4': 3 / 4, '21:9': 21 / 9};
const round = (value, digits = 3) => Math.round(value * 10 ** digits) / 10 ** digits;

function clayMaterial(color = CLAY, projected = true) {
  // Clay takes the photos projected from the cameras that project theirs (see projection.js); mannequins do not.
  const material = new THREE.MeshStandardMaterial({color, roughness: 0.88, metalness: 0});
  return projected ? withProjection(material) : material;
}

// The object drawn alone (v47: from the review, or Clay from the photo) painted on its clay from the front, so the set already shows the
// real thing's look where it is and the capture guides the realistic pass with it. A plain projection along the object's front (+Z of
// the furniture, turned like it): the faces that look forward take the picture, the sides and the top keep the photos' colour.
// v73: a material's texture from a photo (the leather of a pouf, the wood of a wall) repeated all over the clay, the same size on every
// face: projected along the three axes of the world and blended by the face's direction (triplanar), one repeat every `tile` metres.
// Put before the colour, so that a picture alone in front (withFrontPicture) still goes over it.
// v255 (PlaneToPBR's idea, the user's video: a whole PBR set from one picture): the texture also gives its relief (a normal map) and how
// shiny each part is (a roughness map), made from the picture itself in the browser (its shades read as height, as DeepBump learns to),
// so the clay shows the grain of the wood, the joints of the bricks, the weave of the fabric under the light, and the captures too.
function surfaceMaps(image) {
  const most = 512;
  const scale = Math.min(1, most / Math.max(image.width, image.height));
  const width = Math.max(4, Math.round(image.width * scale)), height = Math.max(4, Math.round(image.height * scale));
  const canvas = Object.assign(document.createElement('canvas'), {width, height});
  const context = canvas.getContext('2d', {willReadFrequently: true});
  context.drawImage(image, 0, 0, width, height);
  const pixels = context.getImageData(0, 0, width, height).data;
  const light = new Float32Array(width * height);
  for (let i = 0; i < width * height; i++) light[i] = (0.299 * pixels[i * 4] + 0.587 * pixels[i * 4 + 1] + 0.114 * pixels[i * 4 + 2]) / 255;
  // a little blur: the relief of the shapes, not of the photo's noise
  const soft = new Float32Array(width * height);
  const at = (x, y, source) => source[((y + height) % height) * width + ((x + width) % width)];
  for (let y = 0; y < height; y++) for (let x = 0; x < width; x++) {
    let sum = 0;
    for (let dy = -1; dy <= 1; dy++) for (let dx = -1; dx <= 1; dx++) sum += at(x + dx, y + dy, light);
    soft[y * width + x] = sum / 9;
  }
  let low = 1, high = 0;
  for (const value of soft) { low = Math.min(low, value); high = Math.max(high, value); }
  const span = Math.max(1e-3, high - low);
  const normal = new Uint8Array(width * height * 4), rough = new Uint8Array(width * height * 4);
  const strength = 3.0;
  for (let y = 0; y < height; y++) for (let x = 0; x < width; x++) {
    const h = (xx, yy) => (at(xx, yy, soft) - low) / span;
    const gx = (h(x + 1, y - 1) + 2 * h(x + 1, y) + h(x + 1, y + 1)) - (h(x - 1, y - 1) + 2 * h(x - 1, y) + h(x - 1, y + 1));
    const gy = (h(x - 1, y + 1) + 2 * h(x, y + 1) + h(x + 1, y + 1)) - (h(x - 1, y - 1) + 2 * h(x, y - 1) + h(x + 1, y - 1));
    let nx = -gx * strength / 4, ny = gy * strength / 4, nz = 1;
    const length = Math.hypot(nx, ny, nz);
    nx /= length; ny /= length; nz /= length;
    const i = (y * width + x) * 4;
    normal[i] = Math.round((nx * 0.5 + 0.5) * 255); normal[i + 1] = Math.round((ny * 0.5 + 0.5) * 255); normal[i + 2] = Math.round((nz * 0.5 + 0.5) * 255); normal[i + 3] = 255;
    // the dark hollows rough, the bright tops a little smoother
    const value = Math.round((0.95 - 0.35 * (soft[y * width + x] - low) / span) * 255);
    rough[i] = rough[i + 1] = rough[i + 2] = value; rough[i + 3] = 255;
  }
  const make = (data) => {
    const texture = new THREE.DataTexture(data, width, height, THREE.RGBAFormat);
    texture.wrapS = texture.wrapT = THREE.RepeatWrapping;
    texture.flipY = true;
    texture.generateMipmaps = true;
    texture.minFilter = THREE.LinearMipmapLinearFilter;
    texture.needsUpdate = true;
    return texture;
  };
  return {normal: make(normal), rough: make(rough)};
}

function withSurfaceTexture(material, texture, tile, maps = null) {
  const uniforms = {uSurfMap: {value: texture}, uSurfTile: {value: Math.max(0.05, tile || 0.6)},
    uSurfNormal: {value: maps?.normal || null}, uSurfRough: {value: maps?.rough || null}};
  const relief = Boolean(maps?.normal);
  const previous = material.onBeforeCompile;
  material.onBeforeCompile = (shader, renderer) => {
    previous?.call(material, shader, renderer);
    Object.assign(shader.uniforms, uniforms);
    shader.vertexShader = shader.vertexShader
      .replace('#include <common>', '#include <common>\nvarying vec3 vSurfWorld;\nvarying vec3 vSurfNormal;')
      .replace('#include <project_vertex>', '#include <project_vertex>\nvSurfWorld = (modelMatrix * vec4(transformed, 1.0)).xyz;\nvSurfNormal = normalize(mat3(modelMatrix) * objectNormal);');
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <common>', '#include <common>\nvarying vec3 vSurfWorld;\nvarying vec3 vSurfNormal;\nuniform sampler2D uSurfMap;\nuniform float uSurfTile;' + (relief ? '\nuniform sampler2D uSurfNormal;\nuniform sampler2D uSurfRough;' : ''))
      .replace('#include <map_fragment>', `#include <map_fragment>
  vec3 surfWeight = pow(abs(normalize(vSurfNormal)), vec3(4.0));
  surfWeight /= max(1e-4, surfWeight.x + surfWeight.y + surfWeight.z);
  vec3 surfAt = vSurfWorld / uSurfTile;
  diffuseColor.rgb = texture2D(uSurfMap, surfAt.zy).rgb * surfWeight.x + texture2D(uSurfMap, surfAt.xz).rgb * surfWeight.y + texture2D(uSurfMap, surfAt.xy).rgb * surfWeight.z;`);
    if (relief) {
      shader.fragmentShader = shader.fragmentShader
        .replace('#include <roughnessmap_fragment>', `#include <roughnessmap_fragment>
  roughnessFactor = texture2D(uSurfRough, surfAt.zy).r * surfWeight.x + texture2D(uSurfRough, surfAt.xz).r * surfWeight.y + texture2D(uSurfRough, surfAt.xy).r * surfWeight.z;`)
        .replace('#include <normal_fragment_maps>', `#include <normal_fragment_maps>
  {
    // triplanar relief (the "whiteout" blend): each plane's normal map turned onto the face, in the world, then into the view
    vec3 surfN = normalize(vSurfNormal);
    vec3 tx = texture2D(uSurfNormal, surfAt.zy).xyz * 2.0 - 1.0;
    vec3 ty = texture2D(uSurfNormal, surfAt.xz).xyz * 2.0 - 1.0;
    vec3 tz = texture2D(uSurfNormal, surfAt.xy).xyz * 2.0 - 1.0;
    tx = vec3(tx.xy + surfN.zy, abs(tx.z) * surfN.x);
    ty = vec3(ty.xy + surfN.xz, abs(ty.z) * surfN.y);
    tz = vec3(tz.xy + surfN.xy, abs(tz.z) * surfN.z);
    vec3 surfWorldN = normalize(tx.zyx * surfWeight.x + ty.xzy * surfWeight.y + tz.xyz * surfWeight.z);
    vec3 surfViewN = normalize((viewMatrix * vec4(surfWorldN, 0.0)).xyz);
    normal = surfViewN;
  }`);
    }
  };
  const key = material.customProgramCacheKey?.call(material) || '';
  material.customProgramCacheKey = () => `${key}|clay-surface${relief ? '-relief' : ''}`;
  return material;
}

function withFrontPicture(material, texture, node, turn, size, everywhere = false) {
  // everywhere (v75): with no colour of its own, the picture goes through the whole thing (top and sides too), not only on what faces front
  const uniforms = {uFrontMap: {value: texture}, uFrontMatrix: {value: new THREE.Matrix4()}, uFrontDir: {value: new THREE.Vector3(0, 0, 1)},
    uFrontAll: {value: everywhere ? 1 : 0}};
  const quarter = Math.abs(Math.round(turn / 90)) % 2 === 1;
  const width = Math.max(quarter ? size.d : size.w, 1e-3);
  const fit = new THREE.Matrix4().makeTranslation(0.5, 0, 0).multiply(new THREE.Matrix4().makeScale(1 / width, 1 / Math.max(size.h, 1e-3), 1));
  const back = new THREE.Matrix4().makeRotationY(-turn * DEG);
  const inverse = new THREE.Matrix4();
  const update = () => {
    uniforms.uFrontMatrix.value.copy(fit).multiply(back).multiply(inverse.copy(node.matrixWorld).invert());
    uniforms.uFrontDir.value.set(Math.sin(turn * DEG), 0, Math.cos(turn * DEG)).transformDirection(node.matrixWorld);
  };
  const previous = material.onBeforeCompile;
  material.onBeforeCompile = (shader, renderer) => {
    previous?.call(material, shader, renderer);
    update();
    Object.assign(shader.uniforms, uniforms);
    shader.vertexShader = shader.vertexShader
      .replace('#include <common>', '#include <common>\nvarying vec3 vFrontWorld;\nvarying vec3 vFrontNormal;')
      .replace('#include <project_vertex>', '#include <project_vertex>\nvFrontWorld = (modelMatrix * vec4(transformed, 1.0)).xyz;\nvFrontNormal = normalize(mat3(modelMatrix) * objectNormal);');
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <common>', '#include <common>\nvarying vec3 vFrontWorld;\nvarying vec3 vFrontNormal;\nuniform sampler2D uFrontMap;\nuniform mat4 uFrontMatrix;\nuniform vec3 uFrontDir;\nuniform float uFrontAll;')
      .replace('#include <color_fragment>', `#include <color_fragment>
  vec4 frontAt = uFrontMatrix * vec4(vFrontWorld, 1.0);
  float frontIn = step(0.0, frontAt.x) * step(frontAt.x, 1.0) * step(0.0, frontAt.y) * step(frontAt.y, 1.0);
  float frontFacing = max(uFrontAll, smoothstep(0.1, 0.5, dot(normalize(vFrontNormal), uFrontDir)));
  diffuseColor.rgb = mix(diffuseColor.rgb, texture2D(uFrontMap, clamp(frontAt.xy, 0.0, 1.0)).rgb, frontIn * frontFacing);`);
  };
  const key = material.customProgramCacheKey?.call(material) || '';
  material.customProgramCacheKey = () => `${key}|clay-front-picture`;  // uFrontAll is a uniform: one program for both
  material.userData.updateFront = update;
  return material;
}

// Geometry standing on its bottom centre, sized in metres.
function primitiveGeometry(type, size) {
  const {w, h, d} = size;
  let geometry;
  switch (type) {
    case 'cylinder': geometry = new THREE.CylinderGeometry(0.5, 0.5, 1, 40); geometry.scale(w, h, d); break;
    case 'sphere': geometry = new THREE.SphereGeometry(0.5, 32, 20); geometry.scale(w, h, d); break;
    case 'cone': geometry = new THREE.ConeGeometry(0.5, 1, 36); geometry.scale(w, h, d); break;
    case 'plane': geometry = new THREE.BoxGeometry(w, Math.max(0.005, Math.min(h, 0.05)), d); break;
    case 'stairs': return stairsGeometry(size);
    case 'gable': {  // v124: a triangle of wall (under a sloped roof): its base w wide on the floor line, its top h above, d thick
      const shape = new THREE.Shape([new THREE.Vector2(-w / 2, 0), new THREE.Vector2(w / 2, 0), new THREE.Vector2(0, h)]);
      geometry = new THREE.ExtrudeGeometry(shape, {depth: d, bevelEnabled: false});
      geometry.translate(0, 0, -d / 2);
      break;
    }
    case 'slope': {  // v124: the side wall under a one-slope roof: a right triangle, its high end at +x
      const shape = new THREE.Shape([new THREE.Vector2(-w / 2, 0), new THREE.Vector2(w / 2, 0), new THREE.Vector2(w / 2, h)]);
      geometry = new THREE.ExtrudeGeometry(shape, {depth: d, bevelEnabled: false});
      geometry.translate(0, 0, -d / 2);
      break;
    }
    default: geometry = new THREE.BoxGeometry(w, h, d);
  }
  geometry.computeBoundingBox();
  geometry.translate(0, -geometry.boundingBox.min.y, 0);
  return geometry;
}

// A flight of steps rising towards -Z, each about 17 cm high.
function stairsGeometry({w, h, d}) {
  const steps = Math.max(2, Math.round(h / 0.17));
  const rise = h / steps, run = d / steps;
  const parts = [];
  for (let index = 0; index < steps; index++) {
    const box = new THREE.BoxGeometry(w, rise * (index + 1), run);
    box.translate(0, rise * (index + 1) / 2, d / 2 - run * (index + 0.5));
    parts.push(box);
  }
  const merged = new THREE.BufferGeometry();
  const positions = [], normals = [], indices = [];
  let offset = 0;
  for (const part of parts) {
    const index = part.index.array;
    positions.push(...part.attributes.position.array);
    normals.push(...part.attributes.normal.array);
    for (const value of index) indices.push(value + offset);
    offset += part.attributes.position.count;
    part.dispose();
  }
  merged.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));
  merged.setAttribute('normal', new THREE.Float32BufferAttribute(normals, 3));
  merged.setIndex(indices);
  return merged;
}

// A name written on a flat card, for the spike marks and the placeholders of models still to make.
function labelTexture(text, color = '#2b2824', background = null) {
  const canvas = document.createElement('canvas');
  const context = canvas.getContext('2d');
  const font = '600 44px Bahnschrift, "DIN Alternate", "Arial Narrow", sans-serif';
  context.font = font;
  canvas.width = Math.ceil(context.measureText(text).width) + 40;
  canvas.height = 64;
  context.font = font;
  if (background) {
    context.fillStyle = background;
    context.fillRect(0, 0, canvas.width, canvas.height);
  }
  context.fillStyle = color;
  context.textBaseline = 'middle';
  context.fillText(text, 20, 34);
  const texture = new THREE.CanvasTexture(canvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  texture.anisotropy = 4;
  return {texture, aspect: canvas.width / canvas.height};
}

// The spike tape on the floor under a figure: a T of yellow tape with the character's name, as on a real stage.
function spikeMark(name) {
  const group = new THREE.Group();
  const tape = new THREE.MeshBasicMaterial({color: TAPE, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2});
  const bar = new THREE.Mesh(new THREE.PlaneGeometry(0.42, 0.05), tape);
  const stem = new THREE.Mesh(new THREE.PlaneGeometry(0.05, 0.26), tape);
  bar.rotation.x = stem.rotation.x = -Math.PI / 2;
  bar.position.set(0, 0.004, 0.2);
  stem.position.set(0, 0.004, 0.07);
  group.add(bar, stem);
  if (name) {
    const {texture, aspect} = labelTexture(name, '#2b2824', '#f2c230');
    const label = new THREE.Mesh(new THREE.PlaneGeometry(0.16 * aspect, 0.16), new THREE.MeshBasicMaterial({map: texture, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2}));
    label.rotation.x = -Math.PI / 2;
    label.position.set(0, 0.005, 0.38);
    group.add(label);
  }
  group.userData.helper = true;
  group.renderOrder = 2;
  return group;
}

const depthMaterial = new THREE.ShaderMaterial({
  clipping: true,  // the camera's cuts apply to the depth map too
  uniforms: {near: {value: 0.1}, far: {value: 50}, pointScale: {value: 500}, pointSize: {value: 0.03}},
  // Points of a scan are drawn as large as they are in the world, so that the surface they sample reads as one surface.
  vertexShader: '#include <clipping_planes_pars_vertex>\nuniform float pointScale; uniform float pointSize; varying float vDepth; void main(){ vec4 mvPosition = modelViewMatrix * vec4(position, 1.0); vDepth = -mvPosition.z; gl_Position = projectionMatrix * mvPosition; gl_PointSize = max(1.0, pointSize * pointScale / max(vDepth, 0.01));\n#include <clipping_planes_vertex>\n}',
  // Disparity (1 / distance) between the nearest and farthest point, white near: the convention of MiDaS and Depth Anything maps.
  fragmentShader: '#include <clipping_planes_pars_fragment>\nuniform float near; uniform float far; varying float vDepth; void main(){\n#include <clipping_planes_fragment>\nfloat z = max(vDepth, 0.001); float d = clamp((1.0 / z - 1.0 / far) / (1.0 / near - 1.0 / far), 0.0, 1.0); gl_FragColor = vec4(vec3(mix(2.0 / 255.0, 1.0, d)), 1.0); }',  // 0 is kept for empty pixels
});

// Distance from the camera packed into RGB (0 to 1000 m), to measure what the frame really sees and where its surfaces are.
const distanceMaterial = new THREE.ShaderMaterial({
  clipping: true,
  vertexShader: '#include <clipping_planes_pars_vertex>\nvarying float vDepth; void main(){ vec4 mvPosition = modelViewMatrix * vec4(position, 1.0); vDepth = -mvPosition.z; gl_Position = projectionMatrix * mvPosition; gl_PointSize = 3.0;\n#include <clipping_planes_vertex>\n}',
  fragmentShader: '#include <clipping_planes_pars_fragment>\nvarying float vDepth; void main(){\n#include <clipping_planes_fragment>\nfloat z = clamp(vDepth / 1000.0, 0.0, 0.999999); vec3 enc = fract(z * vec3(1.0, 255.0, 65025.0)); enc -= enc.yzz * vec3(1.0 / 255.0, 1.0 / 255.0, 0.0); gl_FragColor = vec4(enc, 1.0); }',
});

// Median filter of an 8-bit image over a (2r+1)² window, with a sliding histogram (Huang): each step adds and removes one column.
// Empty pixels (0) count, so a large hole stays a hole.
function median(values, width, height, radius) {
  const out = new Uint8Array(values.length);
  const histogram = new Uint32Array(256);
  const half = Math.floor((2 * radius + 1) ** 2 / 2);
  const at = (x, y) => values[Math.min(height - 1, Math.max(0, y)) * width + Math.min(width - 1, Math.max(0, x))];
  for (let y = 0; y < height; y++) {
    histogram.fill(0);
    for (let dy = -radius; dy <= radius; dy++) for (let dx = -radius; dx <= radius; dx++) histogram[at(dx, y + dy)]++;
    let level = 0, below = 0;
    while (below + histogram[level] <= half) { below += histogram[level]; level++; }
    for (let x = 0; x < width; x++) {
      out[y * width + x] = level;
      if (x === width - 1) break;
      for (let dy = -radius; dy <= radius; dy++) {
        const gone = at(x - radius, y + dy), come = at(x + radius + 1, y + dy);
        histogram[gone]--;
        if (gone < level) below--;
        histogram[come]++;
        if (come < level) below++;
      }
      while (below > half) { level--; below -= histogram[level]; }
      while (below + histogram[level] <= half) { below += histogram[level]; level++; }
    }
  }
  return out;
}

// Small gaps between the points of a scan read as "far away" in a depth map, which a depth ControlNet would follow. Each empty pixel
// takes the nearest depth around it, a few pixels at a time; large empty areas (sky, what the scan never saw) stay empty.
function fillHoles(source, width, height, passes = 6) {
  const canvas = document.createElement('canvas');
  canvas.width = width;
  canvas.height = height;
  const context = canvas.getContext('2d', {willReadFrequently: true});
  context.drawImage(source, 0, 0, width, height);
  const image = context.getImageData(0, 0, width, height);
  let values = new Uint8Array(width * height);
  for (let index = 0; index < values.length; index++) values[index] = image.data[index * 4];
  for (let pass = 0; pass < passes; pass++) {
    const next = values.slice();
    for (let y = 1; y < height - 1; y++) {
      for (let x = 1; x < width - 1; x++) {
        const index = y * width + x;
        if (values[index]) continue;
        let best = 0;
        for (const offset of [-1, 1, -width, width, -width - 1, -width + 1, width - 1, width + 1]) best = Math.max(best, values[index + offset]);
        next[index] = best;
      }
    }
    values = next;
  }
  values = median(values, width, height, 3);  // streaks and stray points of the scan, thinner than the window, go; edges stay
  for (let index = 0; index < values.length; index++) {
    image.data[index * 4] = image.data[index * 4 + 1] = image.data[index * 4 + 2] = values[index];
    image.data[index * 4 + 3] = 255;
  }
  context.putImageData(image, 0, 0);
  return canvas.toDataURL('image/png');
}

// v249 (the user: «I had to scale it up, it came out very small»): a model made from a photo can come with loose bits round it (crumbs
// of the background) or a flat plate under it (the shadow on the ground in the picture). It is stretched to fill its box, so those made
// the thing itself small. Kept: the triangles inside the box of most of its points (1% to 99%), and not the plate: a thin layer at the
// very bottom much wider than what stands on it.
export function trimStrays(root) {
  const meshes = [];
  root.traverse((child) => { if (child.isMesh && child.geometry?.attributes?.position) meshes.push(child); });
  // every triangle, in the model's space, and the piece it belongs to (points at the same place are one, across seams and meshes)
  const parts = [];  // union-find over welded points
  const find = (i) => { while (parts[i] !== i) { parts[i] = parts[parts[i]]; i = parts[i]; } return i; };
  const welded = new Map(), triangles = [];
  const v = new THREE.Vector3();
  const pointOf = (x, y, z) => {
    const key = `${Math.round(x * 1e4)},${Math.round(y * 1e4)},${Math.round(z * 1e4)}`;
    let id = welded.get(key);
    if (id === undefined) { id = parts.length; parts.push(id); welded.set(key, id); }
    return id;
  };
  const world = [];
  meshes.forEach((mesh, m) => {
    const position = mesh.geometry.attributes.position;
    const points = new Float32Array(position.count * 3), ids = new Int32Array(position.count);
    for (let i = 0; i < position.count; i++) {
      v.fromBufferAttribute(position, i).applyMatrix4(mesh.matrixWorld);
      points.set([v.x, v.y, v.z], i * 3);
      ids[i] = pointOf(v.x, v.y, v.z);
    }
    world.push(points);
    const index = mesh.geometry.index ? mesh.geometry.index.array : null;
    const count = index ? index.length : position.count;
    for (let i = 0; i + 2 < count; i += 3) {
      const t = index ? [index[i], index[i + 1], index[i + 2]] : [i, i + 1, i + 2];
      const [p, q, r] = t.map((k) => ids[k]);
      parts[find(p)] = find(q); parts[find(q)] = find(r);
      triangles.push([m, t[0], t[1], t[2], p]);
    }
  });
  if (triangles.length < 50) return;
  // the pieces: the largest is the thing; small ones away from it are crumbs of the background
  const sizes = new Map(), boxes = new Map();
  for (const triangle of triangles) {
    const piece = find(triangle[4]);
    triangle[4] = piece;
    sizes.set(piece, (sizes.get(piece) || 0) + 1);
    const box = boxes.get(piece) || boxes.set(piece, new THREE.Box3()).get(piece);
    const points = world[triangle[0]];
    box.expandByPoint(v.fromArray(points, triangle[1] * 3));
  }
  const main = [...sizes.entries()].sort((x, y) => y[1] - x[1])[0][0];
  const mainBox = boxes.get(main).clone();
  mainBox.expandByVector(mainBox.getSize(new THREE.Vector3()).multiplyScalar(0.05));
  const keepPiece = new Set([...sizes.keys()].filter((piece) => piece === main || sizes.get(piece) > triangles.length * 0.05 || mainBox.intersectsBox(boxes.get(piece))));
  // a plate under it: a thin layer at the very bottom much wider than what stands on it
  const xs = [], ys = [], zs = [];
  for (const triangle of triangles) {
    if (!keepPiece.has(triangle[4])) continue;
    const points = world[triangle[0]];
    xs.push(points[triangle[1] * 3]); ys.push(points[triangle[1] * 3 + 1]); zs.push(points[triangle[1] * 3 + 2]);
  }
  const at = (values, share) => { const sorted = Float32Array.from(values).sort(); return sorted[Math.min(sorted.length - 1, Math.floor(share * sorted.length))]; };
  const box = new THREE.Box3(new THREE.Vector3(-Infinity, -Infinity, -Infinity), new THREE.Vector3(Infinity, Infinity, Infinity));
  const bottom = at(ys, 0), top = at(ys, 1 - 1e-9);
  const floor = bottom + (top - bottom) * 0.04;
  const ax = [], az = [];
  xs.forEach((x, i) => { if (ys[i] > floor) { ax.push(x); az.push(zs[i]); } });
  if (ax.length > 50) {
    const area = (at(xs, 0.99) - at(xs, 0.01)) * (at(zs, 0.99) - at(zs, 0.01));
    const standing = [at(ax, 0.005), at(az, 0.005), at(ax, 0.995), at(az, 0.995)];
    if (area > 1.4 * (standing[2] - standing[0]) * (standing[3] - standing[1])) {
      const margin = 0.04 * Math.max(standing[2] - standing[0], standing[3] - standing[1]);
      box.min.x = standing[0] - margin; box.min.z = standing[1] - margin; box.max.x = standing[2] + margin; box.max.z = standing[3] + margin;
    }
  }
  const kept = meshes.map(() => []);
  const a = new THREE.Vector3(), b = new THREE.Vector3(), c = new THREE.Vector3();
  let left = 0;
  for (const [m, i, j, k, piece] of triangles) {
    if (!keepPiece.has(piece)) continue;
    const points = world[m];
    if (!box.containsPoint(a.fromArray(points, i * 3)) || !box.containsPoint(b.fromArray(points, j * 3)) || !box.containsPoint(c.fromArray(points, k * 3))) continue;
    kept[m].push(i, j, k);
    left++;
  }
  if (left === triangles.length || left < triangles.length * 0.3) return;  // nothing to take away, or too much: leave it as it is
  meshes.forEach((mesh, m) => {
    const geometry = mesh.geometry.clone();
    geometry.setIndex(kept[m]);
    mesh.geometry = geometry.toNonIndexed();  // only the points kept: its bounds are the thing's
    mesh.geometry.computeBoundingBox();
    mesh.geometry.computeBoundingSphere();
  });
}

export class Stage {
  constructor(host, callbacks) {
    this.host = host;
    this.callbacks = callbacks;
    this.objects = new Map();      // id -> {data, node, figure?}
    this.cameras = new Map();      // id -> {data, camera, helper, proxy}
    this.assetCache = new Map();   // src -> Promise<gltf scene>
    this.scanCache = new Map();    // src -> Promise<geometry>
    this.selection = null;         // {kind: 'object' | 'camera', id}
    this.poseJoint = null;
    this.poseMode = false;
    this.mode = 'translate';
    this.view = 'editor';
    this.clayScans = false;
    this.measuring = null;
    this.removing = null;  // a camera id: clicks through it take out what is clicked
    this.fileUrl = (src) => src;

    this.renderer = new THREE.WebGLRenderer({antialias: true});
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    this.renderer.shadowMap.enabled = true;
    this.renderer.shadowMap.type = THREE.PCFShadowMap;
    this.renderer.outputColorSpace = THREE.SRGBColorSpace;
    this.renderer.localClippingEnabled = true;  // a scan's ceiling can be hidden while editing
    host.appendChild(this.renderer.domElement);

    this.scene = new THREE.Scene();
    this.scene.background = new THREE.Color(SKY);
    this.projection = new Projection(this);
    this.textureCache = new Map();
    this.missingFiles = new Set();  // v92: pictures the server does not have: drawn without them, not black
    this.photoColors = true;
    this.content = new THREE.Group();
    this.helpers = new THREE.Group();
    this.scene.add(this.content, this.helpers);

    this.hemi = new THREE.HemisphereLight(0xf4f1ea, 0x6d675e, 1.35);
    this.sun = new THREE.DirectionalLight(0xffffff, 2.0);
    this.sun.castShadow = true;
    this.sun.shadow.mapSize.set(2048, 2048);
    this.sun.shadow.bias = -0.0004;
    this.sun.shadow.normalBias = 0.02;
    this.scene.add(this.hemi, this.sun, this.sun.target);

    this.ground = new THREE.Mesh(new THREE.PlaneGeometry(400, 400), clayMaterial(GROUND));
    this.ground.rotation.x = -Math.PI / 2;
    this.ground.receiveShadow = true;
    this.ground.userData.ground = true;
    this.scene.add(this.ground);

    this.grid = new THREE.GridHelper(40, 40, 0x8a857c, 0x9d988f);
    this.grid.position.y = 0.002;
    this.grid.material.transparent = true;
    this.grid.material.opacity = 0.55;
    this.helpers.add(this.grid);

    this.editorCamera = new THREE.PerspectiveCamera(45, 1, 0.05, 2000);
    this.editorCamera.position.set(7, 5, 9);
    this.orbit = new OrbitControls(this.editorCamera, this.renderer.domElement);
    this.orbit.target.set(0, 1, 0);
    this.orbit.enableDamping = false;
    this.orbit.addEventListener('change', () => this.requestRender());

    this.shotOrbit = null;  // orbit controls driving a shot camera while looking through it

    this.transform = new TransformControls(this.editorCamera, this.renderer.domElement);
    this.transform.addEventListener('dragging-changed', (event) => {
      this.orbit.enabled = !event.value;
      if (this.shotOrbit) this.shotOrbit.enabled = !event.value;
      if (event.value && this.selection?.kind === 'object' && !this.poseJoint) {
        // v98: where it stood before the first move or turn by hand, kept once, for «Back where it was»
        const data = this.lookup(this.selection)?.data;
        if (data && !data.home) data.home = {position: [...data.position], rotation: [...(data.rotation || [0, 0, 0])]};
      }
      if (!event.value && this.poseJoint) {  // v228: a dressed figure takes its body again in the new pose once the joint is let go
        const entry = this.lookup(this.selection);
        if (entry?.figure && (entry.data.human || entry.data.model)) this.rebuild(entry);
      }
      if (!event.value) this.callbacks.onCommit?.('transform');
    });
    this.transform.addEventListener('objectChange', () => this.writeBackTransform());
    this.transform.addEventListener('change', () => this.requestRender());
    this.scene.add(this.transform.getHelper());

    this.selectionBox = new THREE.Box3Helper(new THREE.Box3(), TAPE);
    this.selectionBox.visible = false;
    this.helpers.add(this.selectionBox);

    this.raycaster = new THREE.Raycaster();
    this.raycaster.params.Points.threshold = 0.05;
    this.pointer = new THREE.Vector2();
    this.frameRect = null;
    this.renderPending = false;

    let down = null;
    this.renderer.domElement.addEventListener('pointerdown', (event) => { down = [event.clientX, event.clientY]; });
    this.renderer.domElement.addEventListener('pointerup', (event) => {
      if (!down || Math.hypot(event.clientX - down[0], event.clientY - down[1]) > 4 || this.transform.dragging) return;
      this.handleClick(event);
    });
    new ResizeObserver(() => this.resize()).observe(host);
    this.resize();
  }

  // Rendering -------------------------------------------------------------------------------------------------------------------------------

  requestRender() {
    if (this.renderPending || this.filming) return;  // v312: while a shot is filmed its frames are the only drawing
    this.renderPending = true;
    requestAnimationFrame(() => {
      this.renderPending = false;
      this.render();
    });
  }

  resize() {
    if (this.filming) return;
    const {clientWidth: width, clientHeight: height} = this.host;
    if (!width || !height) return;
    this.renderer.setSize(width, height);
    this.editorCamera.aspect = width / height;
    this.editorCamera.updateProjectionMatrix();
    this.requestRender();
  }

  activeCamera() {
    const shot = this.view !== 'editor' && this.cameras.get(this.view);
    return shot ? shot.camera : this.editorCamera;
  }

  frameAspect() {
    return ASPECTS[this.aspect] || 16 / 9;
  }

  render() {
    if (this.filming) return;
    const {clientWidth: width, clientHeight: height} = this.host;
    const renderer = this.renderer;
    this.projection.update();
    const shot = this.view !== 'editor' && this.cameras.get(this.view);
    for (const entry of this.cameras.values()) {
      const selected = this.selection?.kind === 'camera' && this.selection.id === entry.data.id;
      // The camera "Free view" stands where the view was last captured from: drawn only when chosen in the list.
      // (v287: nor one standing where the shot camera is, which would fill its view from inside)
      const beside = shot && entry !== shot && entry.camera.position.distanceTo(shot.camera.position) < 0.5;
      entry.helper.visible = entry.proxy.visible = (!shot || entry !== shot) && !beside && (entry.data.id !== 'cam_free' || selected);
      // A camera's cuts as red sheets: only for the camera selected, in the free view (through a camera they would hide the set).
      for (const sheet of entry.cutSheets || []) sheet.visible = !shot && selected;
    }
    if (shot) {
      const aspect = ASPECTS[this.aspect] || 16 / 9;
      let frameWidth = width, frameHeight = width / aspect;
      if (frameHeight > height) { frameHeight = height; frameWidth = height * aspect; }
      const x = (width - frameWidth) / 2, y = (height - frameHeight) / 2;
      this.frameRect = {x, y, width: frameWidth, height: frameHeight};
      shot.camera.aspect = aspect;
      this.applyLens(shot);
      renderer.setScissorTest(true);
      renderer.setViewport(0, 0, width, height);
      renderer.setScissor(0, 0, width, height);
      renderer.setClearColor(0x1e1c19, 1);
      renderer.clear();
      renderer.setViewport(x, height - y - frameHeight, frameWidth, frameHeight);
      renderer.setScissor(x, height - y - frameHeight, frameWidth, frameHeight);
      this.grid.visible = false;
      renderer.clippingPlanes = this.cutPlanes(shot);
      this.syncSplatCuts(renderer.clippingPlanes);
      this.applySplatCleanup();
      const removed = this.removedNodes(shot);
      for (const node of removed) node.visible = false;
      const restorePlate = this.applyPlateBackground(shot);  // v287
      renderer.render(this.scene, shot.camera);
      restorePlate();
      for (const node of removed) node.visible = true;
      renderer.clippingPlanes = [];
      renderer.setScissorTest(false);
    } else {
      this.frameRect = null;
      this.grid.visible = true;
      renderer.setViewport(0, 0, width, height);
      this.syncSplatCuts([]);
      this.applySplatCleanup();
      // While editing, the floors above the one worked on and the rooms put away are not drawn (they are, through cameras and in frames).
      const away = this.editorHiddenNodes();
      for (const node of away) node.visible = false;
      renderer.clippingPlanes = this.editorClip || [];
      renderer.render(this.scene, this.editorCamera);
      renderer.clippingPlanes = [];
      for (const node of away) node.visible = true;
    }
    this.callbacks.onFrameRect?.(this.frameRect);
    // Spark sorts the splats for the new viewpoint in a worker: draw again until the sort has caught up.
    if (this.spark && (this.spark.sorting || this.spark.sortDirty)) setTimeout(() => this.requestRender(), 60);
  }

  // Building the document into clay --------------------------------------------------------------------------------------------------------

  load(scene) {
    this.document = scene;
    this.aspect = scene.aspect;
    for (const entry of this.objects.values()) this.disposeNode(entry.node);
    for (const entry of this.cameras.values()) this.removeCamera(entry);
    this.objects.clear();
    this.cameras.clear();
    for (const data of scene.objects) this.addObject(data);
    // Furniture turned a quarter looks for the nearest wall: built again now that every wall is in place.
    for (const entry of this.objects.values()) {
      const shape = ['box', 'asset'].includes(entry.data.type) && (!entry.data.src || entry.data.fit === 'stretch') ? shapeFor(entry.data) : '';
      if (shape && needsTurn(shape, entry.data.size)) this.rebuild(entry);
    }
    for (const data of scene.cameras) this.addCamera(data);
    this.applyLighting(scene.lighting);
    this.buildPlanSheets(scene.plan_sheets || []);
    if (this.view !== 'editor' && !this.cameras.has(this.view)) this.setView('editor');
    if (this.selection && !this.lookup(this.selection)) this.select(null);
    else this.refreshSelection();
    this.requestRender();
  }

  // A piece of furniture laid out the other way round is turned a quarter; its back goes to the side with the nearer wall (a sofa
  // along a side wall faces into the room), or to -X when no wall is near.
  furnitureTurn(data, shape) {
    if (!needsTurn(shape, data.size)) return 0;
    const matrix = new THREE.Matrix4().compose(new THREE.Vector3(...data.position),
      new THREE.Quaternion().setFromEuler(new THREE.Euler(...data.rotation.map((value) => value * DEG))), new THREE.Vector3(...(data.scale || [1, 1, 1])));
    const reach = data.size.w / 2 + 0.6, y = data.size.h / 2;
    const sides = [-1, 1].map((sign) => new THREE.Vector3(sign * reach, y, 0).applyMatrix4(matrix));
    let near = [Infinity, Infinity];
    for (const entry of this.objects.values()) {
      const other = entry.data;
      if (other.id === data.id || !['wall', 'box'].includes(other.type) || !other.size) continue;
      if (other.type === 'box' && (other.size.h < 1.5 || Math.min(other.size.w, other.size.d) > 0.4)) continue;  // walls only
      const box = new THREE.Box3().setFromObject(entry.node);
      if (box.isEmpty()) continue;
      near = near.map((value, index) => Math.min(value, box.distanceToPoint(sides[index])));
    }
    return near[1] < near[0] ? -90 : 90;
  }

  applyLighting(lighting = {}) {
    const azimuth = (lighting.sun_azimuth ?? 35) * DEG, elevation = (lighting.sun_elevation ?? 50) * DEG;
    const extent = Math.max(12, this.sceneRadius());
    this.sun.position.set(Math.sin(azimuth) * Math.cos(elevation), Math.sin(elevation), Math.cos(azimuth) * Math.cos(elevation)).multiplyScalar(extent * 2);
    const camera = this.sun.shadow.camera;
    camera.left = camera.bottom = -extent;
    camera.right = camera.top = extent;
    camera.far = extent * 5;
    camera.updateProjectionMatrix();
    this.ground.visible = lighting.ground !== false;
    // The clay in the colours of the room's photos, or all grey: every piece is built again when that changes.
    const colours = lighting.photo_colors !== false;
    if (colours !== this.photoColors) {
      this.photoColors = colours;
      for (const entry of this.objects.values()) this.rebuild(entry);
    }
    this.requestRender();
  }

  sceneRadius() {
    const box = new THREE.Box3();
    for (const entry of this.objects.values()) if (entry.data.type !== 'scan') box.expandByObject(entry.node);
    if (box.isEmpty()) return 10;
    return box.getSize(new THREE.Vector3()).length() / 2 + box.getCenter(new THREE.Vector3()).length();
  }

  addObject(data) {
    const node = new THREE.Group();
    node.userData.objectId = data.id;
    const entry = {data, node};
    this.objects.set(data.id, entry);
    this.content.add(node);
    this.buildContent(entry);
    this.placeNode(entry);
    return entry;
  }

  // Everything but the transform: when it changes, the object's content is built again.
  static signature(data) {
    const {position, rotation, scale, splat_cleanup, ...rest} = data;  // changes that need no rebuild (the ghost cleanup is a render setting)
    return JSON.stringify(rest);
  }

  updateObject(data, force = false) {
    const entry = this.objects.get(data.id);
    if (!entry) return this.addObject(data);
    entry.data = data;
    if (force || entry.signature !== Stage.signature(data)) this.rebuild(entry);
    this.placeNode(entry);
    this.refreshSelection();
    this.requestRender();
  }

  rebuild(entry) {
    const keepJoint = this.poseJoint;
    const attached = this.transform.object;
    if (attached && attached !== entry.node) {
      let node = attached;
      while (node && node !== entry.node) node = node.parent;
      if (node === entry.node) this.transform.detach();
    }
    for (const child of [...entry.node.children]) { entry.node.remove(child); this.disposeNode(child, false); }
    this.buildContent(entry);
    if (keepJoint && this.selection?.id === entry.data.id) { this.poseJoint = keepJoint; this.attachTransform(); }
  }

  removeObject(id) {
    const entry = this.objects.get(id);
    if (!entry) return;
    if (this.selection?.id === id) this.select(null);
    this.disposeNode(entry.node);
    this.objects.delete(id);
    this.requestRender();
  }

  // v227: an animated GLB (ActionMesh V2) in place of the mannequin, as tall as the figure at its first moment, standing on the floor at
  // the moment shown. Loaded for each figure (a skinned mesh cannot simply be cloned), turned by «Turn the character round».
  showMotion(entry, figure) {
    const {data, node} = entry;
    entry.ready = new GLTFLoader().loadAsync(this.fileUrl(data.animation)).then((gltf) => {
      if (this.objects.get(data.id) !== entry || entry.figure !== figure) return;
      const actor = gltf.scene;
      const clip = gltf.animations[0];
      const mixer = clip ? new THREE.AnimationMixer(actor) : null;
      if (mixer) { mixer.clipAction(clip).play(); mixer.setTime(0); }
      const turn = new THREE.Group();
      turn.add(actor);
      turn.rotation.y = (Number(data.model_turn) || 0) * DEG;
      turn.updateMatrixWorld(true);
      const first = new THREE.Box3().setFromObject(turn, true);
      const scale = (data.height || 1.75) / Math.max(first.max.y - first.min.y, 1e-4);
      const holder = new THREE.Group();
      holder.add(turn);
      holder.scale.setScalar(scale);
      if (mixer) mixer.setTime(Math.min(Number(data.moment) || 0, Math.max(clip.duration - 1e-3, 0)));
      holder.updateMatrixWorld(true);
      const now = new THREE.Box3().setFromObject(holder, true);
      const centre = first.getCenter(new THREE.Vector3()).multiplyScalar(scale);  // it walks away from where it started, not re-centred
      holder.position.set(-centre.x, -now.min.y + (data.lift || 0), -centre.z);
      actor.traverse((child) => {
        if (!child.isMesh) return;
        child.castShadow = child.receiveShadow = true;
        child.frustumCulled = false;  // a skinned mesh's box is the one of its rest pose
        child.userData.character = true;
        if (!this.photoColors) child.material = clayMaterial(CLAY, false);
        else for (const material of [child.material].flat()) { if (material) { material.metalness = 0; material.needsUpdate = true; } }
      });
      figure.body.traverse((child) => { if (child.isMesh && !child.userData.character) child.visible = false; });
      node.add(holder);
      this.requestRender();
    }).catch((error) => console.warn('Previs 3D: the motion could not be loaded', error));
  }

  placeNode({data, node}) {
    node.position.set(...data.position);
    node.rotation.set(...data.rotation.map((value) => value * DEG));
    node.scale.set(...(data.type === 'figure' ? [1, 1, 1] : data.scale));
    node.updateMatrixWorld(true);
  }

  buildContent(entry) {
    const {data, node} = entry;
    entry.figure = null;
    entry.ready = null;  // v312: a promise while its body, model or scan is loaded
    entry.signature = Stage.signature(data);
    if (data.type === 'figure') {
      const figure = buildFigure(data.height || 1.75, clayMaterial(CLAY, false), data.body || 'man');
      applyPose(figure, data.pose, data.joints || {}, data.lift || 0);
      node.add(figure.body, spikeMark(data.name));
      entry.figure = figure;
      if (data.animation) {  // v227: the figure moves like the subject of a video (ActionMesh V2): one moment of that motion
        this.showMotion(entry, figure);
        return;
      }
      if (data.human && !data.model) {  // v222: a real human body (MakeHuman's, CC0) on the mannequin's pose
        // v242: painted from a photo: its pictures loaded first (kept, like the meshes, once for every figure that uses them)
        const picture = (src) => {
          if (!src) return Promise.resolve(null);
          if (!this.assetCache.has(`texture:${src}`)) this.assetCache.set(`texture:${src}`, new THREE.TextureLoader().loadAsync(this.fileUrl(src)).then((texture) => {
            texture.colorSpace = THREE.SRGBColorSpace;
            return texture;
          }));
          return this.assetCache.get(`texture:${src}`).then((texture) => texture.clone());
        };
        const painted = data.skin?.photo && data.skin?.points ? data.skin : null;
        // v304: GNM's body (Google, Apache 2.0) when chosen: a face that takes the figure's expression, eyes, teeth and tongue
        const bodyFile = data.gnm ? '../assets/gnm.json' : '../assets/human.json';
        entry.ready = Promise.all([loadHuman(new URL(bodyFile, import.meta.url).href), picture(painted?.photo), picture(painted?.back)]).then(([human, front, back]) => {
          if (this.objects.get(data.id) !== entry || entry.figure !== figure) return;
          const skin = dressHuman(figure, human, {body: data.body || 'man', height: data.height || 1.75, pose: data.pose, joints: data.joints, lift: data.lift, shape: data.physique || {}, outfit: data.outfit || null, age: data.age || null, girl: !!data.girl, plain: !!data.plain,
            skin: painted, textures: front ? {front, back} : null, face: data.gnm ? (data.face_shape && Object.keys(data.face_shape).length ? data.face_shape : data.expression || null) : null});
          if (!this.photoColors) skin.traverse((child) => { if (child.isMesh) child.material = clayMaterial(CLAY, false); });
          this.requestRender();
        }).catch((error) => console.warn('Previs 3D: the human body could not be loaded', error));
      }
      if (data.model) {  // v216: a character made from photos, on the mannequin's skeleton
        const src = data.model;
        if (!this.assetCache.has(src)) this.assetCache.set(src, new GLTFLoader().loadAsync(this.fileUrl(src)).then((gltf) => gltf.scene));
        // v243: moved by the realistic body's skeleton (MakeHuman's skin weights) unless the figure asks for the old way
        entry.ready = Promise.all([this.assetCache.get(src), data.model_rig === 'guess' ? null : loadHuman(new URL('../assets/human.json', import.meta.url).href).catch(() => null)]).then(([model, human]) => {
          if (this.objects.get(data.id) !== entry || entry.figure !== figure) return;
          const options = {src, height: data.height || 1.75, body: data.body || 'man', turn: data.model_turn || 0, pose: data.pose, joints: data.joints, lift: data.lift, bound: data.model_pose || {}};
          if (human) dressCharacterHuman(figure, model, human, {...options, age: data.age || null, girl: !!data.girl});
          else dressFigure(figure, model, options);
          if (!this.photoColors) figure.body.traverse((child) => { if (child.userData.character) child.material = clayMaterial(CLAY, false); });
          this.requestRender();
        }).catch((error) => console.warn('Previs 3D: the character could not be loaded', error));
      }
      return;
    }
    if (data.type === 'asset') return this.buildAsset(entry);
    if (data.type === 'scan') return this.buildScan(entry);
    // A box named as a piece of furniture (or given a shape in the inspector) is drawn as that furniture, within the same size.
    const shape = data.type === 'box' ? shapeFor(data) : '';
    const turn = shape ? this.furnitureTurn(data, shape) : 0;
    const geometry = (shape && furnitureGeometry(shape, data.size, turn, {seats: seatsFor(data), style: data.style})) || primitiveGeometry(data.type, data.size);
    const mesh = new THREE.Mesh(geometry, this.frontMaterial(data, node, turn) || clayMaterial(this.colourOf(data)));
    if (mesh.material.userData.updateFront) mesh.onBeforeRender = mesh.material.userData.updateFront;
    mesh.castShadow = data.type !== 'plane';
    mesh.receiveShadow = true;
    node.add(mesh);
    this.addFace(node, data, shape, turn);
  }

  // v92: a picture of the scene as a texture, kept once. A file that is not there (deleted, or never made) left an empty texture, and an
  // empty texture is black: the front of the user's bedside table. Now it is drawn without it, and the inspector says so.
  // v255: the relief and roughness of a surface texture, made once from its picture (a flat normal until the picture has come)
  surfaceMapsOf(path) {
    const deep = this.reliefSource ? this.reliefSource(path) : '';  // v255: DeepBump's normal map, when chosen and downloaded
    const key = `maps:${deep ? 'deepbump' : 'simple'}:${path}`;
    if (!this.textureCache.has(key)) {
      const flat = (value) => {
        const texture = new THREE.DataTexture(new Uint8Array(value), 1, 1, THREE.RGBAFormat);
        texture.needsUpdate = true;
        return texture;
      };
      const maps = {normal: flat([128, 128, 255, 255]), rough: flat([224, 224, 224, 255])};
      this.textureCache.set(key, maps);
      const image = new Image();
      image.crossOrigin = 'anonymous';
      image.onload = () => {
        try {
          const made = surfaceMaps(image);
          for (const name of ['normal', 'rough']) {
            maps[name].dispose();  // made again at its new size on its next use
            maps[name].image = made[name].image;
            Object.assign(maps[name], {wrapS: THREE.RepeatWrapping, wrapT: THREE.RepeatWrapping, flipY: true, generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter});
            maps[name].needsUpdate = true;
          }
          this.requestRender();
        } catch (error) { console.warn(`[Previs 3D] No relief for ${path}: ${error.message}`); }
      };
      image.src = this.fileUrl(path);
      if (deep) {  // the relief from DeepBump instead (the roughness stays the picture's own); the simple one if it cannot
        const relief = new Image();
        relief.crossOrigin = 'anonymous';
        relief.onload = () => {
          image.onload = () => {
            try {
              const made = surfaceMaps(image);
              maps.rough.dispose();
              Object.assign(maps.rough, {image: made.rough.image, wrapS: THREE.RepeatWrapping, wrapT: THREE.RepeatWrapping, flipY: true, generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter});
              maps.rough.needsUpdate = true;
              this.requestRender();
            } catch { /* flat roughness */ }
          };
          if (image.complete && image.naturalWidth) image.onload();
          const texture = new THREE.Texture(relief);
          Object.assign(texture, {wrapS: THREE.RepeatWrapping, wrapT: THREE.RepeatWrapping, generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter});
          texture.needsUpdate = true;
          maps.normal.dispose();
          maps.normal = texture;
          for (const entry of this.objects.values()) if (entry.data.surface_texture === path) this.rebuild(entry);
          this.requestRender();
        };
        relief.onerror = () => console.warn(`[Previs 3D] DeepBump gave no relief for ${path}: the simple one stays`);
        relief.src = deep;
      }
    }
    return this.textureCache.get(key);
  }

  // v255: where DeepBump's relief of a texture comes from (null: the simple one, made here); every surface made again with it
  setReliefSource(source) {
    this.reliefSource = source;
    for (const entry of this.objects.values()) if (entry.data.surface_texture) this.rebuild(entry);
    this.requestRender();
  }

  sceneTexture(path, repeat = false) {
    if (this.missingFiles.has(path)) return null;
    const key = repeat ? `surface:${path}` : path;  // a repeated texture wraps differently
    if (!this.textureCache.has(key)) {
      const texture = new THREE.TextureLoader().load(this.fileUrl(path), () => this.requestRender(), undefined, () => {
        this.textureCache.delete(key);
        this.missingFiles.add(path);
        console.warn(`[Previs 3D] Missing picture: ${path}`);
        for (const entry of this.objects.values()) {
          const {look_image, image, surface_texture, texture: face} = entry.data;
          if ([look_image, image, surface_texture, face].includes(path)) this.rebuild(entry);
        }
        this.onMissing?.(path);
        this.requestRender();
      });
      texture.colorSpace = THREE.SRGBColorSpace;
      texture.anisotropy = 4;
      if (repeat) texture.wrapS = texture.wrapT = THREE.RepeatWrapping;
      this.textureCache.set(key, texture);
    }
    return this.textureCache.get(key);
  }

  // With the photos' colours, a thing that has its picture alone (and no face of its own, like a painting's canvas) wears it in front.
  frontMaterial(data, node, turn) {
    // v74: a mesh with no texture of its own wears the picture it was made from when it has no picture alone (marking it again in a
    // photo forgets the old picture alone: the user's bed went grey)
    let front = data.look_image || (data.type === 'asset' && data.fit === 'stretch' && /\.(png|jpe?g|webp)$/i.test(data.image || '') ? data.image : '');
    if (this.missingFiles.has(front)) front = '';
    const surface = this.missingFiles.has(data.surface_texture) ? '' : data.surface_texture;
    if (!this.photoColors || (data.texture && !this.missingFiles.has(data.texture)) || !(front || surface)) return null;
    const material = new THREE.MeshStandardMaterial({color: this.colourOf(data), roughness: 0.88, metalness: 0});
    if (surface) withSurfaceTexture(material, this.sceneTexture(surface, true), data.surface_tile, this.surfaceMapsOf(surface));  // v73: its material from a photo, all over it
    if (!front) return material;
    return withFrontPicture(material, this.sceneTexture(front), node, turn, data.size, !data.color && !surface);
  }

  // The colour a thing is drawn in: its colour from the room's photos when the set shows them, else clay.
  colourOf(data) {
    return this.photoColors && data.color ? data.color : data.type === 'plane' ? GROUND : CLAY;
  }

  // A flat thing's own picture, cut from a photo of the room, on its face (the canvas of a painting, a screen, a door's leaf).
  addFace(node, data, shape, turn = 0) {
    if (!this.photoColors || !data.texture || !shape || this.missingFiles.has(data.texture)) return;
    const face = faceFor(shape, data.size, data.style || {});
    if (!face || face.w < 0.02 || face.h < 0.02) return;
    const plane = new THREE.Mesh(new THREE.PlaneGeometry(face.w, face.h), new THREE.MeshStandardMaterial({map: this.sceneTexture(data.texture), roughness: 0.75, metalness: 0}));
    plane.position.set(face.x, face.y, face.z);
    if (turn) {
      plane.position.applyAxisAngle(new THREE.Vector3(0, 1, 0), turn * DEG);
      plane.rotation.y = turn * DEG;
    }
    plane.receiveShadow = true;
    node.add(plane);
  }

  buildAsset(entry) {
    const {data, node} = entry;
    const {w, h, d} = data.size;
    if (!data.src) {  // a described object waiting for its model: a dashed box with its name
      const shape = shapeFor(data);  // a car or a bed still to make is shown with its clay shape meanwhile
      const box = new THREE.Mesh((shape && furnitureGeometry(shape, data.size, this.furnitureTurn(data, shape), {seats: seatsFor(data), style: data.style})) || new THREE.BoxGeometry(w, h, d).translate(0, h / 2, 0),
        new THREE.MeshStandardMaterial({color: CLAY, transparent: true, opacity: 0.35, roughness: 1, depthWrite: false}));
      box.userData.placeholder = true;  // a solid clay block in captured frames
      box.castShadow = box.receiveShadow = true;
      const edges = new THREE.LineSegments(new THREE.EdgesGeometry(new THREE.BoxGeometry(w, h, d).translate(0, h / 2, 0)), new THREE.LineDashedMaterial({color: 0x2b2824, dashSize: 0.12, gapSize: 0.08}));
      edges.computeLineDistances();
      const {texture, aspect} = labelTexture(data.name, '#2b2824');
      const label = new THREE.Mesh(new THREE.PlaneGeometry(Math.min(w * 0.9, 0.3 * aspect), Math.min(w * 0.9, 0.3 * aspect) / aspect), new THREE.MeshBasicMaterial({map: texture, transparent: true, depthWrite: false}));
      label.position.set(0, h + 0.2, 0);
      label.userData.helper = true;
      label.onBeforeRender = (renderer, scene, camera) => label.quaternion.copy(camera.quaternion);
      node.add(box, edges, label);
      return;
    }
    const src = data.src;
    if (!this.assetCache.has(src)) {
      this.assetCache.set(src, new GLTFLoader().loadAsync(this.fileUrl(src)).then((gltf) => gltf.scene));
    }
    entry.ready = this.assetCache.get(src).then((model) => {
      if (this.objects.get(data.id) !== entry || entry.data.src !== src) return;
      const copy = model.clone(true);
      const roomShape = shapeFor({...data, src: ''});
      // A textured mesh (v48: SUPRA-Tex, Hunyuan3D Paint or TRELLIS.2 Texture) keeps its own materials with the photos' colours on:
      // the set, and so the capture, show the real thing. Otherwise clay, with its picture alone in front if it has one.
      let textured = false;
      copy.traverse((child) => { if (child.isMesh && [child.material].flat().some((entry) => entry?.map || entry?.vertexColors)) textured = true; });  // v225: SAM 3D Objects paints its vertices
      const keep = textured && this.photoColors;
      const material = keep ? null : this.frontMaterial(data, node, data.fit === 'stretch' && roomShape ? this.furnitureTurn(data, roomShape) : 0) || clayMaterial(this.colourOf(data));
      copy.traverse((child) => {
        if (child.isMesh) {
          if (!child.geometry.attributes.normal) child.geometry.computeVertexNormals();  // clay needs normals to catch the light
          if (keep) {
            // v97: a model's own materials, seen as they are in a photo. Many generated GLBs come out "metallic" (glTF's metallicFactor is 1
            // when the file does not say otherwise, and a texturer's metal map can be bright all over), and the set has no surroundings
            // for a metal to reflect: the user's textured sideboard was black. Furniture is matt here: no metal, never mirror-smooth.
            for (const entry of [child.material].flat()) {
              if (!entry || entry.userData.previsMatt) continue;
              if (entry.metalness > 0 || entry.metalnessMap) console.info(`[Previs 3D] ${data.name || data.id}: its model's material was metallic (${entry.metalness}${entry.metalnessMap ? ', with a map' : ''}); drawn matt`);
              entry.metalness = 0;
              entry.metalnessMap = null;
              if ('roughness' in entry) entry.roughness = Math.max(entry.roughness, 0.45);
              entry.userData.previsMatt = true;
              entry.needsUpdate = true;
            }
            child.castShadow = child.receiveShadow = true;
            return;
          }
          child.material = material;
          if (material.userData.updateFront) child.onBeforeRender = material.userData.updateFront;
          child.castShadow = child.receiveShadow = true;
        }
      });
      // A model made from a photo is turned like the clay shape it replaces (and by the quarter turns chosen in the inspector, for a
      // model that came out facing the wrong way), then stretched to fill its box exactly: the box is the measured layout.
      const shape = shapeFor({...data, src: ''});
      const turn = (data.fit === 'stretch' && shape ? this.furnitureTurn(data, shape) : 0) + (Number(data.model_turn) || 0);
      const turned = new THREE.Group();
      turned.add(copy);
      turned.rotation.y = turn * DEG;
      turned.updateMatrixWorld(true);
      if (data.fit === 'stretch') trimStrays(turned);  // v249: bits apart and a ground plate made the thing small inside its box
      // Fit the model inside its box: the largest uniform scale that keeps it within width, height and depth, standing on the floor.
      const bounds = new THREE.Box3().setFromObject(turned);
      const size = bounds.getSize(new THREE.Vector3());
      const scale = Math.min(w / Math.max(size.x, 1e-4), h / Math.max(size.y, 1e-4), d / Math.max(size.z, 1e-4));
      const holder = new THREE.Group();
      turned.position.sub(bounds.getCenter(new THREE.Vector3()).setY(bounds.min.y));
      holder.add(turned);
      if (data.fit === 'stretch') holder.scale.set(w / Math.max(size.x, 1e-4), h / Math.max(size.y, 1e-4), d / Math.max(size.z, 1e-4));
      else holder.scale.setScalar(scale);
      node.add(holder);
      this.refreshSelection();
      this.requestRender();
    }).catch((error) => this.callbacks.onError?.(t('Could not load the model of {name}: {error}', {name: data.name, error: error.message || error})));
  }

  buildScan(entry) {
    const {data, node} = entry;
    const src = data.src;
    if (!src) return;
    if (!this.scanCache.has(src)) this.scanCache.set(src, new PLYLoader().loadAsync(this.fileUrl(src)));
    entry.ready = this.scanCache.get(src).then((geometry) => {
      if (this.objects.get(data.id) !== entry || entry.data.src !== src) return;
      const coloured = geometry.hasAttribute('color') && !this.clayScans;
      const material = new THREE.PointsMaterial({size: data.point_size || 0.02, vertexColors: coloured, color: coloured ? 0xffffff : CLAY, sizeAttenuation: true});
      if (typeof data.clip_top === 'number') material.clippingPlanes = [new THREE.Plane(new THREE.Vector3(0, -1, 0), data.clip_top)];
      const points = new THREE.Points(geometry, material);
      node.add(points);
      if (data.splats && data.show_splats !== false && !this.clayScans) this.addSplats(entry, points);
      this.refreshSelection();
      this.requestRender();
    }).catch((error) => this.callbacks.onError?.(t('Could not load the scan {name}: {error}', {name: data.name, error: error.message || error})));
  }

  // Objects left out of the free view while editing a house: the floors above, the rooms put away (ids from the app).
  // v112: each storey's plan laid on its floor, like a sheet of paper, to see where one is while working. Among the helpers, so never in
  // a captured frame. Shown with the toolbar's «Plan» button; only the storey being worked on when one is chosen.
  buildPlanSheets(sheets) {
    for (const mesh of this.planSheets || []) { this.helpers.remove(mesh); mesh.geometry.dispose(); mesh.material.dispose(); }
    this.planSheets = sheets.map((sheet) => {
      const texture = this.sceneTexture(sheet.plan);
      const material = new THREE.MeshBasicMaterial({map: texture, transparent: true, opacity: 0.85, depthWrite: false, side: THREE.DoubleSide,
        polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2, toneMapped: false});
      const mesh = new THREE.Mesh(new THREE.PlaneGeometry(sheet.width, sheet.depth), material);
      mesh.rotation.x = -Math.PI / 2;
      mesh.position.set(sheet.x, sheet.elevation + 0.035, sheet.z);
      mesh.renderOrder = 2;
      mesh.userData.level = sheet.level;
      this.helpers.add(mesh);
      return mesh;
    });
    this.showPlanSheets(this.planSheetsOn ?? false, this.planSheetsLevel ?? 'all');
  }

  showPlanSheets(on, level = 'all') {
    this.planSheetsOn = on;
    this.planSheetsLevel = level;
    for (const mesh of this.planSheets || []) mesh.visible = on && (level === 'all' || mesh.userData.level === level);
    this.requestRender();
  }

  setEditorHidden(ids) {
    this.editorHidden = new Set(ids);
    if (this.selection?.kind === 'object' && this.editorHidden.has(this.selection.id) && this.view === 'editor') this.select(null);
    this.requestRender();
  }

  // "Only this room" cuts the free view at the room's walls (a little past them), so walls that run on along the neighbours stop there.
  setEditorClip(area) {
    const margin = 0.2;
    this.editorClip = area ? [
      new THREE.Plane(new THREE.Vector3(1, 0, 0), -(area.minX - margin)), new THREE.Plane(new THREE.Vector3(-1, 0, 0), area.maxX + margin),
      new THREE.Plane(new THREE.Vector3(0, 0, 1), -(area.minZ - margin)), new THREE.Plane(new THREE.Vector3(0, 0, -1), area.maxZ + margin),
    ] : null;
    this.requestRender();
  }

  // Footprints for "only this room": each object's box in world space, whatever is shown.
  boundsOf(id) {
    const node = this.objects.get(id)?.node;
    if (!node) return null;
    const box = new THREE.Box3().setFromObject(node);
    return box.isEmpty() ? null : box;
  }

  // Looks down into a box from above and to one side, as on a cut-away plan: the walls nearest the viewer hide nothing.
  focusBox(box) {
    if (!box || box.isEmpty() || this.view !== 'editor') return;
    const center = box.getCenter(new THREE.Vector3());
    const radius = Math.max(1.5, box.getSize(new THREE.Vector3()).length() / 2);
    this.orbit.target.copy(center);
    this.editorCamera.position.copy(center).add(new THREE.Vector3(0.3, 1, 0.55).normalize().multiplyScalar(radius / Math.sin(this.editorCamera.fov * DEG / 2) * 1.05));
    this.orbit.update();
    this.requestRender();
  }

  editorHiddenNodes() {
    const ids = new Set(this.editorHidden || []);
    // "Only this room": the walls between the viewer and the room's middle are lifted off, wherever the view goes.
    const position = this.editorCamera.position;
    for (const wall of this.editorCutaway || []) if ((position[wall.axis] - wall.at) * wall.side > 0) ids.add(wall.id);
    if (!ids.size) return [];
    return [...ids].map((id) => this.objects.get(id)?.node).filter((node) => node && node.visible);
  }

  setEditorCutaway(walls) {
    this.editorCutaway = walls || null;
    this.requestRender();
  }

  // Gaussian splats (Spark) ---------------------------------------------------------------------------------------------------------------
  //
  // A scan made with WorldMirror 2.0 also has Gaussian splats: seen from a new angle they look like a photo, where the points look like a
  // cloud of dots. The splats are what is seen and captured; the points stay, drawn invisibly, for everything that needs geometry: the
  // depth map, the figures' mask, the cuts, picking and measuring. Spark (World Labs, MIT) draws the splats inside the three.js scene and
  // is loaded only when a scan has splats.

  async ensureSpark() {
    if (this.spark) return this.spark;
    if (!this.sparkLoading) {
      this.sparkLoading = import('@sparkjsdev/spark').then((module) => {
        this.sparkModule = module;
        this.spark = new module.SparkRenderer({renderer: this.renderer});
        this.spark.userData.helper = false;
        this.scene.add(this.spark);
        // One edit hides the splats on the hidden side of every cut (and above a scan's ceiling while editing): planes as signed
        // distances, the splats' opacity multiplied by 0 where any of them is negative.
        this.splatEdit = new module.SplatEdit({rgbaBlendMode: module.SplatEditRgbaBlendMode.MULTIPLY, sdfSmooth: 0, softEdge: 0});
        this.scene.add(this.splatEdit);
        this.splatCutKey = '';
        return this.spark;
      });
    }
    return this.sparkLoading;
  }

  addSplats(entry, points) {
    const {data, node} = entry;
    this.ensureSpark().then(() => {
      if (this.objects.get(data.id) !== entry || !points.parent) return;
      const mesh = new this.sparkModule.SplatMesh({url: this.fileUrl(data.splats)});
      mesh.userData.splats = true;
      mesh.raycast = () => {};  // picking and measuring use the points
      node.add(mesh);
      entry.splats = mesh;
      // The points stay for geometry but draw nothing: no colour, no depth (renders with an override material still see them).
      points.material.colorWrite = false;
      points.material.depthWrite = false;
      points.userData.underSplats = true;
      Promise.resolve(mesh.initialized).then(() => this.requestRender());
    }).catch((error) => this.callbacks.onError?.(t('Could not show the splats of {name}: {error}', {name: data.name, error: error.message || error})));
  }

  splatMeshes() {
    const meshes = [];
    this.content.traverse((node) => { if (node.userData.splats) meshes.push(node); });
    return meshes;
  }

  // Hides the splats (and Spark) for renders that need only geometry: an override material cannot draw them. Returns the undo.
  hideSplats() {
    if (!this.spark) return () => {};
    const hidden = [this.spark, ...this.splatMeshes()].filter((node) => node.visible);
    for (const node of hidden) node.visible = false;
    return () => { for (const node of hidden) node.visible = true; };
  }

  // The splats' cuts for a view: the planes of the camera looked through (or captured from), plus each scan's ceiling while editing.
  syncSplatCuts(planes, ceilings = true) {
    if (!this.splatEdit) return;
    const all = [...planes];
    if (ceilings) {
      for (const object of this.objects.values()) {
        if (object.data.type === 'scan' && typeof object.data.clip_top === 'number') all.push(new THREE.Plane(new THREE.Vector3(0, -1, 0), object.data.clip_top));
      }
    }
    const key = all.map((plane) => [...plane.normal.toArray(), plane.constant].map((value) => value.toFixed(4)).join(',')).join(';');
    if (key === this.splatCutKey) return;
    this.splatCutKey = key;
    for (const sdf of [...this.splatEdit.children]) this.splatEdit.remove(sdf);
    const {SplatEditSdf, SplatEditSdfType} = this.sparkModule;
    for (const plane of all) {
      // Kept where n·x + c >= 0, as three.js clipping planes: the SDF's local z is n·x + c (origin on the plane, z along the normal).
      const sdf = new SplatEditSdf({type: SplatEditSdfType.PLANE, opacity: 0});
      sdf.position.copy(plane.normal).multiplyScalar(-plane.constant);
      sdf.quaternion.setFromUnitVectors(new THREE.Vector3(0, 0, 1), plane.normal.clone().normalize());
      this.splatEdit.add(sdf);
    }
    this.splatEdit.updateMatrixWorld(true);
  }

  // Faint splats are not drawn below a threshold (Spark's minAlpha): the scans' ghost cleanup, 0 to 1, maps to 0.002 (Spark's default)
  // up to 0.45 of opacity.
  applySplatCleanup() {
    if (!this.spark) return;
    const cleanup = Math.max(0, ...[...this.objects.values()].filter((entry) => entry.data.type === 'scan' && entry.splats).map((entry) => entry.data.splat_cleanup || 0));
    const minimum = 0.5 / 255 + cleanup * 0.45;
    if (this.spark.minAlpha !== minimum) {
      this.spark.minAlpha = minimum;
      if (this.spark.uniforms?.minAlpha) this.spark.uniforms.minAlpha.value = minimum;
    }
  }

  setClayScans(value) {
    this.clayScans = value;
    for (const entry of this.objects.values()) if (entry.data.type === 'scan') this.rebuild(entry);
    this.requestRender();
  }

  disposeNode(node, detach = true) {
    if (detach) node.parent?.remove(node);
    node.traverse((child) => {
      if (child.geometry && !child.userData.shared) child.geometry.dispose?.();
      for (const material of [child.material].flat()) if (material?.map) material.map.dispose();  // v234: a mesh may have several (the body and its eyes)
    });
  }

  // Cameras ---------------------------------------------------------------------------------------------------------------------------------

  addCamera(data) {
    const camera = new THREE.PerspectiveCamera(40, ASPECTS[this.aspect] || 16 / 9, 0.05, 2000);
    camera.filmGauge = 36;
    const outline = new THREE.PerspectiveCamera(40, camera.aspect, 0.15, 1.6);  // the frustum drawn in the view: a short one, not 2 km of lines
    outline.filmGauge = 36;
    const helper = new THREE.CameraHelper(outline);
    helper.userData.outline = outline;
    helper.userData.helper = true;
    const proxy = new THREE.Mesh(new THREE.BoxGeometry(0.22, 0.16, 0.3), new THREE.MeshBasicMaterial({color: 0x3a3631}));
    proxy.userData.cameraId = data.id;
    proxy.userData.helper = true;
    const lens = new THREE.Mesh(new THREE.CylinderGeometry(0.05, 0.07, 0.12, 16).rotateX(Math.PI / 2), new THREE.MeshBasicMaterial({color: 0xe0452f}));
    lens.position.z = -0.2;
    lens.userData.cameraId = data.id;
    proxy.add(lens);
    const entry = {data, camera, helper, proxy};
    this.cameras.set(data.id, entry);
    this.helpers.add(helper, proxy);
    this.placeCamera(entry);
    this.drawCut(entry);
    return entry;
  }

  // v66: a capture through a camera as it was when a frame was taken (from the frame's snapshot), with the set as it is now: the same
  // framing as the frame, with the pictures and colours given since. The camera is put in only for the capture.
  async captureAs(data) {
    const id = '__frame_camera__';
    this.addCamera({...data, id});
    try {
      return await this.capture(id);
    } finally {
      const entry = this.cameras.get(id);
      if (entry) { this.removeCamera(entry); this.cameras.delete(id); }
      this.requestRender();
    }
  }

  removeCamera(entry) {
    for (const sheet of entry.cutSheets || []) this.helpers.remove(sheet);
    this.helpers.remove(entry.helper, entry.proxy);
    entry.helper.dispose?.();
  }

  // The cuts of a camera, drawn as red sheets in the free view: where the set is cut away for that camera.
  drawCut(entry) {
    for (const sheet of entry.cutSheets || []) { this.helpers.remove(sheet); sheet.geometry.dispose(); }
    entry.cutSheets = [];
    (entry.data.cut_planes || []).forEach((data, index) => {
      const plane = this.cutPlanes(entry)[index];
      const width = data.width || 6;
      const sheet = new THREE.Mesh(new THREE.PlaneGeometry(width, 4), new THREE.MeshBasicMaterial({color: 0xe0452f, transparent: true, opacity: 0.18, side: THREE.DoubleSide, depthWrite: false}));
      sheet.add(new THREE.LineSegments(new THREE.EdgesGeometry(sheet.geometry), new THREE.LineBasicMaterial({color: 0xe0452f})));
      const point = plane.projectPoint(data.center ? new THREE.Vector3(...data.center) : entry.camera.position, new THREE.Vector3());
      if (Math.abs(plane.normal.y) < 0.7) point.y = 2;  // a wall's sheet from the floor up, 4 m high; a ceiling's stays at its height
      sheet.position.copy(point);
      sheet.lookAt(point.clone().add(plane.normal));
      sheet.userData.helper = true;
      entry.cutSheets.push(sheet);
      this.helpers.add(sheet);
    });
  }

  updateCamera(data) {
    const entry = this.cameras.get(data.id);
    if (!entry) return this.addCamera(data);
    entry.data = data;
    this.placeCamera(entry);
    this.drawCut(entry);
    if (this.shotOrbit && this.view === data.id) this.shotOrbit.target.set(...data.target);
    this.refreshSelection();
    this.requestRender();
  }

  deleteCamera(id) {
    const entry = this.cameras.get(id);
    if (!entry) return;
    if (this.view === id) this.setView('editor');
    if (this.selection?.id === id) this.select(null);
    this.removeCamera(entry);
    this.cameras.delete(id);
    this.requestRender();
  }

  // v287: a camera's picture as its frames' background (the photo's own camera, matched exactly). The 3D figures and things stand
  // over it; a Grog3D scan is drawn into the depth only, so it still hides what stands behind it but shows the photo; looked at closer by
  // a crop of the camera's view (setViewOffset), which keeps the perspective exact.
  plateTexture(src) {
    this.plateTextures = this.plateTextures || new Map();
    if (!this.plateTextures.has(src)) {
      const record = {texture: null};
      record.ready = new THREE.TextureLoader().loadAsync(this.fileUrl(src)).then((texture) => {
        texture.colorSpace = THREE.SRGBColorSpace;
        record.texture = texture;
        this.requestRender();
        return texture;
      }).catch(() => null);
      this.plateTextures.set(src, record);
    }
    return this.plateTextures.get(src);
  }

  plateZoom(data) {
    const zoom = Math.max(1, Math.min(8, Number(data.plate_zoom) || 1));
    const half = 0.5 / zoom;
    const cx = Math.min(1 - half, Math.max(half, Number(data.plate_cx ?? 0.5)));
    const cy = Math.min(1 - half, Math.max(half, Number(data.plate_cy ?? 0.5)));
    return {zoom, x0: cx - half, y0: cy - half};
  }

  applyPlateBackground(entry) {
    const data = entry?.data;
    if (!data?.plate || !data.plate_background) return () => {};
    const record = this.plateTexture(data.plate);
    const texture = record.texture;
    if (!texture?.image) return () => {};
    // the picture shown whole in the full frame (contain), then the part the zoom looks at
    const frameAspect = ASPECTS[this.aspect] || 16 / 9;
    const pictureAspect = texture.image.width / Math.max(1, texture.image.height);
    const width = pictureAspect >= frameAspect ? 1 : pictureAspect / frameAspect;
    const height = pictureAspect >= frameAspect ? frameAspect / pictureAspect : 1;
    const left = (1 - width) / 2, bottom = (1 - height) / 2;
    const {zoom, x0, y0} = this.plateZoom(data);
    const up0 = 1 - y0 - 1 / zoom;
    texture.matrixAutoUpdate = true;
    texture.center.set(0, 0);
    texture.rotation = 0;
    texture.repeat.set(1 / (zoom * width), 1 / (zoom * height));
    texture.offset.set((x0 - left) / width, (up0 - bottom) / height);
    texture.updateMatrix();
    const background = this.scene.background;
    this.scene.background = texture;
    // the scan drawn first, solid and into the depth only: what stands behind it fails the depth test and the photo shows there
    const muted = [], ordered = [];
    for (const object of this.objects.values()) {
      if (!object.data.scan_mesh) continue;
      object.node.traverse((child) => {
        if (!child.isMesh) return;
        ordered.push([child, child.renderOrder]);
        child.renderOrder = -1000;
        for (const material of [child.material].flat()) {
          if (!material || material.colorWrite === false) continue;
          muted.push([material, material.transparent, material.depthWrite, material.depthTest]);
          Object.assign(material, {colorWrite: false, transparent: false, depthWrite: true, depthTest: true});
        }
      });
    }
    return () => {
      this.scene.background = background;
      for (const [material, transparent, depthWrite, depthTest] of muted) Object.assign(material, {colorWrite: true, transparent, depthWrite, depthTest});
      for (const [child, order] of ordered) child.renderOrder = order;
    };
  }

  // v288: the point of the set seen at a spot of a camera's background photo (shares of the photo, from its top left): the ray from that
  // camera through the spot, onto the scan (or whatever else is there). null when nothing is hit.
  async pointOnPicture(cameraId, u, v) {
    const entry = this.cameras.get(cameraId);
    if (!entry?.data.plate) return null;
    const record = this.plateTexture(entry.data.plate);
    const texture = record.texture || await record.ready;
    if (!texture?.image) return null;
    const frameAspect = ASPECTS[this.aspect] || 16 / 9;
    const pictureAspect = texture.image.width / Math.max(1, texture.image.height);
    const width = pictureAspect >= frameAspect ? 1 : pictureAspect / frameAspect;
    const height = pictureAspect >= frameAspect ? frameAspect / pictureAspect : 1;
    const {zoom, x0, y0} = this.plateZoom(entry.data);
    const fx = ((1 - width) / 2 + u * width - x0) * zoom;  // across the camera's view (its zoomed crop)
    const fy = ((1 - height) / 2 + v * height - y0) * zoom;  // down it
    entry.camera.aspect = frameAspect;
    this.applyLens(entry);
    entry.camera.updateMatrixWorld(true);
    this.raycaster.setFromCamera(new THREE.Vector2(fx * 2 - 1, 1 - fy * 2), entry.camera);
    const owner = (object) => { let node = object; while (node && !node.userData.objectId) node = node.parent; return node?.userData.objectId; };
    const hit = this.raycaster.intersectObjects(this.content.children, true).find((found) => found.object.isMesh && !found.object.userData.helper);
    return hit ? {point: hit.point.toArray(), id: owner(hit.object) || null} : null;
  }

  applyLens(entry) {
    // The cut is the camera's near plane: walls and anything else nearer than it are not drawn, in the view and in captured frames.
    const cut = (entry.data.cut_planes || []).length ? 0 : Math.max(0, entry.data.cut || 0);
    entry.camera.near = Math.max(0.05, cut);
    entry.camera.far = Math.max(2000, cut + 100);
    entry.camera.setFocalLength(entry.data.lens);
    if (entry.data.plate && entry.data.plate_background && (Number(entry.data.plate_zoom) || 1) > 1) {  // v287: a crop of its view
      const {zoom, x0, y0} = this.plateZoom(entry.data);
      const full = 1000;
      const wide = full * (entry.camera.aspect || 1);
      entry.camera.setViewOffset(wide, full, x0 * wide, y0 * full, wide / zoom, full / zoom);
    } else if (entry.camera.view) entry.camera.clearViewOffset();
    entry.camera.updateProjectionMatrix();
    const outline = entry.helper.userData.outline;
    outline.near = Math.max(0.15, cut || this.cutDistance(entry) || 0);  // the drawn frustum starts where the cut is, so the cut can be seen
    outline.far = outline.near + 1.5;
    outline.aspect = entry.camera.aspect;
    outline.setFocalLength(entry.data.lens);
    outline.position.copy(entry.camera.position);
    outline.quaternion.copy(entry.camera.quaternion);
    outline.updateMatrixWorld(true);
    outline.updateProjectionMatrix();
    entry.helper.update();
  }

  placeCamera(entry) {
    const {data, camera, proxy} = entry;
    camera.aspect = ASPECTS[this.aspect] || 16 / 9;
    camera.position.set(...data.position);
    camera.up.set(0, 1, 0);
    camera.lookAt(...data.target);
    camera.rotateZ((data.roll || 0) * DEG);
    camera.updateMatrixWorld(true);
    this.applyLens(entry);
    proxy.position.copy(camera.position);
    proxy.quaternion.copy(camera.quaternion);
  }

  // The current view of the editor (or of the shot camera being looked through), as a camera's data.
  viewAsCamera() {
    const camera = this.activeCamera();
    const direction = camera.getWorldDirection(new THREE.Vector3());
    const target = this.view === 'editor' ? this.orbit.target.clone() : camera.position.clone().addScaledVector(direction, 5);
    // Looking straight down (a plan view), the turn of the picture rests on a sideways lean far too small to survive rounding: a shot
    // camera made from it would come out turned. Lean the target a little toward the top of the screen so it keeps the same turn.
    if (Math.abs(direction.y) > 0.97) {
      const up = new THREE.Vector3(0, 1, 0).applyQuaternion(camera.quaternion).setY(0);
      if (up.length() > 1e-6) target.addScaledVector(up.normalize(), Math.max(0.05, camera.position.distanceTo(target) * 0.04));
    }
    const lens = this.view === 'editor' ? Math.round(18 / Math.tan(camera.fov * DEG / 2) / Math.max(camera.aspect, 1) * 10) / 10 : this.cameras.get(this.view).data.lens;
    return {position: camera.position.toArray().map((value) => round(value)), target: target.toArray().map((value) => round(value)), lens: Math.max(8, lens)};
  }

  setView(view) {
    if (this.shotOrbit) { this.shotOrbit.dispose(); this.shotOrbit = null; }
    this.view = this.cameras.has(view) ? view : 'editor';
    const camera = this.activeCamera();
    this.transform.camera = camera;
    this.orbit.enabled = this.view === 'editor';
    if (this.view !== 'editor') {  // orbiting while looking through moves the shot camera itself
      const entry = this.cameras.get(this.view);
      this.shotOrbit = new OrbitControls(entry.camera, this.renderer.domElement);
      this.shotOrbit.target.set(...entry.data.target);
      // OrbitControls turns its camera to (0, 0, 0) when it is made: put the shot camera back on its own target (and roll) at once,
      // or looking through it, and capturing from it, would show another view than the one set.
      this.placeCamera(entry);
      this.shotOrbit.addEventListener('change', () => {
        entry.data.position = entry.camera.position.toArray().map((value) => round(value));
        entry.data.target = this.shotOrbit.target.toArray().map((value) => round(value));
        entry.proxy.position.copy(entry.camera.position);
        entry.proxy.quaternion.copy(entry.camera.quaternion);
        this.applyLens(entry);
        this.callbacks.onCameraMoved?.(entry.data);
        this.requestRender();
      });
      this.shotOrbit.addEventListener('end', () => this.callbacks.onCommit?.('camera'));
    }
    this.callbacks.onView?.(this.view);
    this.requestRender();
  }

  focusSelection() {
    const target = this.selectionBounds();
    if (!target || this.view !== 'editor') return;
    const center = target.getCenter(new THREE.Vector3());
    const radius = Math.max(0.8, target.getSize(new THREE.Vector3()).length() / 2);
    const direction = this.editorCamera.position.clone().sub(this.orbit.target).normalize();
    this.orbit.target.copy(center);
    this.editorCamera.position.copy(center).addScaledVector(direction, radius / Math.sin(this.editorCamera.fov * DEG / 2) * 1.2);
    this.orbit.update();
    this.requestRender();
  }

  frameAll() {
    // The action, not the ground: floors and scans can be far larger than what the shot is about.
    const box = new THREE.Box3();
    for (const entry of this.objects.values()) if (!['plane', 'scan'].includes(entry.data.type)) box.expandByObject(entry.node);
    if (box.isEmpty()) for (const entry of this.objects.values()) box.expandByObject(entry.node);
    if (box.isEmpty()) return;
    const center = box.getCenter(new THREE.Vector3());
    const radius = Math.min(150, box.getSize(new THREE.Vector3()).length() / 2);
    this.orbit.target.copy(center);
    this.editorCamera.position.copy(center).add(new THREE.Vector3(0.55, 0.45, 0.7).normalize().multiplyScalar(radius / Math.sin(this.editorCamera.fov * DEG / 2)));
    this.orbit.update();
    this.requestRender();
  }

  // Picking and editing ---------------------------------------------------------------------------------------------------------------------

  lookup(selection) {
    if (!selection) return null;
    return selection.kind === 'camera' ? this.cameras.get(selection.id) : this.objects.get(selection.id);
  }

  startPlacing(done) {  // v192: the next click on the scene gives the point clicked to done
    this.placing = done;
    this.renderer.domElement.style.cursor = done ? 'crosshair' : '';
  }

  handleClick(event) {
    const rect = this.renderer.domElement.getBoundingClientRect();
    const area = this.frameRect || {x: 0, y: 0, width: rect.width, height: rect.height};
    this.pointer.set(((event.clientX - rect.left - area.x) / area.width) * 2 - 1, -((event.clientY - rect.top - area.y) / area.height) * 2 + 1);
    this.raycaster.setFromCamera(this.pointer, this.activeCamera());
    const targets = [...this.content.children, ...[...this.cameras.values()].filter((entry) => entry.proxy.visible).map((entry) => entry.proxy)];
    if (this.measuring) targets.push(this.ground);
    const shot = this.view !== 'editor' && this.cameras.get(this.view);
    const kept = this.keptTest(shot);
    const away = !shot && this.editorHidden?.size ? this.editorHidden : null;
    const owner = (object) => { let node = object; while (node && !node.userData.objectId) node = node.parent; return node?.userData.objectId; };
    const hits = this.raycaster.intersectObjects(targets, true).filter((hit) => hit.object.visible && !(hit.object.userData.helper && !hit.object.userData.cameraId) && kept(hit)
      && !(away && away.has(owner(hit.object))));
    const hit = hits[0];
    if (this.removing) {
      if (shot && shot.data.id === this.removing) this.callbacks.onRemove?.(this.removalAt(shot, this.pointer.clone(), hit));
      return;
    }
    if (this.measuring) {
      if (hit) this.addMeasurePoint(hit.point);
      return;
    }
    if (this.placing) {  // v192: «a window goes here»: the point clicked on an object, handed over once
      const done = this.placing;
      if (!hit) return;
      this.placing = null;
      this.renderer.domElement.style.cursor = '';
      done({id: owner(hit.object), point: hit.point.toArray()});
      return;
    }
    if (!hit) return this.callbacks.onPick?.(null);
    if (hit.object.userData.cameraId) return this.callbacks.onPick?.({kind: 'camera', id: hit.object.userData.cameraId});
    let node = hit.object, joint = null;
    while (node && !node.userData.objectId) {
      if (!joint && node.userData.joint) joint = node.userData.joint;
      node = node.parent;
    }
    if (!node) return this.callbacks.onPick?.(null);
    const id = node.userData.objectId;
    const picked = this.objects.get(id)?.data;
    // v228: a figure dressed in a body (realistic, a character, a motion) hides the mannequin's pieces: the joint is the bone nearest to
    // where the body was clicked
    if (!joint && this.poseMode && this.selection?.id === id && hit.object.userData.character && this.objects.get(id)?.figure) {
      joint = this.nearestJoint(this.objects.get(id).figure, hit.point);
    }
    // A click on a large floor means "nothing": floors are picked from the list, so they are not dragged by accident.
    if (picked?.type === 'plane' && picked.size.w * picked.size.d * picked.scale[0] * picked.scale[2] > 60 && this.selection?.id !== id) return this.callbacks.onPick?.(null);
    if (this.poseMode && this.selection?.id === id && joint) {
      this.poseJoint = joint;
      this.attachTransform();
      this.callbacks.onJoint?.(joint);
      return;
    }
    this.callbacks.onPick?.({kind: 'object', id});
  }

  nearestJoint(figure, point) {
    const bones = {hips: 'spine', spine: 'chest', chest: 'neck', neck: 'head', head: null, l_shoulder: 'l_elbow', l_elbow: 'l_wrist', l_wrist: null,
      r_shoulder: 'r_elbow', r_elbow: 'r_wrist', r_wrist: null, l_hip: 'l_knee', l_knee: 'l_ankle', l_ankle: null, r_hip: 'r_knee', r_knee: 'r_ankle', r_ankle: null};
    const at = (name) => figure.joints[name].getWorldPosition(new THREE.Vector3());
    const reach = {head: [0, 0.2, 0], l_wrist: [0, -0.15, 0], r_wrist: [0, -0.15, 0], l_ankle: [0, -0.05, 0.12], r_ankle: [0, -0.05, 0.12]};
    let best = null, nearest = Infinity;
    const segment = new THREE.Line3(), closest = new THREE.Vector3();
    for (const [name, child] of Object.entries(bones)) {
      if (!figure.joints[name]) continue;
      const start = at(name);
      const end = child ? at(child) : figure.joints[name].localToWorld(new THREE.Vector3(...reach[name]));
      segment.set(start, end).closestPointToPoint(point, true, closest);
      const distance = closest.distanceTo(point);
      if (distance < nearest) { nearest = distance; best = name; }
    }
    return best;
  }

  select(selection) {
    this.selection = selection;
    this.poseJoint = null;
    this.attachTransform();
    this.refreshSelection();
    this.requestRender();
  }

  setPoseMode(value) {
    this.poseMode = value;
    this.poseJoint = value && this.selection ? this.poseJoint : null;
    this.attachTransform();
    this.requestRender();
  }

  setPoseJoint(joint) {
    this.poseJoint = joint;
    this.attachTransform();
    this.requestRender();
  }

  setMode(mode) {
    this.mode = mode;
    this.attachTransform();
  }

  setSnap(enabled) {
    this.transform.setTranslationSnap(enabled ? 0.1 : null);
    this.transform.setRotationSnap(enabled ? 15 * DEG : null);
    this.transform.setScaleSnap(enabled ? 0.1 : null);
  }

  attachTransform() {
    this.transform.detach();
    this.transform.size = 1;
    const entry = this.lookup(this.selection);
    if (!entry || this.measuring) return;
    if (this.selection.kind === 'camera') {
      if (this.view === this.selection.id) return;
      this.transform.setMode('translate');
      this.transform.setSpace('world');
      this.transform.attach(entry.proxy);
      return;
    }
    if (entry.data.locked) return;
    if (entry.data.type === 'figure' && this.poseMode && this.poseJoint && entry.figure) {
      this.transform.setMode('rotate');
      this.transform.setSpace('local');
      this.transform.size = 0.55;  // a joint is small: smaller rings keep the figure visible
      this.transform.attach(entry.figure.joints[this.poseJoint]);
      return;
    }
    const mode = entry.data.type === 'figure' && this.mode === 'scale' ? 'translate' : this.mode;
    this.transform.setMode(mode);
    this.transform.setSpace(mode === 'translate' ? 'world' : 'local');
    this.transform.attach(entry.node);
  }

  writeBackTransform() {
    const entry = this.lookup(this.selection);
    if (!entry) return;
    if (this.selection.kind === 'camera') {
      const offset = entry.proxy.position.clone().sub(entry.camera.position);
      entry.data.position = entry.proxy.position.toArray().map((value) => round(value));
      entry.data.target = new THREE.Vector3(...entry.data.target).add(offset).toArray().map((value) => round(value));
      this.placeCamera(entry);
      this.callbacks.onCameraMoved?.(entry.data);
    } else if (this.transform.object !== entry.node && this.poseJoint) {
      // v243: no further than a body can turn it: the joint stops at its limit while it is dragged
      const node = entry.figure.joints[this.poseJoint];
      const held = clampJoint(this.poseJoint, jointRotation(node));
      node.rotation.set(held[0] * Math.PI / 180, held[1] * Math.PI / 180, held[2] * Math.PI / 180);
      const joints = {...(entry.data.joints || {}), [this.poseJoint]: held};
      entry.data.joints = joints;
      ground(entry.figure.body, entry.data.lift || 0);
      if (entry.data.human || entry.data.model) {
        // v228: while the joint is dragged, the mannequin shows the pose (the body is made again when it is let go): rebuilding it at
        // every move took the joint away from under the mouse, and the joint could not be turned
        entry.figure.body.traverse((child) => { if (child.isMesh) child.visible = !child.userData.character; });
        if (!this.transform.dragging) this.rebuild(entry);
      }
      else entry.signature = Stage.signature(entry.data);  // the joint is already where the user put it: nothing to rebuild
      this.callbacks.onObjectChanged?.(entry.data);
    } else {
      const node = entry.node;
      entry.data.position = node.position.toArray().map((value) => round(value));
      entry.data.rotation = [node.rotation.x, node.rotation.y, node.rotation.z].map((value) => round(value / DEG, 1));
      if (entry.data.type !== 'figure') entry.data.scale = node.scale.toArray().map((value) => round(Math.max(0.001, value)));
      this.callbacks.onObjectChanged?.(entry.data);
    }
    this.refreshSelection();
  }



  selectionBounds() {
    const entry = this.lookup(this.selection);
    if (!entry) return null;
    const node = this.selection.kind === 'camera' ? entry.proxy : entry.node;
    const box = new THREE.Box3();
    node.traverse((child) => {
      if ((child.isMesh || child.isPoints) && !child.userData.helper) box.expandByObject(child, true);
    });
    return box.isEmpty() ? new THREE.Box3().setFromObject(node) : box;
  }

  refreshSelection() {
    const box = this.selection && this.selection.kind === 'object' ? this.selectionBounds() : null;
    this.selectionBox.visible = Boolean(box && !box.isEmpty());
    if (this.selectionBox.visible) this.selectionBox.box.copy(box);
    this.requestRender();
  }

  // Measuring: two clicks give a distance, the app can scale a scan or a model to make it right ----------------------------------------

  startMeasure() {
    this.measuring = {points: []};
    this.transform.detach();
    this.clearMeasureLine();
  }

  stopMeasure() {
    this.measuring = null;
    this.clearMeasureLine();
    this.attachTransform();
    this.requestRender();
  }

  clearMeasureLine() {
    if (this.measureLine) { this.helpers.remove(this.measureLine); this.measureLine.geometry.dispose(); this.measureLine = null; }
  }

  addMeasurePoint(point) {
    const points = this.measuring.points;
    if (points.length === 2) points.length = 0;
    points.push(point.clone());
    this.clearMeasureLine();
    const geometry = new THREE.BufferGeometry().setFromPoints(points.length === 1 ? [points[0], points[0].clone().add(new THREE.Vector3(0, 0.3, 0))] : points);
    this.measureLine = new THREE.Line(geometry, new THREE.LineBasicMaterial({color: TAPE, depthTest: false}));
    this.measureLine.renderOrder = 10;
    this.helpers.add(this.measureLine);
    this.callbacks.onMeasure?.(points.length === 2 ? points[0].distanceTo(points[1]) : null);
    this.requestRender();
  }

  // A camera's cuts as three.js planes: what lies on the camera's side of any of them is clipped (each keeps n·x + constant >= 0).
  cutPlanes(entry) {
    return (entry?.data.cut_planes || []).map((plane) => new THREE.Plane(new THREE.Vector3(...plane.normal), plane.constant));
  }

  // How far the first cut is in front of the camera, along its normal (0 when there is none).
  cutDistance(entry) {
    const plane = this.cutPlanes(entry)[0];
    return plane ? Math.max(0, -plane.distanceToPoint(entry.camera.position)) : 0;
  }

  // A cut plane at a distance in front of a camera, facing the way it looks (level, as walls are, unless it looks steeply down).
  planeInFront(cameraId, distance) {
    const entry = this.cameras.get(cameraId);
    if (!entry) return null;
    const forward = entry.camera.getWorldDirection(new THREE.Vector3());
    const normal = forward.clone().setY(0);
    if (normal.length() < 0.3) normal.copy(forward);
    normal.normalize();
    const point = entry.camera.position.clone().addScaledVector(normal, distance);
    return {normal: normal.toArray().map((value) => Math.round(value * 1e6) / 1e6), constant: Math.round(-normal.dot(point) * 1e4) / 1e4};
  }

  // Taking things out of a camera's view -----------------------------------------------------------------------------------------------------
  //
  // Whatever stands between a camera and what it looks at ("Looks at") can be taken out of its view, in any room: walls of any shape,
  // a corner, a partition, a wardrobe, a shower screen, a ceiling seen from above. A clay object is simply hidden for that camera; a scan
  // (or an imported model of a whole room) cannot be taken apart, so it is cut by planes laid along the surfaces in the way.

  // The nodes a camera leaves out of its view.
  removedNodes(entry) {
    return (entry?.data.hide_objects || []).map((id) => this.objects.get(id)?.node).filter((node) => node && node.visible);
  }

  // Whether a ray hit survives a camera's cuts and removals (always true in the free view).
  keptTest(entry) {
    if (!entry) return () => true;
    const planes = this.cutPlanes(entry);
    const removed = new Set(entry.data.hide_objects || []);
    return (hit) => {
      if (planes.some((plane) => plane.distanceToPoint(hit.point) < 0)) return false;
      let node = hit.object;
      while (node && !node.userData.objectId) node = node.parent;
      return !(node && removed.has(node.userData.objectId));
    };
  }

  // The camera as the frame sees it (the scene's aspect), with a chosen near distance.
  frameCamera(entry, near = 0.05) {
    const camera = entry.camera.clone();
    camera.aspect = ASPECTS[this.aspect] || 16 / 9;
    camera.near = near;
    camera.far = 2000;
    camera.setFocalLength(entry.data.lens);
    camera.updateProjectionMatrix();
    camera.updateMatrixWorld(true);
    return camera;
  }

  // Runs a render with only the set showing: no helpers, grid or endless floor, nothing hidden in frames or taken out by the camera.
  withSetOnly(entry, run) {
    const hidden = [];
    const hide = (node) => { if (node.visible) { node.visible = false; hidden.push(node); } };
    hide(this.helpers);
    hide(this.transform.getHelper());
    hide(this.grid);
    hide(this.ground);
    this.content.traverse((node) => { if (node.userData.helper) hide(node); });
    for (const object of this.objects.values()) if (object.data.hidden_in_frames) hide(object.node);
    for (const node of this.removedNodes(entry)) hide(node);
    const showSplats = this.hideSplats();
    try { return run(); } finally { showSplats(); for (const node of hidden) node.visible = true; }
  }

  // Where the surfaces the camera sees are, one world point per pixel of a small render (the cuts given apply). Pixels showing nothing
  // are left out. `near` skips everything closer than that distance (to see what lies behind).
  surfacePoints(entry, planes, near = 0.05, width = 192) {
    const camera = this.frameCamera(entry, near);
    const height = Math.max(8, Math.round(width / camera.aspect));
    const target = new THREE.WebGLRenderTarget(width, height);
    const renderer = this.renderer;
    const pixels = new Uint8Array(width * height * 4);
    this.withSetOnly(entry, () => {
      const background = this.scene.background;
      const clear = renderer.getClearColor(new THREE.Color()), alpha = renderer.getClearAlpha();
      const local = renderer.localClippingEnabled;
      this.scene.background = null;
      this.scene.overrideMaterial = distanceMaterial;
      renderer.localClippingEnabled = false;
      renderer.clippingPlanes = planes;
      renderer.setRenderTarget(target);
      renderer.setClearColor(0x000000, 0);
      renderer.clear();
      renderer.render(this.scene, camera);
      renderer.readRenderTargetPixels(target, 0, 0, width, height, pixels);
      renderer.setRenderTarget(null);
      renderer.setClearColor(clear, alpha);
      renderer.clippingPlanes = [];
      renderer.localClippingEnabled = local;
      this.scene.overrideMaterial = null;
      this.scene.background = background;
    });
    target.dispose();
    const forward = camera.getWorldDirection(new THREE.Vector3());
    const points = [];
    const ray = new THREE.Vector3();
    for (let row = 0; row < height; row++) {
      for (let column = 0; column < width; column++) {
        const index = (row * width + column) * 4;
        if (pixels[index + 3] === 0) continue;
        const depth = (pixels[index] / 255 + pixels[index + 1] / 65025 + pixels[index + 2] / 16581375) * 1000;
        ray.set((column + 0.5) / width * 2 - 1, (row + 0.5) / height * 2 - 1, 0.5).unproject(camera).sub(camera.position).normalize();
        const point = camera.position.clone().addScaledVector(ray, depth / Math.max(0.05, ray.dot(forward)));
        point.depth = depth;
        point.u = (column + 0.5) / width;
        point.v = (row + 0.5) / height;
        points.push(point);
      }
    }
    points.total = width * height;
    return points;
  }

  // How far in front of the camera what it looks at begins: everything nearer is "in the way". The point it looks at is taken as the
  // middle of the subject, give or take a metre (or a fifth of the distance, for a camera far away).
  subjectDistance(entry) {
    const forward = entry.camera.getWorldDirection(new THREE.Vector3());
    const along = new THREE.Vector3(...entry.data.target).sub(entry.camera.position).dot(forward);
    return Math.max(0.4, along - Math.max(1.0, along * 0.2));
  }

  // A plane through 3D points by principal components: {normal, centre} (the normal is the direction of least spread).
  static fitPlane(points) {
    const centre = points.reduce((sum, point) => sum.add(point), new THREE.Vector3()).divideScalar(points.length);
    const m = [[0, 0, 0], [0, 0, 0], [0, 0, 0]];
    for (const point of points) {
      const d = [point.x - centre.x, point.y - centre.y, point.z - centre.z];
      for (let i = 0; i < 3; i++) for (let j = 0; j < 3; j++) m[i][j] += d[i] * d[j];
    }
    // The smallest eigenvector: power iteration on (trace·I − M), whose largest eigenvalue it is.
    const trace = m[0][0] + m[1][1] + m[2][2];
    let v = new THREE.Vector3(0.3, 0.5, 0.8);
    for (let step = 0; step < 60; step++) {
      const next = new THREE.Vector3(
        trace * v.x - (m[0][0] * v.x + m[0][1] * v.y + m[0][2] * v.z),
        trace * v.y - (m[1][0] * v.x + m[1][1] * v.y + m[1][2] * v.z),
        trace * v.z - (m[2][0] * v.x + m[2][1] * v.y + m[2][2] * v.z));
      if (next.length() < 1e-12) break;
      v = next.normalize();
    }
    return {normal: v, centre};
  }

  // A cut plane, as stored: through a surface (normal, centre), moved `margin` past it, the camera on the clipped side.
  cutAlong(entry, normal, centre, margin, spread = 3) {
    const n = normal.clone().normalize();
    if (n.dot(entry.camera.position.clone().sub(centre)) > 0) n.negate();
    const point = centre.clone().addScaledVector(n, margin);
    const round = (value, digits) => Math.round(value * 10 ** digits) / 10 ** digits;
    return {normal: n.toArray().map((value) => round(value, 6)), constant: round(-n.dot(point), 4),
      center: point.toArray().map((value) => round(value, 3)), width: round(Math.min(50, Math.max(2, spread * 2 + 1)), 1)};
  }

  // Clay objects in the way: hit before the subject over a fair share of the frame, standing tall (or walls), and not holding the
  // point the camera looks at (a whole room imported as one model holds it, and is cut by planes instead).
  objectsInTheWay(entry, subject) {
    const camera = this.frameCamera(entry);
    const forward = camera.getWorldDirection(new THREE.Vector3());
    const look = new THREE.Vector3(...entry.data.target);
    const candidates = [];
    for (const object of this.objects.values()) {
      const data = object.data;
      if (['scan', 'figure', 'plane'].includes(data.type) || data.hidden_in_frames || (entry.data.hide_objects || []).includes(data.id)) continue;
      const box = new THREE.Box3().setFromObject(object.node);
      if (box.isEmpty() || box.clone().expandByScalar(0.2).containsPoint(look)) continue;
      if (data.type !== 'wall' && box.max.y - box.min.y < 1.0) continue;  // low furniture is part of the room, not in the way
      candidates.push(object);
    }
    if (!candidates.length) return [];
    const raycaster = new THREE.Raycaster();
    const counts = new Map();
    const columns = 32, rows = 18;
    const kept = this.keptTest(entry);
    for (let row = 0; row < rows; row++) {
      for (let column = 0; column < columns; column++) {
        raycaster.setFromCamera(new THREE.Vector2((column + 0.5) / columns * 2 - 1, (row + 0.5) / rows * 2 - 1), camera);
        const hit = raycaster.intersectObjects(candidates.map((object) => object.node), true).find((item) => item.object.visible && kept(item));
        if (!hit || hit.point.clone().sub(camera.position).dot(forward) >= subject) continue;
        let node = hit.object;
        while (node && !node.userData.objectId) node = node.parent;
        if (node) counts.set(node.userData.objectId, (counts.get(node.userData.objectId) || 0) + 1);
      }
    }
    return [...counts].filter(([, count]) => count >= columns * rows * 0.02).map(([id]) => id);
  }

  // Everything in the way of a camera, found automatically: {hide: [object ids], planes: [cut planes]}. Existing removals are kept.
  // Clay objects in the way are hidden first; then, for scans and models, the surfaces still seen before the subject are fitted with
  // planes, one at a time (RANSAC), each laid a little past its surface. A plane is only kept when it removes nothing of the subject:
  // the floor in front, a bed's edge or the far walls are never cut. Walls must stand at least a metre tall in view; a horizontal
  // plane is only a ceiling seen from above. Cutting one surface can reveal another behind it (a wall scanned from both sides), so
  // the search is repeated on what remains.
  clearView(cameraId, margin = 0.12) {
    const entry = this.cameras.get(cameraId);
    if (!entry) return {hide: [], planes: []};
    const subject = this.subjectDistance(entry);
    const hide = this.objectsInTheWay(entry, subject);
    const work = {data: {...entry.data, hide_objects: [...(entry.data.hide_objects || []), ...hide]}, camera: entry.camera};
    const planes = this.cutPlanes(entry);
    const found = [];
    const look = new THREE.Vector3(...entry.data.target);
    let subjectPoints = this.surfacePoints(work, [], subject);
    if (subjectPoints.length > 5000) subjectPoints = subjectPoints.filter((_, index) => index % Math.ceil(subjectPoints.length / 5000) === 0);
    const random = (() => { let seed = 12345; return () => (seed = (seed * 16807) % 2147483647) / 2147483647; })();  // the same answer every time
    for (let round = 0; round < 6; round++) {
      const visible = this.surfacePoints(work, planes);
      // What is seen before the subject, without the floor (the set's floor is at 0: a scan is stood on it): the floor in front is
      // never in the way, and a strip of it would line up with anything.
      const near = visible.filter((point) => point.depth < subject && point.y > 0.12);
      const minimum = Math.max(40, visible.total * 0.02);
      if (near.length < minimum) break;
      const sample = near.length > 2500 ? near.filter((_, index) => index % Math.ceil(near.length / 2500) === 0) : near;
      const scale = near.length / sample.length;
      const tolerance = 0.07;
      const candidates = [];
      for (let attempt = 0; attempt < 500; attempt++) {
        const a = sample[Math.floor(random() * sample.length)], b = sample[Math.floor(random() * sample.length)], c = sample[Math.floor(random() * sample.length)];
        const normal = b.clone().sub(a).cross(c.clone().sub(a));
        if (normal.length() < 1e-4) continue;
        normal.normalize();
        const wall = Math.abs(normal.y) < 0.3, ceiling = Math.abs(normal.y) > 0.9 && a.y > look.y + 0.8;
        if (!wall && !ceiling) continue;
        const constant = -normal.dot(a);
        let count = 0;
        for (const point of sample) if (Math.abs(normal.dot(point) + constant) < tolerance) count++;
        if (count * scale >= minimum) candidates.push({normal, constant, count});
      }
      candidates.sort((x, y) => y.count - x.count);
      let accepted = null;
      for (const candidate of candidates.slice(0, 25)) {
        let inliers = near.filter((point) => Math.abs(candidate.normal.dot(point) + candidate.constant) < tolerance * 1.5);
        if (inliers.length < minimum) continue;
        const fitted = Stage.fitPlane(inliers);
        const wall = Math.abs(fitted.normal.y) < 0.35;
        if (wall) {
          fitted.normal.y = 0;  // walls stand upright
          fitted.normal.normalize();
          const heights = inliers.map((point) => point.y).sort((x, y) => x - y);
          const at = (share) => heights[Math.floor(heights.length * share)];
          // Too low to be in the way, or a strip of floor with a few points of something else: a wall's points cover its height.
          if (at(0.95) - at(0.05) < 0.9 || at(0.75) - at(0.25) < 0.45) continue;
        } else if (Math.abs(fitted.normal.y) < 0.85) continue;
        // The surface itself, wherever it goes on (the far end of a side wall), is not "the subject".
        const surface = new THREE.Plane().setFromNormalAndCoplanarPoint(fitted.normal, fitted.centre);
        const side = surface.distanceToPoint(entry.camera.position) < 0 ? -1 : 1;  // the camera's side of the surface
        const lost = subjectPoints.filter((point) => { const d = surface.distanceToPoint(point) * side; return d > 0.3; }).length;  // in front of the surface, on the camera's side
        const lookSide = surface.distanceToPoint(look) * side;
        if (lookSide > -margin - 0.2 || lost > Math.max(10, subjectPoints.length * 0.015)) continue;
        const along = fitted.normal.clone().cross(new THREE.Vector3(0, 1, 0)).normalize();
        if (wall) {
          // One surface, not two things that happen to line up: its points fill most of the 25 cm stretches between its ends.
          const offsets = inliers.map((point) => point.clone().sub(fitted.centre).dot(along)).sort((x, y) => x - y);
          const low = offsets[Math.floor(offsets.length * 0.02)], high = offsets[Math.floor(offsets.length * 0.98)];
          const bins = new Set(offsets.filter((value) => value >= low && value <= high).map((value) => Math.floor((value - low) / 0.25)));
          if (bins.size < Math.max(1, Math.ceil((high - low) / 0.25)) * 0.75) continue;
        }
        const spread = wall ? Math.max(...inliers.map((point) => Math.abs(point.clone().sub(fitted.centre).dot(along)))) : 4;
        accepted = this.cutAlong(entry, fitted.normal, fitted.centre, margin, spread);
        break;
      }
      if (!accepted) break;
      const plane = new THREE.Plane(new THREE.Vector3(...accepted.normal), accepted.constant);
      if (near.filter((point) => plane.distanceToPoint(point) < 0).length < minimum / 2) break;  // it would not change the view
      planes.push(plane);
      found.push(accepted);
    }
    return {hide, planes: found};
  }

  // What a click through a camera takes out: the clay object under the pointer, or, on a scan or model, a cut along the surface
  // under it (fitted to the points around it, upright when it is nearly so). `hit` is the first surface under the pointer.
  removalAt(entry, pointer, hit) {
    if (!hit) return null;
    let node = hit.object;
    while (node && !node.userData.objectId) node = node.parent;
    const object = node && this.objects.get(node.userData.objectId);
    if (object && object.data.type !== 'scan' && object.data.type !== 'asset') return {hide: object.data.id, name: object.data.name};
    const points = this.surfacePoints(entry, this.cutPlanes(entry), 0.05, 256).filter((point) => point.distanceTo(hit.point) < 0.6);
    let normal, centre = hit.point.clone();
    if (points.length >= 25) {
      const fitted = Stage.fitPlane(points);
      normal = fitted.normal;
      centre = fitted.centre;
      if (Math.abs(normal.y) < 0.35) normal.setY(0).normalize();
    } else {
      normal = entry.camera.getWorldDirection(new THREE.Vector3()).setY(0);
      if (normal.length() < 0.3) normal = entry.camera.getWorldDirection(new THREE.Vector3());
      normal.normalize();
    }
    const cut = this.cutAlong(entry, normal, centre, 0.08, 2);
    const plane = new THREE.Plane(new THREE.Vector3(...cut.normal), cut.constant);
    return {plane: cut, keepsTarget: plane.distanceToPoint(new THREE.Vector3(...entry.data.target)) > 0};
  }

  // Capturing a frame from a shot camera ----------------------------------------------------------------------------------------------------

  // Clay and depth pictures from a camera, at the scene's aspect, plus where each figure stands in the frame.
  async capture(cameraId, longEdge = 1920) {
    const entry = this.cameras.get(cameraId);
    if (!entry) throw new Error(t('Choose a camera to capture from.'));
    this.projection.update();  // the photos projected on the clay are part of the frame
    const aspect = ASPECTS[this.aspect] || 16 / 9;
    const width = aspect >= 1 ? longEdge : Math.round(longEdge * aspect);
    const height = aspect >= 1 ? Math.round(longEdge / aspect) : longEdge;
    const renderer = this.renderer;
    const size = renderer.getSize(new THREE.Vector2());
    const ratio = renderer.getPixelRatio();
    const hidden = [];
    const hide = (node) => { if (node.visible) { node.visible = false; hidden.push(node); } };
    hide(this.helpers);
    hide(this.transform.getHelper());
    this.content.traverse((node) => { if (node.userData.helper) hide(node); });
    for (const object of this.objects.values()) if (object.data.hidden_in_frames) hide(object.node);
    for (const node of this.removedNodes(entry)) hide(node);  // what this camera takes out of its view
    const placeholders = [];
    this.content.traverse((node) => {
      if (node.userData.placeholder) { placeholders.push(node); Object.assign(node.material, {transparent: false, opacity: 1, depthWrite: true}); node.material.needsUpdate = true; }
    });
    // A scan's points are drawn larger in frames, so that its surfaces read as surfaces: the speckled look of a sparse cloud is a weak
    // guide for the image models (AnyAngle was trained on solid renders).
    const enlarged = [];
    this.content.traverse((node) => {
      if (node.isPoints && node.material?.size) { enlarged.push([node.material, node.material.size]); node.material.size *= 2.5; }
    });
    const camera = entry.camera;
    camera.aspect = aspect;
    this.applyLens(entry);
    renderer.localClippingEnabled = false;  // frames show the whole scan, ceiling included
    renderer.clippingPlanes = this.cutPlanes(entry);  // the cut walls stay out of the frame and of its depth map
    renderer.setPixelRatio(1);
    renderer.setSize(width, height, false);
    renderer.setViewport(0, 0, width, height);
    renderer.setScissorTest(false);
    let clay, depth, mask = null, ids = null, place = null, solos = [];
    let showSplats = () => {};
    try {
      if (this.spark) {
        this.syncSplatCuts(renderer.clippingPlanes, false);  // frames show the whole scan, ceiling included
        this.applySplatCleanup();
        await this.spark.update({scene: this.scene, camera});  // the splats sorted for this camera before the picture is taken
      }
      if (entry.data.plate && entry.data.plate_background) await this.plateTexture(entry.data.plate).ready;  // v287: its background
      const restorePlate = this.applyPlateBackground(entry);
      renderer.render(this.scene, camera);
      clay = renderer.domElement.toDataURL('image/png');
      // v330: the same view with nobody in it: the styles make the place first, and then each person alone
      const persons = [...this.objects.values()].filter((one) => one.data.type === 'figure' && one.node.visible);
      if (persons.length) {
        for (const one of persons) one.node.visible = false;
        try { renderer.render(this.scene, camera); place = renderer.domElement.toDataURL('image/png'); } finally { for (const one of persons) one.node.visible = true; }
      }
      restorePlate();
      showSplats = this.hideSplats();
      const [near, far] = this.depthRange(camera);
      depthMaterial.uniforms.near.value = near;
      depthMaterial.uniforms.far.value = far;
      // The same size as three.js gives the scan's points on screen (half the frame's height over the distance): the map matches the clay frame.
      depthMaterial.uniforms.pointScale.value = height / 2;
      depthMaterial.uniforms.pointSize.value = Math.max(0.005, ...[...this.objects.values()].filter((entry) => entry.data.type === 'scan').map((entry) => (entry.data.point_size || 0.02) * 2.5 * Math.max(...entry.data.scale)));  // as large as in the clay frame
      const background = this.scene.background;
      const groundVisible = this.ground.visible;
      this.scene.background = new THREE.Color(0x000000);
      this.scene.overrideMaterial = depthMaterial;
      renderer.render(this.scene, camera);
      depth = [...this.objects.values()].some((entry) => entry.data.type === 'scan') ? fillHoles(renderer.domElement, width, height) : renderer.domElement.toDataURL('image/png');
      this.scene.overrideMaterial = null;
      mask = this.figureMask(camera);
      solos = this.figuresAlone(camera, width, height);
      ids = this.objectIds(camera);
      this.scene.background = background;
      this.ground.visible = groundVisible;
    } finally {
      showSplats();
      for (const node of hidden) node.visible = true;
      renderer.localClippingEnabled = true;
      renderer.clippingPlanes = [];
      for (const node of placeholders) { Object.assign(node.material, {transparent: true, opacity: 0.35, depthWrite: false}); node.material.needsUpdate = true; }
      for (const [material, size] of enlarged) material.size = size;
      renderer.setPixelRatio(ratio);
      renderer.setSize(size.x, size.y, false);
      this.renderer.domElement.style.width = '';
      this.renderer.domElement.style.height = '';
      this.resize();
    }
    return {clay: await (await fetch(clay)).blob(), depth: await (await fetch(depth)).blob(), mask: mask ? await (await fetch(mask)).blob() : null, place: place ? await (await fetch(place)).blob() : null,
      solos: await Promise.all(solos.map(async ({id, url, statue}) => ({id, blob: await (await fetch(url)).blob(), statue: statue ? await (await fetch(statue)).blob() : null}))),
      ids: ids ? await (await fetch(ids.url)).blob() : null, idsLegend: ids ? ids.legend : [], figures: this.figuresInFrame(camera)};
  }

  // v312: a moving shot. path (motion.js shotPath): where everything is at each frame. The set is put there frame by frame, drawn from the
  // moving camera and given to onFrame(index, clay, depth) as JPEGs; the depth map keeps one scale for the whole shot, or it would flicker.
  // frames: which ones to draw (all by default). The set comes back as it was at the end, also when stopped() says so.
  async film(path, {width, height, frames = null, depth = true, stopped = () => false, onFrame}) {
    const id = '__film_camera__';
    const original = this.document;
    const renderer = this.renderer;
    const size = renderer.getSize(new THREE.Vector2()), ratio = renderer.getPixelRatio();
    const list = frames || Array.from({length: path.count}, (_, index) => index);
    const picture = () => new Promise((resolve, reject) => renderer.domElement.toBlob((blob) => (blob ? resolve(blob) : reject(new Error('No picture'))), 'image/jpeg', 0.93));
    const put = async (moment) => {
      const waits = [];
      const here = new Set(moment.objects.map((item) => item.id));
      for (const [key, entry] of this.objects) if (!here.has(key)) entry.node.visible = false;
      for (const data of moment.objects) {
        let entry = this.objects.get(data.id);
        if (!entry) entry = this.addObject(data);
        else if (entry.data !== data) {
          const plain = data.type === 'figure' && !data.human && !data.model && !data.animation;
          const bare = ({pose, joints, lift, ...rest}) => Stage.signature(rest);
          const posed = plain && entry.figure && bare(entry.data) === bare(data);
          entry.data = data;
          if (posed) { applyPose(entry.figure, data.pose, data.joints || {}, data.lift || 0); entry.signature = Stage.signature(data); }
          else if (entry.signature !== Stage.signature(data)) this.rebuild(entry);
          this.placeNode(entry);
        }
        entry.node.visible = !data.hidden_in_frames;
        if (entry.ready) waits.push(entry.ready);
      }
      await Promise.all(waits);
      const shot = this.cameras.get(id);
      if (shot) { shot.data = {...moment.camera, id}; this.placeCamera(shot); } else this.addCamera({...moment.camera, id});
      return this.cameras.get(id);
    };
    this.filming = true;
    this.transform.detach();
    const shown = [this.helpers, this.transform.getHelper(), this.grid].map((node) => [node, node.visible]);
    for (const [node] of shown) node.visible = false;
    try {
      renderer.setPixelRatio(1);
      renderer.setSize(width, height, false);
      renderer.setViewport(0, 0, width, height);
      renderer.setScissorTest(false);
      renderer.localClippingEnabled = false;
      const draw = async (index, each) => {
        const entry = await put(path.at(index));
        const camera = entry.camera;
        camera.aspect = width / height;
        this.applyLens(entry);
        this.content.traverse((node) => {
          if (node.userData.helper) node.visible = false;
          else if (node.userData.placeholder && node.material.transparent) Object.assign(node.material, {transparent: false, opacity: 1, depthWrite: true, needsUpdate: true});
        });
        const removed = this.removedNodes(entry);
        for (const node of removed) node.visible = false;
        renderer.clippingPlanes = this.cutPlanes(entry);
        if (this.spark) {
          this.syncSplatCuts(renderer.clippingPlanes, false);
          this.applySplatCleanup();
          await this.spark.update({scene: this.scene, camera});
        }
        this.projection.update();
        return each(camera, entry);
      };
      let near = Infinity, far = 0;
      if (depth) {
        for (const share of [0, 0.25, 0.5, 0.75, 1]) {
          const range = await draw(Math.round(share * (path.count - 1)), (camera) => { const show = this.hideSplats(); try { return this.depthRange(camera); } finally { show(); } });
          near = Math.min(near, range[0]); far = Math.max(far, range[1]);
        }
      }
      for (const index of list) {
        if (stopped()) return false;
        await draw(index, async (camera, entry) => {
          if (entry.data.plate && entry.data.plate_background) await this.plateTexture(entry.data.plate).ready;
          const restorePlate = this.applyPlateBackground(entry);
          renderer.render(this.scene, camera);
          const clay = await picture();
          restorePlate();
          let map = null;
          if (depth) {
            const show = this.hideSplats();
            const background = this.scene.background;
            Object.assign(depthMaterial.uniforms.near, {value: near});
            Object.assign(depthMaterial.uniforms.far, {value: far});
            depthMaterial.uniforms.pointScale.value = height / 2;
            depthMaterial.uniforms.pointSize.value = Math.max(0.005, ...[...this.objects.values()].filter((one) => one.data.type === 'scan').map((one) => (one.data.point_size || 0.02) * 2.5 * Math.max(...one.data.scale)));
            this.scene.background = new THREE.Color(0x000000);
            this.scene.overrideMaterial = depthMaterial;
            try { renderer.render(this.scene, camera); map = await picture(); } finally { this.scene.overrideMaterial = null; this.scene.background = background; show(); }
          }
          await onFrame(index, clay, map);
        });
      }
      return true;
    } finally {
      const entry = this.cameras.get(id);
      if (entry) { this.removeCamera(entry); this.cameras.delete(id); }
      for (const [node, visible] of shown) node.visible = visible;
      renderer.localClippingEnabled = true;
      renderer.clippingPlanes = [];
      renderer.setPixelRatio(ratio);
      renderer.setSize(size.x, size.y, false);
      renderer.domElement.style.width = renderer.domElement.style.height = '';
      this.filming = false;
      this.load(original);
      this.attachTransform();
      this.resize();
    }
  }

  // Which object each pixel of the frame shows: every object of the set in a flat colour of its own, without light (black for figures,
  // scans and anything else). The set knows exactly where each thing is, so the realistic pass can check each one and repaint it alone,
  // as a segmentation model would, but with no model and no mistakes. Colours 40 apart on each channel: the antialiased edges between
  // two objects never pass for a third one.
  objectIds(camera) {
    const legend = [];
    const owner = new Map();
    let count = 0;
    for (const entry of this.objects.values()) {
      if (['figure', 'scan', 'camera'].includes(entry.data.type) || !entry.node || count >= 215) continue;
      count++;
      const code = [20 + 40 * (count % 6), 20 + 40 * (Math.floor(count / 6) % 6), 20 + 40 * (Math.floor(count / 36) % 6)];
      const material = new THREE.MeshBasicMaterial({color: new THREE.Color(code[0] / 255, code[1] / 255, code[2] / 255), side: THREE.DoubleSide});
      legend.push({id: entry.data.id, color: code, material});
      entry.node.traverse((node) => { if (!owner.has(node)) owner.set(node, material); });
    }
    if (!legend.length) return null;
    const black = new THREE.MeshBasicMaterial({color: 0x000000, side: THREE.DoubleSide});
    const swapped = [];
    this.content.traverse((node) => {
      if (!node.material || !node.visible) return;
      if (node.isMesh) { swapped.push([node, node.material]); node.material = owner.get(node) || black; }
      else if (node.isPoints || node.isLine || node.isSprite) { swapped.push([node, node.material]); node.visible = false; }
    });
    const background = this.scene.background;
    const groundVisible = this.ground.visible;
    const colorSpace = this.renderer.outputColorSpace;
    const toneMapping = this.renderer.toneMapping;
    this.scene.background = new THREE.Color(0x000000);
    this.ground.visible = false;
    // the codes must come out exactly as given: no colour management, no tone mapping
    THREE.ColorManagement.enabled = false;
    this.renderer.outputColorSpace = THREE.LinearSRGBColorSpace;
    this.renderer.toneMapping = THREE.NoToneMapping;
    let url = null;
    try {
      this.renderer.render(this.scene, camera);
      url = this.renderer.domElement.toDataURL('image/png');
    } finally {
      for (const [node, material] of swapped) {
        node.material = material;
        if (node.isPoints || node.isLine || node.isSprite) node.visible = true;
      }
      THREE.ColorManagement.enabled = true;
      this.renderer.outputColorSpace = colorSpace;
      this.renderer.toneMapping = toneMapping;
      this.scene.background = background;
      this.ground.visible = groundVisible;
      black.dispose();
      for (const entry of legend) entry.material.dispose();
    }
    return {url, legend: legend.map(({id, color}) => ({id, color}))};
  }

  // Where the figures are in the frame, as the camera sees them: white on black, hidden where something stands in front of them (the bed,
  // a table). The realistic pass for people repaints only there, so the room around them cannot change. Null without figures in view.
  // v330: each person alone and whole (what other people or things hide of them too), on nothing: PNGs with transparency. The styles make
  // each person from it, so that one never takes the clothes, the face or the hands of another. Layers are used to leave the rest out, as they
  // are not inherited (the lights stay).
  figuresAlone(camera, width, height) {
    const figures = [...this.objects.values()].filter((entry) => entry.data.type === 'figure' && entry.figure && entry.node.visible).slice(0, 6);
    if (!figures.length) return [];
    const renderer = this.renderer, background = this.scene.background, ground = this.ground.visible, moved = [], out = [];
    const drawn = (node) => node.isMesh || node.isPoints || node.isLine || node.isSprite;
    const canvas = () => Object.assign(document.createElement('canvas'), {width, height}).getContext('2d', {willReadFrequently: true});
    const white = new THREE.MeshBasicMaterial({color: 0xffffff, toneMapped: false, side: THREE.DoubleSide});
    const sculpture = new THREE.MeshStandardMaterial({color: 0xcfcfd2, roughness: 0.8, side: THREE.DoubleSide}), cloth = new THREE.MeshStandardMaterial({color: 0x9a9da6, roughness: 0.9, side: THREE.DoubleSide});
    this.ground.visible = false;
    try {
      this.scene.traverse((node) => { if (drawn(node)) { moved.push([node, node.layers.mask]); node.layers.mask = 0; } });
      const before = new Map(moved);
      for (const entry of figures) {
        const own = [];
        entry.node.traverse((node) => { if (before.has(node)) { node.layers.mask = before.get(node); own.push(node); } });
        const shoot = () => {  // what is on now, on nothing
          this.scene.background = new THREE.Color(0xe8e8e8);
          renderer.render(this.scene, camera);
          const colour = canvas();
          colour.drawImage(renderer.domElement, 0, 0, width, height);
          const materials = own.filter((node) => node.isMesh).map((node) => [node, node.material]);
          for (const [node] of materials) node.material = white;
          this.scene.background = new THREE.Color(0x000000);
          renderer.render(this.scene, camera);
          for (const [node, material] of materials) node.material = material;
          const shape = canvas();
          shape.drawImage(renderer.domElement, 0, 0, width, height);
          const pixels = colour.getImageData(0, 0, width, height), alpha = shape.getImageData(0, 0, width, height).data;
          for (let index = 0; index < alpha.length; index += 4) pixels.data[index + 3] = alpha[index];
          colour.putImageData(pixels, 0, 0);
          return colour.canvas.toDataURL('image/png');
        };
        const made = {id: entry.data.id, url: shoot()};
        if (!entry.data.model && !entry.data.skin?.photo && entry.data.body !== 'child') {  // a child keeps the colours of the clothes
          // v334 (the user: «it does it better when the capture is a white statue»): the model copied the figure's smooth coloured clothes and
          // its cap of hair. The same figure as a white sculpture: the pose and the shape of the clothes, without colours or hair
          const kept = own.filter((node) => node.isMesh).map((node) => [node, node.material, node.layers.mask]);
          for (const [node] of kept) { node.material = node.userData.garment ? cloth : sculpture; if (node.userData.garment === 'hair') node.layers.mask = 0; }
          try { made.statue = shoot(); } finally { for (const [node, material, mask] of kept) { node.material = material; node.layers.mask = mask; } }
        }
        out.push(made);
        for (const node of own) node.layers.mask = 0;
      }
    } finally {
      for (const [node, mask] of moved) node.layers.mask = mask;
      this.scene.background = background;
      this.ground.visible = ground;
      white.dispose();
      sculpture.dispose();
      cloth.dispose();
    }
    return out;
  }

  figureMask(camera) {
    const figures = [...this.objects.values()].filter((entry) => entry.data.type === 'figure' && entry.figure);
    if (!figures.length) return null;
    // v328: each person in their own white (255, 247, 239…): the same mask for everything that asks «is there a person?», and it also says who
    this.figureShades = new Map();
    const black = new THREE.MeshBasicMaterial({color: 0x000000});
    const swapped = [];
    const figureNodes = new Map(), whites = new Set();
    figures.forEach((entry, index) => {
      const shade = 255 - 8 * (index % 14), material = new THREE.MeshBasicMaterial({color: new THREE.Color().setRGB(shade / 255, shade / 255, shade / 255, THREE.SRGBColorSpace), toneMapped: false, side: THREE.DoubleSide});
      this.figureShades.set(entry.data.id, shade);
      whites.add(material);
      entry.node.traverse((node) => figureNodes.set(node, material));
    });
    this.content.traverse((node) => {
      if (!node.material || !node.visible) return;
      if (node.isPoints) {
        swapped.push([node, node.material]);
        node.material = new THREE.PointsMaterial({color: 0x000000, size: node.material.size, sizeAttenuation: node.material.sizeAttenuation});
      } else if (node.isMesh) {
        swapped.push([node, node.material]);
        node.material = figureNodes.get(node) || black;
      } else if (node.isLine || node.isSprite) {
        swapped.push([node, node.material]);
        node.visible = false;
      }
    });
    const background = this.scene.background;
    const groundVisible = this.ground.visible;
    this.scene.background = new THREE.Color(0x000000);
    this.ground.visible = false;
    let url = null, any = false;
    try {
      this.renderer.render(this.scene, camera);
      const canvas = this.renderer.domElement;
      const probe = Object.assign(document.createElement('canvas'), {width: 96, height: Math.max(8, Math.round(96 * canvas.height / canvas.width))});
      const context = probe.getContext('2d', {willReadFrequently: true});
      context.drawImage(canvas, 0, 0, probe.width, probe.height);
      const data = context.getImageData(0, 0, probe.width, probe.height).data;
      for (let index = 0; index < data.length && !any; index += 4) any = data[index] > 127;
      if (any) url = canvas.toDataURL('image/png');
    } finally {
      for (const [node, material] of swapped) {
        if (node.material !== black && node.material !== material && !whites.has(node.material)) node.material.dispose?.();
        node.material = material;
        if (node.isLine || node.isSprite) node.visible = true;
      }
      this.scene.background = background;
      this.ground.visible = groundVisible;
      for (const one of whites) one.dispose();
      black.dispose();
    }
    return url;
  }

  // The nearest and farthest distances the frame really shows, read from a small render with the distance in each pixel.
  // A percentile on each side keeps one stray pixel from flattening the map.
  depthRange(camera) {
    const width = 192, height = Math.max(8, Math.round(192 / camera.aspect));
    const target = new THREE.WebGLRenderTarget(width, height);
    const background = this.scene.background;
    const clear = this.renderer.getClearColor(new THREE.Color()), alpha = this.renderer.getClearAlpha();
    this.scene.background = null;
    this.scene.overrideMaterial = distanceMaterial;
    this.renderer.setRenderTarget(target);
    this.renderer.setClearColor(0x000000, 0);
    this.renderer.clear();
    this.renderer.render(this.scene, camera);
    const pixels = new Uint8Array(width * height * 4);
    this.renderer.readRenderTargetPixels(target, 0, 0, width, height, pixels);
    this.renderer.setRenderTarget(null);
    this.renderer.setClearColor(clear, alpha);
    this.scene.overrideMaterial = null;
    this.scene.background = background;
    target.dispose();
    const distances = [];
    for (let index = 0; index < pixels.length; index += 4) {
      if (pixels[index + 3] === 0) continue;  // sky
      distances.push((pixels[index] / 255 + pixels[index + 1] / 65025 + pixels[index + 2] / 16581375) * 1000);
    }
    if (distances.length < 10) return [0.5, 50];
    distances.sort((x, y) => x - y);
    const near = Math.max(0.05, distances[Math.floor(distances.length * 0.005)]);
    const far = Math.max(near + 0.5, distances[Math.min(distances.length - 1, Math.floor(distances.length * 0.995))]);
    return [near, far];
  }

  // Each figure's place in the frame, for the realistic prompt ("the figure on the left is ...").
  // v306 (from the article the user shared: look for what is wrong, not only whether it looks good): a check of a shot before it is made
  // realistic. For each figure the camera sees: does it stand on something (not floating, not sunk in the floor), do its hands, elbows,
  // knees, feet or head go into a piece of furniture, does the frame cut its head or cut it at the knees or the ankles, is its head
  // hidden behind something. Each finding with where it shows in the frame (0..1), to be drawn over the shot.
  reviewShot(cameraId) {
    const entry = this.cameras.get(cameraId);
    if (!entry) return [];
    const camera = this.frameCamera(entry);
    const issues = [];
    const removed = new Set(this.removedNodes(entry));
    const meshesOf = (node) => {
      const meshes = [];
      node.traverse((child) => {
        if (!child.isMesh || child.userData.helper || child.userData.placeholder) return;
        for (let up = child; up; up = up.parent) { if (up.userData?.helper || !up.visible || removed.has(up)) return; }
        meshes.push(child);
      });
      return meshes;
    };
    const solids = [...this.objects.values()].filter((other) => other.data.type !== 'figure' && other.node && !other.data.hidden_in_frames)
      .map((other) => ({entry: other, meshes: meshesOf(other.node), box: new THREE.Box3().setFromObject(other.node)})).filter((solid) => solid.meshes.length);
    const allMeshes = solids.flatMap((solid) => solid.meshes);
    const owner = new Map(solids.flatMap((solid) => solid.meshes.map((mesh) => [mesh, solid.entry])));
    const ray = new THREE.Raycaster();
    const screen = (point) => {
      const p = point.clone().project(camera);
      return {x: (p.x + 1) / 2, y: (1 - p.y) / 2, inside: p.z < 1 && Math.abs(p.x) <= 1 && Math.abs(p.y) <= 1, ndc: p};
    };
    // both faces count while testing (a ray from inside a closed box meets only its back faces)
    const doubleSided = (meshes, run) => {
      const kept = [];
      for (const mesh of meshes) for (const material of [].concat(mesh.material)) { kept.push([material, material.side]); material.side = THREE.DoubleSide; }
      try { return run(); } finally { for (const [material, side] of kept) material.side = side; }
    };
    const insideOf = (point, solid) => {
      if (!solid.box.containsPoint(point)) return false;
      return [new THREE.Vector3(1, 0, 0), new THREE.Vector3(0, 0, 1), new THREE.Vector3(0, 1, 0)].filter((direction) => {
        ray.set(point, direction);
        ray.far = 50;
        return ray.intersectObjects(solid.meshes, false).length % 2 === 1;
      }).length >= 2;
    };
    doubleSided(allMeshes, () => {
      for (const figure of this.objects.values()) {
        const data = figure.data;
        if (data.type !== 'figure' || !figure.figure || data.hidden_in_frames) continue;
        const at = (name) => figure.figure.joints[name].getWorldPosition(new THREE.Vector3());
        const hips = at('hips'), head = at('head');
        const seen = screen(hips), headSeen = screen(head);
        if (!seen.inside && !headSeen.inside) continue;
        const name = data.name || 'Figure';
        const body = new THREE.Box3();
        for (const mesh of meshesOf(figure.node)) body.expandByObject(mesh, true);
        if (body.isEmpty()) continue;
        const height = body.max.y - body.min.y;
        // 1. standing on something: what lies under its lowest point (the floor at 0 when nothing does)
        const swimming = data.pose === 'swim' || /swim|nedant|nadant/.test(`${data.description || ''}`);
        if (!(Number(data.lift) > 0) && !swimming) {
          const low = body.min.y;
          const from = new THREE.Vector3(hips.x, low + 0.6, hips.z);
          ray.set(from, new THREE.Vector3(0, -1, 0));
          ray.far = 30;
          const hit = ray.intersectObjects(allMeshes, false).find((found) => found.point.y < low + 0.55);
          const support = hit ? hit.point.y : 0;
          const gap = low - support;
          const foot = screen(new THREE.Vector3(hips.x, low, hips.z));
          if (gap > 0.04) issues.push({kind: 'floats', id: data.id, name, cm: Math.round(gap * 100), x: foot.x, y: foot.y});
          else if (gap < -0.04 && (!hit || owner.get(hit.object)?.data.type !== 'scan')) issues.push({kind: 'sinks', id: data.id, name, cm: Math.round(-gap * 100), x: foot.x, y: foot.y});
        }
        // 2. a hand, an elbow, a knee, a foot or the head inside a piece of furniture
        const tips = {l_wrist: [0, -0.08, 0], r_wrist: [0, -0.08, 0], l_ankle: [0, -0.04, 0.06], r_ankle: [0, -0.04, 0.06]};
        for (const joint of ['head', 'l_wrist', 'r_wrist', 'l_elbow', 'r_elbow', 'l_knee', 'r_knee', 'l_ankle', 'r_ankle']) {
          const point = tips[joint] ? figure.figure.joints[joint].localToWorld(new THREE.Vector3(...tips[joint]).multiplyScalar(height / 1.7)) : at(joint);
          const into = solids.find((solid) => solid.entry.data.type !== 'floor' && solid.entry.data.type !== 'scan' && insideOf(point, solid));
          if (into) {
            const where = screen(point);
            issues.push({kind: 'inside', id: data.id, name, joint, object: into.entry.data.name || into.entry.data.type, x: where.x, y: where.y});
          }
        }
        // 3. the frame: the head cut at the top, a cut at the knees or the ankles, half the body out at a side
        const top = screen(new THREE.Vector3(head.x, body.max.y, head.z));
        if (headSeen.inside && top.ndc.y > 1) issues.push({kind: 'head_cut', id: data.id, name, x: Math.min(1, Math.max(0, headSeen.x)), y: 0.02});
        for (const joint of ['l_knee', 'r_knee', 'l_ankle', 'r_ankle']) {
          const p = screen(at(joint));
          if (Math.abs(p.ndc.x) <= 1 && Math.abs(p.ndc.y + 1) < 0.05 && seen.inside) {
            issues.push({kind: joint.endsWith('knee') ? 'cut_knees' : 'cut_ankles', id: data.id, name, x: p.x, y: 0.98});
            break;
          }
        }
        const left = screen(at('l_shoulder')), right = screen(at('r_shoulder'));
        if (headSeen.inside && (Math.abs(left.ndc.x) > 1) !== (Math.abs(right.ndc.x) > 1)) issues.push({kind: 'half_out', id: data.id, name, x: Math.min(0.98, Math.max(0.02, headSeen.x)), y: headSeen.y});
        // 4. the head hidden from the camera by something else
        if (headSeen.inside) {
          const toHead = head.clone().sub(camera.position);
          ray.set(camera.position, toHead.clone().normalize());
          ray.far = toHead.length() - height * 0.08;
          const blocking = ray.intersectObjects(allMeshes, false)[0];
          if (blocking) issues.push({kind: 'hidden', id: data.id, name, object: owner.get(blocking.object)?.data.name || '', x: headSeen.x, y: headSeen.y});
        }
      }
    });
    return issues;
  }

  figuresInFrame(camera) {
    const figures = [];
    for (const entry of this.objects.values()) {
      if (entry.data.type !== 'figure' || !entry.figure) continue;
      const head = entry.figure.joints.head.getWorldPosition(new THREE.Vector3());
      const hips = entry.figure.joints.hips.getWorldPosition(new THREE.Vector3());
      const facing = new THREE.Vector3(0, 0, 1).applyQuaternion(entry.node.getWorldQuaternion(new THREE.Quaternion()));
      const toCamera = camera.position.clone().sub(hips).setY(0).normalize();
      const projected = head.clone().project(camera);
      const body = hips.clone().project(camera);
      // v329 (the user: «it does not let me choose the boy»): seen by the hips, the chest or the head: somebody in the water, or in a close shot, has the hips out
      const inside = (p, more) => p.z < 1 && Math.abs(p.x) <= 1.05 && Math.abs(p.y) <= more;
      const chest = entry.figure.joints.chest.getWorldPosition(new THREE.Vector3()).project(camera);
      const visible = inside(body, 1.1) || inside(chest, 1.02) || inside(projected, 1.02);
      const distance = camera.position.distanceTo(head);
      // Where the head looks: at the camera, up, down, or to one side of the frame.
      const look = new THREE.Vector3(0, 0, 1).applyQuaternion(entry.figure.joints.head.getWorldQuaternion(new THREE.Quaternion()));
      const toLens = camera.position.clone().sub(head).normalize();
      const right = new THREE.Vector3().setFromMatrixColumn(camera.matrixWorld, 0);
      const gaze = look.dot(toLens) > 0.75 ? 'camera' : look.y > 0.6 ? 'up' : look.y < -0.55 ? 'down' : look.dot(right) >= 0 ? 'right' : 'left';
      // How the limbs are held, measured on the posed mannequin: the angle between the thighs, and how far each arm is from the body.
      const at = (name) => entry.figure.joints[name].getWorldPosition(new THREE.Vector3());
      // v324: where the head is in the picture (its middle and its height, in parts of the frame's), and whether its face is seen
      const tall = 0.25 * (entry.data.height || 1.75) / 1.75;
      const skull = entry.figure.joints.head.localToWorld(new THREE.Vector3(0, 0.1, 0)).sub(head).normalize().multiplyScalar(tall * 0.5).add(head);
      const middle = skull.clone().project(camera), upward = new THREE.Vector3().setFromMatrixColumn(camera.matrixWorld, 1).multiplyScalar(tall);
      const headSize = Math.abs(skull.clone().add(upward).project(camera).y - middle.y) / 2;
      const headAt = middle.z < 1 && Math.abs(middle.x) < 1.05 && Math.abs(middle.y) < 1.05 ? [round((middle.x + 1) / 2, 4), round((1 - middle.y) / 2, 4), round(headSize, 4)] : null;
      const along = (from, to) => at(to).sub(at(from)).normalize();
      const legs = Math.round(along('l_hip', 'l_knee').angleTo(along('r_hip', 'r_knee')) / DEG);
      const spine = at('hips').sub(at('neck')).normalize();  // from the neck down the body
      const arms = Math.round((along('l_shoulder', 'l_elbow').angleTo(spine) + along('r_shoulder', 'r_elbow').angleTo(spine)) / 2 / DEG);
      figures.push({id: entry.data.id, name: entry.data.name, body: entry.data.body || 'man', cast: entry.data.cast || '', description: entry.data.description || '',
        x: round(((inside(body, 1.1) ? body : inside(chest, 1.02) ? chest : projected).x + 1) / 2, 3), visible, distance: round(distance, 2), head: headAt, face: look.dot(toLens) > 0.05, towards: round(look.dot(toLens), 2), side: round(look.dot(right), 2), tilt: round(look.dot(new THREE.Vector3().setFromMatrixColumn(camera.matrixWorld, 1)), 2), shade: this.figureShades?.get(entry.data.id) || 0, gaze, legs, arms, facing: facing.dot(toCamera) > 0.5 ? 'towards the camera' : facing.dot(toCamera) < -0.5 ? 'away from the camera' : 'in profile'});
    }
    return figures;
  }
}
