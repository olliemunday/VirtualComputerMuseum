// PPP, the server side, for the ISP line (isp.rs): RFC 1662 HDLC-like framing over the modem's byte stream,
// LCP (RFC 1661) and IPCP (RFC 1332, with Microsoft's DNS options of RFC 1877). No authentication: any user name
// and password dial in, as at a friendly 1990s ISP. Everything else the dialler asks for (compression, NetBEUI,
// IPX, callback) is rejected, which every client of the time copes with.
//
// The link hands out fixed addresses: the guest gets GUEST_IP, the far end of the link is PEER_IP, and DNS_IP is
// the name server isp.rs answers itself.

pub const GUEST_IP: [u8; 4] = [10, 0, 2, 15];
pub const PEER_IP: [u8; 4] = [10, 0, 2, 2];
pub const DNS_IP: [u8; 4] = [10, 0, 2, 3];
pub const MRU: u16 = 1500;

const PROTO_IP: u16 = 0x0021;
const PROTO_LCP: u16 = 0xC021;
const PROTO_IPCP: u16 = 0x8021;

const CONF_REQ: u8 = 1;
const CONF_ACK: u8 = 2;
const CONF_NAK: u8 = 3;
const CONF_REJ: u8 = 4;
const TERM_REQ: u8 = 5;
const TERM_ACK: u8 = 6;
const CODE_REJ: u8 = 7;
const PROTO_REJ: u8 = 8;
const ECHO_REQ: u8 = 9;
const ECHO_REP: u8 = 10;
const DISCARD_REQ: u8 = 11;

// ---- framing ------------------------------------------------------------------------------------------------

fn fcs16(data: &[u8]) -> u16 {
    let mut fcs: u16 = 0xFFFF;
    for &b in data {
        fcs ^= b as u16;
        for _ in 0..8 {
            fcs = if fcs & 1 != 0 { (fcs >> 1) ^ 0x8408 } else { fcs >> 1 };
        }
    }
    fcs
}

/// Splits the incoming byte stream into frames, checking each one's FCS.
#[derive(Default)]
pub struct Deframer {
    buf: Vec<u8>,
    escape: bool,
    pub bad_frames: u32,
}

impl Deframer {
    /// The good frames completed by `bytes`, each as (protocol, information).
    pub fn push(&mut self, bytes: &[u8]) -> Vec<(u16, Vec<u8>)> {
        let mut out = Vec::new();
        for &b in bytes {
            match b {
                0x7E => {
                    if self.buf.len() >= 4 {
                        if let Some(f) = self.finish() {
                            out.push(f);
                        }
                    }
                    self.buf.clear();
                    self.escape = false;
                }
                0x7D => self.escape = true,
                _ => {
                    let b = if self.escape { b ^ 0x20 } else { b };
                    self.escape = false;
                    if self.buf.len() < 4 * MRU as usize {
                        self.buf.push(b);
                    }
                }
            }
        }
        out
    }

    fn finish(&mut self) -> Option<(u16, Vec<u8>)> {
        let f = &self.buf;
        if fcs16(f) != 0xF0B8 {
            self.bad_frames += 1;
            return None;
        }
        let mut body = &f[..f.len() - 2];
        // Address and control (FF 03), unless the peer compresses them (it may, even though we reject ACFC).
        if body.len() >= 2 && body[0] == 0xFF && body[1] == 0x03 {
            body = &body[2..];
        }
        // A protocol field may be one byte (PFC) when its low bit is set.
        let (proto, info) = if !body.is_empty() && body[0] & 1 == 1 {
            (body[0] as u16, &body[1..])
        } else if body.len() >= 2 {
            (u16::from_be_bytes([body[0], body[1]]), &body[2..])
        } else {
            return None;
        };
        Some((proto, info.to_vec()))
    }
}

