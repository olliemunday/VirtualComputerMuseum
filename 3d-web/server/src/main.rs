// Static file server for the 3D page. Std only, no crates.
//
// Serves, in order: dist/ (the built page), public/ (models, draco decoder) at /, and vms/ at /vms/.
// Every response is cross-origin isolated (COOP/COEP), which the emulators need for SharedArrayBuffer.
// Supports GET/HEAD, single Range requests (the disk chunks and models are fetched in pieces),
// ETag / If-None-Match, and keep-alive. Compression and TLS are left to a proxy (Caddy, nginx) if wanted.
//
// usage: computeum-server [--root DIR] [--port N] [--bind ADDR]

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
}

fn main() {
    let mut root = PathBuf::from(".");
    let mut port: u16 = 5173;
    let mut bind = String::from("0.0.0.0");
    let mut args = std::env::args().skip(1);
    while let Some(a) = args.next() {
        let mut value = |name: &str| args.next().unwrap_or_else(|| die(&format!("{name} needs a value")));
        match a.as_str() {
            "--root" => root = PathBuf::from(value("--root")),
            "--port" => port = value("--port").parse().unwrap_or_else(|_| die("bad --port")),
            "--bind" => bind = value("--bind"),
            _ => die(&format!("unknown argument {a}\nusage: computeum-server [--root DIR] [--port N] [--bind ADDR]")),
        }
    }
    let cfg = Arc::new(Config { dist: root.join("dist"), public: root.join("public"), vms: root.join("vms") });
    if !cfg.dist.join("index.html").is_file() {
        die(&format!("{} has no index.html: run ./build.sh first", cfg.dist.display()));
    }
    let listener = TcpListener::bind((bind.as_str(), port)).unwrap_or_else(|e| die(&format!("cannot listen on {bind}:{port}: {e}")));
    println!("serving {} on http://{bind}:{port}/", root.display());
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
        respond(&mut out, cfg, &req)?;
        if !req.keep_alive {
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

    let file_path = if let Some(rest) = rel.strip_prefix("/vms/") {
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
         Content-Type: {}\r\nConnection: {}\r\n{CORS}",
        cache_control(&url_path, &req.query),
        etag,
        content_type(&file_path),
        if req.keep_alive { "keep-alive" } else { "close" },
    );

    if let Some(inm) = &req.if_none_match {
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
