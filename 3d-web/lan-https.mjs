#!/usr/bin/env node
// lan-https.mjs : open the 3D page from a phone / other device on the LAN.
// Browsers only enable SharedArrayBuffer (cross-origin isolation, needed by the emulators) on HTTPS or
// localhost, so plain http://<ip>:5173 shows "not cross-origin isolated". This serves the running
// computeum-server (./run.sh) over HTTPS with a self-signed certificate: accept the warning once.
//   node lan-https.mjs         -> https://<ip>:8443/
// Env: LAN_PORT (8443), UPSTREAM_PORT (5173).
import fs from 'node:fs';
import os from 'node:os';
import http from 'node:http';
import https from 'node:https';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { execFileSync } from 'node:child_process';

const here = path.dirname(fileURLToPath(import.meta.url));
const dir = path.join(here, 'certs');
const LAN_PORT = +(process.env.LAN_PORT ?? 8443);
const UP = +(process.env.UPSTREAM_PORT ?? 5173);
const ips = Object.values(os.networkInterfaces()).flat().filter(i => i && i.family === 'IPv4' && !i.internal).map(i => i.address);
const hostName = os.hostname().replace(/\.local$/, '') + '.local';

const sans = ['DNS:localhost', `DNS:${hostName}`, 'IP:127.0.0.1', ...ips.map(ip => `IP:${ip}`)].join(',');
const keyFile = path.join(dir, 'lan.key'), certFile = path.join(dir, 'lan.crt'), sanFile = path.join(dir, 'lan.san');
if (!fs.existsSync(certFile) || fs.readFileSync(sanFile, 'utf8') !== sans) {
  fs.mkdirSync(dir, { recursive: true });
  execFileSync('openssl', ['req', '-x509', '-newkey', 'ec', '-pkeyopt', 'ec_paramgen_curve:prime256v1', '-nodes',
    '-days', '365', '-subj', '/CN=Computeum (local)', '-addext', `subjectAltName=${sans}`,
    '-keyout', keyFile, '-out', certFile], { stdio: 'ignore' });
  fs.writeFileSync(sanFile, sans);
}

https.createServer({ key: fs.readFileSync(keyFile), cert: fs.readFileSync(certFile) }, (req, res) => {
  const up = http.request({ host: '127.0.0.1', port: UP, method: req.method, path: req.url, headers: req.headers }, r => {
    res.writeHead(r.statusCode ?? 502, r.headers);
    r.pipe(res);
  });
  up.on('error', () => { res.writeHead(502); res.end(`nothing is listening on localhost:${UP} (run ./run.sh)`); });
  res.on('close', () => up.destroy());
  req.pipe(up);
}).listen(LAN_PORT, '0.0.0.0');

console.log('Open on your phone and accept the certificate warning:');
for (const h of [...ips, hostName]) console.log(`  https://${h}:${LAN_PORT}/`);
