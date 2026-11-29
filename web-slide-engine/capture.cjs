// Static local pages are served from approved bytes under an isolated in-memory origin.
const fs = require('node:fs/promises');
const path = require('node:path');
const crypto = require('node:crypto');
const {chromium} = require('playwright');
const sha = data => crypto.createHash('sha256').update(data).digest('hex');

async function capture(configFile,out) {
  const config=JSON.parse(await fs.readFile(configFile,'utf8')), memo=config.approval;
  const files=new Map();
  for(const item of [memo.html,...memo.assets]){
    const data=await fs.readFile(path.join(config.root,item.path));
    if(sha(data)!==item.sha256)throw Error('static resource changed: '+item.path);
    const url=new URL(item.path.split('/').map(encodeURIComponent).join('/'),'https://approved.invalid/').href;
    files.set(url,{body:data,contentType:item===memo.html?'text/html; charset=utf-8':item.mime});
  }
  const browser=await chromium.launch({headless:true,...(process.env.PPT_CHROMIUM_PATH?{executablePath:process.env.PPT_CHROMIUM_PATH}:{})});
  try{
    const [width,height]=memo.canvas;
    const ctx=await browser.newContext({viewport:{width,height},deviceScaleFactor:1,javaScriptEnabled:false,serviceWorkers:'block',reducedMotion:'reduce'});
    const blocked=[];
    await ctx.route('**/*',async route=>{
      const res=files.get(route.request().url());
      if(!res){blocked.push(route.request().url());return route.abort();}
      await route.fulfill({...res,headers:{'Content-Security-Policy':"default-src 'none'; style-src 'unsafe-inline'; img-src 'self'; script-src 'none'; connect-src 'none'; frame-src 'none'"}});
    });
    const page=await ctx.newPage();
    await page.goto([...files.keys()][0],{waitUntil:'networkidle'});
    await page.evaluate(()=>document.fonts.ready);
    const model=await page.evaluate(()=>{
      const scene=document.querySelector('[data-slide]'),rb=scene.getBoundingClientRect(),bg=getComputedStyle(scene).backgroundColor;
      if(Math.abs(rb.x)>.05||Math.abs(rb.y)>.05||Math.abs(rb.width-innerWidth)>.05||Math.abs(rb.height-innerHeight)>.05)throw Error('the slide must fill the declared canvas');
      if(getComputedStyle(scene).transform!=='none'||getComputedStyle(scene).backgroundImage!=='none')throw Error('put backdrop effects in explicit objects');
      const nodes=[...scene.children];
      function lines(el){
        const rows=[];
        for(const node of el.childNodes){
          if(node.nodeType!==Node.TEXT_NODE)continue;
          const value=node.nodeValue;
          for(let offset=0;offset<value.length;){
            const char=String.fromCodePoint(value.codePointAt(offset));
            const range=new Range();range.setStart(node,offset);range.setEnd(node,offset+char.length);offset+=char.length;
            const box=range.getBoundingClientRect();
            if(box.width===0 && /\s/.test(char))continue;
            let row=rows.at(-1);
            if(!row||Math.abs(row.y-box.y)>1){row={text:'',y:box.y,left:box.left,right:box.right};rows.push(row);}
            row.text+=char;row.left=Math.min(row.left,box.left);row.right=Math.max(row.right,box.right);
          }
        }
        return rows;
      }
      return {background:bg,objects:nodes.map((el,index)=>{
        const cs=getComputedStyle(el),box=el.getBoundingClientRect(),kind=el.dataset.ppt,id=el.id;
        if(!id||!['text','rect','image','raster'].includes(kind))throw Error('one supported kind and stable ID per object');
        if(!box.width||!box.height||box.left<-.1||box.top<-.1||box.right>innerWidth+.1||box.bottom>innerHeight+.1)throw Error(id+': outside slide');
        if(cs.transform!=='none'||cs.position!=='absolute'||cs.display==='none'||cs.visibility!=='visible'||!['auto','0'].includes(cs.zIndex))throw Error(id+': use absolute positions in document stacking order');
        if(kind!=='raster'){
          if(cs.backgroundImage!=='none'||cs.opacity!=='1'||cs.filter!=='none'||cs.boxShadow!=='none'||cs.borderRadius!=='0px'||cs.clipPath!=='none'||cs.mixBlendMode!=='normal')throw Error(id+': effect needs an explicitly approved raster object');
          if(getComputedStyle(el,'::before').content!=='none'||getComputedStyle(el,'::after').content!=='none')throw Error(id+': pseudo element needs a separate object');
          if(['Top','Right','Bottom','Left'].some(k=>parseFloat(cs['border'+k+'Width'])||parseFloat(cs['padding'+k])))throw Error(id+': model border or padding as separate geometry');
        }
        const row={id,kind,box:[box.x,box.y,box.width,box.height],fill:cs.backgroundColor,role:el.dataset.role||''};
        if(kind==='text'){
          if(cs.direction!=='ltr'||cs.writingMode!=='horizontal-tb'||cs.letterSpacing!=='normal'||cs.textAlign!=='left'||cs.textDecorationLine!=='none'||cs.textTransform!=='none'||cs.textIndent!=='0px'||cs.textShadow!=='none')throw Error(id+': unsupported native typography');
          if(!Number.isFinite(parseFloat(cs.lineHeight)))throw Error(id+': supply an explicit line height');
          row.lines=lines(el);if(!row.lines.length)throw Error(id+': empty text');
          if(row.lines.some(l=>l.right>box.right+.5||l.left<box.left-.5||l.y>box.bottom))throw Error(id+': text overflows object');
          row.font=cs.fontFamily.split(',')[0].trim().replace(/^["']|["']$/g,'');row.size=parseFloat(cs.fontSize);row.leading=parseFloat(cs.lineHeight);row.bold=Number(cs.fontWeight)>=600;row.italic=cs.fontStyle==='italic';row.color=cs.color;
          const measure=document.createElement('canvas').getContext('2d');measure.font=cs.fontStyle+' '+cs.fontWeight+' '+cs.fontSize+' '+cs.fontFamily;
          const metrics=measure.measureText('Hg国');row.ascent=Number(metrics.fontBoundingBoxAscent||row.size);row.descent=Number(metrics.fontBoundingBoxDescent||0);
        }else if(kind==='image'){
          if(!(el instanceof HTMLImageElement)||!el.complete||!el.naturalWidth||!el.alt.trim())throw Error(id+': load the approved image and give it a description');
          if(!['cover','fill','contain'].includes(cs.objectFit)||cs.objectPosition!=='50% 50%')throw Error(id+': unsupported fit or focal point');
          row.source=decodeURIComponent(new URL(el.currentSrc).pathname.slice(1));row.fit=cs.objectFit;row.alt=el.alt;
          row.natural=[el.naturalWidth,el.naturalHeight];
        }
        return row;
      })};
    });
    if(blocked.length)throw Error('unapproved resources requested: '+blocked.join(', '));
    await page.screenshot({path:path.join(out,'web.png'),animations:'disabled'});
    for(const obj of model.objects.filter(x=>x.kind==='raster')){
      // Hide siblings and canvas fill so the isolated layer can keep its own alpha.
      const saved=await page.evaluate(id=>{const root=document.querySelector('[data-slide]'),all=[document.documentElement,document.body,root,...root.children];const css=all.map(x=>x.style.cssText);
        for(const e of all.slice(0,3))e.style.setProperty('background','transparent','important');
        for(const e of root.children)if(e.id!==id)e.style.setProperty('visibility','hidden','important');return css;},obj.id);
      const target=page.locator('#'+obj.id);
      await target.screenshot({path:path.join(out,obj.id+'.png'),omitBackground:true,animations:'disabled'});
      await page.evaluate(styles=>{const scene=document.querySelector('[data-slide]');[document.documentElement,document.body,scene,...scene.children].forEach((el,i)=>el.style.cssText=styles[i]);},saved);
    }
    model.browser=await browser.version();
    await fs.writeFile(path.join(out,'measured.json'),JSON.stringify(model,null,2));
  }finally{await browser.close();}
}
capture(process.argv[2],process.argv[3]).catch(e=>{console.error(e.message);process.exitCode=1;});
