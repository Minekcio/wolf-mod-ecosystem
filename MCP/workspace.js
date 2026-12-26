import fs from 'node:fs';
import path from 'node:path';
import { createHash, randomUUID } from 'node:crypto';
import { PNG } from 'pngjs';
import { zipSync, strToU8 } from 'fflate';

const original = '05_Referencje/Tekstury_2D';
const ready = '08_Gotowe_Tekstury_2D';
const catalog = '05_Referencje/Katalog_Gry/game_assets_index.json';
const mb = 1024 * 1024;

function inside(root, name) {
  const file = fs.realpathSync(path.resolve(root, name));
  const relative = path.relative(root, file);
  if (relative.startsWith('..' + path.sep) || relative === '..' || path.isAbsolute(relative))
    throw Error('Outside project');
  return file;
}

function* files(root, dir) {
  if (!fs.existsSync(path.join(root, dir))) return;
  const folder = inside(root, dir);
  for (const entry of fs.readdirSync(folder, { withFileTypes: true })) {
    const name = dir + '/' + entry.name;
    if (entry.isDirectory()) yield* files(root, name);
    else if (entry.isFile() && /\.png$/i.test(name)) yield name;
  }
}

function readPNG(file) {
  if (fs.statSync(file).size > 64 * mb) throw Error('PNG exceeds 64 MiB');
  const data = fs.readFileSync(file);
  if (data.length < 33 || data.readUInt32BE(16) * data.readUInt32BE(20) > 16777216)
    throw Error('Invalid or oversized PNG');
  return { data, image: PNG.sync.read(data) };
}

export class Workspace {
  constructor(project, library) {
    this.root = fs.realpathSync(project);
    this.library = library && fs.realpathSync(library);
    this.refresh();
  }

  refresh() {
    const index = new Map();
    const add = (kind, name) => {
      const id = createHash('sha256').update(kind + '/' + name).digest('hex').slice(0, 16);
      index.set(id, { id, kind, name });
    };
    for (const [kind, folder] of [['original', original], ['ready', ready]])
      for (const file of files(this.root, folder)) add(kind, file.slice(folder.length + 1));
    if (fs.existsSync(path.join(this.root, catalog))) {
      const file = inside(this.root, catalog);
      if (fs.statSync(file).size > 64 * mb) throw Error('Catalog too large');
      const { paths } = JSON.parse(fs.readFileSync(file, 'utf8'));
      for (const name of paths) if (typeof name === 'string') add('catalog', name);
    }
    this.index = index;
    return { assets: index.size };
  }

  search({ query, kind, offset, limit }) {
    const terms = query.toLowerCase().split(/\s+/);
    const hits = [...this.index.values()].filter(item =>
      (!kind || item.kind === kind) && terms.every(t => item.name.toLowerCase().includes(t)));
    return { total: hits.length, items: hits.slice(offset, offset + limit) };
  }

  texture(id) {
    const item = this.index.get(id);
    if (!item || item.kind === 'catalog') throw Error('Expected an extracted PNG ID');
    const dir = item.kind === 'ready' ? ready : original;
    return { ...item, ...readPNG(inside(this.root, dir + '/' + item.name)) };
  }

  preview(ids) {
    const size = 160;
    const cols = Math.min(4, ids.length);
    const sheet = new PNG({ width: size * cols, height: size * Math.ceil(ids.length / cols) });
    sheet.data.fill(0);
    const cells = ids.map((id, i) => {
      const { image, name } = this.texture(id);
      const { width, height } = image;
      const scale = Math.min(size / width, size / height, 1);
      const w = Math.max(1, Math.floor(width * scale));
      const h = Math.max(1, Math.floor(height * scale));
      const left = (i % cols) * size + Math.floor((size - w) / 2);
      const top = Math.floor(i / cols) * size + Math.floor((size - h) / 2);
      for (let y = 0; y < h; y++) {
        for (let x = 0; x < w; x++) {
          const src = 4 * (Math.floor(y / scale) * width + Math.floor(x / scale));
          const dst = 4 * ((top + y) * sheet.width + left + x);
          image.data.copy(sheet.data, dst, src, src + 4);
        }
      }
      return { id, name, width, height };
    });
    return { cells, data: PNG.sync.write(sheet).toString('base64') };
  }

  list() {
    if (!this.library) throw Error('No Loader library configured');
    return fs.readdirSync(this.library, { withFileTypes: true })
      .filter(entry => entry.isFile() && /\.wolfmod$/i.test(entry.name))
      .map(entry => entry.name);
  }

  pack({ slug, name, version, ids }, toLibrary = false) {
    const destination = toLibrary ? this.library : this.root;
    if (!destination) throw Error('No Loader library configured');
    const filename = slug + '-' + version + '.wolfmod';
    const entries = { 'runtime_rules.json': strToU8('{}') };
    const textures = [];
    const seen = new Set();
    let bytes = 0;
    for (const id of ids) {
      const item = this.index.get(id);
      if (item?.kind !== 'ready') throw Error('Only ready PNGs can be packaged');
      const file = path.basename(item.name);
      const target = path.parse(file).name;
      if (!/^[a-zA-Z0-9_]+$/.test(target)) throw Error('Unsupported texture name: ' + file);
      const key = file.toLowerCase();
      const matches = [...this.index.values()].filter(a =>
        a.kind === 'original' && path.basename(a.name).toLowerCase() === key);
      if (seen.has(key) || matches.length !== 1 || matches[0].name !== item.name)
        throw Error('Duplicate, ambiguous or missing original: ' + file);
      seen.add(key);
      const { image, data } = this.texture(id);
      const source = this.texture(matches[0].id).image;
      if (source.width !== image.width || source.height !== image.height)
        throw Error('Dimensions differ: ' + file);
      bytes += data.length;
      if (bytes > 128 * mb) throw Error('Package exceeds 128 MiB');
      textures.push({ file, targetPattern: target });
      entries['textures/' + file] = data;
    }
    const manifest = { id: slug, name, version, textures, audio: [], movies: [], texts: [], paks: [] };
    entries['wolfmod.json'] = strToU8(JSON.stringify(manifest, null, 2));
    const archive = zipSync(entries, { level: 0 });
    const output = path.join(destination, filename);
    // Publish only complete files. Loader may rescan the library during a write.
    const temp = path.join(destination, '.wolf-' + randomUUID() + '.tmp');
    const fd = fs.openSync(temp, 'wx');
    try {
      try {
        fs.writeFileSync(fd, archive);
      } finally {
        fs.closeSync(fd);
      }
      fs.linkSync(temp, output);
    } finally {
      fs.unlinkSync(temp);
    }
    return { filename, textures: textures.length, bytes: archive.length, toLibrary };
  }
}
