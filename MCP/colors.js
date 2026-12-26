import { PNG } from 'pngjs';

const rgb = hex => hex.slice(1).match(/../g).map(pair => parseInt(pair, 16));
const hex = channels => '#' + channels.map(x => Math.round(x).toString(16).padStart(2, '0')).join('');

// Representative colors in descending order of visible coverage. Bound the work
// for large atlases by sampling approximately 64K pixels per texture.
export function palette({ data, width, height }) {
  const bins = new Map();
  const step = Math.max(1, Math.ceil(Math.sqrt(width * height / 65536)));
  for (let y = 0; y < height; y += step) {
    for (let x = 0; x < width; x += step) {
      const i = 4 * (y * width + x);
      const alpha = data[i + 3];
      if (!alpha) continue;
      const key = (data[i] >> 5) * 64 + (data[i + 1] >> 5) * 8 + (data[i + 2] >> 5);
      const bin = bins.get(key) ?? [0, 0, 0, 0];
      for (let k = 0; k < 3; k++) bin[k] += data[i + k] * alpha;
      bin[3] += alpha;
      bins.set(key, bin);
    }
  }
  return [...bins.values()].sort((a, b) => b[3] - a[3]).slice(0, 8)
    .map(bin => hex(bin.slice(0, 3).map(v => v / bin[3])));
}

function hue(r, g, b) {
  const top = Math.max(r, g, b);
  const range = top - Math.min(r, g, b);
  if (!range) return NaN;
  const sector = top === r ? (g - b) / range : top === g ? 2 + (b - r) / range : 4 + (r - g) / range;
  return (sector * 60 + 360) % 360;
}

function compile(rule) {
  const { mode, from, to, region, tolerance, strength, feather } = rule;
  const source = from && rgb(from);
  const target = rgb(to);
  const reference = source ? (Math.max(...source) + Math.min(...source)) / 2 : 127.5;
  const angle = source && hue(...source);
  if (mode === 'hue' && !Number.isFinite(angle)) throw Error('Hue requires a chromatic source');
  const radius = tolerance ?? (mode === 'hue' ? 24 : 55);
  return { mode, source, target, reference, angle, region, strength, radius, fade: radius * feather };
}

// First matching rule wins. Compare against the original so a red-to-blue
// rule cannot accidentally feed a later blue-to-gold rule.
export function recolor(image, rules) {
  const { data, width, height } = image;
  const edits = rules.map(compile);
  const counts = edits.map(() => 0);
  let visible = 0;
  for (let i = 0; i < data.length; i += 4) {
    if (!data[i + 3]) continue;
    visible++;
    const r = data[i], g = data[i + 1], b = data[i + 2];
    const x = ((i / 4) % width + 0.5) / width;
    const y = (Math.floor(i / 4 / width) + 0.5) / height;
    for (let j = 0; j < edits.length; j++) {
      const { mode, source, target, reference, angle, region, strength, radius, fade } = edits[j];
      if (region && (x < region[0] || y < region[1] || x >= region[2] || y >= region[3])) continue;
      let distance = 0;
      if (mode === 'hue') {
        if (Math.max(r, g, b) - Math.min(r, g, b) < 12) continue;
        const delta = Math.abs(hue(r, g, b) - angle);
        distance = Math.min(delta, 360 - delta);
      } else if (mode === 'rgb') {
        distance = Math.hypot(r - source[0], g - source[1], b - source[2]);
      }
      if (distance > radius) continue;
      const weight = strength * (fade ? Math.min(1, (radius - distance) / fade) : 1);
      if (!weight) continue;
      const light = (Math.max(r, g, b) + Math.min(r, g, b)) / 2;
      let changed = false;
      for (let c = 0; c < 3; c++) {
        // Anchor the chosen swatch to the requested target, interpolating
        // darker and lighter pixels toward black and white respectively.
        const value = light === reference ? target[c] : light < reference
          ? target[c] * light / reference
          : target[c] + (255 - target[c]) * (light - reference) / (255 - reference);
        const out = Math.round(data[i + c] + weight * (value - data[i + c]));
        if (out !== data[i + c]) changed = true;
        data[i + c] = out;
      }
      if (changed) counts[j]++;
      break;
    }
  }
  return { visible, changed: counts.reduce((a, b) => a + b), perRule: counts };
}

export function sheet(cols, rows, size) {
  const output = new PNG({ width: cols * size, height: rows * size });
  output.data.fill(0);
  return {
    draw(image, index) {
      const { width, height } = image;
      const scale = Math.min(size / width, size / height);
      const w = Math.max(1, Math.floor(width * scale));
      const h = Math.max(1, Math.floor(height * scale));
      const left = (index % cols) * size + Math.floor((size - w) / 2);
      const top = Math.floor(index / cols) * size + Math.floor((size - h) / 2);
      for (let y = 0; y < h; y++) {
        for (let x = 0; x < w; x++) {
          const src = 4 * (Math.floor(y / scale) * width + Math.floor(x / scale));
          const dst = 4 * ((top + y) * output.width + left + x);
          image.data.copy(output.data, dst, src, src + 4);
        }
      }
    },
    encode: () => PNG.sync.write(output).toString('base64')
  };
}
