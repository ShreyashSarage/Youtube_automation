# Minimal WordCraft control-channel client (JSON lines over 127.0.0.1:7981, token auth).
import json, socket, os
class WC:
    def __init__(self, port=7981, token_file="/tmp/claude-0/s/151773878625/scratchpad/wc/token"):
        self.s = socket.create_connection(("127.0.0.1", port)); self.f = self.s.makefile("rwb"); self.i = 0
        r = self.call("auth", token=open(token_file).read().strip()); assert r["ok"], r
    def call(self, method, **params):
        self.i += 1; self.f.write((json.dumps({"id": self.i, "method": method, "params": params}) + "\n").encode()); self.f.flush()
        return json.loads(self.f.readline())
    def ex(self, command, **params): return self.call("engine.execute", command=command, params=params)
