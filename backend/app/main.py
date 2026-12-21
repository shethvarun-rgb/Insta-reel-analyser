"""FastAPI app. Every /api route except /api/health needs the X-App-Password header."""
import logging, secrets, shutil
from fastapi import FastAPI, Depends, Header, HTTPException, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from pydantic import BaseModel
from . import config, jobs, excel, media
from .params import DEFAULT_PARAMETERS, DEFAULT_SETTINGS, parse_links

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
app = FastAPI(title="Insta Reel Analyser API", version="1.0.0")
origins = [o.strip() for o in config.ALLOWED_ORIGIN().split(",") if o.strip()] or ["*"]
app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=["*"], allow_headers=["*"])


@app.on_event("startup")
def _start():
    jobs.init()
    jobs.start()


def auth(x_app_password: str = Header(default="")):
    pw = config.APP_PASSWORD()
    if not pw:
        raise HTTPException(500, "APP_PASSWORD is not set on the backend – add it in the Space secrets.")
    if not secrets.compare_digest(x_app_password.encode(), pw.encode()):
        raise HTTPException(401, "Wrong password.")


class Login(BaseModel):
    password: str


class Lines(BaseModel):
    lines: list[str]


class JobIn(BaseModel):
    lines: list[str]
    parameters: list[dict]
    settings: dict


class ExcelIn(BaseModel):
    parameters: list[dict]
    results: list[dict]


@app.get("/api/health")
def health():
    return {"ok": True}


@app.post("/api/login")
def login(body: Login):
    auth(body.password)
    return {"ok": True}


@app.get("/api/status", dependencies=[Depends(auth)])
def status():
    return dict(api_key=bool(config.ANTHROPIC_API_KEY()), cookies=bool(config.INSTAGRAM_COOKIES().strip()),
                ffmpeg=bool(shutil.which("ffmpeg")), whisper_model=config.WHISPER_MODEL(),
                whisper_loaded=config.WHISPER_MODEL() in media._MODELS, claude_model=config.CLAUDE_MODEL(),
                mock=config.MOCK_CLAUDE(), temp_empty=config.temp_is_empty())


@app.get("/api/defaults", dependencies=[Depends(auth)])
def defaults():
    return dict(parameters=DEFAULT_PARAMETERS, settings=DEFAULT_SETTINGS)


@app.post("/api/links/parse", dependencies=[Depends(auth)])
def links_parse(body: Lines):
    items, invalid, dup = parse_links(body.lines)
    return dict(items=items, invalid=invalid, duplicates=dup)


@app.post("/api/links/xlsx", dependencies=[Depends(auth)])
async def links_xlsx(file: UploadFile = File(...)):
    try:
        lines = excel.read_links(await file.read())
    except Exception:
        raise HTTPException(400, "Couldn't read that Excel file – is it a .xlsx with a 'Reel Link' column?")
    items, invalid, dup = parse_links(lines)
    return dict(items=items, invalid=invalid, duplicates=dup)


@app.post("/api/parameters/xlsx", dependencies=[Depends(auth)])
async def params_xlsx(file: UploadFile = File(...)):
    try:
        return dict(parameters=excel.read_parameters(await file.read()))
    except ValueError as e:
        raise HTTPException(400, str(e))
    except Exception:
        raise HTTPException(400, "Couldn't read that Excel file.")


@app.post("/api/jobs", dependencies=[Depends(auth)])
def create_job(body: JobIn):
    items, invalid, dup = parse_links(body.lines)
    if not items:
        raise HTTPException(400, "No valid Instagram reel links to run.")
    if not any(p.get("selected", True) for p in body.parameters):
        raise HTTPException(400, "Tick at least one parameter.")
    jid = jobs.create_job(items, body.parameters, {**DEFAULT_SETTINGS, **body.settings})
    return dict(id=jid, invalid=invalid, duplicates=dup)


@app.get("/api/jobs/{jid}", dependencies=[Depends(auth)])
def get_job(jid: str):
    j = jobs.get_job(jid)
    if not j:
        raise HTTPException(404, "This run is no longer on the backend (the Space restarted). "
                                 "Your saved results are safe – run the remaining links again.")
    return j


@app.post("/api/jobs/{jid}/resume", dependencies=[Depends(auth)])
def resume(jid: str):
    if not jobs.get_job(jid):
        raise HTTPException(404, "This run is no longer on the backend.")
    jobs.set_job(jid, "queued")
    return {"ok": True}


@app.post("/api/jobs/{jid}/retry-failed", dependencies=[Depends(auth)])
def retry(jid: str):
    if not jobs.get_job(jid):
        raise HTTPException(404, "This run is no longer on the backend.")
    return {"retried": jobs.retry_failed(jid)}


@app.post("/api/excel", dependencies=[Depends(auth)])
def make_excel(body: ExcelIn):
    data = excel.build(body.parameters, body.results)
    return Response(data, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": 'attachment; filename="Insta Reel Results.xlsx"'})
