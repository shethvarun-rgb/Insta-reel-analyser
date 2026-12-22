"""Download (yt-dlp), frames + audio (ffmpeg), cut detection (PySceneDetect), transcript (faster-whisper)."""
import glob, os, re, shutil, subprocess
import numpy as np
from . import config

MAX_TIMED_FRAMES = 90  # Claude accepts up to 100 images per request; 90 timed + up to 8 hook frames


class ReelFail(Exception):
    """This reel can't be processed. status: 'Failed' or 'Not a reel'."""
    def __init__(self, msg, status="Failed"):
        super().__init__(msg)
        self.status = status


class BatchStop(Exception):
    """Stop the whole batch (keep remaining links Pending)."""


def ffmpeg():
    exe = shutil.which("ffmpeg")
    if not exe:
        raise BatchStop("ffmpeg is not installed on the backend – rebuild the Space.")
    return exe


def write_cookies(tmp):
    txt = config.INSTAGRAM_COOKIES()
    if not txt.strip():
        return None
    path = os.path.join(tmp, "cookies.txt")
    if not txt.lstrip().startswith("# Netscape"):
        txt = "# Netscape HTTP Cookie File\n" + txt
    with open(path, "w") as f:
        f.write(txt.replace("\\n", "\n") if "\n" not in txt.strip() else txt)
    os.chmod(path, 0o600)
    return path


def _explain(msg, have_cookies):
    import logging, re as _re
    # one short, cookie-free line of the real error for the message and the Space logs
    detail = _re.sub(r"\s+", " ", (msg.strip().splitlines() or [""])[-1]).replace("ERROR: ", "")[:180]
    logging.getLogger("media").warning("yt-dlp error: %s", detail)
    m = msg.lower()
    if "429" in m or "too many requests" in m or "rate-limit" in m or "rate limit" in m:
        raise BatchStop("Instagram is limiting downloads – wait ~10 minutes and click Resume. (Detail: " + detail + ")")
    if ("login" in m or "cookies" in m) and have_cookies and "private" not in m:
        raise BatchStop("Instagram cookies expired – paste new cookies in the Space secrets (INSTAGRAM_COOKIES), "
                        "restart the Space, then click Resume.")
    if "private" in m:
        raise ReelFail("This reel is private – it can't be opened.")
    if "login" in m:
        raise ReelFail("Instagram asked for a login to open this reel – add INSTAGRAM_COOKIES, or the reel is private/removed.")
    if "404" in m or "not found" in m or "unavailable" in m or "removed" in m or "deleted" in m:
        raise ReelFail("This reel was deleted or is unavailable.")
    if any(w in m for w in NETWORK_WORDS):
        raise BatchStop("The backend couldn't connect to Instagram (often a temporary Instagram slowdown) – wait "
                        "5–10 minutes, then click Resume. (Detail: " + detail + ")")
    raise ReelFail("Download failed: " + msg.strip().splitlines()[-1][:200])


NETWORK_WORDS = ("timed out", "timeout", "unable to connect", "connection reset", "connection aborted",
                 "remote end closed", "temporarily unavailable", "failed to resolve", "network is unreachable")


def download(url, tmp):
    import time, yt_dlp
    cookies = write_cookies(tmp)
    opts = dict(outtmpl=os.path.join(tmp, "v.%(ext)s"), format="bv*+ba/b", merge_output_format="mp4",
                getcomments=True, quiet=True, no_warnings=True, noprogress=True, ffmpeg_location=ffmpeg(),
                extractor_args={"instagram": {"comment_count": ["50"]}},
                socket_timeout=int(config.env("INSTAGRAM_TIMEOUT", "60") or 60), retries=3, extractor_retries=3)
    if cookies:
        opts["cookiefile"] = cookies
    if config.env("INSTAGRAM_PROXY"):
        opts["proxy"] = config.env("INSTAGRAM_PROXY")
    try:
        # Instagram often slows cloud servers down instead of refusing them: retry slow/dropped
        # connections a few times (with growing pauses) before pausing the whole batch.
        for attempt in range(4):
            try:
                with yt_dlp.YoutubeDL(opts) as y:
                    info = y.extract_info(url, download=True)
                break
            except yt_dlp.utils.DownloadError as e:
                if attempt < 3 and any(w in str(e).lower() for w in NETWORK_WORDS):
                    for f in glob.glob(os.path.join(tmp, "v.*")):
                        os.remove(f)
                    time.sleep(30 * (attempt + 1))
                    continue
                _explain(str(e), bool(cookies))
    finally:
        if cookies and os.path.exists(cookies):
            os.remove(cookies)
    if info.get("_type") == "playlist" or info.get("entries"):
        raise ReelFail("This is a carousel post, not a reel.", status="Not a reel")
    fmts = info.get("formats") or []
    has_video = any((f.get("vcodec") or "none") != "none" for f in fmts) or (info.get("vcodec") or "none") != "none"
    vids = [f for f in glob.glob(os.path.join(tmp, "v.*")) if f.endswith((".mp4", ".mkv", ".webm", ".mov"))]
    if not vids:
        if fmts and not has_video:
            raise ReelFail("This post is a photo, not a reel.", status="Not a reel")
        raise ReelFail("Instagram sent the post details but no video – it may be limiting downloads. Use Retry failed later.")
    if not info.get("duration"):
        info["duration"] = probe_duration(vids[0])
    if not info.get("duration"):
        raise ReelFail("Couldn't read the video's length – the download may be broken.")
    return vids[0], info


