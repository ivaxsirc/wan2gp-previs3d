// v300 (the user, after PortraitOrbit and Dessindai: «can you put something like this in Previs?»): a portrait studio for one figure.
// A copy of the figure as it stands in the set (its pose, its realistic body or 3D character), alone, on a studio backdrop: one-click
// cameras (front, three-quarter, profile, back; whole body or head and shoulders), four ways of seeing it (as it is, white clay,
// wireframe, skeleton), a key light that turns round it, a rim light, the lens, and pictures to save, one or every view at once.
// v310: the same for any thing (a piece of furniture, a car, a 3D model) or several together (a room, a house): seen also from above, the
// frame wide, square or tall, the light and the shadow at its size. A thing stays where the set has it, and the studio goes there: its
// pictures and textures are laid on it by its place in the world, and would slide off if it were moved.
import * as THREE from 'three';
import {OrbitControls} from './../vendor/three/addons/OrbitControls.js';

const DEG = Math.PI / 180;
export const STUDIO_VIEWS = {front: 0, three_quarter: 45, profile: 90, back: 180, three_quarter_left: -45, profile_left: -90};
export const THING_VIEWS = {front: [0, 4], three_quarter: [40, 16], profile: [90, 4], back: [180, 4], three_quarter_left: [-40, 16], profile_left: [-90, 4], aerial: [40, 42], top: [0, 89.9]};
export const STUDIO_FORMATS = {wide: [1600, 900], landscape: [1440, 1080], square: [1280, 1280], tall: [1024, 1280]};
export const STUDIO_BACKDROPS = {grey: 0x8c8a86, white: 0xf2f1ee, black: 0x101010, green: 0x2fae4a};
const BONES = [['hips', 'spine'], ['spine', 'chest'], ['chest', 'neck'], ['neck', 'head'], ['head', 'head_top'],
  ['chest', 'l_shoulder'], ['l_shoulder', 'l_elbow'], ['l_elbow', 'l_wrist'], ['l_wrist', 'l_hand'],
  ['chest', 'r_shoulder'], ['r_shoulder', 'r_elbow'], ['r_elbow', 'r_wrist'], ['r_wrist', 'r_hand'],
  ['hips', 'l_hip'], ['l_hip', 'l_knee'], ['l_knee', 'l_ankle'], ['l_ankle', 'l_toe'],
  ['hips', 'r_hip'], ['r_hip', 'r_knee'], ['r_knee', 'r_ankle'], ['r_ankle', 'r_toe']];
const TIPS = {head_top: ['head', [0, 0.2, 0]], l_hand: ['l_wrist', [0, -0.15, 0]], r_hand: ['r_wrist', [0, -0.15, 0]],
  l_toe: ['l_ankle', [0, -0.05, 0.12]], r_toe: ['r_ankle', [0, -0.05, 0.12]]};
const SIDES = {l: 0x3d8bfd, r: 0xf2564b};

