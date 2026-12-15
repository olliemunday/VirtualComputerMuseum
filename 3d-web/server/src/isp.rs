// The museum ISP (1-800-555-0190; the modem's phonebook maps it to 127.0.0.1:ISP_PORT, 3d-web/src/pc-build/phone.ts):
// a guest dials in with PPP (ppp.rs, e.g. Windows 95 Dial-Up Networking) and gets a small user-space NAT. Nothing here needs root or a network device: every TCP
// connection the guest opens is ended here and remade as an ordinary socket from this process.
//
//   DNS (UDP 53, any address)  answered here: every name gets a made-up address in 198.18.0.0/15, kept per call, so
//                              names that no longer exist (1990s sites) still resolve; the name goes along to routing.
//   TCP port 80                HTTP, sent to the chosen archive (Protoweb, TheOldNet) as a proxy request, or
//                              straight to the site on the Internet. Requests go one per connection (Connection: close).
//   other TCP                  straight to the real host (telnet, IRC, FTP, POP3, a guest's own proxy setting...).
//   ICMP echo                  answered here, so `ping` works.
//   other UDP, other ICMP      dropped.
//
// The link runs at modem speed (Config.bps; 0 for no limit): bytes to the guest leave at that rate, and TCP sends new
// data only while the line's queue is short, so a download takes as long as it did on a real modem.
//
// TCP is kept simple, as the link is one slow, lossless hop: in-order data only (anything else is re-ACKed and the
// guest resends), go-back-N retransmission on a timer, no congestion control, no window scaling or SACK.

use std::collections::{HashMap, VecDeque};
use std::io::{self, Read, Write};
use std::net::{Shutdown, SocketAddr, TcpStream, ToSocketAddrs};
use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::mpsc::{self, Receiver, RecvTimeoutError, Sender};
use std::sync::{Arc, Mutex, OnceLock};
use std::thread;
use std::time::{Duration, Instant};

use crate::ppp::{self, Deframer, Link, GUEST_IP};

// ---- settings -----------------------------------------------------------------------------------------------

#[derive(Clone, Debug, PartialEq)]
pub enum Route {
    /// The live Internet.
    Internet,
    /// Protoweb's archive proxy (protoweb.org): rebuilt 1990s sites.
    Protoweb,
    /// TheOldNet's Wayback proxy for a year (theoldnet.com, port = year, 1996-2012).
    OldNet(u16),
}

#[derive(Clone, Debug)]
pub struct Config {
    pub route: Route,
    /// Line speed in bits per second; 0 = as fast as it goes.
    pub bps: u32,
    /// TheOldNet proxy's Basic auth (base64 `user:password`), or None to send no login.
    pub oldnet_auth: Option<String>,
}

/// The shared TheOldNet login, `theoldnet:esa8VaiG`, published at https://theoldnet.com/docs/httpproxy. It "may change
/// in the future"; the page sends the one set in Settings > Network.
const OLDNET_AUTH: &str = "dGhlb2xkbmV0OmVzYThWYWlH";

fn config() -> &'static Mutex<Config> {
    static C: OnceLock<Mutex<Config>> = OnceLock::new();
    C.get_or_init(|| Mutex::new(Config { route: Route::Protoweb, bps: 33600, oldnet_auth: Some(OLDNET_AUTH.to_string()) }))
}

/// Applies `route=internet|protoweb|oldnet`, `year=1996..2012` and `bps=N` (any may be missing); returns the
/// settings now in force as text. A call already connected follows them from its next connection (and its line
/// speed at once).
pub fn configure(query: &str) -> String {
    let get = |k: &str| query.split('&').find_map(|kv| kv.split_once('=').filter(|(a, _)| *a == k).map(|(_, v)| url_decode(v)));
    let mut c = config().lock().unwrap();
    let year = get("year").and_then(|y| y.parse::<u16>().ok()).map(|y| y.clamp(1996, 2012));
    match get("route").as_deref() {
        Some("internet") => c.route = Route::Internet,
        Some("protoweb") => c.route = Route::Protoweb,
        Some("oldnet") => c.route = Route::OldNet(year.unwrap_or(1998)),
        _ => {}
    }
    if let Some(b) = get("bps").and_then(|b| b.parse::<u32>().ok()) {
        c.bps = b.min(10_000_000);
    }
    if let (Some(user), Some(pass)) = (get("user"), get("pass")) {
        c.oldnet_auth = if user.is_empty() && pass.is_empty() { None } else { Some(base64(format!("{user}:{pass}").as_bytes())) };
    }
    describe(&c)
}

fn describe(c: &Config) -> String {
    let route = match &c.route {
        Route::Internet => "internet".to_string(),
        Route::Protoweb => "protoweb".to_string(),
        Route::OldNet(y) => format!("oldnet {y}"),
    };
    format!("route={route} bps={} oldnet_login={}", c.bps, if c.oldnet_auth.is_some() { "set" } else { "none" })
}

