'use strict';
const $ = s => document.querySelector(s);
const audio = $('audio'), seek = $('#seek'), canvas = $('canvas'), ctx = canvas.getContext('2d');
const narrow = matchMedia('(max-width:860px)');
const clock = t => [Math.floor(t/60), Math.floor(t%60)].map(n=>String(n).padStart(2,'0')).join(':');
const clamp = (v,max) => Math.max(0,Math.min(max,v));
const icon = name => '<svg aria-hidden="true"><use href="#i-'+name+'"/></svg>';
let song, track, index=0, pending=null, version=0, section=-1, loop=-1, animation=0;
let shownTime=-1, waveShape, previousGain=.8;

function element(tag, value, cls) {
  const node=document.createElement(tag);
  if(value!==undefined) node.textContent=value;
  if(cls) node.className=cls;
  return node;
}

// Small, locally drawn sleeve prints. The artwork stays inside the library.
function sleeve(id, i) {
  const covers = {
    'next-dawn':['#a2c9db','<path fill="#f9d3ac" d="M0 13Q25 23 60 10V60H0Z"/><circle cx="36" cy="29" r="13" fill="#fff7cc"/><path fill="#da8873" d="M0 35Q14 22 30 35Q42 37 60 24V60H0Z"/><path fill="#845e72" d="M0 30Q16 34 26 42T60 38V60H0Z"/><path fill="#374359" d="M0 52Q21 50 29 47T60 36V60H0Z"/><path d="M11 13q4 0 6 3 1-4 6-5m-1 10q3 0 4 2 1-3 4-4" fill="none" stroke="#565467" stroke-width="1.3"/>'],
    'little-love-song':['#f5c3ab','<circle cx="42" cy="15" r="9" fill="#fff6db"/><path d="M0 29Q19 20 33 30T60 29V60H0Z" fill="#e78165"/><path d="M0 40Q16 47 30 39T60 42V60H0Z" fill="#904953"/><path fill="#fff6df" d="M27 32 13 18l33 2-13 17-3-10 10-5-13 3z"/>'],
  };
  const [base,print]=covers[id] || ['hsl('+i*53+' 30% 35%)','<circle cx="30" cy="30" r="22" fill="#111"/><circle cx="30" cy="30" r="8" fill="#ff9960"/>'];
  return '<svg class="art" aria-hidden="true" viewBox="0 0 60 60"><rect width="60" height="60" fill="'+base+'"/>'+print+'</svg>';
}

function drawer(open) {
  open=open && narrow.matches;
  document.body.classList.toggle('drawer',open);
  $('.scrim').hidden=!open;
  $('#openLibrary').setAttribute('aria-expanded',open);
  for(const node of [$('header'), $('.workspace')]) node.inert=open;
  if(open) $('#closeLibrary').focus();
  else if(narrow.matches) $('#openLibrary').focus();
}
function library(){
  const query=$('#search').value.trim().toLocaleLowerCase();
  $('#list').replaceChildren();
  let visible=0;
  songs.forEach((s,i)=>{
    const artist=s.artist||'器乐改编';
    const aliases=' '+s.id;
    if(!(s.title+' '+artist+aliases).toLocaleLowerCase().includes(query)) return;
    const btn=element('button',undefined,'song');
    btn.setAttribute('aria-current',i===index);
    btn.title=s.title+' · '+artist;
    btn.innerHTML=sleeve(s.id,i);
    const info=element('div'), name=element('strong',s.title);
    name.lang=/^[a-z]/i.test(s.title)?'en':'zh-CN';
    info.append(name,element('small',artist));
    const bars=element('span',undefined,'bars');
    bars.innerHTML='<i></i>'.repeat(4);
    if(s.mixer){
      const byline=info.lastChild;
      byline.className='byline';
      byline.replaceChildren(element('span',artist),element('span','多音轨','hasMixer'));
    }
    btn.append(info,element('time',clock(Math.round(s.seconds)),'duration'),bars);
    btn.onclick=()=>{
      if(i!==index) change(i);
      if(narrow.matches) drawer(false);
    };
    btn.dataset.index=i;
    $('#list').append(btn);
    visible++;
  });
  $('#noResults').hidden=visible!==0;
  $('#count').textContent=visible;
}

