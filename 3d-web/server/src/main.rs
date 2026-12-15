// Static file server for the 3D page. Std only, no crates.
//
// Serves, in order: dist/ (the built page), public/ (models, draco decoder) at /, and vms/ at /vms/.
// Every response is cross-origin isolated (COOP/COEP), which the emulators need for SharedArrayBuffer.
// Supports GET/HEAD, single Range requests (the disk chunks and models are fetched in pieces),
// ETag / If-None-Match, and keep-alive. Compression and TLS are left to a proxy (Caddy, nginx) if wanted.
//
// With --data DIR and --token T (the desktop app does this) it also serves DIR/{disks,media,floppy-writes}/ at /native/:
// GET/HEAD with Range as above, and PUT to write (Content-Range: bytes a-b/*, or a whole file; X-Size creates or
// extends a sparse file). Every /native/ request needs the header X-Computeum-Token: T. No CORS there, no caching.
//
// usage: computeum-server [--root DIR] [--port N] [--bind ADDR] [--data DIR --token T]

mod isp;
mod net;
mod ppp;

use std::fs::File;
use std::io::{self, BufRead, BufReader, Read, Seek, SeekFrom, Write};
use std::net::{TcpListener, TcpStream};
use std::path::{Path, PathBuf};
use std::sync::Arc;
use std::thread;
use std::time::{Duration, UNIX_EPOCH};

const IMMUTABLE: &str = "public, max-age=31536000, immutable";
const REVALIDATE: &str = "no-cache";
const MAX_LINE: u64 = 16 * 1024;
const MAX_HEADERS: usize = 100;

struct Config {
    dist: PathBuf,
    public: PathBuf,
    vms: PathBuf,
    data: Option<PathBuf>,
    token: Option<String>,
}

fn main() {
    let mut root = PathBuf::from(".");
    let mut port: u16 = 5173;
    let mut bind = String::from("0.0.0.0");
    let mut data: Option<PathBuf> = None;
    let mut token: Option<String> = None;
    let mut args = std::env::args().skip(1);
    while let Some(a) = args.next() {
        let mut value = |name: &str| args.next().unwrap_or_else(|| die(&format!("{name} needs a value")));
        match a.as_str() {
            "--root" => root = PathBuf::from(value("--root")),
            "--port" => port = value("--port").parse().unwrap_or_else(|_| die("bad --port")),
            "--bind" => bind = value("--bind"),
            "--data" => data = Some(PathBuf::from(value("--data"))),
            "--token" => token = Some(value("--token")),
            _ => die(&format!("unknown argument {a}\nusage: computeum-server [--root DIR] [--port N] [--bind ADDR] [--data DIR --token T]")),
        }
    }
    let cfg = Arc::new(Config { dist: root.join("dist"), public: root.join("public"), vms: root.join("vms"), data, token });
    if cfg.data.is_some() != cfg.token.is_some() {
        die("--data and --token go together");
    }
    if !cfg.dist.join("index.html").is_file() {
        die(&format!("{} has no index.html: run ./build.sh first", cfg.dist.display()));
    }
    let listener = TcpListener::bind((bind.as_str(), port)).unwrap_or_else(|e| die(&format!("cannot listen on {bind}:{port}: {e}")));
    println!("serving {} on http://{bind}:{port}/", root.display());
    // The desktop app: the museum ISP that the PCs' modems dial (isp.rs).
    if cfg.data.is_some() {
        isp::start();
    }
    for stream in listener.incoming().flatten() {
        let cfg = Arc::clone(&cfg);
        thread::spawn(move || {
            let _ = handle(stream, &cfg);
        });
    }
}

fn die(msg: &str) -> ! {
    eprintln!("{msg}");
    std::process::exit(1);
}

struct Request {
    method: String,
    path: String,
    query: String,
    range: Option<String>,
    if_none_match: Option<String>,
    keep_alive: bool,
    content_length: u64,
    content_range: Option<String>,
    token: Option<String>,
    x_size: Option<u64>,
}

/// Reads one line of at most MAX_LINE bytes; None at end of stream.
fn read_line(reader: &mut BufReader<TcpStream>) -> io::Result<Option<String>> {
    let mut line = String::new();
    let n = reader.by_ref().take(MAX_LINE).read_line(&mut line)?;
    if n == 0 {
        return Ok(None);
    }
    if !line.ends_with('\n') {
        return Err(io::Error::new(io::ErrorKind::InvalidData, "line too long"));
    }
    Ok(Some(line.trim_end().to_string()))
}

