'use strict';
// Coordinates in inches; native preset line with explicit flips. Compatible with tested PptxGenJS 4.0.0.
const EPS=1e-7;
const strokes = require('../design-system/connector-strokes.json');
function strokeWidth(options) {
  const {role, width} = options;
  if (role !== undefined && !Object.hasOwn(strokes.width_pt, role)) throw Error('Unknown connector role: ' + role);
  const pt = width ?? (role ? strokes.width_pt[role] : 1.6);
  if (!Number.isFinite(pt) || pt <= 0) throw RangeError('Line width must be positive points');
  return pt;
}
function arrow(slide, from, to, options={}) {
  const [x1,y1]=from, [x2,y2]=to;
  if (![x1,y1,x2,y2].every(Number.isFinite) || Math.hypot(x2-x1,y2-y1)<EPS) throw Error('Degenerate directed edge');
  const {name, color='0B79BA', dashType='solid'}=options;
  if (options.role === 'guide') throw Error('Use an undirected native line for a guide');
  const width = strokeWidth(options);
  if (options.role && Math.hypot(x2-x1, y2-y1) * 72 < width * strokes.min_directed_length_in_stroke_widths) {
    throw RangeError('Arrow has insufficient visible shaft length. Increase node spacing or choose a narrower line.');
  }
  if (!name) throw Error('Directed edge must have unique name');
  slide.addShape('line', {x:Math.min(x1,x2),y:Math.min(y1,y2),w:Math.abs(x2-x1),h:Math.abs(y2-y1),flipH:x2<x1,flipV:y2<y1,objectName:name,line:{color,width,dashType,endArrowType:'triangle'}});
}
function center(b){ return [b.x+b.w/2,b.y+b.h/2]; }
function boundary(box, toward, gap=0.025) {
  if (![box.x,box.y,box.w,box.h,...toward].every(Number.isFinite) || box.w<=0 || box.h<=0) throw Error('Invalid node box');
  const [cx,cy]=center(box),dx=toward[0]-cx,dy=toward[1]-cy, len=Math.hypot(dx,dy);
  if(len<EPS) throw Error('Overlapping/coincident centers');
  const t=Math.min(dx===0?Infinity:box.w/2/Math.abs(dx),dy===0?Infinity:box.h/2/Math.abs(dy));
  return [cx+dx*t+dx/len*gap,cy+dy*t+dy/len*gap];
}
function connect(slide, fromBox, toBox, options={}) {
  const width = strokeWidth(options);
  // Without a role, preserve the geometry of previously authored component calls.
  const gap = options.gapIn ?? (options.role ? Math.max(strokes.outside_gap_floor_in, width * strokes.gap_in_stroke_widths / 72) : 0.025);
  if (!Number.isFinite(gap) || gap < 0) throw RangeError('Endpoint gap must be non-negative inches');
  const a=boundary(fromBox,center(toBox),gap),b=boundary(toBox,center(fromBox),gap);
  const ca=center(fromBox),cb=center(toBox);
  if((b[0]-a[0])*(cb[0]-ca[0])+(b[1]-a[1])*(cb[1]-ca[1])<=0) throw Error('Nodes overlap or connector space is too small');
  arrow(slide,a,b,options);
}
function node(slide, box, {name,text,fill='E9F3F9',color='103451',fontFace='Noto Sans CJK SC',fontSize=18}={}) {
  if(!name) throw Error('node requires name');
  slide.addShape('roundRect',{...box,rectRadius:0.12,objectName:name,line:{color:fill,transparency:100},fill:{color:fill}});
  slide.addText(text||'',{...box,objectName:name+'__label',fontFace,fontSize,bold:true,color,align:'center',valign:'mid',margin:0.08,breakLine:false});
}
function contain(iw,ih,box){
  if(![iw,ih,box.x,box.y,box.w,box.h].every(Number.isFinite)||Math.min(iw,ih,box.w,box.h)<=0) throw Error('Invalid image size');
  const s=Math.min(box.w/iw,box.h/ih),w=iw*s,h=ih*s;
  return {x:box.x+(box.w-w)/2,y:box.y+(box.h-h)/2,w,h};
}
const defaultMargins = require('../design-system/content-margins.json');

function contentFrame(pageFamily = 'standard', layout = defaultMargins, slideWidthIn = 40 / 3) {
  const margin = layout.margin_by_family_in?.[pageFamily] ?? layout.margin_in ?? defaultMargins.margin_in;
  if (!Number.isFinite(slideWidthIn) || !Number.isFinite(margin) || margin < 0 || 2 * margin >= slideWidthIn) {
    throw new RangeError('Content margins must leave a positive usable width in inches');
  }
  return {x: margin, w: slideWidthIn - 2 * margin};
}

function title(slide, heading, subtitle, theme={}) {
  const {fontFace='Noto Sans CJK SC', ink='112E46', muted='476379', pageFamily, layout, slideWidthIn} = theme;
  const frame = contentFrame(pageFamily, layout, slideWidthIn);
  slide.addText(heading,{...frame,y:.48,h:.65,fontFace,fontSize:30,bold:true,color:ink,margin:0});
  if (subtitle) slide.addText(subtitle,{...frame,y:1.22,h:.42,fontFace,fontSize:15,color:muted,margin:0});
}
module.exports={arrow,connect,boundary,center,node,contain,title,contentFrame};
