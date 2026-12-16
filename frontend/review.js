const $ = id => document.getElementById(id);
const params = new URLSearchParams(location.search);
const query = new URLSearchParams();
for (const key of ["project", "source"]) if (params.has(key)) query.set(key, params.get(key));
const drive = query.get("source") === "drive";
const url = "/api/review?" + query;
$("report").href = $("full-report").href = "/calidad?" + query;
$("back").href = "./index.html?" + query;
const groups = {
  change: "Cambio de encuadre", ceiling: "Cielo raso", outside: "Fuera de obra",
  detail: "Poco detalle", light: "Poca luz", odd: "Vista sin reconocer",
  jpeg: "JPEG incompleto", empty: "Archivo vacío", missing: "Sin vista previa", other: "Otras alertas",
  valid: "Válidas", invalid: "No válidas", selected: "Candidatas seleccionadas",
  blur: "Señal de baja nitidez", unflagged: "Sin señal de desenfoque", ready: "En galería",
};
let data, rows, filtered, selectable, current, action, batch;
const selected = new Set();
const chunkSize = 24;
let rendered = 0;
const initial = params.get("filter");
let tab = params.get("tab")==="done" ? "done" : ["selected","blur","unflagged","all"].includes(initial) ? "all" : "alerts";
const text = (id,value) => { $(id).textContent = value; };
const format = (r,full=false) => {
  if (!r.date) return "Fecha pendiente";
  const d = new Date(r.date.slice(0,19));
  if (isNaN(d)) return r.date;
  return d.toLocaleDateString("es-CR",{day:"numeric",month:"short",...(full?{year:"numeric"}:{})})+
    (r.date.includes("T") ? " · "+r.date.slice(11,16) : "");
};
function category(r) {
  const flags = r.quality.flags || [];
  if (flags.includes("scene_out_of_scope")) {
    return /cielo raso|techo (interior|de interior)|paneles (blancos|de techo)/i.test(r.quality.scene_review?.reason || "") ? "ceiling":"outside";
  }
  if (r.hint.group) return r.hint.group;
  if (flags.includes("scene_low_detail")) return "detail";
  if (flags.includes("probable_severe_darkness")) return "light";
  if (r.quality.status==="review") return r.url ? "other":"missing";
  return "";
}
function scope(t) {
  return rows.filter(r=>t==="all" || (t==="done" ? r.done : !r.done && r.group));
}
function matches(r,key) {
  const blur=[...(r.quality.flags||[]),...(r.quality.informational_flags||[])].includes("probable_blur");
  if (key==="blur"||key==="unflagged") return r.selected && blur===(key==="blur");
  if (key==="ready"||key==="selected") return r[key];
  return !key || r.group===key || r.category===key;
}
function options(prefer="",keep=false) {
  for (const b of document.querySelectorAll("[data-tab]")) {
    b.setAttribute("aria-pressed",String(b.dataset.tab===tab));
    b.querySelector("span").textContent=scope(b.dataset.tab).length.toLocaleString("es-CR");
  }
  const list=scope(tab);
  const menu=$("filter");
  menu.replaceChildren(new Option(tab==="alerts"?"Todas las alertas":tab==="done"?"Todas las decisiones":"Todas las fotos",""));
  for(const [key,name] of Object.entries(groups)){
    if(tab!=="all" && ["selected","blur","unflagged","ready"].includes(key)) continue;
    const n=list.filter(r=>matches(r,key)).length;
    if(n) menu.add(new Option(name+" ("+n+")",key));
  }
  if (prefer && groups[prefer] && ![...menu.options].some(o=>o.value===prefer)) {
    menu.add(new Option(groups[prefer]+" (0)",prefer));
  }
  menu.value=prefer;
  if(menu.selectedIndex<0) menu.selectedIndex=0;
  const previous=$("month").value;
  $("month").replaceChildren(new Option("Todos los meses",""));
  const dates=list.filter(r=>matches(r,menu.value)).map(r=>r.date?.slice(0,7)).filter(Boolean);
  if(keep && previous) dates.push(previous);
  for(const value of [...new Set(dates)].sort()){
    const d=new Date(value+"-01T12:00");
    $("month").add(new Option(d.toLocaleDateString("es-CR",{month:"long",year:"numeric"}),value));
  }
  $("month").value=dates.includes(previous)?previous:"";
}
function showList(){
  selected.clear();
  filtered=scope(tab).filter(r=>matches(r,$("filter").value)&&(!r.date? !$("month").value:r.date.startsWith($("month").value)));
  if(tab==="alerts") {
    const order=Object.keys(groups);
    filtered.sort((a,b)=>order.indexOf(a.group)-order.indexOf(b.group) || Number(!a.url)-Number(!b.url));
  }
  selectable=filtered.filter(r=>r.token);
  rendered=0;
  $("review-grid").replaceChildren();
  observer?.disconnect();
  text("list-title",groups[$("filter").value]||({alerts:"Fotos por revisar",done:"Decisiones guardadas",all:"Todas las fotografías"})[tab]);
  text("count",filtered.length+" fotos");
  $("empty").hidden=!!filtered.length;
  document.querySelector(".q-panels").hidden=!filtered.length;
  text("empty",tab==="done"?"Todavía no hay decisiones guardadas.":"No hay fotos para este filtro.");
  focusPhoto(0);
  if (filtered.length) observer?.observe($("more"));
}
const observer = "IntersectionObserver" in window ? new IntersectionObserver(entries=>{
  if(entries.some(e=>e.isIntersecting)) appendPhotos();
},{rootMargin:"0px 0px 480px"}) : null;
function appendPhotos(){
  if(rendered>=filtered.length) return;
  const part=document.createDocumentFragment();
  const end=Math.min(rendered+chunkSize,filtered.length);
  for(let index=rendered;index<end;index++){
    const r=filtered[index];
    const tile=document.createElement("div");
    tile.className="q-tile";
    const b=document.createElement("button");
    b.setAttribute("aria-current",String(r===current));
    b.setAttribute("aria-label",format(r,true)+" · "+(groups[r.group]||"Fotografía"));
    b.onclick=()=>{
      focusPhoto(index);
      if(matchMedia("(max-width:810px)").matches) $("preview").scrollIntoView({block:"start"});
    };
    if(r.url){
      const img=new Image(); img.src=r.url;img.alt="";img.loading="lazy";b.append(img);
    } else {
      const note=document.createElement("em");note.textContent=r.group==="empty"?"Archivo vacío":"Sin vista previa";b.append(note);
    }
    const cap=document.createElement("span");cap.textContent=format(r);b.append(cap);
    tile.append(b);
    if(r.token){
      const pick=document.createElement("input");
      pick.type="checkbox";pick.checked=selected.has(r);pick.setAttribute("aria-label","Seleccionar "+format(r,true));
      pick.onchange=()=>toggle(r,pick.checked);tile.append(pick);
    }
    part.append(tile);
  }
  $("review-grid").append(part);
  rendered=end;
  text("progress",rendered+" de "+filtered.length+" fotos");
  $("load-more").hidden=rendered===filtered.length;
  if(rendered===filtered.length) observer?.disconnect();
  else if(observer && $("more").getBoundingClientRect().top<innerHeight+480) {
    requestAnimationFrame(appendPhotos);
  }
}
$("load-more").onclick=appendPhotos;
function focusPhoto(index,follow=false){
  current=filtered[index];
  if(!current) return;
  const host=$("review-grid");
  host.querySelector('[aria-current="true"]')?.setAttribute("aria-current","false");
  if(index>=rendered) appendPhotos();
  const tile=host.children[index];
  tile.querySelector("button").setAttribute("aria-current","true");
  if(follow && !matchMedia("(max-width:810px)").matches) tile.scrollIntoView({block:"nearest"});
  $("prev").disabled=index===0;
  $("next").disabled=index===filtered.length-1;
  const r=current;
  text("date",format(r,true));
  text("state",r.done?groups[r.group]:r.ready?"En galería":"Fuera de galería");
  $("photo").hidden=$("zoom").hidden=!r.url;
  $("unavailable").hidden=!!r.url;
  if(r.url) $("photo").src=r.url;
  else $("photo").removeAttribute("src");
  text("unavailable",r.group==="empty"?"Archivo vacío (0 bytes). Se necesita otra copia.":r.quality.flags?.includes("read_or_decode_error")?"Archivo vacío o ilegible. Se necesita una copia válida.":"No hay una copia local para revisar.");
  text("reason",groups[r.group] || (r.duplicate?"Fotografía duplicada":"Sin alertas de encuadre"));
  text("explain",r.done?"Decisión guardada el "+new Date(r.decision.at).toLocaleString("es-CR")+".":(
    r.quality.scene_review?.reason || r.hint.note || ({
      light:"Revisa si se distingue el área de trabajo a pesar de la oscuridad.",
      detail:"Comprueba si el contraste permite identificar la obra.",
      missing:"Recupera la imagen en su fuente antes de evaluarla."
    })[r.group] || r.quality.reasons?.[0] || "Comprueba si se distingue el frente de trabajo."));
  const m=r.quality.metrics || {};
  $("metrics").replaceChildren();
  for(const [label,value] of Object.entries({"Resolución":m.width?m.width+" × "+m.height:null,"Luz media":m.mean_luminance,"Contraste":m.luminance_std,"Nitidez":m.laplacian_variance,"Cámara":r.camera})){
    const item=document.createElement("div"),k=document.createElement("dt"),v=document.createElement("dd");
    k.textContent=label;v.textContent=typeof value==="number"?value.toFixed(1):value||"—";item.append(k,v);$("metrics").append(item);
  }
  text("obs",r.observation||"La nitidez es una medida orientativa, no un porcentaje.");
  $("origin").hidden=!r.origin?.startsWith("https://drive.google.com/");
  if(!$("origin").hidden) $("origin").href=r.origin;
  text("raw",JSON.stringify({archivo:r.name,calidad:r.quality,alerta:r.hint,decisión:r.decision},null,2));
  buttons();
}
function toggle(r,on){ if(on) selected.add(r);else selected.delete(r);buttons(); }
function buttons(){
  const total=selectable.length;
  const n=selected.size;
  $("pick-all").indeterminate=n>0 && n<total;
  $("pick-all").checked=total>0 && n===total;
  $("pick-all").disabled=!total;
  text("pick-total","Seleccionar todas ("+total+")");
  $("clear-selection").hidden=!n;
  const box=$("review-grid").querySelector('[aria-current="true"] + input');
  if(box) box.checked=selected.has(current);
  $("pick-current").disabled=!current.token;
  $("pick-current").checked=selected.has(current);
  text("selected-count",selected.size?selected.size+" seleccionadas":"");
  $("valid").disabled=$("invalid").disabled=!n&&!current.token;
  $("reset").hidden=!(n?[...selected].every(r=>r.done):current.done);
  text("valid",n>1?"✓ Válidas ("+n+")":"✓ Válida");
  text("invalid",n>1?"✕ No válidas ("+n+")":"✕ No válida");
  text("effect",n?"La decisión se aplicará a toda la selección cuando confirmes.":current.token?"La decisión se aplica a esta foto cuando confirmes.":"Sin copia verificable para decidir sobre esta foto.");
}
async function load(message="",prefer=initial){
  const res=await fetch(url);
  if(!res.ok)throw Error("No se pudo cargar la revisión. Abre la versión actual del servidor local.");
  data=await res.json();
  text("back",data.name);
  rows=data.rows.sort((a,b)=>(a.date||"").localeCompare(b.date||""));
  for(const r of rows){
    r.category??=category(r);r.done=["valid","invalid"].includes(r.decision.action);
    r.group=r.done?r.decision.action:r.category;
  }
  $("totals").replaceChildren();
  for(const [key,label] of Object.entries({received:"Registradas",ready:"En galería",review:"En revisión técnica",rejected:"Excluidas",duplicates:"Duplicadas",pending:"Pendientes"})){
    const div=document.createElement("div"),num=document.createElement("b");
    num.textContent=data.counts[key]??0;div.append(num,label);$("totals").append(div);
  }
  $("loaded").hidden=false;
  if(!scope(tab).length&&tab==="alerts"&&!message)tab="all";
  const defaultFilter=!prefer && tab==="alerts" && scope(tab).some(r=>r.group==="change")?"change":"";
  options(prefer||defaultFilter,!!message);showList();text("review-status",message);
}
function ask(which){
  action=which;batch=selected.size?[...selected]:[current];
  const n=batch.length,subject=n===1?"esta foto":"estas "+n+" fotos";
  text("decision-title",({valid:"¿Marcar como válida"+(n>1?"s":""),invalid:"¿Marcar como no válida"+(n>1?"s":""),reset:"¿Deshacer la revisión de"})[action]+" "+subject+"?");
  const effect=n===1
    ? {valid:"La foto podrá mostrarse en la galería y usarse en futuras muestras.",invalid:"La foto quedará fuera de la galería y de futuras muestras.",reset:"La foto volverá al estado indicado por los controles automáticos."}
    : {valid:"Las fotos podrán mostrarse en la galería y usarse en futuras muestras.",invalid:"Las fotos quedarán fuera de la galería y de futuras muestras.",reset:"Las fotos volverán al estado indicado por los controles automáticos."};
  text("decision-text",data.name+" · "+effect[which]+" Si cambia la muestra, el resumen puede quedar pendiente. Se conservan los originales.");
  const counts=new Map();
  for(const r of batch){
    const label=groups[r.category] || "Sin alerta de encuadre";
    counts.set(label,1+(counts.get(label)||0));
  }
  text("breakdown",n===1?format(batch[0],true):[...counts].map(([name,count])=>name+" ("+count+")").join(" · "));
  $("sample").replaceChildren(...batch.map(r=>{const img=new Image();img.loading=n===1?"eager":"lazy";img.src=r.url;img.title=img.alt=format(r,true);return img;}));
  text("save-error","");$("sample").scrollTop=0;$("confirm").showModal();$("cancel").focus();
}
$("save").onclick=async()=>{
  $("cancel").disabled=$("save").disabled=true;
  try{
    const result=await fetch(url.split("?")[0],{method:"POST",headers:{"Content-Type":"application/json"},
      body:JSON.stringify({project:data.project,drive,action,items:batch.map(r=>({id:r.id,token:r.token}))})});
    const response=await result.json();
    if(!result.ok) throw Error(response.error||"No se guardó la selección.");
    if(response.saved!==batch.length) throw Error("El total guardado no coincide. Recarga para comprobar las decisiones.");
    $("confirm").close();
    const msg=response.saved+(response.saved===1?" foto actualizada.":" fotos actualizadas.");
    text("review-status",msg+" Actualizando la lista…");
    await load(msg,$("filter").value);
  }catch(e){text($("confirm").open?"save-error":"review-status",e.message)}
  finally{$("cancel").disabled=$("save").disabled=false}
};
$("confirm").oncancel=e=>{if($("save").disabled)e.preventDefault()};
$("cancel").onclick=()=>$("confirm").close();
for(const key of ["valid","invalid","reset"]) $(key).onclick=()=>ask(key);
$("pick-current").onchange=e=>toggle(current,e.target.checked);
function selectAll(on){
  selected.clear();
  if(on) for(const r of selectable) selected.add(r);
  for(const box of $("review-grid").querySelectorAll("input")) box.checked=on;
  buttons();
}
$("pick-all").onchange=e=>selectAll(e.target.checked);
$("clear-selection").onclick=()=>selectAll(false);
$("prev").onclick=()=>focusPhoto(filtered.indexOf(current)-1,true);
$("next").onclick=()=>focusPhoto(filtered.indexOf(current)+1,true);
$("zoom").onclick=$("photo").onclick=()=>{
  text("large-date",format(current,true));$("large").querySelector("img").src=current.url;$("large").showModal();
};
$("close").onclick=()=>$("large").close();
$("filter").onchange=()=>{options($("filter").value);showList()};
$("month").onchange=showList;
document.querySelectorAll("[data-tab]").forEach(b=>b.onclick=()=>{
  tab=b.dataset.tab;$("month").value="";options();showList();
});
load().catch(e=>text("review-status",location.protocol==="file:"?"Abre dIAra desde el servidor local para revisar las fotos.":e.message));