function showDownloads(open){
  $('#files').hidden=!open;
  $('#download').setAttribute('aria-expanded',open);
}
function downloads(){
  showDownloads(false);
  const kinds={'WAV':'无损音频','MP3':'便携音频','主奏 MIDI':'旋律音符','伴奏 WAV':'无损音频','横屏视频':'MP4','竖屏视频':'MP4'};
  $('#files').replaceChildren(element('p',song.title+' · '+track.label));
  Object.entries(track.files).forEach(([label,src])=>{
    const link=element('a',label);
    link.href=src;
    link.download=song.title+' - '+track.label+' - '+src.split('/').pop();
    link.append(element('span',kinds[label]||'下载'));
    link.onclick=()=>showDownloads(false);
    $('#files').append(link);
  });
}

function resize(){
  if(!track||!canvas.clientWidth)return;
  const w=canvas.clientWidth,h=canvas.clientHeight,scale=devicePixelRatio||1;
  canvas.width=Math.round(w*scale);
  canvas.height=Math.round(h*scale);
  ctx.setTransform(scale,0,0,scale,0,0);
  const data=track.wave, count=Math.min(data.length,Math.floor(w/3.6));
  waveShape=new Path2D();
  const step=w/count;
  for(let i=0;i<count;i++){
    const bin=data.slice(Math.floor(i*data.length/count),Math.floor((i+1)*data.length/count));
    const level=Math.max(...bin)/100;
    const height=Math.max(3,h*.96*Math.pow(level,1.56));
    waveShape.moveTo((i+.5)*step,(h-height)/2);
    waveShape.lineTo((i+.5)*step,(h+height)/2);
  }
  ctx.lineCap='round';
  ctx.lineWidth=Math.max(1.7,step*.58);
  draw(position());
}
function draw(t){
  const w=canvas.clientWidth,h=canvas.clientHeight,progress=clamp(t/song.seconds,1);
  ctx.clearRect(0,0,w,h);
  ctx.strokeStyle='#aeb7c2';
  ctx.stroke(waveShape);
  ctx.save();
  ctx.beginPath(); ctx.rect(0,0,progress*w,h); ctx.clip();
  ctx.strokeStyle='#e85527'; ctx.stroke(waveShape);
  ctx.restore();
  $('.seek').style.setProperty('--progress',progress*100+'%');
}
function position(){return pending??audio.currentTime}
function at(t){
  let k=0;
  while(k+1<song.cues.length && song.cues[k+1][1]<=t+.001)k++;
  return k;
}
function loopTo(k){
  loop=k;
  $('#loop').setAttribute('aria-checked',loop>=0);
}
function sync(){
  if(!track)return;
  const t=clamp(position(),song.seconds);
  if(shownTime===t)return;
  shownTime=t;
  seek.value=t;
  $('#now').textContent=clock(t);
  const k=at(t);
  if(k!==section){
    section=k;
    $('#section').textContent=song.cues[k]?.[0]||'';
    [...$('#cues').children].forEach((el,i)=>el.setAttribute('aria-current',i===k));
  }
  draw(t);
}
function showPlay(){
  const playing=!audio.paused;
  document.body.classList.toggle('playing',playing);
  $('#play').innerHTML=icon(playing?'pause':'play');
  $('#play').title=playing?'暂停':'播放';
  $('#play').setAttribute('aria-label',$('#play').title);
}
function updatePlayback(){
  if(!audio.paused && pending===null && loop>=0){
    const boundary=song.cues[loop+1]?.[1]??song.seconds;
    if(audio.currentTime>=boundary)audio.currentTime=song.cues[loop][1];
  }
  sync();
}
function frame(){
  cancelAnimationFrame(animation);
  updatePlayback();
  if(!audio.paused)animation=requestAnimationFrame(frame);
}
function failure(){
  $('#error').textContent='无法播放「'+song.title+' · '+track.label+'」，请检查本地音频文件。';
  $('#error').hidden=false;
  showPlay();
}
function start(){
  const request=version;
  $('#error').hidden=true;
  audio.play().catch(error=>{
    if(request===version && error.name!=='AbortError')failure();
  });
}
function toggle(){if(audio.paused)start();else audio.pause()}
function jump(t){
  t=clamp(t,song.seconds);
  if(loop>=0)loopTo(at(t));
  if(audio.readyState>=1){audio.currentTime=t; pending=null}
  else pending=t;
  sync();
}
function select(next,when=position()){
  if(!next || next===track)return;
  const resume=!audio.paused;
  version++;
  audio.pause();
  track=next;
  pending=when;
  shownTime=-1;
  $('#error').hidden=true;
  audio.src=track.src;
  audio.load();
  [...$('#versions').children].forEach((el,i)=>el.setAttribute('aria-pressed',song.tracks[i]===track));
  downloads(); resize(); sync(); showPlay();
  if(resume)start();
}
function change(i){
  const preferred=track?.id;
  index=(i+songs.length)%songs.length;
  song=songs[index];
  const mixLink=$('#openMixer');
  mixLink.hidden=!song.mixer;
  mixLink.href='#mix/'+song.id;
  if(!$('#libraryView').hidden)$('#modeMix').href=targetMixer();
  section=-1;
  loopTo(-1);
  [...$('#list').children].forEach(btn=>btn.setAttribute('aria-current',Number(btn.dataset.index)===index));
  const active=$('#list [aria-current=true]');
  if(active && !narrow.matches)active.scrollIntoView({block:'nearest'});
  $('#title').textContent=song.title;
  $('#title').lang=/^[a-z]/i.test(song.title)?'en':'zh-CN';
  $('#artist').textContent=song.artist||'器乐改编';
  $('#key').textContent=song.key.replace('b','♭')+' 调';
  $('#bpm').textContent=song.bpm+' BPM';
  $('#engraving').textContent='STEREO • '+String(index+1).padStart(2,'0');
  $('#jump').title='跳至主旋律 · '+clock(song.start);
  document.title=song.title+' · MusicStudio';
  seek.max=song.seconds;
  $('#end').textContent=clock(Math.round(song.seconds));
  $('#versions').replaceChildren();
  song.tracks.forEach(tr=>{
    const btn=element('button');
    btn.innerHTML=icon(tr.id);
    btn.append(document.createTextNode(tr.label));
    btn.onclick=()=>select(tr);
    $('#versions').append(btn);
  });
  $('#cues').replaceChildren();
  song.cues.forEach(([label,t])=>{
    const btn=element('button',undefined,'part');
    btn.append(element('span',label),element('time',clock(t)));
    btn.title=label+' · '+clock(t);
    btn.onclick=()=>{jump(t);start()};
    $('#cues').append(btn);
  });
  $('#loop').disabled=!song.cues.length;
  select(song.tracks.find(tr=>tr.id===preferred)||song.tracks[0],0);
}

