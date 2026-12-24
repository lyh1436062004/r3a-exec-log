# coding: utf-8
"""Verify the revised presentation against WPS exports and produce an editable single-slide copy."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import re
import unicodedata
import zipfile

import fitz
from lxml import etree as ET
from pptx import Presentation


def clean(text):
    return re.sub(r'\s+', '', unicodedata.normalize("NFKC", text))


src = Path("source.pptx")
dst = Path("ready.pptx")
cfg = json.loads(Path("page8.json").read_text(encoding="utf-8-sig"))
with zipfile.ZipFile(src) as a, zipfile.ZipFile(dst) as b:
    assert not b.testzip() and a.namelist() == b.namelist()
    changed = [n for n in b.namelist() if b.read(n) != a.read(n)]
    assert set(changed) == {"ppt/slides/slide8.xml", "ppt/notesSlides/notesSlide8.xml"}
    for n in b.namelist():
        if n.endswith((".xml", ".rels")):
            ET.fromstring(b.read(n))

prs = Presentation(dst)
pg = prs.slides[7]
original = fitz.open("source.pdf")
doc = fitz.open("ready.pdf")
assert len(original) == len(doc) == len(prs.slides) == 19
different = [i + 1 for i in range(19) if original[i].get_pixmap().samples != doc[i].get_pixmap().samples]
print("Pages with visual changes:", different)
assert different == [8]
t = clean(doc[7].get_text())
for sh in pg.shapes:
    if sh.shape_id >= 100 and sh.has_text_frame:
        for line in sh.text.splitlines():
            assert clean(line) in t, (sh.name, line)
    if sh.shape_id >= 100:
        assert 0 <= sh.top and 0 <= sh.left and sh.left + sh.width <= prs.slide_width
        assert sh.top + sh.height <= prs.slide_height
assert clean(pg.notes_slide.notes_text_frame.text) == clean(cfg["notes"])
assert not any(a in t for a in ["A2", "B1", "B2", "图文冲突"])
assert all(w[0] >= 0 and w[1] >= 0 and w[2] <= 961 and w[3] <= 541 for w in doc[7].get_text("words"))
doc[7].get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False).save("page8.png")
standalone = Presentation()
standalone.slide_width = prs.slide_width
standalone.slide_height = prs.slide_height
new = standalone.slides.add_slide(standalone.slide_layouts[6])
for sh in pg.shapes:
    node = deepcopy(sh.element)
    for link in node.xpath(".//a:hlinkClick|.//a:hlinkHover"):
        link.getparent().remove(link)
    new.shapes._spTree.insert_element_before(node, "p:extLst")
new.notes_slide.notes_text_frame.text = pg.notes_slide.notes_text_frame.text
standalone.core_properties.author = ""
standalone.core_properties.last_modified_by = ""
standalone.core_properties.title = cfg["title"]
standalone.save("page8.pptx")
assert len(Presentation("page8.pptx").slides[0].shapes) == len(pg.shapes)
result = dict(changed=changed, wps_changed_pages=different, pages=len(prs.slides), shapes_on_page8=len(pg.shapes),
              original_sha256=hashlib.sha256(src.read_bytes()).hexdigest(),
              revised_sha256=hashlib.sha256(dst.read_bytes()).hexdigest())
Path("verification.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
print(result)
