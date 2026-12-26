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
const pack = {
  slug: z.string().regex(/^[a-z0-9][a-z0-9_-]{0,47}$/),
  name: z.string().trim().min(1).max(100),
  version: z.string().regex(/^\d{1,5}\.\d{1,5}\.\d{1,5}$/).default('1.0.0'),
  ids: z.array(id).min(1).max(32)
};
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