/// `application/x-www-form-urlencoded` value: `+` is a space, `%XX` a byte.
fn url_decode(v: &str) -> String {
    let b = v.as_bytes();
    let mut out = Vec::with_capacity(b.len());
    let mut i = 0;
    while i < b.len() {
        match b[i] {
            b'+' => out.push(b' '),
            b'%' if i + 2 < b.len() => {
                match u8::from_str_radix(std::str::from_utf8(&b[i + 1..i + 3]).unwrap_or(""), 16) {
                    Ok(x) => { out.push(x); i += 2; }
                    Err(_) => out.push(b'%'),
                }
            }
            c => out.push(c),
        }
        i += 1;
    }
    String::from_utf8_lossy(&out).into_owned()
}

fn base64(data: &[u8]) -> String {
    const T: &[u8; 64] = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    let mut out = String::new();
    for c in data.chunks(3) {
        let n = (c[0] as u32) << 16 | (*c.get(1).unwrap_or(&0) as u32) << 8 | *c.get(2).unwrap_or(&0) as u32;
        for k in 0..4 {
            out.push(if k <= c.len() { T[(n >> (18 - 6 * k) & 63) as usize] as char } else { '=' });
        }
    }
    out
}

/// Where port 80 goes: a proxy (host, port, Basic auth if it wants one), or None for straight to the site.
fn http_proxy(c: &Config) -> Option<(String, u16, Option<String>)> {
    match c.route {
        Route::Internet => None,
        Route::Protoweb => Some(("wayback.protoweb.org".to_string(), 7851, None)),
        Route::OldNet(year) => Some(("theoldnet.com".to_string(), year, c.oldnet_auth.clone())),
    }
}

// ---- the session ----------------------------------------------------------------------------------------------

enum Ev {
    Modem(Vec<u8>),
    ModemClosed,
    Connected(u32, io::Result<TcpStream>),
    Data(u32, Vec<u8>),
    Eof(u32),
}

const MSS: usize = ppp::MRU as usize - 40;
const OUR_WINDOW: u16 = 16384;
const WIRE_LOW: usize = 3000; // TCP sends new data only while fewer bytes than this wait for the line
const MAX_BUFFERED: usize = 256 * 1024; // per connection, from the remote end, before its reader waits
const RTO_MIN: Duration = Duration::from_millis(1500);
const RTO_MAX: Duration = Duration::from_secs(12);

const ISP_PORT: u16 = 20190;

/// Answers calls on the loopback, one thread each. A port already in use is reported; the server carries on.
pub fn start() {
    match std::net::TcpListener::bind(("127.0.0.1", ISP_PORT)) {
        Ok(l) => {
            thread::spawn(move || {
                for s in l.incoming().flatten() {
                    thread::spawn(move || {
                        let _ = serve(s);
                    });
                }
            });
        }
        Err(e) => eprintln!("isp: cannot answer on port {ISP_PORT}: {e}"),
    }
}

/// Runs one call on the ISP line until either side hangs up.
pub fn serve(modem: TcpStream) -> io::Result<()> {
    eprintln!("isp: call in ({})", describe(&config().lock().unwrap()));
    let (tx, rx) = mpsc::channel();
    {
        let mut reader = modem.try_clone()?;
        let tx = tx.clone();
        thread::spawn(move || {
            let mut buf = [0u8; 4096];
            loop {
                match reader.read(&mut buf) {
                    Ok(0) | Err(_) => break,
                    Ok(n) => {
                        if tx.send(Ev::Modem(buf[..n].to_vec())).is_err() {
                            return;
                        }
                    }
                }
            }
            let _ = tx.send(Ev::ModemClosed);
        });
    }
    let seed = Instant::now().elapsed().subsec_nanos() ^ std::process::id().rotate_left(16) ^ 0x5eed_1234;
    let mut s = Session {
        link: Link::new(seed | 1),
        deframer: Deframer::default(),
        wire: VecDeque::new(),
        modem,
        tx,
        conns: HashMap::new(),
        by_key: HashMap::new(),
        next_conn: 1,
        names: Names::default(),
        ip_id: 1,
        iss_seed: seed,
        allowance: 0.0,
        last_pace: Instant::now(),
    };
    let r = s.run(rx);
    for c in s.conns.values() {
        c.close_remote();
    }
    eprintln!("isp: call ended");
    r
}

#[derive(Default)]
struct Names {
    by_name: HashMap<String, [u8; 4]>,
    by_ip: HashMap<[u8; 4], String>,
    next: u32,
}

impl Names {
    /// The made-up address for a name (198.18.0.1, .2, ...).
    fn ip_for(&mut self, name: &str) -> [u8; 4] {
        let name = name.trim_end_matches('.').to_ascii_lowercase();
        if let Some(ip) = self.by_name.get(&name) {
            return *ip;
        }
        self.next += 1;
        let n = (198u32 << 24 | 18 << 16) + (self.next % 131070) + 1;
        let ip = n.to_be_bytes();
        self.by_name.insert(name.clone(), ip);
        self.by_ip.insert(ip, name);
        ip
    }
}

