//! 1975 CP/M (CCP + BDOS/BIOS compiled from external-sources/cpm_plm with the PL/M-80 cross
//! compiler) booting on the Intellec 8 CP/M configuration. Needs `sh cpm/build-cpm.sh` first.
use intellec8::*;
use std::path::PathBuf;

fn image() -> Option<Vec<u8>> {
    let p = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("cpm/build/cpm-1975.img");
    std::fs::read(p).ok()
}

fn text(m: &mut Machine) -> String {
    String::from_utf8_lossy(&m.take_output()).replace('\r', "")
}

fn run_cmd(m: &mut Machine, line: &str) -> String {
    for c in line.bytes() {
        m.send_key(c);
    }
    m.send_key(b'\r');
    m.run(20_000_000);
    text(m)
}

#[test]
fn boots_to_ccp_and_lists_directory() {
    let Some(img) = image() else {
        eprintln!("skipped: run `sh cpm/build-cpm.sh` first");
        return;
    };
    let mut m = Machine::new_cpm(&img);
    m.fd.trace = std::env::var("FDC_TRACE").is_ok();
    m.run(20_000_000);
    let banner = text(&mut m);
    eprintln!("boot output: {banner:?}  pc={:04x} halted={}", m.cpu.pc, m.cpu.halted);
    assert!(m.mem[0x2900] != 0, "CCP not loaded");
    let dir = run_cmd(&mut m, "DIRECT *.*");
    eprintln!("DIRECT: {dir:?}");
    assert!(dir.contains("HELLO"), "dir: {dir:?}");
    let ty = run_cmd(&mut m, "TYPE HELLO.TXT");
    eprintln!("TYPE: {ty:?}");
    assert!(ty.contains("HELLO FROM 1975"), "type: {ty:?}");
}

#[test]
fn runs_com_program_and_writes_disk() {
    let Some(img) = image() else {
        eprintln!("skipped: run `sh cpm/build-cpm.sh` first");
        return;
    };
    let mut m = Machine::new_cpm(&img);
    m.run(20_000_000);
    m.take_output();
    // ZTEST.COM: BDOS function 2 prints 'Z', then jumps to 0 (boot ROM reloads the CCP)
    let out = run_cmd(&mut m, "ZTEST");
    eprintln!("ZTEST: {out:?}");
    assert!(out.contains('Z') && out.ends_with("A>"), "ztest: {out:?}");
    // SAVE 1 page of memory from 100h (the ZTEST code just loaded there) to a new file
    let out = run_cmd(&mut m, "SAVE 1 COPY.COM");
    eprintln!("SAVE: {out:?}");
    assert!(m.fd.dirty[0], "SAVE wrote nothing to disk");
    let out = run_cmd(&mut m, "DIRECT *.*");
    eprintln!("DIRECT: {out:?}");
    assert!(out.contains("COPY     COM"), "dir: {out:?}");
    // the copy runs too
    let out = run_cmd(&mut m, "COPY");
    assert!(out.contains('Z'), "copy: {out:?}");
}

#[test]
fn kildall_tribute_runs() {
    let Some(img) = image() else {
        eprintln!("skipped: run `sh cpm/build-cpm.sh` first");
        return;
    };
    let mut m = Machine::new_cpm(&img);
    m.run(20_000_000);
    m.take_output();
    for c in b"KILDALL\r" {
        m.send_key(*c);
    }
    let mut all = String::new();
    for _ in 0..4 {
        m.run(30_000_000);
        all += &text(&mut m);
        m.send_key(b'\r'); // PRESS RETURN
    }
    m.run(30_000_000);
    all += &text(&mut m);
    eprintln!("{all}");
    for want in ["GARY ARLEN KILDALL", "USER MEMORY ENDS AT 2900H", "K FREE OF 243K", "HELLO    TXT", "KILDALL  COM", "RECORD 0 IS SECTOR 1", "THANK YOU, GARY"] {
        assert!(all.contains(want), "missing {want:?}");
    }
    assert!(all.trim_end().ends_with("A>"), "did not return to CCP");
}
