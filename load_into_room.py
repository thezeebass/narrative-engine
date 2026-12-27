"""load_into_room.py — push a research report into the running Writers' Room.
Usage:  python load_into_room.py report.json        (server must be running)
Then refresh http://127.0.0.1:8321 — the board appears automatically."""
import json, sys, urllib.request

path = sys.argv[1] if len(sys.argv) > 1 else "report.json"
rep = json.load(open(path, encoding="utf-8"))
req = urllib.request.Request(
    "http://127.0.0.1:8321/api/load_report",
    data=json.dumps({"report": rep}).encode(),
    headers={"Content-Type": "application/json"})
resp = json.loads(urllib.request.urlopen(req, timeout=30).read())
print(f"loaded {len(rep.get('scenes', []))} scenes -> rid {resp.get('rid')}")
print("refresh http://127.0.0.1:8321 to see the board")