export class Studio {
  // source: the figure's node, or with `thing` the nodes of a thing or of several; over: the nodes that can be taken off (roofs, ceilings)
  constructor(host, source, {width = 640, height = 800, thing = false, over = []} = {}) {
    this.thing = thing;
    if (thing) [width, height] = STUDIO_FORMATS.landscape.map((side) => side / 2);
    this.host = host;
    this.width = width;
    this.height = height;
    this.renderer = new THREE.WebGLRenderer({antialias: true, alpha: true, preserveDrawingBuffer: true});
    this.renderer.setPixelRatio(1);
    this.renderer.setSize(width, height);
    this.renderer.shadowMap.enabled = true;
    this.renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    this.renderer.outputColorSpace = THREE.SRGBColorSpace;
    this.renderer.domElement.style.cssText = 'width:100%;height:auto;display:block;border-radius:6px;cursor:grab';
    host.replaceChildren(this.renderer.domElement);
    this.scene = new THREE.Scene();
    this.camera = new THREE.PerspectiveCamera(30, width / height, 0.05, 100);
    this.camera.filmGauge = 36;
    this.state = {view: 'three_quarter', framing: 'body', mode: 'real', backdrop: 'grey', lens: 85, light: 35, lightHeight: 40, rim: true, floor: true};

    // The subject: a copy of the figure as it stands in the set, put on the studio's floor at the middle, facing +z. A thing: where it is.
    this.subject = new THREE.Group();
    this.over = [];
    this.yaw = 0;  // where the front looks, in degrees
    for (const node of [source].flat()) {
      node.updateWorldMatrix(true, true);
      const one = node.clone(true);
      one.visible = true;
      one.traverse((child) => { if (child.userData?.helper || (thing && (child.isLine || child.isSprite))) child.visible = false; });
      if (thing) node.matrixWorld.decompose(one.position, one.quaternion, one.scale);
      else {
        one.position.set(0, 0, 0);
        one.quaternion.identity();
      }
      this.subject.add(one);
      if (over.includes(node)) this.over.push(one);
    }
    if (thing && !Array.isArray(source)) {
      const front = new THREE.Vector3(0, 0, 1).transformDirection(source.matrixWorld);
      if (Math.hypot(front.x, front.z) > 0.1) this.yaw = Math.atan2(front.x, front.z) / DEG;
    }
    const copy = this.subject;
    this.scene.add(this.subject);
    this.subject.updateMatrixWorld(true);
    this.meshes = [];
    copy.traverse((child) => {
      if (child.isMesh && child.visible && !this.helperBranch(child)) {
        child.castShadow = true;
        child.receiveShadow = true;
        // a model still to make is a see-through box in the set: a solid one here, as in the captures
        const material = child.userData.placeholder ? (this.solid ??= new THREE.MeshStandardMaterial({color: 0xb9b4ac, roughness: 1})) : child.material;
        this.meshes.push({mesh: child, material, own: child.material});
      }
    });
    this.measure();
    if (this.bounds.isEmpty()) this.bounds.setFromCenterAndSize(new THREE.Vector3(0, 0.85, 0), new THREE.Vector3(0.5, 1.7, 0.3));
    this.joints = {};
    if (!thing) copy.traverse((child) => { if (child.name && !child.isMesh) this.joints[child.name] = child; });
    this.buildSkeleton();

    // The studio: a backdrop that curves into the floor (a cyclorama), a key light, a soft fill and a rim light from behind
    this.floor = new THREE.Mesh(new THREE.PlaneGeometry(40, 40), new THREE.ShadowMaterial({opacity: 0.28}));
    this.floor.rotation.x = -Math.PI / 2;
    this.floor.receiveShadow = true;
    this.scene.add(this.floor);
    this.hemi = new THREE.HemisphereLight(0xffffff, 0x55504a, 0.9);
    this.key = new THREE.DirectionalLight(0xffffff, 2.2);
    this.key.castShadow = true;
    this.key.shadow.mapSize.set(2048, 2048);
    Object.assign(this.key.shadow.camera, {left: -2, right: 2, top: 2.5, bottom: -0.5, near: 0.1, far: 20});
    this.key.shadow.bias = -0.0004;
    this.rimLight = new THREE.DirectionalLight(0xffffff, 1.4);
    this.scene.add(this.hemi, this.key, this.key.target, this.rimLight, this.rimLight.target);

    this.orbit = new OrbitControls(this.camera, this.renderer.domElement);
    this.orbit.enableDamping = false;
    this.orbit.addEventListener('change', () => this.render());
    this.materials = {
      clay: new THREE.MeshStandardMaterial({color: 0xeeebe6, roughness: 0.92, metalness: 0}),
      wire: new THREE.MeshBasicMaterial({color: 0x2b2824, wireframe: true}),
      ghost: new THREE.MeshStandardMaterial({color: 0xeeebe6, roughness: 0.95, transparent: true, opacity: 0.28, depthWrite: false}),
    };
    this.apply();
  }

