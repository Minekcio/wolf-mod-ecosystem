import { execFileSync } from 'node:child_process';
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { PNG } from 'pngjs';
import { unzipSync, strFromU8 } from 'fflate';
import { Client } from '@modelcontextprotocol/sdk/client/index.js';
import { StdioClientTransport } from '@modelcontextprotocol/sdk/client/stdio.js';

const server = fileURLToPath(new URL('./server.js', import.meta.url));
async function connect(t, ...args) {
  const client = new Client({ name: 'wolf-test', version: '1' });
  await client.connect(new StdioClientTransport({ command: process.execPath, args: [server, ...args] }));
  t.after(() => client.close());
  return client;
}

test('stdio search, preview, export and library import', async t => {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'wolf-test-'));
  const library = path.join(root, 'Library');
  fs.mkdirSync(library);
  const original = path.join(root, '05_Referencje/Tekstury_2D/UI');
  const ready = path.join(root, '08_Gotowe_Tekstury_2D/UI');
  for (const dir of [original, ready]) fs.mkdirSync(dir, { recursive: true });
  const png = width => PNG.sync.write(new PNG({ width, height: 4 }));
  fs.writeFileSync(path.join(original, 'Icon.png'), png(4));
  const client = await connect(t, root, library);
  const call = (name, args = {}) => client.callTool({ name, arguments: args });
  const read = async (...args) => JSON.parse((await call(...args)).content[0].text);
  const query = { kind: 'ready', query: 'icon UI' };
  assert.equal((await read('search_assets', query)).total, 0);
  const edited = path.join(ready, 'Icon.png');
  fs.writeFileSync(edited, png(8));
  await call('refresh_index');
  const { id } = (await read('search_assets', query)).items[0];
  const args = { ids: [id], name: 'Icon', slug: 'icon' };
  const reject = async (overrides = {}) =>
    assert.equal((await call('build_texture_mod', { ...args, ...overrides })).isError, true);
  await reject();
  fs.writeFileSync(edited, png(4));
  const preview = await call('preview_textures', { ids: [id] });
  assert.equal(PNG.sync.read(Buffer.from(preview.content[1].data, 'base64')).width, 160);
  await reject({ slug: '../outside' });
  await reject({ ids: [id, id] });
  await reject({ ids: ['0000000000000000'] });
  const { filename } = await read('build_texture_mod', args);
  await reject();
  const zip = unzipSync(fs.readFileSync(path.join(root, filename)));
  assert.deepEqual(Buffer.from(zip['textures/Icon.png']), fs.readFileSync(edited));
  const manifest = JSON.parse(strFromU8(zip['wolfmod.json']));
  assert.equal(manifest.textures[0].targetPattern, 'Icon');
  // Loader's detail panel and library search call these without null guards.
  assert.equal(manifest.gameEdition.toUpperCase(), 'FULL');
  assert.equal(manifest.author.toLowerCase(), 'wolf mcp');
  assert.ok(zip['runtime_rules.json']);
  assert.equal((await call('import_texture_mod', args)).isError, true);
  assert.equal((await read('list_mods')).total, 0);
  await read('import_texture_mod', { ...args, confirm: true });
  assert.deepEqual((await read('list_mods')).items, [filename]);
  if (process.env.WOLF_TEST_PYTHON) {
    const check = fileURLToPath(new URL('./check_loader.py', import.meta.url));
    execFileSync(process.env.WOLF_TEST_PYTHON, ['-B', check, path.join(library, filename)]);
    t.diagnostic('Loader recognized the package');
  }
  fs.rmSync(root, { recursive: true });
});

