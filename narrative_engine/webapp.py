"""webapp.py — the Writers' Room: stdlib HTTP server for the Story Conference.

Run:  python -m narrative_engine.room            (or: python -c "from narrative_engine.webapp import serve; serve()")
Open: http://127.0.0.1:8321
LLM seed analysis uses NARRATIVE_ENGINE_LLM_URL/_KEY/_MODEL (Kimi defaults built in).
"""
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

from .core import load_formats, load_skeletons
from .director import Conference

_PKG = os.path.dirname(os.path.abspath(__file__))
_CONF: Conference | None = None
_RESEARCH: dict = {}          # rid -> report (module-level: survives across requests)


def conference() -> Conference:
    global _CONF
    if _CONF is None:
        _CONF = Conference(load_skeletons(os.path.join(_PKG, "skeletons")),
                           load_formats(os.path.join(_PKG, "formats")),
                           llm=True)
    return _CONF


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, obj, code=200, ctype="application/json"):
        body = (obj if isinstance(obj, (str, bytes))
                else json.dumps(obj, ensure_ascii=False)).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _body(self) -> dict:
        try:
            return json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        except Exception:
            return {}

    def do_GET(self):
        u = urlparse(self.path)
        if u.path == "/":
            with open(os.path.join(_PKG, "web", "writersroom.html"), encoding="utf-8") as fh:
                return self._send(fh.read(), ctype="text/html; charset=utf-8")
        if u.path == "/api/last":
            from .reader import research_board
            if not _RESEARCH:
                return self._send({"error": "no research sessions yet"}, 404)
            rid = sorted(_RESEARCH)[-1]
            rep = _RESEARCH[rid]
            return self._send({"rid": rid, "report": rep, "board": research_board(rep)})
        if u.path == "/api/state":
            sid = parse_qs(u.query).get("sid", [""])[0]
            s = conference().sessions.get(sid)
            return self._send(conference()._state(sid) if s else {"error": "no session"}, 404 if not s else 200)
        self._send({"error": "not found"}, 404)

    def do_POST(self):
        u, d = urlparse(self.path), self._body()
        c = conference()
        if u.path == "/api/start":
            return self._send(c.start(d.get("seed", "")))
        if u.path == "/api/choose":
            return self._send(c.choose(d["sid"], d.get("option", {})))
        if u.path == "/api/read":
            from .reader import read_text, research_board, report_to_analysis
            rep = read_text(d.get("text", ""), load_skeletons(os.path.join(_PKG, "skeletons")),
                            title=d.get("title", ""))
            rid = d.get("rid") or __import__("uuid").uuid4().hex[:8]
            _RESEARCH[rid] = rep
            return self._send({"rid": rid, "report": rep, "board": research_board(rep)})
        if u.path == "/api/start_adapt":
            from .reader import report_to_analysis
            rep = _RESEARCH.get(d.get("rid", ""), {})
            st = conference().start(d.get("seed", rep.get("source", {}).get("title", "Adaptation")))
            conf = conference()
            s = conf.sessions[st["sid"]]
            s["analysis"] = report_to_analysis(rep)
            s["analysis"]["analyzer"] = "reader"
            s["stage"] = "genre"          # conference re-opens on the source's own terms
            return self._send(conf._state(st["sid"]))
        if u.path == "/api/edit":
            from .reader import apply_board_edit, research_board
            rep = _RESEARCH.get(d.get("rid", ""))
            if rep is None:
                return self._send({"error": "no session"}, 404)
            notes = apply_board_edit(rep, d.get("edit", {}),
                                     load_skeletons(os.path.join(_PKG, "skeletons")))
            return self._send({"rid": d["rid"], "report": rep,
                               "board": research_board(rep), "notes": notes})
        if u.path == "/api/load_report":
            from .reader import research_board
            rep = d.get("report", {})
            if not rep.get("scenes"):
                return self._send({"error": "not a research report"}, 400)
            rid = __import__("uuid").uuid4().hex[:8]
            _RESEARCH[rid] = rep
            return self._send({"rid": rid, "report": rep, "board": research_board(rep)})
        if u.path == "/api/select":
            from .adaptation import set_state, assess, cut_stats, new_cut
            rep = _RESEARCH.get(d.get("rid", ""))
            if rep is None:
                return self._send({"error": "no session"}, 404)
            rep.setdefault("cut", new_cut())
            set_state(rep["cut"], d.get("scene_id", ""), d.get("state", "maybe"))
            skels = load_skeletons(os.path.join(_PKG, "skeletons"))
            skel = skels.get(rep.get("recommended_skeleton", "three_act.v0"))
            notes = assess(rep, skel, rep.get("characters", []))
            return self._send({"rid": d["rid"], "report": rep, "notes": notes,
                               "stats": cut_stats(rep.get("scenes") or [], rep["cut"])})
        if u.path == "/api/recommend":
            from .adaptation import recommend, new_cut
            rep = _RESEARCH.get(d.get("rid", ""))
            if rep is None:
                return self._send({"error": "no session"}, 404)
            rep.setdefault("cut", new_cut())
            cands = recommend(rep.get("scenes") or [], rep["cut"], d.get("need", {}))
            idx = {s["id"]: i for i, s in enumerate(rep.get("scenes") or [])}
            return self._send({"candidates": [{
                "index": idx.get(c["scene"]["id"], -1),
                "id": c["scene"]["id"], "title": c["scene"].get("title", ""),
                "pos": c["scene"]["pos"], "score": c["score"], "reason": c["reason"]}
                for c in cands]})
        if u.path == "/api/theory":
            sid_ = parse_qs(u.query).get("id", ["three_act.v0"])[0]
            with open(os.path.join(_PKG, "theories.json"), encoding="utf-8") as fh:
                th = json.load(fh)
            skel = load_skeletons(os.path.join(_PKG, "skeletons")).get(sid_)
            out = dict(th.get(sid_, {}))
            if skel:
                out["id"] = skel.id
                out["slots"] = [{"beat_type": s.beat_type.value, "window": list(s.window),
                                 "arc_coupling": s.arc_coupling,
                                 "desc": out.get("stage_desc", {}).get(s.beat_type.value, "")}
                                for s in skel.slots]
            return self._send(out)
        if u.path == "/api/finish":
            r = c.finish(d["sid"])
            return self._send({"beat_sheet": r["beat_sheet"], "issues": r["issues"]})
        self._send({"error": "not found"}, 404)


def serve(port: int = 8321, open_browser: bool = True):
    import webbrowser
    srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    url = f"http://127.0.0.1:{port}"
    print(f"Writers' Room open at {url}  (Ctrl+C to close)")
    if open_browser:
        webbrowser.open(url)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