struct Session {
    link: Link,
    deframer: Deframer,
    /// Framed bytes waiting for the line.
    wire: VecDeque<u8>,
    modem: TcpStream,
    tx: Sender<Ev>,
    conns: HashMap<u32, Conn>,
    by_key: HashMap<([u8; 4], u16, u16), u32>, // (remote ip, remote port, guest port) -> conn
    next_conn: u32,
    names: Names,
    ip_id: u16,
    iss_seed: u32,
    allowance: f64,
    last_pace: Instant,
}

#[derive(PartialEq)]
enum State {
    Connecting,  // guest SYN seen, remote connect under way
    SynAckSent,  // waiting for the guest's ACK of our SYN
    Open,
}

struct Conn {
    rip: [u8; 4],
    rport: u16,
    gport: u16,
    state: State,
    rcv_nxt: u32,
    iss: u32,
    snd_una: u32,
    snd_nxt: u32,
    peer_wnd: u32,
    mss: usize,
    /// Bytes from the remote end, from snd_una on (sent but unacknowledged, then not yet sent).
    sendbuf: VecDeque<u8>,
    remote_eof: bool,
    fin_sent: bool,
    fin_acked: bool,
    guest_fin: bool,
    /// To the remote end's writer thread (None before connecting, and once the guest has finished sending).
    writer: Option<Sender<Vec<u8>>>,
    /// Guest data that arrived before the remote end was connected.
    early: Vec<u8>,
    /// HTTP for a proxy: the request head collected until the blank line, then rewritten.
    http: Option<HttpHead>,
    sock: Option<TcpStream>,
    buffered: Arc<AtomicUsize>,
    last_progress: Instant,
    rto: Duration,
}

struct HttpHead {
    buf: Vec<u8>,
    host: String,
    auth: Option<String>,
}

fn seq_gt(a: u32, b: u32) -> bool {
    (a.wrapping_sub(b) as i32) > 0
}

impl Conn {
    fn close_remote(&self) {
        if let Some(s) = &self.sock {
            let _ = s.shutdown(Shutdown::Both);
        }
    }
}

impl Session {
    fn run(&mut self, rx: Receiver<Ev>) -> io::Result<()> {
        let mut last_tick = Instant::now();
        let mut last_timers = Instant::now();
        loop {
            match rx.recv_timeout(Duration::from_millis(10)) {
                Ok(ev) => {
                    if !self.event(ev)? {
                        return Ok(());
                    }
                    // Take whatever else is queued before pacing.
                    while let Ok(ev) = rx.try_recv() {
                        if !self.event(ev)? {
                            return Ok(());
                        }
                    }
                }
                Err(RecvTimeoutError::Timeout) => {}
                Err(RecvTimeoutError::Disconnected) => return Ok(()),
            }
            if last_tick.elapsed() >= Duration::from_secs(1) {
                last_tick = Instant::now();
                self.link.tick();
            }
            if last_timers.elapsed() >= Duration::from_millis(200) {
                last_timers = Instant::now();
                self.retransmit();
            }
            self.pump_tcp();
            self.flush_link();
            self.pace()?;
        }
    }

    /// Handles one event; false when the call is over.
    fn event(&mut self, ev: Ev) -> io::Result<bool> {
        match ev {
            Ev::Modem(bytes) => {
                for (proto, info) in self.deframer.push(&bytes) {
                    match self.link.input(proto, &info) {
                        Some(ppp::Event::Ip(d)) => self.ip_in(&d),
                        Some(ppp::Event::Down) => {
                            self.flush_link();
                            self.drain_wire()?;
                            return Ok(false);
                        }
                        None => {}
                    }
                }
            }
            Ev::ModemClosed => return Ok(false),
            Ev::Connected(id, r) => self.connected(id, r),
            Ev::Data(id, d) => {
                if let Some(c) = self.conns.get_mut(&id) {
                    c.sendbuf.extend(d);
                }
            }
            Ev::Eof(id) => {
                if let Some(c) = self.conns.get_mut(&id) {
                    c.remote_eof = true;
                }
            }
        }
        Ok(true)
    }

    fn flush_link(&mut self) {
        if !self.link.out.is_empty() {
            let out = std::mem::take(&mut self.link.out);
            self.wire.extend(out);
        }
    }

    /// Writes to the modem at line speed.
    fn pace(&mut self) -> io::Result<()> {
        let now = Instant::now();
        let dt = now.duration_since(self.last_pace).as_secs_f64();
        self.last_pace = now;
        if self.wire.is_empty() {
            self.allowance = 0.0;
            return Ok(());
        }
        // The settings are read live, so a change in Settings > Network applies to a call already connected.
        let bps = config().lock().unwrap().bps;
        let n = if bps == 0 {
            self.wire.len()
        } else {
            // 10 bits a byte on an async serial line (start, 8 data, stop), as a modem's rating counts them.
            self.allowance = (self.allowance + dt * bps as f64 / 10.0).min(2048.0);
            let n = (self.allowance as usize).min(self.wire.len());
            self.allowance -= n as f64;
            n
        };
        if n > 0 {
            let chunk: Vec<u8> = self.wire.drain(..n).collect();
            self.modem.write_all(&chunk)?;
        }
        Ok(())
    }

