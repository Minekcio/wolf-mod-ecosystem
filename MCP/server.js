import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import { StdioServerTransport } from '@modelcontextprotocol/sdk/server/stdio.js';
import { z } from 'zod';
import { Workspace } from './workspace.js';

const [, , project, library] = process.argv;
if (!project) throw Error('Usage: node server.js PROJECT [LOADER_LIBRARY]');
const workspace = new Workspace(project, library);
const server = new McpServer({ name: 'wolf-mod', version: '0.1.0' });
const id = z.string().regex(/^[a-f0-9]{16}$/);
const page = {
  limit: z.number().int().min(1).max(50).default(12),
  offset: z.number().int().nonnegative().default(0)
};
const metadata = {
  author: z.string().trim().min(1).max(100).default('Wolf MCP'),
  gameEdition: z.enum(['full', 'demo', 'both']).default('full'),
  slug: z.string().regex(/^[a-z0-9][a-z0-9_-]{0,47}$/),
  name: z.string().trim().min(1).max(100),
  version: z.string().regex(/^\d{1,5}\.\d{1,5}\.\d{1,5}$/).default('1.0.0'),
};
const pack = { ...metadata, ids: z.array(id).min(1).max(32) };
function tool(name, description, inputSchema, run, writes = false) {
  server.registerTool(name, {
    description, inputSchema,
    annotations: { readOnlyHint: !writes, destructiveHint: false, openWorldHint: false }
  }, async args => {
    try {
      const result = run(args);
      const content = [{ type: 'text', text: JSON.stringify(result.cells ?? result) }];
      if (result.cells) content.push({ type: 'image', mimeType: 'image/png', data: result.data });
      return { content };
    } catch (error) {
      return { isError: true, content: [{ type: 'text', text: error.message }] };
    }
  });
}
tool('refresh_index', 'Rescan Studio after extraction or edits.', {}, () => workspace.refresh());
tool('search_assets', 'Match all words in paths. Catalog entries are references only. Original and ready PNGs support previews.', {
  query: z.string().max(150).default(''),
  kind: z.enum(['original', 'ready', 'catalog']).optional(), ...page
}, args => workspace.search(args));
tool('preview_textures', 'Return one thumbnail sheet in input order, left to right, then down.', {
  ids: z.array(id).min(1).max(12)
}, ({ ids }) => workspace.preview(ids));
tool('browse_textures', 'Search and see thumbnails plus dominant #RRGGBB colors in one call. Row-major order, up to four columns.', {
  query: z.string().max(150).default(''),
  kind: z.enum(['original', 'ready']).default('original'),
  offset: page.offset, limit: z.number().int().min(1).max(12).default(6)
}, args => workspace.browse(args));

const color = z.string().regex(/^#[a-fA-F0-9]{6}$/);
const fraction = z.number().min(0).max(1);
const rule = z.object({
  mode: z.enum(['rgb', 'hue', 'all']).default('rgb'),
  from: color.optional().describe('Source #RRGGBB required for rgb and hue. Use a palette color.'),
  to: color.describe('Target #RRGGBB at the source shade.'),
  tolerance: z.number().min(0).max(442).optional().describe('RGB distance (default 55) or hue degrees (default 24, max 180).'),
  strength: fraction.default(1),
  feather: fraction.default(0.2).describe('Fraction of color tolerance used for soft blending.'),
  region: z.array(fraction).length(4).optional().describe('Optional normalized [left,top,right,bottom], origin top left.')
}).refine(r => r.mode === 'all' ? !r.from : !!r.from, 'Supply from only for rgb or hue')
  .refine(r => r.mode !== 'hue' || (r.tolerance ?? 24) <= 180, 'Maximum hue tolerance is 180')
  .refine(({ region: b }) => !b || (b[0] < b[2] && b[1] < b[3]), 'Invalid region bounds');
tool('preview_recolor', 'Preview a batch in memory. Original left, recolor right. Rules use first match and preserve alpha and shading. Returns changed pixel counts and a token for the exact preview. No files written.', {
  ids: z.array(id).min(1).max(8).refine(ids => new Set(ids).size === ids.length, 'Duplicate texture'),
  rules: z.array(rule).min(1).max(6)
}, args => workspace.draft(args));
tool('save_recolor', 'Save changed PNGs from a preview token into Studio ready folders. Refuses overwrites. Returns ready IDs for build_texture_mod or import_texture_mod.', {
  token: z.string().uuid()
}, ({ token }) => workspace.save(token), true);
tool('export_recolor', 'Build a new project .wolfmod directly from a preview. Useful for alternate colors without touching existing Studio edits or the Loader library.', {
  ...metadata, token: z.string().uuid()
}, args => workspace.exportDraft(args), true);
tool('build_texture_mod', 'Create a new .wolfmod in the Studio project from ready PNG IDs. Never overwrites.', pack,
  args => workspace.pack(args), true);
if (library) {
  tool('list_mods', 'List Loader library filenames, regardless of activation.', page, ({ offset, limit }) => {
    const items = workspace.list();
    return { total: items.length, items: items.slice(offset, offset + limit) };
  });
  tool('import_texture_mod', 'Build directly in Loader Library. Loader normally enables new mods on discovery. Does not deploy.', {
    ...pack, confirm: z.literal(true)
  }, args => workspace.pack(args, true), true);
}
await server.connect(new StdioServerTransport());
