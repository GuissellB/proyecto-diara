let snapshot;
const unreadable = (i) =>
  i.quality.flags.includes("read_or_decode_error") ||
  i.processing?.status === "invalid_file";
const emptyFile = (i) => unreadable(i) && i.source_file?.size_bytes === 0;
const initialFilter = new URLSearchParams(location.search).get("filter");
if (["selected", "alerts", "blur", "unflagged", "all"].includes(initialFilter))
  document.getElementById("filter").value = initialFilter;
async function load() {
  if (location.protocol === "file:") {
    document.getElementById("review-status").textContent =
      "Abre INICIAR_DIARA.cmd y visita http://127.0.0.1:8765/review para consultar las fotografías.";
    return;
  }
  try {
    const drive =
      new URLSearchParams(location.search).get("source") === "drive";
    const response = await fetch(
      "/api/snapshot?preview=1" + (drive ? "&source=drive" : ""),
    );
    if (!response.ok) throw Error("Error de carga");
    snapshot = await response.json();
    render();
  } catch (e) {
    document.getElementById("review-status").textContent = e.message;
  }
}
function render() {
  const all = Object.values(snapshot.images),
    filter = document.getElementById("filter").value;
  const hasBlur = (i) =>
    [...i.quality.flags, ...(i.quality.informational_flags || [])].includes(
      "probable_blur",
    );
  const needsReview = (i) =>
    snapshot.quality_queues
      ? snapshot.quality_queues.images.includes(i.imagen_id)
      : i.quality.status === "review" &&
        (!i.source_status || i.source_status === "present") &&
        (i.processing
          ? ["quality_review", "invalid_file"].includes(i.processing.status)
          : !i.quality.flags.some((f) =>
              ["not_evaluated", "preparation_required"].includes(f),
            ));
  const images = all.filter(
    (i) =>
      filter === "all" ||
      (filter === "alerts" && needsReview(i)) ||
      (i.selected &&
        (filter === "selected" ||
          (filter === "blur" && hasBlur(i)) ||
          (filter === "unflagged" && !hasBlur(i)))),
  );
  const alerts = all.filter(needsReview),
    recovery = alerts.filter(unreadable).length;
  document.getElementById("review-status").textContent =
    `${all.length} registros · ${alerts.length - recovery} fotos para revisión visual · ${recovery} archivos para recuperar o reenviar · ${images.length} registros mostrados. Los originales se conservan.`;
  const host = document.getElementById("review-grid");
  host.replaceChildren();
  images.forEach((i) => {
    const card = document.createElement("article");
    card.className = "review-item";
    const h = document.createElement("h2");
    h.textContent = i.name;
    const info = document.createElement("p");
    info.textContent =
      (i.reference_datetime || i.reference_date || "Fecha pendiente").replace(
        "T",
        " · ",
      ) + " · Fecha de referencia";
    card.append(h, info);
    if (i.media_url) {
      const img = document.createElement("img");
      img.src = i.media_url;
      img.alt = "Fotografía para revisión: " + i.name;
      img.loading = "lazy";
      card.append(img);
    } else {
      const p = document.createElement("p");
      p.textContent = emptyFile(i)
        ? "Sin fotografía disponible: el archivo tiene 0 bytes. No hay contenido para generar una vista previa aquí ni en Drive."
        : unreadable(i)
          ? "El archivo se recibió, pero no contiene una imagen que el programa pueda abrir. No hay una vista previa disponible."
          : "Contenido pendiente de preparación.";
      card.append(p);
    }
    const label = document.createElement("p");
    label.className = "badge";
    label.textContent =
      i.source_status && i.source_status !== "present"
        ? "Fuente no confirmada en el último inventario"
        : i.processing?.status === "source_error"
          ? "Error técnico de preparación; no es un rechazo de la foto"
          : i.quality.status === "approved"
            ? "Sin bloqueos de calidad; no certifica contenido ni privacidad"
            : i.quality.status === "rejected"
              ? "Excluida del análisis por revisión"
              : emptyFile(i)
                ? "Archivo vacío (0 bytes) · requiere recuperación o reenvío"
                : unreadable(i)
                  ? "Archivo ilegible · requiere recuperación"
                  : i.quality.flags.includes("probable_severe_darkness")
                    ? "Alerta de oscuridad: revisar utilidad"
                    : i.quality.flags.includes("not_evaluated") ||
                        i.quality.flags.includes("preparation_required")
                      ? "Preparación pendiente"
                      : "Revisión de calidad pendiente";
    card.append(label);
    if (unreadable(i)) {
      const action = document.createElement("p");
      action.textContent =
        "Recupera una copia válida de la cámara o de un respaldo y reemplaza este archivo en la carpeta de origen. La siguiente actualización detectará su nueva versión. No se puede resolver aprobándolo como una foto útil.";
      card.append(action);
    }
    const origin = unreadable(i) ? i.source_file?.folder_url : i.source_uri;
    if (origin?.startsWith("https://drive.google.com/")) {
      const original = document.createElement("a");
      original.href = origin;
      original.target = "_blank";
      original.rel = "noopener noreferrer";
      original.textContent = unreadable(i)
        ? "Abrir carpeta de origen en Drive"
        : "Abrir original en Drive";
      card.append(original);
    }
    if (hasBlur(i)) {
      const note = document.createElement("p");
      note.className = "muted";
      note.textContent =
        "Señal automática de nitidez sin calibrar. No confirma que la foto sea borrosa ni la descarta.";
      card.append(note);
    }
    if (i.quality.metrics) {
      const metric = document.createElement("p");
      metric.className = "muted";
      metric.textContent = `Medida de nitidez: ${i.quality.metrics.laplacian_variance}. Un valor menor puede indicar menos detalle; no es un porcentaje ni determina por sí solo si sirve.`;
      card.append(metric);
    }
    if (i.observations) {
      const title = document.createElement("h3");
      title.textContent =
        "Resumen de IA · " +
        (i.analysis_review?.status === "approved"
          ? "aprobado"
          : "pendiente de revisión");
      const paragraph = document.createElement("p");
      paragraph.textContent = i.observations.description;
      card.append(title, paragraph);
    } else if (i.selected) {
      const pending = document.createElement("p");
      pending.textContent = "Sin resultado válido disponible para esta foto.";
      card.append(pending);
    }
    const details = document.createElement("details"),
      summary = document.createElement("summary"),
      pre = document.createElement("pre");
    summary.textContent = "Ver datos técnicos";
    pre.textContent = JSON.stringify(
      {
        imagen_id: i.imagen_id,
        source_status: i.source_status,
        processing: i.processing,
        quality: i.quality,
        duplicate_of: i.duplicate_of,
        selection_reason: i.selection_reason,
        observations: i.observations,
      },
      null,
      2,
    );
    details.append(summary, pre);
    card.append(details);
    host.append(card);
  });
}
document.getElementById("filter").onchange = render;
load();
