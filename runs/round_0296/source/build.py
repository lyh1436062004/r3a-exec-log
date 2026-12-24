# coding: utf-8
from lxml import etree as E
from pathlib import Path
from copy import deepcopy as clone
import json,sys,zipfile,re,hashlib
base=Path(__file__).parent
CFG=json.loads((base/'deck_edits.json').read_text(encoding='utf-8-sig'))
def a(t):
 return '{http://schemas.openxmlformats.org/drawingml/2006/main}'+t
def p(t):
 return '{http://schemas.openxmlformats.org/presentationml/2006/main}'+t
import posixpath
def resolve_part(z,part,rel):
 base=posixpath.dirname(part); rels=E.fromstring(z.read(posixpath.join(base,'_rels',posixpath.basename(part)+'.rels')))
 return posixpath.normpath(posixpath.join(base,next(r.get('Target') for r in rels if r.get('Id')==rel or r.get('Type','').endswith('/'+rel)))).lstrip('/')
def mapping(z):
 pres='ppt/presentation.xml'
 a1={resolve_part(z,pres,tag.attrib['{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id']):str(i) for i,tag in enumerate(E.fromstring(z.read(pres)).find(p('sldIdLst')),1)}
 a2={resolve_part(z,path,'notesSlide'):i for path,i in a1.items()}
 return a1,a2
def change(tx,new,pt=None,highlight=()):
 pars=tx.findall(a('p'))
 rpr=next((r.find(a('rPr')) for r in tx.findall('.//'+a('r')) if r.find(a('rPr')) is not None),None)
 for el in pars:tx.remove(el)
 for ix,line in enumerate(new.split('\n')):
  proto=pars[min(ix,len(pars)-1)] if pars else None
  el=E.SubElement(tx,a('p'))
  if proto is not None and proto.find(a('pPr')) is not None:el.append(clone(proto.find(a('pPr'))))
  parts=re.split('('+'|'.join(map(re.escape,highlight))+')',line) if highlight else [line]
  for part in parts:
   if not part:continue
   rr=E.SubElement(el,a('r'))
   rp=clone(rpr) if rpr is not None else E.Element(a('rPr'))
   if pt is not None:rp.set('sz',str(round(pt*100)))
   if part in highlight and rp.find('.//'+a('srgbClr')) is not None:rp.find('.//'+a('srgbClr')).set('val','BC301F')
   rr.append(rp);E.SubElement(rr,a('t')).text=part
def save(nm):
 inp=base/"template.pptx";out=base/(nm+'.pptx')
 if 'sha256' in CFG:assert hashlib.sha256(inp.read_bytes()).hexdigest()==CFG['sha256'], 'The source version is different.'
 hit=[]
 with zipfile.ZipFile(inp) as z,zipfile.ZipFile(out,'w',compression=zipfile.ZIP_DEFLATED) as w:
  main,notes=mapping(z)
  for info in z.infolist():
   name=info.filename;data=z.read(name)
   sl=[name,main[name]] if name in main else None;nt=[name,notes[name]] if name in notes else None
   dirty=False
   if sl and sl[1] in CFG['edits']:
    i=sl[1];t=E.fromstring(data); changes=CFG['edits'][i]
    indexed={s.find('./'+p('nvSpPr')+'/'+p('cNvPr')).get('id'):s for s in t.iter(p('sp'))}
    for sid,tx in changes.items():
     sh=indexed[sid];tb=sh.find(p('txBody'));assert tb is not None,(i,sid)
     change(tb,tx,CFG.get('sizes',{}).get(i+','+sid),['逐项判断','信息属于哪个对象','共同支持结论'] if (i,sid)==('10','1052') else [])
     if i=='8':
      if sid in ('35','36','37','39','42','43','44','46','48','49','50','52'):
       sh.find('./'+p('nvSpPr')+'/'+p('cNvPr')).set('name','研究内容 '+sid+' '+tx[:12])
      if sid=='33':
       xfm=sh.find('./'+p('spPr')+'/'+a('xfrm'));xfm.find(a('off')).set('x',str(168*12700));xfm.find(a('ext')).set('cx',str(332*12700))
     hit.append((int(i),sid))
    if i in CFG['tables']:
     tbl=t.find('.//'+a('tbl'));assert tbl is not None
     for pos,new in CFG['tables'][i].items():
      row,col=map(int,pos.split(','));tb=tbl.findall(a('tr'))[row].findall(a('tc'))[col].find(a('txBody'))
      change(tb,new,CFG.get('sizes',{}).get(i+',cell'+pos))
    dirty=True
   if nt and nt[1] in CFG['notes']:
    t=E.fromstring(data)
    tb=next(sp.find(p('txBody')) for sp in t.iter(p('sp')) if sp.find('.//'+p('ph')+'[@type="body"]') is not None)
    change(tb,CFG['notes'][nt[1]],12)
    dirty=True
   if dirty:data=E.tostring(t,encoding='UTF-8',xml_declaration=True,standalone=True)
   w.writestr(info,data)
 print('changes',len(hit),'output',out.name,out.stat().st_size)
 with zipfile.ZipFile(out) as z:assert z.testzip() is None
if __name__=='__main__':save(sys.argv[1])