  // What is seen now (without the roofs, when they are off): its box, and the corners of each mesh's own box, to frame it closely
  measure() {
    this.bounds = new THREE.Box3();
    this.corners = [];
    const off = this.state?.noRoof ? new Set(this.over) : null;
    for (const {mesh} of this.meshes) {
      if (off) {
        let node = mesh;
        while (node && !off.has(node)) node = node.parent;
        if (node) continue;
      }
      this.bounds.expandByObject(mesh);
      if (!this.thing) continue;
      let box = mesh.geometry.boundingBox, at = mesh.matrixWorld;
      if (!box) { mesh.geometry.computeBoundingBox(); box = mesh.geometry.boundingBox; }
      if (mesh.isSkinnedMesh) { box = new THREE.Box3().setFromObject(mesh); at = new THREE.Matrix4(); }
      if (box.isEmpty()) continue;
      for (let corner = 0; corner < 8; corner++) {
        this.corners.push(new THREE.Vector3(corner & 1 ? box.max.x : box.min.x, corner & 2 ? box.max.y : box.min.y, corner & 4 ? box.max.z : box.min.z).applyMatrix4(at));
      }
    }
  }

  helperBranch(object) {
    for (let node = object; node; node = node.parent) if (node.userData?.helper) return true;
    return false;
  }

  // The skeleton: a line for each bone and a ball at each joint, drawn over the body (left in blue, right in red, as in pose tools)
  buildSkeleton() {
    this.skeleton = new THREE.Group();
    const at = {};
    for (const [name, joint] of Object.entries(this.joints)) at[name] = joint.getWorldPosition(new THREE.Vector3());
    for (const [name, [from, offset]] of Object.entries(TIPS)) {
      if (this.joints[from]) at[name] = this.joints[from].localToWorld(new THREE.Vector3(...offset));
    }
    const ball = new THREE.SphereGeometry(0.018, 12, 8);
    for (const [a, b] of BONES) {
      if (!at[a] || !at[b]) continue;
      const side = b[1] === '_' ? b[0] : '';
      const colour = SIDES[side] || 0xf2c230;
      const line = new THREE.Line(new THREE.BufferGeometry().setFromPoints([at[a], at[b]]),
        new THREE.LineBasicMaterial({color: colour, depthTest: false, linewidth: 2}));
      line.renderOrder = 10;
      this.skeleton.add(line);
      if (!TIPS[b]) {
        const dot = new THREE.Mesh(ball, new THREE.MeshBasicMaterial({color: colour, depthTest: false}));
        dot.position.copy(at[b]);
        dot.renderOrder = 11;
        this.skeleton.add(dot);
      }
    }
    this.skeleton.visible = false;
    this.scene.add(this.skeleton);
  }

  set(changes) {
    const reframe = ['view', 'framing', 'lens', 'format', 'noRoof', 'turn'].some((key) => key in changes && changes[key] !== this.state[key]);
    const roof = 'noRoof' in changes && changes.noRoof !== this.state.noRoof;
    Object.assign(this.state, changes);
    if (roof) {
      for (const node of this.over) node.visible = !this.state.noRoof;
      this.measure();
    }
    if (this.thing && 'format' in changes) {
      [this.width, this.height] = STUDIO_FORMATS[this.state.format].map((side) => side / 2);
      this.renderer.setSize(this.width, this.height, false);
    }
    this.apply(reframe);
  }

