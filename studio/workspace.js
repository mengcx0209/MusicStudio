// One navigation history, with a long-lived player and one mixer per opened project.
const trackColors=['#d75b28','#8062c8','#387ac8','#10846f','#b27b19','#c34b78'];
const sessions=new Map();
let route='',recent='',localCount=0,lastMode='projects';
const linkToMix=k=>'#mix/'+k;
function targetMixer(){
  if(lastMode==='projects')return '#projects';
  if(recent && projects[recent]?.local)return linkToMix(recent);
  return song?.mixer?linkToMix(song.id):'#projects';
}
window.receiveStem=(name,data)=>document.currentScript?.receive?.(name,data);
function addLocal(project){
  const key='import-'+(++localCount);
  projects[key]=project;
  listProjects();
  location.hash=linkToMix(key);
}
function listProjects(){
  const list=$('#projects');list.replaceChildren();
  $('#projectCount').textContent=Object.keys(projects).length;
  for(const [key,p] of Object.entries(projects)){
    const a=element('a',undefined,'project');a.href=linkToMix(key);
    const details=element('div',undefined,'projectTitle');
    if(p.local)details.innerHTML='<span class="importArt">'+icon('backing')+'</span>';
    else details.innerHTML=sleeve(key,0);
    const info=element('div');
    info.append(element('strong',p.title),element('small',p.local?'本地导入':p.artist+' · '+p.key+' 调 · '+p.bpm+' BPM'));
    details.append(info,element('time',clock(p.seconds)));
    const preview=element('div',undefined,'preview');
    const lanes=[p.leads[0],...p.tracks];
    for(const [i,t] of lanes.slice(0,6).entries()){
      const bars=element('div');bars.style.color=trackColors[i];
      for(let j=0;j<140;j++){
        const level=Math.max(...t.wave.slice(Math.floor(j*1200/140),Math.ceil((j+1)*1200/140)));
        const bar=element('i');bar.style.height=level+'%';bars.append(bar);
      }
      preview.append(bars);
    }
    const bottom=element('div',undefined,'projectFoot');
    bottom.append(element('span',lanes.length+' 条音轨'),element('b',sessions.has(key)?'继续混音 →':'打开混音台 →'));
    a.append(details,preview,bottom);list.append(a);
  }
}
function mixerSession(key,state){
  const p=projects[key];
  if(!sessions.has(key)){
    const host=element('div'),tools=element('div',undefined,'actions');
    $('#mixView').append(host);$('#mixerTools').append(tools);
    tools.append($('#toolsTemplate').content.cloneNode(true));
    const root=host.attachShadow({mode:'open'});
    root.append($('#mixTemplate').content.cloneNode(true));
    const params=state?new URLSearchParams(state):new URLSearchParams();
    const mixer=mountStudio(p,root,tools,params);
    sessions.set(key,{host,tools,mixer});
  }
  const s=sessions.get(key);s.host.hidden=s.tools.hidden=false;s.mixer.show(state);
}
function navigate(){
  let next=location.hash.slice(1)||document.body.dataset.start;
  let key=next.startsWith('mix/')?next.slice(4):'';
  if(!Object.hasOwn(projects,key)){key='';if(next!=='library')next='projects'}
  if(next===route)return;
  const previous=route, libraryMode=next==='library';
  audio.pause();showDownloads(false);
  if(document.body.classList.contains('drawer'))drawer(false);
  if($('#help').open)$('#help').close();
  if(previous.startsWith('mix/')){
    const s=sessions.get(recent),state=s.mixer.hide();
    s.host.hidden=s.tools.hidden=true;
    if(!projects[recent].local){
      const i=songs.findIndex(x=>x.id===recent);
      if(i!==index)change(i);
      select(song.tracks.find(x=>x.id===(state.backing?'backing':state.lead)));
      jump(state.t);volume(state.vol);
    }
  }
  route=next;
  if(!libraryMode)lastMode=next;
  $('#libraryView').hidden=$('#libraryTools').hidden=!libraryMode;
  $('#projectView').hidden=$('.localTag').hidden=next!=='projects';
  $('#mixView').hidden=$('#mixerTools').hidden=!key;
  $('#modeLibrary').setAttribute('aria-current',libraryMode?'page':'false');
  $('#modeMix').setAttribute('aria-current',libraryMode?'false':'page');
  $('#modeMix').href=libraryMode?targetMixer():'#projects';
  document.body.dataset.view=libraryMode?'library':key?'mix':'projects';
  if(key){
    recent=key;
    const direct=!previous&&new URLSearchParams(location.search);
    const state=direct&&direct.size?{
      t:clamp(+direct.get('t')||0,projects[key].seconds),
      vol:direct.has('vol')?clamp(+direct.get('vol')||0,1):.8,
      lead:direct.get('lead')||'violin'
    }:song.id===key?{lead:track.id,t:position(),vol:audio.volume}:null;
    mixerSession(key,state);
    document.title=projects[key].title+' · 多音轨 · MusicStudio';
  }else if(libraryMode){
    document.title=song.title+' · MusicStudio';resize();sync();showPlay();
  }else{
    document.title='多音轨 · MusicStudio';listProjects();
  }
  window.scrollTo(0,0);
}
initLibrary();
setupImport();
window.addEventListener('hashchange',navigate);
navigate();
