#!/usr/bin/env python3
"""
2027 Goals Workshop: idea collection, scoring and results server.

Run on the facilitator's computer:   python3 server.py
Then open http://localhost:8000/admin on that computer (project this screen).
Phones on the same Wi-Fi use the address shown on the screen.

Only Python 3 is needed. No extra packages. Data is saved to data.json after every change.
"""
import csv, hashlib, io, json, os, re, shutil, socket, subprocess, sys, threading, time, uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

HERE = os.path.dirname(os.path.abspath(__file__))
STATIC = os.path.join(HERE, "static")
DATA_FILE = os.path.join(HERE, "data.json")
PORT = int(os.environ.get("PORT", 8000))
PUBLIC_URL = (os.environ.get("PUBLIC_URL") or os.environ.get("RENDER_EXTERNAL_URL") or "").rstrip("/")   # e.g. https://my-workshop.onrender.com
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "")          # set this when hosting on the internet
USE_TUNNEL = False
for i, a in enumerate(sys.argv):
    if a == "--port" and i + 1 < len(sys.argv):
        PORT = int(sys.argv[i + 1])
    elif a == "--public-url" and i + 1 < len(sys.argv):
        PUBLIC_URL = sys.argv[i + 1].rstrip("/")
    elif a == "--password" and i + 1 < len(sys.argv):
        ADMIN_PASSWORD = sys.argv[i + 1]
    elif a == "--tunnel":
        USE_TUNNEL = True
TUNNEL = {"url": "", "tool": "", "status": ""}

# ---- Settings you may edit ----------------------------------------------
DEPARTMENTS = [
    "BKY Admins", "Satsang Admins", "CA/PA/Comm Admins", "Services Admins",
    "Admin Secretaries", "Network Admins", "Operations Admins",
]
WINGS = ["eAdmins", "iAdmins"]
TOP_N = 5
# --------------------------------------------------------------------------

LOCK = threading.RLock()


def fresh():
    return {
        "ideas": [], "next_id": 1,
        "scores": {},            # voter -> {idea_id: {"p": 1|3|5, "g": 1|3|5}}
        "scoring_open": False,
        "frozen": None,          # {"ranked": [...], "top": [ids]} set when scoring closes
        "reveal": 0,             # how many of the top 5 are revealed (counts up from #5)
        "show_full": False,
        "view": "home", "view_arg": "",
        "expected": 90,
        "timer_end": 0,
        "plans": {},             # wing -> {"rows": {idea_id: {...}}, "requests": "", "checkin": ""}
        "log": [],
    }


STATE = fresh()


def load():
    global STATE
    if os.path.exists(DATA_FILE):
        try:
            with open(DATA_FILE) as f:
                d = json.load(f)
            base = fresh()
            base.update(d)
            STATE = base
        except Exception as e:
            print("Could not read data.json, starting fresh:", e)


def save():
    tmp = DATA_FILE + ".tmp"
    with open(tmp, "w") as f:
        json.dump(STATE, f, indent=1)
    os.replace(tmp, DATA_FILE)
    # rolling backup so a bad click can be undone
    try:
        bdir = os.path.join(HERE, "backups")
        os.makedirs(bdir, exist_ok=True)
        stamp = time.strftime("%H%M")
        with open(os.path.join(bdir, f"data-{stamp}.json"), "w") as f:
            json.dump(STATE, f)
    except Exception:
        pass


def active_ideas():
    return [i for i in STATE["ideas"] if not i.get("hidden")]


def compute_ranking():
    ideas = active_ideas()
    rows = []
    for idea in ideas:
        ps, gs = [], []
        for v in STATE["scores"].values():
            s = v.get(idea["id"])
            if not s:
                continue
            if s.get("p"):
                ps.append(s["p"])
            if s.get("g"):
                gs.append(s["g"])
        pa = sum(ps) / len(ps) if ps else 0.0
        ga = sum(gs) / len(gs) if gs else 0.0
        rows.append({"id": idea["id"], "people_avg": round(pa, 3), "growth_avg": round(ga, 3),
                     "score": round(pa * ga, 3), "n": min(len(ps), len(gs)) if ps and gs else 0})
    rows.sort(key=lambda r: (-r["score"], -r["people_avg"], -r["n"], r["id"]))
    for k, r in enumerate(rows, 1):
        r["rank"] = k
    return rows


def counts():
    ids = {i["id"] for i in active_ideas()}
    started = complete = 0
    for v in STATE["scores"].values():
        have = {k for k, s in v.items() if k in ids and s.get("p") and s.get("g")}
        if any((k in ids) for k in v):
            started += 1
        if ids and have >= ids:
            complete += 1
    return {"started": started, "complete": complete}


