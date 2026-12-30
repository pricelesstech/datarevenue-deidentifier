"""Invoices and event orders: every name, street, city and web address below is INVENTED, but
each line has the shape of one that got through version 1.4.0."""
import glob
import json
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(__file__))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))

from deid import documents, rules, web  # noqa: E402
from deid.people import PeopleBook  # noqa: E402
from make_doc_fixtures import pdf  # noqa: E402

INVOICE = """Sample Plate Catering LLC
310 Quarry Rd
Marlowe, TX 76559 USA
2545550100
hello@sampleplate.com
sampleplate.com
INVOICE
BILL TO
Zorbina Quillfeather
INVOICE # 5360
DATE 04/29/2022
Salt/Pepper Shakers at Each Table
Orange Juice, Dr. Pepper, Red Bull
Margarita Machine - (Indoor Bar Only)
Garlic Mashed Potatoes with Brown Gravy
1 TABC Licensed Bartender (Melissa K)
POC: Chanterelle Huxtable// TaVeika
Phone Number: (254)555-0111// 254-555-0112
POC: Yolandria (254) 555-0113
POC: Tindra Oxblood // TJ Farnsworthy
POC: Cressida Mobarak
Event Type: Long Road Tour feat. Zephrane and Andy
Minnow (concert)
Location: MCC, Pinebrook
Delivery Location: Orbit Headquarters, 19 S. 1st Street Pinebrook, TX 76501
618 E 1st Street, Camelot, TX 76520
Delivery Address: 1200 FM 9917, Marlowe, TX 76559
18 Lantern Hollow, Camelot, Texas 76520
Venue: Cedar Retreat Center, Bellweather, TX
BALANCE DUE $0.00"""

GONE = ["zorbina", "quillfeather", "melissa", "chanterelle", "huxtable", "taveika", "yolandria",
        "tindra", "oxblood", "farnsworthy", "tj ", "cressida", "mobarak", "zephrane", "minnow",
        "555", "1st street", "618", "19 s", "fm 9917", "18 lantern", "quarry", "765", "marlowe",
        "camelot", "bellweather", "pinebrook", "sampleplate"]
KEPT = ["Sample Plate Catering LLC", "INVOICE # 5360", "04/29/2022", "Salt/Pepper Shakers",
        "Dr. Pepper", "Margarita Machine", "Brown Gravy", "Orbit Headquarters", "$0.00"]


@pytest.fixture(autouse=True)
def business_mode():
    rules.set_mode(True)
    yield
    rules.set_mode(False)


def clean(text):
    pb = PeopleBook()
    d = documents.Doc("PDF", text)
    documents.learn(d, pb)
    return documents.render(d, pb, set(), True, {}, "x").split("\n\n", 1)[1]


def test_invoice_text():
    out = clean(INVOICE)
    assert not [t for t in GONE if t in out.lower()], out
    assert not [t for t in KEPT if t not in out], out


@pytest.mark.parametrize("line,secret", [
    ("POC: Zorbina", "Zorbina"),
    ("Poc - x\nPOC: ZORBINA QUILL", "QUILL"),
    ("Point of Contact: Zorbina Quill, 254-555-0100", "Quill"),
    ("POC (day of): Zorbina Quill", "Quill"),
    ("POC:\nZorbina Quill\nPhone Number: 254-555-0100", "Quill"),
    ("POC: Zorbina\nQuillfeather\nVenue: Hall", "Quillfeather"),
    ("Attn: Quill, Zorbina", "Zorbina"),
    ("Contact Person: Zorbina O'Quill & DeVonte McQuill", "McQuill"),
    ("Contact: Jos\u00e9 N\u00fa\u00f1ez\nJos\u00e9 will call", "Jos\u00e9"),
    ("POC: Sgt. Zorbina Quill", "Quill"),
    ("POC: Zorbina Hall", "Zorbina"),
    ("Bride: Zorbina Quill\nZorbina's mother pays", "Zorbina"),
    ("Client Name: Zorbina Quill", "Zorbina"),
    ("Call (254)555-0100", "555"),
    ("Call 254 - 555 - 0100", "555"),
    ("at 22 NW 3rd Ave.", "22 NW"),
    ("at 900 Highway 95 North", "900"),
    ("at 45 OAK STREET", "OAK"),
    ("see acme-events.net/menu", "acme"),
])
def test_shapes(line, secret):
    assert secret not in clean(line)


