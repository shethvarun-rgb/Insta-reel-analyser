"""One reel through the full pipeline. All media is deleted in `finally`."""
import datetime, shutil, uuid
from . import config, media, profile, claude
from .media import ReelFail, BatchStop  # noqa: F401  (BatchStop re-exported for the worker)
from .params import (CODE_KEYS, length_bucket, first_appearance_bucket, angle_from_cuts, believability_from_count,
                     mmss)


def _blank_result(job, status, notes):
    return dict(status=status, link=job["original"], shortcode=job["shortcode"], values={}, evidence=[],
                transcript="", confidence="", notes=notes, cost_usd=0.0, tokens=0,
                collected_on=datetime.date.today().isoformat())


def process(job, params, settings, step=lambda s: None):
    selected = [p for p in params if p.get("selected", True)]
    tmp = config.TEMP_DIR / f"{job['shortcode']}-{uuid.uuid4().hex[:6]}"
    tmp.mkdir(parents=True)
    notes = []
    try:
        step("Downloading reel")
        try:
            video, info = media.download(job["url"], str(tmp))
        except ReelFail as e:
            return _blank_result(job, e.status, str(e))
        duration = float(info["duration"])

        step("Extracting frames and audio")
        frames = media.frames(video, str(tmp), duration)
        cuts = media.cuts(video)
        a = media.audio(video)

        step("Transcribing")
        segs, lang, unreliable = media.transcribe(a)
        if unreliable:
            notes.append("Transcript first pass was garbled (Hinglish/several speakers): used a forced-English second "
                         "pass and the on-screen captions.")

        # comments (judged only when enough were fetched)
        com = [c.get("text", "").strip() for c in (info.get("comments") or []) if c.get("text")][:50]
        total = info.get("comment_count") or len(com)
        if len(com) >= int(settings.get("min_comments", 8)):
            comments, cnote = com, f"{len(com)} of {total} comments fetched"
        else:
            comments = None
            cnote = (f"Only {len(com)} of {total} comments could be fetched – too few to judge." if total
                     else "No comments on this reel.")

        username = info.get("channel") or info.get("uploader_id") or ""
        sel_keys = {p["key"] for p in selected if p["mode"] != "blank"}
        prof = None
        if "believability" in sel_keys:
            step("Checking the creator's profile")
            prof = profile.check(username, job["shortcode"], settings, str(tmp))

        ai_params = [p for p in selected if p["mode"] == "ai"]
        analysis, usage = {}, dict(model="", input_tokens=0, output_tokens=0, cost_usd=0.0)
        if ai_params or "first_appearance" in sel_keys:
            step("Analysing with Claude")
            details = dict(creator=info.get("uploader"), username=username, caption=info.get("description"),
                           duration_s=round(duration, 1), cut_count=None if cuts is None else len(cuts),
                           cut_times_s=cuts, likes=info.get("like_count"), comment_count=total,
                           detected_language=lang)
            try:
                analysis, usage = claude.analyse(ai_params, dict(
                    details=details, transcript=segs, unreliable=unreliable, frames=frames, comments=comments,
                    comments_note=cnote, products=settings.get("known_products", [])))
            except ReelFail as e:
                r = _blank_result(job, "Failed", str(e))
                return r

        # ---------- assemble ----------
        values, evidence, missing = {}, [], []
        got = {x["name"].strip().lower(): x for x in analysis.get("parameters", [])}

        def add(name, value, ev):
            values[name] = value
            evidence.append([name, value, ev if value != "" else "BLANK – " + ev])
            if value == "":
                missing.append(name)

        for p in selected:
            n, k = p["name"], p["key"]
            if p["mode"] == "blank":
                values[n] = ""
                continue
            if p["mode"] == "code" and k in CODE_KEYS:
                if k == "length":
                    add(n, length_bucket(duration), f"Duration {duration:.1f} s")
                elif k == "angle":
                    add(n, angle_from_cuts(cuts), "Scene detection not available" if cuts is None else
                        f"{len(cuts)} cut(s)" + (": " + ", ".join(mmss(c) for c in cuts[:20]) if cuts else ""))
                elif k == "first_appearance":
                    t = analysis.get("product_first_appears_seconds")
                    ev = analysis.get("product_first_appears_evidence", "")
                    add(n, first_appearance_bucket(t), (f"First at {mmss(t)} – " + ev) if t is not None
                        else (ev or "Product never appears / not found"))
                elif k == "believability":
                    if prof["count"] is None:
                        add(n, "", prof["reason"])
                    else:
                        add(n, believability_from_count(prof["count"], int(settings.get("believability_many", 5)),
                                                        int(settings.get("believability_some", 2))),
                            f"{prof['count']} skincare/beauty collab post(s) in the last {prof['checked']} posts"
                            + (f"; brands: {', '.join(prof['brands'])}" if prof["brands"] else ""))
                continue
            if p["mode"] == "code":
                add(n, "", "No code rule exists for this parameter – set its mode to 'ai'")
                continue
            x = got.get(n.lower())
            if not x:
                add(n, "", "Not returned by Claude")
                continue
            conf = x.get("confidence", "")
            if p.get("list") and x.get("items"):
                items = [i for i in x["items"] if i.get("value", "").strip()]
                values[n] = "; ".join(i["value"].strip() for i in items)
                for i in items:
                    evidence.append([n, i["value"].strip(), i.get("evidence", "")])
                if not items:
                    missing.append(n)
            else:
                v = (x.get("value") or "").strip()
                add(n, v, (f"Confidence {conf}. " if v and conf else "") + x.get("evidence", ""))

        conf = analysis.get("overall_confidence", "Medium" if analysis else "")
        if analysis.get("hinglish_present") or lang == "hi" or unreliable:
            conf = "Low"
            notes.append("Low confidence: Hinglish / unreliable speech.")
        if analysis.get("notes"):
            notes.append(analysis["notes"])
        if missing:
            notes.append("Blank: " + ", ".join(missing) + " (reasons in Evidence).")
        transcript = (f"[faster-whisper {config.WHISPER_MODEL()}, language {lang}"
                      + (", UNRELIABLE – forced-English second pass" if unreliable else "") + "]\n"
                      + ("\n".join(f"[{mmss(s['start'])}–{mmss(s['end'])}] {s['text']}" for s in segs)
                         or "(no speech detected)"))
        return dict(status="Complete" if not missing else "Partial", link=job["original"], shortcode=job["shortcode"],
                    values=values, evidence=evidence, transcript=transcript, confidence=conf,
                    notes=" ".join(notes), cost_usd=usage["cost_usd"],
                    tokens=usage["input_tokens"] + usage["output_tokens"], model=usage["model"],
                    collected_on=datetime.date.today().isoformat())
    finally:
        shutil.rmtree(tmp, ignore_errors=True)  # delete ALL media for this reel
