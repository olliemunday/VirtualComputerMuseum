# hid/: touch + hardware buttons for iOS 4.2.1

Two fake IOHIDEventService user clients for SpringBoard's in-process IOHIDEventSystem.
- **Touchscreen:** digitizer hand + finger events.
- **Buttons:** Home, Lock, Volume +/- as consumer-page keyboard events.

Each client shares an IODataQueue with the guest (`io_connect_map_memory` type 0) and sends a
"data available" message to the notification port.

We do not emulate the Z2 controller or MultitouchSupport. Formats and the evidence for them: [CONTRACTS.md](CONTRACTS.md).

## Files

| File | What |
|---|---|
| `hid.h` | API: `hid::Hid` (injector), `makeTouchscreenClient` / `makeButtonsClient`, encoders, queue writer |
| `event.cpp` | serialized IOHIDEvent writer (header + digitizer / keyboard blocks) |
| `queue.cpp` | IODataQueue producer, a mirror of xnu `IODataQueue::enqueue` |
| `hid.cpp` | user clients (selectors 0-3, map type 0, notification), touch phase state, thread-safe fan-out |
| `register.cpp` | `hid::registerUserClients(h)`: main build only (needs `kern/iokit/registry.cpp`) |
| `tests/hid_test.cpp` | fake guest that reads the queue like IOKit.framework does; checks tap, swipe, Home, wrap, full queue |

## Build and test (standalone)

```sh
cmake -S emulators/ios-user/hid -B <build> -G Ninja && ninja -C <build> && <build>/hid_test
```

Last run: all checks passed.
- **Tap:** down/up at (320,480).
- **Swipe:** 12 events, phases 1, 2 x10, 6; x 100 to 540.
- **Home:** page 0x0C usage 0x40, down 1 then 0, plus Power / Vol+ / Vol-.
- **Streaming:** 301 frames with 16 wraps, in order.
- **Full queue:** 18 queued and 23 dropped; the reader stays intact.
- **Late port:** with the notification port set after open, nothing is queued until the port exists, then
  queueing works with a notification.
- The SpringBoard model includes the finger-set check (type 5) and its clear on up, so tap then swipe is
  checked as consecutive gestures.

