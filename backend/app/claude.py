"""Claude API call: transcript + frames + details in, one value/evidence/confidence per parameter out."""
import base64, json
from . import config
from .media import BatchStop, ReelFail
from .params import mmss

SYSTEM = """You analyse one Instagram reel for an influencer-marketing review of Novology skincare products.
You get the parameters to fill (with meaning and allowed values), the known product names, reel details, a timestamped
transcript, comments, and frames labelled with their time in the reel (first 3 s at 2 fps, then 1 per second).

Rules – follow exactly:
- Use ONLY the allowed values when a parameter lists them. Pick exactly one unless it is a list parameter.
- Fill a parameter only from the reel material. Never guess. No evidence = empty value + the reason in evidence.
- Every non-empty value needs evidence: a short transcript quote with mm:ss, a frame time and what is visible,
  an on-screen text quote, the caption, or metadata. Keep each quote under 25 words.
- List parameters: return each item separately with its own timestamped evidence.
- Lyrics are not speech. If the transcript is marked UNRELIABLE, read the burned-in captions / on-screen text in the frames.
- Hinglish, heavy noise or several speakers mean Low confidence; report hinglish_present honestly.
- Confidence per parameter: High (clearly shown/said), Medium (some interpretation), Low (weak evidence).

ALWAYS answer by calling the record_reel_analysis tool exactly once with your full analysis. Do not reply in plain text."""


def _tool(param_names):
    return {
        "name": "record_reel_analysis",
        "description": "Record the analysis of this reel.",
        "input_schema": {
            "type": "object",
            "properties": {
                "parameters": {"type": "array", "items": {"type": "object", "properties": {
                    "name": {"type": "string", "enum": param_names},
                    "value": {"type": "string"},
                    "evidence": {"type": "string"},
                    "confidence": {"type": "string", "enum": ["High", "Medium", "Low"]},
                    "items": {"type": "array", "items": {"type": "object", "properties": {
                        "value": {"type": "string"}, "evidence": {"type": "string"}},
                        "required": ["value", "evidence"]}}},
                    "required": ["name", "value", "evidence", "confidence"]}},
                "product_first_appears_seconds": {"type": ["number", "null"],
                    "description": "Seconds from the start when the Novology product is first seen or spoken (whichever "
                                   "first, ±2 s); null if it never appears."},
                "product_first_appears_evidence": {"type": "string"},
                "hinglish_present": {"type": "boolean"},
                "overall_confidence": {"type": "string", "enum": ["High", "Medium", "Low"]},
                "notes": {"type": "string"},
            },
            "required": ["parameters", "product_first_appears_seconds", "product_first_appears_evidence",
                         "hinglish_present", "overall_confidence", "notes"],
        },
    }


def build_content(ai_params, ctx):
    lines = []
    for p in ai_params:
        kind = "LIST – return one item per advantage/entry" if p.get("list") else "single value"
        lines.append(f"- {p['name']} ({kind})\n  Meaning: {p['meaning']}\n  Allowed: {p['allowed']}")
    tr = "\n".join(f"[{mmss(s['start'])}–{mmss(s['end'])}] {s['text']}" for s in ctx["transcript"]) or "(no speech detected)"
    text = ("PARAMETERS TO FILL (use these exact names):\n" + ("\n".join(lines) or "(none)")
            + "\n\nALSO: give product_first_appears_seconds for the Novology product."
            + "\n\nKNOWN PRODUCT NAMES: " + "; ".join(ctx["products"])
            + "\n\nREEL DETAILS:\n" + json.dumps(ctx["details"], ensure_ascii=False, indent=1)
            + "\n\nTRANSCRIPT" + (" (UNRELIABLE – Hinglish/garbled first pass; this is a forced-English second pass, "
                                  "prefer the on-screen captions)" if ctx["unreliable"] else "") + ":\n" + tr)
    if ctx["comments"] is not None:
        text += f"\n\nCOMMENTS ({ctx['comments_note']}):\n" + "\n".join(f"- {c}" for c in ctx["comments"])
    else:
        text += f"\n\nCOMMENTS: {ctx['comments_note']} Leave 'Comments' empty with this reason."
    text += "\n\nFRAMES FOLLOW."
    content = [{"type": "text", "text": text}]
    for label, path in ctx["frames"]:
        with open(path, "rb") as f:
            data = base64.standard_b64encode(f.read()).decode()
        content.append({"type": "text", "text": f"Frame {label}"})
        content.append({"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": data}})
    return content