fn read_request(reader: &mut BufReader<TcpStream>) -> io::Result<Option<Request>> {
    let first = loop {
        match read_line(reader)? {
            None => return Ok(None),
            Some(l) if l.is_empty() => continue, // stray blank line between requests
            Some(l) => break l,
        }
    };
    let mut parts = first.split(' ');
    let (method, target, version) = match (parts.next(), parts.next(), parts.next()) {
        (Some(m), Some(t), Some(v)) => (m, t, v),
        _ => return Err(io::Error::new(io::ErrorKind::InvalidData, "bad request line")),
    };
    let mut req = Request {
        method: method.to_string(),
        path: String::new(),
        query: String::new(),
        range: None,
        if_none_match: None,
        keep_alive: version == "HTTP/1.1",
        content_length: 0,
        content_range: None,
        token: None,
        x_size: None,
    };
    let (p, q) = target.split_once('?').unwrap_or((target, ""));
    req.path = p.to_string();
    req.query = q.split('#').next().unwrap_or("").to_string();
    for _ in 0..MAX_HEADERS {
        let line = match read_line(reader)? {
            None => break,
            Some(l) if l.is_empty() => return Ok(Some(req)),
            Some(l) => l,
        };
        if let Some((name, value)) = line.split_once(':') {
            let value = value.trim();
            match name.to_ascii_lowercase().as_str() {
                "range" => req.range = Some(value.to_string()),
                "if-none-match" => req.if_none_match = Some(value.to_string()),
                "content-length" => req.content_length = value.parse().unwrap_or(0),
                "content-range" => req.content_range = Some(value.to_string()),
                "x-computeum-token" => req.token = Some(value.to_string()),
                "x-size" => req.x_size = value.parse().ok(),
                "connection" => {
                    let v = value.to_ascii_lowercase();
                    if v.contains("close") {
                        req.keep_alive = false;
                    } else if v.contains("keep-alive") {
                        req.keep_alive = true;
                    }
                }
                _ => {}
            }
        }
    }
    Err(io::Error::new(io::ErrorKind::InvalidData, "too many headers"))
}

fn handle(stream: TcpStream, cfg: &Config) -> io::Result<()> {
    stream.set_read_timeout(Some(Duration::from_secs(30)))?;
    stream.set_nodelay(true)?;
    let mut out = stream.try_clone()?;
    let mut reader = BufReader::new(stream);
    while let Some(req) = read_request(&mut reader)? {
        let keep = if req.path.starts_with("/native/net/") {
            native_net(&mut reader, &mut out, cfg, &req)?
        } else if req.method == "PUT" && req.path.starts_with("/native/") {
            native_put(&mut reader, &mut out, cfg, &req)?
        } else {
            respond(&mut out, cfg, &req)?;
            req.keep_alive && req.content_length == 0 // an unread body would be taken for the next request
        };
        if !keep {
            break;
        }
    }
    Ok(())
}

fn percent_decode(s: &str) -> Option<String> {
    let b = s.as_bytes();
    let mut out = Vec::with_capacity(b.len());
    let mut i = 0;
    while i < b.len() {
        if b[i] == b'%' {
            let hex = std::str::from_utf8(b.get(i + 1..i + 3)?).ok()?;
            out.push(u8::from_str_radix(hex, 16).ok()?);
            i += 3;
        } else {
            out.push(b[i]);
            i += 1;
        }
    }
    String::from_utf8(out).ok()
}

/// base + rel, refusing anything that could leave base (.., backslashes, NUL) and dotfiles.
fn resolve(base: &Path, rel: &str) -> Option<PathBuf> {
    let mut path = base.to_path_buf();
    for seg in rel.split('/') {
        if seg.is_empty() {
            continue;
        }
        if seg.starts_with('.') || seg.contains('\\') || seg.contains('\0') {
            return None;
        }
        path.push(seg);
    }
    Some(path)
}

fn cache_control(path: &str, query: &str) -> &'static str {
    if path.starts_with("/native/") {
        return "no-store"; // files the app writes in place
    }
    if path.starts_with("/vms/") {
        // Chunks are named by content hash and never change; the manifest and NVRAM may.
        return if path.ends_with(".chunk") { IMMUTABLE } else { REVALIDATE };
    }
    if path.ends_with(".glb") && query.split('&').any(|p| p.starts_with("v=")) {
        return IMMUTABLE; // ?v=<content hash>, see build.sh
    }
    if path.starts_with("/assets/") && path.ends_with(".wasm") && !path.starts_with("/assets/emulators/") {
        return IMMUTABLE; // esbuild names these with a content hash
    }
    REVALIDATE
}

