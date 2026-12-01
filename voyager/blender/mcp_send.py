#!/usr/bin/env python3
"""Tiny client for the Blender MCP add-on socket (localhost:9876), the same protocol the skill scripts use.
  python3 blender/mcp_send.py execute_code "import bpy; print(len(bpy.data.objects))"
  python3 blender/mcp_send.py get_scene_info
"""
import json, socket, sys

def send(cmd, params=None, timeout=600):
    s = socket.create_connection(('127.0.0.1', 9876), timeout=10)
    s.sendall(json.dumps({'type': cmd, 'params': params or {}}).encode())
    s.settimeout(timeout)
    buf = b''
    while True:
        chunk = s.recv(1 << 16)
        if not chunk:
            break
        buf += chunk
        try:
            return json.loads(buf)
        except ValueError:
            continue
    return json.loads(buf)

if __name__ == '__main__':
    cmd = sys.argv[1]
    params = {'code': sys.argv[2]} if cmd == 'execute_code' else (json.loads(sys.argv[2]) if len(sys.argv) > 2 else {})
    print(json.dumps(send(cmd, params), indent=1)[:3000])
