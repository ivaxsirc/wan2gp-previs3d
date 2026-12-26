// Clay furniture: a chair, a bed or a car instead of a plain block, built from simple parts and fitted exactly to the object's size
// (w across, h high, d deep), so the depth map and the clay frame show what each thing is while every measurement stays as laid out.
// Everything stands on its bottom centre and faces +Z, like the figures: a chair's back, a bed's headboard, a sofa's back are at -Z.

import * as THREE from 'three';
import {mergeGeometries} from './../vendor/three/addons/BufferGeometryUtils.js';

export const SHAPES = ['chair', 'armchair', 'sofa', 'stool', 'bench', 'table', 'desk', 'bed', 'nightstand', 'wardrobe', 'cabinet', 'shelf',
  'counter', 'fridge', 'toilet', 'sink', 'bathtub', 'shower', 'tv', 'car', 'lamp', 'plant', 'lounger', 'rug', 'pouf', 'picture', 'door',
  'window', 'hob', 'kitchen_sink', 'glass_wall', 'monitor', 'beam', 'pendant'];  // v206: an office's glass, screens and ceiling

// How a shape can look, beyond its size: Deepy picks these from a photo, the inspector changes them. The first value of each is the
// default, "auto" the one the size suggests; a builder reads them from its options (style.headboard, style.doors...).
export const STYLES = {
  bed: {headboard: ['tall', 'low', 'none'], padded: ['no', 'yes'], base: ['legs', 'plinth']},
  wardrobe: {doors: ['auto', '1', '2', '3', '4', '5', '6'], drawers: ['0', '1', '2'], fluted: ['no', 'yes'], built_in: ['no', 'yes']},
  cabinet: {fronts: ['drawers', 'doors'], count: ['auto', '1', '2', '3', '4'], base: ['plinth', 'legs']},
  nightstand: {body: ['drawer', 'open'], base: ['legs', 'plinth']},
  table: {tiers: ['1', '2'], legs: ['four', 'pedestal'], top: ['square', 'round']},
  sofa: {arms: ['yes', 'no'], part: ['sofa', 'chaise']},
  armchair: {arms: ['yes', 'no']},
  pouf: {form: ['auto', 'round', 'square']},
  tv: {mount: ['auto', 'wall', 'stand']},
  window: {ledge: ['thin', 'deep'], blind: ['no', 'yes'], panes: ['auto', 'grid', 'large']},
  glass_wall: {rail: ['yes', 'no'], blind: ['no', 'yes']},  // v206
  pendant: {form: ['linear', 'dome']},  // v206
};
// A style kept on an object, cleaned to the keys and values its shape has (anything else is dropped).
export function styleFor(shape, style) {
  const known = STYLES[shape] || {}, clean = {};
  for (const [key, values] of Object.entries(known)) clean[key] = values.includes(String(style?.[key])) ? String(style[key]) : values[0];
  return clean;
}

// From the object's name, in Catalan, Spanish or English. More particular names first: a "bedside table" is not a table.
const KEYWORDS = [
  ['picture', /\b(quadre|quadres|cuadro|cuadros|pintura|lamina|laminas|poster|painting|picture|frame|mirall|espejo|mirror|retrat|retrats|retrato|retratos|portrait|portraits)\b/],  // v94: portraits too
  ['pouf', /\b(puf|pufs|pouf|poufs|ottoman|reposapeus)\b/],
  ['nightstand', /\b(tauleta de nit|tauleta|mesita|mesilla|nightstand|bedside)\b/],
  ['tv', /\b(moble (de )?(la )?tv|moble (de )?(la )?tele|mueble (de )?(la )?tv|tv stand|tv unit)\b/, 'cabinet'],
  ['table', /\b(taula de (centre|jardi|menjador|cafe)|mesa de (centro|jardin|comedor)|coffee table|side table|dining table)\b/],
  ['lounger', /\b(gandula|tumbona|hamaca|sun ?lounger|lounger|deck ?chair)\b/],
  ['armchair', /\b(butaca|sillon|armchair)\b/],
  ['sofa', /\b(sofa|sofas|couch|settee)\b/],
  ['stool', /\b(tamboret|taburete|stool)\b/],
  ['chair', /\b(cadira|cadires|silla|sillas|chair|chairs)\b/],
  ['bench', /\b(banc|banco|bench)\b/],
  // v206: an office: its screens, its filing cabinets, its glass partitions, its ceiling (before «desk», «lamp», «cabinet», «window»)
  ['monitor', /\b(ordinador|ordinadors|ordenador|ordenadores|pantalla|pantalles|pantallas|monitor|monitors|monitores|computer|computers|pc|imac)\b/],
  ['cabinet', /\b(arxivador|arxivadors|archivador|archivadores|filing cabinet|file cabinet)\b/],
  ['glass_wall', /\b(mampara|mampares|mamparas|envidrament|paret de vidre|pared de vidrio|glass wall|glass partition|partition)\b/],
  ['beam', /\b(biga|bigues|viga|vigas|beam|beams|truss|gelosia|celosia)\b/],
  ['pendant', /\b(llum penjant|llums penjants|lampada penjant|lampades penjants|lampara colgante|lamparas colgantes|colgante|colgantes|pendant|pendants|suspension)\b/],
  ['desk', /\b(escriptori|escritorio|desk)\b/],
  // v201: on a counter, pieces of their own (before «counter» and «sink»: «pica de cuina» is no washbasin)
  ['hob', /\b(fogons|fogo|foc|focs|vitro|vitroceramica|placa|plaques|induccio|induccion|hob|cooktop|fuegos|fogones|stove)\b/],
  ['kitchen_sink', /\b(pica de cuina|piques de cuina|aiguera|aigueres|fregadero|fregaderos|kitchen sink)\b/],
  ['counter', /\b(taulell|taulells|encimera|countertop|counter|illa|isla|island|moble de cuina|mueble de cocina|kitchen unit)\b/],
  ['table', /\b(taula|taules|mesa|mesas|table|tables)\b/],
  ['bed', /\b(llit|llits|cama|camas|bed|beds|bunk)\b/],
  ['fridge', /\b(nevera|frigorific|frigorifico|fridge|refrigerator)\b/],
  ['wardrobe', /\b(armari|armario|wardrobe|closet)\b/],
  ['cabinet', /\b(calaixera|comoda|comoda|aparador|bufet|dresser|sideboard|cabinet|chest of drawers|cajonera)\b/],
  ['shelf', /\b(prestatgeria|prestatge|llibreria|estanteria|estante|libreria|bookcase|bookshelf|shelf|shelves)\b/],
  ['toilet', /\b(vater|water|wc|inodor|inodoro|toilet)\b/],
  ['bathtub', /\b(banyera|banera|bathtub|bath ?tub|tub)\b/],
  ['shower', /\b(dutxa|ducha|plat de dutxa|shower)\b/],
  ['sink', /\b(pica|piques|lavamans|lavabo|lavabos|washbasin|basin|sink|vanity)\b/],
  ['tv', /\b(tv|tele|televisio|televisor|television)\b/],
  ['car', /\b(cotxe|cotxes|coche|coches|car|cars|automobil|vehicle|vehiculo|suv|sedan)\b/],
  ['lamp', /\b(lampada|lampara|lamp|llum de peu|floor lamp)\b/],
  ['plant', /\b(planta|plantes|test|testos|maceta|torreta|plant|plants|potted)\b/],
  ['rug', /\b(catifa|alfombra|rug|carpet)\b/],
  ['window', /\b(finestra|finestres|ventana|ventanas|window|windows|balco|balcon)\b/],
  ['door', /\b(porta|portes|puerta|puertas|door|doors)\b/],
];