    fn drain_wire(&mut self) -> io::Result<()> {
        let all: Vec<u8> = self.wire.drain(..).collect();
        self.modem.write_all(&all)
    }

    // ---- IP in ----------------------------------------------------------------------------------------------

    fn ip_in(&mut self, d: &[u8]) {
        if d.len() < 20 || d[0] >> 4 != 4 {
            return;
        }
        let ihl = ((d[0] & 15) as usize) * 4;
        let total = (u16::from_be_bytes([d[2], d[3]]) as usize).min(d.len());
        if ihl < 20 || total < ihl {
            return;
        }
        if u16::from_be_bytes([d[6], d[7]]) & 0x3FFF != 0 {
            return; // fragments: the guest's MTU is ours, so none are expected
        }
        let src: [u8; 4] = d[12..16].try_into().unwrap();
        let dst: [u8; 4] = d[16..20].try_into().unwrap();
        if src != GUEST_IP {
            return;
        }
        let body = &d[ihl..total];
        match d[9] {
            1 => self.icmp_in(dst, body),
            6 => self.tcp_in(dst, body),
            17 => self.udp_in(dst, body),
            _ => {}
        }
    }

    fn icmp_in(&mut self, dst: [u8; 4], b: &[u8]) {
        if b.len() < 8 || b[0] != 8 {
            return;
        }
        let mut reply = b.to_vec();
        reply[0] = 0;
        reply[2] = 0;
        reply[3] = 0;
        let ck = checksum(&reply, 0);
        reply[2..4].copy_from_slice(&ck.to_be_bytes());
        self.ip_out(dst, 1, &reply);
    }

    fn udp_in(&mut self, dst: [u8; 4], b: &[u8]) {
        if b.len() < 8 {
            return;
        }
        let sport = u16::from_be_bytes([b[0], b[1]]);
        let dport = u16::from_be_bytes([b[2], b[3]]);
        if dport != 53 {
            return;
        }
        let Some(answer) = self.dns(&b[8..]) else { return };
        let mut u = Vec::with_capacity(8 + answer.len());
        u.extend_from_slice(&53u16.to_be_bytes());
        u.extend_from_slice(&sport.to_be_bytes());
        u.extend_from_slice(&((8 + answer.len()) as u16).to_be_bytes());
        u.extend_from_slice(&[0, 0]);
        u.extend_from_slice(&answer);
        let ck = checksum(&u, pseudo(dst, GUEST_IP, 17, u.len()));
        u[6..8].copy_from_slice(&(if ck == 0 { 0xFFFF } else { ck }).to_be_bytes());
        self.ip_out(dst, 17, &u);
    }

    /// A reply to one DNS query: an A record for every name, nothing for other types.
    fn dns(&mut self, q: &[u8]) -> Option<Vec<u8>> {
        if q.len() < 12 || q[2] & 0x80 != 0 || u16::from_be_bytes([q[4], q[5]]) != 1 {
            return None;
        }
        let mut i = 12;
        let mut labels = Vec::new();
        loop {
            let l = *q.get(i)? as usize;
            i += 1;
            if l == 0 {
                break;
            }
            if l > 63 {
                return None;
            }
            labels.push(String::from_utf8_lossy(q.get(i..i + l)?).to_string());
            i += l;
        }
        let qtype = u16::from_be_bytes([*q.get(i)?, *q.get(i + 1)?]);
        let question = &q[12..i + 4];
        let name = labels.join(".");
        let mut r = Vec::new();
        r.extend_from_slice(&q[0..2]);
        let a = qtype == 1 && !name.is_empty() && !name.ends_with("in-addr.arpa");
        r.extend_from_slice(&[0x81 | (q[2] & 0x01), if !a && name.ends_with("in-addr.arpa") { 0x83 } else { 0x80 }]);
        r.extend_from_slice(&[0, 1, 0, a as u8, 0, 0, 0, 0]);
        r.extend_from_slice(question);
        if a {
            let ip = self.names.ip_for(&name);
            r.extend_from_slice(&[0xC0, 0x0C, 0, 1, 0, 1, 0, 0, 0, 60, 0, 4]);
            r.extend_from_slice(&ip);
        }
        Some(r)
    }

    // ---- TCP --------------------------------------------------------------------------------------------------

