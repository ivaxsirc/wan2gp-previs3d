// v300 (the user, after PortraitOrbit and Dessindai: «can you put something like this in Previs?»): a portrait studio for one figure.
// A copy of the figure as it stands in the set (its pose, its realistic body or 3D character), alone, on a studio backdrop: one-click
// cameras (front, three-quarter, profile, back; whole body or head and shoulders), four ways of seeing it (as it is, white clay,
// wireframe, skeleton), a key light that turns round it, a rim light, the lens, and pictures to save, one or every view at once.
import * as THREE from 'three';
import {OrbitControls} from './../vendor/three/addons/OrbitControls.js';

const DEG = Math.PI / 180;
export const STUDIO_VIEWS = {front: 0, three_quarter: 45, profile: 90, back: 180, three_quarter_left: -45, profile_left: -90};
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
  constructor(host, sourceNode, {width = 640, height = 800} = {}) {
    this.host = host;
    this.width = width;
    this.height = height;
    this.renderer = new THREE.WebGLRenderer({antialias: true, preserveDrawingBuffer: true});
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

    // The subject: a copy of the figure as it stands in the set, put on the studio's floor at the middle, facing +z
    sourceNode.updateMatrixWorld(true);
    const copy = sourceNode.clone(true);
    copy.traverse((child) => { if (child.userData?.helper) child.visible = false; });
    const where = new THREE.Vector3(), turn = new THREE.Quaternion(), size = new THREE.Vector3();
    sourceNode.matrixWorld.decompose(where, turn, size);
    copy.position.set(0, 0, 0);
    copy.quaternion.identity();
    this.subject = new THREE.Group();
    this.subject.add(copy);
    this.scene.add(this.subject);
    this.subject.updateMatrixWorld(true);
    this.meshes = [];
    copy.traverse((child) => {
      if (child.isMesh && child.visible && !this.helperBranch(child)) {
        child.castShadow = true;
        child.receiveShadow = true;
        this.meshes.push({mesh: child, material: child.material});
      }
    });
    this.bounds = new THREE.Box3();
    for (const {mesh} of this.meshes) this.bounds.expandByObject(mesh);
    if (this.bounds.isEmpty()) this.bounds.setFromCenterAndSize(new THREE.Vector3(0, 0.85, 0), new THREE.Vector3(0.5, 1.7, 0.3));
    this.joints = {};
    copy.traverse((child) => { if (child.name && !child.isMesh) this.joints[child.name] = child; });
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
    const reframe = ['view', 'framing', 'lens'].some((key) => key in changes && changes[key] !== this.state[key]);
    Object.assign(this.state, changes);
    this.apply(reframe);
  }

  apply(reframe = true) {
    const s = this.state;
    for (const {mesh, material} of this.meshes) {
      mesh.material = s.mode === 'clay' ? this.materials.clay : s.mode === 'wire' ? this.materials.wire : s.mode === 'skeleton' ? this.materials.ghost : material;
      mesh.castShadow = s.mode !== 'wire' && s.mode !== 'skeleton';
    }
    this.skeleton.visible = s.mode === 'skeleton';
    this.scene.background = new THREE.Color(STUDIO_BACKDROPS[s.backdrop] ?? STUDIO_BACKDROPS.grey);
    this.floor.visible = s.floor && s.backdrop !== 'green';
    const centre = this.bounds.getCenter(new THREE.Vector3());
    const tall = this.bounds.max.y - Math.max(0, this.bounds.min.y);
    // the key light: from the front-side, turned round the subject (degrees from the front) and raised
    const azimuth = s.light * DEG, elevation = s.lightHeight * DEG;
    this.key.position.set(Math.sin(azimuth) * Math.cos(elevation), Math.sin(elevation), Math.cos(azimuth) * Math.cos(elevation)).multiplyScalar(6).add(centre);
    this.key.target.position.copy(centre);
    this.rimLight.visible = s.rim;
    this.rimLight.position.set(-Math.sin(azimuth) * 3, centre.y + tall * 0.6, -4).add(new THREE.Vector3(centre.x, 0, centre.z));
    this.rimLight.target.position.copy(centre);
    this.camera.fov = 2 * Math.atan(24 / 2 / s.lens) / DEG;  // the lens on a full-frame camera (36 x 24 mm), the frame tall
    this.camera.aspect = this.width / this.height;
    this.camera.updateProjectionMatrix();
    if (reframe) this.frame();
    this.render();
  }

  // The camera for the view chosen: round the subject at the angle of the view, at the distance where the lens fills the frame with it
  frame() {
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
  async picture(width = 1024, height = 1280) {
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
    for (const {mesh, material} of this.meshes) mesh.material = material;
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
