const $=id=>document.getElementById(id);
const preview=new URLSearchParams(location.search).get('preview')==='1';
const suffix=preview?'?preview=1':'';
let monthsAvailable=[],data,mode='day',selectedMonth,ids=[],position=0,timer=null,loading=false;
function dateLabel(value) {
  const date = new Date(value + 'T12:00:00Z');
  return Number.isNaN(date.getTime()) ? 'Fecha no disponible' :
    new Intl.DateTimeFormat('es-CR', {day:'numeric', month:'short', year:'numeric', timeZone:'UTC'}).format(date);
}
function timeLabel(value){const match=(value||'').match(/T(\d{2}):(\d{2})/);if(!match)return 'Hora no disponible';const hour=Number(match[1]);return `${hour%12||12}:${match[2]} ${hour<12?'a. m.':'p. m.'}`;}
function imageDateLabel(image){const date=image.reference_date||(image.reference_datetime||'').slice(0,10);return date?dateLabel(date):'Fecha no disponible';}
function imageStamp(image){return imageDateLabel(image)+' · '+timeLabel(image.reference_datetime);}
function fullDateLabel(d){return new Intl.DateTimeFormat('es-CR',{day:'numeric',month:'long',year:'numeric',timeZone:'UTC'}).format(new Date(d+'T12:00:00Z'));}
const monthLabel=d=>new Intl.DateTimeFormat('es-CR',{month:'long',year:'numeric',timeZone:'UTC'}).format(new Date(d+'-02T12:00:00Z'));
const text=(id,value)=>{$(id).textContent=value??'';};
function paragraph(host,value,className=''){const p=document.createElement('p');p.textContent=value;p.className=className;host.append(p);return p;}
function stop(){clearInterval(timer);timer=null;text('play','▷ Reproducir');}
function busy(value){loading=value;$('content').setAttribute('aria-busy',String(value));draw();}
function updateModes(){document.querySelectorAll('[data-mode]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.mode===mode)));['day','month','range'].forEach(m=>$(m+'-filter').hidden=m!==mode);}
function updateTimeline(){const index=monthsAvailable.indexOf(selectedMonth);$('month-select').value=selectedMonth||'';$('month-prev').disabled=index<=0;$('month-next').disabled=index<0||index>=monthsAvailable.length-1;const count=data?.months[selectedMonth]?.coverage.analyzed_days||0;text('month-count',`${count} ${count===1?'día analizado':'días analizados'} · muestra parcial`);}
function changeMonth(value){if(!monthsAvailable.includes(value))return;stop();selectedMonth=value;applyMonth();}

function setMode(value) {
  if (!data) return;
  stop();
  closeObservations();
  setExpanded(false);
  mode = value;
  updateModes();
  const comparing = mode === 'range';
  $('comparison').hidden = !comparing;
  $('content').hidden = comparing;
  document.querySelector('.reading').hidden = comparing;
  $('compare-findings').hidden = !comparing;
  text('range-error', '');
  if (mode === 'day') applyDay();
  else if (mode === 'month') applyMonth();
  else initCompareDates();
}

function summaryForDisplay(value){return value.replace('; no es un total de personas únicas del día.','.').replace(' La presencia no confirma su operación.','').replace(' La presencia de personal o equipos no equivale a avance físico.','');}
function renderSummary(value){const host=$('description');host.replaceChildren();summaryForDisplay(value).split(/(Personas visibles por captura:|Equipos identificados por el modelo:|Hay indicios compatibles con)/g).forEach(part=>{if(/^(Personas visibles por captura:|Equipos identificados por el modelo:|Hay indicios compatibles con)$/.test(part)){const label=document.createElement('strong');label.textContent=part;host.append(label);}else host.append(document.createTextNode(part));});}
function render(result){stop();closeObservations();setExpanded(false);ids=result.ids.filter(id=>data.images[id]);position=0;text('findings-title',result.mode==='day'?'Qué se observa este día':result.mode==='month'?'Qué se observa este mes':'Qué se observa en este período');text('summary-kind',result.kind);text('period',result.title);renderSummary(result.summary);text('period-state',result.state);$('coverage').replaceChildren();(result.compactCoverage||result.coverage).forEach(value=>{const badge=document.createElement('span');badge.className='pill';badge.textContent=value;$('coverage').append(badge);});$('coverage-full').replaceChildren();result.coverage.forEach(value=>paragraph($('coverage-full'),value,'note'));$('coverage-details').open=false;busy(false);}
function applyDay(){updateDayArrows();const value=$('day').value;if(!value){render({mode:'day',kind:'Resumen diario',title:'Sin registro analizado disponible',summary:'Selecciona una fecha para consultar sus registros. No hay un último análisis elegible para mostrar.',ids:[],coverage:['0 días analizados','0 imágenes en esta vista'],state:'No se muestran resultados pendientes como aprobados.'});return;}
 const d=data.days[value],photos=d?.imagenes_visualizador||[];const states={analyzed:preview?'Análisis disponibles en vista de prueba, pendientes de revisión.':'Análisis revisados disponibles.',rejected:'Las fotografías seleccionadas fueron descartadas; no implica ausencia de trabajo.',quality_review:'Hay fotos seleccionadas pendientes de revisión de calidad o privacidad.',analysis_pending:'Hay fotos seleccionadas pendientes de análisis válido o aprobación.',not_sampled:'Hay fotografías inventariadas de este día, pero está fuera de la muestra analizada.'};
 render({mode:'day',kind:'Resumen diario',title:fullDateLabel(value),summary:d?.summary||'No hay fotografías inventariadas para esta fecha. Esto no demuestra inactividad.',ids:photos,compactCoverage:[`${d?.counts.analyzed||0} fotos analizadas`],coverage:[`${d?.counts.analyzed?1:0} día analizado`,`${d?.counts.analyzed||0} fotos analizadas de ${d?.counts.selected||0} seleccionadas`,`${photos.length} imágenes en esta vista`],state:d?states[d.status]||'Registro pendiente.':'Día sin fotos en el inventario disponible.'});}
function applyMonth(){const m=data.months[selectedMonth];updateTimeline();if(!m)return;render({mode:'month',kind:'Resumen mensual',title:monthLabel(selectedMonth),summary:m.summary,ids:m.imagenes_visualizador,compactCoverage:[`${m.coverage.analyzed_days} días analizados`],coverage:[`${m.coverage.analyzed_days} días analizados`,`${m.coverage.selected_days} días seleccionados / ${m.coverage.calendar_days} días calendario`,`${m.imagenes_visualizador.length} imágenes representativas en esta vista`],state:`${m.coverage.inventoried_days} días con fotos inventariadas. Muestra parcial${preview?'; los análisis están pendientes de revisión':''}.`});}
function availableDays(){return Object.keys(data?.days||{}).filter(d=>data.days[d].counts.analyzed>0).sort();}
function updateDayArrows(){const days=availableDays(),value=$('day').value;$('day-prev').disabled=!days.some(d=>d<value);$('day-next').disabled=!days.some(d=>d>value);}
function moveDay(direction){const days=availableDays(),value=$('day').value;const target=direction<0?days.filter(d=>d<value).at(-1):days.find(d=>d>value);if(!target)return;stop();$('day').value=target;applyDay();}

function setExpanded(expanded) {
  stop();
  const button = $(mode === 'range' ? 'expand-compare' : 'expand-image');
  document.querySelector('.workspace').classList.toggle('viewer-expanded', expanded);
  $('expand-image').setAttribute('aria-pressed', String(expanded && mode !== 'range'));
  $('expand-compare').setAttribute('aria-pressed', String(expanded && mode === 'range'));
  const label = expanded ? 'Restaurar tamaño del visor' : mode === 'range' ? 'Ampliar deslizador' : 'Ampliar imagen';
  button.setAttribute('aria-label', label);
  button.title = label;
}

const observationTriggers = ['observations', 'compare-observations', 'compare-observations-a', 'compare-observations-b'];
let observationTrigger = null;

function closeObservations(restoreFocus = false) {
  if (!observationTrigger) return;
  $(observationTrigger).setAttribute('aria-expanded', 'false');
  $('observation-panel').hidden = true;
  if (restoreFocus) $(observationTrigger).focus();
  observationTrigger = null;
}

function updateObservations() {
  if (!observationTrigger) return;
  if (observationTrigger === 'observations') {
    text('image-title', 'Observaciones de esta imagen');
    imageObservations();
    return;
  }
  const side = {'compare-observations-a':'a', 'compare-observations-b':'b'}[observationTrigger];
  text('image-title', side ? 'Observaciones de la foto ' + (side === 'a' ? 'inicial' : 'posterior') : 'Observaciones de ambas imágenes');
  compareObservations(side);
}

function toggleObservations(id) {
  const wasOpen = observationTrigger === id;
  closeObservations();
  if (wasOpen) return;
  stop();
  observationTrigger = id;
  $(id).setAttribute('aria-expanded', 'true');
  updateObservations();
  $('observation-panel').hidden = false;
  $('image-title').focus();
}

function draw() {
  const host = $('photo-frame');
  const image = data?.images[ids[position]];
  const photoSelect = $('carousel-photo-time');
  host.replaceChildren();
  text('counter', `${image ? position + 1 : 0} / ${ids.length}`);
  $('prev').disabled = $('next').disabled = $('play').disabled = loading || ids.length < 2;
  $('observations').disabled = $('expand-image').disabled = loading || !image;
  $('photo-meta').hidden = !image;
  if (!image) {
    paragraph(host, loading ? 'Cargando fotografías…' : 'Sin fotografías analizadas disponibles para este período. Puedes elegir otra fecha o volver al último registro.', 'empty');
    text('caption', '');
    return;
  }
  photoSelect.replaceChildren();
  ids.forEach((id, index) => {
    const option = document.createElement('option');
    option.value = String(index);
    option.textContent = imageStamp(data.images[id]);
    photoSelect.append(option);
  });
  photoSelect.value = String(position);
  text('photo-camera', image.camera_id || 'Cámara no identificada');
  const source = image.reference_source === 'filename' ? 'nombre del archivo' : image.reference_source || 'fuente no disponible';
  text('caption', `Fecha y hora de referencia: ${source}. Zona horaria de captura no confirmada.`);

  const img = document.createElement('img');
  img.alt = 'Fotografía de la obra: ' + image.name;
  img.onerror = () => {
    if (!host.contains(img)) return;
    stop();
    closeObservations();
    host.replaceChildren();
    paragraph(host, 'La copia de esta fotografía no está disponible. Puedes consultar otra imagen.', 'empty');
    $('observations').disabled = $('expand-image').disabled = true;
  };
  host.append(img);
  if (image.media_url) img.src = image.media_url;
  else img.onerror();
  updateObservations();
}

function step(value) {
  if (!ids.length || loading) return;
  position = (position + value + ids.length) % ids.length;
  draw();
}

function section(host,title,values){if(!values?.length)return;const block=document.createElement('section');block.className='detail';const h=document.createElement('h3');h.textContent=title;block.append(h);const ul=document.createElement('ul');values.forEach(value=>{const li=document.createElement('li');li.textContent=value;ul.append(li);});block.append(ul);host.append(block);}
function imageObservations(){const image=data.images[ids[position]];if(!image)return;const host=$('image-body');host.replaceChildren();paragraph(host,imageStamp(image),'note');paragraph(host,image.name,'observation-file note');const o=image.observations;
 if(!o)paragraph(host,'Análisis pendiente o no disponible para esta imagen.');else{paragraph(host,o.description);const certainty={observed:'visible según el modelo',possible:'posible',not_determinable:'no determinable'};section(host,'Personas y maquinaria',[`Personas visibles en esta toma: ${o.people_visible??'no determinable'}`,...o.machinery.map(m=>`${m.type} · cantidad visible: ${m.count_visible??'no determinable'} · operación: ${certainty[m.operating]||m.operating}.`)]);section(host,'Actividades o indicios',o.activities.map(a=>`${a.label} · ${certainty[a.certainty]||a.certainty}`));for(const [key,title] of [['construction_elements','Elementos constructivos'],['visible_materials','Materiales'],['apparent_processes','Procesos aparentes']])section(host,title,(o[key]||[]).map(a=>`${a.label} · ${certainty[a.certainty]||a.certainty}. Evidencia: ${(Array.isArray(a.evidence)?a.evidence:[a.evidence]).join('; ')}`));section(host,'Protección y condiciones visibles',[`Casco: ${certainty[o.ppe.helmet]||o.ppe.helmet}. Chaleco: ${certainty[o.ppe.vest]||o.ppe.vest}.`,`Condiciones visibles: ${certainty[o.visible_weather]||o.visible_weather||'no determinables'}. Etapa orientativa: ${certainty[o.apparent_stage]||o.apparent_stage||'no determinable'}.`]);section(host,'Limitaciones',[...new Set([...(o.limitations||[]),...(o.ppe.limitations||[]),...(o.uncertain_observations||[]),...['construction_elements','visible_materials','apparent_processes'].flatMap(k=>(o[k]||[]).flatMap(a=>a.limitations||[]))])]);}
 const p=image.analysis_provenance;section(host,'Procedencia y alcance',[`Estado: ${image.analysis_review?.status==='approved'?'revisado':'pendiente de revisión'}. Estas observaciones corresponden únicamente a esta fotografía.`,p?`Modelo: ${p.model.version||p.model.name}. Análisis generado: ${p.generated_at}.`:'Procedencia del análisis no disponible.',`Cámara: ${image.camera_id||'no identificada'}. Fecha de referencia: ${image.reference_source==='filename'?'nombre del archivo':image.reference_source||'no disponible'}.`]);}
function compareObservations(selectedSide) {
  const host = $('image-body');
  const certainty = {observed:'visible según el modelo',possible:'posible',not_determinable:'no determinable'};
  const label = value => certainty[value] || value || 'no determinable';
  host.replaceChildren();
  for (const side of (selectedSide ? [selectedSide] : ['a','b'])) {
    const image = data.images[$('compare-photo-' + side).value];
    if (!image) continue;
    const o = image.observations;
    const heading = document.createElement('h3');
    heading.textContent = (side === 'a' ? 'Momento inicial · ' : 'Momento posterior · ') + imageStamp(image);
    host.append(heading);
    paragraph(host, o.description);
    section(host, 'Personas y maquinaria', [
      `Personas visibles: ${o.people_visible ?? 'no determinable'}`,
      ...o.machinery.map(m => `${m.type} · cantidad visible: ${m.count_visible ?? 'no determinable'} · operación: ${label(m.operating)}`)
    ]);
    section(host, 'Actividades', o.activities.map(a => `${a.label} · ${label(a.certainty)}`));
    for (const [key, title] of [['construction_elements','Elementos constructivos'],['visible_materials','Materiales'],['apparent_processes','Procesos aparentes']]) {
      section(host, title, (o[key] || []).map(a => `${a.label} · ${label(a.certainty)}. Evidencia: ${(Array.isArray(a.evidence) ? a.evidence : [a.evidence]).join('; ')}`));
    }
    const review = image.analysis_review?.status === 'approved' ? 'Revisión humana completada.' : 'Revisión humana pendiente.';
    paragraph(host, `Protección visible: casco ${label(o.ppe.helmet)}; chaleco ${label(o.ppe.vest)}. Condiciones: ${label(o.visible_weather)}. ${review}`, 'note');
  }
}

function initCompareDates() {
  const dates = availableDays().filter(date => compareIds(date).length);
  for (const id of ['from','to']) {
    const select = $(id);
    const previous = select.value;
    select.replaceChildren();
    dates.forEach(date => {
      const option = document.createElement('option');
      option.value = date;
      option.textContent = date.split('-').reverse().join('/');
      select.append(option);
    });
    select.disabled = dates.length < 2;
    if (dates.includes(previous)) select.value = previous;
  }
  if (dates.length < 2) {
    text('range-error', 'Se necesitan al menos dos días con fotos analizadas.');
    drawComparison();
    return;
  }
  if ($('from').value >= $('to').value) {
    $('from').value = dates.at(-2);
    $('to').value = dates.at(-1);
  }
  applyRange();
}

function compareIds(date) {
  return (data.days[date]?.imagenes_visualizador || []).filter(id => data.images[id]?.observations);
}

function applyRange() {
  const first = $('from').value;
  const last = $('to').value;
  if (!first || !last || first >= last) {
    text('range-error', 'La fecha inicial debe ser anterior a la posterior.');
    return;
  }
  text('range-error', '');
  for (const [side, date] of [['a', first], ['b', last]]) {
    const select = $('compare-photo-' + side);
    if (select.dataset.date === date) continue;
    select.dataset.date = date;
    select.replaceChildren();
    compareIds(date).forEach(id => {
      const option = document.createElement('option');
      option.value = id;
      option.textContent = imageStamp(data.images[id]);
      select.append(option);
    });
  }
  drawComparison();
}

function changeCompareDate(id) {
  if ($('from').value >= $('to').value) {
    const other = id === 'from' ? 'to' : 'from';
    const dates = Array.from($(other).options, option => option.value);
    const candidate = id === 'from' ? dates.find(date => date > $('from').value) :
      dates.filter(date => date < $('to').value).at(-1);
    if (!candidate) {
      $(id).value = $('compare-photo-' + (id === 'from' ? 'a' : 'b')).dataset.date || '';
      text('range-error', 'Elige una fecha inicial anterior a la posterior.');
      return;
    }
    $(other).value = candidate;
  }
  applyRange();
}

const comparisonView = document.querySelector('.compare-view');
const dragHandle = $('compare-divider').querySelector('span');

function drawComparison() {
  $('compare-photo-error').hidden = true;
  let count = 0;
  for (const side of ['a', 'b']) {
    const selector = $('compare-photo-' + side);
    const photo = $('compare-img-' + side);
    const image = data.images[selector.value];
    selector.disabled = !image;
    $('compare-observations-' + side).disabled = !image;
    photo.hidden = !image;
    if (!image) continue;
    count++;
    photo.onerror = () => {
      photo.hidden = true;
      $('compare-photo-error').hidden = false;
    };
    photo.alt = 'Fotografía de la obra: ' + image.name;
    if (image.media_url) photo.src = image.media_url;
    else photo.onerror();
    const moment = side === 'a' ? 'Inicial' : 'Posterior';
    text('compare-title-' + side, moment + ' · ' + imageStamp(image));
    text('compare-description-' + side, image.observations.description);
  }
  $('compare-empty').hidden = count === 2;
  $('compare-observations').disabled = $('expand-compare').disabled = count < 2;
  $('compare-slider').disabled = count < 2;
  dragHandle.tabIndex = count === 2 ? 0 : -1;
  $('compare-divider').hidden = count < 2;
  updateComparisonSlider();
  updateObservations();
}

function updateComparisonSlider() {
  const value = $('compare-slider').value;
  $('compare-img-a').style.clipPath = `inset(0 ${100 - value}% 0 0)`;
  $('compare-divider').style.left = value + '%';
  dragHandle.setAttribute('aria-valuenow', value);
}

function setComparisonLayout(overlay) {
  if (!overlay && $('expand-compare').getAttribute('aria-pressed') === 'true') setExpanded(false);
  comparisonView.classList.toggle('side-by-side', !overlay);
  $('compare-side').setAttribute('aria-pressed', String(!overlay));
  $('compare-overlay').setAttribute('aria-pressed', String(overlay));
  $('compare-slider').hidden = $('expand-compare').hidden = !overlay;
}

let compareDragPointer=null;
function dragPosition(event){const box=document.querySelector('.compare-view').getBoundingClientRect();$('compare-slider').value=String(Math.round(Math.max(0,Math.min(100,(event.clientX-box.left)/box.width*100))));updateComparisonSlider();}
dragHandle.addEventListener('pointerdown',event=>{if(event.button!==0)return;event.preventDefault();compareDragPointer=event.pointerId;dragHandle.setPointerCapture(event.pointerId);dragHandle.focus();dragPosition(event);});
dragHandle.addEventListener('pointermove',event=>{if(compareDragPointer===event.pointerId)dragPosition(event);});
for(const type of ['pointerup','pointercancel','lostpointercapture'])dragHandle.addEventListener(type,()=>{compareDragPointer=null;});
dragHandle.addEventListener('keydown',event=>{let value=Number($('compare-slider').value);if(event.key==='ArrowLeft'||event.key==='ArrowDown')value-=event.shiftKey?10:1;else if(event.key==='ArrowRight'||event.key==='ArrowUp')value+=event.shiftKey?10:1;else if(event.key==='Home')value=0;else if(event.key==='End')value=100;else return;event.preventDefault();$('compare-slider').value=String(Math.max(0,Math.min(100,value)));updateComparisonSlider();});

// Preferencia visual local; no modifica registros ni solicita análisis.
(()=>{
 const palettes=[
 ['terracota','Terracota','#B65D45','#F5F5F4'],
 ['acero','Azul acero','#36566F','#F2F2F0'],
 ['indigo','Índigo','#514B82','#F5F4F7'],
 ['cobre','Concreto y cobre','#B66B45','#F6F5F2'],
 ['ocre','Azul y ocre','#28435F','#FFFFFF'],
 ['ambar','Ámbar','#A97120','#F5F5F4'],
 ['ciruela','Ciruela','#73536D','#F5F5F4']
 ];
 const toggle=$('theme-toggle'),panel=$('theme-options'),list=$('theme-list');
 function darken(hex,f){return '#'+hex.slice(1).match(/../g).map(v=>Math.round(parseInt(v,16)*f).toString(16).padStart(2,'0')).join('');}
 function apply(id){const p=palettes.find(p=>p[0]===id)||palettes[0];const root=document.documentElement;
  // Más oscuro para texto y botones; la tonalidad de referencia se mantiene en las muestras.
  const accent=darken(p[2],p[0]==='ambar'||p[0]==='cobre'?.86:.95);root.style.setProperty('--theme-accent',accent);root.style.setProperty('--theme-text',darken(p[2],.78));root.style.setProperty('--theme-hover',darken(p[2],.72));root.style.setProperty('--theme-soft',(p[0]==='ocre'?'#C18A32':p[2])+'18');root.style.setProperty('--theme-secondary',p[0]==='ocre'?'#C18A32':accent);root.style.setProperty('--theme-bg',p[3]);
  list.querySelectorAll('button').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.palette===p[0])));
  try{localStorage.setItem('diara-palette',p[0]);}catch{}
 }
 function close(){panel.hidden=true;toggle.setAttribute('aria-expanded','false');}
 for(const p of palettes){const b=document.createElement('button');b.type='button';b.dataset.palette=p[0];b.setAttribute('aria-pressed','false');const sw=document.createElement('span');sw.className='theme-swatch';sw.style.setProperty('--swatch',p[2]);sw.setAttribute('aria-hidden','true');b.append(sw,document.createTextNode(p[1]));b.onclick=()=>{apply(p[0]);close();toggle.focus();};list.append(b);}
 let saved='terracota';try{saved=localStorage.getItem('diara-palette')||saved;}catch{}apply(saved);
 toggle.onclick=()=>{const open=panel.hidden;panel.hidden=!open;toggle.setAttribute('aria-expanded',String(open));if(open)list.querySelector('[aria-pressed="true"]').focus();};
 document.addEventListener('click',e=>{if(!e.target.closest('.theme-control'))close();});
 document.addEventListener('keydown',e=>{if(e.key==='Escape'&&!panel.hidden){close();toggle.focus();}});
})();
async function load(){if(location.protocol==='file:'){text('status','Esta vista necesita el servidor local del prototipo para consultar los registros.');return;}busy(true);text('status','Cargando registros…');try{const response=await fetch('/api/snapshot'+suffix);if(!response.ok)throw Error('No se pudieron cargar los registros.');data=await response.json();text('name',data.project.nombre);text('status','');text('updated','Actualización local de registros: '+data.project.generado_en);document.querySelectorAll('[data-mode]').forEach(b=>b.disabled=false);$('day').disabled=false;const latest=data.project.latest_analyzed_day;$('latest').disabled=!latest;$('day').value=latest||'';selectedMonth=latest?.slice(0,7)||data.project.months.filter(m=>data.months[m.month].coverage.selected_days>0).at(-1)?.month||data.project.months.at(-1)?.month;const months=data.project.months.filter(m=>data.months[m.month].coverage.selected_days>0);monthsAvailable=(months.length?months:data.project.months).map(m=>m.month);$('month-select').replaceChildren();monthsAvailable.forEach(month=>{const option=document.createElement('option');option.value=month;option.textContent=monthLabel(month);$('month-select').append(option);});$('month-select').disabled=!monthsAvailable.length;if(latest){$('from').value=latest.slice(0,7)+'-01';$('to').value=latest;}mode='day';updateModes();updateTimeline();applyDay();}
 catch(error){busy(false);text('status','No se pudieron cargar los registros. '+error.message);const retry=document.createElement('button');retry.textContent='Reintentar';retry.onclick=load;$('status').append(retry);}}

