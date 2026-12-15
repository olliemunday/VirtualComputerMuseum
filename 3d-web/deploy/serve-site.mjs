// Serve 3d-web/site/ locally roughly as Cloudflare Pages would: COOP/COEP headers, Range, and 404.html for a missing
// file. A quick check of a deploy build without wrangler. usage: node deploy/serve-site.mjs [port] [delay-ms]
// (default 8788). delay-ms holds each disk chunk back that long (±30%), like a fetch over the internet; each port is
// its own origin, so a new port also starts with an empty browser cache.
import { createServer } from 'node:http';
import { createReadStream, statSync, readFileSync } from 'node:fs';
import { join, extname, normalize } from 'node:path';
import { fileURLToPath } from 'node:url';

const SITE = fileURLToPath(new URL('../site/', import.meta.url));
const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.mjs': 'text/javascript', '.wasm': 'application/wasm',
  '.json': 'application/json', '.css': 'text/css', '.svg': 'image/svg+xml', '.png': 'image/png', '.jpg': 'image/jpeg',
  '.jpeg': 'image/jpeg', '.glb': 'model/gltf-binary', '.woff2': 'font/woff2', '.txt': 'text/plain' };
const port = Number(process.argv[2] ?? 8788);
const delay = Number(process.argv[3] ?? 0);
const seen = new Map();   // chunk path -> requests (GET /__stats)

createServer((req, res) => {
  res.setHeader('Cross-Origin-Opener-Policy', 'same-origin');
  res.setHeader('Cross-Origin-Embedder-Policy', 'require-corp');
  res.setHeader('Cross-Origin-Resource-Policy', 'cross-origin');
  let path = normalize(decodeURIComponent(new URL(req.url, 'http://x').pathname));
  if (path === '/__stats') {   // chunk requests: total, distinct, and how many were fetched more than once
    const counts = [...seen.values()];
    res.writeHead(200, { 'Content-Type': 'application/json', 'Cache-Control': 'no-store' });
    return res.end(JSON.stringify({ total: counts.reduce((a, b) => a + b, 0), distinct: counts.length, repeated: counts.filter((n) => n > 1).length }));
  }
  if (path.endsWith('.chunk')) seen.set(path, (seen.get(path) ?? 0) + 1);
  if (path.endsWith('/')) path += 'index.html';
  const file = join(SITE, path);
  let st;
  try { st = file.startsWith(SITE) && statSync(file); } catch { st = null; }
  if (!st || !st.isFile()) {
    res.writeHead(404, { 'Content-Type': 'text/html' });
    return res.end(readFileSync(join(SITE, '404.html')));
  }
  if (path.startsWith('/vms/')) console.log(`vms ${st.size} ${path}`);   // to see what a boot downloads
  res.setHeader('Cache-Control', path.endsWith('.chunk') ? 'public, max-age=31536000, immutable' : 'no-cache');   // as _headers
  if (delay && path.endsWith('.chunk')) return void setTimeout(() => send(req, res, file, st), delay * (0.7 + Math.random() * 0.6));
  send(req, res, file, st);
}).listen(port, '127.0.0.1', () => console.log(`site/ on http://127.0.0.1:${port}${delay ? `, chunks delayed ${delay} ms` : ''}`));

function send(req, res, file, st) {
  res.setHeader('Content-Type', TYPES[extname(file).toLowerCase()] ?? 'application/octet-stream');
  res.setHeader('Accept-Ranges', 'bytes');
  const m = /^bytes=(\d*)-(\d*)$/.exec(req.headers.range ?? '');
  if (m && (m[1] || m[2])) {
    let start = m[1] ? Number(m[1]) : Math.max(0, st.size - Number(m[2]));
    let end = m[1] && m[2] ? Math.min(Number(m[2]), st.size - 1) : st.size - 1;
    res.writeHead(206, { 'Content-Range': `bytes ${start}-${end}/${st.size}`, 'Content-Length': end - start + 1 });
    return req.method === 'HEAD' ? res.end() : createReadStream(file, { start, end }).pipe(res);
  }
  res.writeHead(200, { 'Content-Length': st.size });
  req.method === 'HEAD' ? res.end() : createReadStream(file).pipe(res);
}
