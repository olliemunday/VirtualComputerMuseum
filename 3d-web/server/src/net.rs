// /native/net/: plain TCP sockets for the emulated modem (86Box, desktop app only). The page's emulator worker
// cannot open sockets, so it asks here with synchronous requests (like native-disk.ts does for disks).
// A socket is an id; a reader thread per connection keeps what arrives, so recv never blocks.
//
//   POST connect?host=H&port=P   -> "<id>"   (connects in the background; poll state)
//   GET  state?id=N              -> connecting | connected | failed
//   GET  recv?id=N&max=M         -> up to M bytes; X-Net-Eof: 1 once the peer closed and everything was read
//   POST send?id=N  (body)       -> "<bytes sent>"
//   POST close?id=N              -> "ok"
//   POST listen?port=P           -> "<id>"   (loopback only)
//   GET  accept?id=N             -> "<id of a new connection>" or "0"
//
// Same token rule as the rest of /native/ (the caller checks it); the page never sees a path or a file here.

use std::collections::{HashMap, VecDeque};
use std::io::{self, Read, Write};
use std::net::{Shutdown, SocketAddr, TcpListener, TcpStream, ToSocketAddrs};
use std::sync::{Arc, Mutex, OnceLock};
use std::thread;
use std::time::Duration;

const MAX_SEND: usize = 1024 * 1024;
const MAX_BUFFERED: usize = 1024 * 1024;
const CONNECT_TIMEOUT: Duration = Duration::from_secs(20);

#[derive(Clone, Copy, PartialEq)]
enum State {
    Connecting,
    Connected,
    Failed,
}

struct Conn {
    state: State,
    stream: Option<TcpStream>,
    buf: VecDeque<u8>,
    eof: bool,
}

#[derive(Default)]
struct Table {
    next: u32,
    conns: HashMap<u32, Arc<Mutex<Conn>>>,
    listeners: HashMap<u32, TcpListener>,
}

fn table() -> &'static Mutex<Table> {
    static T: OnceLock<Mutex<Table>> = OnceLock::new();
    T.get_or_init(|| Mutex::new(Table { next: 1, ..Default::default() }))
}

fn add_conn(conn: Conn) -> (u32, Arc<Mutex<Conn>>) {
    let mut t = table().lock().unwrap();
    let id = t.next;
    t.next += 1;
    let c = Arc::new(Mutex::new(conn));
    t.conns.insert(id, Arc::clone(&c));
    (id, c)
}

fn get_conn(id: u32) -> Option<Arc<Mutex<Conn>>> {
    table().lock().unwrap().conns.get(&id).cloned()
}

/// Starts the thread that moves what the peer sends into the connection's buffer.
fn spawn_reader(conn: Arc<Mutex<Conn>>, mut stream: TcpStream) {
    thread::spawn(move || {
        let mut chunk = [0u8; 16 * 1024];
        loop {
            if conn.lock().unwrap().buf.len() > MAX_BUFFERED {
                thread::sleep(Duration::from_millis(5)); // the guest is slower than the line: let TCP back up
                continue;
            }
            match stream.read(&mut chunk) {
                Ok(0) | Err(_) => break,
                Ok(n) => conn.lock().unwrap().buf.extend(&chunk[..n]),
            }
        }
        conn.lock().unwrap().eof = true;
    });
}

fn start_connect(host: String, port: u16) -> u32 {
    let (id, conn) = add_conn(Conn { state: State::Connecting, stream: None, buf: VecDeque::new(), eof: false });
    thread::spawn(move || {
        let addrs: Vec<SocketAddr> = (host.as_str(), port).to_socket_addrs().map(|a| a.collect()).unwrap_or_default();
        let stream = addrs.iter().find_map(|a| TcpStream::connect_timeout(a, CONNECT_TIMEOUT).ok());
        match stream {
            Some(s) => {
                let _ = s.set_nodelay(true);
                let reader = s.try_clone();
                let mut c = conn.lock().unwrap();
                c.stream = Some(s);
                c.state = State::Connected;
                drop(c);
                if let Ok(r) = reader {
                    spawn_reader(Arc::clone(&conn), r);
                }
            }
            None => {
                eprintln!("net: connect to {host}:{port} failed");
                let mut c = conn.lock().unwrap();
                c.state = State::Failed;
                c.eof = true;
            }
        }
    });
    id
}

fn query_param<'a>(query: &'a str, name: &str) -> Option<&'a str> {
    query.split('&').find_map(|kv| kv.split_once('=').filter(|(k, _)| *k == name).map(|(_, v)| v))
}

fn reply(out: &mut (impl Write + ?Sized),keep_alive: bool, code: u16, text: &str, eof: bool, body: &[u8]) -> io::Result<()> {
    out.write_all(
        format!(
            "HTTP/1.1 {code} {text}\r\nCross-Origin-Opener-Policy: same-origin\r\nCross-Origin-Embedder-Policy: require-corp\r\n\
             Cache-Control: no-store\r\nContent-Type: application/octet-stream\r\nX-Net-Eof: {}\r\nContent-Length: {}\r\nConnection: {}\r\n\r\n",
            eof as u8,
            body.len(),
            if keep_alive { "keep-alive" } else { "close" },
        )
        .as_bytes(),
    )?;
    out.write_all(body)
}