The reader in the test is transliterated from the cache disassembly (`_IODataQueueDequeue`,
`_IOHIDEventCreateWithData`, the digitizer field getter tables, SpringBoard's phase logic and pixel mapping).
It shares no code with the writer.

## Hook-up steps (main ios-user build)

1. **CMake.** Add `hid/event.cpp hid/queue.cpp hid/hid.cpp hid/register.cpp` to the ios-user target.
   The include root is `emulators/ios-user`.
2. **Create and register** (`main.cpp`, next to `gfx::registerUserClients`):
   ```cpp
   hid::Config hc;
   hc.clock = [&] { return /* guest mach_absolute_time, same timebase gfx uses */; };
   hc.post  = [&](std::function<void()> fn) { /* recommended: queue fn to run on the emulator thread */ };
   auto hidDev = hid::Hid::create(hc);
   hid::registerUserClients(hidDev);
   ```
3. **Wire the window.** `host/display.h` stays unchanged; its callbacks already carry pixels 0-639 / 0-959:
   ```cpp
   host::DisplayCallbacks cb;
   cb.touch = [hidDev](host::TouchPhase p, int x, int y) {
       hidDev->touch(p == host::TouchPhase::Began ? hid::Phase::Began
                   : p == host::TouchPhase::Moved ? hid::Phase::Moved : hid::Phase::Ended, x, y);
   };
   cb.button = [hidDev](host::Button b, bool down) {
       static const hid::Button map[] = {hid::Button::Home, hid::Button::Power,
                                         hid::Button::VolumeUp, hid::Button::VolumeDown};
       hidDev->button(map[(int)b], down);
   };
   ```
   Keys in the window: `h` Home, `p` Lock, `=` / `-` volume; the mouse acts as the finger.
4. **Add two registry entries** (kern/iokit, in the same place AppleCLCD / IOCoreSurfaceRoot are added).
   The properties are in CONTRACTS.md section 2. In short:
   - `CMHIDTouchscreen`
     - classes `CMHIDTouchscreen`, `IOHIDEventService`, `IOService`
     - `HIDServiceSupport=true`
     - `IOCFPlugInTypes={"0516B563-B15B-11DA-96EB-0014519758EF"="IOHIDFamily.kext/PlugIns/IOHIDLib.plugin"}`
     - `PrimaryUsagePage=13`, `PrimaryUsage=12`
     - `DeviceUsagePairs=[{DeviceUsagePage=13, DeviceUsage=12}]`
     - `Transport="SPI"`, `Product="Multitouch"`, `Manufacturer="Apple"`
     - `VendorID`, `ProductID`, `LocationID` = 0
   - `CMHIDButtons`: the same, but `PrimaryUsagePage=12`, `PrimaryUsage=1`,
     `DeviceUsagePairs=[{DeviceUsagePage=12, DeviceUsage=1}]` and `Product="Buttons"`.
   - Both must match `{IOProviderClass=IOService, IOPropertyMatch={HIDServiceSupport=true}}` through
     `io_service_add_notification` (2849/2868, `IOServiceFirstMatch`), and the iterator must return them.
   - If the DeviceTree or stubs already publish real HID services with `HIDServiceSupport`, either remove the
     property from them or keep them; IOHIDEventSystem opens each one. Keep `AppleMultitouchSPI` out of the
     match so MultitouchSupport does not try a firmware download.
5. **Check the rootfs.** `/System/Library/Extensions/IOHIDFamily.kext/PlugIns/IOHIDLib.plugin/Info.plist`
   must be readable in the guest rootfs. It is in 8C148; the code is in the shared cache.

## Needed in kern/ (header and registry gaps, not edited here)

**Done on 2026-11-27** in the main build. `hid::registerUserClients` also publishes both registry entries (`register_service`). The notification port is kept per connection. `send_async` queues to the iokit sender thread and never takes a kernel lock, so injecting from the window or script thread with `Config::post` unset is safe. 2865 framing and set_properties are done, and conforms_to walks the class chain.

- **Notifications are not wired.**
  - `io_connect_set_notification_port` (2818/2867) calls `setNotificationPort(type)` but drops the port.
  - `UserClientHost::send_async` is unset.
  - Needed: the registry keeps `(type -> send right)` per connection, and `send_async(type, body, n)` sends
    to that port a simple message of `mach_msg_header_t` (`msgh_bits = MACH_MSGH_BITS(COPY_SEND, 0)`,
    `msgh_size = 24 + n`, `msgh_id = 0`) followed by `body`.
  - hid sends `n = 0`: a bare header, like `IODataQueue::sendDataAvailableNotification`.
  - The guest wakes in its CFMachPort source and drains the queue. Without this, events sit in the queue
    until something else wakes the run loop.
- **`send_async` threading.** `send_async` and `host->read/write` are called from the injecting thread
  (the AppKit main thread unless `Config::post` is set), while hid holds its own mutex. Registry calls
  into the clients take the same mutex, so a host callback that takes a kernel lock could deadlock (lock
  inversion). Set `post` to marshal onto the emulator thread (recommended). The queue writer is the
  only producer and uses release barriers before publishing `tail`.
- **Set properties must succeed.** `io_registry_entry_set_properties` (2828; IOHIDLib `setProperty` calls
  `IORegistryEntrySetCFProperty` on the service) on the touchscreen must return
  success: SpringBoard calls `IOHIDServiceSetProperty` on it.
- **2865 framing is wrong** (repeat from gfx). iOS 4 `io_connect_method` uses 32-bit
  `ool_input`/`ool_input_size`/`ool_output`/`ool_output_size`, and `scalar_outputCnt` comes before
  `inband_outputCnt`; the reply puts scalars first. registry.cpp still uses 64-bit fields with the struct
  count first. hid needs selectors 0, 1, 3 (scalars only) and 2 (scalars + inband struct).
- **`io_object_conforms_to` must check the class chain.** IOHIDLib `probe` checks the service conforms to
  (most likely) `IOHIDEventService`.
- **Factory lookup.** `map_anywhere` / `register_user_client` are used as they are. The factory is looked up by
  the entry's class chain, so the `CMHID*` names must be in it.

## Open unknowns

- **Timestamps.** They use `Config::clock` (default: host `mach_absolute_time`). They must be in the guest's
  `mach_absolute_time` domain or SpringBoard's velocity and long-press timing will be off.
- **Finger geometry.** Majors and minors are fixed at 5.0 and pressure at 1.0. Real Z2 values are untested;
  SpringBoard copies them into GS path info.
- **Multi-touch.** Only one finger (identity and index 2). Two-finger gestures would need a second child
  (identity at most 5) and a host input to drive it.
- **Other HID readers.** Other processes may create IOHIDEventSystems too (the trace shows slot 56
  reading `IOCFPlugInTypes`; which daemon, and which others, is not checked). They will open the same services, and we fan out to every open connection.
- **Proximity, accelerometer, ambient light.** Not faked. SpringBoard handles types 13 and 14 when present,
  and nothing needs them to boot.
- **Saved service in the callback.** SpringBoard's callback `0x52180` compares the sender with one saved
  service (`[0x13b16c+4]`) and counts and swallows its non-volume key-downs (a headset or keyboard?). Which
  service fills that slot is not identified; the buttons service must not be it.
- **Inferred, not reversed:** hand transducer 0x23, the native `AppleM68Buttons` path, `Transport`, and the
  (13, 12) argument order of SpringBoard's touchscreen lookup.
- **Lock-button semantics.** Lock goes through 0x0C/0x30 with `IOHIDEventGetIntegerValueWithOptions`. A
  long-press power-off is untested.
