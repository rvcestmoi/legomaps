const el=id=>document.getElementById(id)
let angle=0, flat=false, redrawMap=()=>{}, requestId=0, pending, timer
const canvasView=el('preview')
let drag=null, view=null

function readCenter(){
  const pair=el('coords').value.trim().match(/(?:^|@)\s*(-?\d+(?:\.\d+)?),\s*(-?\d+(?:\.\d+)?)/)
  if(!pair||Math.abs(+pair[1])>85||Math.abs(+pair[2])>179.9)return null
  return {lat:+pair[1],lng:+pair[2]}
}
function message(text){
  el('status').textContent=text
  el('moveStatus').textContent=text
}
function cancelPrevious(){
  clearTimeout(timer)
  requestId++
  pending?.abort()
  document.querySelectorAll('form button').forEach(button=>button.disabled=false)
}
function recenter(lat,lng){
  if(Math.abs(lat)>85||Math.abs(lng)>179.9)return
  cancelPrevious()
  el('coords').value=lat.toFixed(7)+', '+lng.toFixed(7)
  redrawMap()
  message('Nouveau centre · '+el('coords').value)
  timer=setTimeout(()=>generate(false),420)
}
function initMap(){
  const map=new google.maps.Map(el('map'),{center:readCenter(),zoom:15,keyboardShortcuts:false})
  const box=new google.maps.Rectangle({map,clickable:false,strokeColor:'#006953'})
  redrawMap=()=>{
    const center=readCenter()
    if(!center)return
    const {lat,lng}=center,dy=el('size').value/222640,dx=dy/Math.cos(lat*Math.PI/180)
    box.setBounds({north:lat+dy,south:lat-dy,east:lng+dx,west:lng-dx})
    map.fitBounds(box.getBounds(),25)
  }
  map.addListener('click',e=>recenter(e.latLng.lat(),e.latLng.lng()))
  map.addListener('dragend',()=>{
    const pos=map.getCenter()
    recenter(pos.lat(),pos.lng())
  })
  el('settings').addEventListener('change',()=>redrawMap())
  redrawMap()
}

