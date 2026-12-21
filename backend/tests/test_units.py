import io, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from openpyxl import Workbook, load_workbook
from app.params import (parse_link, parse_links, length_bucket, first_appearance_bucket, angle_from_cuts,
                        believability_from_count, DEFAULT_PARAMETERS)
from app import excel


def test_parse_link_variants():
    assert parse_link("https://www.instagram.com/reel/DX1qQOUzfKj/?igsh=abc") == \
        ("DX1qQOUzfKj", "https://www.instagram.com/reel/DX1qQOUzfKj/")
    assert parse_link("instagram.com/p/DW3szgfuMEQ")[0] == "DW3szgfuMEQ"  # scheme optional
    assert parse_link("https://instagram.com/reels/AbC_-1/")[1] == "https://www.instagram.com/reel/AbC_-1/"
    assert parse_link("https://www.instagram.com/someuser/p/XYZ123/")[0] == "XYZ123"
    assert parse_link("https://www.youtube.com/watch?v=1") is None


def test_parse_links_dedupe_and_invalid():
    items, invalid, dup = parse_links([
        "https://www.instagram.com/reel/AAA/?igsh=1", "https://www.instagram.com/reel/AAA/",
        "https://www.instagram.com/p/BBB/", "not a link", ""])
    assert [i["shortcode"] for i in items] == ["AAA", "BBB"]
    assert invalid == ["not a link"] and dup == 1


def test_length_buckets():
    assert [length_bucket(x) for x in (0, 29.9, 30, 44.9, 45, 60, 60.1, None)] == \
        ["<30", "<30", "30-45", "30-45", "45-60", "45-60", ">60", ""]


def test_first_appearance_buckets():
    assert [first_appearance_bucket(x) for x in (0, 9.9, 10, 19.9, 20, 30, 30.1, None)] == \
        ["<10", "<10", "10-20", "10-20", "20-30", "20-30", ">30", ""]


def test_angle():
    assert angle_from_cuts([]) == "Single cut"
    assert angle_from_cuts([1.2, 5.0]) == "Multi cut"
    assert angle_from_cuts(None) == ""


def test_believability_thresholds():
    assert [believability_from_count(c) for c in (0, 1, 2, 4, 5, 12, None)] == \
        ["Only this", "Only this", "Some collabs", "Some collabs", "Many collabs", "Many collabs", ""]
    assert believability_from_count(3, many=3, some=1) == "Many collabs"


def test_excel_tabs_and_headers():
    params = [dict(p) for p in DEFAULT_PARAMETERS]
    params[1]["selected"] = False  # unticked parameters are left out
    res = [dict(link="https://www.instagram.com/reel/AAA/", status="Complete", confidence="High", notes="",
                collected_on="2026-12-21", values={"Product": "Acne Cleanser", "ADV mentioned": "a; b"},
                evidence=[["ADV mentioned", "a", "00:01 'a'"], ["ADV mentioned", "b", "00:02 'b'"]],
                transcript="[00:00–00:02] hi")]
    wb = load_workbook(io.BytesIO(excel.build(params, res)))
    assert wb.sheetnames == ["Results", "Evidence", "Transcripts"]
    hdr = [c.value for c in wb["Results"][1]]
    assert hdr[:3] == ["S.No", "Link", "Product"] and "Messaging theme" not in hdr
    assert hdr[-4:] == ["Status", "Confidence", "Notes", "Collected on"]
    assert len(hdr) == 2 + 13 + 4
    assert [c.value for c in wb["Evidence"][1]] == ["S.No", "Parameter", "Value", "Evidence"]
    assert wb["Evidence"].max_row == 3  # one row per ADV item
    assert [c.value for c in wb["Transcripts"][1]] == ["S.No", "Link", "Transcript"]
    assert wb["Results"]["A1"].font.name == "Arial" and wb["Results"]["A1"].font.bold


def test_read_links_from_xlsx():
    wb = Workbook(); ws = wb.active; ws.title = "Data"
    ws.append(["Name", "Reel Link"]); ws.append(["x", "https://www.instagram.com/reel/AAA/"])
    buf = io.BytesIO(); wb.save(buf)
    assert excel.read_links(buf.getvalue()) == ["https://www.instagram.com/reel/AAA/"]


def test_read_parameters_xlsx():
    wb = Workbook(); ws = wb.active; ws.title = "Parameters"
    ws.append(["Name", "Meaning", "Allowed values", "Mode"])
    ws.append(["Length", "duration", "<30 / 30-45", "code"])
    ws.append(["Tone", "voice tone", "Calm / Loud", "code"])  # unknown code key -> ai
    buf = io.BytesIO(); wb.save(buf)
    ps = excel.read_parameters(buf.getvalue())
    assert ps[0]["key"] == "length" and ps[0]["mode"] == "code"
    assert ps[1]["mode"] == "ai"
