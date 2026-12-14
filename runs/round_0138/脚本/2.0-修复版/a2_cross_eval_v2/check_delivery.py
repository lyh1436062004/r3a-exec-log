"""Offline validation of the public deliverables using only files packaged with this round."""
import hashlib
import io
import json
import re
from pathlib import Path
from urllib.parse import unquote
from zipfile import ZipFile
import fitz
from pptx import Presentation
from check_tables import main as check_tables,expect,js

S=Path(__file__).resolve().parent
ROOT=S.parents[2]
OUT=ROOT/'outputs/a2_cross_eval_flash_v2'
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def norm(s):return re.sub(r'\s+','',s)
def links():
    found=0
    for file in [S/'README.md', OUT/'RESULTS.md', OUT/'TRANSFER.md', OUT/'report.html']:
        content=file.read_text(encoding='utf8')
        targets=(re.findall(r'\]\(([^)]+)\)',content) if file.suffix=='.md' else re.findall(r'href="([^"]+)"',content))
        for url in targets:
            if url.startswith(('https://','#')):continue
            path=(file.parent/unquote(url)).resolve()
            expect(path.is_relative_to(ROOT) and (path.is_file() or path==OUT),'unresolved local link '+url)
            found+=1
    return found

def figures():
    results={}
    empty=io.BytesIO()
    Presentation().save(empty)
    with ZipFile(empty) as blank:
        factory={n:blank.read(n) for n in blank.namelist() if n.startswith('ppt/printerSettings/')}
    for name,values in js(OUT/'figures.json')['deliverables'].items():
        file=OUT/name
        expect(digest(file)==values['sha256'],'drawing changed '+name)
        if not name.endswith('.pptx'):continue
        pr=Presentation(file)
        counts=[]
        with ZipFile(file) as z:
            expect(z.testzip() is None,'bad Office archive')
            expect(not any(n.startswith(('ppt/media/','ppt/embeddings/')) or
                           (n.endswith('.bin') and factory.get(n)!=z.read(n)) for n in z.namelist()),'embedded content')
        for page in pr.slides:
            objects=list(page.shapes)
            ids={s.shape_id for s in objects}
            expect(len(ids)==len(objects),'duplicate object id')
            for s in objects:
                expect(min(s.left,s.top)>=0 and s.left+s.width<=pr.slide_width+1 and s.top+s.height<=pr.slide_height+1,'page boundary')
            counts.append(dict(objects=len(objects),text_boxes=sum(int(s.has_text_frame and bool(s.text)) for s in objects)))
        expect(counts==values['pages'],'native shape count')
        results[name]=counts
    expect(len(results['A2_route.pptx'])==1 and len(results['A2_technical.pptx'])==6,'slide count')
    return results

def volume():
    integrity=js(OUT/'report_checks.json')
    expect(not integrity['page_errors'] and integrity['network_requests']==0 and
           integrity['report']==digest(OUT/'report.html'),'dashboard regression')
    with fitz.open(OUT/'A2_full.pdf') as doc:
        toc=doc.get_toc()
        expect(len(doc)==25 and len(toc)==28 and [x[2] for x in toc if x[0]==1]==[1,2,12,20],'navigation tree')
        internal=0
        web=0
        for page in doc:
            ids=[]
            for item in page.get_links():
                if item.get('uri'):
                    expect(item['uri'].startswith('https://'),'external PDF path')
                    web+=1
                    continue
                obj=doc.xref_object(item['xref'])
                m=re.search(r'/Dest\s*\[\s*(\d+)\s+0\s+R\s*/Fit',obj)
                expect(m,'local target is not a page reference')
                ids.append(int(m.group(1)))
                internal+=1
            expect(ids==[doc[i].xref for i in ([1,11,19] if page.number==0 else [0])],'bad destination')
            expect(not any(r.width<1 or r.height<1 for r in [page.rect]),'empty page')
            expect('\ufffd' not in page.get_text() and len(page.get_text())>50,'missing text')
            # Check rendered rather than only extractable page content.
            p=page.get_pixmap(matrix=fitz.Matrix(.5,.5),colorspace=fitz.csGRAY)
            expect(sum(v<210 for v in p.samples)>750,'blank rendering')
        for filename,start,count in [('main_evaluation',1,10),('paper_comparison',11,8),('A2_technical',19,6)]:
            path=OUT/(filename+'.pdf')
            if filename!='A2_technical':
                expect(integrity['documents'][filename]['sha256']==digest(path),'report digest')
            with fitz.open(path) as source:
                expect(len(source)==count,'source count')
                for j,old in enumerate(source):
                    expect(norm(old.get_text()) in norm(doc[start+j].get_text()),'source text changed')
        front=doc[0].get_text()
        for p in js(OUT/'core.json')['data'].values():
            a=p['all']['release']
            for number in (a['rr'],a['hr'],a['refH']/a['n'],*a['ci']['relative']):
                expect(f'{number:.2%}' in front,'cover does not match completed run')
        return dict(pages=len(doc),bookmarks=len(toc),internal_links=internal,source_links=web,
                    pages_compared=24,volume_sha256=digest(OUT/'A2_full.pdf'))

def check():
    summary=dict(tables=check_tables(OUT),local_links=links(),native_objects=figures(),combined=volume(),
                 browser=js(OUT/'report_checks.json'))
    code={str(f.relative_to(ROOT).as_posix()):digest(f) for f in S.iterdir() if f.is_file() and
          (f.suffix in ('.py','.html','.ps1','.md') or f.name=='requirements.txt')}
    files={str(f.relative_to(ROOT).as_posix()):digest(f) for d in (OUT,OUT/'external') for f in d.iterdir()
           if f.is_file() and f.name!='delivery_audit.json' and
           (f.suffix in ('.pdf','.csv','.json','.md','.html','.pptx','.png') or f.name=='.gitignore')}
    summary['sha256']={**code,**files}
    return summary

if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('--record',action='store_true',help='Create the audit after building the deliverables')
    args=parser.parse_args()
    audit=check()
    file=OUT/'delivery_audit.json'
    if args.record:file.write_text(json.dumps(audit,ensure_ascii=False,sort_keys=True,indent=2)+'\n',encoding='utf8',newline='\n')
    else:expect(js(file)==audit,'published bundle has changed')
    print('Bundle OK',audit['combined'],len(audit['sha256']),'files',audit['local_links'],'local links')
