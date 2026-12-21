"""Excel export: Results, Evidence, Transcripts (Arial 10, bold header)."""
import io
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, Alignment
from openpyxl.utils import get_column_letter

EXTRA = ["Status", "Confidence", "Notes", "Collected on"]


def headers(params):
    names = [p["name"] for p in params if p.get("selected", True)]
    return ["S.No", "Link"] + names + EXTRA, names


def build(params, results):
    hdr, names = headers(params)
    wb = Workbook()
    ws = wb.active
    ws.title = "Results"
    ev = wb.create_sheet("Evidence")
    tr = wb.create_sheet("Transcripts")
    ws.append(hdr)
    ev.append(["S.No", "Parameter", "Value", "Evidence"])
    tr.append(["S.No", "Link", "Transcript"])
    for i, r in enumerate(results, 1):
        vals = r.get("values") or {}
        ws.append([i, r.get("link", "")] + [vals.get(n, "") for n in names]
                  + [r.get("status", ""), r.get("confidence", ""), r.get("notes", ""), r.get("collected_on", "")])
        for row in r.get("evidence") or []:
            ev.append([i] + list(row)[:3])
        tr.append([i, r.get("link", ""), r.get("transcript", "")])
    body, bold = Font(name="Arial", size=10), Font(name="Arial", size=10, bold=True)
    widths = {"Results": None, "Evidence": [6, 30, 40, 90], "Transcripts": [6, 45, 120]}
    for s in wb.worksheets:
        for row in s.iter_rows():
            for c in row:
                c.font = body
                c.alignment = Alignment(wrap_text=True, vertical="top")
        for c in s[1]:
            c.font = bold
        s.freeze_panes = "A2"
        for j in range(1, s.max_column + 1):
            w = widths[s.title][j - 1] if widths[s.title] else (6 if j == 1 else 40 if j == 2 or
                                                                    s.cell(1, j).value in ("Notes", "ADV mentioned") else 20)
            s.column_dimensions[get_column_letter(j)].width = w
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def read_links(data):
    """Links from an uploaded .xlsx: the 'Reel Link' column (any sheet), else any cell containing instagram.com."""
    wb = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    order = (["Data"] if "Data" in wb.sheetnames else []) + [n for n in wb.sheetnames if n != "Data"]
    for name in order:
        rows = list(wb[name].iter_rows(values_only=True))
        if not rows:
            continue
        hdr = [str(h or "").strip().lower() for h in rows[0]]
        if "reel link" in hdr:
            k = hdr.index("reel link")
            return [str(r[k]).strip() for r in rows[1:] if k < len(r) and r[k]]
    out = []
    for name in order:
        for r in wb[name].iter_rows(values_only=True):
            out += [str(v).strip() for v in r if v and "instagram.com" in str(v)]
    return out


def read_parameters(data):
    """Parameters sheet: columns Name, Meaning, Allowed values, Mode (Mode optional, default ai)."""
    from .params import CODE_KEYS
    import re
    wb = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    ws = wb["Parameters"] if "Parameters" in wb.sheetnames else wb.worksheets[0]
    rows = list(ws.iter_rows(values_only=True))
    if not rows:
        raise ValueError("The sheet is empty.")
    hdr = [str(h or "").strip().lower() for h in rows[0]]

    def col(*names):
        return next((hdr.index(n) for n in names if n in hdr), None)
    cn, cm, ca, cmo = col("name", "parameter"), col("meaning", "definition"), \
        col("allowed values", "allowed", "format", "format/allowed values"), col("mode")
    if cn is None:
        raise ValueError("The sheet needs a 'Name' column.")
    out = []
    for r in rows[1:]:
        g = lambda i: (str(r[i]).strip() if i is not None and i < len(r) and r[i] is not None else "")
        name = g(cn)
        if not name:
            continue
        mode = g(cmo).lower() or "ai"
        key = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")
        known = {"length": "length", "angle_of_the_reel": "angle", "product_first_appears_at": "first_appearance",
                 "believability": "believability"}
        key = known.get(key, key)
        if mode not in ("ai", "code", "blank") or (mode == "code" and key not in CODE_KEYS):
            mode = "ai"
        out.append(dict(key=key, name=name, meaning=g(cm), allowed=g(ca), mode=mode,
                        list="adv" in key or "list" in g(ca).lower(), selected=True))
    return out