def _json_from_text(text):
    """If the model replied with the JSON in text instead of calling the tool, use it."""
    if not text:
        return None
    a, b = text.find("{"), text.rfind("}")
    if a < 0 or b <= a:
        return None
    try:
        d = json.loads(text[a:b + 1])
    except ValueError:
        return None
    return d if isinstance(d, dict) and "parameters" in d else None


def _mock(ai_params, ctx):
    """TESTING ONLY (MOCK_CLAUDE=1): a fixed answer so the rest of the pipeline can be tested without a key."""
    return ({"parameters": [{"name": p["name"], "value": "", "evidence": "MOCK MODE – Claude not called",
                             "confidence": "Low"} for p in ai_params],
             "product_first_appears_seconds": None, "product_first_appears_evidence": "MOCK MODE",
             "hinglish_present": False, "overall_confidence": "Low", "notes": "MOCK MODE – Claude not called"},
            dict(model="mock", input_tokens=0, output_tokens=0, cost_usd=0.0))


def analyse(ai_params, ctx):
    if config.MOCK_CLAUDE():
        return _mock(ai_params, ctx)
    key = config.ANTHROPIC_API_KEY()
    if not key:
        raise BatchStop("API key missing – add ANTHROPIC_API_KEY in the Space secrets, restart the Space, then click Resume.")
    import anthropic
    client = anthropic.Anthropic(api_key=key, max_retries=3, timeout=300)
    model = config.CLAUDE_MODEL()
    tool = _tool([p["name"] for p in ai_params] or ["(none)"])
    messages = [{"role": "user", "content": build_content(ai_params, ctx)}]
    usage_in = usage_out = 0
    block = None
    try:
        # Newer Claude models reject forced tool use (tool_choice "tool"/"any"), so use "auto" and tell
        # the model in the prompt to call the tool; if it answers in text instead, ask once more.
        for attempt in range(2):
            r = client.messages.create(model=model, max_tokens=8000, system=SYSTEM, tools=[tool],
                                       tool_choice={"type": "auto"}, messages=messages)
            usage_in += r.usage.input_tokens
            usage_out += r.usage.output_tokens
            block = next((b for b in r.content if b.type == "tool_use"), None)
            if block is not None:
                break
            text = "".join(getattr(b, "text", "") for b in r.content).strip()
            parsed = _json_from_text(text)
            if parsed is not None:
                block = parsed
                break
            messages = messages + [
                {"role": "assistant", "content": text or "(no answer)"},
                {"role": "user", "content": "Please call the record_reel_analysis tool now with your complete analysis."}]
    except anthropic.AuthenticationError:
        raise BatchStop("API key rejected – check ANTHROPIC_API_KEY in the Space secrets.")
    except anthropic.PermissionDeniedError:
        raise BatchStop("Claude API refused the request – check the key's access to this model.")
    except anthropic.NotFoundError:
        raise BatchStop(f"Model '{model}' not found – fix CLAUDE_MODEL in the Space secrets.")
    except anthropic.RateLimitError:
        raise BatchStop("Claude API rate or spend limit reached – wait or check billing, then click Resume.")
    except anthropic.BadRequestError as e:
        if "credit" in str(e).lower() or "billing" in str(e).lower():
            raise BatchStop("Claude API account has no credit – add credit in the Claude Console, then click Resume.")
        raise ReelFail("Claude API rejected this reel's request: " + str(e)[:160])
    except anthropic.APIConnectionError:
        raise BatchStop("The backend can't reach the Claude API – click Resume to try again.")
    except anthropic.APIStatusError as e:
        raise ReelFail(f"Claude API error ({e.status_code}) – use Retry failed later.")
    if block is None:
        raise ReelFail("Claude returned no structured answer – use Retry failed.")
    answer = block if isinstance(block, dict) else block.input
    cost = usage_in / 1e6 * config.PRICE_IN() + usage_out / 1e6 * config.PRICE_OUT()
    return answer, dict(model=model, input_tokens=usage_in, output_tokens=usage_out, cost_usd=round(cost, 4))
