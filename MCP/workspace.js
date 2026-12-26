import { palette, recolor, sheet } from './colors.js';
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

const digest = bytes => createHash('sha256').update(bytes).digest('hex');

function publish(output, bytes) {
  // Publish only complete files. Loader may rescan the library during a write.
  const temp = path.join(path.dirname(output), '.wolf-' + randomUUID() + '.tmp');
  const fd = fs.openSync(temp, 'wx');
  try {
    try {
      fs.writeFileSync(fd, bytes);
    } finally {
      fs.closeSync(fd);
    }
    fs.linkSync(temp, output);
  } finally {
    fs.unlinkSync(temp);
  }
}

export class Workspace {
  constructor(project, library) {
    this.root = fs.realpathSync(project);
    this.library = library && fs.realpathSync(library);
    this.drafts = new Map();
    this.refresh();
  }

  refresh() {
    const index = new Map();
    const add = (kind, name) => {
      const id = digest(kind + '/' + name).slice(0, 16);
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

  preview(ids, withPalette = false) {
    const cols = Math.min(4, ids.length);
    const grid = sheet(cols, Math.ceil(ids.length / cols), 160);
    const cells = ids.map((id, i) => {
      const { image, name } = this.texture(id);
      const { width, height } = image;
      grid.draw(image, i);
      return { id, name, width, height, palette: withPalette ? palette(image) : undefined };
    });
    return { cells, data: grid.encode() };
  }

  browse({ query, kind, limit, offset }) {
    const { items, total } = this.search({ query, kind, limit, offset });
    if (!items.length) return { total, items };
    const { cells, data } = this.preview(items.map(item => item.id), true);
    return { cells: { total, items: cells }, data };
  }

  draft({ ids, rules }) {
    const grid = sheet(2, ids.length, ids.length === 1 ? 416 : 192);
    const files = [];
    let bytes = 0;
    const rows = ids.map((id, i) => {
      if (this.index.get(id)?.kind !== 'original') throw Error('Choose original texture IDs');
      const { image, name, data } = this.texture(id);
      grid.draw(image, 2 * i);
      const stats = recolor(image, rules);
      grid.draw(image, 2 * i + 1);
      if (stats.changed) {
        const png = PNG.sync.write(image);
        bytes += png.length;
        if (bytes > 64 * mb) throw Error('Preview exceeds 64 MiB. Use fewer IDs.');
        files.push({ id, name, png, digest: digest(data) });
      }
      return { id, name, ...stats };
    });
    const token = files.length ? randomUUID() : null;
    if (token) {
      while (this.drafts.size >= 3) this.drafts.delete(this.drafts.keys().next().value);
      this.drafts.set(token, files);
    }
    return { cells: { token, rows }, data: grid.encode() };
  }

  checkedDraft(token) {
    const files = this.drafts.get(token);
    if (!files) throw Error('Unknown or expired preview. Preview the recolor again.');
    for (const { id, name, digest: expected } of files) {
      if (this.index.get(id)?.name !== name || digest(this.texture(id).data) !== expected)
        throw Error('Original changed. Preview again: ' + name);
    }
    return files;
  }

  exportDraft({ token, ...metadata }) {
    const files = this.checkedDraft(token);
    const rendered = new Map(files.map(({ id, png }) => [id, png]));
    return this.pack({ ...metadata, ids: [...rendered.keys()] }, false, rendered);
  }

  save(token) {
    const plans = this.checkedDraft(token).map(({ name, png }) => {
      // Only descend into real directories under the ready tree. Never
      // create children through a junction pointing at originals or elsewhere.
      let folder = this.root;
      const parts = [ready, ...name.split('/')];
      const filename = parts.pop();
      for (const part of parts) {
        folder = path.join(folder, part);
        if (!fs.existsSync(folder)) fs.mkdirSync(folder);
        const stat = fs.lstatSync(folder);
        if (stat.isSymbolicLink() || !stat.isDirectory() || inside(this.root, folder) !== folder)
          throw Error('Unsafe ready directory');
      }
      const output = path.join(folder, filename);
      if (fs.existsSync(output)) throw Error('Ready file already exists: ' + name);
      return { output, png, name };
    });
    const created = [];
    try {
      for (const { output, png } of plans) {
        publish(output, png);
        created.push(output);
      }
    } catch (error) {
      for (const output of created) fs.unlinkSync(output);
      throw error;
    }
    this.drafts.delete(token);
    const ids = plans.map(({ name }) => {
      const id = digest('ready/' + name).slice(0, 16);
      this.index.set(id, { id, kind: 'ready', name });
      return id;
    });
    return { ids, saved: ids.length };
  }

  list() {
    if (!this.library) throw Error('No Loader library configured');
    return fs.readdirSync(this.library, { withFileTypes: true })
      .filter(entry => entry.isFile() && /\.wolfmod$/i.test(entry.name))
      .map(entry => entry.name);
  }

  pack({ slug, name, version, ids, author = 'Wolf MCP', gameEdition = 'full' }, toLibrary = false, rendered = null) {
    const destination = toLibrary ? this.library : this.root;
    if (!destination) throw Error('No Loader library configured');
    const filename = slug + '-' + version + '.wolfmod';
    const entries = { 'runtime_rules.json': strToU8('{}') };
    const textures = [];
    const seen = new Set();
    let bytes = 0;
    for (const id of ids) {
      const item = this.index.get(id);
      if (item?.kind !== (rendered ? 'original' : 'ready')) throw Error('Unexpected texture source');
      const file = path.basename(item.name);
      const target = path.parse(file).name;
      if (!/^[a-zA-Z0-9_]+$/.test(target)) throw Error('Unsupported texture name: ' + file);
      const key = file.toLowerCase();
      const matches = [...this.index.values()].filter(a =>
        a.kind === 'original' && path.basename(a.name).toLowerCase() === key);
      if (seen.has(key) || matches.length !== 1 || matches[0].name !== item.name)
        throw Error('Duplicate, ambiguous or missing original: ' + file);
      seen.add(key);
      const { image, data } = rendered ? { image: PNG.sync.read(rendered.get(id)), data: rendered.get(id) } : this.texture(id);
      const source = this.texture(matches[0].id).image;
      if (source.width !== image.width || source.height !== image.height)
        throw Error('Dimensions differ: ' + file);
      bytes += data.length;
      if (bytes > 128 * mb) throw Error('Package exceeds 128 MiB');
      textures.push({ file, targetPattern: target });
      entries['textures/' + file] = data;
    }
    const manifest = {
      formatVersion: '1.0', id: slug, name, version, author, gameEdition,
      description: '', createdAt: new Date().toISOString(), hasCover: false,
      textures, audio: [], movies: [], texts: [], paks: []
    };
    entries['wolfmod.json'] = strToU8(JSON.stringify(manifest, null, 2));
    const archive = zipSync(entries, { level: 0 });
    const output = path.join(destination, filename);
    publish(output, archive);
    return { filename, textures: textures.length, bytes: archive.length, toLibrary };
  }
}