/// One frame for the wire: address, control, protocol, information and FCS, escaped per `accm` (LCP always uses
/// the full map).
pub fn frame(proto: u16, info: &[u8], accm: u32) -> Vec<u8> {
    let accm = if proto == PROTO_LCP { 0xFFFF_FFFF } else { accm };
    let mut body = Vec::with_capacity(info.len() + 6);
    body.extend_from_slice(&[0xFF, 0x03]);
    body.extend_from_slice(&proto.to_be_bytes());
    body.extend_from_slice(info);
    let fcs = !fcs16(&body);
    body.extend_from_slice(&fcs.to_le_bytes());
    let mut out = Vec::with_capacity(body.len() * 2 + 2);
    out.push(0x7E);
    for b in body {
        if b == 0x7E || b == 0x7D || (b < 0x20 && accm & (1 << b) != 0) {
            out.push(0x7D);
            out.push(b ^ 0x20);
        } else {
            out.push(b);
        }
    }
    out.push(0x7E);
    out
}

// ---- negotiation --------------------------------------------------------------------------------------------

fn options(data: &[u8]) -> Vec<(u8, Vec<u8>)> {
    let mut out = Vec::new();
    let mut i = 0;
    while i + 2 <= data.len() {
        let (t, l) = (data[i], data[i + 1] as usize);
        if l < 2 || i + l > data.len() {
            break;
        }
        out.push((t, data[i + 2..i + l].to_vec()));
        i += l;
    }
    out
}

fn packet(code: u8, id: u8, data: &[u8]) -> Vec<u8> {
    let mut p = vec![code, id];
    p.extend_from_slice(&((data.len() + 4) as u16).to_be_bytes());
    p.extend_from_slice(data);
    p
}

fn opt(t: u8, v: &[u8]) -> Vec<u8> {
    let mut o = vec![t, (v.len() + 2) as u8];
    o.extend_from_slice(v);
    o
}

/// What the link wants the caller (isp.rs) to do with a frame.
pub enum Event {
    /// An IP datagram from the guest.
    Ip(Vec<u8>),
    /// The guest hung up the PPP link (LCP Terminate).
    Down,
}

pub struct Link {
    /// Frames to send, already framed.
    pub out: Vec<u8>,
    /// The control characters the guest wants escaped in frames we send (LCP ACCM option).
    send_accm: u32,
    lcp_ours_acked: bool,
    lcp_theirs_acked: bool,
    ipcp_ours_acked: bool,
    ipcp_theirs_acked: bool,
    next_id: u8,
    magic: u32,
    started: bool,
}

impl Link {
    pub fn new(magic: u32) -> Self {
        Link { out: Vec::new(), send_accm: 0xFFFF_FFFF, lcp_ours_acked: false, lcp_theirs_acked: false, ipcp_ours_acked: false,
            ipcp_theirs_acked: false, next_id: 1, magic, started: false }
    }

    /// The network layer is up: IP can flow both ways.
    pub fn ip_up(&self) -> bool {
        self.ipcp_ours_acked && self.ipcp_theirs_acked
    }

    fn send(&mut self, proto: u16, info: &[u8]) {
        let f = frame(proto, info, self.send_accm);
        self.out.extend_from_slice(&f);
    }

    fn id(&mut self) -> u8 {
        self.next_id = self.next_id.wrapping_add(1);
        self.next_id
    }

    fn send_lcp_request(&mut self) {
        let mut o = opt(1, &MRU.to_be_bytes());
        o.extend(opt(2, &0u32.to_be_bytes())); // ask for no escaping of control characters
        o.extend(opt(5, &self.magic.to_be_bytes()));
        let id = self.id();
        self.send(PROTO_LCP, &packet(CONF_REQ, id, &o));
    }

    fn send_ipcp_request(&mut self) {
        let o = opt(3, &PEER_IP);
        let id = self.id();
        self.send(PROTO_IPCP, &packet(CONF_REQ, id, &o));
    }

    /// Re-sends our open requests until they are acknowledged (called about once a second).
    pub fn tick(&mut self) {
        if !self.started {
            return;
        }
        if !self.lcp_ours_acked {
            self.send_lcp_request();
        } else if self.lcp_theirs_acked && !self.ipcp_ours_acked {
            self.send_ipcp_request();
        }
    }

