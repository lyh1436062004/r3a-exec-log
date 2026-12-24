const fs=require('fs');
const {Document,Packer,Header,Footer,PageNumber,Paragraph,TextRun,ExternalHyperlink,AlignmentType,HeadingLevel,TabStopType,BorderStyle,Table,TableRow,TableCell,TableLayoutType,ShadingType,WidthType,VerticalAlign,LineRuleType}=require('docx');
const cfg=JSON.parse(fs.readFileSync('handbook.json','utf8'));
const refs=cfg.refs;
const blue='105B8B',teal='086861',navy='122F49',dark='1F3547',grey='456073';
const face={ascii:'Arial',hAnsi:'Arial',eastAsia:'微软雅黑',cs:'Arial'}, song={...face,eastAsia:'宋体'};
const run=(text,size=23,opt={})=>new TextRun({text,font:face,size,color:dark,...opt});
const link=(text,url,size,color=blue,bold=false)=>new ExternalHyperlink({link:url,children:[run(text,size,{bold,color,underline:{type:'single',color}})]});
function rich(t,sz,opt={}){
 return t.split(/(\[\d+\])/g).filter(Boolean).map(x=>/^\[\d+\]$/.test(x)?
  new ExternalHyperlink({link:refs[Number(x.slice(1,-1))-1][2],children:[run(x,17,{color:blue,bold:true,superScript:true})]}):run(x,sz,opt))
}
function par(content,sz=23,lh=365,after=60,opts={},other={}){
 return new Paragraph({children:Array.isArray(content)?content:rich(content,sz,opts),spacing:{line:lh,lineRule:LineRuleType.EXACT,before:0,after},widowControl:false,...other})
}
function mkhead(label){
 return new Header({children:[par([run('智能体多模态记忆使用中的幻觉缓解',18,{color:grey,bold:true}),run('\t'+label,18,{color:teal})],18,300,45,{}, {tabStops:[{type:TabStopType.RIGHT,position:9806}],border:{bottom:{style:BorderStyle.SINGLE,color:'BBD5E2',size:7,space:4}}})]})
}
function mkfoot(label){return new Footer({children:[par([run(label,17,{color:grey}),run('\t',17),new TextRun({children:[PageNumber.CURRENT],font:face,color:blue,bold:true,size:19}),run('   /   ',17,{color:grey}),new TextRun({children:[PageNumber.TOTAL_PAGES],font:face,color:grey,size:17})],18,270,0,{}, {tabStops:[{type:TabStopType.RIGHT,position:9806}],border:{top:{style:BorderStyle.SINGLE,size:5,color:'C6DDE7',space:4}}})]})}
const exact=(lh,before,after)=>({line:lh,lineRule:LineRuleType.EXACT,before,after});
function table(x){
 const widths=[3200,2670,3936];const border={style:BorderStyle.SINGLE,size:5,color:'D5E4ED'}; const borders={top:border,bottom:border,left:border,right:border};
 return new Table({width:{size:9806,type:WidthType.DXA},columnWidths:widths,layout:TableLayoutType.FIXED,rows:x.map((row,i)=>new TableRow({tableHeader:i===0,cantSplit:true,children:row.map((v,j)=>new TableCell({borders,width:{size:widths[j],type:WidthType.DXA},shading:{fill:i===0?blue:i%2?'F1F7FA':'FFFFFF',type:ShadingType.CLEAR},margins:{top:92,bottom:85,left:116,right:116},verticalAlign:VerticalAlign.CENTER,children:[par(v,21,317,0,{bold:i===0||j===1,color:i===0?'FFFFFF':j===1?teal:dark})]}))}))})
}
function buildpages(pages,main){
 let ch=[];
 for(let [i,page] of pages.entries()){
 let prose=(main&&i<2); const qa=!main&&i>0&&i<3;
 ch.push(par([run(('0'+(i+1)).slice(-2)+'     ',19,{bold:true,color:teal}),run(page.strap,19,{bold:true,color:teal})],20,330,55,{}, {pageBreakBefore:i>0}));
 ch.push(par(page.title,38,610,154,{color:navy,bold:true},{heading:HeadingLevel.HEADING_1}));
 for(const [k,s] of page.blocks){
 if(k==='h')ch.push(par(s,prose?26:qa?26:26,390,45,{bold:true,color:blue},{heading:HeadingLevel.HEADING_2,spacing:exact(394,prose?138:149,50),keepNext:true}));
 else if(k==='p')ch.push(par(s,26,416,90,{font:song,color:'172B3A'},{indent:{firstLine:500},alignment:AlignmentType.JUSTIFIED}));
 else if(k==='s')ch.push(par(s,25,399,93,{color:dark},{alignment:AlignmentType.JUSTIFIED}));
 else if(k==='lead')ch.push(par(s,26,421,135,{bold:true,color:navy},{indent:{left:200,right:110},border:{left:{style:BorderStyle.SINGLE,color:'148780',size:22,space:6}}}));
 else if(k==='tag')ch.push(par(s,24,371,140,{color:teal,bold:true},{indent:{left:190,right:45},border:{left:{style:BorderStyle.SINGLE,color:'90C8C2',size:13,space:5}}}));
 else if(k==='small')ch.push(par(s,20,317,100,{color:grey}));
 else if(k==='table')ch.push(table(s));
 else if(k==='ref'){
 let r=refs[s-1];
 ch.push(par([run('['+s+']  ',20,{bold:true,color:teal}),link(r[0],r[2],21,blue,true),run('    '+r[1]+'     ',18,{color:teal,bold:true}),run(r[6].replace('第 47 卷第 10 期，8598–8612 页，',''),18,{color:grey})],21,328,20,{}, {keepNext:true}));
 ch.push(par(r[3],21,299,151,{color:dark},{indent:{left:300},alignment:AlignmentType.LEFT}))
 }
 }
 }
 return ch
}
async function doc(base,pages,title,footer,main){
 let document=new Document({creator:'课题资料',title,description:'多模态记忆使用幻觉缓解方法研究 · 开题材料',styles:{default:{document:{run:{font:face,size:23,color:dark},paragraph:{spacing:exact(365,0,60)}}},
 paragraphStyles:[{id:'Heading1',name:'Heading 1',basedOn:'Normal',next:'Normal',quickFormat:true,run:{font:face,size:38,bold:true,color:navy},paragraph:{outlineLevel:0,spacing:exact(610,0,160)}},{id:'Heading2',name:'Heading 2',basedOn:'Normal',next:'Normal',quickFormat:true,run:{font:face,size:25,bold:true,color:blue},paragraph:{outlineLevel:1,spacing:exact(399,130,60)}}]},
 sections:[{properties:{page:{size:{width:11906,height:16838},margin:{top:1085,bottom:1040,left:1050,right:1050,header:510,footer:490}}},headers:{default:mkhead(title)},footers:{default:mkfoot(footer)},children:buildpages(pages,main)}]});
 fs.writeFileSync(base+'.docx',await Packer.toBuffer(document));
}
const range=(a,b)=>Array.from({length:b-a+1},(_,i)=>['ref',i+a])
const bib1={title:'研究依据与直接相关工作',strap:'文献索引　·　链接可打开原文或出版页',blocks:[['small','本稿独立编号，合入开题报告时与全文参考文献统一。星号在答辩幻灯片中表示本次核阅的预印本版本。'],...range(1,13)]}
const bib2={title:'实验设计与补充对照',strap:'文献索引　·　链接可打开原文或出版页',blocks:[['small','论文结果均按各自任务和指标解读，不能直接换算为本课题的幻觉缓解率。'],...range(14,26)]}
Promise.all([doc('writing',[...cfg.research,bib1,bib2],'文献评述与拟创新点','开题报告正文及论证依据　｜　文献编号为本稿独立编号',true),doc('oral',cfg.talk,'答辩随身稿','开题答辩　｜　口头陈述与备用问答',false)]).catch(e=>{console.error(e);process.exit(1)});