// Invert the projection, then undo the camera turns and facade alignment.
function displacement(dx,dy){
  const x=flat?dx/24:(dx/16+dy/9.6)/2
  const y=flat?dy/24:(dy/9.6-dx/16)/2
  const radians=(view.rotation-angle*90)*Math.PI/180
  const c=Math.cos(radians),s=Math.sin(radians)
  return [c*x-s*y,s*x+c*y]
}
function navigate(dx,dy,keyboard=false){
  if(!view||view.fiction)return
  const center=readCenter()
  if(!center){message('Vérifiez les coordonnées du centre.');return}
  const [east,south]=displacement(dx,dy)
  const metres=keyboard?view.size*.1/Math.hypot(east,south):view.size/view.n
  recenter(center.lat-south*metres/111320,
           center.lng+east*metres/(111320*Math.cos(center.lat*Math.PI/180)))
}
const arrows={ArrowUp:[0,-1],ArrowDown:[0,1],ArrowLeft:[-1,0],ArrowRight:[1,0]}
document.addEventListener('keydown',e=>{
  if(el('walk').open||!arrows[e.key]||e.ctrlKey||e.altKey||e.metaKey||drag||!view||view.fiction)return
  if(e.target.closest('input,textarea,select,[contenteditable]'))return
  e.preventDefault()
  navigate(...arrows[e.key],true)
})
document.querySelectorAll('[data-move]').forEach(button=>{
  button.onclick=()=>navigate(...arrows[button.dataset.move],true)
})
canvasView.addEventListener('pointerdown',e=>{
  if(e.button!==0||!e.isPrimary||!view||view.fiction)return
  canvasView.focus({preventScroll:true})
  const rect=canvasView.getBoundingClientRect()
  drag={id:e.pointerId,x:e.clientX,y:e.clientY,
        scale:Math.max(canvasView.width/rect.width,canvasView.height/rect.height)}
  canvasView.setPointerCapture(e.pointerId)
  canvasView.classList.add('moving')
})
canvasView.addEventListener('pointermove',e=>{
  if(drag?.id!==e.pointerId)return
  canvasView.style.objectPosition='calc(50% + '+(e.clientX-drag.x)+'px) calc(50% + '+(e.clientY-drag.y)+'px)'
})
function endDrag(e){
  if(drag?.id!==e.pointerId)return
  const dx=drag.x-e.clientX,dy=drag.y-e.clientY,scale=drag.scale
  drag=null
  canvasView.classList.remove('moving')
  canvasView.style.objectPosition=''
  if(e.type==='pointerup'&&Math.hypot(dx,dy)>4)navigate(dx*scale,dy*scale)
}
for(const type of ['pointerup','pointercancel','lostpointercapture'])canvasView.addEventListener(type,endDrag)
function compass(deg){
  return '<span style="display:inline-block;transform:rotate('+deg+'deg)">↑</span> Nord'
}
function preview(steps,n,rotation){
  const canvas=el('preview')

  const cells=Array.from({length:n*n},()=>[])
  steps.forEach((layer,z)=>layer.forEach(b=>{
    for(let i=b.x;i<b.x+b.w;i++)for(let j=b.y;j<b.y+b.h;j++)cells[i+n*j][z]=b
  }))
  function render(){
    const at=(x,y)=>{
      if(x<0||y<0||x>=n||y>=n)return []
      for(let i=0;i<angle;i++) [x,y]=[y,n-1-x]
      return cells[x+n*y]
    }
    const u=16, rise=22, slope=9.6
    canvas.width=flat?n*24:2*n*u+80
    canvas.height=flat?n*24:Math.ceil(2*n*slope+steps.length*rise+80)
    const c=canvas.getContext('2d')
    const pt=(x,y,z)=>flat?[24*x,24*y]:[canvas.width/2+u*(x-y),40+rise*(steps.length-z)+slope*(x+y)]
    function polygon(points,fill,edge){
      c.beginPath()
      for(const p of points)c.lineTo(...p)
      c.closePath()
      c.fillStyle=fill;c.fill()
      c.strokeStyle=edge;c.lineWidth=1;c.stroke()
    }
    function shade(hex,k){
      return 'rgb('+[1,3,5].map(i=>Math.round(parseInt(hex.slice(i,i+2),16)*k)).join(',')+')'
    }
    if(!flat){
      c.save();c.shadowColor='#17233155';c.shadowBlur=28;c.shadowOffsetY=16
      polygon([pt(0,0,0),pt(n,0,0),pt(n,n,0),pt(0,n,0)],'#283240','#283240')
      c.restore()
    }
    // Back to front, hide internal faces even where different brick sizes meet.
    for(let d=0;d<2*n-1;d++)for(let x=Math.max(0,d-n+1);x<=Math.min(d,n-1);x++){
      const y=d-x,col=at(x,y),h=col.length
      if(!flat)for(const [dx,dy,k] of [[1,0,.68],[0,1,.87]]){
        for(let z=at(x+dx,y+dy).length;z<h;z++){
          const side=shade(colors[col[z].color],k)
          polygon([pt(x+dx,y+dy,z),pt(x+1,y+1,z),pt(x+1,y+1,z+1),pt(x+dx,y+dy,z+1)],side,'#14283b42')
        }
      }
      const top=col[h-1],hex=colors[top.color]
      const shadow=!flat&&[1,2,3,4].some(i=>at(x-i,y).length>=h+i)
      const tone=shade(hex,shadow?.78:1)
      const corners=[pt(x,y,h),pt(x+1,y,h),pt(x+1,y+1,h),pt(x,y+1,h)]
      polygon(corners,tone,tone)
      for(const [a,b,other] of [[0,1,at(x,y-1)],[0,3,at(x-1,y)]]){
        if(other[h-1]===top)continue
        c.beginPath();c.moveTo(...corners[a]);c.lineTo(...corners[b])
        c.strokeStyle='#17273a44';c.stroke()
      }
      const [cx,cy]=pt(x+.5,y+.5,h)
      function stud(offset,fill){
        c.beginPath();c.ellipse(cx,cy+offset,6.6,flat?6.6:4,0,0,Math.PI*2)
        c.fillStyle=fill;c.fill()
      }
      stud(1,'#17243640')
      if(!flat)stud(-1,shade(hex,shadow?.54:.72))
      const gradient=c.createLinearGradient(cx-5,cy-7,cx+3,cy+3)
      gradient.addColorStop(0,shade(hex,shadow?.94:1.28))
      gradient.addColorStop(.55,tone)
      gradient.addColorStop(1,shade(hex,shadow?.63:.9))
      stud(flat?0:-3,gradient)
    }
    const bearing=(angle*90-rotation)*Math.PI/180
    const isoBearing=Math.atan2(16*(Math.sin(bearing)+Math.cos(bearing)),
                               slope*(Math.cos(bearing)-Math.sin(bearing)))*180/Math.PI
    if(el('orientation'))el('orientation').innerHTML=compass(flat?angle*90-rotation:isoBearing)
    if(el('flat'))el('flat').textContent=flat?'Perspective':'Vue du dessus'
  }
  if(el('rotate'))el('rotate').onclick=()=>{angle=(angle+1)%4;render()}
  if(el('flat'))el('flat').onclick=()=>{flat=!flat;render()}
  if(el('zoom'))el('zoom').onclick=()=>canvas.requestFullscreen()
  render()
}

