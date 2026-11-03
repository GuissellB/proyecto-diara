let snapshot;
const initialFilter=new URLSearchParams(location.search).get('filter');
if(['selected','blur','unflagged','all'].includes(initialFilter))document.getElementById('filter').value=initialFilter;
async function load(){
 if(location.protocol==='file:'){document.getElementById('review-status').textContent='Abre INICIAR.cmd y visita http://127.0.0.1:8765/review para consultar las fotografías.';return;}
 try{const response=await fetch('/api/snapshot?preview=1');if(!response.ok)throw Error('Error de carga');snapshot=await response.json();render();}
 catch(e){document.getElementById('review-status').textContent=e.message;}
}
function render(){
 const all=Object.values(snapshot.images),filter=document.getElementById('filter').value;
 const hasBlur=i=>i.quality.flags.includes('probable_blur');
 const images=all.filter(i=>filter==='all'||(i.selected&&(filter==='selected'||(filter==='blur'&&hasBlur(i))||(filter==='unflagged'&&!hasBlur(i)))));
 const selected=all.filter(i=>i.selected),blurCount=selected.filter(hasBlur).length;
 const approvedCount=selected.filter(i=>i.quality.status==='approved').length;
 document.getElementById('review-status').textContent=`Muestra parcial de ${selected.length} fotos · ${approvedCount} aptas según revisión visual · ${blurCount} señales de nitidez sin calibrar · ${images.length} mostradas. Originales intactos.`;
 const host=document.getElementById('review-grid');host.replaceChildren();
 images.forEach(i=>{
  const card=document.createElement('article');card.className='review-item';
  const h=document.createElement('h2');h.textContent=i.name;
  const info=document.createElement('p');info.textContent=(i.reference_datetime||i.reference_date||'Fecha pendiente').replace('T',' · ')+' · Fecha de referencia';
  card.append(h,info);
  if(i.media_url){const img=document.createElement('img');img.src=i.media_url;img.alt='Fotografía para revisión de Limoncito: '+i.name;img.loading='lazy';card.append(img);}
  else{const p=document.createElement('p');p.textContent='Contenido no recuperado: archivo fuera de la muestra o pendiente de lectura.';card.append(p);}
  const label=document.createElement('p');label.className='badge';label.textContent=i.quality.status==='approved'?'Apta para observación general según revisión visual':i.quality.status==='rejected'?'Excluida del análisis':i.quality.flags.includes('not_evaluated')?'Calidad aún no evaluada':'Revisión visual pendiente';card.append(label);
  if(hasBlur(i)){const note=document.createElement('p');note.className='muted';note.textContent='Señal automática de nitidez sin calibrar. No confirma que la foto sea borrosa ni la descarta.';card.append(note);}
  if(i.quality.metrics){const metric=document.createElement('p');metric.className='muted';metric.textContent=`Medida de nitidez: ${i.quality.metrics.laplacian_variance}. Un valor menor puede indicar menos detalle; no es un porcentaje ni determina por sí solo si sirve.`;card.append(metric);}
  if(i.observations){const title=document.createElement('h3');title.textContent='Resumen de IA · '+(i.analysis_review?.status==='approved'?'aprobado':'pendiente de revisión');const paragraph=document.createElement('p');paragraph.textContent=i.observations.description;card.append(title,paragraph);}else if(i.selected){const pending=document.createElement('p');pending.textContent='Sin resultado válido disponible para esta foto.';card.append(pending);}
  const details=document.createElement('details'),summary=document.createElement('summary'),pre=document.createElement('pre');summary.textContent='Ver datos técnicos';pre.textContent=JSON.stringify({imagen_id:i.imagen_id,quality:i.quality,duplicate_of:i.duplicate_of,selection_reason:i.selection_reason,observations:i.observations},null,2);details.append(summary,pre);card.append(details);host.append(card);
 });
}
document.getElementById('filter').onchange=render;load();