  apply(reframe = true) {
    const s = this.state;
    for (const {mesh, material} of this.meshes) {
      mesh.material = s.mode === 'clay' ? this.materials.clay : s.mode === 'wire' ? this.materials.wire : s.mode === 'skeleton' ? this.materials.ghost : material;
      mesh.castShadow = s.mode !== 'wire' && s.mode !== 'skeleton';
    }
    this.skeleton.visible = s.mode === 'skeleton';
    this.scene.background = s.backdrop === 'none' ? null : new THREE.Color(STUDIO_BACKDROPS[s.backdrop] ?? STUDIO_BACKDROPS.grey);
    this.floor.visible = s.floor && s.backdrop !== 'green';
    const centre = this.bounds.getCenter(new THREE.Vector3());
    const tall = this.bounds.max.y - Math.max(0, this.bounds.min.y);
    // the key light: from the front-side, turned round the subject (degrees from the front) and raised
    const reach = this.thing ? Math.max(0.05, this.bounds.getSize(new THREE.Vector3()).length() / 2) : 0;  // half its diagonal
    const azimuth = (s.light + this.front()) * DEG, elevation = s.lightHeight * DEG;
    this.key.position.set(Math.sin(azimuth) * Math.cos(elevation), Math.sin(elevation), Math.cos(azimuth) * Math.cos(elevation)).multiplyScalar(this.thing ? reach * 3 : 6).add(centre);
    this.key.target.position.copy(centre);
    this.rimLight.visible = s.rim;
    this.rimLight.position.set(-Math.sin(azimuth) * 3, centre.y + tall * 0.6, -4).add(new THREE.Vector3(centre.x, 0, centre.z));
    this.rimLight.target.position.copy(centre);
    if (this.thing) {
      const behind = (this.front() + 180 - Math.sign(s.light || 1) * 25) * DEG;
      this.rimLight.position.set(Math.sin(behind) * reach * 3, reach * 1.6, Math.cos(behind) * reach * 3).add(centre);
      // the shadow map round the thing: small for a cup, wide for a house
      Object.assign(this.key.shadow.camera, {left: -reach * 1.6, right: reach * 1.6, top: reach * 1.6, bottom: -reach * 1.6, near: reach * 0.5, far: reach * 8});
      this.key.shadow.camera.updateProjectionMatrix();
      this.key.shadow.normalBias = reach * 0.004;
      this.floor.position.set(centre.x, this.bounds.min.y - reach * 0.001, centre.z);
      this.floor.scale.setScalar(Math.max(1, reach / 2));
      this.camera.near = Math.max(0.005, reach * 0.02);
      this.camera.far = reach * 200;
      this.orbit.maxDistance = reach * 60;
    }
    this.camera.fov = 2 * Math.atan(24 / 2 / s.lens) / DEG;  // the lens on a full-frame camera (36 x 24 mm), the frame tall
    this.camera.aspect = this.width / this.height;
    this.camera.updateProjectionMatrix();
    if (reframe) this.frame();
    this.render();
  }

  // Which way its front looks, in degrees: as it stands in the set, and turned by hand when its model was made facing elsewhere
  front() { return this.yaw + (this.state.turn || 0); }

  // A thing's view: from its angle and height, as near as the lens lets every corner be in the frame
  frameThing() {
    const s = this.state;
    const [around, above] = THING_VIEWS[s.view] || THING_VIEWS.three_quarter;
    const angle = (around + this.front()) * DEG, raise = above * DEG;
    const back = new THREE.Vector3(Math.sin(angle) * Math.cos(raise), Math.sin(raise), Math.cos(angle) * Math.cos(raise));
    const right = new THREE.Vector3(Math.cos(angle), 0, -Math.sin(angle));
    const up = new THREE.Vector3().crossVectors(back, right);
    const target = this.bounds.getCenter(new THREE.Vector3());
    const tanV = Math.tan(this.camera.fov * DEG / 2), tanH = tanV * this.camera.aspect;
    const margin = s.framing === 'close' ? 0.62 : 1.12;
    const away = new THREE.Vector3();
    let distance = 0.01;
    for (let pass = 0; pass < 4; pass++) {  // centred as the lens sees it (what is nearer looks larger), then the distance
      distance = 0.01;
      const seen = this.corners.map((corner) => { away.subVectors(corner, target); return [away.dot(right), away.dot(up), away.dot(back)]; });
      for (const [x, y, z] of seen) distance = Math.max(distance, z + Math.abs(x) * margin / tanH, z + Math.abs(y) * margin / tanV);
      let left = Infinity, most = -Infinity, low = Infinity, high = -Infinity;
      for (const [x, y, z] of seen) {
        const depth = Math.max(1e-3, distance - z);
        left = Math.min(left, x / depth); most = Math.max(most, x / depth); low = Math.min(low, y / depth); high = Math.max(high, y / depth);
      }
      target.addScaledVector(right, (left + most) / 2 * distance).addScaledVector(up, (low + high) / 2 * distance);
    }
    this.camera.position.copy(target).addScaledVector(back, distance);
    this.orbit.target.copy(target);
    this.camera.lookAt(target);
    this.orbit.update();
  }