fn content_type(path: &Path) -> &'static str {
    match path.extension().and_then(|e| e.to_str()).unwrap_or("") {
        "html" => "text/html; charset=utf-8",
        "js" | "mjs" => "text/javascript; charset=utf-8",
        "css" => "text/css; charset=utf-8",
        "json" | "map" => "application/json",
        "wasm" => "application/wasm",
        "glb" => "model/gltf-binary",
        "gltf" => "model/gltf+json",
        "svg" => "image/svg+xml",
        "png" => "image/png",
        "jpg" | "jpeg" => "image/jpeg",
        "webp" => "image/webp",
        "txt" => "text/plain; charset=utf-8",
        "ttf" => "font/ttf",
        "woff2" => "font/woff2",
        _ => "application/octet-stream",
    }
}

/// CORS for pages on another origin (a phone on the LAN, a tunnel): the disks and models are fetched
/// with Range, which preflights. CORP is cross-origin so a COEP require-corp page may load them.
const CORS: &str = "Access-Control-Allow-Origin: *\r\nAccess-Control-Allow-Methods: GET, HEAD, OPTIONS\r\n\
    Access-Control-Allow-Headers: Range, If-None-Match, Cache-Control\r\n\
    Access-Control-Expose-Headers: Content-Length, Content-Range, Accept-Ranges, ETag\r\n\
    Access-Control-Allow-Private-Network: true\r\nAccess-Control-Max-Age: 86400\r\n\
    Cross-Origin-Resource-Policy: cross-origin\r\n";

fn respond(out: &mut TcpStream, cfg: &Config, req: &Request) -> io::Result<()> {
    let head_only = req.method == "HEAD";
    if req.method == "OPTIONS" {
        return out.write_all(format!("HTTP/1.1 204 No Content\r\n{CORS}Content-Length: 0\r\nConnection: {}\r\n\r\n",
            if req.keep_alive { "keep-alive" } else { "close" }).as_bytes());
    }
    if req.method != "GET" && !head_only {
        return simple(out, req, 405, "Method Not Allowed", "Allow: GET, HEAD, OPTIONS\r\n");
    }
    let url_path = match percent_decode(&req.path) {
        Some(p) if p.starts_with('/') => p,
        _ => return simple(out, req, 400, "Bad Request", ""),
    };
    let rel = if url_path == "/" { "/index.html" } else { url_path.as_str() };

    let native = url_path.starts_with("/native/");
    let file_path = if native {
        if !native_authorized(cfg, req) {
            return native_simple(out, req, 401, "Unauthorized");
        }
        native_path(cfg, &url_path["/native/".len()..]).filter(|p| p.is_file())
    } else if let Some(rest) = rel.strip_prefix("/vms/") {
        resolve(&cfg.vms, rest).filter(|p| p.is_file())
    } else {
        resolve(&cfg.dist, rel)
            .filter(|p| p.is_file())
            .or_else(|| resolve(&cfg.public, rel).filter(|p| p.is_file()))
    };
    let Some(file_path) = file_path else {
        return simple(out, req, 404, "Not Found", "");
    };
    let mut file = match File::open(&file_path) {
        Ok(f) => f,
        Err(_) => return simple(out, req, 404, "Not Found", ""),
    };
    let meta = file.metadata()?;
    let len = meta.len();
    let mtime = meta.modified().ok().and_then(|t| t.duration_since(UNIX_EPOCH).ok()).map_or(0, |d| d.as_secs());
    let etag = format!("\"{len:x}-{mtime:x}\"");

    let common = format!(
        "Cross-Origin-Opener-Policy: same-origin\r\nCross-Origin-Embedder-Policy: require-corp\r\n\
         X-Content-Type-Options: nosniff\r\nAccept-Ranges: bytes\r\nCache-Control: {}\r\nETag: {}\r\n\
         Content-Type: {}\r\nConnection: {}\r\n{}",
        cache_control(&url_path, &req.query),
        etag,
        content_type(&file_path),
        if req.keep_alive { "keep-alive" } else { "close" },
        if native { "" } else { CORS },
    );

    if let (false, Some(inm)) = (native, &req.if_none_match) {
        if inm.split(',').any(|t| t.trim() == etag || t.trim() == "*") {
            return out.write_all(format!("HTTP/1.1 304 Not Modified\r\n{common}\r\n").as_bytes());
        }
    }

    let (status, start, count, extra) = match parse_range(req.range.as_deref(), len) {
        Range::Full => ("200 OK", 0, len, String::new()),
        Range::Part(s, e) => ("206 Partial Content", s, e - s + 1, format!("Content-Range: bytes {s}-{e}/{len}\r\n")),
        Range::Unsatisfiable => {
            let h = format!("HTTP/1.1 416 Range Not Satisfiable\r\n{common}Content-Range: bytes */{len}\r\nContent-Length: 0\r\n\r\n");
            return out.write_all(h.as_bytes());
        }
    };
    out.write_all(format!("HTTP/1.1 {status}\r\n{common}{extra}Content-Length: {count}\r\n\r\n").as_bytes())?;
    if head_only || count == 0 {
        return Ok(());
    }
    file.seek(SeekFrom::Start(start))?;
    io::copy(&mut file.take(count), out)?;
    Ok(())
}

