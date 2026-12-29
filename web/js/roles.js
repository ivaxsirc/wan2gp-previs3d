// v309: what a reference picture gives, more finely than «a style»: only its light, only its colours, only its material (and on what),
// only its atmosphere, or several of them; and what must not be taken from it. The sentences are for the image models (English).
export const ASPECTS = ['light', 'colours', 'material', 'mood'];

const WORDS = {
  light: 'its light (where it comes from, how hard or soft it is, its warmth and its shadows)',
  colours: 'its colour palette and grading (the overall tones, saturation and contrast, as a grade over the whole picture)',
  mood: 'its atmosphere (the time of day, the weather, the haze or mist in the air)',
};
const NOT = {light: 'light', colours: 'colours', material: 'materials', mood: 'atmosphere'};

const listed = (words, last = 'and') => (words.length < 2 ? words.join('') : `${words.slice(0, -1).join(', ')} ${last} ${words[words.length - 1]}`);
const clean = (text) => String(text || '').replace(/\s+/g, ' ').trim().replace(/[.;,]+$/, '');

export const aspectsOf = (reference) => ASPECTS.filter((aspect) => (reference.aspects || []).includes(aspect));

// reference: {kind: 'aspects', aspects, on, avoid}; ref and base: how the model calls that picture and the picture being made
export function aspectLine(reference, ref, base) {
  const chosen = aspectsOf(reference);
  if (!chosen.length) return '';
  const on = clean(reference.on);
  const material = on ? `its material (surface, texture, pattern, finish and that material's own colour), put only on this: ${on}; every other thing keeps its own material and colour`
    : `its material (surface, texture, pattern, finish and that material's own colour), put on the surfaces of ${base} that match it`;
  // the material goes last: its words are the longest and end with what it goes on
  const takes = [...chosen.filter((aspect) => aspect !== 'material').map((aspect) => WORDS[aspect]), ...(chosen.includes('material') ? [material] : [])];
  // a material brings its own colour: brown leather is not leather without the brown
  const others = ASPECTS.filter((aspect) => !chosen.includes(aspect) && !(aspect === 'colours' && chosen.includes('material'))).map((aspect) => NOT[aspect]);
  return `From ${ref} take only ${listed(takes)}. For that, it wins over the other reference pictures. Take nothing else from ${ref}: none of its things, people, place or framing${others.length ? `, nor its ${listed(others, 'or')}` : ''}. `
    + `What is in the picture and where it is come only from ${base}.`;
}

export function avoidLine(reference, ref) {
  const avoid = reference.kind === 'person' ? '' : clean(reference.avoid);
  return avoid ? `Never take this from ${ref}: ${avoid}.` : '';
}

// The lines a prompt adds for these references ({..., picture}); tag(n): how the model calls picture n
export function roleLines(numbered, tag) {
  return numbered.flatMap((reference) => [reference.kind === 'aspects' ? aspectLine(reference, tag(reference.picture), tag(1)) : '', avoidLine(reference, tag(reference.picture))]).filter(Boolean);
}

// Texture + realism numbers its pictures on the server (the paintings of the set go first): the sentences go with <ref> and <base> in
// place of the names. from: the reference's place among the files sent.
export function textureLooks(references) {
  return references.map((reference, from) => {
    const line = reference.kind === 'aspects' ? aspectLine(reference, '<ref>', '<base>')
      : reference.kind === 'object' ? `The ${clean(reference.note) || 'object'} looks exactly like the one in <ref>, at the place and size it has in <base>.`
        : reference.kind === 'style' ? 'Match the colour grading, light and photographic look of <ref>, not its content: what is in the picture and where it is come only from <base>.' : '';
    if (!line) return null;
    const aspects = reference.kind === 'aspects' ? aspectsOf(reference) : [];
    return {from, text: [line, avoidLine(reference, '<ref>')].filter(Boolean).join(' '), light: aspects.includes('light') || aspects.includes('mood')};
  }).filter(Boolean);
}

// The user's own words inside those sentences: the server puts them in English
export function rolePhrases(references) {
  return [...new Set(references.flatMap((reference) => [reference.kind === 'aspects' && aspectsOf(reference).includes('material') ? clean(reference.on) : '',
    reference.kind === 'object' ? clean(reference.note) : '', reference.kind === 'person' ? '' : clean(reference.avoid)]).filter(Boolean))];
}

// The aspects that two or more pictures give at once (the model would mix them)
export function sharedAspects(references) {
  const looks = references.filter((reference) => reference.kind === 'aspects');
  return ASPECTS.filter((aspect) => {
    const giving = looks.filter((reference) => aspectsOf(reference).includes(aspect));
    return aspect === 'material' ? new Set(giving.map((reference) => clean(reference.on).toLowerCase())).size < giving.length : giving.length > 1;
  });
}
