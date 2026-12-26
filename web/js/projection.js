// Camera projection: the photo traced on a camera (its plate) is thrown from that camera onto the clay, as a slide projector would.
// Every clay surface the camera sees, facing it and not hidden behind something else, takes the colours of the photo there, fitted
// to the frame exactly as the plate is shown over the camera's view (contained, then its size and shift). The set then looks like the
// real place from near that camera, and a captured frame carries those colours to Restore.
import * as THREE from 'three';

export const MAX_PROJECTORS = 4;
const DEPTH_SIZE = 1024;

// One set of uniforms shared by every clay material: the projectors are the same for the whole set.
const blank = new THREE.DataTexture(new Uint8Array([0, 0, 0, 255]), 1, 1);
blank.needsUpdate = true;
export const projectionUniforms = {
  uProjOn: {value: new Array(MAX_PROJECTORS).fill(0)},
  uProjMatrix: {value: Array.from({length: MAX_PROJECTORS}, () => new THREE.Matrix4())},
  uProjPos: {value: Array.from({length: MAX_PROJECTORS}, () => new THREE.Vector3())},
  uProjRect: {value: Array.from({length: MAX_PROJECTORS}, () => new THREE.Vector4(0.5, 0.5, 1, 1))},
  uProjRange: {value: Array.from({length: MAX_PROJECTORS}, () => new THREE.Vector2(0.05, 100))},
  ...Object.fromEntries(Array.from({length: MAX_PROJECTORS}, (_, index) => [[`uProjMap${index}`, {value: blank}], [`uProjDepth${index}`, {value: blank}]]).flat()),
};

const fragmentBlock = (index) => `
  {
    vec4 clip = uProjMatrix[${index}] * vec4(vProjWorld, 1.0);
    if (uProjOn[${index}] > 0.5 && clip.w > 0.0) {
      vec3 ndc = clip.xyz / clip.w;
      vec2 frame = vec2(ndc.x * 0.5 + 0.5, 0.5 - ndc.y * 0.5);
      vec2 picture = (frame - uProjRect[${index}].xy) / uProjRect[${index}].zw + 0.5;
      if (all(greaterThanEqual(frame, vec2(0.0))) && all(lessThanEqual(frame, vec2(1.0)))
          && all(greaterThanEqual(picture, vec2(0.0))) && all(lessThanEqual(picture, vec2(1.0)))) {
        float near = uProjRange[${index}].x, far = uProjRange[${index}].y;
        float seen = texture2D(uProjDepth${index}, vec2(frame.x, 1.0 - frame.y)).r;
        float here = ndc.z * 0.5 + 0.5;
        float seenDistance = near * far / (far - seen * (far - near));
        float hereDistance = near * far / (far - here * (far - near));
        float facing = dot(normalize(vProjNormal), normalize(uProjPos[${index}] - vProjWorld));
        if (hereDistance - seenDistance < 0.02 + 0.01 * hereDistance && facing > 0.08) {
          float weight = facing * facing;
          projSum += texture2D(uProjMap${index}, vec2(picture.x, 1.0 - picture.y)).rgb * weight;
          projWeight += weight;
        }
      }
    }
  }`;

// Teaches a clay material to take the projected photos (see projectionUniforms).
export function withProjection(material) {
  material.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, projectionUniforms);
    shader.vertexShader = shader.vertexShader
      .replace('#include <common>', '#include <common>\nvarying vec3 vProjWorld;\nvarying vec3 vProjNormal;')
      .replace('#include <project_vertex>', '#include <project_vertex>\nvProjWorld = (modelMatrix * vec4(transformed, 1.0)).xyz;\nvProjNormal = normalize(mat3(modelMatrix) * objectNormal);');
    const declarations = [
      'varying vec3 vProjWorld;', 'varying vec3 vProjNormal;',
      `uniform float uProjOn[${MAX_PROJECTORS}];`, `uniform mat4 uProjMatrix[${MAX_PROJECTORS}];`, `uniform vec3 uProjPos[${MAX_PROJECTORS}];`,
      `uniform vec4 uProjRect[${MAX_PROJECTORS}];`, `uniform vec2 uProjRange[${MAX_PROJECTORS}];`,
      ...Array.from({length: MAX_PROJECTORS}, (_, index) => `uniform sampler2D uProjMap${index};\nuniform sampler2D uProjDepth${index};`)].join('\n');
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <common>', `#include <common>\n${declarations}`)
      .replace('#include <color_fragment>', `#include <color_fragment>
  vec3 projSum = vec3(0.0);
  float projWeight = 0.0;
  ${Array.from({length: MAX_PROJECTORS}, (_, index) => fragmentBlock(index)).join('\n')}
  vec3 projPhoto = projWeight > 0.0 ? projSum / projWeight : vec3(0.0);
  float projHit = projWeight > 0.0 ? 1.0 : 0.0;
  // A photo already has its light: it is shown mostly as it is (emissive), with a little of the set's light for the shape.
  diffuseColor.rgb = mix(diffuseColor.rgb, projPhoto * 0.3, projHit);`)
      .replace('#include <emissivemap_fragment>', '#include <emissivemap_fragment>\n  totalEmissiveRadiance += projPhoto * 0.75 * projHit;');
  };
  material.customProgramCacheKey = () => 'clay-projection';
  return material;
}