  // The camera for the view chosen: round the subject at the angle of the view, at the distance where the lens fills the frame with it
  frame() {
    if (this.thing) { this.frameThing(); return; }
    const s = this.state;
    const box = this.bounds;
    const top = box.max.y, bottom = Math.max(0, box.min.y);
    const head = s.framing === 'head';
    const height = head ? Math.min(0.62, (top - bottom) * 0.36) : (top - bottom) * 1.12;
    const aimY = head ? top - height * 0.46 : bottom + (top - bottom) / 2;
    const centre = box.getCenter(new THREE.Vector3());
    const vertical = this.camera.fov * DEG;
    const distance = height / 2 / Math.tan(vertical / 2) + (head ? 0.12 : 0.25);
    const angle = (STUDIO_VIEWS[s.view] ?? 45) * DEG;
    const target = new THREE.Vector3(centre.x, aimY, centre.z);
    const eyeY = head ? aimY + 0.02 : aimY + (top - bottom) * 0.05;
    this.camera.position.set(target.x + Math.sin(angle) * distance, eyeY, target.z + Math.cos(angle) * distance);
    this.orbit.target.copy(target);
    this.camera.lookAt(target);
    this.orbit.update();
  }

  render() {
    this.renderer.render(this.scene, this.camera);
  }

  // A picture of the view as it is now (PNG), at a size of its own (the same framing)
  async picture(width = this.thing ? this.width * 2 : 1024, height = this.thing ? this.height * 2 : 1280) {
    const old = [this.width, this.height];
    this.renderer.setSize(width, height, false);
    this.camera.aspect = width / height;
    this.camera.updateProjectionMatrix();
    this.render();
    const blob = await new Promise((resolve) => this.renderer.domElement.toBlob(resolve, 'image/png'));
    this.renderer.setSize(old[0], old[1], false);
    this.camera.aspect = old[0] / old[1];
    this.camera.updateProjectionMatrix();
    this.render();
    return blob;
  }

  dispose() {
    this.orbit.dispose();
    for (const material of Object.values(this.materials)) material.dispose();
    for (const {mesh, own} of this.meshes) mesh.material = own;
    this.solid?.dispose();
    this.skeleton.traverse((child) => { child.geometry?.dispose(); child.material?.dispose(); });
    this.floor.geometry.dispose();
    this.key.shadow.map?.dispose();
    this.renderer.dispose();
    this.renderer.forceContextLoss();
  }
}

// A zip with the pictures as they are (stored, not compressed: PNGs do not get smaller), for «Save every view» in one file
export async function zipFiles(files) {
  const table = new Uint32Array(256).map((_, n) => {
    let c = n;
    for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
    return c >>> 0;
  });
  const crc32 = (bytes) => {
    let c = 0xffffffff;
    for (let i = 0; i < bytes.length; i++) c = table[(c ^ bytes[i]) & 0xff] ^ (c >>> 8);
    return (c ^ 0xffffffff) >>> 0;
  };
  const parts = [], central = [];
  let offset = 0;
  for (const {name, blob} of files) {
    const data = new Uint8Array(await blob.arrayBuffer());
    const title = new TextEncoder().encode(name);
    const crc = crc32(data);
    const local = new DataView(new ArrayBuffer(30));
    local.setUint32(0, 0x04034b50, true); local.setUint16(4, 20, true); local.setUint16(8, 0, true);
    local.setUint32(14, crc, true); local.setUint32(18, data.length, true); local.setUint32(22, data.length, true);
    local.setUint16(26, title.length, true);
    parts.push(local.buffer, title, data);
    const entry = new DataView(new ArrayBuffer(46));
    entry.setUint32(0, 0x02014b50, true); entry.setUint16(4, 20, true); entry.setUint16(6, 20, true);
    entry.setUint32(16, crc, true); entry.setUint32(20, data.length, true); entry.setUint32(24, data.length, true);
    entry.setUint16(28, title.length, true); entry.setUint32(42, offset, true);
    central.push(entry.buffer, title);
    offset += 30 + title.length + data.length;
  }
  const size = central.reduce((sum, part) => sum + part.byteLength, 0);
  const end = new DataView(new ArrayBuffer(22));
  end.setUint32(0, 0x06054b50, true); end.setUint16(8, files.length, true); end.setUint16(10, files.length, true);
  end.setUint32(12, size, true); end.setUint32(16, offset, true);
  return new Blob([...parts, ...central, end.buffer], {type: 'application/zip'});
}
