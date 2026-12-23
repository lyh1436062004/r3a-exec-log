"""Transfer five subsections with editable equations and the algorithm.

Usage: python merge_section.py <source.docx> <report.docx> <new-output.docx>
Requires lxml. The inputs must be the unmerged versions. The output must not exist.
"""
from copy import deepcopy
from pathlib import Path
import re
import sys
from zipfile import ZipFile
from lxml import etree as ET

PART = "word/document.xml"
source, original, output = map(Path, sys.argv[1:])
with ZipFile(source) as z:
    src = ET.fromstring(z.read(PART)).find("{*}body")
with ZipFile(original) as z:
    before = z.read(PART)
doc = ET.fromstring(before)
ns = doc.nsmap


def tag(key):
    prefix, local = key.split(":")
    return "{" + ns[prefix] + "}" + local


def find(node, path):
    return node.xpath(path, namespaces=ns)


def text(node):
    return "".join(find(node, ".//w:t/text() | .//m:t/text()"))


def head(node):
    return re.sub(r"\s+", "", text(node))


def only(nodes):
    item, = nodes
    return item


def make(element, **attributes):
    return ET.Element(tag("w:" + element), {tag("w:" + k): str(v) for k, v in attributes.items()})


def prop(node, child):
    return node.find(tag("w:" + child))


def setprop(node, name, val):
    prop(node, name).set(tag("w:val"), str(val))


start = only(i for i, p in enumerate(src) if head(p) == "3.1.1问题与异构记忆的统一表示")
blocks = list(src)[start:]
if blocks[-1].tag == tag("w:sectPr"):
    blocks.pop()
titles = [i for i, p in enumerate(blocks) if find(p, './w:pPr/w:pStyle[@w:val="Heading3"]')]
assert [text(blocks[t]).split()[0] for t in titles] == ["3.1." + str(i) for i in range(1, 6)]
assert len(blocks) == 37 and sum(b.tag == tag("w:tbl") for b in blocks) == 1
assert not any(find(b, ".//@r:* | .//w:sectPr | .//w:numPr | .//w:footnoteReference | .//w:commentReference") for b in blocks)

old_first = only(r for r in find(doc, "./w:body/w:tbl/w:tr")
                 if head(r).startswith("3.2.1问题和异构记忆的统一表示"))
table = old_first.getparent()
old_after = only(r for r in find(table, "./w:tr") if head(r).startswith("3.3研究二跨模态冲突消除方法"))
old = list(table)[table.index(old_first):table.index(old_after)]
assert len(old) == 3 and all(head(r).startswith(f"3.2.{i}") for i, r in enumerate(old, 1))
heading, body = find(old[-1], "./w:tc/w:p")
assert [find(x, "./w:pPr/w:pStyle/@w:val")[0] for x in (heading, body)] == ["21", "22"]
rowid = tag("w14:paraId")
formula_positions = [i for i, p in enumerate(blocks) if find(p, './w:pPr/w:pStyle[@w:val="公式正文"]')]
assert len(formula_positions) == 6


def newrow(splittable):
    row = deepcopy(old_first)
    row.attrib.pop(rowid, None)
    if splittable:
        pr = prop(row, "trPr")
        pr.remove(prop(pr, "cantSplit"))
    cell = prop(row, "tc")
    for child in list(cell)[1:]:
        cell.remove(child)
    assert cell[0].tag == tag("w:tcPr")
    return row, cell


def copy_algorithm(block):
    algo = deepcopy(block)
    # Materialize the algorithm's paragraph settings, without importing foreign styles.
    for idx, p in enumerate(find(algo, "./w:tr/w:tc/w:p")):
        prev = prop(p, "pPr")
        pr = make("pPr")
        pr.extend([make("keepLines"), deepcopy(prop(prev, "tabs")), make("autoSpaceDE", val=0),
                   make("autoSpaceDN", val=0), make("adjustRightInd", val=0), make("snapToGrid", val=0),
                   make("spacing", before=0, after=0, line=370 if idx == 0 else 334, lineRule="exact"),
                   make("ind", firstLine=0), make("jc", val="left")])
        p.replace(prev, pr)
    return algo