// The projectors of a set: the cameras that project their photo, with the depth of what each sees (to leave out what is hidden).
export class Projection {
  constructor(stage) {
    this.stage = stage;
    this.slots = Array.from({length: MAX_PROJECTORS}, () => {
      const target = new THREE.WebGLRenderTarget(DEPTH_SIZE, DEPTH_SIZE);
      target.depthTexture = new THREE.DepthTexture(DEPTH_SIZE, DEPTH_SIZE);
      target.depthTexture.type = THREE.UnsignedIntType;
      return {target, camera: new THREE.PerspectiveCamera(), key: ''};
    });
    this.textures = new Map();  // plate path -> texture (loading or loaded)
    this.depthMaterial = new THREE.MeshBasicMaterial({colorWrite: false});
    this.key = '';
  }

  texture(path) {
    if (!this.textures.has(path)) {
      const texture = new THREE.TextureLoader().load(this.stage.fileUrl(path), () => { this.key = ''; this.stage.requestRender(); });
      texture.colorSpace = THREE.SRGBColorSpace;
      this.textures.set(path, texture);
    }
    const texture = this.textures.get(path);
    return texture.image?.width ? texture : null;
  }

  // Brings the projectors up to date with the set: a depth picture from each projecting camera, again only when something changed.
  update() {
    const stage = this.stage;
    const entries = [...stage.cameras.values()].filter((entry) => entry.data.project && entry.data.plate).slice(0, MAX_PROJECTORS);
    const uniforms = projectionUniforms;
    const key = entries.length ? JSON.stringify([stage.aspect, entries.map((entry) => entry.data),
      [...stage.objects.values()].map((entry) => [entry.data.position, entry.data.rotation, entry.data.scale, entry.data.size, entry.data.hidden, entry.data.src, entry.signature])]) : '';
    if (key === this.key) return;
    this.key = key;
    uniforms.uProjOn.value.fill(0);
    if (!entries.length) return;
    const renderer = stage.renderer;
    const aspect = stage.frameAspect();
    const before = {target: renderer.getRenderTarget(), clipping: renderer.clippingPlanes, override: stage.scene.overrideMaterial,
      background: stage.scene.background, helpers: stage.helpers.visible, grid: stage.grid.visible};
    stage.helpers.visible = false;
    stage.grid.visible = false;
    stage.scene.overrideMaterial = this.depthMaterial;
    stage.scene.background = null;
    entries.forEach((entry, index) => {
      const texture = this.texture(entry.data.plate);
      if (!texture) { this.key = ''; return; }  // tried again once the photo has loaded
      const slot = this.slots[index];
      const camera = slot.camera;
      camera.fov = entry.camera.fov;
      camera.aspect = aspect;
      camera.near = Math.max(0.05, entry.camera.near);
      camera.far = 120;
      camera.position.copy(entry.camera.position);
      camera.quaternion.copy(entry.camera.quaternion);
      camera.updateProjectionMatrix();
      camera.updateMatrixWorld(true);
      slot.target.setSize(DEPTH_SIZE, Math.max(64, Math.round(DEPTH_SIZE / aspect)));
      const removed = stage.removedNodes(entry);
      for (const node of removed) node.visible = false;
      renderer.clippingPlanes = stage.cutPlanes(entry);
      renderer.setRenderTarget(slot.target);
      renderer.clear();
      renderer.render(stage.scene, camera);
      for (const node of removed) node.visible = true;
      // The photo fitted to the frame as the plate is shown: contained, then its size and its shift (shares of the frame).
      const imageAspect = texture.image.width / texture.image.height;
      const scale = entry.data.plate_scale || 1;
      uniforms.uProjRect.value[index].set(0.5 + (entry.data.plate_x || 0), 0.5 + (entry.data.plate_y || 0),
        Math.min(1, imageAspect / aspect) * scale, Math.min(1, aspect / imageAspect) * scale);
      uniforms.uProjMatrix.value[index].multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse);
      uniforms.uProjPos.value[index].copy(camera.position);
      uniforms.uProjRange.value[index].set(camera.near, camera.far);
      uniforms[`uProjMap${index}`].value = texture;
      uniforms[`uProjDepth${index}`].value = slot.target.depthTexture;
      uniforms.uProjOn.value[index] = 1;
    });
    renderer.setRenderTarget(before.target);
    renderer.clippingPlanes = before.clipping;
    stage.scene.overrideMaterial = before.override;
    stage.scene.background = before.background;
    stage.helpers.visible = before.helpers;
    stage.grid.visible = before.grid;
  }
}