enum Range {
    Full,
    Part(u64, u64),
    Unsatisfiable,
}

/// A single `bytes=a-b`, `bytes=a-` or `bytes=-n` range; anything else is served whole.
fn parse_range(header: Option<&str>, len: u64) -> Range {
    let Some(spec) = header.and_then(|h| h.strip_prefix("bytes=")) else { return Range::Full };
    if spec.contains(',') || len == 0 {
        return Range::Full;
    }
    let Some((a, b)) = spec.split_once('-') else { return Range::Full };
    let (start, end) = if a.is_empty() {
        match b.parse::<u64>() {
            Ok(n) if n > 0 => (len.saturating_sub(n), len - 1),
            _ => return Range::Unsatisfiable,
        }
    } else {
        let Ok(start) = a.parse::<u64>() else { return Range::Full };
        let end = if b.is_empty() { len - 1 } else { b.parse::<u64>().map_or(len - 1, |e| e.min(len - 1)) };
        (start, end)
    };
    if start >= len || start > end {
        Range::Unsatisfiable
    } else {
        Range::Part(start, end)
    }
}

fn simple(out: &mut TcpStream, req: &Request, code: u16, text: &str, extra: &str) -> io::Result<()> {
    let body = format!("{code} {text}\n");
    let body = if req.method == "HEAD" { "" } else { body.as_str() };
    let len = format!("{code} {text}\n").len();
    out.write_all(
        format!(
            "HTTP/1.1 {code} {text}\r\nCross-Origin-Opener-Policy: same-origin\r\nCross-Origin-Embedder-Policy: require-corp\r\n\
             {CORS}Content-Type: text/plain; charset=utf-8\r\nContent-Length: {len}\r\nConnection: {}\r\n{extra}\r\n{body}",
            if req.keep_alive { "keep-alive" } else { "close" },
        )
        .as_bytes(),
    )
}

// ---- /native/: the desktop app's data folder -------------------------------------------------------------------

/// The areas of the data folder the page may reach.
const NATIVE_AREAS: [&str; 3] = ["disks", "media", "floppy-writes"];
/// The most one PUT may carry (the page writes in chunks well under this).
const MAX_PUT: u64 = 16 * 1024 * 1024;

fn native_authorized(cfg: &Config, req: &Request) -> bool {
    match (&cfg.token, &req.token) {
        (Some(want), Some(got)) => want.len() == got.len() && want.bytes().zip(got.bytes()).fold(0, |d, (a, b)| d | (a ^ b)) == 0,
        _ => false,
    }
}

/// <data>/<area>/<rest> for /native/<area>/<rest>; None for an unknown area, no file name, or a path leaving the area.
fn native_path(cfg: &Config, rest: &str) -> Option<PathBuf> {
    let data = cfg.data.as_ref()?;
    let (area, file) = rest.split_once('/')?;
    if !NATIVE_AREAS.contains(&area) || file.trim_matches('/').is_empty() {
        return None;
    }
    resolve(&data.join(area), file)
}

/// A bare reply on a /native/ route: no CORS, and a closed connection when a body may be unread.
fn native_simple(out: &mut TcpStream, req: &Request, code: u16, text: &str) -> io::Result<()> {
    let body = format!("{code} {text}\n");
    out.write_all(
        format!(
            "HTTP/1.1 {code} {text}\r\nCross-Origin-Opener-Policy: same-origin\r\nCross-Origin-Embedder-Policy: require-corp\r\n\
             Cache-Control: no-store\r\nContent-Type: text/plain; charset=utf-8\r\nContent-Length: {}\r\nConnection: {}\r\n\r\n{body}",
            body.len(),
            if req.keep_alive && req.content_length == 0 { "keep-alive" } else { "close" },
        )
        .as_bytes(),
    )
}

