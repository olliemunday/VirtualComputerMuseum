#!/usr/bin/env python3
# set-display-pref.py <mounted volume> <mode id> [depth] (50 = 1024x768 on the iMac's ATI driver): make Mac OS X 10.1 start the emulated iMac's
# built-in display at 1024x768 (thousands) by adding a display set to the window server prefs.
import sys, os
vol, mode = sys.argv[1], int(sys.argv[2])
depth = int(sys.argv[3]) if len(sys.argv) > 3 else 3   # 3 = millions, 2 = thousands
ENTRY = '''		<array>
			<dict>
				<key>Active</key>
				<integer>1</integer>
				<key>Depth</key>
				<integer>%d</integer>
				<key>DisplayID</key>
				<integer>69681216</integer>
				<key>DisplayProductID</key>
				<integer>40193</integer>
				<key>DisplaySerialNumber</key>
				<integer>0</integer>
				<key>DisplayVendorID</key>
				<integer>1552</integer>
				<key>Height</key>
				<integer>768</integer>
				<key>IODisplayLocation</key>
				<string>IOService:/GossamerPE/pci@80000000/AppleGracklePCI/ATY,RagePro_C@12/.Display_ATImach64_3DR3-0100800e/display0/AppleDisplay</string>
				<key>IOFlags</key>
				<integer>7</integer>
				<key>MirrorID</key>
				<integer>0</integer>
				<key>Mirrored</key>
				<integer>0</integer>
				<key>Mode</key>
				<integer>%d</integer>
				<key>OriginX</key>
				<integer>0</integer>
				<key>OriginY</key>
				<integer>0</integer>
				<key>RefreshRate16.16</key>
				<integer>6225920</integer>
				<key>Unit</key>
				<integer>0</integer>
				<key>UnmirroredHeight</key>
				<integer>768</integer>
				<key>UnmirroredMode</key>
				<integer>%d</integer>
				<key>UnmirroredOriginX</key>
				<integer>0</integer>
				<key>UnmirroredOriginY</key>
				<integer>0</integer>
				<key>UnmirroredWidth</key>
				<integer>1024</integer>
				<key>Width</key>
				<integer>1024</integer>
			</dict>
		</array>
''' % (depth, mode, mode)
MARK = "\t<key>DisplaySets</key>\n\t<array>\n"
import glob
rels = ["Library/Preferences/com.apple.windowserver.plist"] + [os.path.relpath(f, vol) for f in glob.glob(
    os.path.join(vol, "Users/*/Library/Preferences/ByHost/com.apple.windowserver.*.plist"))]
for rel in rels:   # the system-wide file, plus every user that has one (none before the Setup Assistant has run)
    p = os.path.join(vol, rel)
    s = open(p).read()
    if "ATY,RagePro_C@12" in s:            # replace an entry added earlier
        a = s.index("\t\t<array>\n", s.index(MARK)); b = s.index("\t\t</array>\n", a) + len("\t\t</array>\n")
        s = s[:a] + s[b:]
    assert MARK in s, p
    s = s.replace(MARK, MARK + ENTRY, 1)
    with open(p, "r+") as f:               # in place: keeps owner and mode
        f.write(s); f.truncate()
    print("updated", rel, len(s))
