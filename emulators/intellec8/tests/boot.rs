use intellec8::*;

fn type_str(m: &mut Machine, s: &str) -> String {
    for c in s.bytes() {
        m.send_key(c);
    }
    m.run(4_000_000);
    String::from_utf8_lossy(&m.take_output()).replace('\r', "")
}

#[test]
fn boots_and_dumps_memory() {
    let mut m = Machine::new();
    m.run(4_000_000);
    let banner = String::from_utf8_lossy(&m.take_output()).to_string();
    assert!(banner.contains("8080 V4.0"), "banner: {banner:?}");
    let out = type_str(&mut m, "D3800,380F\r");
    let want: String = MONITOR_ROM[0x800..0x810].iter().map(|b| format!("{b:02X}")).collect::<Vec<_>>().join(" ");
    assert!(out.contains(&format!("3800 {want}")), "dump: {out:?}");
}

#[test]
fn deposit_and_run_program() {
    // S (substitute) memory is fiddly; load a program through the memory API and run it.
    let mut m = Machine::new();
    m.run(4_000_000);
    m.take_output();
    // MVI C,'Z' ; CALL CO(3809 -> console out) ; HLT
    let prog = [0x0e, b'Z', 0xcd, 0x09, 0x38, 0x76];
    m.mem[0x100..0x100 + prog.len()].copy_from_slice(&prog);
    m.cpu.pc = 0x100;
    m.cpu.halted = false;
    m.run(100_000);
    assert_eq!(m.take_output(), b"Z");
}
