#!/bin/bash
# run-native.sh : start the iMac VM natively (SDL window) with the disks you name.
#
#   emulators/mac/vm/run-native.sh [options] [-- extra dingusppc arguments]
#
#   --hd FILE            attach a hard disk image (repeat for more; the first is the internal disk)
#   --new-hd FILE SIZE   create a blank disk image first (SIZE like 4g, 8g, 2000m), then attach it
#   --cd FILE            put a CD image in the drive (.iso/.toast/.cdr, raw 2048 or 2352 byte sectors)
#   --boot cd|hd         cd holds down C at startup, like on a real Mac (default: cd if --cd, else hd)
#   --session NAME       where NVRAM/PRAM are kept: emulators/mac/vm/native/NAME (default: "install")
#   --nvram FILE         seed a new session's NVRAM from FILE (default: firmware defaults)
#   --ram MB             256 (default), 512, 1024 ...   one or two banks are filled as needed
#   --cpu 750|7400|7410  default 7400 (G4)
#   --paced              boot as fast as the host allows instead of real time
#   --log                verbose emulator log on the terminal (-v INFO)
#   --dry-run            print the dingusppc command and exit
#
# While it runs: drop a CD image file on the window to insert it (eject the old one in the guest first).
# Disk images are written in place. Only one emulator may run at a time.
set -e
V="$(cd "$(dirname "$0")" && pwd)"; P="$(cd "$V/../../.." && pwd)"
BIN="$P/external-sources/dingusppc/build-native/bin/dingusppc.app/Contents/MacOS/dingusppc"
ROM="$P/3d-web/vms/imac-g4-osx-10.1/files/iMac-G3-233-Boot.rom"

die() { echo "run-native: $*" >&2; exit 1; }
abspath() { case "$1" in /*) echo "$1";; *) echo "$PWD/$1";; esac; }
usage() { sed -n '2,/^set -e/p' "$0" | sed '$d; s/^# \{0,1\}//'; exit "${1:-0}"; }
megabytes() { # 4g | 2000m | 4096 -> MB
    local n="${1%[gGmM]}"
    case "$n" in ''|*[!0-9]*) die "bad size '$1' (use e.g. 4g or 2000m)";; esac
    case "$1" in *[gG]) echo $((n * 1024));; *) echo "$n";; esac
}

HDS=(); CD=; BOOT=; SESSION=install; NVRAM=; RAM=256; CPU=7400; MODE=--realtime; LOG=; DRY=; EXTRA=(); NEWF=(); NEWMB=()
while [ $# -gt 0 ]; do
    case "$1" in
        --hd)      [ -n "$2" ] || usage 1; [ -f "$2" ] || die "no such disk image: $2"; HDS+=("$(abspath "$2")"); shift 2;;
        --new-hd)  [ -n "$3" ] || usage 1; [ -e "$2" ] && die "$2 already exists; use --hd to attach it"
                   MB=$(megabytes "$3"); F="$(abspath "$2")"; NEWF+=("$F"); NEWMB+=("$MB"); HDS+=("$F"); shift 3;;
        --cd)      [ -n "$2" ] || usage 1; [ -f "$2" ] || die "no such CD image: $2"; CD="$(abspath "$2")"; shift 2;;
        --boot)    BOOT="$2"; shift 2;;
        --session) SESSION="$2"; shift 2;;
        --nvram)   [ -f "$2" ] || die "no such NVRAM file: $2"; NVRAM="$(abspath "$2")"; shift 2;;
        --ram)     RAM="$2"; shift 2;;
        --cpu)     CPU="$2"; shift 2;;
        --paced)   MODE=--paced; shift;;
        --log)     LOG=1; shift;;
        --dry-run) DRY=1; shift;;
        -h|--help) usage;;
        --)        shift; EXTRA=("$@"); break;;
        *)         echo "unknown option: $1" >&2; usage 1;;
    esac
done

[ -x "$BIN" ] || die "native emulator not built: ninja -C external-sources/dingusppc/build-native dingusppc"
[ -f "$ROM" ] || die "boot ROM missing: $ROM"
[ ${#HDS[@]} -gt 0 ] || [ -n "$CD" ] || die "nothing to boot: give --hd, --new-hd or --cd (see --help)"
[ ${#HDS[@]} -le 2 ] || die "at most 2 hard disks (internal disk, plus one sharing the CD's IDE channel)"
[ -n "$BOOT" ] || { [ -n "$CD" ] && BOOT=cd || BOOT=hd; }
case "$BOOT" in cd) [ -n "$CD" ] || die "--boot cd needs --cd";; hd) ;; *) die "--boot takes cd or hd";; esac
case "$RAM" in
    8|16|32|64|128|256|512|1024) BANKS=(--rambank1_size "$RAM" --rambank2_size 0);;
    384)  BANKS=(--rambank1_size 256 --rambank2_size 128);;
    768)  BANKS=(--rambank1_size 512 --rambank2_size 256);;
    *)    die "--ram takes 64, 128, 256, 384, 512, 768 or 1024";;
esac

ARGS=(-r -m imacg3 -b "$ROM" --cpu "$CPU" "${BANKS[@]}" --gfxmem_size 8 $MODE)
# The first disk is the internal one (Ide0 master). A second one goes on the CD's channel as slave.
[ ${#HDS[@]} -ge 1 ] && ARGS+=(--hdd_img "${HDS[0]}")
[ -n "$CD" ] && ARGS+=(--cdr_img "$CD")
[ ${#HDS[@]} -ge 2 ] && ARGS+=(Ide1 --hdd_img "${HDS[1]}")
[ "$BOOT" = cd ] && ARGS+=(--startup-keys C)
[ -n "$LOG" ] && ARGS+=(-v INFO)
[ ${#EXTRA[@]} -gt 0 ] && ARGS+=("${EXTRA[@]}")

S="$V/native/$SESSION"
if [ -n "$DRY" ]; then
    printf 'cd %q &&' "$S"; printf ' %q' "$BIN" "${ARGS[@]}"; echo; exit 0
fi
pgrep -qx dingusppc && die "an emulator is already running (pid $(pgrep -x dingusppc | tr '\n' ' '))"
mkdir -p "$S"
for i in "${!NEWF[@]}"; do   # blank (sparse) images; partition them with the installer's Disk Utility
    mkdir -p "$(dirname "${NEWF[$i]}")"
    dd if=/dev/zero of="${NEWF[$i]}" bs=1m seek="${NEWMB[$i]}" count=0 2>/dev/null
    echo "created blank ${NEWMB[$i]} MB disk image: ${NEWF[$i]}"
done
[ -n "$NVRAM" ] && [ ! -f "$S/nvram.bin" ] && cp "$NVRAM" "$S/nvram.bin"
cd "$S"   # nvram.bin and pram.bin are read from and saved to the working directory
echo "session: $S   boot: $BOOT"
[ ${#HDS[@]} -gt 0 ] && printf '  hd: %s\n' "${HDS[@]}"
[ -n "$CD" ] && echo "  cd: $CD"
exec "$BIN" "${ARGS[@]}"