    fn tcp_in(&mut self, dst: [u8; 4], t: &[u8]) {
        if t.len() < 20 {
            return;
        }
        let gport = u16::from_be_bytes([t[0], t[1]]);
        let rport = u16::from_be_bytes([t[2], t[3]]);
        let seq = u32::from_be_bytes([t[4], t[5], t[6], t[7]]);
        let ack = u32::from_be_bytes([t[8], t[9], t[10], t[11]]);
        let off = ((t[12] >> 4) as usize) * 4;
        let flags = t[13];
        let wnd = u16::from_be_bytes([t[14], t[15]]) as u32;
        if off < 20 || off > t.len() {
            return;
        }
        let payload = &t[off..];
        let (syn, ackf, fin, rst) = (flags & 2 != 0, flags & 16 != 0, flags & 1 != 0, flags & 4 != 0);
        let key = (dst, rport, gport);

        let Some(&id) = self.by_key.get(&key) else {
            if syn && !ackf && !rst {
                self.open(dst, rport, gport, seq, mss_option(&t[20..off]));
            } else if !rst {
                // Not ours: reset it, so the guest gives up at once.
                let (s, a) = if ackf { (ack, 0) } else { (0, seq.wrapping_add(payload.len() as u32 + syn as u32 + fin as u32)) };
                self.tcp_out_raw(dst, rport, gport, s, a, if ackf { 4 } else { 4 | 16 }, 0, &[], &[]);
            }
            return;
        };

        if rst {
            if let Some(c) = self.conns.remove(&id) {
                c.close_remote();
            }
            self.by_key.remove(&key);
            return;
        }
        let mut send_ack = false;
        {
            let c = self.conns.get_mut(&id).unwrap();
            if syn {
                // The guest resent its SYN: our SYN-ACK went missing (resent below), or it is still connecting.
                if c.state == State::SynAckSent {
                    c.snd_nxt = c.iss;
                }
                return;
            }
            c.peer_wnd = wnd;
            if ackf {
                if c.state == State::SynAckSent && ack == c.iss.wrapping_add(1) {
                    c.state = State::Open;
                    c.snd_una = ack;
                    c.last_progress = Instant::now();
                    c.rto = RTO_MIN;
                } else if c.state == State::Open && seq_gt(ack, c.snd_una) && !seq_gt(ack, c.snd_nxt) {
                    let mut n = ack.wrapping_sub(c.snd_una) as usize;
                    if c.fin_sent && ack == c.snd_nxt {
                        c.fin_acked = true;
                        n -= 1;
                    }
                    let n = n.min(c.sendbuf.len());
                    c.sendbuf.drain(..n);
                    c.buffered.store(c.sendbuf.len(), Ordering::Relaxed);
                    c.snd_una = ack;
                    c.last_progress = Instant::now();
                    c.rto = RTO_MIN;
                }
            }
            if c.state != State::Open {
                return;
            }
            if !payload.is_empty() || fin {
                if seq == c.rcv_nxt && !c.guest_fin {
                    if !payload.is_empty() {
                        c.rcv_nxt = c.rcv_nxt.wrapping_add(payload.len() as u32);
                        deliver(c, payload);
                    }
                    if fin {
                        c.rcv_nxt = c.rcv_nxt.wrapping_add(1);
                        c.guest_fin = true;
                        c.writer = None; // the writer thread shuts the remote's write side
                    }
                }
                send_ack = true; // in order or not: tell the guest where we are
            }
        }
        if send_ack {
            self.ack_now(id);
        }
        self.reap(id);
    }

    fn open(&mut self, rip: [u8; 4], rport: u16, gport: u16, seq: u32, mss: Option<u16>) {
        let id = self.next_conn;
        self.next_conn += 1;
        self.iss_seed = self.iss_seed.wrapping_mul(1_103_515_245).wrapping_add(12_345);
        let iss = self.iss_seed;
        let name = self.names.by_ip.get(&rip).cloned();
        let host = name.clone().unwrap_or_else(|| format!("{}.{}.{}.{}", rip[0], rip[1], rip[2], rip[3]));
        let cfg = config().lock().unwrap().clone();
        // TheOldNet's docs: send web.archive.org (its binary downloads) direct, not through the proxy.
        let direct = matches!(cfg.route, Route::OldNet(_)) && host.eq_ignore_ascii_case("web.archive.org");
        let proxy = if rport == 80 && !direct { http_proxy(&cfg) } else { None };
        let (target, http) = match proxy {
            Some((ph, pp, auth)) => ((ph, pp), Some(HttpHead { buf: Vec::new(), host: host.clone(), auth })),
            None => ((host.clone(), rport), None),
        };
        let buffered = Arc::new(AtomicUsize::new(0));
        self.conns.insert(id, Conn {
            rip, rport, gport, state: State::Connecting, rcv_nxt: seq.wrapping_add(1), iss, snd_una: iss, snd_nxt: iss,
            peer_wnd: 4096, mss: (mss.unwrap_or(536) as usize).clamp(256, MSS), sendbuf: VecDeque::new(), remote_eof: false,
            fin_sent: false, fin_acked: false, guest_fin: false, writer: None, early: Vec::new(), http, sock: None,
            buffered: Arc::clone(&buffered), last_progress: Instant::now(), rto: RTO_MIN,
        });
        self.by_key.insert((rip, rport, gport), id);
        let tx = self.tx.clone();
        thread::spawn(move || {
            let addrs: Vec<SocketAddr> = (target.0.as_str(), target.1).to_socket_addrs().map(|a| a.collect()).unwrap_or_default();
            let r = addrs
                .iter()
                .find_map(|a| TcpStream::connect_timeout(a, Duration::from_secs(20)).ok())
                .ok_or_else(|| io::Error::new(io::ErrorKind::ConnectionRefused, format!("cannot reach {}:{}", target.0, target.1)));
            let _ = tx.send(Ev::Connected(id, r));
        });
    }

