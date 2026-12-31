'use strict'
const $ = id => document.getElementById(id)
const canvas = $('image'), ctx = canvas.getContext('2d')
const key = 'torquevision.reports.v2'
let photo, image, original, demo, boxes=[], start, report, evidence, labels=[]
let seq=0, lab=false, busy=false, cropping=false, cropped=false
const percent = v => (v*100).toFixed(1)+'%'
const note = message => $('notice').textContent=message
function element(tag,text,cls=''){
  const node=document.createElement(tag)
  node.textContent=text
  node.className=cls
  return node
}
const makeOf=name=>['AM General','Aston Martin','Land Rover'].find(m=>name.startsWith(m+' '))||name.split(' ')[0]
function renderCatalog(){
  const terms=$('search').value.trim().toLowerCase().split(/\s+/)
  const filtered=labels.filter(name=>(!$("make").value||makeOf(name)===$("make").value)&&terms.every(t=>name.toLowerCase().includes(t)))
  $('total').textContent=filtered.length+' of '+labels.length+' labels'
  $('models').replaceChildren(...filtered.map(name=>{
    const item=element('article','')
    const make=makeOf(name)
    item.append(element('span',make),element('h3',name.slice(make.length).trim()))
    return item
  }))
  if(!filtered.length)$('models').append(element('p','No results. Try another make or year.'))

}
$('make').onchange=$('search').oninput=renderCatalog
fetch('/labels').then(r=>r.json()).then(data=>{
  labels=data.classes
  for(const make of Array.from(new Set(labels.map(makeOf))).sort())$('make').add(new Option(make,make))
  $('device').textContent='Local · '+data.device.toUpperCase()
  $('device').className='device ok'
  $('coverage').textContent='Browse '+labels.length+' vehicle labels'
  renderCatalog()
}).catch(()=>{$('device').textContent='Offline';note('Start the local server and reload the page.')})

