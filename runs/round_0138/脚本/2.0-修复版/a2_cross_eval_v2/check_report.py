"""Local rendering and interaction test for the static report. Browser uses an ephemeral profile."""
from engine import OUT,LOCAL,check,filehash,write
from pathlib import Path
import os,sys
sys.path.append(str(LOCAL/'qa_tools'))
from playwright.sync_api import sync_playwright
import fitz

def prepare_print(page,name):
    """Keep each comparison table with its heading on the same landscape page."""
    page.emulate_media(media='print')
    page.add_style_tag(content="""@media print {
      body>footer,body>header,body>nav{display:none!important}
      article .sheet{width:1025px;break-after:page}
      article .sheet:last-child{break-after:auto}
      article .sheet>h2:first-child,article .sheet>h3:first-child{
          margin-top:0;border-top:3px solid #117563;padding-top:8px;color:#124760;font-size:21px}
      article .sheet h1{font-size:23px}
      article .sheet h2{margin:11px 0 8px;padding-top:7px;font-size:18px}
      article .sheet h3{font-size:16px;margin-top:12px}
      article .sheet p,article .sheet li{font-size:14.2px;line-height:1.67;margin:9px 0}
      article .sheet td,article .sheet th{font-size:13px!important;line-height:1.4;padding:6px 7px!important}
      article .sheet td:first-child{min-width:106px!important}
      article .sheet th{color:#fff;background:#1b5366!important}
      article .sheet tr:nth-child(even) td{background:#e8f3f2}
      article .sheet a{color:#196884}
      article .sheet .scroll{margin:9px 0;border-radius:0;overflow:visible}
      article .sheet p:last-child{margin-bottom:0}
      article .sheet .printgroup{display:flow-root}
      article .sheet:first-child h1{margin-top:0}
    }""")
    return page.evaluate("""name=>{
        const el=document.getElementById(name), all=[...el.children];
        const breaks=name==='detail'?['两边都没有漏答','2　','技术变化','固定代价矩阵影响','从检索到作答','4　','A2 对各方法','5　','6　']:
                         ['2　','3　','短答与版本更新','按论文的任务划分','4　','5　','6　'];
        const bins=[[]];
        for(const p of all){
          if(['H2','H3'].includes(p.tagName)&&breaks.some(x=>p.textContent.startsWith(x)))bins.push([]);
          if(p.tagName==='P'&&p.querySelectorAll('a').length>=5&&!p.textContent.includes('运行方法'))continue;
          p.querySelectorAll('a').forEach(a=>{if(!a.getAttribute('href').startsWith('https://'))a.removeAttribute('href')});
          bins.at(-1).push(p);
        }
        el.replaceChildren();
        const layout=[];
        for(const nodes of bins){
          const sheet=document.createElement('div'), body=document.createElement('div');
          sheet.className='sheet';body.className='printgroup';sheet.append(body);el.append(sheet);
          body.append(...nodes);
          let fit=1;
          function size(scale){
            body.style.zoom=String(scale);
            body.style.width=1025/scale+'px';
            return sheet.getBoundingClientRect().height;
          }
          for(let factor=112;factor>=65;factor-=1){fit=factor/100;if(size(fit)<692)break}
          layout.push([nodes[0].textContent.slice(0,5),fit,Math.round(sheet.getBoundingClientRect().height)]);
        }
        return layout;
    }""",name)