    fn connected(&mut self, id: u32, r: io::Result<TcpStream>) {
        let Some(c) = self.conns.get_mut(&id) else {
            if let Ok(s) = r {
                let _ = s.shutdown(Shutdown::Both);
            }
            return;
        };
        let sock = match r {
            Ok(s) => s,
            Err(e) => {
                eprintln!("isp: {e}");
                let (rip, rport, gport, rcv) = (c.rip, c.rport, c.gport, c.rcv_nxt);
                self.conns.remove(&id);
                self.by_key.remove(&(rip, rport, gport));
                self.tcp_out_raw(rip, rport, gport, 0, rcv, 4 | 16, 0, &[], &[]);
                return;
            }
        };
        let _ = sock.set_nodelay(true);
        // Writer: guest data to the remote end; the channel closing ends the remote's write side.
        let (wtx, wrx) = mpsc::channel::<Vec<u8>>();
        if let Ok(mut w) = sock.try_clone() {
            thread::spawn(move || {
                for d in wrx {
                    if w.write_all(&d).is_err() {
                        return;
                    }
                }
                let _ = w.shutdown(Shutdown::Write);
            });
        }
        // Reader: the remote end's data to the session, waiting while the guest is behind.
        if let Ok(mut rd) = sock.try_clone() {
            let tx = self.tx.clone();
            let buffered = Arc::clone(&c.buffered);
            thread::spawn(move || {
                let mut buf = [0u8; 8192];
                loop {
                    while buffered.load(Ordering::Relaxed) > MAX_BUFFERED {
                        thread::sleep(Duration::from_millis(20));
                    }
                    match rd.read(&mut buf) {
                        Ok(0) | Err(_) => break,
                        Ok(n) => {
                            buffered.fetch_add(n, Ordering::Relaxed);
                            if tx.send(Ev::Data(id, buf[..n].to_vec())).is_err() {
                                return;
                            }
                        }
                    }
                }
                let _ = tx.send(Ev::Eof(id));
            });
        }
        c.sock = Some(sock);
        c.writer = Some(wtx);
        c.state = State::SynAckSent;
        c.snd_nxt = c.iss; // pump_tcp sends the SYN-ACK
        c.last_progress = Instant::now();
        let early = std::mem::take(&mut c.early);
        if !early.is_empty() {
            deliver(c, &early);
        }
    }

    /// Sends what each connection may: a SYN-ACK, new data within the guest's window, a FIN.
    fn pump_tcp(&mut self) {
        let ids: Vec<u32> = self.conns.keys().copied().collect();
        for id in ids {
            loop {
                if self.wire.len() >= WIRE_LOW {
                    return;
                }
                let Some(c) = self.conns.get_mut(&id) else { break };
                if c.state == State::SynAckSent {
                    if c.snd_nxt == c.iss {
                        c.snd_nxt = c.iss.wrapping_add(1);
                        let (rip, rport, gport, iss, rcv) = (c.rip, c.rport, c.gport, c.iss, c.rcv_nxt);
                        let opts = [2u8, 4, (MSS >> 8) as u8, MSS as u8];
                        self.tcp_out_raw(rip, rport, gport, iss, rcv, 2 | 16, OUR_WINDOW, &opts, &[]);
                    }
                    break;
                }
                if c.state != State::Open {
                    break;
                }
                let fin_out = (c.fin_sent && !c.fin_acked) as usize;
                let in_flight = c.snd_nxt.wrapping_sub(c.snd_una) as usize - fin_out;
                let unsent = c.sendbuf.len().saturating_sub(in_flight);
                let window_left = (c.peer_wnd as usize).saturating_sub(in_flight);
                if unsent > 0 && window_left > 0 && !c.fin_sent {
                    let n = unsent.min(c.mss).min(window_left);
                    let data: Vec<u8> = c.sendbuf.range(in_flight..in_flight + n).copied().collect();
                    let seq = c.snd_nxt;
                    c.snd_nxt = c.snd_nxt.wrapping_add(n as u32);
                    let last = unsent == n;
                    let (rip, rport, gport, rcv) = (c.rip, c.rport, c.gport, c.rcv_nxt);
                    self.tcp_out_raw(rip, rport, gport, seq, rcv, 16 | if last { 8 } else { 0 }, OUR_WINDOW, &[], &data);
                    continue;
                }
                if unsent == 0 && c.remote_eof && !c.fin_sent {
                    c.fin_sent = true;
                    let seq = c.snd_nxt;
                    c.snd_nxt = c.snd_nxt.wrapping_add(1);
                    let (rip, rport, gport, rcv) = (c.rip, c.rport, c.gport, c.rcv_nxt);
                    self.tcp_out_raw(rip, rport, gport, seq, rcv, 1 | 16, OUR_WINDOW, &[], &[]);
                }
                break;
            }
            self.reap(id);
        }
    }