function draw(canvas,steps,level,n){
  const c=canvas.getContext('2d')
  const ratio=Math.min(1,64/n)
  canvas.width=canvas.height=Math.round((80+n*30)*ratio)
  c.scale(ratio,ratio)
  c.translate(40,40)
  c.font='18px Arial';c.fillStyle='#192f34';c.textAlign='center'
  for(let i=0;i<n;i++){c.fillText(i+1,15+i*30,-11);c.fillText(i+1,-21,22+i*30)}
  steps.slice(0,level+1).forEach((layer,z)=>{
    if(z<level-1)return
    c.globalAlpha=z===level?1:.13
    for(const {x,y,w,h,color} of layer){
      c.fillStyle=colors[color];c.strokeStyle='#16292e';c.lineWidth=2.5
      c.fillRect(x*30,y*30,w*30,h*30);c.strokeRect(x*30,y*30,w*30,h*30)
      if(z!==level)continue
      for(let i=.5;i<w;i++)for(let j=.5;j<h;j++){
        c.beginPath();c.arc((x+i)*30,(y+j)*30,9,0,Math.PI*2)
        c.fillStyle='#ffffff33';c.fill();c.lineWidth=1;c.strokeStyle='#0005';c.stroke()
      }
    }
  })
}
function gridSize(steps){
  if(!Array.isArray(steps)||!steps.length)throw Error('Le plan est vide.')
  // Older servers omit studs. The ground layer spans the entire square.
  const n=steps[0].reduce((max,b)=>Math.max(max,b.x+b.w,b.y+b.h),0)
  if(![32,64,96,128].includes(n))throw Error('Format de plaque inconnu.')
  for(const layer of steps){
    for(const {x,y,w,h} of layer){
      if(![x,y,w,h].every(Number.isInteger)||x<0||y<0||w<1||h<1||x+w>n||y+h>n)
        throw Error('Une brique dépasse de la plaque.')
    }
  }
  return n
}
async function generate(demo){
  cancelPrevious()
  const id=requestId
  pending=new AbortController()
  const data=new FormData(el('settings'))
  if(demo)data.set('demo',typeof demo==='string'?demo:'1')
  const label=demo?'Exemple hors ligne':data.get('center').split('@').pop().split(',').slice(0,2).join(', ')+' · '+data.get('size')+' m'
  const buttons=document.querySelectorAll('form button')
  buttons.forEach(b=>b.disabled=true)
  message('Mise à jour de la maquette…')
  try{
    const response=await fetch('/plan',{method:'POST',body:data,signal:pending.signal})
    const {steps,inventory,error,studs,sources,rotation=0}=await response.json()
    if(id!==requestId)return
    if(error)throw Error(error)
    const n=gridSize(steps), bases=(n/32)**2
    if(demo&&demo!=='house'){
      const paris=demo!=='versailles'
      el('coords').value=paris?'48.85660, 2.35220':'48.80196, 2.17700'
      el('size').value=paris?'400':'40'
      el('studs').value=String(n)
      el('size').dispatchEvent(new Event('change',{bubbles:true}))
    }
    view={steps,rotation,n,size:Number(el('size').value),fiction:demo==='house',center:readCenter()}
    el('startWalk').disabled=false
    el('navigation').hidden=view.fiction
    canvasView.classList.toggle('fiction',view.fiction)
    preview(steps,n,rotation)
    if(el('bases'))el('bases').textContent=bases+' × plaque 32 × 32'+(bases>1?' à disposer en carré':'')
    if(el('format'))el('format').textContent=n+' × '+n+' tenons · '+(n*.8).toLocaleString('fr')+' cm de côté'
    const titleText=demo==='versailles'?'Versailles · IGN · 40 m':demo==='house'?'Maison et garage · exemple fictif · 40 m':demo&&studs===64?'Paris · Hôtel de Ville · 400 m':label
    el('title').textContent=titleText
    el('caption').textContent='Montage · '+titleText
    if(el('sources'))el('sources').textContent=sources||''
    if(el('provenance'))el('provenance').textContent=(sources||'')+(rotation?' · Grille tournée de '+rotation+'°':'')
    el('total').textContent=steps.flat().length+' briques'
    el('items').innerHTML=inventory.map(([color,w,h,id,n])=>
      '<tr><td><i style="background:'+colors[color]+'"></i>'+color+'</td><td>'+w+'×'+h+'</td><td>'+id+'</td><td>'+n+'</td></tr>').join('')
    el('csv').onclick=()=>{
      const rows=[['Type','Couleur','Taille','Référence','Quantité'],['Base','Libre','32x32','',bases],...inventory.map(([color,w,h,id,n])=>['Brique',color,w+'x'+h,id,n])]
      const a=document.createElement('a')
      a.href=URL.createObjectURL(new Blob(['\ufeff'+rows.map(r=>r.join(';')).join('\r\n')],{type:'text/csv'}))
      a.download='briques.csv';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)
    }
    el('step').replaceChildren();el('sheets').replaceChildren()
    steps.forEach((layer,z)=>{
      const title='Couche '+(z+1)+' / '+steps.length+' · '+layer.length+' briques'
      el('step').add(new Option(title,z))
      const sheet=document.createElement('div')
      sheet.className='sheet'
      sheet.innerHTML='<h2>'+title+' · '+compass(-rotation)+'</h2><canvas width="1020" height="1020"></canvas>'
      sheet.dataset.layer=z
      el('sheets').append(sheet)
    })
    window.onbeforeprint=()=>{
      el('sheets').querySelectorAll('.sheet').forEach(sheet=>{
        const canvas=sheet.lastChild
        draw(canvas,steps,Number(sheet.dataset.layer),n)
        // Flatten vector paths before PDF export to keep dense layers compact.
        const pixels=canvas.getContext('2d').getImageData(0,0,canvas.width,canvas.height)
        canvas.width=canvas.width
        canvas.getContext('2d').putImageData(pixels,0,0)
      })
    }
    window.onafterprint=()=>{
      el('sheets').querySelectorAll('canvas').forEach(canvas=>canvas.width=1)
    }
    el('step').onchange=()=>{
      const canvas=document.createElement('canvas')
      canvas.width=canvas.height=1020
      canvas.style.minWidth=Math.max(680,n*16)+'px'
      draw(canvas,steps,+el('step').value,n)
      el('detail').replaceChildren(canvas)
    }
    el('step').onchange()
    el('result').hidden=false
    message('')
  }catch(e){
    if(id===requestId)message(e.message+(el('result').hidden?'':' L’aperçu précédent reste affiché.'))
  }finally{
    if(id===requestId)buttons.forEach(b=>b.disabled=false)
  }
}
el('settings').onsubmit=e=>{e.preventDefault();generate(false)}
el('demo').onclick=()=>generate(true)
if(el('house')){
  function scaleInfo(){
    const pitch=Number(el('size').value)/Number(el('studs').value)
    el('scale').textContent=pitch.toLocaleString('fr',{maximumFractionDigits:2})+' m par tenon · Une maison de 10 m occupe environ '+Math.max(1,Math.round(10/pitch))+' tenons.'+(pitch>1.65?' Pour les façades, réduisez la zone ou augmentez la précision.':'')
  }
  el('settings').addEventListener('change',scaleInfo)
  scaleInfo()
  el('house').onclick=()=>generate('house')
  if(el('versailles')){
    el('versailles').onclick=()=>generate('versailles')
    generate('versailles')
  }else generate('house')
}else generate(true)




if(el('source'))el('source').onchange=()=>{el('reliefOptions').hidden=el('source').value==='osm'}
