# HID contracts: how iOS 4.2.1 SpringBoard gets touches and buttons

Reversed from the iPhone3,1 8C148 shared cache (IOKit.framework, IOHIDLib.plugin code in the cache),
the SpringBoard binary, IOHIDLib.plugin/Info.plist and the usermode trace (`ev.log`, slot 59 = SpringBoard).
Addresses are shared-cache VAs (IOKit `0x32b0a000`, IOHIDLib `0x32672000`) or SpringBoard file VAs.

## 1. Path (native vs. ours)

Native: `AppleMultitouchZ2SPI` (kext) -> MultitouchSupport.framework (loads Z2 firmware, parses frames)
-> `MultitouchHID.plugin` -> IOHIDEventSystem. Buttons: `AppleM68Buttons` -> IOHIDEventService queue (inferred from the device; not traced).

Ours: skip Z2 and MultitouchSupport. Expose two plain **IOHIDEventService-style** services. SpringBoard's
in-process `IOHIDEventSystem` (IOKit.framework) loads IOHIDLib for each, maps the shared queue and reads events:

1. `IOHIDEventSystemCreate/Open` -> `IOServiceAddMatchingNotification(IOServiceFirstMatch,
   {IOProviderClass=IOService, IOPropertyMatch={HIDServiceSupport=true}})` (trace: MIG 2849).
2. Per service: `_IOHIDServiceCreate` (`0x32b2ebe0`) -> `IOCreatePlugInInterfaceForService(svc,
   kIOHIDServicePlugInTypeID 0516B563-B15B-11DA-96EB-0014519758EF, IOCFPlugInInterface)` which reads the
   `IOCFPlugInTypes` property (trace: MIG 2805) and loads `IOHIDFamily.kext/PlugIns/IOHIDLib.plugin`
   (factory 13AA9C44-..., code is in the shared cache).
3. `IOHIDEventServiceClass::start` (IOHIDLib): copies fixed properties, `IOServiceOpen(svc, task, type 0)`,
   `IOConnectMapMemory(conn, type 0, task, &addr, &size, kIOMapAnywhere)` -> queue at `+0x48`, size `+0x4c`.
   Trace: size `0x100c`.
4. `open(options)` = selector 0. `scheduleWithRunLoop` -> `IOCreateReceivePort(0x35)` +
   `IOConnectSetNotificationPort(conn, type 0, port, 0)` + CFMachPort run-loop source.
5. On any message on that port, `_queueEventSourceCallback` loops `IODataQueuePeek` ->
   `IOHIDEventCreateWithData(entry data, entry size)` -> `dispatchHIDEvent` -> `IODataQueueDequeue`
   until empty. The message body is never looked at.
6. IOHIDEventSystem calls SpringBoard's callback `0x52180(target, refcon, service, event)`, which switches on
   `IOHIDEventGetType`: 3 keyboard -> `0x50a9c`, 11 digitizer -> `0x515e8`, 13 accel -> `0x50348`,
   14 proximity -> `0x508bc`. SpringBoard turns them into GSEvents (`GSSendEvent`, hand events).

## 2. Services to fake (registry entries)

Both need `HIDServiceSupport = true` and the plug-in property. The class name only selects our user-client
factory; IOHIDEventSystem matches by property, not class.

| Property | Touchscreen (`CMHIDTouchscreen`) | Buttons (`CMHIDButtons`) |
|---|---|---|
| `IOClass` / class chain | `CMHIDTouchscreen` : `IOHIDEventService` : `IOService` | `CMHIDButtons` : `IOHIDEventService` : `IOService` |
| `HIDServiceSupport` | true | true |
| `IOCFPlugInTypes` | `{"0516B563-B15B-11DA-96EB-0014519758EF" = "IOHIDFamily.kext/PlugIns/IOHIDLib.plugin"}` | same |
| `PrimaryUsagePage` / `PrimaryUsage` | 0x0D / 0x0C (Digitizer, multi-point) | 0x0C / 0x01 (Consumer Control) |
| `DeviceUsagePairs` | `[{DeviceUsagePage=0x0D, DeviceUsage=0x0C}]` | `[{DeviceUsagePage=0x0C, DeviceUsage=0x01}]` |
| `Transport` | "SPI" | "SPI" |
| `VendorID`, `ProductID`, `VersionNumber`, `CountryCode`, `LocationID` | numbers (0 ok) | numbers (0 ok) |
| `Manufacturer`, `Product`, `SerialNumber` | "Apple", "Multitouch", "" | "Apple", "Buttons", "" |
| `ReportInterval` | omit (turns on dispatch throttling in IOHIDEventSystem) | omit |

