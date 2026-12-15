function peaks(buffer){
  const bins=new Array(1200).fill(0);
  for(let ch=0;ch<buffer.numberOfChannels;ch++){
    const a=buffer.getChannelData(ch);
    for(let i=0;i<a.length;i+=4){
      const j=Math.floor(i*bins.length/a.length);
      bins[j]=Math.max(bins[j],Math.abs(a[i]));
    }
  }
  const peak=Math.max(.00001,...bins);
  return bins.map(x=>100*(x/peak)**.61);
}
function setupImport(){
  const input=$('#imports'),drop=$('#drop'),hint=$('#hint');
  async function openFiles(files){
    if(input.disabled||!files.length)return;
    input.disabled=true;
    const ctx=new AudioContext({sampleRate:48000});
    try{
      let frames=0;
      const data=[];
      for(const f of files){
        hint.textContent='正在读取 '+f.name;
        const x=await ctx.decodeAudioData(await f.arrayBuffer());
        frames=Math.max(x.length,frames);data.push(x);
      }
      const local=files.map((f,i)=>{
        const buffer=ctx.createBuffer(2,frames,48000),x=data[i];
        for(let k=0;k<2;k++)buffer.getChannelData(k).set(x.getChannelData(Math.min(k,x.numberOfChannels-1)));
        data[i]=null;
        return {id:'local-'+i,label:f.name.replace(/\.[^.]+$/,''),buffer,wave:peaks(buffer),backing:1};
      });
      const id='local-'+files.map(f=>f.name+'-'+f.size).join('|');
      addLocal({id,local:true,title:files[0].name.replace(/\.[^.]+$/,''),seconds:frames/48000,rate:48000,
        leads:[local[0]],tracks:local.slice(1),cues:[['全曲',0]]});
      hint.textContent='文件仅在本地处理，刷新前请导出混音。';
    }catch(e){console.error(e);hint.textContent='载入失败，请选择浏览器支持的音频文件。'}
    finally{input.value='';input.disabled=false;ctx.close()}
  }
  input.onchange=()=>openFiles([...input.files]);
  drop.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();input.click()}};
  drop.ondragover=e=>{e.preventDefault();drop.classList.add('over')};
  drop.ondragleave=()=>drop.classList.remove('over');
  drop.ondrop=e=>{e.preventDefault();drop.classList.remove('over');openFiles([...e.dataTransfer.files])};
}
function mountStudio(project,root,tools,args){
'use strict';
const $=s=>root.querySelector(s)||tools.querySelector('[data-action="'+s.slice(1)+'"]'), el=(tag,text,cls)=>{
  const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n;
};
const clamp=(x,min,max)=>Math.max(min,Math.min(max,x));
const time=t=>[Math.floor(t/60),Math.floor(t%60)].map(n=>String(n).padStart(2,'0')).join(':');
const icon=id=>'<svg aria-hidden="true"><use href="#'+id+'"/></svg>';
const btn=(title,fn,cls)=>{const b=el('button',title,cls);b.onclick=fn;return b};
const status=t=>$('#status').textContent=t;

const {id,title,seconds,rate,cues,leads}=project;
const base='output/'+id+'/stems/';
const initial=()=>({db:0,pan:0,mute:false,solo:false});
const colors=trackColors;
const tracks=[project.local?leads[0]:{id:'lead',label:project.leadLabel||'主奏'},...project.tracks].map((t,i)=>({
  ...t,...initial(),color:colors[i%colors.length],custom:null
}));
const storeKey='musicstudio.mix.v1.'+id;
let lead=leads.find(x=>x.id==='lead-'+args.get('lead'))||leads[0];
let vol=clamp(args.has('vol')?Number(args.get('vol'))||0:.8,0,1);
let offset=clamp(Number(args.get('t'))||0,0,seconds),origin=0,playing=false,loop=-1,section=-1;
let presetList=[],exporting=false,ready=false,busy=false;
const ac=new AudioContext({sampleRate:rate});
const master=ac.createGain(),split=ac.createChannelSplitter(2);
const meters=[ac.createAnalyser(),ac.createAnalyser()], samples=new Float32Array(1024);
master.connect(split);
meters.forEach((a,i)=>{a.fftSize=1024;split.connect(a,i)});
const ceiling=Float32Array.from({length:32769},(_,i)=>{
  const x=i/16384-1,a=Math.abs(x);
  return a<=.91?x:Math.sign(x)*(.91+.075*Math.tanh((a-.91)/.075));
});
function bus(ctx){
  const limit=ctx.createWaveShaper();limit.curve=ceiling;return limit;
}
const main=bus(ac);main.connect(master);master.connect(ac.destination);
function audible(t){return !t.mute && (t.solo||!tracks.some(x=>x.solo))}
function source(t){return t.custom||(t===tracks[0]?lead:t)}
function level(t){
  return audible(t)&&t.db>-60 ? 10**(t.db/20)*(t===tracks[0]?1:lead.backing) : 0;
}
function route(ctx,t,dest){
  const src=ctx.createBufferSource(),gain=ctx.createGain(),pan=ctx.createStereoPanner();
  src.buffer=source(t).buffer;
  gain.gain.value=level(t);pan.pan.value=t.pan/100;
  src.connect(pan).connect(gain).connect(dest);
  return {src,gain,pan};
}
const now=()=>playing?clamp(ac.currentTime-origin,0,seconds):offset;
function stop(){
  offset=now();playing=false;
  for(const t of tracks)if(t.node){t.node.src.stop();t.node.src.disconnect();t.node=null}
  $('#play').innerHTML=icon('playMark');$('#play').setAttribute('aria-label','播放');
}
function play(){
  if(!ready||busy)return;
  if(ac.state!=='running')ac.resume().catch(()=>status('请再次点击播放以开启音频'));
  if(playing)stop();
  if(offset>=seconds-.002)offset=0;
  const at=ac.currentTime+.025;
  for(const t of tracks){
    t.node=route(ac,t,main);
    t.node.src.start(at,offset);
  }
  origin=at-offset;playing=true;
  $('#play').innerHTML=icon('pauseMark');$('#play').setAttribute('aria-label','暂停');
}
function toggle(){if(playing)stop();else play()}
function cueAt(t){return cues.reduce((n,c,i)=>t+.00001>=c[1]?i:n,0)}
function seek(t){
  const resume=playing;stop();offset=clamp(t,0,seconds);
  if(loop>=0)loop=cueAt(offset);
  if(resume)play();
  drawTime();
}
function drawTime(){
  let t=now();
  if(playing&&loop>=0 && t>=(cues[loop+1]?.[1]??seconds)){stop();offset=cues[loop][1];play();t=offset}
  if(playing&&t>=seconds){stop();offset=0;t=0}
  const index=cueAt(t);
  if(section!==index){
    section=index;
    $('#section').textContent=cues[section][0];
    [...$('#cues').children].forEach((b,i)=>b.setAttribute('aria-current',i===section));
  }
  $('#time').textContent=time(t);
  const lane=$('#ticks');
  $('#playhead').style.left=lane.offsetLeft+lane.clientWidth*t/seconds+'px';
  $('#desk').style.setProperty('--cursor',(100*t/seconds)+'%');
  lane.setAttribute('aria-valuenow',Math.round(t));lane.setAttribute('aria-valuetext',time(t));
}
let anim=0;
function frame(){
  if(playing)drawTime();
  meters.forEach((a,i)=>{
    a.getFloatTimeDomainData(samples);
    let peak=0;for(const x of samples)peak=Math.max(peak,Math.abs(x));
    const bar=$('.meter').children[i];
    bar.style.clipPath='inset(0 '+clamp(-42*Math.log10(peak+.000001),0,100)+'% 0 0)';
  });
  anim=requestAnimationFrame(frame);
}
function trackPan(t){return t.pan===0?'居中':(t.pan<0?'L ':'R ')+Math.abs(t.pan)}
function range(input,v,mid){
  input.value=v;
  const pct=100*(v-input.min)/(input.max-input.min);
  input.style.setProperty('--lo',Math.min(pct,mid)+'%');
  input.style.setProperty('--hi',Math.max(pct,mid)+'%');
}
function volume(v){
  vol=v;master.gain.setTargetAtTime(v,ac.currentTime,.012);
  $('#volumeLabel').textContent=Math.round(v*100)+'%';range($('#volume'),v*100,0);
}
function update(){
  for(const t of tracks){
    t.row.classList.toggle('off',!audible(t)||t.db===-60);
    for(const key of ['mute','solo'])t[key+'Btn'].setAttribute('aria-pressed',t[key]);
    range(t.fader,t.db,0);range(t.balance,t.pan,50);
    t.fader.previousSibling.textContent=t.db<=-60?'−∞ dB':(t.db>0?'+':'')+t.db.toFixed(1)+' dB';
    t.balance.previousSibling.textContent=trackPan(t);
    if(t.node){
      t.node.gain.gain.setTargetAtTime(level(t),ac.currentTime,.008);
      t.node.pan.pan.setTargetAtTime(t.pan/100,ac.currentTime,.01);
    }
  }
}
function wave(t){
  const c=t.canvas,w=c.clientWidth,h=c.clientHeight,r=devicePixelRatio||1;
  if(!w||!h)return;
  c.width=w*r;c.height=h*r;
  const g=c.getContext('2d');g.scale(r,r);
  g.fillStyle=t.color+'11';g.fillRect(0,4,w,h-8);
  g.fillStyle='#1f33491a';
  for(let n=0;n<seconds;n+=15)g.fillRect(n/seconds*w,0,1,h);
  g.fillStyle='#1f33491f';g.fillRect(0,h/2,w,1);
  const bins=source(t).wave;
  g.fillStyle=t.color;
  for(let x=0;x<w;x+=2){
    const i=Math.floor(x/w*bins.length),j=Math.ceil((x+2)/w*bins.length);
    const a=Math.max(...bins.slice(i,j))*.0042*h;
    if(a)g.fillRect(x,h/2-a,1.55,2*a);
  }
}
function redraw(){
  const ruler=$('#ticks');ruler.replaceChildren();
  let step=ruler.clientWidth>800?15:ruler.clientWidth>390?30:60;
  for(let i=0;i<seconds;i+=step){
    if(i && ruler.clientWidth*(1-i/seconds)<42)break;
    const n=el('span',time(i));n.style.left=100*i/seconds+'%';ruler.append(n);
  }
  tracks.forEach(wave);drawTime();
}
function scrubbing(lane){
  const move=e=>{const b=lane.getBoundingClientRect();seek(seconds*(e.clientX-b.left)/b.width)};
  lane.onpointerdown=e=>{if(e.button!==0)return;lane.setPointerCapture(e.pointerId);move(e)};
  lane.onpointermove=e=>{if(lane.hasPointerCapture(e.pointerId))move(e)};
}
function slider(t,key,min,max,step,label,cls){
  const wrap=el('label',undefined,cls),input=el('input');input.type='range';
  Object.assign(input,{min,max,step});
  input.setAttribute('aria-label',t.label+label);
  input.oninput=()=>{t[key]=Number(input.value);update()};
  input.ondblclick=()=>{t[key]=0;update()};
  wrap.append(el('output'),input);return wrap;
}
const select=el('select');
select.setAttribute('aria-label','主奏乐器');
for(const l of leads)select.add(new Option(l.label,l.id));
select.value=lead.id;
function channel(t,i){
  const row=t.row=el('div',undefined,'grid channel');row.style.setProperty('--color',t.color);
  const strip=el('div',undefined,'strip'),badge=el('div',undefined,'badge'),names=el('div',undefined,'names');
  badge.innerHTML=icon(root.getElementById(t.id)?t.id:'lead');
  names.append(el('strong',t.label));
  if(!i&&!project.local)names.append(select);
  else {
    t.replace=btn('更换音源',()=>replaceTrack(t),'replace');names.append(t.replace);
  }
  strip.append(badge,names);
  for(const [k,name] of [['mute','静音'],['solo','独奏']]){
    const b=t[k+'Btn']=btn(k[0].toUpperCase(),()=>{t[k]=!t[k];update()},'ms '+k);
    b.title=t.label+' · '+name;b.setAttribute('aria-label',b.title);strip.append(b);
  }
  const lane=el('div',undefined,'lane');t.canvas=el('canvas');lane.append(t.canvas);scrubbing(lane);
  const controls=el('div',undefined,'knobs');
  const pan=slider(t,'pan',-100,100,1,'声像','pan'),gain=slider(t,'db',-60,6,.5,'音量','fader');
  t.fader=gain.lastChild;t.balance=pan.lastChild;
  controls.append(pan,gain);row.append(strip,lane,controls);$('#rows').append(row);
}

// Local classic scripts load in file:// pages without a server or fetch permission.
function receive(name,parts){
  const tag=document.currentScript;
  const entry=tag?.stem;
  if(!entry)return;
  try{
    const length=parts.reduce((n,p)=>n+3*p.length/4,0);
    const data=new Uint8Array(length);
    let pos=0;
    for(const part of parts){
      const bytes=atob(part);
      for(let k=0;k<bytes.length;k++)data[pos++]=bytes.charCodeAt(k);
    }
    entry.resolve(ac.decodeAudioData(pos===length?data.buffer:data.buffer.slice(0,pos)));
  }catch(e){entry.reject(e)}
};
async function load(t){
  if(t.buffer)return;
  if(t.loading)return t.loading;
  const tag=el('script');
  try{
    t.loading=new Promise((resolve,reject)=>{
      tag.stem={resolve,reject};
      tag.receive=receive;
      tag.src=base+t.id+'.js';
      tag.onerror=()=>reject(new Error('无法读取 '+t.id));
      tag.onload=()=>reject(new Error('分轨文件格式错误'));
      document.head.append(tag);
    });
    const decoded=await t.loading;
    if(decoded.length!==Math.round(seconds*rate)||decoded.numberOfChannels!==2)throw Error('分轨长度或声道不一致');
    t.buffer=decoded;
  }finally{
    tag.remove();t.loading=null;
  }
}
function loading(b){
  busy=b;
  $('#play').disabled=$('#export').disabled=select.disabled=b;
  $('#presets').disabled=$('#reset').disabled=b;
}
async function init(){
  loading(true);
  try{
    let n=0;
    const list=[lead,...tracks.slice(1)];
    for(const t of list){
      status('正在载入 '+t.label+' · '+(++n)+' / '+list.length);
      await load(t);
    }
    ready=true;status(project.local?'分轨就绪 · 本地音频':project.leadLabel?'分组试听 · 主奏组含钢琴和少量吉他':project.preview?'分轨就绪 · MP3 预览':'分轨就绪 · 48 kHz / 24 bit');
  }catch(e){status('载入失败，请检查分轨文件并刷新 · '+e.message)}
  finally{loading(false);if(!ready)$('#play').disabled=$('#export').disabled=true}
}
async function swap(next,settings){
  if(busy||!next)return;
  loading(true);
  try{
    if(next!==lead)status('正在载入'+next.label+'…');
    await load(next);
    const resume=playing;stop();lead=next;
    if(settings)settings();
    update();redraw();
    status(project.local?'已应用设置':'当前主奏 · '+lead.label);
    loading(false);
    if(resume)play();
  }catch(e){status('切换失败 · '+e.message)}
  finally{select.value=lead.id;loading(false)}
}
select.onchange=()=>swap(leads.find(l=>l.id===select.value));
const modal=$('#modal'),content=$('#content');
function dialog(name){
  $('#modal h2').textContent=name;content.replaceChildren();
  if(!modal.open)modal.showModal();
}
function replaceWith(t,custom){
  const resume=playing;stop();t.custom=custom;t.replace.textContent=custom?.label||'更换音源';
  t.replace.title=custom?.label||'载入对齐的本地音频';wave(t);if(resume)play();
}
function replaceTrack(t){
  if(!ready||busy)return;
  dialog('更换音源 · '+t.label);
  const file=el('input');file.type='file';file.accept='audio/*';
  const note=el('p','导入一条从 00:00 起对齐的录音，短于全曲将补静音，超出部分会裁掉。替换仅在本次打开时有效。');
  file.onchange=async()=>{
    if(!file.files.length)return;
    const f=file.files[0];file.disabled=true;note.textContent='正在读取音频…';
    try{
      const x=await ac.decodeAudioData(await f.arrayBuffer());
      const buf=ac.createBuffer(2,Math.round(seconds*rate),rate);

      for(let k=0;k<2;k++){
        const a=buf.getChannelData(k);
        a.set(x.getChannelData(Math.min(k,x.numberOfChannels-1)).subarray(0,a.length));
      }
      if(!modal.open||!file.isConnected)return;

      replaceWith(t,{buffer:buf,label:f.name,wave:peaks(buf)});
      modal.close();status('已替换'+t.label+' · '+f.name);
    }catch(e){note.textContent='无法解码此文件，请选择 WAV、MP3 或 FLAC';file.disabled=false}
  };
  content.append(note,file);
  if(t.custom)content.append(btn('恢复原音轨',()=>{replaceWith(t,null);modal.close()}));
}
function persist(list){
  try{localStorage.setItem(storeKey,JSON.stringify(list));presetList=list;return true}
  catch(e){content.append(el('p','本地存储不可用，无法保存方案。'));return false}
}
function presets(){
  dialog('混音方案');
  const line=el('div',undefined,'line'),name=el('input');name.type='text';name.maxLength=36;name.placeholder='方案名称';
  line.append(name,btn('保存当前',()=>{
    const label=name.value.trim()||'混音 '+(presetList.length+1);
    if(presetList.some(x=>x.name===label)){name.setCustomValidity('请使用新的名称');name.reportValidity();return}
    const state=tracks.map(({id,db,pan,mute,solo})=>({id,db,pan,mute,solo}));
    if(persist([{name:label,lead:lead.id,state},...presetList])){
      modal.close();status('已保存 · '+label);
    }
  },'primary'));
  name.oninput=()=>name.setCustomValidity('');
  content.append(line,el('p','在当前浏览器保存主奏、音量、声像、静音和独奏状态。外部录音不随方案保存。'));
  presetList.forEach((p,i)=>{
    const row=el('div',undefined,'row');
    row.append(el('span',p.name),btn('载入',()=>{
      modal.close();
      swap(leads.find(l=>l.id===p.lead)||leads[0],()=>{
        tracks.forEach(t=>{
          const n=p.state.find(s=>s.id===t.id)||initial();
          Object.assign(t,{db:clamp(+n.db||0,-60,6),pan:clamp(+n.pan||0,-100,100),mute:!!n.mute,solo:!!n.solo});
        });
      });
    }),btn('删除',e=>{
      if(e.target.textContent==='删除'){e.target.textContent='确认删除';return}
      if(persist(presetList.filter((_,k)=>k!==i)))presets();
    }));
    content.append(row);
  });
  name.focus();
}
try{const saved=JSON.parse(localStorage.getItem(storeKey));if(Array.isArray(saved))presetList=saved.filter(x=>x&&Array.isArray(x.state))}catch{}
function download(blob,filename){
  const a=el('a');a.href=URL.createObjectURL(blob);a.download=filename;
  document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(a.href),90000);
}
function wavBlob(buffer){
  const data=new ArrayBuffer(44+buffer.length*6),v=new DataView(data);
  const chars=(i,s)=>{for(let k=0;k<s.length;k++)v.setUint8(i+k,s.charCodeAt(k))};
  chars(0,'RIFF');v.setUint32(4,data.byteLength-8,true);chars(8,'WAVEfmt ');
  v.setUint32(16,16,true);v.setUint16(20,1,true);v.setUint16(22,2,true);
  v.setUint32(24,rate,true);v.setUint32(28,rate*6,true);v.setUint16(32,6,true);
  v.setUint16(34,24,true);chars(36,'data');v.setUint32(40,data.byteLength-44,true);
  for(let k=0;k<2;k++){
    const a=buffer.getChannelData(k);
    for(let i=0,j=44+3*k;i<a.length;i++,j+=6){
      const n=Math.round(clamp(a[i],-1,1)*8388607);
      v.setUint16(j,n&65535,true);v.setUint8(j+2,(n>>16)&255);
    }
  }
  return new Blob([data],{type:'audio/wav'});
}
async function mp3Blob(buffer,progress){
  const enc=new lamejs.Mp3Encoder(2,rate,320),chunks=[];
  const pcm=[0,1].map(k=>Int16Array.from(buffer.getChannelData(k),x=>Math.round(clamp(x,-1,1)*32767)));
  const step=1152*72;
  for(let i=0;i<buffer.length;i+=step){
    chunks.push(enc.encodeBuffer(...pcm.map(x=>x.subarray(i,i+step))));
    progress.textContent='编码 MP3 · '+Math.round(100*i/buffer.length)+'%';
    await new Promise(r=>setTimeout(r,0));
  }
  chunks.push(enc.flush());return new Blob(chunks,{type:'audio/mpeg'});
}
async function bounce(format){
  if(exporting||busy||!ready)return;
  if(!tracks.some(t=>level(t)>0)){status('所有音轨都已静音，请先打开至少一轨');modal.close();return}
  exporting=true;$('#export').disabled=true;dialog('导出混音');
  const note=el('p','正在合成所有可听音轨…');content.append(note);
  const file=title+(project.local?'':' - '+lead.label)+' - 混音.'+format;
  try{
    const ctx=new OfflineAudioContext(2,Math.round(rate*seconds),rate);
    const output=bus(ctx);output.connect(ctx.destination);
    for(const t of tracks)if(level(t)>0)route(ctx,t,output).src.start(0);
    const buf=await ctx.startRendering();
    const blob=format==='wav'?wavBlob(buf):await mp3Blob(buf,note);
    download(blob,file);status('已生成 '+file);
    if(note.isConnected)modal.close();
  }catch(e){status('导出失败 · '+e.message);note.textContent='导出失败 · '+e.message}
  finally{exporting=false;$('#export').disabled=false}
}
function exportMenu(){
  dialog('导出作品');
  const line=el('div',undefined,'line');
  line.append(btn('WAV · 24 bit',()=>bounce('wav'),'primary'));
  if(window.lamejs)line.append(btn('MP3 · 320 kbps',()=>bounce('mp3')));
  content.append(el('p','导出整首当前混音。静音和独奏会生效，监听音量和循环范围不影响文件。'),line,el('strong',project.preview?'独立音轨 · 预览转 WAV':'独立音轨 · 原始 WAV'));
  for(const t of tracks){
    const a=el('a');
    a.textContent=t.label+(!project.local&&t===tracks[0]||t.custom?' · '+source(t).label:'')+'  ↓';
    a.download=title+' - '+(tracks.indexOf(t)+1)+' - '+source(t).label+'.wav';
    if(t.custom||project.local||project.preview){a.href='#';a.onclick=e=>{e.preventDefault();download(wavBlob(source(t).buffer),a.download)}}
    else a.href=base+source(t).id+'.wav';
    content.append(a);
  }
  const credit=el('a','MP3 编码由 LAME 提供','note');credit.href='https://lame.sourceforge.net/';credit.target='_blank';credit.rel='noopener';
  if(window.lamejs)content.append(credit);
}