audio.onloadedmetadata=()=>{
  if(pending!==null)jump(pending);
};
audio.onplay=()=>{showPlay();frame()};
audio.onpause=()=>{showPlay();frame()};
audio.ontimeupdate=updatePlayback;
audio.onerror=failure;
audio.onended=()=>{
  if(loop>=0){jump(song.cues[loop][1]);start()}
  else{jump(0);showPlay()}
};
seek.oninput=()=>jump(Number(seek.value));
seek.onpointermove=e=>{
  const box=seek.getBoundingClientRect();
  const px=clamp(e.clientX-box.left,box.width);
  const label=$('#hover');
  label.hidden=false;
  label.textContent=clock(song.seconds*px/box.width);
  label.style.left=Math.min(Math.max(26,px),box.width-26)+'px';
};
seek.onpointerleave=seek.onpointerup=()=>$('#hover').hidden=true;
function volume(v){
  if(v>0)previousGain=v;
  audio.volume=v;
  $('#vol').value=v;
  $('#vol').style.setProperty('--volume',v*100+'%');
  $('#mute').innerHTML=icon(v?'volume':'mute');
  $('#mute').title=v?'静音':'恢复音量';
  $('#mute').setAttribute('aria-label',$('#mute').title);
}
$('#vol').oninput=e=>volume(+e.target.value);
$('#mute').onclick=()=>volume(audio.volume?0:previousGain);
$('#prev').onclick=()=>change(index-1);
$('#next').onclick=()=>change(index+1);
$('#play').onclick=toggle;
$('#jump').onclick=()=>{jump(Math.max(0,song.start-.35));start()};
$('#loop').onclick=()=>loopTo(loop<0?section:-1);
$('#download').onclick=()=>showDownloads($('#files').hidden);
document.addEventListener('click',e=>{if(!e.target.closest('.export'))showDownloads(false)});
$('.export').onfocusout=e=>{if(!$('.export').contains(e.relatedTarget))showDownloads(false)};
$('#shortcuts').onclick=()=>$('#help').showModal();
$('#help button').onclick=()=>$('#help').close();
$('#help').onclick=e=>{
  if(e.target!==$('#help'))return;
  const box=e.target.getBoundingClientRect();
  if(e.clientX<box.left||e.clientX>box.right||e.clientY<box.top||e.clientY>box.bottom)e.target.close();
};
$('#openLibrary').onclick=()=>drawer(true);
$('.scrim').onclick=$('#closeLibrary').onclick=()=>drawer(false);
narrow.addEventListener('change',()=>drawer(false));
$('#search').oninput=library;
$('#clear').onclick=()=>{$('#search').value='';library();$('#search').focus()};
$('#search').onkeydown=e=>{if(e.key==='Enter')$('#list .song')?.click()};
document.addEventListener('keydown',e=>{
  if($('#libraryView').hidden)return;
  if(e.metaKey||e.altKey||e.ctrlKey||$('#help').open||!songs.length)return;
  if(e.key==='Escape'){
    if(!$('#files').hidden){showDownloads(false);$('#download').focus()}
    else if(document.body.classList.contains('drawer'))drawer(false);
    else if(e.target===$('#search') && !e.target.value)e.target.blur();
    return;
  }
  if(e.target===$('#search')||document.body.classList.contains('drawer'))return;
  if(e.key==='/'){e.preventDefault();if(narrow.matches)drawer(true);$('#search').focus();return}
  if(e.target.matches('input') && e.key!==' ')return;
  if(e.key===' '){
    if(e.target.matches('button') && e.target.id!=='play' && e.target.matches(':focus-visible')
       && !e.target.closest('#versions,#cues,#list'))return;
    e.preventDefault();if(!e.repeat)toggle();
  }else if(['ArrowLeft','ArrowRight'].includes(e.key)){
    e.preventDefault();
    const step=e.key==='ArrowRight'?1:-1;
    if(e.shiftKey)change(index+step);
    else jump(position()+5*step);
  }else if(/^[1-4]$/.test(e.key))select(song.tracks[+e.key-1]);
  else if(e.key.toLowerCase()==='l')$('#loop').click();
  else if(e.key.toLowerCase()==='m')$('#mute').click();
});

function initLibrary(){
volume(+$('#vol').value);
library();
$('#total').textContent=songs.reduce((n,s)=>n+s.tracks.filter(t=>t.id!=='backing').length,0)+' 个演奏版本';
if(songs.length){
  const requested=new URLSearchParams(location.search);
  change(Math.max(0,songs.findIndex(s=>s.id===requested.get('song'))));
  if(requested.has('song')){
    select(song.tracks.find(tr=>tr.id===requested.get('lead')));
    jump(Number(requested.get('t'))||0);
    if(requested.has('vol'))volume(clamp(Number(requested.get('vol'))||0,1));
  }
  new ResizeObserver(resize).observe(canvas);
}else{
  $('#title').textContent='曲库为空';
  $('article').inert=true;$('.parts').inert=true;$('#download').disabled=true;
}

}