@pytest.mark.parametrize("line", [
    "POC: TBD", "POC: Accounts Payable", "Attn: Front Desk", "Contact: see above",
    "BILL TO\nHoliday Lumber Supply", "BILL TO\nCatholic Diocese of Marlowe",
    "BILL TO\nPrairie Electric Cooperatives", "BILL TO\nMcGrath Company", "POC:\nVenue: Main Hall",
    "28 13.00 364.00\n2 Fresh Fruit Trays\n1 Front Entry Table", "120\" Round Linens (White)",
    "Iced Tea, OR Water", "Service: 4:30-9:30pm", "50 5% deposit\n14 Small Round Tables",
    "7 Layer Bean Dip\n1st Course", "Dinner service at 6:30, 2nd Floor",
])
def test_ordinary_lines_are_untouched(line):
    assert clean(line).strip() == line


def test_street_named_like_a_person_or_doctor():
    out = clean("POC: Zorbina Taylor\n804 Taylor Street, Marlowe, TX 76559\n12 Oak Dr. Temple menu")
    assert "804" not in out and "Taylor" not in out
    assert "Temple menu" in out  # "Dr. Temple" is the end of a street, not a doctor


def test_whole_browser_run(tmp_path, monkeypatch):
    """The path the website uses: a zip with a PDF and a spreadsheet, through to the package."""
    import zipfile

    monkeypatch.setattr(web, "IN_ROOT", str(tmp_path / "in"))
    monkeypatch.setattr(web, "WORK", str(tmp_path / "work"))
    (tmp_path / "in").mkdir()
    (tmp_path / "work").mkdir()
    z = tmp_path / "in" / "Files.zip"
    with zipfile.ZipFile(z, "w") as f:
        f.writestr("Sample 1.pdf", pdf(INVOICE.split("\n") + ["No charge, Ottoline approved"]))
        f.writestr("orders.csv", "Order,Notes\n1,\"POC: Wilhelmine Drax, call before delivery to "
                                 "the loading dock on the north side of the building\"\n")
    web.scan(json.dumps([{"path": str(z), "kind": "archive"}]))
    web.start(json.dumps({"keep_dates": True, "owner": "Ottoline Vex",
                          "actions": {"Notes": "TEXT"}}))
    web.prepare()
    web.make_jobs()
    web.finish()
    web.package_files(json.dumps({"contact": {"company": "Sample Plate"}, "datasets": [{}],
                                  "company": {}}))
    share = tmp_path / "work" / "share"
    text = " ".join(open(p, "rb").read().decode("utf-8", "ignore") for p in
                    glob.glob(str(share / "**" / "*.txt"), recursive=True)).lower()
    assert not [t for t in GONE + ["ottoline"] if t in text]
    cells = " ".join(open(p, encoding="utf-8-sig").read() for p in
                     glob.glob(str(share / "tables" / "*.csv")))
    assert "loading dock" in cells and "Wilhelmine" not in cells and "Drax" not in cells
    excerpts = json.dumps(web.R["summary"]["document_profile"]["excerpts"]).lower()
    assert not [t for t in GONE if t in excerpts]
    with zipfile.ZipFile(glob.glob(str(tmp_path / "work" / "out" / "*.zip"))[0]) as f:
        assert not any("private" in n.lower() or "key" in n.lower() for n in f.namelist())


def test_large_text_is_quick():
    import time

    t = time.time()
    clean(INVOICE * 400)  # about 9,000 invoices' worth of lines is not a normal file
    assert time.time() - t < 30
