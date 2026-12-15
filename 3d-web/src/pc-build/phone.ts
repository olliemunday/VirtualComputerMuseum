// The museum ISP's phone number, for custom PCs with a modem (desktop app only: the modem's calls go through the
// app's server, server/src/net.rs). The ISP itself is server/src/isp.rs on the loopback port ISP_PORT; Settings >
// Network picks where it sends web traffic.
//
// The modem (86Box char_modem) looks a dialled number up in its phonebook, written into the VM at power on. Windows
// dials the number in different shapes depending on its dialling location (with or without the 1 and the area
// code), so every shape is listed. The modem drops spaces, dashes and brackets before looking (our 86Box patch).

export const ISP_NUMBER = '1-800-555-0190';
const ISP_PORT = 20190;
const SHAPES = ['18005550190', '+18005550190', '8005550190', '5550190'];

/** The modem's phonebook file ("<number> <host:port>" per line). */
export function phonebookFile(): string {
  return SHAPES.map((n) => `${n} 127.0.0.1:${ISP_PORT}\n`).join('');
}
