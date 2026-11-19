#!/usr/bin/env python3
"""Send automation commands to a running 86Box and print each JSON reply.

Usage: ctl.py <socket path> '<command>' ['<command>' ...]
Example: ctl.py /tmp/86.sock 'step 2000' 'screenshot /tmp/a.png'
"""
import json
import socket
import sys

s = socket.socket(socket.AF_UNIX)
s.connect(sys.argv[1])
f = s.makefile('rwb', buffering=0)
for line in sys.argv[2:]:
    f.write((line + '\n').encode())
    reply = json.loads(f.readline())
    text = json.dumps(reply)
    print(text if len(text) < 2000 else text[:2000] + '...')
