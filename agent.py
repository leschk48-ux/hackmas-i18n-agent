#!/usr/bin/env python3
"""GapScout — a Web3 i18n gap-monitoring agent for Fly.io Sprites.

Paste a project's docs/site URL. GapScout probes the locale routes a site
actually links (plus the usual /zh, /zh-CN, /sc, /tc suspects and llms.txt),
counts real Chinese characters on each, grades the Chinese coverage A/B/C,
compares it against a built-in 100-project Web3 i18n Gap Index, and asks an
LLM — reached through a Sprites connector, so the API key never enters this
machine — to write the gap report.

Model access, in order:
  1. OPENROUTER_CONNECTOR_URL  e.g. http://sprite.internal/v1/gateway/openrouter/<connection_id>
     (Sprites connector gateway; no key on the Sprite)
  2. OPENROUTER_API_KEY        direct api.openrouter.ai (local dev only)

Stdlib only. Run: python3 agent.py  (PORT env, default 8080)
"""
import json, os, re, ssl, urllib.request, urllib.error
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

HERE = os.path.dirname(os.path.abspath(__file__))
INDEX = json.load(open(os.path.join(HERE, "gap_index.json")))
LOCALE_PATHS = ["/zh", "/zh/", "/zh-CN", "/zh-cn", "/sc", "/tc", "/zh_CN", "/cn"]
UA = {"User-Agent": "GapScout/1.0 (+https://github.com/leschk48-ux/hackmas-i18n-agent)"}
CJK = re.compile(r"[一-鿿]")


def fetch(url, timeout=12):
    req = urllib.request.Request(url, headers=UA)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            body = r.read(600_000).decode("utf-8", "ignore")
            return r.status, str(r.url), body
    except urllib.error.HTTPError as e:
        return e.code, url, ""
    except Exception:
        return 0, url, ""


def strip_html(html):
    html = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", html, flags=re.S | re.I)
    return re.sub(r"<[^>]+>", " ", html)


def scan(raw_url):
    if not re.match(r"https?://", raw_url):
        raw_url = "https://" + raw_url
    base = urlparse(raw_url)
    origin = f"{base.scheme}://{base.netloc}"
    status, final, html = fetch(raw_url)
    if status == 0:
        return {"url": raw_url, "error": "unreachable"}
    # locale links the homepage itself advertises (hreflang / language menus)
    linked = sorted(set(re.findall(r'href="([^"]*(?:/zh|/sc|/tc|zh-CN)[^"]*)"', html)))[:6]
    probes = []
    seen = set()
    candidates = [origin + p for p in LOCALE_PATHS]
    candidates += [u if u.startswith("http") else origin + u for u in linked]
    candidates.append(origin + "/llms.txt")
    for u in candidates:
        if u in seen:
            continue
        seen.add(u)
        st, fin, body = fetch(u)
        text = strip_html(body)
        probes.append({"url": u, "status": st, "cjk_chars": len(CJK.findall(text)),
                       "bytes": len(body)})
    home_cjk = len(CJK.findall(strip_html(html)))
    best = max((p["cjk_chars"] for p in probes), default=0)
    if best >= 1000 or home_cjk >= 1000:
        grade = "A"
    elif best >= 100 or home_cjk >= 100:
        grade = "B"
    else:
        grade = "C"
    counts = {g: sum(1 for r in INDEX if r["grade"] == g) for g in "ABC"}
    return {"url": raw_url, "final_url": final, "home_cjk_chars": home_cjk,
            "probes": probes, "grade": grade,
            "index_context": {"projects_audited": len(INDEX), "grades": counts}}


