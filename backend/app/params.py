"""Default parameters, default settings, link parsing and the code-computed rules."""
import re

# mode: "ai" = Claude decides with evidence | "code" = computed in code | "blank" = always left blank
# key: stable id. Code parameters only work with these keys: length, angle, first_appearance, believability.
DEFAULT_PARAMETERS = [
    dict(key="product", name="Product", mode="ai", list=False,
         allowed="One name from the Known Products list, or 'Not identifiable'",
         meaning="The Novology product being talked about or shown in the reel."),
    dict(key="messaging_theme", name="Messaging theme", mode="ai", list=False,
         allowed="One phrase, max 12 words",
         meaning="The main theme or claim of the reel."),
    dict(key="length", name="Length", mode="code", list=False,
         allowed="<30 / 30-45 / 45-60 / >60",
         meaning="Video duration in seconds, bucketed: <30 (L < 30), 30-45 (30 ≤ L < 45), 45-60 (45 ≤ L ≤ 60), >60 (L > 60)."),
    dict(key="angle", name="Angle of the reel", mode="code", list=False,
         allowed="Single cut / Multi cut",
         meaning="From scene detection: 0 cuts = Single cut, otherwise Multi cut (cut count in evidence)."),
    dict(key="hook_type", name="Hook type in the first 3 seconds", mode="ai", list=False,
         allowed="Before–After Transformation / Personal Acne Struggle / Problem Identification / Product Comparison / "
                 "Product Discovery & Review / Multi-Brand / Competitive / Educational / Informational",
         meaning="What the first 3 seconds do, judged from speech, on-screen text and visuals. Pick exactly one."),
    dict(key="first_appearance", name="Product first appears at", mode="code", list=False,
         allowed="<10 / 10-20 / 20-30 / >30",
         meaning="Seconds until the product is first seen or spoken, whichever is first (±2 s). The AI finds the exact "
                 "time; code buckets it: <10 (t < 10), 10-20 (10 ≤ t < 20), 20-30 (20 ≤ t ≤ 30), >30 (t > 30)."),
    dict(key="visual_proof", name="Visual Proof shown", mode="ai", list=False,
         allowed="Yes / No",
         meaning="Yes if any before/after, on-skin demo, test or experiment, ingredient close-up or claim card is shown."),
    dict(key="adv", name="ADV mentioned", mode="ai", list=True,
         allowed="Semicolon list of short phrases",
         meaning="EVERY product advantage the influencer says or shows on screen, each with its own timestamp."),
    dict(key="cta", name="CTA", mode="ai", list=False,
         allowed="Yes / No",
         meaning="Yes if the reel or caption asks viewers to act (link in bio, code, buy, comment/DM, follow/save). "
                 "Quote it in evidence."),
    dict(key="broad_theme", name="Broad Theme", mode="ai", list=False,
         allowed="Acne / Under-eye / Pigmentation / Sun protection / Anti-ageing / General skincare / Other",
         meaning="The overall skin concern of the reel."),
    dict(key="application", name="Product Application", mode="ai", list=False,
         allowed="Yes / No",
         meaning="Yes only if the person is actually washing their face with the product or applying it on skin in the reel."),
    dict(key="believability", name="Believability", mode="code", list=False,
         allowed="Many collabs / Some collabs / Only this",
         meaning="From the creator's last 30 posts: number of skincare/beauty collabs. ≥ 'many' threshold = Many collabs; "
                 "≥ 'some' threshold = Some collabs; otherwise Only this. Blank + reason if the profile can't be read."),
    dict(key="authenticity", name="Authenticity", mode="ai", list=False,
         allowed="Yes / No",
         meaning="Yes if the creator visibly has pimples/acne in the frames, or clearly shows their own acne "
                 "(before/after of their own skin). Evidence = frame times."),
    dict(key="comments", name="Comments", mode="ai", list=False,
         allowed="Genuine / Mixed / Mostly paid-spam",
         meaning="Judge up to 50 comments. Paid/spam = emoji-only, generic praise, repeated keyword replies such as "
                 "'Link', bot/promo links, many near-identical comments. Give counts in evidence."),
]
for p in DEFAULT_PARAMETERS:
    p["selected"] = True

CODE_KEYS = {"length", "angle", "first_appearance", "believability"}

DEFAULT_SETTINGS = dict(
    believability_many=5,
    believability_some=2,
    min_comments=8,
    known_products=["Acne Cleanser", "Acne Spot Corrector Gel", "Combo - Cleanser + Spot Corrector", "Spot Corrector",
                    "Pro Lift Serum", "Pro Lift Under Eye Cream", "Ultra Light Gel Sunscreen", "Biphasic Serum",
                    "Tinted Sunscreen", "Pigmentation Serum"],
    # used by the profile check: a tagged/mentioned account or sponsor matching any of these counts as skincare/beauty
    skincare_brands=["novology", "minimalist", "thedermaco", "deconstruct", "foxtale", "plum", "mamaearth", "cetaphil",
                     "cerave", "simple", "neutrogena", "lakme", "nykaa", "dotandkey", "aqualogica", "re'equil", "reequil",
                     "dermatouch", "bioderma", "laroche", "larocheposay", "garnier", "loreal", "ponds", "nivea",
                     "vaseline", "olay", "clinique", "innisfree", "cosrx", "beautyofjoseon", "skin1004", "conscious",
                     "chemistry", "pilgrim", "wishcare", "derma", "skin", "beauty", "cosmetic", "makeup", "serum",
                     "sunscreen", "spf"],
)

LINK_RE = re.compile(r"(?:https?://)?(?:www\.|m\.)?instagram\.com/(?:[\w.]+/)?(reels?|p|tv)/([\w-]+)", re.I)


def parse_link(text):
    """Return (shortcode, canonical_url) or None."""
    m = LINK_RE.search((text or "").strip())
    if not m:
        return None
    kind = "reel" if m.group(1).lower().startswith("reel") else m.group(1).lower()
    return m.group(2), f"https://www.instagram.com/{kind}/{m.group(2)}/"


def parse_links(lines):
    """Validate and de-duplicate by shortcode. Returns (items, invalid, duplicates)."""
    items, invalid, dup, seen = [], [], 0, set()
    for raw in lines:
        raw = (raw or "").strip()
        if not raw:
            continue
        p = parse_link(raw)
        if not p:
            invalid.append(raw)
            continue
        if p[0] in seen:
            dup += 1
            continue
        seen.add(p[0])
        items.append(dict(shortcode=p[0], url=p[1], original=raw))
    return items, invalid, dup


def length_bucket(seconds):
    if seconds is None:
        return ""
    if seconds < 30:
        return "<30"
    if seconds < 45:
        return "30-45"
    if seconds <= 60:
        return "45-60"
    return ">60"


def first_appearance_bucket(seconds):
    if seconds is None:
        return ""
    if seconds < 10:
        return "<10"
    if seconds < 20:
        return "10-20"
    if seconds <= 30:
        return "20-30"
    return ">30"


def angle_from_cuts(cuts):
    if cuts is None:
        return ""
    return "Single cut" if len(cuts) == 0 else "Multi cut"


def believability_from_count(count, many=5, some=2):
    if count is None:
        return ""
    if count >= many:
        return "Many collabs"
    if count >= some:
        return "Some collabs"
    return "Only this"


def mmss(t):
    return f"{int(t) // 60:02d}:{int(t) % 60:02d}"