`IOHIDEventServiceClass::start` copies Transport, VendorID, VendorIDSource, ProductID, VersionNumber,
Manufacturer, Product, SerialNumber, CountryCode, LocationID, PrimaryUsagePage, PrimaryUsage,
DeviceUsagePairs. Missing ones are skipped (CFRelease on NULL guarded).
SpringBoard `0x4e744` calls `0x4e498(13, 12)`, which (argument order inferred) looks up the touchscreen with `IOHIDEventSystemCopyMatchingServices(
{DeviceUsagePage=0x0D, DeviceUsage=0x0C})` and calls `IOHIDServiceSetProperty` on it. That becomes
`io_registry_entry_set_properties` on the service, so the kernel must accept it (return success). If the
lookup fails SpringBoard only skips those property sets.

IOHIDLib's `probe` (`0x32678710`) calls `IOObjectConformsTo(service, <class string, likely "IOHIDEventService">)`,
so the class chain must contain `IOHIDEventService` and `io_object_conforms_to` must honour it.

Do **not** name either service `AppleMultitouchSPI`/`AppleMultitouchZ2SPI`: MultitouchSupport would try to
open it and download Z2 firmware (selector 4, 0x204-byte structs).

## 3. User client (connect type 0)

IOHIDLib calls (all through `io_connect_method`, MIG 2865):

| Selector | Caller | In | Out | Our answer |
|---|---|---|---|---|
| 0 open | `IOHIDEventServiceClass::open` | scalar[1] options | - | success, start queueing |
| 1 close | `::close` | scalar[1] options | - | success, stop queueing |
| 2 copyEvent | `::copyEvent(type, matching, options)` | scalar[2] {type, options}, struct = serialized matching event (may be empty) | struct (size table by type + 0x18) | `0xe00002bc` (what four real services returned in the trace) |
| 3 setElementValue | `::setElementValue(page, usage, value)` | scalar[3] | - | success (ignored) |

- `io_connect_map_memory` type 0: the IODataQueue (below). Size `0x100c` = 12-byte header + 0x1000 data.
- `io_connect_set_notification_port` type 0: the "data available" port.

## 4. Shared queue (IODataQueue, byte-exact)

From `_IODataQueueDequeue` `0x32b0efb4`, `_IODataQueuePeek` `0x32b0f040`, `_IODataQueueEnqueue` `0x32b0f078`:

```
+0x0 u32 queueSize   (0x1000; data area size, not counting the header)
+0x4 u32 head        (reader offset, written by guest)
+0x8 u32 tail        (writer offset, written by us)
+0xc u8  data[queueSize]
entry at data+off:   u32 size; u8 bytes[size]      (no padding, next entry at off + 4 + size)
```

Reader (guest): empty if `head == tail`. Entry at `head`; if `queueSize < head+4` or
`queueSize < head+4+size`, the entry is really at offset 0 (wrap). New head = entry offset + 4 + size.
Writer (us, mirrors xnu `IODataQueue::enqueue`): `e = size+4`.
- `tail >= head`: if `tail+e <= queueSize` write at tail; else if `head > e` write at 0, and if
  `queueSize-tail >= 4` store `size` at `data+tail` (marks the wrap); new tail = e; else full.
- `tail < head`: needs `head - tail > e`, else full (drop).
- Write the entry, release barrier, then store tail.
- Notify only if the queue was empty before (`head == old tail`), or the reader emptied it meanwhile.

Notification: a bare `mach_msg_header_t` (24 bytes, `msgh_id 0`, no body) sent to the port from
`set_notification_port` (xnu `IODataQueue::sendDataAvailableNotification`). The callback ignores the content.

