//! PC scan codes (scan code set 1, extended keys 0x100 | code) to the Apple //e's keyboard: ASCII for the
//! latch at $C000, and Open/Closed Apple on the game port's buttons.

#[derive(Default)]
pub struct Keyboard {
    shift: u8,
    ctrl: u8,
    open_apple: u8,
    closed_apple: u8,
}

// Bit masks for the two sides of each modifier.
const LEFT: u8 = 1;
const RIGHT: u8 = 2;

impl Keyboard {
    /// Open Apple is button 0 (Alt-left or Command-left), Closed Apple button 1 (the right ones).
    pub fn buttons(&self) -> u8 {
        u8::from(self.open_apple != 0) | (u8::from(self.closed_apple != 0) << 1)
    }

    /// Tracks the modifiers; returns the ASCII code a key press makes (none for releases and modifiers).
    pub fn event(&mut self, code: u32, down: bool) -> Option<u8> {
        let set = |bits: &mut u8, mask: u8| {
            if down {
                *bits |= mask;
            } else {
                *bits &= !mask;
            }
        };
        match code {
            0x2a => set(&mut self.shift, LEFT),
            0x36 => set(&mut self.shift, RIGHT),
            0x1d => set(&mut self.ctrl, LEFT),
            0x11d => set(&mut self.ctrl, RIGHT),
            0x38 | 0x15b => set(
                &mut self.open_apple,
                if code == 0x38 { LEFT } else { RIGHT },
            ),
            0x138 | 0x15c => set(
                &mut self.closed_apple,
                if code == 0x138 { LEFT } else { RIGHT },
            ),
            _ => {
                if !down {
                    return None;
                }
                return ascii(code, self.shift != 0, self.ctrl != 0);
            }
        }
        None
    }
}

fn ascii(code: u32, shift: bool, ctrl: bool) -> Option<u8> {
    // (unshifted, shifted) US layout
    let pair = |a: u8, b: u8| if shift { b } else { a };
    let c = match code {
        0x01 => 0x1b, // Esc
        0x02 => pair(b'1', b'!'),
        0x03 => pair(b'2', b'@'),
        0x04 => pair(b'3', b'#'),
        0x05 => pair(b'4', b'$'),
        0x06 => pair(b'5', b'%'),
        0x07 => pair(b'6', b'^'),
        0x08 => pair(b'7', b'&'),
        0x09 => pair(b'8', b'*'),
        0x0a => pair(b'9', b'('),
        0x0b => pair(b'0', b')'),
        0x0c => pair(b'-', b'_'),
        0x0d => pair(b'=', b'+'),
        0x0e | 0x153 => 0x7f, // Backspace, Delete: the //e's DELETE
        0x0f => 0x09,         // Tab
        0x10 => b'Q',
        0x11 => b'W',
        0x12 => b'E',
        0x13 => b'R',
        0x14 => b'T',
        0x15 => b'Y',
        0x16 => b'U',
        0x17 => b'I',
        0x18 => b'O',
        0x19 => b'P',
        0x1a => pair(b'[', b'{'),
        0x1b => pair(b']', b'}'),
        0x1c | 0x11c => 0x0d, // Return, keypad Enter
        0x1e => b'A',
        0x1f => b'S',
        0x20 => b'D',
        0x21 => b'F',
        0x22 => b'G',
        0x23 => b'H',
        0x24 => b'J',
        0x25 => b'K',
        0x26 => b'L',
        0x27 => pair(b';', b':'),
        0x28 => pair(b'\'', b'"'),
        0x29 => pair(b'`', b'~'),
        0x2b => pair(b'\\', b'|'),
        0x2c => b'Z',
        0x2d => b'X',
        0x2e => b'C',
        0x2f => b'V',
        0x30 => b'B',
        0x31 => b'N',
        0x32 => b'M',
        0x33 => pair(b',', b'<'),
        0x34 => pair(b'.', b'>'),
        0x35 | 0x135 => pair(b'/', b'?'),
        0x37 => b'*',
        0x39 => b' ',
        0x73 => pair(b':', b'*'), // IntlRo: the Apple II keyboard's own ':' key (3d-web APPLE_II_KEY_NAMES)
        0x4a => b'-',
        0x4e => b'+',
        0x14b => 0x08, // Left
        0x14d => 0x15, // Right
        0x148 => 0x0b, // Up
        0x150 => 0x0a, // Down
        _ => return None,
    };
    // Letters are always capitals (caps lock down); Ctrl+letter is the control code.
    if ctrl && c.is_ascii_uppercase() {
        return Some(c & 0x1f);
    }
    Some(c)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn letters_digits_and_modifiers() {
        let mut k = Keyboard::default();
        assert_eq!(k.event(0x1e, true), Some(b'A'));
        assert_eq!(k.event(0x1e, false), None);
        assert_eq!(k.event(0x2a, true), None);
        assert_eq!(k.event(0x03, true), Some(b'@'));
        k.event(0x2a, false);
        assert_eq!(k.event(0x03, true), Some(b'2'));
        k.event(0x1d, true);
        assert_eq!(k.event(0x2e, true), Some(3)); // Ctrl+C
        k.event(0x38, true);
        assert_eq!(k.buttons(), 1);
        k.event(0x138, true);
        assert_eq!(k.buttons(), 3);
    }

    #[test]
    fn apple_ii_colon_key() {
        let mut k = Keyboard::default();
        assert_eq!(k.event(0x73, true), Some(b':'));
        k.event(0x2a, true);
        assert_eq!(k.event(0x73, true), Some(b'*'));
    }
}