document.querySelectorAll('[data-mode]').forEach(button => button.onclick = () => setMode(button.dataset.mode));
$('day').onchange = applyDay;
$('day-prev').onclick = () => moveDay(-1);
$('day-next').onclick = () => moveDay(1);
$('month-select').onchange = () => changeMonth($('month-select').value);
$('month-prev').onclick = () => changeMonth(monthsAvailable[monthsAvailable.indexOf(selectedMonth)-1]);
$('month-next').onclick = () => changeMonth(monthsAvailable[monthsAvailable.indexOf(selectedMonth)+1]);
$('latest').onclick = () => {
  if (!data?.project.latest_analyzed_day) return;
  $('day').value = data.project.latest_analyzed_day;
  setMode('day');
};
$('prev').onclick = () => { stop(); step(-1); };
$('next').onclick = () => { stop(); step(1); };
$('play').onclick = () => {
  if (timer) { stop(); return; }
  if (ids.length < 2 || loading) return;
  timer = setInterval(() => step(1), matchMedia('(prefers-reduced-motion: reduce)').matches ? 5000 : 2000);
  text('play', 'Ⅱ Pausar');
};
$('carousel-photo-time').onchange = () => {
  stop();
  position = Number($('carousel-photo-time').value);
  draw();
};
observationTriggers.forEach(id => $(id).onclick = () => toggleObservations(id));
$('close-observations').onclick = () => closeObservations(true);
for (const id of ['expand-image', 'expand-compare']) {
  $(id).onclick = () => setExpanded($(id).getAttribute('aria-pressed') !== 'true');
}
for (const id of ['from', 'to']) $(id).onchange = () => changeCompareDate(id);
for (const side of ['a', 'b']) $('compare-photo-' + side).onchange = drawComparison;
$('compare-side').onclick = () => setComparisonLayout(false);
$('compare-overlay').onclick = () => setComparisonLayout(true);
$('compare-slider').oninput = updateComparisonSlider;
document.addEventListener('visibilitychange', () => { if (document.hidden) stop(); });

setComparisonLayout(true);
load();
