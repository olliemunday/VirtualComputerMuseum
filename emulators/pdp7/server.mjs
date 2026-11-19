// Minimal static server for the PDP-7 page.  node emulators/pdp7/server.mjs [port]
import { createServer } from 'node:http';
import { readFile } from 'node:fs/promises';
import { extname, join, normalize } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = fileURLToPath(new URL('.', import.meta.url));
const port = +process.argv[2] || 8092;
const types = { '.html': 'text/html', '.js': 'text/javascript', '.mjs': 'text/javascript', '.rim': 'application/octet-stream', '.fs': 'application/octet-stream' };

createServer(async (req, res) => {
  let p = normalize(decodeURIComponent(new URL(req.url, 'http://x').pathname));
  if (p === '/') { res.writeHead(302, { location: '/web/index.html' }); res.end(); return; }
  try {
    const data = await readFile(join(root, p));
    res.writeHead(200, { 'content-type': types[extname(p)] || 'application/octet-stream', 'cache-control': 'no-store' });
    res.end(data);
  } catch {
    res.writeHead(404); res.end('not found');
  }
}).listen(port, () => console.log(`PDP-7 on http://localhost:${port}/`));