function paint(extra){
  if(!image)return
  ctx.drawImage(image,0,0,canvas.width,canvas.height)
  const w=canvas.width,h=canvas.height
  for(const [x,y,u,v] of extra?[...boxes,extra]:boxes){
    ctx.fillStyle=cropping?'#ff742e44':'#12161c'
    ctx.fillRect(x*w,y*h,(u-x)*w,(v-y)*h)
    if(cropping){ctx.strokeStyle='#ff742e';ctx.lineWidth=Math.max(w/400,1);ctx.strokeRect(x*w,y*h,(u-x)*w,(v-y)*h)}
  }
}
function reset(){
  seq++;lock(false);start=null;report=evidence=null
  $('hero').hidden=!!photo
  $('work').hidden=!photo
  if(!photo) refreshCount()
  $('stage').classList.toggle('lab',lab||cropping)
  $('tools').hidden=!lab||!photo
  $('count').textContent=boxes.length+' of 12 masks'
  $('undo').disabled=$('clear').disabled=!boxes.length
  $('analysis').hidden=$('change').hidden=canvas.hidden=!photo
  $('upload').hidden=!!photo
  $('maptools').hidden=$('actions').hidden=true
  $('info').textContent=photo?((demo?'AI demo':'Your photo')+' · '+canvas.width+' × '+canvas.height):'Demo image · AI generated'
  $('mode').textContent=lab?'Badge lab':'Vehicle identification'
  $('results').replaceChildren(element('h2',lab?'Cover a badge':cropping?'Frame the car':'Ready to scan'))
  $('results').append(element('p',lab?'Draw over a detail on the photo. See how the original winner responds.':cropping?'Drag a rectangle around one car. Release to crop.':'For the best result, frame one car and keep its outline visible.'))
  $('run').hidden=cropping
  $('run').disabled=lab&&!boxes.length
  $('run').textContent=lab?'Compare both views →':'Identify car →'
  $('crop').hidden=lab||!photo
  $('crop').textContent=cropping?'Cancel crop':cropped?'Restore full photo':'Crop photo'
  $('map').hidden=$('labLink').hidden=lab
  $('map').disabled=false
  $('save').disabled=false
  $('save').textContent='Save to Garage'
  note('')
  paint()
}
function route(){
  const page=['lab','catalog','garage'].includes(location.hash.slice(1))?location.hash.slice(1):'identify'
  for(const a of document.querySelectorAll('nav a'))a.classList.toggle('active',a.hash==='#'+page)
  for(const id of ['catalog','garage','scanner'])$(id).hidden=id!==(page==='identify'||page==='lab'?'scanner':page)
  document.body.dataset.page=page
  if(page==='garage')garage()
  if(page==='identify'||page==='lab')refreshCount()
  if(!$('scanner').hidden&&lab!==(page==='lab')){
    lab=page==='lab';boxes=[];cropping=false;reset()
  }
  $('title').innerHTML=lab?'Badge<br><span>Lab</span>':'Vehicle<br><span>Scanner</span>'
  $('eyebrow').textContent=lab?'Visual comparison':'AI-powered recognition'
  $('lead').textContent=lab?'Cover a badge or detail and compare the AI’s predictions before and after.':'Identify a car from a single photo. Compare the top three matches and see what influenced the AI.'
  document.title='TorqueVision • '+document.querySelector('nav .active').textContent
  window.scrollTo(0,0)
}
function transition(update){
  if(!document.startViewTransition||reduced())return update()
  document.startViewTransition(update)
}
window.onhashchange=()=>transition(route)
function fresh(){
  seq++
  photo=image=original=null;boxes=[];cropping=cropped=false
  canvas.width=canvas.height=1
  reset();window.scrollTo(0,0)
}
$('back').onclick=()=>transition(fresh)
document.querySelector('.brand').onclick=()=>{if(photo)fresh()}
$('labLink').onclick=()=>location.hash='lab'
$('choose').onclick=$('change').onclick=()=>$('file').click()
$('file').onchange=e=>{load(e.target.files[0]);e.target.value=''}
$('demo').onclick=async()=>{
  try{await load(await (await fetch('/static/apex.webp')).blob(),true)}
  catch{note('Could not open the demo. Choose a photo instead.')}
}
for(const type of ['dragover','drop','dragleave']){
  document.addEventListener(type,e=>{
    e.preventDefault()
    document.body.classList.toggle('drag',type==='dragover')
    if(type==='drop'&&!$('scanner').hidden)load(e.dataTransfer.files[0])
  })
}
async function load(file,isDemo=false,isCrop=false){
  if(busy){note('Please wait for the current analysis to finish.');return}
  if(!file){note('Could not load this image. Try a smaller photo.');return}
  if(!['image/webp','image/jpeg','image/png'].includes(file.type)||file.size>12000000){
    note('Use a JPEG, PNG or WebP up to 12 MB.');return
  }
  const id=++seq,url=URL.createObjectURL(file),next=new Image()
  try{
    next.src=url;await next.decode()
    if(id!==seq)return
    if(next.width*next.height>25000000)throw Error()
    demo=isDemo;photo=file;image=next;boxes=[];cropping=false;cropped=isCrop
    if(!isCrop)original=file
    canvas.width=image.width;canvas.height=image.height
    reset()
    window.scrollTo(0,0)
    if(!lab)await scan()
  }catch{note('Cannot open this image. Try a photo under 25 megapixels.')}
  finally{URL.revokeObjectURL(url)}
}
function point(e){
  const r=canvas.getBoundingClientRect()
  return [(e.clientX-r.left)/r.width,(e.clientY-r.top)/r.height].map(t=>Math.max(0,Math.min(1,t)))
}
function rectangle(e){
  const [x,y]=start,[u,v]=point(e)
  return [Math.min(x,u),Math.min(y,v),Math.max(x,u),Math.max(y,v)]
}
canvas.onpointerdown=e=>{
  if(!e.isPrimary||busy||(!lab&&!cropping))return
  if(boxes.length>=12){note('Undo or clear a mask before adding another.');return}
  start=point(e);canvas.setPointerCapture(e.pointerId)
}
canvas.onpointermove=e=>{if(start&&e.isPrimary)paint(rectangle(e))}
canvas.onpointercancel=()=>{start=null;paint()}
canvas.onpointerup=e=>{
  if(!start||!e.isPrimary)return
  const box=rectangle(e),[x,y,u,v]=box
  start=null
  if((u-x)*canvas.width<2||(v-y)*canvas.height<2){paint();return}
  if(cropping){
    const tmp=document.createElement('canvas')
    tmp.width=(u-x)*canvas.width;tmp.height=(v-y)*canvas.height
    tmp.getContext('2d').drawImage(image,-x*canvas.width,-y*canvas.height)
    const id=seq
    tmp.toBlob(blob=>{if(id===seq)load(blob,demo,true)},'image/jpeg',.95)
  }else{boxes.push(box);reset()}
}
$('crop').onclick=()=>{
  if(cropped)return load(original,demo)
  cropping=!cropping;reset()
}
$('undo').onclick=()=>{boxes.pop();reset()}
$('clear').onclick=()=>{boxes=[];reset()}