/// Handles one /native/net/<op> request. `body` is the request's body, already read. Returns nothing: the connection
/// is kept or closed by the caller from `keep_alive`.
pub fn handle(out: &mut impl Write, op: &str, query: &str, body: &[u8], keep_alive: bool) -> io::Result<()> {
    let id = query_param(query, "id").and_then(|v| v.parse::<u32>().ok());
    if matches!(op, "connect" | "listen" | "accept" | "close") {
        eprintln!("net: {op} {query}"); // one line per call that opens or ends a socket, not per byte
    }
    let ok = |out: &mut dyn Write, s: &str| reply(out, keep_alive, 200, "OK", false, s.as_bytes());
    match op {
        "connect" => {
            let host = query_param(query, "host").filter(|h| !h.is_empty() && h.len() < 256);
            let port = query_param(query, "port").and_then(|p| p.parse::<u16>().ok());
            let (Some(host), Some(port)) = (host, port) else { return reply(out, keep_alive, 400, "Bad Request", false, b"host, port") };
            let Some(host) = crate::percent_decode(host) else { return reply(out, keep_alive, 400, "Bad Request", false, b"host") };
            ok(out,&start_connect(host, port).to_string())
        }
        "state" => {
            let Some(c) = id.and_then(get_conn) else { return reply(out, keep_alive, 404, "Not Found", false, b"no such socket") };
            let s = match c.lock().unwrap().state {
                State::Connecting => "connecting",
                State::Connected => "connected",
                State::Failed => "failed",
            };
            ok(out, s)
        }
        "recv" => {
            let Some(c) = id.and_then(get_conn) else { return reply(out, keep_alive, 404, "Not Found", false, b"no such socket") };
            let max = query_param(query, "max").and_then(|m| m.parse::<usize>().ok()).unwrap_or(4096).min(256 * 1024);
            let mut c = c.lock().unwrap();
            let n = max.min(c.buf.len());
            let data: Vec<u8> = c.buf.drain(..n).collect();
            let eof = c.eof && c.buf.is_empty();
            reply(out, keep_alive, 200, "OK", eof, &data)
        }
        "send" => {
            let Some(c) = id.and_then(get_conn) else { return reply(out, keep_alive, 404, "Not Found", false, b"no such socket") };
            let mut stream = match c.lock().unwrap().stream.as_ref().map(|s| s.try_clone()) {
                Some(Ok(s)) => s,
                _ => return reply(out, keep_alive, 409, "Conflict", false, b"not connected"),
            };
            let body = &body[..body.len().min(MAX_SEND)];
            let sent = match stream.write_all(body) {
                Ok(()) => body.len(),
                Err(_) => return reply(out, keep_alive, 410, "Gone", true, b"closed"),
            };
            ok(out, &sent.to_string())
        }
        "close" => {
            if let Some(id) = id {
                let mut t = table().lock().unwrap();
                t.listeners.remove(&id);
                if let Some(c) = t.conns.remove(&id) {
                    if let Some(s) = c.lock().unwrap().stream.take() {
                        let _ = s.shutdown(Shutdown::Both);
                    }
                }
            }
            ok(out, "ok")
        }
        "listen" => {
            let Some(port) = query_param(query, "port").and_then(|p| p.parse::<u16>().ok()) else {
                return reply(out, keep_alive, 400, "Bad Request", false, b"port");
            };
            // A PC that was turned off never said close: its old listener on this port gives way to the new one.
            table().lock().unwrap().listeners.retain(|_, l| l.local_addr().map(|a| a.port() != port).unwrap_or(false));
            match TcpListener::bind(("127.0.0.1", port)) {
                Ok(l) => {
                    let _ = l.set_nonblocking(true);
                    let mut t = table().lock().unwrap();
                    let id = t.next;
                    t.next += 1;
                    t.listeners.insert(id, l);
                    ok(out, &id.to_string())
                }
                Err(e) => reply(out, keep_alive, 409, "Conflict", false, e.to_string().as_bytes()),
            }
        }
        "accept" => {
            let accepted = {
                let t = table().lock().unwrap();
                id.and_then(|id| t.listeners.get(&id)).and_then(|l| l.accept().ok())
            };
            match accepted {
                Some((s, _)) => {
                    let _ = s.set_nonblocking(false);
                    let _ = s.set_nodelay(true);
                    let reader = s.try_clone();
                    let (new_id, conn) = add_conn(Conn { state: State::Connected, stream: Some(s), buf: VecDeque::new(), eof: false });
                    if let Ok(r) = reader {
                        spawn_reader(conn, r);
                    }
                    ok(out, &new_id.to_string())
                }
                None => ok(out, "0"),
            }
        }
        // The ISP line's settings (isp.rs): POST isp?route=protoweb|oldnet|internet&year=Y&bps=N; GET isp reads them.
        "isp" => ok(out, &crate::isp::configure(query)),
        _ => reply(out, keep_alive, 404, "Not Found", false, b"unknown operation"),
    }
}