    /// Go-back-N: anything unacknowledged for too long is sent again from snd_una.
    fn retransmit(&mut self) {
        for c in self.conns.values_mut() {
            let waiting = match c.state {
                State::SynAckSent => c.snd_nxt != c.iss,
                State::Open => c.snd_nxt != c.snd_una,
                State::Connecting => false,
            };
            if waiting && c.last_progress.elapsed() >= c.rto {
                c.rto = (c.rto * 2).min(RTO_MAX);
                c.last_progress = Instant::now();
                if c.state == State::SynAckSent {
                    c.snd_nxt = c.iss;
                } else {
                    c.snd_nxt = c.snd_una;
                    if !c.fin_acked {
                        c.fin_sent = false;
                    }
                }
            }
        }
    }

    fn ack_now(&mut self, id: u32) {
        let Some(c) = self.conns.get(&id) else { return };
        let (rip, rport, gport, seq, rcv) = (c.rip, c.rport, c.gport, c.snd_nxt, c.rcv_nxt);
        self.tcp_out_raw(rip, rport, gport, seq, rcv, 16, OUR_WINDOW, &[], &[]);
    }

    /// Forgets a connection once both sides have finished.
    fn reap(&mut self, id: u32) {
        let done = self.conns.get(&id).is_some_and(|c| c.guest_fin && c.fin_acked);
        if done {
            let c = self.conns.remove(&id).unwrap();
            c.close_remote();
            self.by_key.remove(&(c.rip, c.rport, c.gport));
        }
    }

    #[allow(clippy::too_many_arguments)]
    fn tcp_out_raw(&mut self, rip: [u8; 4], rport: u16, gport: u16, seq: u32, ack: u32, flags: u8, wnd: u16, opts: &[u8], data: &[u8]) {
        let hl = 20 + opts.len();
        let mut t = Vec::with_capacity(hl + data.len());
        t.extend_from_slice(&rport.to_be_bytes());
        t.extend_from_slice(&gport.to_be_bytes());
        t.extend_from_slice(&seq.to_be_bytes());
        t.extend_from_slice(&ack.to_be_bytes());
        t.push(((hl / 4) as u8) << 4);
        t.push(flags);
        t.extend_from_slice(&wnd.to_be_bytes());
        t.extend_from_slice(&[0, 0, 0, 0]);
        t.extend_from_slice(opts);
        t.extend_from_slice(data);
        let ck = checksum(&t, pseudo(rip, GUEST_IP, 6, t.len()));
        t[16..18].copy_from_slice(&ck.to_be_bytes());
        self.ip_out(rip, 6, &t);
    }

    fn ip_out(&mut self, src: [u8; 4], proto: u8, body: &[u8]) {
        let total = 20 + body.len();
        let mut d = Vec::with_capacity(total);
        d.extend_from_slice(&[0x45, 0]);
        d.extend_from_slice(&(total as u16).to_be_bytes());
        d.extend_from_slice(&self.ip_id.to_be_bytes());
        self.ip_id = self.ip_id.wrapping_add(1);
        d.extend_from_slice(&[0x40, 0, 64, proto, 0, 0]);
        d.extend_from_slice(&src);
        d.extend_from_slice(&GUEST_IP);
        let ck = checksum(&d, 0);
        d[10..12].copy_from_slice(&ck.to_be_bytes());
        d.extend_from_slice(body);
        self.link.send_ip(&d);
        self.flush_link();
    }
}

/// Guest data for the remote end: as it is, or (for a proxy) once the HTTP request head is complete, rewritten.
fn deliver(c: &mut Conn, data: &[u8]) {
    let Some(w) = &c.writer else {
        c.early.extend_from_slice(data);
        return;
    };
    if let Some(h) = &mut c.http {
        h.buf.extend_from_slice(data);
        let Some(end) = find(&h.buf, b"\r\n\r\n").map(|i| i + 4).or_else(|| find(&h.buf, b"\n\n").map(|i| i + 2)) else {
            if h.buf.len() > 64 * 1024 {
                let all = std::mem::take(&mut h.buf);
                c.http = None;
                let _ = w.send(all); // not HTTP after all: pass it through
            }
            return;
        };
        let head = proxy_request(&h.buf[..end], &h.host, h.auth.as_deref());
        let rest = h.buf[end..].to_vec();
        c.http = None;
        let _ = w.send(head);
        if !rest.is_empty() {
            let _ = w.send(rest);
        }
        return;
    }
    let _ = w.send(data.to_vec());
}