    /// Sends an IP datagram to the guest.
    pub fn send_ip(&mut self, datagram: &[u8]) {
        self.send(PROTO_IP, datagram);
    }

    /// Handles one frame from the guest.
    pub fn input(&mut self, proto: u16, info: &[u8]) -> Option<Event> {
        if !self.started {
            self.started = true;
            self.send_lcp_request();
        }
        match proto {
            PROTO_LCP => self.lcp(info),
            PROTO_IPCP if self.lcp_theirs_acked => {
                self.ipcp(info);
                None
            }
            PROTO_IP if self.ip_up() => Some(Event::Ip(info.to_vec())),
            PROTO_IP => None,
            _ => {
                // CCP, IPXCP, NBFCP, IPv6CP...: not spoken here.
                let mut data = proto.to_be_bytes().to_vec();
                data.extend_from_slice(&info[..info.len().min(MRU as usize - 8)]);
                let id = self.id();
                self.send(PROTO_LCP, &packet(PROTO_REJ, id, &data));
                None
            }
        }
    }

    fn lcp(&mut self, p: &[u8]) -> Option<Event> {
        if p.len() < 4 {
            return None;
        }
        let (code, id) = (p[0], p[1]);
        let len = (u16::from_be_bytes([p[2], p[3]]) as usize).clamp(4, p.len());
        let data = &p[4..len];
        match code {
            CONF_REQ => {
                let (mut rej, mut nak) = (Vec::new(), Vec::new());
                let mut accm = self.send_accm;
                for (t, v) in options(data) {
                    match t {
                        1 if v.len() == 2 => {
                            if u16::from_be_bytes([v[0], v[1]]) < 576 {
                                nak.extend(opt(1, &MRU.to_be_bytes()));
                            }
                        }
                        2 if v.len() == 4 => accm = u32::from_be_bytes([v[0], v[1], v[2], v[3]]),
                        5 if v.len() == 4 => {}
                        _ => rej.extend(opt(t, &v)), // auth, quality, ACFC/PFC, callback, multilink...
                    }
                }
                if !rej.is_empty() {
                    self.send(PROTO_LCP, &packet(CONF_REJ, id, &rej));
                } else if !nak.is_empty() {
                    self.send(PROTO_LCP, &packet(CONF_NAK, id, &nak));
                } else {
                    self.send(PROTO_LCP, &packet(CONF_ACK, id, data));
                    self.send_accm = accm;
                    self.lcp_theirs_acked = true;
                    if self.lcp_ours_acked {
                        self.send_ipcp_request();
                    }
                }
            }
            CONF_ACK => {
                self.lcp_ours_acked = true;
                if self.lcp_theirs_acked {
                    self.send_ipcp_request();
                }
            }
            CONF_NAK | CONF_REJ => {
                // Our three options are all optional: ask again with none. (A NAKed MRU is fine at the default.)
                let id = self.id();
                let o = opt(5, &self.magic.to_be_bytes());
                let o = if code == CONF_REJ && options(data).iter().any(|(t, _)| *t == 5) { Vec::new() } else { o };
                self.send(PROTO_LCP, &packet(CONF_REQ, id, &o));
            }
            TERM_REQ => {
                self.send(PROTO_LCP, &packet(TERM_ACK, id, &[]));
                return Some(Event::Down);
            }
            TERM_ACK => return Some(Event::Down),
            ECHO_REQ => {
                let mut d = self.magic.to_be_bytes().to_vec();
                d.extend_from_slice(data.get(4..).unwrap_or(&[]));
                self.send(PROTO_LCP, &packet(ECHO_REP, id, &d));
            }
            ECHO_REP | DISCARD_REQ | CODE_REJ | PROTO_REJ => {}
            _ => self.send(PROTO_LCP, &packet(CODE_REJ, id, &p[..len])),
        }
        None
    }

