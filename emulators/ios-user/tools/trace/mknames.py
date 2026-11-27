import re, glob, json, subprocess
S = subprocess.check_output(['xcrun', '--show-sdk-path']).decode().strip()
mig = {}; sub = {}
files = glob.glob(S + '/usr/include/mach/*.h') + [S + '/System/Library/Frameworks/IOKit.framework/Headers/iokitmig.h']
for f in files:
    t = open(f, errors='ignore').read()
    for m in re.finditer(r'#define subsystem_to_name_map_(\w+)((?:\s*\\\s*\n\s*\{ "\w+", \d+ \},?)+)', t):
        for n, i in re.findall(r'\{ "(\w+)", (\d+) \}', m.group(2)):
            mig[int(i)] = n; sub[int(i)] = m.group(1)
sysc = {}
for n, i in re.findall(r'#define\s+SYS_(\w+)\s+(\d+)', open(S + '/usr/include/sys/syscall.h').read()):
    sysc.setdefault(int(i), n)
json.dump({'mig': mig, 'sub': sub, 'sys': sysc}, open('names.json', 'w'))
print(len(mig), len(sysc), sorted(set(sub.values())))