def test():
    chrome=next(x for x in (Path(os.environ.get('PROGRAMFILES',''))/'Google/Chrome/Application/chrome.exe',
                    Path(os.environ.get('PROGRAMFILES(X86)',''))/'Microsoft/Edge/Application/msedge.exe') if x.is_file())
    files={}
    tested=0
    with sync_playwright() as pp:
        br=pp.chromium.launch(executable_path=str(chrome),headless=True)
        context=br.new_context(offline=True,locale='zh-CN',viewport={'width':1420,'height':1040},device_scale_factor=1)
        page=context.new_page()
        issues=[]
        page.on('pageerror',lambda exc:issues.append(str(exc)))
        page.on('request',lambda req:issues.append(req.url) if req.url.startswith(('http://','https://')) else None)
        page.goto((OUT/'report.html').as_uri())
        page.set_default_timeout(5000)
        check('44.26%' in page.locator('#effect').inner_text(),str(issues)+' wrong reference')
        check('50.79%' in page.locator('#flowHelp').inner_text(),'joint answer diagnostic')
        page.screenshot(path=str(LOCAL/'dashboard.png'),full_page=True)
        for d in 'HLB':
            page.locator('[data-pool="'+d+'"]').click()
            for sel in page.locator('#scope option').evaluate_all('(items)=>items.map(x=>x.value)'):
                page.select_option('#scope',sel)
                status=page.evaluate("""() => {
                    let f=document.getElementById('flow'), table=document.getElementById('mainTable');
                    let total=Array.from(f.tBodies[0].rows,r=>Array.from(r.cells).slice(1).reduce((z,y)=>Number(y.textContent)+z,0)).reduce((z,y)=>z+y,0);
                    let n=Array.from(table.tBodies[0].rows[0].cells).slice(1,4).reduce((z,x)=>z+Number(x.textContent.replaceAll(',','')),0);
                    return [total,n,table.innerText.includes('undefined'),document.body.innerText.includes('NaN')]
                }""")
                check(status[0]==status[1] and not any(status[2:]),'bad dashboard '+str(status))
                if sel.startswith('exposure_release'):
                    check('事后诊断' in page.locator('#comment').inner_text(),'unmarked post-selection')
                if sel=='exposure_release_strict':
                    check(status[0]==380 and '55.81%' in page.locator('#comment').inner_text(),'strict H rate')
                    check('34.48%' in page.locator('#effect').inner_text(),'strict reader comparison')
                tested+=1
            page.select_option('#scope','all')
            for weight in (1,1.8,2.5,10):
                page.locator('#penalty').fill(str(weight))
                costs=page.locator('#riskRows tr').evaluate_all('(rows)=>rows.map(row=>Array.from(row.cells).slice(1,4).map(td=>Number(td.textContent)))')
                denom={'H':2033,'L':500,'B':1800}[d]
                check(all(abs((weight*h+o)*100/denom-y)<.0051 for h,o,y in costs),'wrong sensitivity formula')
                check([x[2] for x in costs]==sorted(x[2] for x in costs),'unsorted sensitivity rows')
                tested+=1
            page.locator('#penalty').fill('1')
            page.select_option('#unit','rate')
            check('%' in page.locator('#mainTable tbody tr:first-child td:nth-child(2)').inner_text(),'rate toggle')
            page.select_option('#unit','count')
            for k in ('#choice','#base'):
                for a in page.locator(k+' option').evaluate_all('(items)=>items.map(x=>x.value)'):
                    page.select_option(k,a)
                    check('undefined' not in page.locator('#overview').inner_text(),'unknown comparison')
                    tested+=1
        page.locator('[data-page="transfer"]').click()
        check(page.locator('#bodyExt tr').count()==32,'external cardinality')
        page.screenshot(path=str(LOCAL/'external.png'))
        for other in page.locator('#other option').evaluate_all('(items)=>items.map(x=>x.value)'):
            page.select_option('#other',other)
            page.select_option('#extPool','all')
            if other=='direct':check(page.locator('#bodyExt tr').count()==18,'control count')
            for key in page.locator('#extPool option').evaluate_all('(items)=>items.map(x=>x.value)'):
                page.select_option('#extPool',key)
                check(page.locator('#bodyExt tr').count()>0,'empty paper filter')
                tested+=1
        for name,fname,title in [('detail','main_evaluation','主实验与六方法同题对照'),('protocol','paper_comparison','论文原数据集迁移对照')]:
            page.locator('[data-page="'+name+'"]').click()
            check(page.locator('#'+name+' table').count()>=6,'missing tables')
            page.screenshot(path=str(LOCAL/(name+'.png')))
            target=OUT/(fname+'.pdf')
            layout=prepare_print(page,name)
            print('Print groups',layout)
            footer='<div style="width:100%;font:10px Microsoft YaHei;color:#47646e;padding:0 12mm;display:flex;justify-content:space-between"><span>A2　 /　'+title+'　 /　 2026.12.15</span><div><span class="pageNumber"></span>　/　<span class="totalPages"></span></div></div>'
            page.pdf(path=str(target),format='A4',landscape=True,print_background=True,prefer_css_page_size=True,display_header_footer=True,
                     header_template='<span></span>',footer_template=footer)
            with fitz.open(target) as pdf:
                check(len(layout)==len(pdf)==(10 if name=='detail' else 8),'unexpected pagination '+str(len(pdf)))
                lengths=[]
                for i,doc in enumerate(pdf):
                    t=doc.get_text()
                    lengths.append(len(t))
                    check(len(t)>70 and 'undefined' not in t,'print missing')
                    check(all(not l.get('file') for l in doc.get_links()),'local reference in PDF')
                    doc.get_pixmap(matrix=fitz.Matrix(1.15,1.15),alpha=False).save(LOCAL/(fname+'_'+str(i+1)+'.png'))
            print(fname,lengths)
            files[fname]=dict(sha256=filehash(target),pages=len(lengths))
            page.emulate_media(media='screen')
            page.reload()
        for width,height in ((1366,768),(390,850)):
            page.set_viewport_size({'width':width,'height':height})
            for tag in ('overview','transfer','detail','protocol'):
                page.locator('[data-page="'+tag+'"]').click()
                if tag=='overview':page.locator('[data-pool="L"]').click()
                excess=page.evaluate('document.documentElement.scrollWidth-window.innerWidth')
                check(excess<=1,'outside viewport '+str((width,tag,excess)))
                if width==390 and tag=='overview':page.screenshot(path=str(LOCAL/'mobile.png'))
                tested+=1
        context.close()
        br.close()
    check(not issues,str(issues))
    write(OUT/'report_checks.json',dict(views_tested=tested,report=filehash(OUT/'report.html'),documents=files,
                    page_errors=issues,network_requests=0))
    print('Offline interaction checks:',tested)
if __name__=='__main__':test()