## 5. Serialized IOHIDEvent (entry payload)

From `_IOHIDEventCreateData` `0x32b2c8c8`, `_IOHIDEventCreateWithData` `0x32b2c934`, `___IOHIDEventCreate`
`0x32b2c024` (event object: data copied to `event+0x28`).

```
header (0x18):  +0x00 u64 timeStamp (mach_absolute_time)   +0x08 u64 senderID (unused by reader)
                +0x10 u32 event flags                       +0x14 u32 eventCount
then eventCount event-data blocks, back to back; the first is the parent, the rest are appended as children.
event base:     +0x00 u32 size  +0x04 u32 type  +0x08 u64 timestamp  +0x10 u32 options
```
`length >= 0x18` is required. Each block is copied with its own `size`.

Keyboard (type 3, size 0x1c): `+0x14 u16 usagePage, +0x16 u16 usage, +0x18 u32 down`. options `|1`
(absolute); repeat = options bit 0x10000. Fields: 0x30000 page, 0x30001 usage, 0x30002 down.

Digitizer (type 11, size 0x5c), field index -> offset (from `IOHIDEventGetIntegerValueWithOptions` jump table):

| off | field | id | notes |
|---|---|---|---|
| 0x10 | options | 0xb0008 range = bit16, 0xb0009 touch = bit17, 0xb0016 invert = bit1 | `|1` absolute |
| 0x14/0x18/0x1c | x / y / z | 0xb0000/1/2 | IOFixed 16.16, **normalized 0..1** |
| 0x20 | transducerIndex | 0xb0005 | |
| 0x24 | transducerType | - | finger 0x22 (from `IOHIDEventCreateDigitizerFingerEvent`), hand 0x23 (inferred: next enum value) |
| 0x28 | identity | 0xb0006 | SpringBoard drops paths with identity > 5 |
| 0x2c | eventMask | 0xb0007 | range 1, touch 2, position 4, ..., cancel 0x80 |
| 0x30 | childEventMask | 0xb0018 | |
| 0x34 | buttonMask | 0xb0003 | |
| 0x38/0x3c/0x40 | pressure / auxPressure / twist | 0xb000a/b/c | IOFixed |
| 0x44 | orientationType | - | 2 = quality |
| 0x48..0x58 | quality, density, irregularity, majorRadius, minorRadius | 0xb0011..0xb0015 | IOFixed |

SpringBoard maps `x` to pixels as `min(round(x*W), W-1)` then divides by the screen scale (`0x50024`),
so `x = (px + 0.5) / 640`, `y = (py + 0.5) / 960`.

### Touch frame shape (SpringBoard `0x515e8`)

Parent digitizer event (hand, 0x23) with one child per finger (type 11). SpringBoard reads the parent's
eventMask/range/touch/x/y, then walks `IOHIDEventGetChildren` (children must be type 11) for
index, identity, eventMask, x, y, pressure (0xb000a), majorRadius (0xb0014), range, touch.
Phase comes from the parent's eventMask plus its touch bit, against SpringBoard's own "touching" state:

| phase | parent eventMask | parent touch/range | SpringBoard hand type |
|---|---|---|---|
| began | range\|touch (3) | 1/1 | 1 (down), needs mask & 2 |
| moved | position (4) only | 1/1 | 2 (dragged); a mask with bit 0 or 1 set is dropped |
| ended | range\|touch (3) | 0/0 | 6 (up) |
| cancel | 0x80 | - | cancel path |
| finger set changed | any | touch 1 | 5, when the touching count or index set differs from the last frame; SpringBoard clears its saved count on 6 (`0x51cac`) |

### Buttons (SpringBoard `0x50a9c`, keyboard events, page 0x0C)

| button | page/usage |
|---|---|
| Home (menu) | 0x0C / 0x40 |
| Lock (power) | 0x0C / 0x30 |
| Volume up / down | 0x0C / 0xE9 / 0xEA |
| (also handled) | 0x0C/0xE2 mute, 0xB3-0xB6, 0xB8, 0xCD media; page 0x0B 0x20/0x21/0x23/0x2E headset; page 1 0x83 |

One keyboard event per edge (`down` = 1 on press, 0 on release).