/// /native/net/<op>: sockets for the modem (net.rs). The body (a send) is read here; returns whether the connection can be kept.
fn native_net(reader: &mut BufReader<TcpStream>, out: &mut TcpStream, cfg: &Config, req: &Request) -> io::Result<bool> {
    const MAX_NET_BODY: u64 = 1024 * 1024;
    if req.content_length > MAX_NET_BODY || !native_authorized(cfg, req) {
        let close = Request { keep_alive: false, content_length: 1, ..clone_head(req) };
        native_simple(out, &close, if req.content_length > MAX_NET_BODY { 413 } else { 401 }, if req.content_length > MAX_NET_BODY { "Payload Too Large" } else { "Unauthorized" })?;
        return Ok(false);
    }
    let mut body = vec![0u8; req.content_length as usize];
    reader.read_exact(&mut body)?;
    let op = req.path["/native/net/".len()..].trim_matches('/');
    net::handle(out, op, &req.query, &body, req.keep_alive)?;
    Ok(req.keep_alive)
}

/// `bytes a-b/*` (or `/total`) as (a, b).
fn parse_content_range(h: &str) -> Option<(u64, u64)> {
    let (range, _) = h.strip_prefix("bytes ")?.split_once('/')?;
    let (a, b) = range.split_once('-')?;
    let (a, b) = (a.parse::<u64>().ok()?, b.parse::<u64>().ok()?);
    (a <= b).then_some((a, b))
}

/// PUT /native/<area>/<file>. Returns whether the connection can be kept.
/// With Content-Range the body is written at that offset (the file grows, sparse, as needed); without it the body
/// replaces the file. X-Size creates the file or grows it to that size (never shrinks it). Replies 204 with the size.
fn native_put(reader: &mut BufReader<TcpStream>, out: &mut TcpStream, cfg: &Config, req: &Request) -> io::Result<bool> {
    // Refusals leave the body unread, so they close the connection.
    let refuse = |out: &mut TcpStream, code: u16, text: &str| -> io::Result<bool> {
        let close = Request { keep_alive: false, ..clone_head(req) };
        native_simple(out, &close, code, text)?;
        Ok(false)
    };
    if !native_authorized(cfg, req) {
        return refuse(out, 401, "Unauthorized");
    }
    let Some(path) = percent_decode(&req.path).and_then(|p| native_path(cfg, &p["/native/".len()..])) else {
        return refuse(out, 404, "Not Found");
    };
    if req.content_length > MAX_PUT {
        return refuse(out, 413, "Payload Too Large");
    }
    let at = match req.content_range.as_deref().map(parse_content_range) {
        None => None,
        Some(Some((a, b))) if b - a + 1 == req.content_length => Some(a),
        Some(_) => return refuse(out, 400, "Bad Content-Range"),
    };
    if path.is_dir() {
        return refuse(out, 400, "Is a directory");
    }
    if let Some(dir) = path.parent() {
        if std::fs::create_dir_all(dir).is_err() {
            return refuse(out, 500, "Cannot create folder");
        }
    }
    let mut file = match std::fs::OpenOptions::new().read(true).write(true).create(true).truncate(false).open(&path) {
        Ok(f) => f,
        Err(_) => return refuse(out, 500, "Cannot open file"),
    };
    if at.is_none() && (req.content_length > 0 || req.x_size.is_none()) {
        file.set_len(0)?; // a whole-file PUT replaces the file
    }
    file.seek(SeekFrom::Start(at.unwrap_or(0)))?;
    let n = io::copy(&mut reader.by_ref().take(req.content_length), &mut file)?;
    if n != req.content_length {
        return Ok(false); // the client went away mid-body
    }
    if let Some(size) = req.x_size {
        if file.metadata()?.len() < size {
            file.set_len(size)?;
        }
    }
    let size = file.metadata()?.len();
    out.write_all(
        format!(
            "HTTP/1.1 204 No Content\r\nCross-Origin-Opener-Policy: same-origin\r\nCross-Origin-Embedder-Policy: require-corp\r\n\
             Cache-Control: no-store\r\nX-Size: {size}\r\nContent-Length: 0\r\nConnection: {}\r\n\r\n",
            if req.keep_alive { "keep-alive" } else { "close" },
        )
        .as_bytes(),
    )?;
    Ok(req.keep_alive)
}

fn clone_head(req: &Request) -> Request {
    Request {
        method: req.method.clone(),
        path: req.path.clone(),
        query: req.query.clone(),
        range: None,
        if_none_match: None,
        keep_alive: req.keep_alive,
        content_length: req.content_length,
        content_range: None,
        token: None,
        x_size: None,
    }
}
