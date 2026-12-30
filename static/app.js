'use strict'
const $ = id => document.getElementById(id)
const canvas = document.querySelector('canvas'), ctx = canvas.getContext('2d')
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
function renderCatalog(){
  const terms=$('search').value.trim().toLowerCase().split(/\s+/)
  const filtered=labels.filter(name=>terms.every(t=>name.toLowerCase().includes(t)))
  $('total').textContent=filtered.length+' of '+labels.length+' labels'
  $('models').replaceChildren(...filtered.map(name=>element('article',name)))
}
$('search').oninput=renderCatalog
fetch('/labels').then(r=>r.json()).then(data=>{
  labels=data.classes
  $('device').textContent='Local · '+data.device.toUpperCase()
  $('device').className='device ok'
  $('coverage').textContent='Explore '+labels.length+' supported labels →'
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
  $('stage').classList.toggle('loaded',!!photo)
  $('stage').classList.toggle('lab',lab||cropping)
  $('tools').hidden=!lab||!photo
  $('count').textContent=boxes.length+' of 12 masks'
  $('undo').disabled=$('clear').disabled=!boxes.length
  $('analysis').hidden=$('change').hidden=canvas.hidden=!photo
  $('sample').hidden=$('upload').hidden=!!photo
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
  if(page==='garage')garage()
  if(!$('scanner').hidden&&lab!==(page==='lab')){
    lab=page==='lab';boxes=[];cropping=false;reset()
  }
  $('title').innerHTML=lab?'Does the badge matter<span>?</span>':'What car is that<span>?</span>'
  $('eyebrow').textContent=lab?'02  /  Badge lab':'01  /  Vehicle identification'
  $('lead').textContent=lab?'Hide a logo, grille or headlight. See whether the same car stays on top.':'Pick a photo of one car. Get three possible matches and explore which details influenced the result.'
  $('upload').querySelector('h2').textContent=lab?'Choose a test photo':'Identify a vehicle'
  document.title='TorqueVision • '+document.querySelector('nav .active').textContent
  window.scrollTo(0,0)
}
window.onhashchange=route
$('labLink').onclick=()=>location.hash='lab'
$('choose').onclick=$('change').onclick=()=>$('file').click()
$('file').onchange=e=>{load(e.target.files[0]);e.target.value=''}
$('demo').onclick=async()=>{
  try{await load(await (await fetch('/static/r8.webp')).blob(),true)}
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
  if(r.demo)out.append(element('p','Synthetic demo inspired by an Audi R8. Results are live predictions.'))
}
function lock(value){
  busy=value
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
    report={date:new Date().toISOString(),demo,cropped,boxes:boxes.slice(),views}
    renderReport($('results'),report)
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
    $('save').disabled=true;$('save').textContent='Saved ✓'
  }catch{note('Browser storage unavailable. Export JSON instead.')}
}
function garage(){
  const out=$('reports');out.replaceChildren()
  try{
    const records=read()
    if(!records.length){
      const a=element('a','Identify a vehicle →');a.href='#identify'
      out.append(element('p','No reports saved yet.'),a)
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
reset();route()
