"""End-to-end test: runs real reels through the running backend API and prints the results.

Usage:
  BASE_URL=http://localhost:7860 APP_PASSWORD=... python scripts/e2e_test.py <reel link> <reel link>
"""
import json, os, sys, time, urllib.request, urllib.error

BASE = os.getenv("BASE_URL", "http://localhost:7860").rstrip("/")
PW = os.getenv("APP_PASSWORD", "")


def call(path, body=None):
    req = urllib.request.Request(BASE + path, method="POST" if body is not None else "GET",
                                 data=json.dumps(body).encode() if body is not None else None,
                                 headers={"X-App-Password": PW, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        sys.exit(f"HTTP {e.code}: {e.read().decode()[:300]}")


def main(links):
    if len(links) < 2:
        sys.exit("Give 2 reel links.")
    d = call("/api/defaults")
    st = call("/api/status")
    print("backend status:", json.dumps(st))
    job = call("/api/jobs", dict(lines=links, parameters=d["parameters"], settings=d["settings"]))
    print("job", job["id"])
    last = ""
    while True:
        j = call(f"/api/jobs/{job['id']}")
        line = f"{j['status']} {j['done']}/{j['total']} | {j.get('current') or ''} | {j.get('step') or j.get('message')}"
        if line != last:
            print(time.strftime("%H:%M:%S"), line, flush=True)
            last = line
        if j["status"] in ("done", "paused"):
            break
        time.sleep(3)
    print(json.dumps([dict(link=it["original"], status=it["status"], result=it["result"]) for it in j["items"]],
                     ensure_ascii=False, indent=1))
    print("cost_usd:", j["cost_usd"])
    print("temp empty:", str(j["temp_empty"]).lower())
    if j["status"] == "paused":
        print("PAUSED:", j["message"])


if __name__ == "__main__":
    main(sys.argv[1:])