const plain = (text) => String(text || '').toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '');

// The shape an object is drawn with: the one chosen in the inspector, else the one its name suggests, else none (a plain block).
export function shapeFor(data) {
  if (data.shape === 'box') return '';
  if (SHAPES.includes(data.shape)) return data.shape;
  if (!['box', 'asset'].includes(data.type)) return '';
  const name = plain(data.name);
  for (const [shape, pattern, instead] of KEYWORDS) {
    if (!pattern.test(name)) continue;
    const found = instead || shape;
    // "planta" is also a floor of a house, "illa" an island in the garden: only when the size suits the thing.
    const {w, h, d} = data.size || {};
    if (found === 'plant' && (w > 1.5 || d > 1.5 || h > 3)) return '';
    if (found === 'counter' && h > 1.3) return '';
    if (found === 'rug' && h > 0.1) return '';
    return found;
  }
  return '';
}

// Furniture that is wider than deep (a sofa, a counter, a wardrobe) or deeper than wide (a bed, a car, a bathtub). Laid out the other way
// round (a sofa 0.9 wide and 2.2 deep, along a side wall), it is built turned a quarter, inside the same size, instead of stretched.
const WIDE = ['sofa', 'bench', 'counter', 'wardrobe', 'cabinet', 'desk', 'tv', 'shelf', 'glass_wall', 'monitor', 'beam', 'pendant'];
const LONG = ['bed', 'car', 'bathtub', 'lounger'];
// Things on or in a wall: never turned, whatever their proportions.
export function needsTurn(shape, {w, d}) {
  return (WIDE.includes(shape) && d > w * 1.2) || (LONG.includes(shape) && w > d * 1.2);
}

// turn: 0, or 90 (built with its back towards -X, its front towards +X) or -90 (back towards +X).
// How many seats a sofa or bench has, from its name: "Sofà 3 places", "sofá de dos plazas", "3-seater sofa".
const NUMBERS = {un: 1, una: 1, one: 1, dos: 2, dues: 2, two: 2, tres: 3, three: 3, quatre: 4, cuatro: 4, four: 4, cinc: 5, cinco: 5, five: 5};
export function seatsFor(data) {
  const match = plain(data.name).match(/\b(\d|un|una|one|dos|dues|two|tres|three|quatre|cuatro|four|cinc|cinco|five)[ -]?(places|plaza|plazas|seients|seient|seater|seat|seats|persones|personas)\b/);
  if (!match) return 0;
  return Number(match[1]) || NUMBERS[match[1]] || 0;
}

// Where a flat thing shows its picture (cut from a photo of the room): the canvas of a painting, the screen of a TV, the leaf of a door,
// the doors of a wardrobe. {x, y, z, w, h}: the middle of that face, facing +Z, in the shape's own frame (before any quarter turn).
export function faceFor(shape, {w, h, d}, style = {}) {
  const Z0 = -d / 2, Z1 = d / 2;
  if (shape === 'picture') {
    const frame = Math.min(0.05, w * 0.08, h * 0.08), depth = Math.max(0.015, Math.min(d, 0.05));
    return {x: 0, y: h / 2, z: Z0 + depth * 0.6 + 0.002, w: w - 2 * frame, h: h - 2 * frame};
  }
  if (shape === 'tv') {
    const panel = Math.min(0.06, d);
    if (style?.mount === 'stand' || (style?.mount !== 'wall' && d > 0.15)) {
      const screen = Math.min(h, w * 0.6);
      return {x: 0, y: h - screen / 2, z: panel / 2 + 0.002, w, h: screen};
    }
    return {x: 0, y: h / 2, z: Z0 + panel + 0.002, w, h};
  }
  if (shape === 'door') {
    const jamb = 0.05, leaf = Math.min(0.045, d * 0.5);
    return {x: 0, y: (h - jamb) / 2, z: leaf / 2 + 0.002, w: w - 2 * jamb, h: h - jamb};
  }
  if (shape === 'wardrobe') return {x: 0, y: h / 2, z: Z1 + 0.003, w, h};
  return null;
}