def idea_public(i):
    return {k: i.get(k, "") for k in ("id", "dept", "text", "goal", "who", "measure", "leader", "help")}


def public_state():
    with LOCK:
        s = STATE
        out = {
            "departments": DEPARTMENTS, "wings": WINGS,
            "scoring_open": s["scoring_open"],
            "ideas": [idea_public(i) for i in active_ideas()],
            "top": None,
            "timer_end": s["timer_end"], "now": time.time(),
        }
        if s["frozen"] and s["reveal"] >= TOP_N:
            by = {i["id"]: i for i in s["ideas"]}
            out["top"] = [dict(idea_public(by[r["id"]]), rank=r["rank"]) for r in s["frozen"]["ranked"][:TOP_N] if r["id"] in by]
        return out


def admin_state():
    with LOCK:
        s = STATE
        by = {i["id"]: i for i in s["ideas"]}
        out = public_state()
        out["all_ideas"] = [dict(idea_public(i), hidden=bool(i.get("hidden")), source=i.get("source", "")) for i in s["ideas"]]
        out.update({
            "view": s["view"], "view_arg": s["view_arg"], "reveal": s["reveal"], "show_full": s["show_full"],
            "expected": s["expected"], "counts": counts(), "lan": lan_urls(),
            "frozen": bool(s["frozen"]), "plans": s["plans"],
            "dept_counts": {d: sum(1 for i in active_ideas() if i["dept"] == d) for d in DEPARTMENTS},
        })
        if s["frozen"]:
            out["ranked"] = [dict(r, **{k: v for k, v in idea_public(by[r["id"]]).items() if k != "id"}) for r in s["frozen"]["ranked"] if r["id"] in by]
        else:
            live = compute_ranking()
            out["live_ranked"] = [dict(r, **{k: v for k, v in idea_public(by[r["id"]]).items() if k != "id"}) for r in live if r["id"] in by]
        return out


def lan_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


def lan_urls():
    lan = f"http://{lan_ip()}:{PORT}"
    pub = PUBLIC_URL or TUNNEL["url"]
    return {"ip": lan_ip(), "port": PORT, "lan": lan, "base": pub or lan, "public": bool(pub),
            "tunnel_status": TUNNEL["status"]}


def clean(v, n=400):
    return " ".join(str(v or "").split())[:n]


LOGIN_HTML = """<!doctype html><meta name=viewport content="width=device-width,initial-scale=1"><title>Host login</title>
<body style="font-family:sans-serif;max-width:360px;margin:60px auto;padding:0 16px"><h2>Host login</h2>
<input id=p type=password placeholder=Password style="width:100%;font-size:18px;padding:12px;box-sizing:border-box"><br><br>
<button onclick="go()" style="font-size:18px;padding:12px 20px">Open host screen</button><p id=m style="color:#b00"></p>
<script>async function go(){const r=await (await fetch('/api/login',{method:'POST',body:JSON.stringify({password:document.getElementById('p').value})})).json();if(r.ok)location='/admin';else document.getElementById('m').textContent='Wrong password.'}
document.getElementById('p').addEventListener('keydown',e=>{if(e.key==='Enter')go()})</script></body>"""


def start_tunnel():
    """Open a public https link to this computer so phones work on ANY network (Wi-Fi or cellular)."""
    cands = []
    if shutil.which("cloudflared"):
        cands.append(("cloudflared", ["cloudflared", "tunnel", "--no-autoupdate", "--url", f"http://localhost:{PORT}"],
                      r"https://[a-z0-9-]+\.trycloudflare\.com"))
    if shutil.which("ssh"):
        cands.append(("localhost.run", ["ssh", "-o", "StrictHostKeyChecking=no", "-o", "ServerAliveInterval=30",
                                        "-R", f"80:localhost:{PORT}", "nokey@localhost.run"],
                      r"https://[a-z0-9-]+\.(?:lhr\.life|localhost\.run)"))
    if not cands:
        TUNNEL["status"] = "No tunnel tool found (need cloudflared or ssh)."
        return

    def run(name, cmd, rx):
        TUNNEL["tool"], TUNNEL["status"] = name, f"Connecting with {name}..."
        try:
            pr = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
        except Exception as e:
            TUNNEL["status"] = f"{name} failed: {e}"
            return False
        t0 = time.time()
        for line in pr.stdout:
            m = re.search(rx, line)
            if m and not re.search(r"(admin|docs|www|api)\.", m.group(0)):
                TUNNEL["url"] = m.group(0)
                TUNNEL["status"] = f"Online through {name}"
                print(f"\n  Internet link ready ({name}):  {TUNNEL['url']}\n")
                for _ in pr.stdout:      # keep draining so the tunnel stays up
                    pass
                break
            if time.time() - t0 > 40:
                break
        TUNNEL["url"] = ""
        TUNNEL["status"] = f"{name} stopped."
        try:
            pr.kill()
        except Exception:
            pass
        return False

    def worker():
        for c in cands:
            run(*c)
            if TUNNEL["url"]:
                return

    threading.Thread(target=worker, daemon=True).start()