def probe_duration(video):
    out = subprocess.run([ffmpeg(), "-i", video], capture_output=True, text=True).stderr
    m = re.search(r"Duration: (\d+):(\d+):(\d+\.?\d*)", out)
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3)) if m else None


def frames(video, tmp, duration):
    """Returns [(label, path)]: hook frames (first 3 s at 2 fps) then 1 fps frames (evenly thinned past 90)."""
    fd = os.path.join(tmp, "frames")
    os.makedirs(fd)
    subprocess.run([ffmpeg(), "-v", "error", "-i", video, "-vf", "fps=1,scale=360:-2", "-q:v", "5",
                    os.path.join(fd, "f_%04d.jpg")], capture_output=True)
    subprocess.run([ffmpeg(), "-v", "error", "-t", "3.5", "-i", video, "-vf", "fps=2,scale=360:-2", "-q:v", "5",
                    os.path.join(fd, "h_%02d.jpg")], capture_output=True)
    out = [(f"hook {i * 0.5:.1f}s", p) for i, p in enumerate(sorted(glob.glob(os.path.join(fd, "h_*.jpg"))))][:8]
    timed = sorted(glob.glob(os.path.join(fd, "f_*.jpg")))
    idx = list(range(len(timed)))
    if len(idx) > MAX_TIMED_FRAMES:
        step = len(idx) / MAX_TIMED_FRAMES
        idx = sorted({int(i * step) for i in range(MAX_TIMED_FRAMES)})
    out += [(f"{i // 60:02d}:{i % 60:02d}", timed[i]) for i in idx]
    if not timed:
        raise ReelFail("Couldn't read any frames from the video.")
    return out


def cuts(video):
    try:
        from scenedetect import detect, AdaptiveDetector
        scenes = detect(video, AdaptiveDetector(), show_progress=False)
        return [round(s[0].get_seconds(), 1) for s in scenes[1:]]
    except Exception:
        return None


def audio(video):
    pcm = subprocess.run([ffmpeg(), "-v", "error", "-i", video, "-f", "s16le", "-ac", "1", "-ar", "16000", "-"],
                         capture_output=True).stdout
    return np.frombuffer(pcm, np.int16).astype(np.float32) / 32768.0


_MODELS = {}


def whisper():
    from faster_whisper import WhisperModel
    name = config.WHISPER_MODEL()
    if name not in _MODELS:
        _MODELS[name] = WhisperModel(name, device="cpu", compute_type="int8")
    return _MODELS[name]


def transcribe(a):
    """Returns (segments, language, unreliable). Pilot rule: garbled first pass → forced-English second pass."""
    if len(a) < 1600:
        return [], None, False
    m = whisper()
    segs, inf = m.transcribe(a, vad_filter=True, beam_size=5)
    segs = [dict(start=s.start, end=s.end, text=s.text.strip(), logprob=s.avg_logprob) for s in segs]
    tot = sum(s["end"] - s["start"] for s in segs)
    avg = sum(s["logprob"] * (s["end"] - s["start"]) for s in segs) / tot if tot else 0.0
    if segs and avg < -1.0:
        s2, _ = m.transcribe(a, language="en", vad_filter=True, beam_size=5,
                             initial_prompt="Hinglish conversation about skincare.")
        return [dict(start=s.start, end=s.end, text=s.text.strip(), logprob=s.avg_logprob) for s in s2], inf.language, True
    return segs, inf.language, False