    fn ipcp(&mut self, p: &[u8]) {
        if p.len() < 4 {
            return;
        }
        let (code, id) = (p[0], p[1]);
        let len = (u16::from_be_bytes([p[2], p[3]]) as usize).clamp(4, p.len());
        let data = &p[4..len];
        match code {
            CONF_REQ => {
                let (mut rej, mut nak) = (Vec::new(), Vec::new());
                for (t, v) in options(data) {
                    match t {
                        3 if v.len() == 4 => {
                            if v != GUEST_IP {
                                nak.extend(opt(3, &GUEST_IP));
                            }
                        }
                        129 | 131 if v.len() == 4 => {
                            if v != DNS_IP {
                                nak.extend(opt(t, &DNS_IP));
                            }
                        }
                        _ => rej.extend(opt(t, &v)), // VJ compression, NBNS (130, 132), IP-Addresses (1)
                    }
                }
                if !rej.is_empty() {
                    self.send(PROTO_IPCP, &packet(CONF_REJ, id, &rej));
                } else if !nak.is_empty() {
                    self.send(PROTO_IPCP, &packet(CONF_NAK, id, &nak));
                } else {
                    self.send(PROTO_IPCP, &packet(CONF_ACK, id, data));
                    self.ipcp_theirs_acked = true;
                }
            }
            CONF_ACK => self.ipcp_ours_acked = true,
            CONF_NAK | CONF_REJ => {
                // Only our address: a guest that won't have it just gets the request again.
                self.send_ipcp_request();
            }
            TERM_REQ => self.send(PROTO_IPCP, &packet(TERM_ACK, id, &[])),
            _ => {}
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn frame_roundtrip() {
        let f = frame(PROTO_IP, &[0x45, 0x7E, 0x7D, 0x01, 0x11], 0xFFFF_FFFF);
        let mut d = Deframer::default();
        let got = d.push(&f);
        assert_eq!(got, vec![(PROTO_IP, vec![0x45, 0x7E, 0x7D, 0x01, 0x11])]);
    }

    #[test]
    fn negotiates_up() {
        let mut link = Link::new(0x1234_5678);
        let mut d = Deframer::default();
        // Guest: LCP request with ACCM 0 and a magic number.
        let mut o = opt(2, &0u32.to_be_bytes());
        o.extend(opt(5, &0xAABBCCDDu32.to_be_bytes()));
        link.input(PROTO_LCP, &packet(CONF_REQ, 1, &o));
        // Guest acks ours.
        let ours = d.push(&std::mem::take(&mut link.out));
        let our_req = ours.iter().find(|(p, i)| *p == PROTO_LCP && i[0] == CONF_REQ).unwrap().1.clone();
        let mut ack = our_req.clone();
        ack[0] = CONF_ACK;
        link.input(PROTO_LCP, &ack);
        // IPCP: guest asks for 0.0.0.0 and DNS 0.0.0.0, gets NAKed with ours, asks again, acked.
        let mut o = opt(3, &[0, 0, 0, 0]);
        o.extend(opt(129, &[0, 0, 0, 0]));
        link.input(PROTO_IPCP, &packet(CONF_REQ, 2, &o));
        let frames = d.push(&std::mem::take(&mut link.out));
        let nak = frames.iter().find(|(p, i)| *p == PROTO_IPCP && i[0] == CONF_NAK).unwrap();
        assert_eq!(&nak.1[4..], &[3, 6, 10, 0, 2, 15, 129, 6, 10, 0, 2, 3][..]);
        // Our IPCP request went out as soon as LCP was up both ways.
        let req = frames.iter().find(|(p, i)| *p == PROTO_IPCP && i[0] == CONF_REQ).unwrap().1.clone();
        let mut o = opt(3, &GUEST_IP);
        o.extend(opt(129, &DNS_IP));
        link.input(PROTO_IPCP, &packet(CONF_REQ, 3, &o));
        let frames = d.push(&std::mem::take(&mut link.out));
        assert!(frames.iter().any(|(p, i)| *p == PROTO_IPCP && i[0] == CONF_ACK));
        let mut ack = req.clone();
        ack[0] = CONF_ACK;
        link.input(PROTO_IPCP, &ack);
        assert!(link.ip_up());
    }
}
