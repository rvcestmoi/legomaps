'use strict'
;(()=>{
const panel=el('walk'), screen=el('street'), radar=el('radar').getContext('2d')
const palette=Object.values(colors), codes=Object.keys(colors)
const N=192, HALF=N/2, keys=new Set()
const tiles=new Map(), failures=new Map()
let gl,program,session,player,look,frame,previous,busy,offline,origin,settings
const vertex=`#version 300 es
layout(location=0) in vec4 face;
layout(location=1) in float colorId;
uniform vec3 camera;
uniform vec2 offset;
uniform vec2 angles;
uniform float aspect;
uniform vec3 palette[16];
out vec3 rgb;
out vec3 world;
out float light;
out float top;
void main(){
  vec2 uv=vec2(gl_VertexID%2,gl_VertexID/2);
  vec3 p=vec3(face.x,face.y,face.z);
  float d=face.w;
  top=d==0.?1.:0.;
  if(d==0.)p+=vec3(uv.x,0.,uv.y);
  else if(d<=2.)p+=vec3(d-1.,uv.y,uv.x);
  else p+=vec3(uv.x,uv.y,d-3.);
  p.y*=1.2;
  world=p;
  rgb=palette[int(mod(colorId,16.))]*(colorId>=16.?vec3(.69,.75,.84):vec3(1.));
  light=d==0.?1.05:d==1.?.98:d==2.?.67:d==3.?.79:.9;
  p.xz+=offset;
  p-=camera;
  float c=cos(angles.x),s=sin(angles.x);
  float right=c*p.x+s*p.z, ahead=s*p.x-c*p.z;
  float depth=ahead*cos(angles.y)+p.y*sin(angles.y);
  float up=p.y*cos(angles.y)-ahead*sin(angles.y);
  gl_Position=vec4(right*1.52/aspect,up*1.52,depth*1.001-.082,depth);
}`
const fragment=`#version 300 es
precision highp float;
in vec3 rgb;
in vec3 world;
in float light;
in float top;
out vec4 outColor;
void main(){
  float dist=1./gl_FragCoord.w;
  float fog=smoothstep(23.,76.,dist);
  vec2 uv=top>.5?world.xz:vec2(world.x+world.z,world.y/1.2);
  vec2 f=fract(uv);
  vec2 edge=min(f,1.-f);
  float seam=min(edge.x,edge.y);
  float shade=light*(.79+.21*smoothstep(0.,.024,seam));
  if(top>.5){
    vec2 p=f-.5;
    float r=length(p);
    shade*=1.-.26*(1.-smoothstep(.275,.35,length(p-vec2(.045,.065))));
    shade=mix(shade,1.08-.32*(p.x+p.y),1.-smoothstep(.255,.285,r));
    shade+=.18*(1.-smoothstep(.0,.028,abs(r-.26)));
  }
  shade=mix(shade,light,smoothstep(6.,22.,dist));
  outColor=vec4(mix(rgb*shade,vec3(.75,.875,.94),fog),1.);
}`
function setup(){
  gl=screen.getContext('webgl2',{antialias:true,alpha:true})
  if(!gl)throw Error('WebGL 2 indisponible. Activez l’accélération graphique du navigateur.')
  program=gl.createProgram()
  for(const [type,src] of [[gl.VERTEX_SHADER,vertex],[gl.FRAGMENT_SHADER,fragment]]){
    const shader=gl.createShader(type)
    gl.shaderSource(shader,src);gl.compileShader(shader)
    if(!gl.getShaderParameter(shader,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(shader))
    gl.attachShader(program,shader)
    gl.deleteShader(shader)
  }
  gl.linkProgram(program)
  if(!gl.getProgramParameter(program,gl.LINK_STATUS))throw Error(gl.getProgramInfoLog(program))
  gl.useProgram(program)
  gl.enable(gl.DEPTH_TEST)
  gl.clearColor(0,0,0,0)
  gl.uniform3fv(uniform('palette[0]'),palette.flatMap(hex=>[1,3,5].map(i=>parseInt(hex.slice(i,i+2),16)/255)))
}
function uniform(name){return gl.getUniformLocation(program,name)}
function tileIndex(x){return Math.floor((x+HALF)/N)}
function key(i,j){return i+','+j}
function cell(x,z){
  const tile=tiles.get(key(tileIndex(x),tileIndex(z)))
  if(!tile)return null
  return tile.cells[Math.floor(x-tile.x)+N*Math.floor(z-tile.z)]
}
function makeTile(i,j,cells,sources){
  const tile={x:i*N-HALF,z:j*N-HALF,cells,sources}
  const faces=[],map=document.createElement('canvas')
  map.width=map.height=N
  tile.map=map
  const ctx=map.getContext('2d')
  const image=ctx.createImageData(N,N)
  const rgb=palette.map(hex=>[1,3,5].map(p=>parseInt(hex.slice(p,p+2),16)/255))
  const sides=[[-1,0],[1,0],[0,-1],[0,1]]
  for(let z=0;z<N;z++)for(let x=0;x<N;x++){
    const index=x+N*z, col=cells[index]
    if(!col)continue
    const h=col.length-1, color=Number(col[h])
    let shadow=0
    for(let k=1;k<=Math.min(14,x);k++){
      const row=z+Math.floor(k*.55)
      if(row>=N)break
      if(cells[x-k+N*row].length>h+1+k*.7){shadow=16;break}
    }
    faces.push(x,h,z,0,color+shadow)
    for(let k=0;k<3;k++)image.data[index*4+k]=255*rgb[color][k]
    image.data[index*4+3]=255
    if(h===0)continue
    for(let d=0;d<4;d++){
      const u=x+sides[d][0],v=z+sides[d][1]
      const other=u<0||v<0||u>=N||v>=N?null:cells[u+N*v]
      for(let y=other?other.length-1:0;y<h;y++)faces.push(x,y,z,d+1,Number(col[y+1]))
    }
  }
  ctx.putImageData(image,0,0)
  tile.vao=gl.createVertexArray()
  tile.buffer=gl.createBuffer()
  gl.bindVertexArray(tile.vao)
  gl.bindBuffer(gl.ARRAY_BUFFER,tile.buffer)
  gl.bufferData(gl.ARRAY_BUFFER,new Uint8Array(faces),gl.STATIC_DRAW)
  for(const index of [0,1]){
    gl.enableVertexAttribArray(index)
    gl.vertexAttribPointer(index,index?1:4,gl.UNSIGNED_BYTE,false,5,index?4:0)
    gl.vertexAttribDivisor(index,1)
  }
  tile.count=faces.length/5
  tiles.set(key(i,j),tile)
}
function discard(id){
  const tile=tiles.get(id)
  gl.deleteBuffer(tile.buffer);gl.deleteVertexArray(tile.vao)
  tiles.delete(id)
}
function location(x,z){
  return [(origin.lat-z/111320).toFixed(7),(origin.lng+x/(111320*Math.cos(origin.lat*Math.PI/180))).toFixed(7)]
}
function fallback(){
  const cells=Array(N*N).fill(''),start=(N-view.n)/2
  for(const layer of view.steps)for(const b of layer){
    for(let x=b.x;x<b.x+b.w;x++)for(let z=b.y;z<b.y+b.h;z++)
      cells[start+x+N*(start+z)]+=codes.indexOf(b.color)
  }
  offline=true
  makeTile(0,0,cells,'Maquette locale · Déplacements limités à la plaque')
}
async function load(i,j){
  const run=session,id=key(i,j)
  busy=true
  try{
    const body=new URLSearchParams({...settings,center:location(i*N,j*N).join(',')})
    const response=await fetch('/walk',{method:'POST',body,signal:run.signal})
    const data=await response.json()
    if(run!==session)return
    if(!response.ok||data.cells?.length!==N*N)throw Error('Zone indisponible')
    const indices=data.palette.map(name=>codes.indexOf(name))
    if(indices.includes(-1))throw Error('Palette inconnue')
    const cells=data.cells.map(col=>col.replace(/[0-9]/g,k=>indices[k]))
    makeTile(i,j,cells,data.sources)
    failures.delete(id)
  }catch(error){
    if(run!==session)return
    failures.set(id,performance.now()+30000)
    if(!tiles.size)fallback()
  }finally{if(run===session)busy=false}
}
function stream(){
  if(offline||busy)return
  const {x,z}=player,i=tileIndex(x),j=tileIndex(z)
  const candidates=[]
  for(const [id,expiry] of failures)if(performance.now()>=expiry)failures.delete(id)
  for(let a=i-1;a<=i+1;a++)for(let b=j-1;b<=j+1;b++){
    const id=key(a,b)
    if(tiles.has(id)||performance.now()<failures.get(id))continue
    const dist=Math.hypot(Math.max(0,Math.abs(a*N-x)-HALF),Math.max(0,Math.abs(b*N-z)-HALF))
    if(dist<84)candidates.push({a,b,dist})
  }
  if(candidates.length){
    const {a,b}=candidates.sort((a,b)=>a.dist-b.dist)[0]
    load(a,b)
  }
  if(tiles.size>12){
    const far=[...tiles].sort((a,b)=>distance(b[1])-distance(a[1]))
    discard(far[0][0])
  }
}
function distance(tile){return Math.hypot(tile.x+HALF-player.x,tile.z+HALF-player.z)}
function spawn(){
  let best=Infinity
  const roads=String(codes.indexOf('Gris foncé'))
  for(let z=-HALF;z<HALF;z++)for(let x=-HALF;x<HALF;x++){
    const c=cell(x,z)
    if(c?.length!==1)continue
    let score=Math.hypot(x,z)+(c===roads?0:22)
    if(score>best)continue
    for(const [a,b] of [[2,0],[-2,0],[0,2],[0,-2]]){
      if(cell(x+a,z+b)!==c)score+=3
    }
    if(score<best){best=score;player.x=x+.5;player.z=z+.5}
  }
  if(!Number.isFinite(best))return false
  let longest=0
  for(let a=0;a<32;a++){
    const yaw=a*Math.PI/16
    let score=0
    for(let r=1;r<42;r++){
      const c=cell(player.x+Math.sin(yaw)*r,player.z-Math.cos(yaw)*r)
      if(c?.length!==1)break
      score+=c===roads?2:1
    }
    if(score>longest){longest=score;player.yaw=yaw}
  }
  return true
}
function free(x,z){
  for(const dx of [-.22,.22])for(const dz of [-.22,.22])
    if(cell(x+dx,z+dz)?.length!==1)return false
  return true
}
const down=(...names)=>names.some(name=>keys.has(name))?1:0
function move(dt){
  const p=player
  p.yaw+=(down('arrowright')-down('arrowleft'))*dt*1.9
  const forward=down('z','w','arrowup')-down('s','arrowdown')
  const side=down('d')-down('q','a')
  const step=dt*(down('shift')?7:3)/Math.max(1,Math.hypot(forward,side))
  const x=p.x+step*(Math.sin(p.yaw)*forward+Math.cos(p.yaw)*side)
  const z=p.z+step*(-Math.cos(p.yaw)*forward+Math.sin(p.yaw)*side)
  if(free(x,p.z))p.x=x
  if(free(p.x,z))p.z=z
}
function render(time){
  const dt=Math.min(.06,(time-previous)/1000)
  previous=time
  move(dt);stream()
  const {x,z,yaw,pitch}=player
  const scale=Math.min(1.5,devicePixelRatio,1600/screen.clientWidth)
  const width=Math.round(screen.clientWidth*scale),height=Math.round(screen.clientHeight*scale)
  if(screen.width!==width||screen.height!==height){
    screen.width=width;screen.height=height
    gl.viewport(0,0,width,height)
  }
  screen.style.background=`linear-gradient(#479ad8, #bfdfef ${Math.round(52+pitch*73)}%,#bfdfef)`
  gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT)
  gl.uniform1f(uniform('aspect'),width/height)
  gl.uniform2f(uniform('angles'),yaw,pitch)
  gl.uniform3f(uniform('camera'),x,1.72,z)
  radar.clearRect(0,0,172,172)
  radar.imageSmoothingEnabled=false
  for(const tile of tiles.values()){
    const dx=tile.x-x,dz=tile.z-z
    if(dx>78||dz>78||dx+N< -78||dz+N< -78)continue
    gl.bindVertexArray(tile.vao)
    gl.uniform2f(uniform('offset'),tile.x,tile.z)
    gl.drawArraysInstanced(gl.TRIANGLE_STRIP,0,4,tile.count)
    radar.drawImage(tile.map,86+dx*2,86+dz*2,N*2,N*2)
  }
  radar.save();radar.translate(86,86);radar.rotate(yaw)
  radar.fillStyle='#ffcb39';radar.strokeStyle='#112834';radar.lineWidth=2
  radar.beginPath();radar.moveTo(0,-12);radar.lineTo(8,9);radar.lineTo(0,5);radar.lineTo(-8,9);radar.closePath()
  radar.fill();radar.stroke();radar.restore()
  if(!offline){
    const current=tiles.get(key(tileIndex(x),tileIndex(z)))
    el('position').textContent=location(x,z).join(', ')+' · '+tiles.size+(tiles.size===1?' zone en mémoire':' zones en mémoire')
    el('credits').textContent=current.sources
    el('walkInfo').textContent=busy?'Préchargement…':failures.size?'Zone voisine indisponible · nouvel essai automatique':''
  }
  frame=requestAnimationFrame(render)
}
function leave(){
  session?.abort();session=null
  cancelAnimationFrame(frame)
  for(const id of tiles.keys())discard(id)
  keys.clear();failures.clear();look=null
  panel.close()
}
el('startWalk').onclick=async()=>{
  if(!view||panel.open)return
  panel.showModal()
  screen.focus()
  el('position').textContent=el('credits').textContent=''
  el('here').disabled=true
  el('walkInfo').textContent='Préparation du quartier…'
  const run=session=new AbortController()
  player={x:0,z:0,pitch:-.08,yaw:0}
  origin=view.center
  settings={source:el('source').value,relief:el('settings').elements.relief.value}
  offline=false
  try{
    if(!program)setup()
    if(view.fiction||!origin)fallback()
    else await load(0,0)
    if(run!==session)return
    if(!spawn())throw Error('Aucun sol libre. Choisissez une zone plus dégagée.')
    el('here').disabled=offline
    el('walkInfo').textContent=offline?'Balade locale · Limites de la maquette':''
    el('credits').textContent=tiles.get('0,0').sources
    previous=performance.now()
    frame=requestAnimationFrame(render)
  }catch(e){el('walkInfo').textContent=e.message}
}
el('leave').onclick=leave
panel.oncancel=e=>{e.preventDefault();leave()}
el('here').onclick=()=>{
  const [lat,lng]=location(player.x,player.z)
  leave()
  recenter(+lat,+lng)
}
window.addEventListener('keydown',e=>{
  if(!panel.open||e.ctrlKey||e.altKey||e.metaKey)return
  const key=e.key.toLowerCase()
  if(key.startsWith('arrow'))e.preventDefault()
  keys.add(key)
})
window.addEventListener('keyup',e=>keys.delete(e.key.toLowerCase()))
window.addEventListener('blur',()=>keys.clear())
screen.onpointerdown=e=>{
  screen.setPointerCapture(e.pointerId)
  look=[e.clientX,e.clientY]
}
screen.onpointermove=e=>{
  if(!look)return
  player.yaw+=(e.clientX-look[0])*.005
  player.pitch=Math.max(-1.35,Math.min(1.35,player.pitch-(e.clientY-look[1])*.005))
  look=[e.clientX,e.clientY]
}
screen.onlostpointercapture=()=>{look=null}
})()