rows = []
expected = []
for i, block in enumerate(blocks):
    if i in titles:
        row, cell = newrow(False)
        rows.append(row)
        p = deepcopy(heading)
        p.attrib.pop(rowid, None)
        value = re.sub(r"^3\.1\.(\d)\s+", r"3.2.\1 ", text(block))
        only(find(p, "./w:r/w:t")).text = value
        setprop(prop(p, "pPr"), "keepNext", 0)
    elif block.tag == tag("w:tbl"):
        assert i + 1 in titles
        row, cell = newrow(False)
        rows.append(row)
        p = copy_algorithm(block)
        value = text(block)
    elif i in formula_positions:
        p = deepcopy(block)
        pr = prop(p, "pPr")
        setprop(pr, "pStyle", 25)
        pr.insert(1, make("keepLines"))
        for tab in find(pr, "./w:tabs/w:tab"):
            tab.set(tag("w:pos"), "4144" if tab.get(tag("w:val")) == "center" else "8200")
        spacing = prop(pr, "spacing")
        spacing.set(tag("w:lineRule"), "atLeast")
        spacing.set(tag("w:after"), "80")
        value = text(block)
    else:
        if i - 1 not in titles:
            row, cell = newrow(i + 1 not in formula_positions and i - 1 not in formula_positions)
            rows.append(row)
        p = deepcopy(block)
        pr = deepcopy(prop(body, "pPr"))
        pr.insert(4, make("autoSpaceDE", val=0))
        pr.insert(5, make("autoSpaceDN", val=0))
        p.replace(prop(p, "pPr"), pr)
        if find(p, './w:r/w:t[text()="[9,14,29]"]'):
            lead = find(p, "./w:r/w:rPr")[0]
            lead.insert(lead.index(prop(lead, "sz")), make("spacing", val=-13))
        value = text(block)
    cell.append(p)
    expected.append(value)
    if p.tag == tag("w:tbl"):
        # Table cells in Word need a trailing paragraph after the nested table.
        tail = make("p")
        props = make("pPr")
        props.extend([make("snapToGrid", val=0), make("spacing", before=0, after=0, line=20, lineRule="exact")])
        tail.append(props)
        cell.append(tail)


def offset(r):
    anchor = ('<w:tr w14:paraId="' + r.get(rowid) + '"').encode()
    assert before.count(anchor) == 1
    return before.index(anchor)


# Splice the rows into the original byte stream. Keep every other part unchanged.
a, b = offset(old_first), offset(old_after)
fragment = ET.Element("fragment", nsmap=ns)
fragment.extend(rows)
data = ET.tostring(fragment, encoding="utf-8")
data = data[data.index(b">")+1:data.rindex(b"</fragment>")]
result = before[:a] + data + before[b:]
newdoc = ET.fromstring(result)
newtable = only(t for t in find(newdoc, "./w:body/w:tbl")
                if any(head(r).startswith("3.2.1问题与异构记忆的统一表示") for r in find(t, "./w:tr")))
merged = list(newtable)[table.index(old_first):table.index(old_first)+len(rows)]
assert [text(el) for r in merged for el in prop(r, "tc") if text(el)] == expected
assert head(list(newtable)[table.index(old_first)+len(rows)]).startswith("3.3研究二跨模态冲突消除方法")
assert len(find(newtable, "./w:tr")) == len(find(table, "./w:tr")) + len(rows) - len(old)


def math_xml(nodes):
    return [ET.tostring(eq, method="c14n", exclusive=True) for el in nodes for eq in find(el, ".//m:oMath")]


assert math_xml(merged) == math_xml(blocks) and len(math_xml(merged)) == 51
assert len([p for r in merged for p in find(r, "./w:tc/w:tbl/w:tr")]) == 9
with ZipFile(original) as z, ZipFile(output, "x") as out:
    for part in z.infolist():
        out.writestr(part, result if part.filename == PART else z.read(part))
with ZipFile(original) as z, ZipFile(output) as out:
    assert out.testzip() is None
    assert z.namelist() == out.namelist()
    assert all(z.read(name) == out.read(name) for name in z.namelist() if name != PART)
    verified = out.read(PART)
    assert verified.startswith(before[:a]) and verified.endswith(before[b:])
print("Verified all 37 blocks, 51 math objects, 9 algorithm rows and both unchanged boundaries.")
