#!/usr/bin/env node
// lan-proxy.mjs : make the 3D scene + VM usable from other devices on the local network (phones too).
//
// The emulator needs SharedArrayBuffer, which browsers only allow on HTTPS (or localhost), so plain
// http://<ip>:5173 can show the scene but not run the VM. This serves the page over HTTPS with a
// self-signed certificate:
//   https://<ip>:8443/...   ->  a 3d-web dev server started here (port 5183)
// The normal localhost dev server and URL are not affected.
// Env: LAN_PORT (8443), WEB_PORT (5183).
import fs from "node:fs";
import os from "node:os";
import net from "node:net";
import http from "node:http";
import https from "node:https";
import path from "node:path";
import {fileURLToPath} from "node:url";
import {execFileSync, spawn} from "node:child_process";

const here = path.dirname(fileURLToPath(import.meta.url));
const dir = path.join(here, "certs");
const LAN_PORT = +(process.env.LAN_PORT ?? 8443);
const WEB_PORT = +(process.env.WEB_PORT ?? 5183);

const ips = Object.values(os.networkInterfaces()).flat().filter(i => i && i.family === "IPv4" && !i.internal).map(i => i.address);
const hostName = os.hostname().replace(/\.local$/, "") + ".local";

// A certificate for this machine's current addresses (regenerated when they change).
const sans = ["DNS:localhost", `DNS:${hostName}`, "IP:127.0.0.1", ...ips.map(ip => `IP:${ip}`)].join(",");
const keyFile = path.join(dir, "lan.key"), certFile = path.join(dir, "lan.crt"), sanFile = path.join(dir, "lan.san");
if (!fs.existsSync(certFile) || fs.readFileSync(sanFile, "utf8") !== sans) {
    fs.mkdirSync(dir, {recursive: true});
    execFileSync("openssl", ["req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1", "-nodes",
        "-days", "365", "-subj", "/CN=Computeum (local)", "-addext", `subjectAltName=${sans}`,
        "-keyout", keyFile, "-out", certFile], {stdio: "ignore"});
    fs.writeFileSync(sanFile, sans);
}

const web = spawn("npx", ["vite", "--port", String(WEB_PORT), "--strictPort", "--host", "127.0.0.1"],
    {cwd: path.join(here, "..", "..", "..", "3d-web"), stdio: ["ignore", "ignore", "inherit"]});
process.on("exit", () => web.kill());
for (const sig of ["SIGINT", "SIGTERM"]) process.on(sig, () => process.exit(0));

const upstreamFor = () => WEB_PORT;
// The dev server only answers for known Host names, so it always sees "localhost".
const headersFor = (req, port) => ({...req.headers, host: `localhost:${port}`});

const server = https.createServer({key: fs.readFileSync(keyFile), cert: fs.readFileSync(certFile)}, (req, res) => {
    const port = upstreamFor(req.url);
    const up = http.request({host: "127.0.0.1", port, method: req.method, path: req.url, headers: headersFor(req, port)}, r => {
        // Redirects from the dev server name its own origin; make them relative to ours.
        const h = {...r.headers};
        if (typeof h.location === "string") h.location = h.location.replace(`http://localhost:${port}`, "");
        res.writeHead(r.statusCode ?? 502, h);
        r.pipe(res);
    });
    up.on("error", () => { res.writeHead(502); res.end(`nothing is listening on localhost:${port}`); });
    req.pipe(up);
});
// WebSockets (hot reload): replay the upgrade request and splice the two sockets together.
server.on("upgrade", (req, socket, head) => {
    const port = upstreamFor(req.url);
    const up = net.connect(port, "127.0.0.1", () => {
        const lines = [`${req.method} ${req.url} HTTP/1.1`];
        for (const [k, v] of Object.entries(headersFor(req, port))) lines.push(`${k}: ${v}`);
        up.write(lines.join("\r\n") + "\r\n\r\n");
        up.write(head);
        socket.pipe(up); up.pipe(socket);
    });
    up.on("error", () => socket.destroy());
    socket.on("error", () => up.destroy());
});
server.listen(LAN_PORT, "0.0.0.0");

console.log("Open on another device and accept the certificate warning:");
for (const h of [...ips, hostName]) console.log(`  https://${h}:${LAN_PORT}/`);