$('main h1').textContent=title;
$('#count').textContent=tracks.length+' 轨';
$('#meta').textContent=project.local?'本地文件 · 48 kHz':[project.artist,project.key+' 调',project.bpm+' BPM'].join('　·　');
$('#duration').textContent=time(seconds);
tracks.forEach(channel);
cues.forEach(([name,t])=>{const b=btn(name,()=>seek(t));b.title=time(t);$('#cues').append(b)});
$('#play').onclick=toggle;
$('#loop').onclick=()=>{
  loop=loop<0?cueAt(now()):-1;
  $('#loop').setAttribute('aria-pressed',loop>=0);
};
$('#home').onclick=()=>seek(0);
$('#volume').oninput=e=>volume(+e.target.value/100);
$('#clear').onclick=()=>{tracks.forEach(t=>t.mute=t.solo=false);update()};
$('#reset').onclick=()=>swap(leads[0],()=>{
  tracks.forEach(t=>{Object.assign(t,initial());if(t.custom)replaceWith(t,null)});
});
$('#presets').onclick=presets;$('#export').onclick=exportMenu;
$('#close').onclick=()=>modal.close();
const ruler=$('#ticks');
scrubbing(ruler);ruler.tabIndex=0;
ruler.setAttribute('role','slider');ruler.setAttribute('aria-valuemax',seconds);
ruler.setAttribute('aria-label','播放进度');
function keydown(e){
  if(modal.open||e.ctrlKey||e.altKey||e.metaKey||e.composedPath()[0].matches('select,input[type=text]'))return;
  if(e.code==='Space'&&!e.composedPath()[0].matches('button:focus-visible')){
    e.preventDefault();if(!e.repeat)toggle();
  }else if(!e.composedPath()[0].matches('input')&&['ArrowLeft','ArrowRight'].includes(e.key)){
    e.preventDefault();seek(now()+(e.key==='ArrowLeft'?-5:5));
  }
};
const hasBackingOption=leads.some(x=>x.id==='lead-backing');
if(!hasBackingOption&&args.get('lead')==='backing')tracks[0].mute=true;
volume(vol);update();
new ResizeObserver(redraw).observe(ruler);
const loaded=init();
let ticket=0;
return {
  hide(){
    ++ticket;stop();cancelAnimationFrame(anim);
    document.removeEventListener('keydown',keydown);
    return {t:offset,lead:lead.id.slice(5),vol,backing:!hasBackingOption&&args.get('lead')==='backing'&&tracks[0].mute};
  },
  async show(state){
    const serial=++ticket;
    document.addEventListener('keydown',keydown);
    redraw();frame();
    if(state){volume(state.vol);seek(state.t)}
    await loaded;
    if(ticket!==serial || !ready || !state)return;
    const next=leads.find(x=>x.id==='lead-'+state.lead);
    if(next&&next!==lead)await swap(next);
    if(ticket!==serial)return;
    if(!hasBackingOption&&state.lead==='backing'){tracks[0].mute=true;args.set('lead','backing')}
    else if(!hasBackingOption&&args.get('lead')==='backing'){tracks[0].mute=false;args.set('lead',state.lead)}
    update();
  }
};
}