function ranking(parent,data){
  for(const [label,value] of data.top){
    const line=element('div','','score')
    line.append(element('span',label),element('b',percent(value)))
    const track=element('div','','track'),bar=element('div','')
    bar.style.width=percent(value);track.append(bar)
    parent.append(line,track)
  }
}
function renderReport(out,r){
  const [first,second]=r.views
  out.replaceChildren(element('h2',first.top[0][0]))
  if(first.top[0][1]<.5)out.append(element('p','No clear favourite. Try a tighter crop or a different angle.','delta'))
  if(second)out.append(element('h3','Original'))
  ranking(out,first)
  if(second){
    const change=100*(second.original_leader_score-first.original_leader_score)
    const same=first.top[0][0]===second.top[0][0]
    out.append(element('h3','Masked'))
    ranking(out,second)
    out.append(element('p',(same?'Same':'Different')+' winner. The original winner’s score changed by '+(change>0?'+':'')+change.toFixed(2)+' percentage points.','delta'))
  }
  out.append(element('p','Scores rank supported labels only. Cars outside the catalogue can still score highly.'))
  if(r.demo)out.append(element('p',r.demoAsset==='apex'?'Synthetic demo inspired by a Lamborghini Aventador. Results are live predictions.':'Synthetic Audi R8 demo from a previous version.'))
}
function lock(value){
  busy=value
  $('stage').classList.toggle('processing',value)
  $('analysis').setAttribute('aria-busy',String(value))
  for(const name of ['run','map','crop','change','undo','clear'])$(name).disabled=value
}
async function request(url){
  const res=await fetch(url,{method:'POST',body:photo})
  if(!res.ok){
    const error=await res.json().catch(()=>({}))
    throw Error(error.detail||'Analysis failed. Try a smaller image or restart the server.')
  }
  return res.json()
}
async function scan(){
  if(!photo||busy||(lab&&!boxes.length))return
  const id=seq
  lock(true);note('Analysing on this device…')
  try{
    const views=await request('/compare?boxes='+encodeURIComponent(boxes.join(';')))
    if(seq!==id)return
    report={date:new Date().toISOString(),demo,demoAsset:demo?'apex':undefined,cropped,boxes:boxes.slice(),views}
    renderReport($('results'),report)
    if(!reduced())$('results').animate([{opacity:0,transform:'translateY(14px)'},{opacity:1,transform:'none'}],{duration:450,easing:'ease-out'})
    $('actions').hidden=false;$('run').hidden=true;note('')
  }catch(e){if(seq===id)note(e.message+' Check the server and try again.')}
  finally{if(seq===id)lock(false)}
}
$('run').onclick=scan
$('map').onclick=async()=>{
  if(busy)return
  const id=seq
  lock(true);note('Testing 36 regions. This may take a moment…')
  try{
    const result=evidence||await request('/explain')
    if(seq!==id)return
    report.evidence=evidence=result
    const {drops,grid:n}=result,peak=Math.max(0,...drops)
    paint()
    drops.forEach((drop,i)=>{
      if(drop<=0)return
      ctx.fillStyle='rgba(255,94,8,'+(.8*drop/peak)+')'
      ctx.fillRect(i%n*canvas.width/n,Math.floor(i/n)*canvas.height/n,canvas.width/n,canvas.height/n)
    })
    $('peak').textContent='Max '+(peak*100).toFixed(2)+' pp'
    $('maptools').hidden=false
    note(peak?'Map shows the original winner’s sensitivity.':'No tile reduced the winning score.')
    if(matchMedia('(max-width:760px)').matches)$('stage').scrollIntoView()
  }catch(e){if(id===seq)note(e.message)}
  finally{if(id===seq)lock(false)}
}
$('hideMap').onclick=()=>{paint();$('maptools').hidden=true;note('')}
function download(r){
  const a=document.createElement('a')
  a.href=URL.createObjectURL(new Blob([JSON.stringify(r,null,2)],{type:'application/json'}))
  a.download='TorqueVision-'+r.date.slice(0,10)+'.json';a.click()
  setTimeout(()=>URL.revokeObjectURL(a.href),1000)
}
$('export').onclick=()=>download(report)
const read=()=>JSON.parse(localStorage.getItem(key)||'[]')
$('save').onclick=()=>{
  try{
    localStorage.setItem(key,JSON.stringify([report,...read()]))
    refreshCount();$('save').disabled=true;$('save').textContent='Saved ✓'
  }catch{note('Browser storage unavailable. Export JSON instead.')}
}
function garage(){
  const out=$('reports');out.replaceChildren()
  try{
    const records=read()
    if(!records.length){
      const a=element('a','Identify a vehicle →');a.href='#identify'
      const empty=element('article','','empty')
      empty.append(element('h2','Your first scan goes here'),element('p','Identify a car and choose Save to Garage to keep the results.'),a)
      out.append(empty)
    }
    for(const r of records){
      const tile=element('article',''),body=element('div',''),row=element('div','','row')
      renderReport(body,r)
      const save=element('button','Export JSON'),remove=element('button','Delete')
      save.onclick=()=>download(r)
      remove.onclick=()=>{
        if(confirm('Delete this saved report?')){
          localStorage.setItem(key,JSON.stringify(read().filter(other=>other.date!==r.date)))
          if(report?.date===r.date){$('save').disabled=false;$('save').textContent='Save to Garage'}
          garage()
        }
      }
      row.append(save,remove)
      tile.append(element('small',new Date(r.date).toLocaleString()),body,row);out.append(tile)
    }
  }catch{out.textContent='Allow local storage to view saved reports.'}
}