# ----------------------------- request handling -----------------------------

class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *a):
        pass

    def is_local(self):
        """True when the request may use the host screen.
        With ADMIN_PASSWORD set: a valid login cookie is needed (use this when hosted online).
        Otherwise: only a browser on this computer, opened as localhost, and never through a tunnel."""
        if ADMIN_PASSWORD:
            return self.cookie_ok()
        h = self.headers
        if any(h.get(x) for x in ("X-Forwarded-For", "Cf-Connecting-Ip", "Forwarded", "X-Real-Ip")):
            return False
        host = (h.get("Host") or "").split(":")[0].strip("[]").lower()
        return self.client_address[0] in ("127.0.0.1", "::1", "::ffff:127.0.0.1") and host in ("localhost", "127.0.0.1", "::1")

    def cookie_ok(self):
        want = hashlib.sha256(("ws2027|" + ADMIN_PASSWORD).encode()).hexdigest()[:32]
        for part in (self.headers.get("Cookie") or "").split(";"):
            k, _, v = part.strip().partition("=")
            if k == "adm" and v == want:
                return True
        return False

    def send(self, code, body, ctype="application/json", extra=None):
        if isinstance(body, (dict, list)):
            body = json.dumps(body).encode()
        elif isinstance(body, str):
            body = body.encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype + ("; charset=utf-8" if ctype.startswith("text") or "json" in ctype else ""))
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def read_json(self):
        n = int(self.headers.get("Content-Length") or 0)
        if n > 200000:
            return {}
        try:
            return json.loads(self.rfile.read(n) or b"{}")
        except Exception:
            return {}

    def do_GET(self):
        u = urlparse(self.path)
        p = u.path
        if p == "/api/state":
            return self.send(200, public_state())
        if p == "/api/mine":
            v = parse_qs(u.query).get("voter", [""])[0]
            with LOCK:
                return self.send(200, STATE["scores"].get(v, {}))
        if p == "/login":
            return self.send(200, LOGIN_HTML, "text/html")
        if p.startswith("/api/admin/") or p == "/admin" or p.startswith("/export/"):
            if not self.is_local():
                if ADMIN_PASSWORD and p == "/admin":
                    return self.send(302, "", "text/plain", {"Location": "/login"})
                return self.send(403, "The host screen only opens on the facilitator's computer.", "text/plain")
        if p == "/api/admin/state":
            return self.send(200, admin_state())
        if p.startswith("/export/"):
            return self.export(p[len("/export/"):])
        pages = {"/": "index.html", "/admin": "admin.html", "/submit": "submit.html",
                 "/score": "score.html", "/plan": "plan.html"}
        name = pages.get(p)
        if not name and p.startswith("/static/"):
            name = p[len("/static/"):]
        if name and ".." not in name:
            fp = os.path.join(STATIC, name)
            if os.path.isfile(fp):
                ct = {"html": "text/html", "js": "application/javascript", "css": "text/css"}.get(name.rsplit(".", 1)[-1], "application/octet-stream")
                with open(fp, "rb") as f:
                    return self.send(200, f.read(), ct)
        self.send(404, "Not found", "text/plain")

    def do_POST(self):
        p = urlparse(self.path).path
        d = self.read_json()
        if p == "/api/login":
            if ADMIN_PASSWORD and d.get("password") == ADMIN_PASSWORD:
                want = hashlib.sha256(("ws2027|" + ADMIN_PASSWORD).encode()).hexdigest()[:32]
                return self.send(200, {"ok": True}, extra={"Set-Cookie": f"adm={want}; Path=/; HttpOnly; SameSite=Lax; Max-Age=43200"})
            return self.send(200, {"ok": False})
        if p.startswith("/api/admin/"):
            if not self.is_local():
                return self.send(403, {"error": "host only"})
            return self.admin_post(p[len("/api/admin/"):], d)
        with LOCK:
            if p == "/api/ideas":
                return self.post_ideas(d)
            if p == "/api/score":
                return self.post_score(d)
            if p == "/api/plan":
                return self.post_plan(d)
        self.send(404, {"error": "unknown"})

    # --- public posts
    def post_ideas(self, d):
        s = STATE
        if s["scoring_open"] or s["frozen"]:
            return self.send(200, {"ok": False, "error": "Scoring has started, so ideas are locked. Please tell the facilitator."})
        dept = clean(d.get("dept"), 80)
        if dept not in DEPARTMENTS:
            return self.send(200, {"ok": False, "error": "Please choose your department."})
        items = [x for x in (d.get("ideas") or []) if clean(x.get("text"))][:5]
        if not items:
            return self.send(200, {"ok": False, "error": "Please write at least one idea."})
        s["ideas"] = [i for i in s["ideas"] if not (i["dept"] == dept and i.get("source") == "scribe")]
        for x in items:
            s["ideas"].append({"id": f"i{s['next_id']}", "dept": dept, "text": clean(x.get("text"), 300),
                               "goal": clean(x.get("goal"), 60), "who": clean(x.get("who"), 200),
                               "measure": clean(x.get("measure"), 200), "leader": clean(x.get("leader"), 100),
                               "help": clean(x.get("help"), 200), "source": "scribe", "ts": time.time()})
            s["next_id"] += 1
        save()
        self.send(200, {"ok": True, "count": len(items)})

    def post_score(self, d):
        s = STATE
        if not s["scoring_open"]:
            return self.send(200, {"ok": False, "error": "Scoring is not open."})
        v = clean(d.get("voter"), 60)
        iid = clean(d.get("idea_id"), 20)
        if not v or not any(i["id"] == iid for i in active_ideas()):
            return self.send(200, {"ok": False, "error": "Unknown idea."})
        rec = s["scores"].setdefault(v, {}).setdefault(iid, {})
        for key, name in (("p", "people"), ("g", "growth")):
            val = d.get(name)
            if val in (1, 3, 5):
                rec[key] = val
        save()
        self.send(200, {"ok": True})

    def post_plan(self, d):
        s = STATE
        if not s["frozen"] or s["reveal"] < TOP_N:
            return self.send(200, {"ok": False, "error": "The top 5 are not shown yet."})
        wing = clean(d.get("wing"), 40)
        if wing not in WINGS:
            return self.send(200, {"ok": False, "error": "Please choose your wing."})
        top = {r["id"] for r in s["frozen"]["ranked"][:TOP_N]}
        rows = {}
        for r in d.get("rows") or []:
            if r.get("idea_id") in top:
                rows[r["idea_id"]] = {k: clean(r.get(k), 300) for k in ("lead", "helpers", "first_step", "measure")}
        s["plans"][wing] = {"rows": rows, "requests": clean(d.get("requests"), 600), "checkin": clean(d.get("checkin"), 300), "ts": time.time()}
        save()
        self.send(200, {"ok": True})

    # --- host posts
    def admin_post(self, name, d):
        with LOCK:
            s = STATE
            if name == "view":
                s["view"] = clean(d.get("view"), 20) or "home"
                s["view_arg"] = clean(d.get("arg"), 80)
            elif name == "scoring":
                want = bool(d.get("open"))
                if want and not s["scoring_open"]:
                    s["frozen"] = None
                    s["reveal"] = 0
                    s["scoring_open"] = True
                    s["view"] = "scoring"
                elif not want and s["scoring_open"]:
                    s["scoring_open"] = False
                    ranked = compute_ranking()
                    s["frozen"] = {"ranked": ranked, "time": time.time()}
                    s["reveal"] = 0
                    s["timer_end"] = 0
                    s["view"] = "results"
            elif name == "reveal":
                n = int(d.get("n", 0))
                s["reveal"] = max(0, min(TOP_N, n))
                if "full" in d:
                    s["show_full"] = bool(d["full"])
            elif name == "timer":
                m = float(d.get("minutes", 0))
                s["timer_end"] = time.time() + m * 60 if m > 0 else 0
            elif name == "expected":
                s["expected"] = max(1, min(500, int(d.get("n", 90))))
            elif name == "idea":
                act = d.get("action")
                if act == "add":
                    dept = clean(d.get("dept"), 80)
                    if dept in DEPARTMENTS and clean(d.get("text")):
                        s["ideas"].append({"id": f"i{s['next_id']}", "dept": dept, "text": clean(d.get("text"), 300),
                                           "goal": clean(d.get("goal"), 60), "who": clean(d.get("who"), 200),
                                           "measure": clean(d.get("measure"), 200), "leader": clean(d.get("leader"), 100),
                                           "help": clean(d.get("help"), 200), "source": "host", "ts": time.time()})
                        s["next_id"] += 1
                else:
                    tgt = next((i for i in s["ideas"] if i["id"] == d.get("id")), None)
                    if tgt:
                        if act == "delete":
                            s["ideas"].remove(tgt)
                        elif act == "edit":
                            for k, n in (("dept", 80), ("text", 300), ("goal", 60), ("who", 200), ("measure", 200), ("leader", 100), ("help", 200)):
                                if k in d:
                                    v = clean(d[k], n)
                                    if k == "dept" and v not in DEPARTMENTS:
                                        continue
                                    tgt[k] = v
                            if "hidden" in d:
                                tgt["hidden"] = bool(d["hidden"])
            elif name == "reset":
                what = d.get("what")
                if what == "scores":
                    s["scores"] = {}
                    s["scoring_open"] = False
                    s["frozen"] = None
                    s["reveal"] = 0
                    s["timer_end"] = 0
                elif what == "all" and d.get("confirm") == "RESET":
                    keep = STATE
                    bdir = os.path.join(HERE, "backups")
                    os.makedirs(bdir, exist_ok=True)
                    with open(os.path.join(bdir, f"before-reset-{int(time.time())}.json"), "w") as f:
                        json.dump(keep, f)
                    STATE.clear()
                    STATE.update(fresh())
                elif what == "plans":
                    s["plans"] = {}
            else:
                return self.send(404, {"error": "unknown"})
            save()
        self.send(200, {"ok": True})

    # --- exports
    def export(self, name):
        buf = io.StringIO()
        w = csv.writer(buf)
        with LOCK:
            by = {i["id"]: i for i in STATE["ideas"]}
            if name == "ideas.csv":
                w.writerow(["id", "department", "idea", "goal", "who it helps", "how we will know", "leader", "help needed", "hidden"])
                for i in STATE["ideas"]:
                    w.writerow([i["id"], i["dept"], i["text"], i.get("goal", ""), i.get("who", ""), i.get("measure", ""), i.get("leader", ""), i.get("help", ""), "yes" if i.get("hidden") else ""])
            elif name == "scores_raw.csv":
                w.writerow(["voter", "idea_id", "idea", "people", "growth"])
                for v, m in STATE["scores"].items():
                    for iid, sc in m.items():
                        w.writerow([v[:8], iid, by.get(iid, {}).get("text", ""), sc.get("p", ""), sc.get("g", "")])
            elif name == "results.csv":
                ranked = (STATE["frozen"] or {}).get("ranked") or compute_ranking()
                w.writerow(["rank", "department", "idea", "score", "people avg", "growth avg", "people who scored", "top 5"])
                for r in ranked:
                    i = by.get(r["id"], {})
                    w.writerow([r["rank"], i.get("dept", ""), i.get("text", ""), r["score"], r["people_avg"], r["growth_avg"], r["n"], "yes" if r["rank"] <= TOP_N else ""])
            elif name == "plans.csv":
                w.writerow(["wing", "idea", "who will lead", "who will help", "first step (30 days)", "how we will know", "requests", "check-in rhythm"])
                for wing, pl in STATE["plans"].items():
                    for iid, row in pl.get("rows", {}).items():
                        w.writerow([wing, by.get(iid, {}).get("text", ""), row.get("lead", ""), row.get("helpers", ""), row.get("first_step", ""), row.get("measure", ""), pl.get("requests", ""), pl.get("checkin", "")])
            else:
                return self.send(404, "Not found", "text/plain")
        self.send(200, "﻿" + buf.getvalue(), "text/csv", {"Content-Disposition": f'attachment; filename="{name}"'})


def main():
    load()
    ThreadingHTTPServer.daemon_threads = True
    srv = ThreadingHTTPServer(("0.0.0.0", PORT), H)
    u = lan_urls()
    print("\n  2027 Goals Workshop server is running.\n")
    print(f"  Host screen (open on THIS computer):  http://localhost:{PORT}/admin")
    if PUBLIC_URL:
        print(f"  Phones use:                           {PUBLIC_URL}\n")
    else:
        print(f"  Phones on the same Wi-Fi can use:     {u['lan']}")
    if USE_TUNNEL and not PUBLIC_URL:
        print("  Opening an internet link so phones work on any network (takes a few seconds)...")
        start_tunnel()
    print("  Press Ctrl+C to stop. Everything is saved in data.json.\n")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("Stopped.")


if __name__ == "__main__":
    main()