test('real Studio workspace (read only)', { skip: !process.env.WOLF_TEST_PROJECT }, async t => {
  const client = await connect(t, process.env.WOLF_TEST_PROJECT);
  const names = (await client.listTools()).tools.map(tool => tool.name);
  assert.ok(!names.includes('import_texture_mod'));
  for (const kind of ['catalog', 'original']) {
    const response = await client.callTool({ name: 'search_assets', arguments: { kind, limit: 4 } });
    const { total, items } = JSON.parse(response.content[0].text);
    t.diagnostic(kind + ' entries: ' + total);
    assert.ok(total > 0);
    if (kind === 'original') {
      const sheet = await client.callTool({ name: 'preview_textures', arguments: { ids: items.map(i => i.id) } });
      assert.equal(sheet.content[1].mimeType, 'image/png');
    }
  }
});

test('browse, selective recolor, direct export and Studio save', async t => {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'wolf-color-'));
  t.after(() => fs.rmSync(root, { recursive: true }));
  const originals = path.join(root, '05_Referencje/Tekstury_2D/UI');
  const ready = path.join(root, '08_Gotowe_Tekstury_2D');
  fs.mkdirSync(originals, { recursive: true });
  const pixels = new PNG({ width: 5, height: 1 });
  pixels.data.set([255,0,0,255, 128,0,0,120, 255,0,0,0, 0,255,0,255, 255,0,0,255]);
  const bytes = PNG.sync.write(pixels);
  const source = path.join(originals, 'Icon.png');
  fs.writeFileSync(source, bytes);
  const client = await connect(t, root);
  const call = (name, args) => client.callTool({ name, arguments: args });
  const read = async (name, args) => {
    const result = await call(name, args);
    assert.ok(!result.isError, result.content[0].text);
    return JSON.parse(result.content[0].text);
  };
  const { items } = await read('browse_textures', { query: 'icon' });
  assert.ok(items[0].palette.includes('#ff0000'));
  const ids = [items[0].id];
  const args = { ids, rules: [
    { from: '#ff0000', to: '#0000ff', mode: 'hue', region: [0, 0, 0.8, 1] },
    { from: '#00ff00', to: '#ffff00', tolerance: 0 }
  ] };
  const { token, rows } = await read('preview_recolor', args);
  assert.deepEqual(rows[0].perRule, [2, 1]);
  assert.equal(fs.existsSync(ready), false);
  const { filename } = await read('export_recolor', { token, name: 'Icon', slug: 'icon', author: 'Tester', gameEdition: 'demo' });
  const archive = path.join(root, filename);
  const exported = unzipSync(fs.readFileSync(archive));
  const metadata = JSON.parse(strFromU8(exported['wolfmod.json']));
  assert.equal(metadata.gameEdition.toUpperCase(), 'DEMO');
  assert.equal(metadata.author.toLowerCase(), 'tester');
  const png = Buffer.from(exported['textures/Icon.png']);
  assert.deepEqual([...PNG.sync.read(png).data],
    [0,0,255,255, 0,0,128,120, 255,0,0,0, 255,255,0,255, 255,0,0,255]);
  const saved = await read('save_recolor', { token });
  assert.equal(saved.ids[0], (await read('search_assets', { kind: 'ready' })).items[0].id);
  const output = path.join(ready, 'UI/Icon.png');
  assert.deepEqual(fs.readFileSync(output), png);
  assert.deepEqual(fs.readFileSync(source), bytes);
  if (process.env.WOLF_TEST_PYTHON) {
    const check = fileURLToPath(new URL('./check_loader.py', import.meta.url));
    execFileSync(process.env.WOLF_TEST_PYTHON, ['-B', check, archive, ready]);
    t.diagnostic('Studio and Loader agreed on the recolor target');
  }
  assert.equal((await call('save_recolor', { token })).isError, true);
  const next = await read('preview_recolor', args);
  assert.equal((await call('save_recolor', { token: next.token })).isError, true);
  assert.deepEqual(fs.readFileSync(output), png);
  const empty = await read('preview_recolor', { ids, rules: [{ from: '#0000ff', to: '#ffffff' }] });
  assert.equal(empty.token, null);
  fs.writeFileSync(source, png);
  const stale = await call('export_recolor', { token: next.token, name: 'Test', slug: 'stale' });
  assert.match(stale.content[0].text, /Original changed/);
});