export function furnitureGeometry(shape, size, turn = 0, options = {}) {
  if (turn) {
    const geometry = furnitureGeometry(shape, {w: size.d, h: size.h, d: size.w}, 0, options);
    return geometry && geometry.rotateY(turn * Math.PI / 180);
  }
  const build = BUILDERS[shape];
  if (!build) return null;
  const {w, h, d} = size;
  const parts = [];
  const X0 = -w / 2, X1 = w / 2, Z0 = -d / 2, Z1 = d / 2;
  // A block between two corners, in metres from the object's bottom centre.
  const box = (x0, x1, y0, y1, z0, z1) => {
    const sx = Math.abs(x1 - x0), sy = Math.abs(y1 - y0), sz = Math.abs(z1 - z0);
    if (sx < 1e-3 || sy < 1e-3 || sz < 1e-3) return;
    parts.push(new THREE.BoxGeometry(sx, sy, sz).translate((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2));
  };
  const cylinder = (x, z, rx, rz, y0, y1, segments = 20, top = 1) => {
    if (y1 - y0 < 1e-3) return;
    const geometry = new THREE.CylinderGeometry(top, 1, 1, segments);
    geometry.scale(rx, y1 - y0, rz).translate(x, (y0 + y1) / 2, z);
    parts.push(geometry);
  };
  // A block whose top is narrower front to back (a car's cabin): the top face runs from tz0 to tz1.
  const tapered = (x0, x1, y0, y1, z0, z1, tz0, tz1) => {
    const geometry = new THREE.BoxGeometry(1, 1, 1);
    const position = geometry.attributes.position;
    for (let index = 0; index < position.count; index++) {
      const top = position.getY(index) > 0, front = position.getZ(index) > 0;
      position.setXYZ(index, position.getX(index) > 0 ? x1 : x0, top ? y1 : y0, top ? (front ? tz1 : tz0) : (front ? z1 : z0));
    }
    geometry.computeVertexNormals();
    parts.push(geometry);
  };
  // v206: a bar from one point to another across the object's width and height (a truss's diagonal), t thick, from z0 to z1 deep
  const strut = (x0, y0, x1, y1, z0, z1, t) => {
    const length = Math.hypot(x1 - x0, y1 - y0);
    if (length < 1e-3) return;
    parts.push(new THREE.BoxGeometry(length, t, Math.abs(z1 - z0)).rotateZ(Math.atan2(y1 - y0, x1 - x0)).translate((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2));
  };
  const sphere = (x, y, z, rx, ry, rz) => parts.push(new THREE.SphereGeometry(1, 18, 12).scale(rx, ry, rz).translate(x, y, z));
  const wheel = (x, z, radius, width) => {
    const geometry = new THREE.CylinderGeometry(radius, radius, width, 20).rotateZ(Math.PI / 2).translate(x, radius, z);
    parts.push(geometry);
  };
  // Four legs inset from the corners of a footprint, from the floor up to a height.
  const legs = (top, thick = Math.min(0.05, w * 0.08, d * 0.08), inset = thick * 0.4, x0 = X0, x1 = X1, z0 = Z0, z1 = Z1) => {
    for (const x of [x0 + inset, x1 - inset - thick]) for (const z of [z0 + inset, z1 - inset - thick]) box(x, x + thick, 0, top, z, z + thick);
  };
  build({w, h, d, X0, X1, Z0, Z1, box, cylinder, wheel, legs, tapered, sphere, strut}, {...options, style: styleFor(shape, options.style)});
  if (!parts.length) return null;
  const geometry = mergeGeometries(parts.map((part) => part.toNonIndexed()), false);
  for (const part of parts) part.dispose();
  return geometry;
}

const BUILDERS = {
  chair({w, h, d, X0, X1, Z0, Z1, box, legs}) {
    const seat = Math.min(0.47, h * 0.52), thick = Math.min(0.05, h * 0.06), back = Math.min(0.06, d * 0.12);
    legs(seat - thick);
    box(X0, X1, seat - thick, seat, Z0, Z1);
    box(X0, X1, seat, h, Z0, Z0 + back);  // the back, on the -Z side
  },
  armchair({w, h, d, X0, X1, Z0, Z1, box}, {style} = {}) {
    const seat = Math.min(0.45, h * 0.5), arm = style?.arms === 'no' ? 0 : Math.min(0.16, w * 0.18), back = Math.min(0.22, d * 0.25), armTop = Math.min(h, seat + 0.2);
    box(X0 + arm, X1 - arm, 0.08, seat, Z0 + back, Z1);
    box(X0, X1, 0.08, h, Z0, Z0 + back);
    box(X0, X0 + arm, 0.08, armTop, Z0, Z1); box(X1 - arm, X1, 0.08, armTop, Z0, Z1);
    for (const x of [X0 + 0.02, X1 - 0.06]) for (const z of [Z0 + 0.02, Z1 - 0.06]) box(x, x + 0.04, 0, 0.08, z, z + 0.04);
  },
  sofa({w, h, d, X0, X1, Z0, Z1, box}, {seats, style} = {}) {
    // Thin straight arms, a cushion and a front panel per seat, a back cushion per seat against a thin back frame, short legs.
    const leg = Math.min(0.12, h * 0.14), arm = style?.arms === 'no' ? 0 : Math.min(0.12, w * 0.06), back = Math.min(0.24, d * 0.27);
    const base = Math.min(0.32, h * 0.38), seat = Math.min(0.46, h * 0.54), armTop = Math.min(h - 0.12, seat + 0.2), gap = 0.008;
    if (style?.part === 'chaise') {
      // v202 (the user: «it is a chaise longue sofa»): the long seat in front of the sofa: its base, one long cushion, its legs;
      // no back, no arms (the sofa's back is behind it)
      box(X0, X1, leg, base, Z0, Z1 - 0.02);
      box(X0 + gap, X1 - gap, base, seat, Z0, Z1);
      for (const x of [X0 + 0.04, X1 - 0.08]) for (const z of [Z0 + 0.04, Z1 - 0.1]) box(x, x + 0.04, 0, leg, z, z + 0.04);
      return;
    }
    const inner = w - 2 * arm;
    const count = Math.max(1, Math.min(5, seats || Math.round(inner / 0.62)));
    const span = inner / count;
    box(X0 + arm, X1 - arm, leg, h, Z0, Z0 + 0.06);  // the back frame
    for (let index = 0; index < count; index++) {
      const x0 = X0 + arm + span * index + gap, x1 = X0 + arm + span * (index + 1) - gap;
      box(x0, x1, leg, base, Z0 + 0.06, Z1 - 0.02);         // front panel under the seat, set back a little
      box(x0, x1, base, seat, Z0 + back, Z1);                // seat cushion
      box(x0, x1, seat, h - 0.02, Z0 + 0.06, Z0 + back);     // back cushion
    }
    if (arm) { box(X0, X0 + arm, leg, armTop, Z0, Z1); box(X1 - arm, X1, leg, armTop, Z0, Z1); }
    for (const x of [X0 + Math.max(arm, 0.08) * 0.5, X1 - Math.max(arm, 0.08) * 0.5 - 0.04]) for (const z of [Z0 + 0.06, Z1 - 0.1]) box(x, x + 0.04, 0, leg, z, z + 0.04);
  },
  stool({w, h, X0, X1, Z0, Z1, box, cylinder, legs}) {
    const thick = Math.min(0.05, h * 0.07);
    cylinder(0, 0, w / 2, (Z1 - Z0) / 2, h - thick, h, 24);
    legs(h - thick, Math.min(0.035, w * 0.1), w * 0.12);
    box(X0 + w * 0.15, X1 - w * 0.15, h * 0.3, h * 0.3 + 0.02, -0.01, 0.01);  // a footrest
  },
  bench({h, X0, X1, Z0, Z1, box}) {
    const thick = Math.min(0.06, h * 0.12);
    box(X0, X1, h - thick, h, Z0, Z1);
    box(X0 + 0.05, X0 + 0.11, 0, h - thick, Z0 + 0.03, Z1 - 0.03); box(X1 - 0.11, X1 - 0.05, 0, h - thick, Z0 + 0.03, Z1 - 0.03);
  },
  table({w, h, d, X0, X1, Z0, Z1, box, legs, cylinder}, {style} = {}) {
    const top = Math.min(0.05, h * 0.07), leg = Math.min(0.07, w * 0.08, d * 0.08);
    const round = style?.top === 'round', pedestal = style?.legs === 'pedestal';
    if (round) cylinder(0, 0, w / 2, d / 2, h - top, h, 32); else box(X0, X1, h - top, h, Z0, Z1);
    if (style?.tiers === '2') {  // a second shelf low down
      const y = Math.min(0.25, h * 0.35);
      if (round) cylinder(0, 0, w / 2 - leg, d / 2 - leg, y - top, y, 32); else box(X0 + leg * 0.5, X1 - leg * 0.5, y - top, y, Z0 + leg * 0.5, Z1 - leg * 0.5);
    }
    if (pedestal) {
      cylinder(0, 0, Math.min(0.06, w * 0.12), Math.min(0.06, d * 0.12), 0, h - top, 20);
      cylinder(0, 0, Math.min(w, d) * 0.3, Math.min(w, d) * 0.3, 0, 0.03, 24);
      return;
    }
    if (round) {
      const rx = w / 2 * 0.62, rz = d / 2 * 0.62;
      for (const [sx, sz] of [[1, 1], [1, -1], [-1, 1], [-1, -1]]) box(sx * rx - leg / 2, sx * rx + leg / 2, 0, h - top, sz * rz - leg / 2, sz * rz + leg / 2);
      return;
    }
    legs(h - top, leg, leg * 0.8);
    box(X0 + leg, X1 - leg, h - top - 0.08, h - top, Z0 + leg * 0.8, Z0 + leg * 1.2);  // the apron, front and back
    box(X0 + leg, X1 - leg, h - top - 0.08, h - top, Z1 - leg * 1.2, Z1 - leg * 0.8);
  },
  desk({w, h, d, X0, X1, Z0, Z1, box}) {
    const top = Math.min(0.04, h * 0.06), drawers = Math.min(0.42, w * 0.32);
    box(X0, X1, h - top, h, Z0, Z1);
    box(X1 - drawers, X1, 0, h - top, Z0 + 0.02, Z1 - 0.02);  // a drawer unit on the right
    for (let index = 1; index < 3; index++) box(X1 - drawers + 0.02, X1 - 0.02, (h - top) * index / 3 - 0.006, (h - top) * index / 3, Z1 - 0.02, Z1 - 0.01);
    box(X0, X0 + 0.04, 0, h - top, Z0 + 0.02, Z1 - 0.02);
    box(X0 + 0.04, X1 - drawers, h * 0.45, h - top, Z0 + 0.02, Z0 + 0.04);  // modesty panel at the back
  },
  bed({w, h, d, X0, X1, Z0, Z1, box}, {style} = {}) {
    // A frame, a mattress with pillows, and a headboard at -Z: tall (about a metre whatever the mattress height), low, or none; padded is
    // thick, with a rolled top; on a plinth the frame goes down to the floor.
    const frame = Math.min(0.3, h * 0.55), padded = style?.padded === 'yes', kind = style?.headboard || 'tall';
    const head = kind === 'none' ? 0.02 : padded ? Math.min(0.14, d * 0.08) : Math.min(0.08, d * 0.05);
    const headTop = kind === 'none' ? frame : kind === 'low' ? h + 0.22 : Math.max(h + 0.4, Math.min(1.1, h * 2.2));
    const plinth = style?.base === 'plinth';
    box(X0, X1, plinth ? 0 : 0.06, frame, Z0 + head, Z1);
    if (padded && kind !== 'none') box(X0 - 0.02, X1 + 0.02, headTop - 0.06, headTop + 0.02, Z0 - 0.01, Z0 + head + 0.02);  // the rolled top
    box(X0 + 0.03, X1 - 0.03, frame, h, Z0 + head + 0.02, Z1 - 0.03);
    box(X0, X1, 0, headTop, Z0, Z0 + head);
    const pillows = w > 1.2 ? 2 : 1, gap = 0.08, pw = (w - 0.2 - gap * (pillows - 1)) / pillows;
    for (let index = 0; index < pillows; index++) {
      const x = X0 + 0.1 + index * (pw + gap);
      box(x, x + pw, h, h + 0.12, Z0 + head + 0.08, Z0 + head + 0.5);
    }
    box(X0 + 0.02, X1 - 0.02, h - 0.02, h + 0.04, Z0 + head + 0.65, Z1 - 0.02);  // the turned-down cover
    if (!plinth) for (const x of [X0 + 0.03, X1 - 0.08]) box(x, x + 0.05, 0, 0.06, Z1 - 0.08, Z1 - 0.03);
  },
  nightstand({w, h, X0, X1, Z0, Z1, box}, {style} = {}) {
    const plinth = style?.base === 'plinth', foot = plinth ? 0 : Math.min(0.1, h * 0.18), thick = 0.02;
    if (style?.body === 'open') {  // open shelves between two sides: a top, a middle shelf and a bottom one
      box(X0, X0 + thick, foot, h, Z0, Z1); box(X1 - thick, X1, foot, h, Z0, Z1);
      for (const y of [foot, (foot + h) / 2, h - thick]) box(X0 + thick, X1 - thick, y, y + thick, Z0, Z1);
    } else {
      box(X0, X1, foot, h, Z0, Z1);
      box(X0 + 0.03, X1 - 0.03, (foot + h) / 2 - 0.006, (foot + h) / 2, Z1, Z1 + 0.008);
    }
    if (!plinth) for (const x of [X0 + 0.02, X1 - 0.05]) for (const z of [Z0 + 0.02, Z1 - 0.05]) box(x, x + 0.03, 0, foot, z, z + 0.03);
  },
  wardrobe({w, h, X0, X1, Z0, Z1, box}, {style} = {}) {
    const plinth = 0.08, doors = Number(style?.doors) || Math.max(2, Math.round(w / 0.5));
    const drawers = Number(style?.drawers) || 0, drawer = 0.22, bottom = plinth + drawers * drawer;
    box(X0, X1, plinth, h, Z0, Z1 - 0.02);
    box(X0 + 0.03, X1 - 0.03, 0, plinth, Z0, Z1 - 0.06);
    for (let index = 0; index < drawers; index++) {  // a row of drawers along the bottom
      const y0 = plinth + index * drawer + 0.004;
      box(X0 + 0.004, X1 - 0.004, y0, y0 + drawer - 0.008, Z1 - 0.02, Z1);
    }
    for (let index = 0; index < doors; index++) {  // door fronts with thin gaps between them, and a handle each
      const x0 = X0 + (w * index) / doors + 0.004, x1 = X0 + (w * (index + 1)) / doors - 0.004;
      box(x0, x1, bottom + 0.004, h - 0.004, Z1 - 0.02, Z1);
      if (style?.fluted === 'yes') {  // vertical slats: thin ribs across the door
        for (let x = x0 + 0.03; x < x1 - 0.02; x += 0.05) box(x, x + 0.018, bottom + 0.02, h - 0.02, Z1, Z1 + 0.012);
      }
      const hx = index % 2 ? x0 + 0.04 : x1 - 0.06;
      box(hx, hx + 0.02, h * 0.45, h * 0.6, Z1, Z1 + 0.025);
    }
  },
  cabinet({w, h, X0, X1, Z0, Z1, box}, {style} = {}) {
    const onLegs = style?.base === 'legs', plinth = Math.min(onLegs ? 0.15 : 0.08, h * 0.16);
    const count = Number(style?.count) || 0;
    box(X0, X1, plinth, h, Z0, Z1 - 0.015);
    if (onLegs) for (const x of [X0 + 0.03, X1 - 0.06]) for (const z of [Z0 + 0.03, Z1 - 0.06]) box(x, x + 0.03, 0, plinth, z, z + 0.03);
    else box(X0 + 0.03, X1 - 0.03, 0, plinth, Z0, Z1 - 0.05);
    if (style?.fronts === 'doors') {  // doors side by side, each with a long vertical pull
      const doors = count || Math.max(1, Math.round(w / 0.5));
      for (let index = 0; index < doors; index++) {
        const x0 = X0 + (w * index) / doors + 0.004, x1 = X0 + (w * (index + 1)) / doors - 0.004;
        box(x0, x1, plinth + 0.004, h - 0.004, Z1 - 0.015, Z1);
        const hx = index % 2 ? x0 + 0.03 : x1 - 0.045;
        box(hx, hx + 0.015, plinth + (h - plinth) * 0.3, plinth + (h - plinth) * 0.8, Z1, Z1 + 0.02);
      }
      return;
    }
    const rows = count || Math.max(1, Math.min(4, Math.round((h - plinth) / 0.25)));
    for (let index = 0; index < rows; index++) {  // drawer fronts
      const y0 = plinth + ((h - plinth) * index) / rows + 0.004, y1 = plinth + ((h - plinth) * (index + 1)) / rows - 0.004;
      box(X0 + 0.004, X1 - 0.004, y0, y1, Z1 - 0.015, Z1);
      box(-Math.min(0.08, w * 0.1), Math.min(0.08, w * 0.1), (y0 + y1) / 2 - 0.01, (y0 + y1) / 2 + 0.01, Z1, Z1 + 0.02);
    }
  },
  shelf({w, h, d, X0, X1, Z0, Z1, box}) {
    const side = Math.min(0.025, w * 0.05), shelves = Math.max(2, Math.round(h / 0.38));
    box(X0, X0 + side, 0, h, Z0, Z1); box(X1 - side, X1, 0, h, Z0, Z1);
    box(X0 + side, X1 - side, 0, h, Z0, Z0 + 0.01);
    for (let index = 0; index <= shelves; index++) {
      const y = Math.min(h - side, (h * index) / shelves);
      box(X0 + side, X1 - side, y, y + side, Z0, Z1);
    }
    // a few books on every other shelf
    for (let index = 0; index < shelves; index += 2) {
      const y = (h * index) / shelves + side, top = Math.min((h * (index + 1)) / shelves - 0.04, y + 0.26);
      box(X0 + side + 0.02, X0 + side + Math.min(0.4, w * 0.45), y, top, Z0 + 0.03, Z0 + Math.min(d, 0.25));
    }
  },
  counter({w, h, d, X0, X1, Z0, Z1, box}) {
    // Kitchen units: a recessed plinth, door fronts, and a worktop that overhangs a little at the front.
    const top = Math.min(0.04, h * 0.05), plinth = Math.min(0.1, h * 0.12), doors = Math.max(1, Math.round(w / 0.6));
    box(X0, X1, h - top, h, Z0, Z1);
    box(X0, X1, plinth, h - top, Z0, Z1 - 0.04);
    box(X0, X1, 0, plinth, Z0, Z1 - 0.1);
    for (let index = 0; index < doors; index++) {
      const x0 = X0 + (w * index) / doors + 0.003, x1 = X0 + (w * (index + 1)) / doors - 0.003;
      box(x0, x1, plinth + 0.003, h - top - 0.003, Z1 - 0.04, Z1 - 0.02);
      box((x0 + x1) / 2 - 0.08, (x0 + x1) / 2 + 0.08, h - top - 0.06, h - top - 0.045, Z1 - 0.02, Z1);
    }
  },
  fridge({w, h, X0, X1, Z0, Z1, box}) {
    const split = h * 0.62;
    box(X0, X1, 0.03, h, Z0, Z1 - 0.03);
    box(X0 + 0.004, X1 - 0.004, 0.03, split - 0.005, Z1 - 0.03, Z1);
    box(X0 + 0.004, X1 - 0.004, split + 0.005, h - 0.004, Z1 - 0.03, Z1);
    box(X1 - 0.07, X1 - 0.05, split - 0.35, split - 0.05, Z1, Z1 + 0.03);
    box(X1 - 0.07, X1 - 0.05, split + 0.05, split + 0.3, Z1, Z1 + 0.03);
  },
  toilet({w, h, d, X0, X1, Z0, box, cylinder}) {
    // A cistern at the back (-Z, against the wall), a bowl in front of it.
    const seat = Math.min(0.42, h * 0.55), tank = Math.min(0.2, d * 0.3);
    box(X0, X1, 0.3 * h, h, Z0, Z0 + tank);
    cylinder(0, Z0 + tank + (d - tank) * 0.42, w * 0.26, (d - tank) * 0.34, 0, seat * 0.8, 20, 1.25);
    cylinder(0, Z0 + tank + (d - tank) * 0.48, w * 0.48, (d - tank) * 0.5, seat * 0.8, seat, 24);
    box(-w * 0.35, w * 0.35, seat * 0.8, seat * 0.85, Z0 + tank - 0.02, Z0 + tank + 0.05);
  },
  sink({w, h, d, X0, X1, Z0, Z1, box, cylinder}) {
    // A vanity unit with a basin top and a tap at the back.
    const top = Math.min(0.12, h * 0.15);
    box(X0 + 0.02, X1 - 0.02, 0.12, h - top, Z0, Z1 - 0.03);
    box(X0 + 0.024, X1 - 0.024, 0.12, h - top - 0.005, Z1 - 0.03, Z1 - 0.012);
    box(X0, X1, h - top, h - top + 0.03, Z0, Z1);
    // the basin rim around a hollow
    const rim = Math.min(0.06, w * 0.1);
    box(X0, X1, h - top + 0.03, h, Z0, Z0 + rim * 2.2); box(X0, X1, h - top + 0.03, h, Z1 - rim, Z1);
    box(X0, X0 + rim, h - top + 0.03, h, Z0, Z1); box(X1 - rim, X1, h - top + 0.03, h, Z0, Z1);
    cylinder(0, Z0 + rim * 1.1, 0.018, 0.018, h, h + 0.16, 12);
    box(-0.012, 0.012, h + 0.14, h + 0.16, Z0 + rim * 1.1, Z0 + rim * 1.1 + 0.12);
  },
  bathtub({h, X0, X1, Z0, Z1, box}) {
    const wall = 0.07;
    box(X0, X1, 0, 0.12, Z0, Z1);
    box(X0, X1, 0.12, h, Z0, Z0 + wall); box(X0, X1, 0.12, h, Z1 - wall, Z1);
    box(X0, X0 + wall * 1.6, 0.12, h, Z0, Z1); box(X1 - wall, X1, 0.12, h, Z0, Z1);
  },
  shower({w, h, X0, X1, Z0, Z1, box, cylinder}) {
    // A tray, a glass-less screen frame on one side and the shower head on the back wall.
    const tray = Math.min(0.06, h * 0.05);
    box(X0, X1, 0, tray, Z0, Z1);
    box(X1 - 0.03, X1, tray, Math.min(h, 2), Z0, Z1);
    cylinder(X0 + w * 0.5, Z0 + 0.03, 0.012, 0.012, tray, Math.min(h, 2), 10);
    cylinder(X0 + w * 0.5, Z0 + 0.12, 0.1, 0.1, Math.min(h, 2) - 0.02, Math.min(h, 2), 20);
  },
  hob({w, d, X0, X1, Z0, Z1, box, cylinder}) {
    // v201: a hob set in a worktop: a thin dark glass plate and its rings (two by two, or in a row when it is long)
    const plate = 0.012;
    box(X0, X1, 0, plate, Z0, Z1);
    const across = w > d * 1.6 ? Math.max(2, Math.round(w / 0.25)) : 2, rows = w > d * 1.6 ? 1 : 2;
    const r = Math.min(w / across, d / rows) * 0.32;
    for (let i = 0; i < across; i++) for (let j = 0; j < rows; j++) {
      const x = X0 + (w * (i + 0.5)) / across, z = Z0 + (d * (j + 0.5)) / rows;
      cylinder(x, z, r, r, plate, plate + 0.004, 24);
      cylinder(x, z, r * 0.6, r * 0.6, plate + 0.004, plate + 0.006, 20);
    }
  },
  kitchen_sink({w, d, X0, X1, Z0, Z1, box, cylinder}) {
    // v201: a sink set in a worktop: its rim round the basin, a bowl a little lower inside, the tap at the back
    const rim = Math.min(0.04, w * 0.08, d * 0.08), lip = 0.01;
    box(X0, X1, 0, lip, Z0, Z0 + rim * 2); box(X0, X1, 0, lip, Z1 - rim, Z1);
    box(X0, X0 + rim, 0, lip, Z0, Z1); box(X1 - rim, X1, 0, lip, Z0, Z1);
    box(X0 + rim, X1 - rim, -0.003, 0.0, Z0 + rim * 2, Z1 - rim);
    cylinder(0, Z0 + rim, 0.016, 0.016, lip, 0.3, 12);
    box(-0.011, 0.011, 0.28, 0.3, Z0 + rim, Z0 + rim + 0.17);
  },
  tv({w, h, d, X0, X1, Z0, Z1, box}, {style} = {}) {
    // A flat screen: on a foot if it is deeper than a screen (or chosen so), else flat against the wall.
    const panel = Math.min(0.06, d);
    if (style?.mount === 'stand' || (style?.mount !== 'wall' && d > 0.15)) {
      const screen = Math.min(h, w * 0.6);
      box(X0, X1, h - screen, h, -panel / 2, panel / 2);
      box(-w * 0.2, w * 0.2, 0, 0.02, Z0, Z1);
      box(-0.03, 0.03, 0, h - screen + 0.05, -0.02, 0.02);
    } else box(X0, X1, 0, h, Z0, Z0 + panel);
  },
  car({w, h, d, X0, X1, Z0, Z1, box, wheel, tapered}) {
    // Length along Z (front at +Z): a body with a lower bonnet, a cabin with sloping windscreen and rear window, four wheels.
    const radius = Math.min(0.34, h * 0.24), clearance = radius * 0.5, belt = Math.min(h * 0.58, clearance + 0.62);
    box(X0 + 0.02, X1 - 0.02, clearance, belt - 0.06, Z0, Z1);
    box(X0 + 0.02, X1 - 0.02, belt - 0.06, belt, Z0, Z1 - d * 0.24);  // the bonnet stays a little lower
    tapered(X0 + 0.08, X1 - 0.08, belt, h, Z0 + d * 0.12, Z1 - d * 0.26, Z0 + d * 0.26, Z1 - d * 0.44);
    for (const x of [X0 + 0.11, X1 - 0.11]) for (const z of [Z0 + d * 0.17, Z1 - d * 0.18]) wheel(x, z, radius, 0.22);
  },
  lamp({w, h, cylinder}) {
    cylinder(0, 0, w * 0.3, w * 0.3, 0, 0.03, 20);
    cylinder(0, 0, 0.012, 0.012, 0.03, h * 0.78, 10);
    cylinder(0, 0, w * 0.5, w * 0.5, h * 0.72, h, 24, 0.7);
  },
  plant({w, h, d, cylinder, sphere}) {
    const pot = Math.min(0.4, h * 0.3), crown = h - pot;
    cylinder(0, 0, w * 0.28, d * 0.28, 0, pot, 20, 1.2);
    cylinder(0, 0, 0.02, 0.02, pot, pot + crown * 0.4, 8);
    sphere(0, pot + crown * 0.62, 0, w * 0.5, crown * 0.38, d * 0.5);
    sphere(w * 0.12, pot + crown * 0.4, -d * 0.1, w * 0.32, crown * 0.24, d * 0.32);
    sphere(-w * 0.14, pot + crown * 0.45, d * 0.08, w * 0.3, crown * 0.22, d * 0.3);
  },
  lounger({w, h, d, X0, X1, Z0, Z1, box}) {
    // A sun lounger: a low bed on legs, its back raised at -Z.
    const bed = Math.min(0.35, h * 0.4), thick = 0.06;
    box(X0, X1, bed - thick, bed, Z0 + d * 0.3, Z1);
    for (const x of [X0 + 0.02, X1 - 0.06]) for (const z of [Z0 + d * 0.32, Z1 - 0.06]) box(x, x + 0.04, 0, bed - thick, z, z + 0.04);
    // the raised back, as steps of a slope from the bed up to the full height
    const steps = 6;
    for (let index = 0; index < steps; index++) {
      const z0 = Z0 + (d * 0.3 * index) / steps, z1 = Z0 + (d * 0.3 * (index + 1)) / steps;
      const top = h - ((h - bed) * index) / steps;
      box(X0, X1, top - thick - 0.04, top, z0, z1 + 0.01);
    }
    box(X0 + 0.02, X0 + 0.05, 0, h * 0.8, Z0 + d * 0.05, Z0 + d * 0.08); box(X1 - 0.05, X1 - 0.02, 0, h * 0.8, Z0 + d * 0.05, Z0 + d * 0.08);
  },
  pouf({w, h, d, cylinder, box, X0, X1, Z0, Z1}, {style} = {}) {
    const form = style?.form || 'auto';
    if (form === 'round' || (form === 'auto' && Math.abs(w - d) < 0.15 * Math.max(w, d))) {  // round
      cylinder(0, 0, w / 2, d / 2, 0, h - 0.03, 28);
      cylinder(0, 0, w / 2 - 0.02, d / 2 - 0.02, h - 0.03, h, 28);
    } else {
      box(X0, X1, 0.04, h - 0.03, Z0, Z1); box(X0 + 0.02, X1 - 0.02, h - 0.03, h, Z0 + 0.02, Z1 - 0.02);
      for (const x of [X0 + 0.03, X1 - 0.06]) for (const z of [Z0 + 0.03, Z1 - 0.06]) box(x, x + 0.03, 0, 0.04, z, z + 0.03);
    }
  },
  picture({w, h, d, X0, X1, Z0, Z1, box}) {
    // A framed picture or mirror hanging on the wall behind it (-Z): a frame and a canvas set a little back in it.
    const frame = Math.min(0.05, w * 0.08, h * 0.08), depth = Math.max(0.015, Math.min(d, 0.05));
    box(X0, X1, 0, frame, Z0, Z0 + depth); box(X0, X1, h - frame, h, Z0, Z0 + depth);
    box(X0, X0 + frame, frame, h - frame, Z0, Z0 + depth); box(X1 - frame, X1, frame, h - frame, Z0, Z0 + depth);
    box(X0 + frame, X1 - frame, frame, h - frame, Z0, Z0 + depth * 0.6);
  },
  door({w, h, d, X0, X1, Z0, Z1, box}) {
    // A door in its opening: the frame round it (as deep as the wall) and a closed leaf, with a handle on each side.
    const jamb = 0.05, leaf = Math.min(0.045, d * 0.5);
    box(X0, X0 + jamb, 0, h, Z0, Z1); box(X1 - jamb, X1, 0, h, Z0, Z1); box(X0, X1, h - jamb, h, Z0, Z1);
    box(X0 + jamb + 0.003, X1 - jamb - 0.003, 0.01, h - jamb - 0.003, -leaf / 2, leaf / 2);
    for (const side of [1, -1]) box(X1 - jamb - 0.14, X1 - jamb - 0.04, 1.0, 1.03, side * leaf / 2, side * (leaf / 2 + 0.05));
  },
  window({w, h, d, X0, X1, Z0, Z1, box}, {style} = {}) {
    // A window in its opening (its bottom is the sill): a frame, a middle mullion and the sill; no glass, so the outside shows.
    const frame = 0.06, depth = Math.min(d, 0.1);
    box(X0, X0 + frame, 0, h, -depth / 2, depth / 2); box(X1 - frame, X1, 0, h, -depth / 2, depth / 2);
    box(X0, X1, h - frame, h, -depth / 2, depth / 2); box(X0, X1, 0, frame, -depth / 2, depth / 2);
    if (style?.panes === 'grid') {
      // v206: an industrial window: a grid of small panes in thin steel bars, about 40 cm apart each way (as the frame allows)
      const bar = 0.025, across = Math.max(1, Math.round((w - 2 * frame) / 0.4)), up = Math.max(1, Math.round((h - 2 * frame) / 0.45));
      for (let i = 1; i < across; i++) { const x = X0 + frame + (w - 2 * frame) * i / across; box(x - bar / 2, x + bar / 2, frame, h - frame, -depth / 4, depth / 4); }
      for (let j = 1; j < up; j++) { const y = frame + (h - 2 * frame) * j / up; box(X0 + frame, X1 - frame, y - bar / 2, y + bar / 2, -depth / 4, depth / 4); }
    } else if (style?.panes === 'large') {
      // v206: a glass partition: big panes between posts about 1.2 m apart, and a rail at handrail height
      const across = Math.max(1, Math.round((w - 2 * frame) / 1.2));
      for (let i = 1; i < across; i++) { const x = X0 + frame + (w - 2 * frame) * i / across; box(x - 0.025, x + 0.025, frame, h - frame, -depth / 4, depth / 4); }
      if (h > 1.6) box(X0 + frame, X1 - frame, 0.98, 1.02, -depth / 4, depth / 4);
    } else if (w > 0.7) box(-frame / 2, frame / 2, frame, h - frame, -depth / 4, depth / 4);
    if (style?.ledge === 'deep') box(X0 - 0.06, X1 + 0.06, -0.04, 0.0, Z0, Z1 + 0.22);  // a wide sill inside, for pots
    else box(X0 - 0.03, X1 + 0.03, -0.02, 0.02, Z0, Z1 + 0.04);
    if (style?.blind === 'yes') {  // a venetian blind let down over the top third: slats inside the frame
      for (let y = h - frame - 0.03; y > h * 0.62; y -= 0.045) box(X0 + frame, X1 - frame, y - 0.012, y, depth / 2, depth / 2 + 0.02);
    }
  },
  glass_wall({w, h, d, X0, X1, box}, {style} = {}) {
    // v206: a glass partition in black steel, floor to ceiling: posts about 1.2 m apart, a rail at the top and the bottom and one at
    // handrail height; no glass, as a window, so what is behind it shows; a venetian blind let down behind the glass if it has one
    const post = 0.05, depth = Math.min(d, 0.06), count = Math.max(1, Math.round(w / 1.2));
    for (let i = 0; i <= count; i++) { const x = Math.min(X1 - post, Math.max(X0, X0 + w * i / count - post / 2)); box(x, x + post, 0, h, -depth / 2, depth / 2); }
    box(X0, X1, 0, 0.08, -depth / 2, depth / 2); box(X0, X1, h - post, h, -depth / 2, depth / 2);
    if (style?.rail !== 'no' && h > 1.6) box(X0, X1, 1.0, 1.04, -depth / 2, depth / 2);
    if (style?.blind === 'yes') for (let y = h - post - 0.04; y > 0.12; y -= 0.06) box(X0 + post, X1 - post, y - 0.012, y, -depth / 2 - 0.02, -depth / 2);
  },
  monitor({w, h, d, Z0, Z1, box}) {
    // v206: a computer on a desk: the screen on its stand at the back, the keyboard in front of it
    const screenW = Math.min(w, 0.62), lift = Math.min(0.12, h * 0.28);
    box(-screenW / 2, screenW / 2, lift, h, Z0 + 0.05, Z0 + 0.08);
    box(-0.03, 0.03, 0.0, lift + 0.05, Z0 + 0.08, Z0 + 0.11);
    box(-0.11, 0.11, 0.0, 0.012, Z0 + 0.02, Z0 + Math.min(0.2, d * 0.5));
    if (d > 0.3) box(-Math.min(0.22, w * 0.4), Math.min(0.22, w * 0.4), 0.0, 0.02, Z1 - 0.17, Z1 - 0.03);
  },
  beam({w, h, d, X0, X1, box, strut}) {
    // v206: a steel lattice beam under the ceiling (its top against it): two chords and the diagonals between them, zigzag
    const chord = Math.min(0.1, h * 0.2), bar = Math.min(0.05, d * 0.5), z0 = -d / 2, z1 = d / 2;
    box(X0, X1, h - chord, h, z0, z1); box(X0, X1, 0, chord, z0, z1);
    const bays = Math.max(1, Math.round(w / Math.max(0.3, h - 2 * chord)));
    for (let i = 0; i < bays; i++) {
      const a = X0 + w * i / bays, b = X0 + w * (i + 1) / bays;
      if (i % 2 === 0) strut(a, chord, b, h - chord, -bar / 2, bar / 2, bar); else strut(a, h - chord, b, chord, -bar / 2, bar / 2, bar);
    }
  },
  pendant({w, h, d, X0, X1, box, cylinder}, {style} = {}) {
    // v206: a light hanging from the ceiling: a long bar on two cables, or a dome shade on one; its top is the ceiling
    if (style?.form === 'dome') {
      const shade = Math.min(0.3, h * 0.4);
      cylinder(0, 0, 0.006, 0.006, shade, h, 6);
      cylinder(0, 0, w / 2, d / 2, 0, shade, 24, 0.25);
      return;
    }
    const bar = Math.min(0.06, h * 0.2);
    box(X0, X1, 0, bar, -Math.min(d, 0.08) / 2, Math.min(d, 0.08) / 2);
    for (const x of [X0 + w * 0.15, X1 - w * 0.15]) cylinder(x, 0, 0.004, 0.004, bar, h, 6);
  },
  rug({h, X0, X1, Z0, Z1, box}) {
    box(X0, X1, 0, Math.max(0.008, Math.min(h, 0.02)), Z0, Z1);
  },
};