def llm_report(scan_result):
    prompt = (
        "You are GapScout, an agent that audits Chinese-language coverage of "
        "Web3 project docs. Given this scan JSON, write a short gap report: "
        "the grade and what it means, the evidence (which routes exist, how "
        "much real Chinese text), how this project compares to the 100-project "
        "index (16 A / 22 B / 62 C), and the three highest-value fixes. "
        "Be concrete, no fluff.\n\n" + json.dumps(scan_result, ensure_ascii=False))
    payload = {"model": os.environ.get("MODEL", "openai/gpt-4o-mini"),
               "messages": [{"role": "user", "content": prompt}]}
    connector = os.environ.get("OPENROUTER_CONNECTOR_URL", "").rstrip("/")
    key = os.environ.get("OPENROUTER_API_KEY", "")
    if connector:
        url, headers = connector + "/api/v1/chat/completions", {"Content-Type": "application/json"}
        via = "sprites-connector"
    elif key:
        url = "https://openrouter.ai/api/v1/chat/completions"
        headers = {"Content-Type": "application/json", "Authorization": f"Bearer {key}"}
        via = "openrouter-direct (local dev)"
    else:
        return {"error": "no model route configured", "via": None}
    last = None
    for _ in range(3):
        req = urllib.request.Request(url, data=json.dumps(payload).encode(), headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                data = json.loads(r.read())
            break
        except Exception as e:
            last = e
    else:
        return {"error": f"model call failed: {last}", "via": via}
    try:
        return {"report": data["choices"][0]["message"]["content"], "via": via,
                "model": data.get("model")}
    except Exception as e:
        return {"error": f"model call failed: {e}", "via": via}


PAGE = """<!doctype html><html><head><meta charset=utf-8>
<title>GapScout — Web3 i18n gap agent</title>
<style>body{font-family:system-ui;max-width:760px;margin:40px auto;padding:0 16px;background:#0b1012;color:#e8ecef}
input{width:70%;padding:10px;border-radius:8px;border:1px solid #333;background:#141a1e;color:#fff}
button{padding:10px 18px;border-radius:8px;border:0;background:#7c5cff;color:#fff;cursor:pointer}
pre{white-space:pre-wrap;background:#141a1e;padding:16px;border-radius:8px}
.grade{font-size:64px;font-weight:800}</style></head><body>
<h1>🕵️ GapScout</h1>
<p>An agent living on a Fly.io Sprite. Paste a Web3 project's docs URL — it probes
every Chinese locale route, counts real Chinese text, grades coverage against a
100-project audit, and writes the gap report via an OpenRouter
<b>Sprites connector</b> (the key never touches this machine).</p>
<input id=u placeholder="https://docs.example.xyz" value="https://docs.pharos.xyz">
<button onclick=go()>Scan</button>
<div id=out></div>
<script>
async function go(){out.innerHTML='<p>Scanning…</p>';
 const r=await fetch('/api/scan',{method:'POST',headers:{'Content-Type':'application/json'},
 body:JSON.stringify({url:u.value})});const d=await r.json();
 out.innerHTML='<div class=grade>'+(d.grade||'?')+'</div><pre>'+
 JSON.stringify(d,null,1)+'</pre><p>Writing report…</p>';
 const r2=await fetch('/api/report',{method:'POST',headers:{'Content-Type':'application/json'},
 body:JSON.stringify({scan:d})});const d2=await r2.json();
 out.innerHTML+='<h3>Gap report <small>(via '+(d2.via||'n/a')+')</small></h3><pre>'+
 (d2.report||d2.error)+'</pre>';}
</script></body></html>"""


class H(BaseHTTPRequestHandler):
    def _send(self, code, body, ctype="application/json"):
        b = body if isinstance(body, bytes) else body.encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        if self.path == "/":
            self._send(200, PAGE, "text/html; charset=utf-8")
        elif self.path == "/api/index":
            self._send(200, json.dumps(INDEX, ensure_ascii=False))
        elif self.path == "/health":
            self._send(200, json.dumps({"ok": True,
                "connector": bool(os.environ.get("OPENROUTER_CONNECTOR_URL"))}))
        else:
            self._send(404, '{"error":"not found"}')

    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0))
        try:
            data = json.loads(self.rfile.read(n) or b"{}")
        except Exception:
            data = {}
        if self.path == "/api/scan":
            self._send(200, json.dumps(scan(data.get("url", "")), ensure_ascii=False))
        elif self.path == "/api/report":
            self._send(200, json.dumps(llm_report(data.get("scan", {})), ensure_ascii=False))
        else:
            self._send(404, '{"error":"not found"}')

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8080"))
    print(f"GapScout on :{port} connector={'yes' if os.environ.get('OPENROUTER_CONNECTOR_URL') else 'no'}")
    ThreadingHTTPServer(("0.0.0.0", port), H).serve_forever()
