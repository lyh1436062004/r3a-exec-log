"""Publish an entirely offline HTML view with no model text, no CDNs and no tracking."""
from pathlib import Path
import json
from markdown_it import MarkdownIt
from engine import OUT,load,check
from check_tables import csvrows
from reports import SOURCENAME,measure,ARM,MAIN,ORDER
from metrics_core import NAMES,DATASET

HERE=Path(__file__).resolve().parent
def data():
    core=load(OUT/'core.json')
    vals=core['data']
    vals['L'].update({'exposure_'+key:value for key,value in load(OUT/'retention_results.json').items()
                      if key!='raw_all'})
    focus={}
    for d,by in vals.items():
        focus[d]={}
        for sec,rows in by.items():
            if sec.startswith('route:'):continue
            focus[d][sec]={a:{k:x[k] for k in ('n','H','C','O','matrix','rr','ci') if k in x} for a,x in rows.items()}
    matched=csvrows(OUT/'matched_external.csv')
    ordered=sorted(matched,key=lambda r:(ORDER.index(r['pool']),MAIN[r['pool']].index(r['subset']),r['comparator']))
    for r in ordered:
        r['dataset']=SOURCENAME[r['pool']]
        r['name']=measure(r['pool'],r['subset'])
    contrast=csvrows(OUT/'paired_intervals.csv')
    return dict(d=focus,labels={**NAMES,**ARM,'release':'A2 主版','safe_release':'A2 保守版','prior':'上轮完整 A2'},
                ds=DATASET,ext=ordered,extra=contrast)
def main():
    md=MarkdownIt('commonmark',{'html':False}).enable('table')
    def render(key):
        txt=(OUT/(key+'.md')).read_text(encoding='utf8')
        return md.render(txt).replace('<table>','<div class="scroll"><table>').replace('</table>','</table></div>')
    text=(HERE/'report_template.html').read_text(encoding='utf8')
    wire=json.dumps(data(),separators=(',',':'),ensure_ascii=False,allow_nan=False).replace('<','\\u003c')
    text=text.replace('@@CORE@@',render('RESULTS')).replace('@@TRANSFER@@',render('TRANSFER')).replace('@@JSON@@',wire)
    check('@@' not in text and 'src="http' not in text,'unfinished or remote content')
    (OUT/'report.html').write_text(text,encoding='utf8',newline='\n')
    print('report.html',len(text))
if __name__=='__main__':main()
