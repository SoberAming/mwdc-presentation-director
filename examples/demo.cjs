'use strict';
// Synthetic visual regression fixture, not an art-directed production deck.
const pptxgen=require('pptxgenjs'), fs=require('node:fs'),path=require('node:path');
const {execFileSync}=require('node:child_process');
const kit=require('../scripts/design-kit.cjs');
const out=path.resolve(process.argv[2]||'demo-output');fs.mkdirSync(out,{recursive:true});
const p=new pptxgen();p.layout='LAYOUT_WIDE';p.author='Presentation Director';p.subject='Synthetic fixture';const fontFace='Noto Sans CJK SC';p.theme={headFontFace:fontFace,bodyFontFace:fontFace,lang:'zh-CN'};
let s=p.addSlide();s.background={color:'102D46'};s.addText('设计示例  /  VISUAL REGRESSION',{x:.7,y:.65,w:10,h:.4,fontFace,fontSize:16,color:'53C7EA',margin:0});s.addText('用证据指导\n下一轮行动',{x:.7,y:2.0,w:6.8,h:2.1,fontFace,fontSize:43,bold:true,color:'FFFFFF',margin:0,breakLine:false});s.addShape('ellipse',{x:9.0,y:2.0,w:3.2,h:3.2,fill:{color:'155479'},line:{color:'38B1DD',width:2}});s.addText('验证',{x:9,y:2,w:3.2,h:3.2,fontFace,fontSize:30,color:'FFFFFF',align:'center',valign:'mid',margin:0});s.addText('仅用于 Skill 的技术演示，不代表客户成果。',{x:.7,y:6.65,w:10,h:.35,fontFace,fontSize:14,color:'A9C7DB',margin:0});
s=p.addSlide();kit.title(s,'闭环是明确的方向关系','观察 → 计划 → 执行 → 复核 → 观察；示例无业务数据。');
const boxes={observe:{x:2,y:2.15,w:2.7,h:1.05},plan:{x:8.6,y:2.15,w:2.7,h:1.05},act:{x:8.6,y:5.05,w:2.7,h:1.05},review:{x:2,y:5.05,w:2.7,h:1.05}};
const es=[['observe','plan'],['plan','act'],['act','review'],['review','observe']];const manifest={edges:[]};for(const [a,b] of es){const name='edge__'+a+'__'+b;kit.connect(s,boxes[a],boxes[b],{name,color:'0B79BA',width:2.4,dashType:a==='review'?'dash':'solid'});manifest.edges.push({slide:2,edge:name,from:'node__'+a,to:'node__'+b});}
for(const [k,label] of Object.entries({observe:'观察',plan:'计划',act:'执行',review:'复核'}))kit.node(s,boxes[k],{name:'node__'+k,text:label});s.addText('持续改进',{x:5.25,y:3.5,w:2.8,h:1.0,fontFace,fontSize:26,bold:true,color:'102D46',align:'center',valign:'mid'});
s=p.addSlide();kit.title(s,'同口径阶段对比','合成演示数据；不是实际业绩。');s.addChart(p.ChartType.bar,[{name:'提及率（示例）',labels:['基线','复测'],values:[30,52]}],{x:1,y:1.9,w:7.8,h:4.9,barDir:'col',showLegend:false,showValue:true,showCatName:false,valAxisMinVal:0,valAxisMaxVal:100,valAxisMajorUnit:20,valAxisLabelFormatCode:'0"%"',dataLabelFormatCode:'0"%"',chartColors:['0B79BA'],catAxisLabelFontFace:fontFace,valAxisLabelFontFace:fontFace,showTitle:false});s.addText('+22 个百分点',{x:9.1,y:3.0,w:3.6,h:.8,fontFace,fontSize:30,color:'0B79BA',bold:true,margin:0});s.addText('52% − 30%\n同一指标、同一单位',{x:9.1,y:3.95,w:3.5,h:1.0,fontFace,fontSize:17,color:'476379',margin:0});
async function saveExample() {
  const deckPath = path.join(out, 'demo.pptx');
  await p.writeFile({fileName: deckPath});
  const python = process.env.PYTHON || (process.platform === 'win32' ? 'python' : 'python3');
  execFileSync(python, [path.join(__dirname, 'rebuild_masters.py'), deckPath], {stdio: 'inherit'});
  fs.writeFileSync(path.join(out, 'edges.json'), JSON.stringify(manifest, null, 2));
}

saveExample().catch(error => {
  console.error(error.message);
  process.exitCode = 1;
});