function refreshCount(){
  try{
    const n=read().length
    $('savedCount').textContent=n?n+' saved scan'+(n===1?'':'s'):'Revisit your saved scans'
  }catch{}
}
const motionQuery=matchMedia('(prefers-reduced-motion: reduce)')
const reduced=()=>$('motion').value==='off'||($('motion').value==='auto'&&motionQuery.matches)
function preferences(){
  document.body.classList.toggle('reduce',reduced())
  if(reduced())$('visual').classList.remove('introPass')
  $('visual').classList.toggle('unlabelled',!$('labelsOn').checked)
  try{
    localStorage.setItem('tv.motion',$('motion').value)
    localStorage.setItem('tv.labels',String($('labelsOn').checked))
  }catch{}
}
try{
  $('motion').value=localStorage.getItem('tv.motion')||'auto'
  $('labelsOn').checked=localStorage.getItem('tv.labels')!=='false'
}catch{}
$('motion').onchange=$('labelsOn').onchange=preferences
motionQuery.addEventListener('change',preferences)
$('prefs').onclick=()=>$('settings').showModal()
preferences()

// Compute an illustrative luminance edge view of the studio shot once, on demand.
// The model evidence map uses its own canvas and server response.
function contour(){
  const c=$('edges'), x=c.getContext('2d'), w=c.width=1200, h=c.height=800
  x.drawImage($('sample'),0,0,w,h)
  const pixels=x.getImageData(0,0,w,h), buf=pixels.data, light=new Float32Array(w*h)
  for(let j=0;j<light.length;j++)light[j]=.299*buf[j*4]+.587*buf[j*4+1]+.114*buf[j*4+2]
  for(let i=0;i<light.length;i++){
    const a=Math.abs(light[i+1]-light[i-1]),b=Math.abs(light[i+w]-light[i-w])
    const v=Math.min(1,Math.hypot(a,b)/74)||0
    const mesh=(i%w%36===0||Math.floor(i/w)%36===0)?18:0
    const l=light[i]*.09+mesh
    buf[i*4]=6+l+v*207;buf[i*4+1]=10+l+v*248;buf[i*4+2]=12+l+v*50
  }
  x.putImageData(pixels,0,0)
}
let drawn=false, timer
function displayEdge(on){
  if(on&&!drawn){
    if(!$('sample').naturalWidth){note('The demo image is still loading.');return}
    contour();drawn=true;note('')
  }
  $('photoView').setAttribute('aria-pressed',String(!on))
  $('edgeView').setAttribute('aria-pressed',String(on))
  $('visual').classList.remove('introPass')
  $('visual').classList.toggle('edge',on)
  $('visual').classList.add('switching')
  clearTimeout(timer)
  timer=setTimeout(()=>$('visual').classList.remove('switching'),1100)
}
$('edgeView').onclick=()=>displayEdge(true)
$('photoView').onclick=()=>displayEdge(false)
reset();route()

// A single scanning pass introduces Edge view. Manual controls always take priority.
$('sample').decode().then(()=>{
  if(reduced()||drawn||photo||$('scanner').hidden)return
  contour()
  drawn=true
  $('visual').classList.add('introPass')
  setTimeout(()=>$('visual').classList.remove('introPass'),2600)
}).catch(()=>{})
