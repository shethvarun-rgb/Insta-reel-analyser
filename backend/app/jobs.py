"""Job storage (SQLite) and the single background worker that processes ONE reel at a time."""
import json, random, sqlite3, threading, time, uuid, datetime, logging
from . import config

log = logging.getLogger("jobs")
DB = config.DATA_DIR / "jobs.db"
_lock = threading.Lock()
_wake = threading.Event()


def _conn():
    c = sqlite3.connect(DB, check_same_thread=False)
    c.row_factory = sqlite3.Row
    return c


def init():
    with _lock, _conn() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY, created TEXT, status TEXT, message TEXT,
            parameters TEXT, settings TEXT);
        CREATE TABLE IF NOT EXISTS items(job_id TEXT, idx INTEGER, shortcode TEXT, url TEXT, original TEXT,
            status TEXT, step TEXT, result TEXT, PRIMARY KEY(job_id, idx));
        """)
        # a restart while running: put the interrupted reel back to Pending
        c.execute("UPDATE items SET status='Pending', step='' WHERE status='Running'")
        c.execute("UPDATE jobs SET status='queued' WHERE status='running'")


def create_job(items, parameters, settings):
    jid = uuid.uuid4().hex[:12]
    now = datetime.datetime.utcnow().isoformat(timespec="seconds") + "Z"
    with _lock, _conn() as c:
        c.execute("INSERT INTO jobs VALUES(?,?,?,?,?,?)",
                  (jid, now, "queued", "", json.dumps(parameters), json.dumps(settings)))
        for i, it in enumerate(items):
            c.execute("INSERT INTO items VALUES(?,?,?,?,?,?,?,?)",
                      (jid, i, it["shortcode"], it["url"], it["original"], "Pending", "", None))
    _wake.set()
    return jid


def get_job(jid):
    with _lock, _conn() as c:
        j = c.execute("SELECT * FROM jobs WHERE id=?", (jid,)).fetchone()
        if not j:
            return None
        items = [dict(r) for r in c.execute("SELECT * FROM items WHERE job_id=? ORDER BY idx", (jid,))]
    for it in items:
        it["result"] = json.loads(it["result"]) if it["result"] else None
    done = sum(it["status"] not in ("Pending", "Running") for it in items)
    running = next((it for it in items if it["status"] == "Running"), None)
    cost = round(sum((it["result"] or {}).get("cost_usd", 0) for it in items), 4)
    return dict(id=j["id"], created=j["created"], status=j["status"], message=j["message"],
                total=len(items), done=done, current=(running or {}).get("original"),
                current_index=(running["idx"] + 1) if running else None, step=(running or {}).get("step", ""),
                cost_usd=cost, temp_empty=config.temp_is_empty(), items=items,
                mock=config.MOCK_CLAUDE())


def set_job(jid, status, message=""):
    with _lock, _conn() as c:
        c.execute("UPDATE jobs SET status=?, message=? WHERE id=?", (status, message, jid))
    if status == "queued":
        _wake.set()


def retry_failed(jid):
    with _lock, _conn() as c:
        n = c.execute("UPDATE items SET status='Pending', step='', result=NULL WHERE job_id=? AND status='Failed'",
                      (jid,)).rowcount
    set_job(jid, "queued")
    return n


def _set_item(jid, idx, **kw):
    sets = ", ".join(f"{k}=?" for k in kw)
    vals = [json.dumps(v, ensure_ascii=False) if k == "result" else v for k, v in kw.items()]
    with _lock, _conn() as c:
        c.execute(f"UPDATE items SET {sets} WHERE job_id=? AND idx=?", (*vals, jid, idx))


def _next():
    with _lock, _conn() as c:
        row = c.execute("""SELECT i.job_id, i.idx, i.shortcode, i.url, i.original, j.parameters, j.settings
                           FROM items i JOIN jobs j ON j.id=i.job_id
                           WHERE j.status IN ('queued','running') AND i.status='Pending'
                           ORDER BY j.created, i.idx LIMIT 1""").fetchone()
        if row is None:
            # finish jobs that have nothing left
            c.execute("""UPDATE jobs SET status='done' WHERE status IN ('queued','running') AND id NOT IN
                         (SELECT job_id FROM items WHERE status IN ('Pending','Running'))""")
        return dict(row) if row else None


def worker():
    from .pipeline import process, BatchStop
    init()
    while True:
        job = _next()
        if not job:
            _wake.wait(timeout=5)
            _wake.clear()
            continue
        jid, idx = job["job_id"], job["idx"]
        set_job(jid, "running")
        _set_item(jid, idx, status="Running", step="Starting")
        try:
            res = process(job, json.loads(job["parameters"]), json.loads(job["settings"]),
                          step=lambda s: _set_item(jid, idx, step=s))
            _set_item(jid, idx, status=res["status"], step="", result=res)
        except BatchStop as e:  # Instagram rate limit, missing key, etc.: stop the batch, keep Pending
            _set_item(jid, idx, status="Pending", step="")
            set_job(jid, "paused", str(e))
            continue
        except Exception as e:  # never let one reel kill the worker
            log.exception("unexpected")
            _set_item(jid, idx, status="Failed", step="",
                      result=dict(status="Failed", link=job["original"], values={}, evidence=[], transcript="",
                                  notes=f"Unexpected error: {type(e).__name__}", confidence="", cost_usd=0))
        # random wait before the next reel, only if more work is queued
        if _next():
            w = random.uniform(5, 10)
            with _lock, _conn() as c:
                c.execute("UPDATE jobs SET message=? WHERE id=? AND status='running'",
                          (f"Waiting {w:.0f} s before the next reel", jid))
            time.sleep(w)
            with _lock, _conn() as c:
                c.execute("UPDATE jobs SET message='' WHERE id=? AND status='running'", (jid,))


def start():
    t = threading.Thread(target=worker, daemon=True, name="reel-worker")
    t.start()
    return t
