"""Transfer two research sections with their diagrams, equations, links, fields and tables.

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
RELS = "word/_rels/document.xml.rels"
source, original, output = map(Path, sys.argv[1:])
with ZipFile(source) as z:
    incoming = ET.fromstring(z.read(RELS))
    src = ET.fromstring(z.read(PART)).find("{*}body")
with ZipFile(original) as z:
    before = z.read(PART)
    oldrels = z.read(RELS)
    rels = ET.fromstring(oldrels)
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


blocks = list(src)
if blocks[-1].tag == tag("w:sectPr"):
    blocks.pop()
assert len(blocks) == 116 and sum(b.tag == tag("w:tbl") for b in blocks) == 6
assert not any(find(b, ".//w:sectPr | .//w:numPr | .//w:footnoteReference | .//w:commentReference") for b in blocks)


def kind(p):
    if p.tag == tag("w:tbl"):
        return "Table"
    return only(find(p, "./w:pPr/w:pStyle/@w:val"))


kinds = [kind(p) for p in blocks]
assert [i for i, k in enumerate(kinds) if k == "Heading2"] == [0, 52]
assert [head(blocks[i]) for i in (0, 52)] == ["3.2跨模态记忆冲突消除", "3.3跨模态记忆协作"]
assert kinds.count("Heading3") == 13
old_first = only(r for r in find(doc, "./w:body/w:tbl/w:tr") if head(r).startswith("3.3研究二跨模态冲突消除方法"))
table = old_first.getparent()
old_after = only(r for r in find(table, "./w:tr") if head(r).startswith("3.5实验方案与评价方法"))
old = list(table)[table.index(old_first):table.index(old_after)]
assert len(old) == 10 and head(old[5]).startswith("3.4研究三跨模态证据协作方法")
assert not any(find(r, ".//w:commentRangeStart | .//w:commentRangeEnd | .//w:sectPr") for r in old)
assert all(n == "_GoBack" for r in old for n in find(r, ".//w:bookmarkStart/@w:name"))
main_titles = {0: find(old[0], "./w:tc/w:p")[0], 52: find(old[5], "./w:tc/w:p")[0]}
heading, body = find(old[2], "./w:tc/w:p")
picture, caption = find(old[1], "./w:tc/w:p")
rowid = tag("w14:paraId")
assert [find(x, "./w:pPr/w:pStyle/@w:val")[0] for x in (heading, body, caption)] == ["21", "22", "23"]
assert not set(find(doc, ".//@id")).intersection(find(src, ".//@id"))
assert not set(find(doc, ".//w:bookmarkStart/@w:name")).intersection(find(src, ".//w:bookmarkStart/@w:name"))

# Keep field names for native REF links and allocate distinct numeric IDs.
bk_offset = max(map(int, find(doc, ".//w:bookmarkStart/@w:id"))) + 1
bookmarks = {n: str(i+bk_offset) for i, n in enumerate(find(src, ".//w:bookmarkStart/@w:id"))}
assert len(bookmarks) == 16
linkmap = {}
used = {r.get("Id") for r in rels}
for rel in incoming:
    if not rel.get("Type").endswith("/hyperlink"):
        continue
    assert rel.get("TargetMode") == "External" and rel.get("Target").startswith("https://")
    new_id = next("rId"+str(j) for j in range(1, 10000) if "rId"+str(j) not in used)
    used.add(new_id)
    linkmap[rel.get("Id")] = new_id
    newrel = deepcopy(rel)
    newrel.set("Id", new_id)
    rels.append(newrel)
assert len(linkmap) == 5 and set(linkmap) == {rid for b in blocks for rid in find(b, ".//@r:*")}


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


def nested_table(p):
    # Constrain each grid to the report cell and retain the original cell proportions.
    columns = find(p, "./w:tblGrid/w:gridCol")
    widths = [int(col.get(tag("w:w"))) for col in columns]
    if sum(widths) > 8240:
        widths[-1] -= sum(widths) - 8240
    for col, width in zip(columns, widths):
        col.set(tag("w:w"), str(width))
    prop(prop(p, "tblPr"), "tblW").set(tag("w:w"), str(sum(widths)))
    for tr in find(p, "./w:tr"):
        cells = find(tr, "./w:tc")
        assert len(cells) == len(widths)
        for tc, width in zip(cells, widths):
            prop(prop(tc, "tcPr"), "tcW").set(tag("w:w"), str(width))
    for para in find(p, ".//w:p"):
        oldpr = prop(para, "pPr")
        pr = make("pPr")
        pr.extend([make("keepLines"), make("widowControl", val=0)])
        if prop(oldpr, "tabs") is not None:
            pr.append(deepcopy(prop(oldpr, "tabs")))
        pr.extend([make("autoSpaceDE", val=0), make("autoSpaceDN", val=0),
                   make("adjustRightInd", val=0), make("snapToGrid", val=0)])
        for key, default in (("spacing", make("spacing", line=310, lineRule="exact")),
                             ("ind", make("ind", firstLine=0)), ("jc", make("jc", val="left"))):
            pr.append(deepcopy(prop(oldpr, key)) if prop(oldpr, key) is not None else default)
        para.replace(oldpr, pr)


def imported_block(i):
    block, style = blocks[i], kinds[i]
    p = deepcopy(block)
    if style == "Heading2":
        p = deepcopy(main_titles[i])
    elif style == "Heading3":
        p = deepcopy(heading)
        p.attrib.pop(rowid, None)
        only(find(p, "./w:r/w:t")).text = re.sub(
            r"^3\.([23])\.(\d+)\s+", lambda m: f"3.{int(m[1])+1}.{m[2]} ", text(block))
    elif style == "正文段落":
        pr = deepcopy(prop(body, "pPr"))
        pr.insert(4, make("autoSpaceDE", val=0))
        pr.insert(5, make("autoSpaceDN", val=0))
        p.replace(prop(p, "pPr"), pr)
        for t in find(p, "./w:r/w:t"):
            t.text = (t.text or "").replace("第 3.3.6 节", "第 3.4.6 节").replace("第 3.2 节", "第 3.3 节")
        if i in (83, 88, 93):
            # Keep the figure/table number and the last word with their sentence.
            for r in find(p, "./w:r[w:t and not(w:rPr)]"):
                pr_run = make("rPr")
                pr_run.append(make("spacing", val=-4))
                r.insert(0, pr_run)
    elif style == "数学表达式":
        pr = prop(p, "pPr")
        setprop(pr, "pStyle", 25)
        pr.insert(1, make("keepLines"))
        for tab in find(pr, "./w:tabs/w:tab"):
            tab.set(tag("w:pos"), "4144" if tab.get(tag("w:val")) == "center" else "8200")
        spacing = prop(pr, "spacing")
        spacing.set(tag("w:lineRule"), "atLeast")
        spacing.set(tag("w:after"), "80")
    elif style == "插图":
        p.replace(prop(p, "pPr"), deepcopy(prop(picture, "pPr")))
    elif style in ("Caption", "表题"):
        pr = deepcopy(prop(caption, "pPr"))
        if style == "表题":
            prop(pr, "spacing").set(tag("w:after"), "30")
        p.replace(prop(p, "pPr"), pr)
        for r in find(p, "./w:r[w:t]"):
            if prop(r, "rPr") is None:
                r.insert(0, deepcopy(prop(prop(caption, "r"), "rPr")))
            elif prop(prop(r, "rPr"), "b") is not None:
                setprop(prop(r, "rPr"), "b", 1)
    elif style == "Table":
        nested_table(p)
    else:
        raise ValueError(style)
    for mark in find(p, ".//w:bookmarkStart | .//w:bookmarkEnd"):
        mark.set(tag("w:id"), bookmarks[mark.get(tag("w:id"))])
    for link in find(p, ".//w:hyperlink"):
        link.set(tag("r:id"), linkmap[link.get(tag("r:id"))])
    return p


def expected_text(i):
    old_value = text(blocks[i])
    if i in main_titles:
        return text(main_titles[i])
    if kinds[i] == "Heading3":
        return ("3.3." if i < 52 else "3.4.") + old_value[4:].replace("  ", " ", 1)
    if i == 49:
        return old_value.replace("3.3.6", "3.4.6")
    if i in (53, 89):
        return old_value.replace("3.2", "3.3")
    return old_value


rows = []
expected = [expected_text(i) for i in range(len(blocks))]
for i, style in enumerate(kinds):
    prev = kinds[i-1] if i else None
    following = kinds[i+1] if i+1 < len(kinds) else None
    continuation = (prev in ("Heading2", "Heading3", "表题", "插图") or style == "数学表达式")
    if not continuation:
        row, cell = newrow(style == "正文段落" and following != "数学表达式" and i not in (19, 102, 110))
        rows.append(row)
    cell.append(imported_block(i))
    if style == "Table":
        tail = make("p")
        props = make("pPr")
        props.extend([make("snapToGrid", val=0), make("spacing", before=0, after=0, line=20, lineRule="exact")])
        tail.append(props)
        cell.append(tail)


def offset(r):
    anchor = ('<w:tr w14:paraId="' + r.get(rowid) + '"').encode()
    assert before.count(anchor) == 1
    return before.index(anchor)


# Splice the rows into the original byte stream. Append only the five hyperlink relationships separately.
a, b = offset(old_first), offset(old_after)
fragment = ET.Element("fragment", nsmap=ns)
fragment.extend(rows)
data = ET.tostring(fragment, encoding="utf-8")
data = data[data.index(b">")+1:data.rindex(b"</fragment>")]
result = before[:a] + data + before[b:]
newdoc = ET.fromstring(result)
newtable = only(t for t in find(newdoc, "./w:body/w:tbl")
                if any(head(r).startswith("3.3研究二跨模态冲突消除方法") for r in find(t, "./w:tr")))
merged = list(newtable)[table.index(old_first):table.index(old_first)+len(rows)]
assert [text(el) for r in merged for el in prop(r, "tc") if text(el)] == expected
assert head(list(newtable)[table.index(old_first)+len(rows)]).startswith("3.5实验方案与评价方法")
assert len(find(newtable, "./w:tr")) == len(find(table, "./w:tr")) + len(rows) - len(old)


def math_xml(nodes):
    return [ET.tostring(eq, method="c14n", exclusive=True) for el in nodes for eq in find(el, ".//m:oMath")]


assert math_xml(merged) == math_xml(blocks) and len(math_xml(merged)) == 93


def canonical(nodes, path):
    return [ET.tostring(n, method="c14n", exclusive=True) for b in nodes for n in find(b, path)]


assert canonical(merged, ".//v:group") == canonical(blocks, ".//v:group")
assert len(canonical(merged, ".//v:group")) == 4
assert len(canonical(merged, ".//w:tbl")) == 6
assert len(canonical(merged, ".//w:tr")) == 38
assert canonical(merged, ".//w:instrText") == canonical(blocks, ".//w:instrText")
names = find(newdoc, ".//w:bookmarkStart/@w:name")
starts = find(newdoc, ".//w:bookmarkStart/@w:id")
ends = find(newdoc, ".//w:bookmarkEnd/@w:id")
assert len(set(starts)) == len(starts) and sorted(starts) == sorted(ends)
codes = [c.strip() for row in merged for c in find(row, ".//w:instrText/text()")]
assert len(codes) == 44
assert all(names.count(c.split()[1]) == 1 for c in codes if c.startswith("REF "))
link_targets = {r.get("Id"): r.get("Target") for r in rels}
source_targets = {r.get("Id"): r.get("Target") for r in incoming}
assert [link_targets[n] for row in merged for n in find(row, ".//w:hyperlink/@r:id")] == [
    source_targets[n] for n in find(src, ".//w:hyperlink/@r:id")]
assert len(canonical(merged, ".//w:hyperlink")) == 7
assert sum(x.count("第 3.4.6 节") for x in expected) == 1
assert sum(x.count("第 3.3 节") for x in expected) == 2
newrels = ET.tostring(rels, encoding="UTF-8", xml_declaration=True, standalone=True)
edits = {PART: result, RELS: newrels}
with ZipFile(original) as z, ZipFile(output, "x") as out:
    for part in z.infolist():
        content = edits[part.filename] if part.filename in edits else z.read(part)
        out.writestr(deepcopy(part), content, compresslevel=0 if part.filename.startswith("word/media/") else 6)
with ZipFile(original) as z, ZipFile(output) as out:
    assert out.testzip() is None
    assert z.namelist() == out.namelist()
    assert all(z.read(name) == out.read(name) for name in z.namelist() if name not in edits)
    verified = out.read(PART)
    assert verified.startswith(before[:a]) and verified.endswith(before[b:])
    assert [dict(r.attrib) for r in ET.fromstring(out.read(RELS))][:-5] == [
        dict(r.attrib) for r in ET.fromstring(oldrels)]
print("Verified 116 blocks, 93 math objects, 4 groups, 6 tables, 44 fields, 7 links and unchanged boundaries.")