/// An origin-form request (`GET /x HTTP/1.0`) as a proxy request (`GET http://host/x HTTP/1.0`), one per connection.
fn proxy_request(head: &[u8], fallback_host: &str, auth: Option<&str>) -> Vec<u8> {
    let text = String::from_utf8_lossy(head);
    let mut lines = text.split('\n').map(|l| l.trim_end_matches('\r'));
    let first = lines.next().unwrap_or("");
    let mut headers: Vec<&str> = lines.filter(|l| !l.is_empty()).collect();
    let host = headers
        .iter()
        .find_map(|h| h.split_once(':').filter(|(k, _)| k.trim().eq_ignore_ascii_case("host")).map(|(_, v)| v.trim().to_string()))
        .unwrap_or_else(|| fallback_host.to_string());
    let mut parts = first.splitn(3, ' ');
    let (method, target, version) = (parts.next().unwrap_or("GET"), parts.next().unwrap_or("/"), parts.next().unwrap_or("HTTP/1.0"));
    let target = if target.starts_with('/') { format!("http://{host}{target}") } else { target.to_string() };
    headers.retain(|h| {
        let k = h.split(':').next().unwrap_or("").trim().to_ascii_lowercase();
        !matches!(k.as_str(), "connection" | "keep-alive" | "proxy-connection" | "proxy-authorization")
    });
    let mut out = format!("{method} {target} {version}\r\n");
    if !headers.iter().any(|h| h.to_ascii_lowercase().starts_with("host:")) {
        out.push_str(&format!("Host: {host}\r\n"));
    }
    for h in headers {
        out.push_str(h);
        out.push_str("\r\n");
    }
    if let Some(a) = auth {
        out.push_str(&format!("Proxy-Authorization: Basic {a}\r\n"));
    }
    out.push_str("Connection: close\r\n\r\n");
    out.into_bytes()
}

fn find(hay: &[u8], needle: &[u8]) -> Option<usize> {
    hay.windows(needle.len()).position(|w| w == needle)
}

fn mss_option(opts: &[u8]) -> Option<u16> {
    let mut i = 0;
    while i < opts.len() {
        match opts[i] {
            0 => break,
            1 => i += 1,
            k => {
                let l = *opts.get(i + 1)? as usize;
                if l < 2 {
                    break;
                }
                if k == 2 && l == 4 {
                    return Some(u16::from_be_bytes([*opts.get(i + 2)?, *opts.get(i + 3)?]));
                }
                i += l;
            }
        }
    }
    None
}

fn pseudo(src: [u8; 4], dst: [u8; 4], proto: u8, len: usize) -> u32 {
    let mut s = 0u32;
    for p in [src, dst] {
        s += u16::from_be_bytes([p[0], p[1]]) as u32 + u16::from_be_bytes([p[2], p[3]]) as u32;
    }
    s + proto as u32 + len as u32
}

fn checksum(data: &[u8], initial: u32) -> u16 {
    let mut s = initial;
    let mut chunks = data.chunks_exact(2);
    for c in &mut chunks {
        s += u16::from_be_bytes([c[0], c[1]]) as u32;
    }
    if let [b] = chunks.remainder() {
        s += (*b as u32) << 8;
    }
    while s >> 16 != 0 {
        s = (s & 0xFFFF) + (s >> 16);
    }
    !(s as u16)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn rewrites_for_proxy() {
        let r = proxy_request(b"GET /index.html HTTP/1.0\r\nHost: www.geocities.com\r\nConnection: Keep-Alive\r\nUser-Agent: Mozilla/2.0\r\n\r\n", "x", None);
        let s = String::from_utf8(r).unwrap();
        assert!(s.starts_with("GET http://www.geocities.com/index.html HTTP/1.0\r\n"));
        assert!(s.contains("User-Agent: Mozilla/2.0\r\n"));
        assert!(!s.contains("Keep-Alive"));
        assert!(s.ends_with("Connection: close\r\n\r\n"));
    }

    #[test]
    fn http09_style_gets_host() {
        let r = String::from_utf8(proxy_request(b"GET / HTTP/1.0\r\n\r\n", "www.yahoo.com", Some("abc"))).unwrap();
        assert!(r.starts_with("GET http://www.yahoo.com/ HTTP/1.0\r\nHost: www.yahoo.com\r\n"));
        assert!(r.ends_with("Proxy-Authorization: Basic abc\r\nConnection: close\r\n\r\n"));
    }

    #[test]
    fn login_from_settings() {
        assert_eq!(base64(b"theoldnet:esa8VaiG"), OLDNET_AUTH);
        assert_eq!(base64(b"a"), "YQ==");
        assert_eq!(base64(b"ab"), "YWI=");
        assert_eq!(url_decode("a+b%3Ac%zz%4"), "a b:c%zz%4");
    }

    #[test]
    fn settings_reach_the_proxy() {
        configure("route=oldnet&year=1999&bps=0&user=new+user&pass=p%40ss");
        let (host, port, auth) = http_proxy(&config().lock().unwrap()).unwrap();
        assert_eq!((host.as_str(), port, auth.as_deref()), ("theoldnet.com", 1999, Some(base64(b"new user:p@ss").as_str())));
        configure("user=&pass=");
        assert_eq!(http_proxy(&config().lock().unwrap()).unwrap().2, None);
    }

    #[test]
    fn checksum_known() {
        // RFC 1071 example words.
        assert_eq!(checksum(&[0x00, 0x01, 0xf2, 0x03, 0xf4, 0xf5, 0xf6, 0xf7], 0), !0xddf2u16);
    }
}
