"""Validate two local Word revisions and renderings. Only aggregate measures are emitted."""
import argparse
import json
import re
from pathlib import Path
from zipfile import ZipFile
from lxml import etree as ET
from pypdf import PdfReader

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
M = "{http://schemas.openxmlformats.org/officeDocument/2006/math}"
def text(node):
    return "".join(s.text or "" for s in node.iter() if s.tag in (W+"t", M+"t"))
def paragraphs(tbl):
    return [text(p) for p in tbl.iter(W+"p") if text(p).strip()]
def read(path):
    with ZipFile(path) as z:
        assert z.testzip() is None
        for part in z.namelist():
            if part.endswith((".xml", ".rels")):
                ET.fromstring(z.read(part))
        body = ET.fromstring(z.read("word/document.xml")).find(W+"body")
        tables = body.findall(W+"tbl")
        preserved = {p: z.read(p) for p in z.namelist() if re.match(r"word/((header|footer)\d+\.xml|media/.*)",p)}
        return body,tables,preserved
def values(tb):
    return [[text(c) for c in row.findall(W+"tc")] for row in tb.findall(W+"tr")]
def citations(doc):
    return [x.text for x in doc.iter(W+"instrText") if (x.text or "").strip().startswith("HYPERLINK")]
def rendered(pdf,body,refs,expect):
    pages=PdfReader(pdf).pages
    assert len(pages)==expect
    num={p.indirect_reference.idnum:i+1 for i,p in enumerate(pages)}
    target=[]
    urls=set()
    strings=[]
    for i,p in enumerate(pages):
        txt=re.sub(r"\s+","",p.extract_text())
        strings.append(txt)
        if i>=2:
            assert f"-{i-1}-" in txt
            assert len(txt)>100
        assert not any(t in txt for t in ("错误!未找到引用源","错误!未定义书签","Error!Reference","错误！未找到引用源","错误！未定义书签"))
        for a in p.get("/Annots",[]):
            a=a.get_object()
            if "/Dest" in a:
                target.append(num[a["/Dest"][0].idnum])
            url=a.get("/A",{}).get("/URI")
            if url:
                assert url.startswith("https://")
                urls.add(url)
    reflinks={re.search(r'"(https://[^"]+)"',v).group(1) for v in citations(refs)}
    assert len(reflinks)==93 and reflinks<=urls
    assert all(any(re.sub(r"\s+","",row[1].split(". ",1)[-1].split("[",1)[0]) in p for p in strings[-7:-1]) for row in values(refs)[77:])
    bodyrefs=[v for v in citations(body) if r"\l " in v]
    assert len(bodyrefs)==sum(expect-6<=i<expect for i in target)==80
    assert all('Ref' in v and '\\h' not in v for v in bodyrefs)
    return {"pages":len(pages),"bibliography_links_found":len(reflinks),"internal_citation_targets_in_bibliography":len(bodyrefs),"continuous_page_numbers":True}
def verify(original,template,edited,updated,first_pdf,final_pdf):
    orig,o,_=read(original)
    form,t,assets=read(template)
    doc,a,oldassets=read(edited)
    final,b,newassets=read(updated)
    assert len(t)==8 and len(b)==8 and len(a)==9
    assert [len(values(x)) for x in b]==[8,1,1,4,1,10,94,1]
    assert all(newassets[k]==data for k,data in assets.items())
    assert all(newassets[k]==data for k,data in oldassets.items() if k.startswith("word/media/") and not k.endswith("image1.jpeg"))
    assert values(b[0])[5]==values(t[0])[5]
    assert re.sub(r"\s+","",values(b[0])[5][0])=="协助指导教师：职称："
    assert text(t[-1].find(".//"+W+"txbxContent"))==text(b[-1].find(".//"+W+"txbxContent"))
    assert text(b[-1])==text(t[-1].find(".//"+W+"txbxContent"))+text(a[-1])
    assert text(a[-1])==text(o[-1])
    assert all(values(o[k])==values(a[k]) for k in (0,1,3,4,5,6,8))
    assert all(paragraphs(a[i])==paragraphs(b[j]) for i,j in [(1,1),(2,2),(5,4)])
    assert paragraphs(a[3])+paragraphs(a[4])==paragraphs(b[3])
    assert values(a[6])[1:]==values(b[5])[1:]==values(o[6])[1:]
    assert text(a[6].getnext())==text(b[5].getnext())
    assert text(t[5].getnext())==text(b[5].getnext().getnext())
    assert values(o[7])[1:]==values(a[7])[1:77]==values(b[6])[1:77]
    assert values(a[7])[1:]==values(b[6])[1:]
    assert [v[0] for v in values(b[6])[1:]]==list(map(str,range(1,94)))
    assert citations(doc)==citations(final)
    ids=[s.get(W+"name") for s in final.iter(W+"bookmarkStart")]
    assert len(ids)==len(set(ids))
    assert all("Ref%03d"%n in ids for n in range(1,94))
    new=values(b[6])[77:]
    assert len(new)==17 and sum("[J]" in v[1] for v in new)==16 and sum("[C]" in v[1] for v in new)==1
    assert all(any("Ref%03d"%n in v for v in citations(b[2])) for n in range(77,94))
    assert [text(q) for q in orig.iter(M+"oMath")]==[text(q) for q in final.iter(M+"oMath")]
    assert not list(final.iter(W+"commentReference")) and not list(final.iter(W+"del"))
    assert not any((q.text or "").strip().startswith("LINK ") for q in final.iter(W+"instrText"))
    return {"template_sections":len(list(final.iter(W+"sectPr"))),"retained_headers_footers_and_logo":True,
            "assistant_supervisor_and_rank_blank":True,"signature_and_date_placeholders_kept":True,
            "advisor_text_retained":True,"text_and_equation_transfer":"pass","plan_stages":9,
            "research_diagrams":len(list(final.iter(W+"drawing"))),"math_objects":len(list(final.iter(M+"oMath"))),
            "numbered_equations":sum("SEQ EqProposal" in (v.text or "") for v in final.iter(W+"instrText")),
            "original_bibliography_entries_retained":76,"new_chinese_papers_cited_in_text":len(new),
            "literature_revision":rendered(first_pdf,doc,a[7],41),"template_revision":rendered(final_pdf,final,b[6],40)}
if __name__=="__main__":
    parser=argparse.ArgumentParser(description="Pass the original report, converted DOCX template, two revision DOCX files and their Word PDF exports, in that order.")
    for key in ("original","template","edited","updated","first_pdf","final_pdf"):
        parser.add_argument(key,type=Path)
    print(json.dumps(verify(**vars(parser.parse_args())),indent=2))
