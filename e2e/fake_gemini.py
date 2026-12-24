"""Scripted stand-in for Gemini, for the browser test only. The tools, server and page it drives are the real ones."""
import json
from http.server import BaseHTTPRequestHandler, HTTPServer

def reply(body):
    last = body["contents"][-1]["parts"]
    fr = [p["functionResponse"] for p in last if "functionResponse" in p]
    call = lambda n, a: {"functionCall": {"name": n, "args": a}}
    if fr:
        name, data = fr[0]["name"], fr[0]["response"]["data"]
        if name == "search_dishes": return call("add_to_cart", {"dish_id": data["result"][0]["id"]})
        if name == "add_to_cart": return call("preview_order", {})
        return {"text": "Here is your order preview."}
    text = last[0].get("text", "")
    return call("search_dishes", {"query": "dessert"}) if "dessert" in text else {"text": "Okay."}

class H(BaseHTTPRequestHandler):
    def do_POST(self):
        out = reply(json.loads(self.rfile.read(int(self.headers["content-length"]))))
        data = json.dumps({"candidates": [{"content": {"role": "model", "parts": [out]}}]}).encode()
        self.send_response(200); self.send_header("content-type", "application/json"); self.end_headers(); self.wfile.write(data)
    def log_message(self, *a): pass

HTTPServer(("127.0.0.1", 9100), H).serve_forever()
