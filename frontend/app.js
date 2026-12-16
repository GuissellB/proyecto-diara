const $ = (id) => document.getElementById(id);
const pageQuery = new URLSearchParams(location.search);
const preview = pageQuery.get("preview") === "1";
const projectId = pageQuery.get("project");
const query = new URLSearchParams();
if (preview) query.set("preview", "1");
if (projectId) query.set("project", projectId);
const suffix = query.size ? "?" + query.toString() : "";
let comparisonRequest = null, comparisonRevision = 0, activeComparison = null;
let monthsAvailable = [],
  data,
  mode = "day",
  selectedMonth,
  applied,
  ids = [],
  position = 0,
  timer = null,
  request = null,
  revision = 0,
  loading = false;
const dateLabel = (d, withYear = true) =>
  new Intl.DateTimeFormat("es-CR", {
    day: "numeric",
    month: "short",
    year: withYear ? "numeric" : undefined,
    timeZone: "UTC",
  }).format(new Date(d + "T12:00:00Z"));
function timeLabel(value) {
  const match = (value || "").match(/T(\d{2}):(\d{2})/);
  if (!match) return "Hora no disponible";
  const hour = Number(match[1]);
  return `${hour % 12 || 12}:${match[2]} ${hour < 12 ? "a. m." : "p. m."}`;
}
function imageDateLabel(image, withYear = true) {
  const date =
    image.reference_date || (image.reference_datetime || "").slice(0, 10);
  return date ? dateLabel(date, withYear) : "Fecha no disponible";
}
function imageStamp(image) {
  return imageDateLabel(image) + " · " + timeLabel(image.reference_datetime);
}
function fullDateLabel(d) {
  return new Intl.DateTimeFormat("es-CR", {
    day: "numeric",
    month: "long",
    year: "numeric",
    timeZone: "UTC",
  }).format(new Date(d + "T12:00:00Z"));
}
const monthLabel = (d, format = "long") =>
  new Intl.DateTimeFormat("es-CR", {
    month: format,
    year: "numeric",
    timeZone: "UTC",
  }).format(new Date(d + "-02T12:00:00Z"));
const text = (id, value) => {
  $(id).textContent = value ?? "";
};
function paragraph(host, value, className = "") {
  const p = document.createElement("p");
  p.textContent = value;
  p.className = className;
  host.append(p);
  return p;
}
function stop() {
  clearInterval(timer);
  timer = null;
  text("play", "▷ Reproducir");
}
function busy(value) {
  loading = value;
  $("content").setAttribute("aria-busy", String(value));
  draw();
}
function cancelRequest() {
  revision++;
  request?.abort();
  request = null;
  busy(false);
}
function updateModes() {
  document
    .querySelectorAll("[data-mode]")
    .forEach((b) =>
      b.setAttribute("aria-pressed", String(b.dataset.mode === mode)),
    );
  ["day", "month", "range"].forEach(
    (m) => ($(m + "-filter").hidden = m !== mode),
  );
}
// La galería contiene solo fotos que aprobaron calidad; no implica análisis de obra.
function readyPhotos(group, key) {
  const gallery = data?.gallery;
  const candidates = gallery
    ? gallery[group]?.[key] || []
    : (group === "days"
        ? data?.days?.[key]?.imagenes_visualizador
        : data?.months?.[key]?.imagenes_visualizador) || [];
  const available = candidates.filter((id) => data?.images?.[id]?.media_url);
  if (group !== "months") return available;
  const anchors = new Set(data?.months?.[key]?.summary_image_ids || []);
  const groups = new Map();
  for (const id of available) {
    const image = data.images[id];
    const groupKey = image.reference_date + "|" + (image.camera_id || "unknown");
    if (!groups.has(groupKey)) groups.set(groupKey, []);
    groups.get(groupKey).push(id);
  }
  const representatives = [];
  for (const groupIds of groups.values()) {
    const anchor = groupIds.find((id) => anchors.has(id));
    const selected = groupIds.filter((id) => data.images[id].selected);
    const options = selected.length ? selected : groupIds;
    const distance = (id) => {
      const time = (data.images[id].reference_datetime || "").slice(11,16);
      return /^\d{2}:\d{2}$/.test(time) ? Math.abs(Number(time.slice(0,2))*60 + Number(time.slice(3))-13*60) : Infinity;
    };
    representatives.push(anchor || options.slice().sort((a,b) => distance(a)-distance(b) || a.localeCompare(b))[0]);
  }
  return representatives.sort((a,b) => compareTimestamp(a)-compareTimestamp(b));
}
function analyzedPhotos(photos) {
  return photos.filter((id) => Boolean(data?.images?.[id]?.observations));
}
function latestPhotoDay() {
  return availableDays().at(-1) || null;
}
function monthDays(month) {
  return availableDays().filter((d) => d.startsWith(month + "-"));
}
function updateTimeline() {
  const index = monthsAvailable.indexOf(selectedMonth);
  $("month-prev").disabled = index <= 0;
  $("month-next").disabled = index < 0 || index >= monthsAvailable.length - 1;
  const days = monthDays(selectedMonth),
    analyzed = days.filter((d) => data?.days?.[d]?.period_analysis).length;
  text(
    "month-count",
    `${days.length} ${days.length === 1 ? "día" : "días"} con fotos disponibles · ${analyzed} ${analyzed === 1 ? "resumen diario" : "resúmenes diarios"}`,
  );
}
function changeMonth(value) {
  if (!monthsAvailable.includes(value)) return;
  cancelRequest();
  stop();
  selectedMonth = value;
  applyMonth();
}
function setMode(value) {
  if (!data) return;
  cancelSavedComparison();
  stop();
  cancelRequest();
  mode = value;
  updateModes();
  $("comparison").hidden = mode !== "range";
  $("content").hidden = mode === "range";
  text("range-error", "");
  if (mode === "day") applyDay();
  else if (mode === "month") applyMonth();
  else {
    initCompareDates();
    text(
      "filter-help",
      "Elige dos fechas con fotos listas. La comparación visual no requiere un análisis de IA.",
    );
  }
}
function summaryForDisplay(value) {
  return value
    .replace("; no es un total de personas únicas del día.", ".")
    .replace(" La presencia no confirma su operación.", "")
    .replace(
      " La presencia de personal o equipos no equivale a avance físico.",
      "",
    );
}
function renderSummary(value) {
  const host = $("description");
  host.replaceChildren();
  summaryForDisplay(value)
    .split(
      /(Personas visibles por captura:|Equipos identificados por el modelo:|Hay indicios compatibles con)/g,
    )
    .forEach((part) => {
      if (
        /^(Personas visibles por captura:|Equipos identificados por el modelo:|Hay indicios compatibles con)$/.test(
          part,
        )
      ) {
        const label = document.createElement("strong");
        label.textContent = part;
        host.append(label);
      } else host.append(document.createTextNode(part));
    });
}
const dailyQuestion = "¿Qué se observó este día?";
function render(result) {
  stop();
  ["image-dialog", "details-dialog", "expanded-dialog"].forEach((id) => {
    if ($(id).open) $(id).close();
  });
  applied = result;
  ids = result.ids.filter((id) => data.images[id]);
  position = 0;
  text(
    "findings-title",
    mode === "day" ? dailyQuestion : "¿Qué ocurrió en la obra?",
  );
  text("summary-kind", result.kind);
  text("period", result.title);
  if (result.progress) text("description", result.summary);
  else renderSummary(result.summary);
  text("period-state", result.state);
  $("coverage").replaceChildren();
  (result.compactCoverage || result.coverage).forEach((value) => {
    const badge = document.createElement("span");
    badge.className = "pill";
    badge.textContent = value;
    $("coverage").append(badge);
  });
  $("coverage-full").replaceChildren();
  result.coverage.forEach((value) =>
    paragraph($("coverage-full"), value, "note"),
  );
  $("coverage-details").open = false;
  text("filter-help", "");
  busy(false);
  $("content").classList.remove("reveal");
  void $("content").offsetWidth;
  $("content").classList.add("reveal");
}
function applyDay() {
  updateDayArrows();
  const value = $("day").value;
  if (!value) {
    render({
      mode: "day",
      kind: "Resumen diario",
      title: "Sin fotografías listas disponibles",
      summary:
        "No hay fotografías listas en el período disponible. Consulta las alertas y el reporte de limpieza.",
      ids: [],
      coverage: ["0 fotografías listas", "0 fotos analizadas"],
      state: "Las fotografías con alertas permanecen fuera del visor.",
    });
    return;
  }
  const day = data.days[value],
    photos = readyPhotos("days", value),
    analyzed = analyzedPhotos(photos).length;
  const summary =
    analyzed && day?.summary
      ? day.summary
      : photos.length
        ? `Explora las ${photos.length} fotografías disponibles para conocer lo registrado este día.`
        : "No hay fotografías disponibles para esta fecha.";
  render({
    mode: "day",
    kind: "Resumen diario",
    title: fullDateLabel(value),
    progress: day?.progress,
    summary,
    ids: photos,
    compactCoverage: [
      `${photos.length} fotos listas`,
      `${analyzed} fotos analizadas`,
    ],
    coverage: [
      `${photos.length} fotos listas para mostrar`,
      `${analyzed} fotos con observaciones de obra disponibles de ${photos.length} listas`,
      `${day?.counts?.inventoried ?? photos.length} archivos registrados este día`,
    ],
    state: analyzed
      ? preview
        ? "Las observaciones visibles están pendientes de revisión."
        : "Las observaciones disponibles corresponden a las fotos analizadas; las demás siguen pendientes."
      : "Fotos preparadas disponibles. El análisis de la obra queda pendiente.",
  });
}
function applyMonth() {
  updateTimeline();
  const month = data.months[selectedMonth],
    photos = readyPhotos("months", selectedMonth),
    days = monthDays(selectedMonth);
  const analyzed = month?.period_analysis ? month.summary_image_ids.length : analyzedPhotos(photos).length;
  const context = month?.progress?.daily_summaries;
  render({
    mode: "month",
    kind: "Resumen mensual",
    progress: month?.progress,
    title: selectedMonth
      ? monthLabel(selectedMonth)
      : "Sin fotografías listas disponibles",
    summary:
      analyzed && month?.summary
        ? month.summary
        : photos.length
          ? `Explora las fotografías de ${days.length} días para conocer lo registrado este mes.`
          : "No hay fotografías disponibles para este mes.",
    ids: photos,
    compactCoverage: month?.period_analysis
      ? [analyzed === 1 ? "1 foto usada en el resumen" : `${analyzed} fotos usadas en el resumen`]
      : analyzed ? [analyzed === 1 ? "1 foto con observaciones" : `${analyzed} fotos con observaciones`] : [],
    coverage: [
      `${days.length} días con fotografías listas`,
      `${photos.length} fotografías representativas, una por día y cámara`,
      ...(context != null ? [context === 1 ? "1 resumen diario usado como contexto" : `${context} resúmenes diarios usados como contexto`] : []),
      month?.period_analysis ? `Resumen original de Gemini · cámara ${month.analysis_camera} · ${month.summary_image_ids.length} fotografías de distintas fechas` : `${analyzed} fotos con observaciones de obra disponibles de ${photos.length} listas`,
    ],
    state:
      "Se muestran las fotos que aprobaron calidad. La cobertura disponible no certifica que estén todas las capturas esperadas.",
  });
}

// Obtener el momento cronológico de una fotografía.
function compareTimestamp(id) {
  return Date.parse(data.images[id]?.reference_datetime || "");
}

// Verificar si existen dos fotografías cronológicamente distintas.
function canCompareSameDay(date) {
  const times = readyPhotos("days", date)
    .map(compareTimestamp)
    .filter(Number.isFinite);

  return new Set(times).size >= 2;
}

// Inicializar los selectores de fecha del comparador de fotografías.
function initCompareDates() {

  const days = availableDays();

  // Permitir comparaciones entre fechas o dentro del mismo día.
  const canCompare =
    days.length >= 2 || days.some(canCompareSameDay);

  for (const id of ["from", "to"]) {
    $(id).disabled = !canCompare;
  }

  if (!canCompare) {
    text("range-error", "Se necesitan dos momentos distintos con fotos listas.");
    for (const side of ["a", "b"]) {
      const img = $("compare-img-" + side);
      img.removeAttribute("src");
      img.hidden = true;
      $("compare-photo-" + side).replaceChildren();
      const button = $("compare-observations-" + side);
      if (button) button.disabled = true;
    }
    cancelSavedComparison();
    text("compare-summary", "No hay dos momentos distintos con fotografías listas disponibles.");
    text("compare-period", "Selecciona dos momentos");
    text("compare-origin", "");
    return;
  }


  // Conservar las fechas válidas, incluso si son iguales.
  if (
    !days.includes($("from").value) ||
    !days.includes($("to").value) ||
    $("from").value > $("to").value ||
    (
      $("from").value === $("to").value &&
      !canCompareSameDay($("from").value)
    )
  ) {
    $("from").value = days[0];
    $("to").value = days.at(-1);
  }

  // Actualizar el texto sin eliminar los iconos de calendario.
  text("from-label", fullDateLabel($("from").value));
  text("to-label", fullDateLabel($("to").value));

  applyRange();
}

function applyRange(pair = null) {
  const first = $("from").value,
    last = $("to").value;

  if (
    !first ||
    !last ||
    first > last ||
    (first === last && !canCompareSameDay(first))
  ) {
    text("range-error", "Selecciona dos momentos cronológicamente distintos.");
    return;
  }

  text("range-error", "");
  for (const [side, date] of [
    ["a", first],
    ["b", last],
  ]) {
    const select = $("compare-photo-" + side);
    select.replaceChildren();
    const photos = readyPhotos("days", date);
    photos.forEach((id) => {
      const option = document.createElement("option");
      option.value = id;
      option.textContent = timeLabel(data.images[id].reference_datetime);
      select.append(option);
    });
    if (pair) select.value = side === "a" ? pair.before : pair.after;
    else if (side === "b" && photos.length) select.value = photos.at(-1);
  }
  drawComparison();
}

// Impedir la selección de horas cronológicamente incompatibles.
function validateCompareHours() {
  const initial = $("compare-photo-a");
  const posterior = $("compare-photo-b");

  for (const select of [initial, posterior]) {
    for (const option of select.options) {
      option.disabled = false;
    }
  }

  if ($("from").value !== $("to").value) return;

  const ordered = [...initial.options]
    .filter((option) =>
      Number.isFinite(compareTimestamp(option.value)),
    )
    .sort(
      (a, b) =>
        compareTimestamp(a.value) - compareTimestamp(b.value),
    );

  if (ordered.length < 2) return;

  // Establecer una combinación válida al seleccionar el mismo día.
  if (
    !(compareTimestamp(initial.value) <
      compareTimestamp(posterior.value))
  ) {
    initial.value = ordered[0].value;
    posterior.value = ordered.at(-1).value;
  }

  // Deshabilitar horas incompatibles con el momento contrario.
  for (const option of initial.options) {
    option.disabled = !(
      compareTimestamp(option.value) <
      compareTimestamp(posterior.value)
    );
  }

  for (const option of posterior.options) {
    option.disabled = !(
      compareTimestamp(option.value) >
      compareTimestamp(initial.value)
    );
  }
}

function drawComparison() {
  validateCompareHours();

  for (const side of ["a", "b"]) {
    const image = data.images[$("compare-photo-" + side).value],
      img = $("compare-img-" + side),
      button = $("compare-observations-" + side);
    if (button) button.disabled = !image;
    img.hidden = !image;
    if (!image) {
      img.removeAttribute("src");
      continue;
    }
    img.src = image.media_url;
    img.alt = "Fotografía de la obra: " + image.name;

  }
  const before = data.images[$("compare-photo-a").value];
  const after = data.images[$("compare-photo-b").value];
  text("compare-period", before && after
    ? imageStamp(before) + " → " + imageStamp(after)
    : "Selecciona dos momentos");
  updateComparisonSlider();
  loadSavedComparison();
}
function cancelSavedComparison() {
  comparisonRevision++;
  comparisonRequest?.abort();
  comparisonRequest = null;
  activeComparison = null;
  analysisBox.hidden = true;
  resetComparisonDetails();
}
async function loadSavedComparison() {
  cancelSavedComparison();
  if (mode !== "range") return;
  const before = $("compare-photo-a").value, after = $("compare-photo-b").value;
  const note = $("compare-summary");
  text("compare-origin", "");
  if (!before || !after || !(compareTimestamp(before) < compareTimestamp(after))) {
    if (note) note.textContent = "Selecciona dos momentos distintos para consultar su comparación.";
    return;
  }
  const revision = comparisonRevision;
  const controller = new AbortController();
  comparisonRequest = controller;
  if (note) note.textContent = "Consultando la comparación guardada…";
  const params = new URLSearchParams({before, after});
  if (projectId) params.set("project", projectId);
  if (preview) params.set("preview", "1");
  try {
    const response = await fetch("/api/comparison?" + params, {signal: controller.signal});
    if (!response.ok) throw Error("No se pudo consultar la comparación guardada.");
    const value = await response.json();
    if (revision !== comparisonRevision || mode !== "range" || before !== $("compare-photo-a").value || after !== $("compare-photo-b").value) return;
    presentPair(value);
  } catch (error) {
    if (error.name === "AbortError" || revision !== comparisonRevision) return;
    if (note) note.textContent = "No se pudo leer la comparación guardada. Puedes seguir viendo las fotografías; no se ha consultado a la IA.";
  } finally {
    if (comparisonRequest === controller) comparisonRequest = null;
  }
}
// Cambiar de fecha solo consulta el registro. El envío requiere la acción del usuario.
let runningPair = null;
function presentPair(value) {
  const available = value.status === "available";
  analysisBox.hidden = available || !value.can_analyze;
  if (available) {
    activeComparison = value;
    text("compare-summary", value.summary);
    const generated = value.provenance.new_requests > 0;
    text("compare-origin", value.provenance.response_origin +
      (generated ? " Se realizó una solicitud para esta comparación." : " Sin nuevas consultas a Gemini."));
    showComparisonDetails(value);
    return;
  }
  if (!value.can_analyze) {
    text("compare-summary", value.summary);
    return;
  }
  const same = runningPair?.before === value.before_id && runningPair?.after === value.after_id;
  text("compare-summary", same
    ? "Analizando los cambios en la obra… Puedes seguir explorando las fotografías."
    : "Aún no hay una comparación guardada para estas dos fotografías.");
  analyzeButton.disabled = Boolean(runningPair);
  analyzeButton.textContent = same ? "Analizando…" : "Analizar cambios con IA";
  analysisHint.textContent = runningPair
    ? "Hay un análisis en curso. El resultado se guardará automáticamente."
    : "Se enviarán solo estas dos fotos a Gemini en una solicitud.";
}

async function analyzeSelection() {
  if (mode !== "range" || runningPair || analysisBox.hidden || activeComparison) return;
  const before = $("compare-photo-a").value, after = $("compare-photo-b").value;
  const pair = { before, after, project: data.project.proyecto_id, preview };
  runningPair = pair;
  presentPair({ status: "pending", can_analyze: true, before_id: before, after_id: after });
  let result, failure;
  try {
    const response = await fetch("/api/comparison", {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(pair),
    });
    const value = await response.json();
    if (!response.ok) throw new Error(value.error);
    if (value.status !== "available" || value.before_id !== before || value.after_id !== after ||
        value.project_id !== pair.project) throw new Error("La respuesta no corresponde a esta selección.");
    result = value;
    if (data.project.proyecto_id === pair.project) {
      data.saved_pairs ??= [];
      if (!data.saved_pairs.some(p => p.before === before && p.after === after)) {
        data.saved_pairs.push({before, after});
        fillSavedPicker();
      }
    }
  } catch (error) {
    failure = error instanceof TypeError || error instanceof SyntaxError
      ? "Se perdió la conexión con el servidor local. Comprueba si se guardó el resultado antes de reintentar."
      : error.message;
  } finally {
    runningPair = null;
  }
  if (mode !== "range" || data.project.proyecto_id !== pair.project) return;
  if (before !== $("compare-photo-a").value || after !== $("compare-photo-b").value) {
    if (!activeComparison && !analysisBox.hidden) loadSavedComparison();
    return;
  }
  cancelSavedComparison();
  if (result) {
    presentPair(result);
  } else {
    presentPair({ status: "pending", can_analyze: true, before_id: before, after_id: after });
    text("compare-summary", failure || "No se pudo completar la comparación.");
    analyzeButton.textContent = "Reintentar análisis con IA";
  }
}


function updateComparisonSlider() {
  const v = $("compare-slider").value;
  $("compare-img-a").style.clipPath = `inset(0 ${100 - v}% 0 0)`;
  $("compare-divider").style.left = v + "%";
}
function compareObservations(selectedSide) {
  const host = $("image-body");
  host.replaceChildren();
  for (const side of selectedSide ? [selectedSide] : ["a", "b"]) {
    const image = data.images[$("compare-photo-" + side).value];
    if (!image) continue;
    const o = image.observations;
    const heading = document.createElement("h3");
    heading.textContent =
      (side === "a" ? "Momento inicial · " : "Momento posterior · ") +
      imageStamp(image);
    host.append(heading);
    const img = document.createElement("img");
    img.src = image.media_url;
    img.alt = image.name;
    img.className = "dialog-photo";
    host.append(img);
    if (activeComparison?.status === "available") {
      const comparison = activeComparison.comparison;
      const photo = comparison.photo_observations?.find(row => row.photo_id === (side === "a" ? "C01" : "C02"));
      if (photo) sequencePhotoObservations(host, { observations: photo });
      section(host, side === "a" ? "Qué se veía antes" : "Qué se ve después",
        comparison.changes.map(change => side === "a" ? change.before_evidence : change.after_evidence));
      section(host, "Qué permanece igual", comparison.unchanged_visible_elements);
      section(host, "Otras diferencias", comparison.non_construction_differences);
      section(host, "Limitaciones de la comparación", comparison.limitations);
      continue;
    }
    if (image.analysis_provenance?.kind === "period_sequence") {
      sequencePhotoObservations(host, image);
      continue;
    }
    if (!o) {
      paragraph(
        host,
        "Fotografía preparada. El análisis de la obra está pendiente. La limpieza no determina avances.",
      );
      continue;
    }
    paragraph(host, o.description);
    section(host, "Personas y maquinaria", [
      `Personas visibles: ${o.people_visible ?? "no determinable"}`,
      ...o.machinery.map(
        (m) =>
          `${m.type} · cantidad visible: ${m.count_visible ?? "no determinable"} · operación: ${m.operating}`,
      ),
    ]);
    section(
      host,
      "Actividades",
      o.activities.map((a) => `${a.label} · ${a.certainty}`),
    );
    for (const [key, title] of [
      ["construction_elements", "Elementos constructivos"],
      ["visible_materials", "Materiales"],
      ["apparent_processes", "Procesos aparentes"],
    ])
      section(
        host,
        title,
        (o[key] || []).map(
          (a) =>
            `${a.label} · ${a.certainty}. Evidencia: ${(Array.isArray(a.evidence) ? a.evidence : [a.evidence]).join("; ")}`,
        ),
      );
    paragraph(
      host,
      `Protección visible: casco ${o.ppe.helmet}; chaleco ${o.ppe.vest}. Condiciones: ${o.visible_weather}. Revisión humana pendiente.`,
      "note",
    );
  }
  if (activeComparison?.status === "available") {
    const provenance = activeComparison.provenance, usage = provenance.usage_metadata;
    section(host, "Lectura de los dos momentos", [activeComparison.summary]);
    section(host, "Origen y revisión", [provenance.response_origin,
      `Modelo: ${provenance.model}. Instrucciones originales: ${provenance.prompt_version}.`,
      `Tokens de aquella respuesta: entrada ${usage.promptTokenCount ?? "no informada"}; salida ${usage.candidatesTokenCount ?? "no informada"}. Volver a abrir la comparación guardada no consume tokens.`,
      "Respuesta original conservada; revisión humana pendiente."]);
  }
  openDialog("image-dialog", $("compare-observations-" + selectedSide));
}

function draw() {
  const host = $("photo-frame");
  host.replaceChildren();
  const image = data?.images[ids[position]];
  text("counter", `${image ? position + 1 : 0} / ${ids.length}`);
  $("prev").disabled =
    $("next").disabled =
    $("play").disabled =
      loading || ids.length < 2;
  $("observations").disabled = $("expand-image").disabled = loading || !image;
  if (!image) {
    paragraph(
      host,
      loading
        ? "Cargando fotografías…"
        : "Sin fotografías listas disponibles para este período. Puedes elegir otra fecha o consultar las alertas.",
      "empty",
    );
    text("caption", "");
    return;
  }
  const img = document.createElement("img");
  img.src = image.media_url;
  img.alt = "Fotografía de la obra: " + image.name;
  img.onload = () => {
    if (!img.isConnected || !img.naturalHeight) return;
    // El comparador comparte el ancho de la galería del proyecto.
    host.closest(".workspace").style.setProperty("--photo-ratio", img.naturalWidth / img.naturalHeight);
  };
  img.onerror = () => {
    if (ids[position] !== image.imagen_id) return;
    stop();
    host.replaceChildren();
    paragraph(
      host,
      "La copia de esta fotografía no está disponible. Puedes consultar otra imagen.",
      "empty",
    );
    $("observations").disabled = $("expand-image").disabled = true;
  };
  host.append(img);
  text(
    "caption",
    `${(image.reference_datetime || image.reference_date || "Fecha desconocida").replace("T", " · ")} · ${image.camera_id || "Cámara no identificada"} · Referencia: ${image.reference_source === "filename" ? "nombre del archivo" : image.reference_source || "sin fuente"}. Zona horaria de captura no confirmada.`,
  );
}
function step(value) {
  if (!ids.length || loading) return;
  position = (position + value + ids.length) % ids.length;
  draw();
}
function section(host, title, values) {
  if (!values?.length) return;
  const block = document.createElement("section");
  block.className = "detail";
  const h = document.createElement("h3");
  h.textContent = title;
  block.append(h);
  const ul = document.createElement("ul");
  values.forEach((value) => {
    const li = document.createElement("li");
    li.textContent = value;
    ul.append(li);
  });
  block.append(ul);
  host.append(block);
}
function openDialog(id, button) {
  stop();
  const dialog = $(id);
  dialog.returnFocus = button;
  dialog.showModal();
  dialog.querySelector("[data-close]").focus();
}
function sequencePhotoObservations(host, image) {
  const o = image.observations;
  paragraph(host, o.description);
  section(host, "Personas visibles", [
    `Personas distinguibles en esta toma: ${o.people_visible ?? "no determinable"}`,
    ...(o.people_count_evidence || []),
  ]);
  const operation = {observed:"acción visible",possible:"indicios de operación",not_determinable:"no determinable"};
  for (const machine of o.machinery || []) {
    section(host, machine.type, [
      `Cantidad visible: ${machine.count_visible ?? "no determinable"} · operación: ${operation[machine.operating] || machine.operating}`,
      ...(machine.evidence || []),
    ]);
  }
  section(host, "Elementos constructivos", o.construction_elements || []);
  section(host, "Otras observaciones de personas y equipos", o.people_and_equipment || []);
  section(host, "Limitaciones", o.limitations || []);
}
function imageObservations() {
  const image = data.images[ids[position]];
  if (!image) return;
  const host = $("image-body");
  host.replaceChildren();
  paragraph(host, image.name);
  paragraph(
    host,
    "Fecha y hora de referencia obtenidas del nombre del archivo. Zona horaria de captura no confirmada.",
    "note",
  );
  paragraph(host, imageStamp(image), "note");
  const img = document.createElement("img");
  img.src = image.media_url;
  img.alt = "Fotografía cuyas observaciones se consultan";
  img.className = "dialog-photo";
  host.append(img);
  const o = image.observations;
  if (!o)
    paragraph(host, "Análisis pendiente o no disponible para esta imagen.");
  else if (image.analysis_provenance?.kind === "period_sequence") {
    sequencePhotoObservations(host, image);
  } else {
    paragraph(host, o.description);
    const certainty = {
      observed: "visible según el modelo",
      possible: "posible",
      not_determinable: "no determinable",
    };
    section(host, "Personas y maquinaria", [
      `Personas visibles en esta toma: ${o.people_visible ?? "no determinable"}`,
      ...o.machinery.map(
        (m) =>
          `${m.type} · cantidad visible: ${m.count_visible ?? "no determinable"} · operación: ${certainty[m.operating] || m.operating}.`,
      ),
    ]);
    section(
      host,
      "Actividades o indicios",
      o.activities.map(
        (a) => `${a.label} · ${certainty[a.certainty] || a.certainty}`,
      ),
    );
    for (const [key, title] of [
      ["construction_elements", "Elementos constructivos"],
      ["visible_materials", "Materiales"],
      ["apparent_processes", "Procesos aparentes"],
    ])
      section(
        host,
        title,
        (o[key] || []).map(
          (a) =>
            `${a.label} · ${certainty[a.certainty] || a.certainty}. Evidencia: ${(Array.isArray(a.evidence) ? a.evidence : [a.evidence]).join("; ")}`,
        ),
      );
    section(host, "Protección y condiciones visibles", [
      `Casco: ${certainty[o.ppe.helmet] || o.ppe.helmet}. Chaleco: ${certainty[o.ppe.vest] || o.ppe.vest}.`,
      `Condiciones visibles: ${certainty[o.visible_weather] || o.visible_weather || "no determinables"}. Etapa orientativa: ${certainty[o.apparent_stage] || o.apparent_stage || "no determinable"}.`,
    ]);
    section(host, "Limitaciones", [
      ...new Set([
        ...(o.limitations || []),
        ...(o.ppe.limitations || []),
        ...(o.uncertain_observations || []),
        ...[
          "construction_elements",
          "visible_materials",
          "apparent_processes",
        ].flatMap((k) => (o[k] || []).flatMap((a) => a.limitations || [])),
      ]),
    ]);
  }
  const p = image.analysis_provenance;
  if (p?.kind === "period_sequence") {
    const usage = p.usage_metadata || {};
    section(host, "Consumo del análisis guardado", [
      `Secuencia de ${p.photos_count} fotos: entrada ${usage.promptTokenCount ?? "no informada"}; salida ${usage.candidatesTokenCount ?? "no informada"} tokens en la respuesta mostrada.`,
      `${p.requests} solicitudes registradas; ${p.reported_tokens_all_attempts} tokens informados entre todos los intentos; ${p.requests_without_usage} solicitudes sin datos de consumo.`,
      "Abrir las observaciones reutiliza el resultado guardado.",
    ]);
  }
  section(host, "Procedencia y alcance", [
    `Estado: ${image.analysis_review?.status === "approved" ? "revisado" : "pendiente de revisión"}. Estas observaciones corresponden únicamente a esta fotografía.`,
    p
      ? `Modelo: ${p.model.version || p.model.name}. Análisis generado: ${p.generated_at}.`
      : "Procedencia del análisis no disponible.",
    `Cámara: ${image.camera_id || "no identificada"}. Fecha de referencia: ${image.reference_source === "filename" ? "nombre del archivo" : image.reference_source || "no disponible"}.`,
  ]);
  openDialog("image-dialog", $("observations"));
}
async function load() {
  if (location.protocol === "file:") {
    text(
      "status",
      "Esta vista necesita el servidor local del prototipo para consultar los registros.",
    );
    return;
  }
  cancelRequest();
  busy(true);
  text("status", "Cargando registros…");
  try {
    const response = await fetch("/api/snapshot" + suffix);
    if (!response.ok) throw Error("No se pudieron cargar los registros.");
    data = await response.json();
    fillSavedPicker();
    text("name", data.project.nombre);
    text("status", "");
    if (projectId) {
      document.querySelectorAll('a[href="./review.html"]').forEach(link => {
        link.href = "./review.html?project=" + encodeURIComponent(projectId);
      });
    }
    text(
      "updated",
      "Actualización local de registros: " + data.project.generado_en,
    );
    document
      .querySelectorAll("[data-mode]")
      .forEach((b) => (b.disabled = false));
    $("day").disabled = false;
    const latest = latestPhotoDay();
    $("latest").disabled = !latest;
    $("day").value = latest || "";
    monthsAvailable = [...new Set(availableDays().map((d) => d.slice(0, 7)))];
    selectedMonth = latest?.slice(0, 7) || monthsAvailable.at(-1);

    // Habilitar el selector mensual cuando existan meses disponibles.
    $("month-select").disabled = !monthsAvailable.length;

    if (latest) {
      $("from").value = availableDays()[0];
      $("to").value = latest;
    }
    mode = "day";
    updateModes();
    updateTimeline();
    applyDay();
  } catch (error) {
    busy(false);
    text("status", "No se pudieron cargar los registros. " + error.message);
    const retry = document.createElement("button");
    retry.textContent = "Reintentar";
    retry.onclick = load;
    $("status").append(retry);
  }
}
document
  .querySelectorAll("[data-mode]")
  .forEach((b) => (b.onclick = () => setMode(b.dataset.mode)));
$("day").onchange = () => {
  cancelRequest();
  applyDay();
};
$("latest").onclick = () => {
  const latest = latestPhotoDay();
  if (!latest) return;
  $("day").value = latest;
  setMode("day");
};
$("prev").onclick = () => {
  stop();
  step(-1);
};
$("next").onclick = () => {
  stop();
  step(1);
};
$("play").onclick = () => {
  if (timer) {
    stop();
    return;
  }
  if (ids.length < 2 || loading) return;
  timer = setInterval(
    () => step(1),
    window.matchMedia("(prefers-reduced-motion: reduce)").matches ? 5000 : 2000,
  );
  text("play", "Ⅱ Pausar");
};
$("observations").onclick = imageObservations;
$("details").onclick = () => openDialog("details-dialog", $("details"));
document
  .querySelectorAll("[data-close]")
  .forEach((b) => (b.onclick = () => $(b.dataset.close).close()));
document.querySelectorAll("dialog").forEach((d) => {
  d.addEventListener("close", () => d.returnFocus?.focus());
  d.addEventListener("click", (e) => {
    if (e.target === d) {
      const r = d.getBoundingClientRect();
      if (
        e.clientX < r.left ||
        e.clientX > r.right ||
        e.clientY < r.top ||
        e.clientY > r.bottom
      )
        d.close();
    }
  });
});
document.addEventListener("visibilitychange", () => {
  if (document.hidden) stop();
});
load();

$("month-prev").onclick = () =>
  changeMonth(monthsAvailable[monthsAvailable.indexOf(selectedMonth) - 1]);
$("month-next").onclick = () =>
  changeMonth(monthsAvailable[monthsAvailable.indexOf(selectedMonth) + 1]);

$("expand-image").onclick = () => {
  const image = data?.images[ids[position]];
  if (!image) return;
  const host = $("expanded-body");
  host.replaceChildren();
  text("expanded-title", "Fotografía ampliada");
  const img = document.createElement("img");
  img.src = image.media_url;
  img.alt = "Fotografía completa: " + image.name;
  img.className = "expanded-photo";
  host.append(img);
  paragraph(host, $("caption").textContent, "note");
  openDialog("expanded-dialog", $("expand-image"));
};



// Navegación entre días con fotos listas, sin consultar servicios externos.
function availableDays() {
  return Object.keys(data?.gallery ? data.gallery.days : data?.days || {})
    .filter((d) => readyPhotos("days", d).length > 0)
    .sort();
}
function updateDayArrows() {
  const days = availableDays(),
    value = $("day").value;
  $("day-prev").disabled = !days.some((d) => d < value);
  $("day-next").disabled = !days.some((d) => d > value);
}
function moveDay(direction) {
  const days = availableDays(),
    value = $("day").value;
  const target =
    direction < 0
      ? days.filter((d) => d < value).at(-1)
      : days.find((d) => d > value);
  if (!target) return;
  cancelRequest();
  stop();
  $("day").value = target;
  applyDay();
}
$("day-prev").onclick = () => moveDay(-1);
$("day-next").onclick = () => moveDay(1);

$("compare-photo-a").onchange = drawComparison;
$("compare-photo-b").onchange = drawComparison;
$("compare-slider").oninput = updateComparisonSlider;

function setComparisonLayout(overlay) {
  document
    .querySelector(".compare-view")
    .classList.toggle("side-by-side", !overlay);
  $("compare-side").setAttribute("aria-pressed", String(!overlay));
  $("compare-overlay").setAttribute("aria-pressed", String(overlay));
  $("compare-slider").hidden = !overlay;
  document.querySelector(".compare-slider-label").hidden = !overlay;
  comparisonShell.classList.toggle("overlay-layout", overlay);
  expandCompare.hidden = !overlay;
}
$("compare-side").onclick = () => setComparisonLayout(false);
$("compare-overlay").onclick = () => setComparisonLayout(true);

// Actualizar la comparación sin modificar automáticamente
// la fecha seleccionada en el otro calendario.
for (const id of ["from", "to"]) {
  $(id).onchange = () => {
    applyRange();
  };
}

$("comparison").prepend($("range-error"));

const comparisonShell = document.createElement("div");
comparisonShell.className = "comparison-unified summary-layout";
// Al ampliar, solo el visor pasa al diálogo. Los filtros quedan en la tarjeta.
const comparisonPanel = document.createElement("div");
comparisonPanel.className = "consultation-viewer";
const viewerColumn = document.createElement("div");
viewerColumn.className = "comparison-viewer-column";
comparisonPanel.append(viewerColumn);
const comparisonView = document.querySelector(".compare-view");
comparisonView.before(comparisonShell);
viewerColumn.append(
  comparisonView,
  document.querySelector(".compare-slider-label"),
  $("compare-slider"),
);
const comparisonReading = document.createElement("article");
comparisonReading.className = "reading comparison-reading summary-reading";
comparisonReading.setAttribute("aria-live", "polite");
// Las tres consultas comparten tarjeta y estilos; solo cambia su contenido.
const comparisonCard = document.createElement("section");
comparisonCard.className = "summary-card";
paragraph(comparisonCard, "RESUMEN COMPARATIVO", "summary-kicker");
const comparisonPeriod = document.createElement("h2");
comparisonPeriod.id = "compare-period";
comparisonPeriod.className = "summary-period";
const comparisonPeriodRow = document.createElement("div");
comparisonPeriodRow.className = "summary-period-row";
comparisonPeriodRow.append(comparisonPeriod);
const comparisonHeading = document.createElement("h3");
comparisonHeading.className = "findings-title summary-title";
comparisonHeading.textContent = "¿Qué cambió entre estas fechas?";
const comparisonSummary = document.createElement("p");
comparisonSummary.id = "compare-summary";
comparisonSummary.className = "description summary-text";
const comparisonActions = document.createElement("div");
comparisonActions.className = "summary-actions";
const comparisonOrigin = document.createElement("p");
comparisonOrigin.id = "compare-origin";
comparisonOrigin.className = "note";
const analysisBox = document.createElement("div");
analysisBox.className = "comparison-analyze";
analysisBox.hidden = true;
const analyzeButton = document.createElement("button");
analyzeButton.type = "button";
analyzeButton.onclick = analyzeSelection;
const analysisHint = document.createElement("span");
analysisHint.id = "comparison-analysis-hint";
analyzeButton.setAttribute("aria-describedby", analysisHint.id);
analysisBox.append(analyzeButton, analysisHint);
comparisonCard.append(comparisonPeriodRow, comparisonHeading, comparisonSummary, analysisBox, comparisonActions);
const comparisonNotice = $("ux-warning").cloneNode(true);
comparisonNotice.removeAttribute("id");
comparisonNotice.classList.add("summary-notice");
comparisonNotice.hidden = false;
const comparisonCoverage = document.createElement("details");
comparisonCoverage.className = "info summary-coverage";
comparisonCoverage.append($("coverage-details").querySelector("summary").cloneNode(true), comparisonOrigin);
comparisonReading.append(comparisonCard, comparisonNotice, comparisonCoverage);
comparisonShell.append(comparisonPanel, comparisonReading);
for (const [side, label] of [
  ["a", "Ver observaciones de la foto inicial"],
  ["b", "Ver observaciones de la foto posterior"],
]) {
  const b = document.createElement("button");
  b.type = "button";
  b.className = "photo-observations-link";
  b.id = "compare-observations-" + side;
  b.textContent = label;
  b.setAttribute("aria-haspopup", "dialog");
  b.onclick = () => compareObservations(side);
  comparisonActions.append(b);
}

// Un acceso directo conserva el par exacto, incluidas las horas de cada toma.
const savedPicker = document.createElement("select");
savedPicker.className = "saved-pairs";
savedPicker.setAttribute("aria-label", "Comparaciones guardadas");
savedPicker.hidden = true;
comparisonPeriodRow.before(savedPicker);
function fillSavedPicker() {
  savedPicker.replaceChildren(new Option("Comparaciones guardadas", ""));
  for (const [index, pair] of (data.saved_pairs || []).entries()) {
    const before = data.images[pair.before], after = data.images[pair.after];
    if (!before?.media_url || !after?.media_url) continue;
    savedPicker.add(new Option(imageStamp(before) + " → " + imageStamp(after), String(index)));
  }
  savedPicker.hidden = savedPicker.options.length === 1;
}
savedPicker.onchange = () => {
  const pair = data.saved_pairs[savedPicker.value];
  savedPicker.value = "";
  if (!pair) return;
  for (const [id, photo] of [["from", pair.before], ["to", pair.after]]) {
    const date = data.images[photo].reference_datetime.slice(0, 10);
    $(id).value = date;
    text(id + "-label", fullDateLabel(date));
  }
  applyRange(pair);
};

const compareProgress = document.createElement("details");
compareProgress.className = "period-progress";
const compareEvidence = document.createElement("details");
compareEvidence.className = "period-progress period-evidence";
const framingNote = document.createElement("aside");
framingNote.className = "framing-notice";
function resetComparisonDetails() {
  framingNote.remove();
  for (const panel of [compareProgress, compareEvidence, comparisonCoverage]) panel.open = false;
  compareProgress.remove();
  compareEvidence.remove();
  comparisonCard.append(comparisonActions);
  for (const button of comparisonActions.children) button.hidden = false;
  comparisonCoverage.hidden = true;
}

function showComparisonDetails(result) {
  const c = result.comparison;
  framingNote.remove();
  if (result.framing_notice) {
    const notice = result.framing_notice;
    const title = document.createElement("strong");
    title.textContent = notice.title;
    const link = document.createElement("a");
    link.href = "/calidad" + (projectId ? "?project=" + encodeURIComponent(projectId) : "") + "#encuadre";
    link.target = "_blank";
    link.rel = "noopener";
    link.textContent = "Ver en Calidad ↗";
    framingNote.dataset.level = notice.level;
    framingNote.replaceChildren(title, document.createTextNode(notice.guidance + " "), link);
    comparisonSummary.after(framingNote);
  }
  const header = document.createElement("summary");
  const title = document.createElement("strong");
  title.textContent = "Consultar evidencias";
  header.append(title);
  compareEvidence.replaceChildren(header);
  const pair = [result.before_id, result.after_id];
  const observations = new Map(pair.map((id, index) => [
    id, c.photo_observations?.find(photo => photo.photo_id === (index ? "C02" : "C01")),
  ]));
  const { elements, machines } = evidenceGroups(pair, id => observations.get(id));
  // Las comparaciones antiguas solo documentan los cambios entre ambas tomas.
  const changes = c.changes || [];
  const state = c.comparison_status;
  const status = state === "visible_construction_change" && changes.some(change =>
    change.interpretation === "compatible_with_construction_progress" &&
    change.certainty === "visible" && (!change.change_kind || change.change_kind === "permanent_work")
  ) ? "visible_progress" : state;
  renderProgress(compareProgress, {
    status, changes, unchanged: c.unchanged_visible_elements, limitations: c.limitations,
  }, (_, label) => label);
  if (progressLabels[status]) comparisonCard.append(compareProgress);
  comparisonCard.append(compareEvidence);
  const moments = document.createElement("div");
  moments.className = "evidence-moments";
  function showMoments(matches) {
    moments.replaceChildren();
    for (const [index, id] of pair.entries()) {
      const button = $("compare-observations-" + (index ? "b" : "a"));
      button.hidden = !matches.includes(id);
      if (button.hidden) continue;
      const moment = document.createElement("div");
      const photo = document.createElement("img");
      photo.src = data.images[id].media_url;
      photo.alt = "";
      const label = document.createElement("strong");
      label.textContent = index ? "Foto posterior" : "Foto inicial";
      moment.append(photo, label);
      const observation = observations.get(id);
      if (observation?.description) paragraph(moment, observation.description);
      moments.append(moment);
    }
  }
  addEvidenceFilters(compareEvidence, elements, machines, pair, showMoments);
  compareEvidence.append(moments, comparisonActions);
  section(compareEvidence, "Otras diferencias visibles", c.non_construction_differences);
  comparisonCoverage.hidden = false;
  compactDescription(comparisonSummary);
}


// Arrastre directo del divisor con mouse, lápiz o pantalla táctil.
const dragHandle = document.querySelector("#compare-divider span");
dragHandle.tabIndex = 0;
dragHandle.setAttribute("role", "slider");
dragHandle.setAttribute("aria-label", "Revelar fotografía inicial o posterior");
dragHandle.setAttribute("aria-valuemin", "0");
dragHandle.setAttribute("aria-valuemax", "100");
$("compare-divider").removeAttribute("aria-hidden");
const sliderBeforeDrag = updateComparisonSlider;
updateComparisonSlider = function () {
  sliderBeforeDrag();
  dragHandle.setAttribute("aria-valuenow", $("compare-slider").value);
};
updateComparisonSlider();
let compareDragPointer = null;
function dragPosition(event) {
  const box = document.querySelector(".compare-view").getBoundingClientRect();
  $("compare-slider").value = String(
    Math.round(
      Math.max(
        0,
        Math.min(100, ((event.clientX - box.left) / box.width) * 100),
      ),
    ),
  );
  updateComparisonSlider();
}
dragHandle.addEventListener("pointerdown", (event) => {
  if (event.button !== 0) return;
  event.preventDefault();
  compareDragPointer = event.pointerId;
  dragHandle.setPointerCapture(event.pointerId);
  dragHandle.focus();
  dragPosition(event);
});
dragHandle.addEventListener("pointermove", (event) => {
  if (compareDragPointer === event.pointerId) dragPosition(event);
});
for (const type of ["pointerup", "pointercancel", "lostpointercapture"])
  dragHandle.addEventListener(type, () => {
    compareDragPointer = null;
  });
dragHandle.addEventListener("keydown", (event) => {
  let value = Number($("compare-slider").value);
  if (event.key === "ArrowLeft" || event.key === "ArrowDown")
    value -= event.shiftKey ? 10 : 1;
  else if (event.key === "ArrowRight" || event.key === "ArrowUp")
    value += event.shiftKey ? 10 : 1;
  else if (event.key === "Home") value = 0;
  else if (event.key === "End") value = 100;
  else return;
  event.preventDefault();
  $("compare-slider").value = String(Math.max(0, Math.min(100, value)));
  updateComparisonSlider();
});

$("compare-layout-toggle").prepend($("compare-overlay"));

// Ampliación disponible únicamente para la vista de deslizador.
const expandCompare = document.createElement("button");
expandCompare.id = "expand-compare";
expandCompare.type = "button";
expandCompare.textContent = "⛶";
expandCompare.setAttribute("aria-label", "Ampliar deslizador");
expandCompare.setAttribute("aria-haspopup", "dialog");
document.querySelector(".compare-view").append(expandCompare);
const compareDialog = document.createElement("dialog");
compareDialog.id = "compare-expanded-dialog";
compareDialog.setAttribute("aria-label", "Deslizador ampliado");
const closeCompare = document.createElement("button");
closeCompare.type = "button";
closeCompare.textContent = "✕";
closeCompare.setAttribute("aria-label", "Cerrar deslizador ampliado");
compareDialog.append(closeCompare);
document.body.append(compareDialog);
const compareLargeHost = document.createElement("div");
compareLargeHost.className = "compare-large-host";
compareDialog.append(compareLargeHost);
let comparePlaceholder = null;
expandCompare.onclick = () => {
  comparePlaceholder = document.createComment("visor original");
  viewerColumn.before(comparePlaceholder);
  compareLargeHost.append(viewerColumn);
  compareDialog.showModal();
};
closeCompare.onclick = () => compareDialog.close();
compareDialog.addEventListener("close", () => {
  if (comparePlaceholder) {
    comparePlaceholder.replaceWith(viewerColumn);
    comparePlaceholder = null;
  }
  expandCompare.focus();
});

setComparisonLayout(true);

// Fecha y hora del carrusel sobre la fotografía, con selección directa de toma.
const carouselTime = document.createElement("select");
carouselTime.id = "carousel-photo-time";
carouselTime.setAttribute(
  "aria-label",
  "Fecha y hora de la fotografía del carrusel",
);
const timeControl = document.createElement("label");
timeControl.className = "photo-time";
const timeCaption = document.createElement("span");
timeControl.append(timeCaption, carouselTime);
const drawBeforeTime = draw;
draw = function () {
  drawBeforeTime();
  carouselTime.replaceChildren();
  ids.forEach((id, index) => {
    const image = data.images[id];
    const option = document.createElement("option");
    option.value = String(index);
    const date =
      image.reference_date || (image.reference_datetime || "").slice(0, 10);
    const label = new Intl.DateTimeFormat("es-CR", {
      day: "numeric",
      month: "short",
      year: "numeric",
      timeZone: "UTC",
    }).format(new Date(date + "T12:00:00Z"));
    option.textContent =
      mode === "day" ? timeLabel(image.reference_datetime) : imageStamp(image);
    carouselTime.append(option);
  });
  carouselTime.value = String(position);
  carouselTime.hidden = !ids.length;
};
carouselTime.onchange = () => {
  stop();
  position = Number(carouselTime.value);
  draw();
};

if (data) draw();

// Ampliar el mismo carrusel para conservar todos sus controles y la selección.
const mainPhotoViewer = document.querySelector(".photo-viewer");
let mainViewerPlaceholder = null;
$("expand-image").onclick = () => {
  if (!data?.images[ids[position]]) return;
  stop();
  const host = $("expanded-body");
  host.replaceChildren();
  mainViewerPlaceholder = document.createComment("carrusel original");
  mainPhotoViewer.before(mainViewerPlaceholder);
  mainPhotoViewer.append(carouselTime);
  host.append(mainPhotoViewer);
  text("expanded-title", "Fotografía ampliada");
  openDialog("expanded-dialog", $("expand-image"));
};
$("expanded-dialog").addEventListener("close", () => {
  stop();
  if (mainViewerPlaceholder) {
    timeControl.append(carouselTime);
    mainViewerPlaceholder.replaceWith(mainPhotoViewer);
    mainViewerPlaceholder = null;
  }
});

// Grupos explícitos para reconocer las decisiones de consulta.
const filtersHost = document.querySelector(".filters");
function filterGroup(title, cls) {
  const group = document.createElement("div");
  group.className = "filter-group " + cls;
  const label = document.createElement("p");
  label.className = "filter-group-title";
  label.textContent = title;
  group.append(label);
  return group;
}
// La navegación pertenece a toda la consulta, fuera de los controles de fotografías.
const modeGroup = document.createElement("nav");
modeGroup.className = "consultation-nav";
modeGroup.setAttribute("aria-label", "Modos de consulta");
$("details").after(modeGroup);
modeGroup.append(document.querySelector(".segment"));
filtersHost.className = "photo-filters";
const datesGroup = filterGroup("Fecha de consulta", "photo-filter-group");
filtersHost.prepend(datesGroup);
filtersHost.append(timeControl);
datesGroup.append($("day-filter"), $("month-filter"), $("range-filter"));
const viewGroup = filterGroup("Modo de visualización", "photo-layout-group");
datesGroup.after(viewGroup);
viewGroup.append($("compare-layout-toggle"));
viewGroup.hidden = true;
const groupedUpdateModes = updateModes;
updateModes = function () {
  groupedUpdateModes();
  viewGroup.hidden = mode !== "range";
  $("latest").hidden = mode === "range";
  datesGroup.querySelector(".filter-group-title").textContent =
    mode === "range"
      ? "Fechas a comparar"
      : mode === "month"
        ? "Mes de consulta"
        : "Fecha de consulta";
};
updateModes();

// DIARA_UX_DIARIA_V1: datos originales, sin nuevas llamadas al backend.
(() => {
  const gallery = $("ux-gallery"),
    thumbs = $("ux-thumbs"),
    slider = $("ux-photo-slider");
  const metrics = $("ux-metrics"),
    warning = $("ux-warning");
  const findings = $("findings-title"),
    description = $("description");
  const aiPanel = document.createElement("section");
  aiPanel.className = "ux-ai-panel";
  findings.before(aiPanel);
  aiPanel.append(findings, description);
  const originalParent = aiPanel.parentNode;
  // En los otros modos se conservan los elementos y su presentación previa.
  function syncMode() {
    const daily = mode === "day";
    document.body.classList.toggle("ux-day", daily);
    gallery.hidden = !daily;
    metrics.hidden = !daily;
    warning.hidden = !daily;
    if (daily && findings.parentNode !== aiPanel) {
      metrics.after(aiPanel);
      aiPanel.append(findings, description);
    }
    if (!daily && findings.parentNode === aiPanel) {
      aiPanel.before(findings, description);
      aiPanel.remove();
    }
  }
  const modeBefore = updateModes;
  updateModes = function () {
    modeBefore();
    syncMode();
  };
  function thumbnail(id, index, large = false) {
    const image = data?.images?.[id];
    if (!image) return null;
    const button = document.createElement("button");
    button.type = "button";
    button.className = large ? "ux-gallery-item" : "ux-thumb";
    const monthlyThumb = mode === "month" && !large;
    const stamp = mode === "month" ? imageStamp(image) : timeLabel(image.reference_datetime);
    button.setAttribute("aria-label", `Fotografía ${index + 1}: ${stamp}`);
    if (monthlyThumb) button.title = stamp;
    button.setAttribute("aria-pressed", String(index === position));
    button.disabled = loading;
    const img = document.createElement("img");
    img.src = image.media_url;
    img.alt = image.name || `Fotografía ${index + 1}`;
    img.loading = "lazy";
    button.append(img);
    const label = document.createElement("span");
    label.className = "ux-photo-label";
    label.textContent = monthlyThumb ? imageDateLabel(image, false) : stamp;
    button.append(label);
    button.onclick = () => {
      stop();
      position = index;
      if (large) $("ux-gallery-dialog").close();
      draw();
    };
    return button;
  }
  function featuredPhotos() {
    const period = mode === "day" ? data?.days?.[$("day").value] : data?.months?.[selectedMonth];
    const anchors = (period?.summary_image_ids || []).filter((id) => ids.includes(id));
    const prepared = ids.filter((id) => data.images[id].selected);
    const candidates = anchors.length ? anchors : prepared.length ? prepared : ids;
    const ordered = [...candidates].sort((a, b) => compareTimestamp(a) - compareTimestamp(b) || a.localeCompare(b));
    if (anchors.length || ordered.length <= 4) return ordered;
    return Array.from({length: 4}, (_, i) => ordered[Math.round(i * (ordered.length - 1) / 3)]);
  }
  const openGallery = $("ux-open-gallery");
  let lastKey = "";
  function gallerySync() {
    if (mode !== "day" && mode !== "month") return; /* DIARA_MENSUAL_GALERIA */
    const featured = featuredPhotos();
    const key = JSON.stringify([ids, featured, mode]);
    if (key !== lastKey) {
      thumbs.replaceChildren();
      featured.forEach((id) => {
        const index = ids.indexOf(id);
        const b = thumbnail(id, index);
        if (b) {
          b.dataset.photoIndex = String(index);
          thumbs.append(b);
        }
      });
      lastKey = key;
    }
    Array.from(thumbs.children).forEach((b) => {
      b.setAttribute("aria-pressed", String(Number(b.dataset.photoIndex) === position));
      b.disabled = loading;
    });
    const selected = Array.from(thumbs.children).find((b) => Number(b.dataset.photoIndex) === position);
    if (selected) {
      const delta = selected.offsetLeft - thumbs.offsetLeft;
      if (
        delta < thumbs.scrollLeft ||
        delta + selected.offsetWidth > thumbs.scrollLeft + thumbs.clientWidth
      )
        thumbs.scrollLeft = Math.max(0, delta - 8);
    }
    slider.max = String(Math.max(0, ids.length - 1));
    slider.value = String(position);
    slider.disabled = loading || ids.length < 2;
    text("ux-photo-count", `${ids.length ? position + 1 : 0} / ${ids.length}`);
    const label = ids.length
      ? `Ver galería (${ids.length} ${ids.length === 1 ? "foto" : "fotos"})`
      : "Sin fotografías disponibles";
    openGallery.setAttribute("aria-label", label);
    openGallery.title = label;
    openGallery.disabled = loading || !ids.length;
  }
  slider.oninput = () => {
    if (loading) return;
    stop();
    position = Number(slider.value);
    draw();
  };
  openGallery.onclick = () => {
    const grid = $("ux-gallery-grid");
    grid.replaceChildren();
    ids.forEach((id, i) => {
      const b = thumbnail(id, i, true);
      if (b) grid.append(b);
    });
    openDialog("ux-gallery-dialog", openGallery);
  };
  function summarySync() {
    if (mode !== "day" || !applied || applied.mode !== "day") return;
    const day = data?.days?.[$("day").value];
    const evidenceIds = day?.period_analysis ? day.summary_image_ids : ids;
    const obs = evidenceIds
      .map((id) => data?.images?.[id]?.observations)
      .filter(Boolean);
    text("ux-metric-photos", obs.length);
    const people = obs
      .map((o) => o.people_visible)
      .filter((n) => typeof n === "number" && Number.isFinite(n));
    if (day?.period_analysis) {
      const detail = document.createElement("p");
      detail.className = "note";
      detail.textContent = `Conteo de personas disponible en ${people.length} de ${obs.length} tomas del resumen. El rango no suma personas entre fotografías.`;
      $("coverage-full").append(detail);
    }
    text(
      "ux-metric-people",
      people.length
        ? `${Math.min(...people)} – ${Math.max(...people)}`
        : obs.length
          ? "No determinable"
          : "Análisis pendiente",
    );
    const hasMachinery = obs.some(o => o.machinery?.some(m => m.type));
    // Mantener los indicios y limitaciones del resumen. Solo se retiran los bloques duplicados si se dispone de sus datos estructurados.
    let summary = applied.summary || "";
    const re =
      /(Personas visibles por captura:|Equipos identificados por el modelo:|Hay indicios compatibles con)/g;
    const parts = summary.split(re);
    let clean = parts[0];
    for (let i = 1; i < parts.length; i += 2) {
      const label = parts[i],
        body = parts[i + 1] || "";
      if (label === "Personas visibles por captura:" && people.length) continue;
      if (label === "Equipos identificados por el modelo:" && hasMachinery)
        continue;
      clean += label + body;
    }
    // Si no hay una separación fiable, se mantiene el texto completo en Cobertura y alcance.
    if (!applied.progress && clean.trim()) description.textContent = clean.trim();
    const full = document.createElement("p");
    full.className = "note ux-original-summary";
    full.textContent = summary;
    $("coverage-full").querySelector(".ux-original-summary")?.remove();
    $("coverage-full").append(full);
  }
  const drawBeforeUX = draw;
  draw = function () {
    drawBeforeUX();
    gallerySync();
    markEvidencePhoto();
  };
  const renderBeforeUX = render;
  render = function (result) {
    renderBeforeUX(result);
    syncMode();
    summarySync();
  };
  document.querySelector('[data-mode="day"]').textContent = "Consulta diaria";
  document.querySelector('[data-mode="month"]').textContent =
    "Consulta mensual";
  document.querySelector('[data-mode="range"]').textContent = "Comparar fechas";
  syncMode();
  if (data) {
    gallerySync();
    summarySync();
  }
})();

/* DIARA_CALENDARIO_RESUMEN_INICIO */
(() => {
  const filter = $("day-filter"),
    input = $("day"),
    period = $("period");
  if (!filter || !input || !period || !$("summary-kind")) return;
  const home = document.createComment("Ubicacion original del filtro diario");
  filter.before(home);
  const trigger = document.createElement("button");
  trigger.id = "diara-calendar-trigger";
  trigger.type = "button";
  trigger.setAttribute("aria-haspopup", "dialog");
  trigger.setAttribute("aria-controls", "diara-calendar-dialog");
  const label = document.createElement("span");
  const shortLabel = document.createElement("span");
  shortLabel.className = "short-date";
  const icon = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  icon.setAttribute("viewBox", "0 0 24 24");
  icon.setAttribute("width", "20");
  icon.setAttribute("height", "20");
  icon.setAttribute("aria-hidden", "true");
  icon.innerHTML =
    '<rect x="3" y="5" width="18" height="16" rx="2" fill="none" stroke="currentColor" stroke-width="1.8"/><path d="M7 3v4M17 3v4M3 10h18" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/>';
  trigger.append(label, shortLabel, icon);
  input.after(trigger);
  const dialog = document.createElement("dialog");
  dialog.id = "diara-calendar-dialog";
  dialog.setAttribute("aria-labelledby", "diara-cal-title");
  dialog.innerHTML =
    '<div class="diara-cal-head"><h2 id="diara-cal-title">Fecha de consulta</h2><button type="button" id="diara-cal-close" aria-label="Cerrar calendario">✕</button></div><div class="diara-cal-month"><button type="button" id="diara-cal-prev" aria-label="Mes anterior">‹</button><strong id="diara-cal-month-label" aria-live="polite"></strong><button type="button" id="diara-cal-next" aria-label="Mes siguiente">›</button></div><div class="diara-cal-grid" id="diara-cal-grid"></div><p class="diara-cal-note">Solo se pueden seleccionar días con fotografías listas después de la limpieza. Los demás días están deshabilitados.</p>';
  document.body.append(dialog);

  let month = "";

  // Identificar el botón que utiliza el calendario compartido.
  let activeTrigger = trigger;

  // Obtener el elemento que almacena la fecha seleccionada.
  function activeInput() {
    return activeTrigger === trigger ? input : activeTrigger;
  }

  // Determinar las fechas disponibles según el contexto de consulta.
  function eligible() {
    const days = availableDays();

    if (activeTrigger === $("from")) {
      return days.filter(
        (date) =>
          date < $("to").value ||
          (date === $("to").value && canCompareSameDay(date)),
      );
    }

    if (activeTrigger === $("to")) {
      return days.filter(
        (date) =>
          date > $("from").value ||
          (date === $("from").value && canCompareSameDay(date)),
      );
    }

    return days;
  }

  function sync() {
    const daily = mode === "day";
    if (daily) {
      const slot = document.getElementById("diara-date-left-slot");
      const heading = $("summary-kind");
      if (slot) {
        if (filter.parentNode !== slot) slot.append(filter);
      } else if (heading.nextElementSibling !== filter) heading.after(filter);
      filter.classList.add("diara-calendar-inline");
    } else {
      if (filter.previousSibling !== home) home.after(filter);
      filter.classList.remove("diara-calendar-inline");
      // Cerrar el calendario diario al abandonar su modalidad.
      if (dialog.open && activeTrigger === trigger) {
        dialog.close();
      }

    }
    // Cerrar el calendario del comparador al abandonar esa modalidad.
    if (
      dialog.open &&
      activeTrigger !== trigger &&
      mode !== "range"
    ) {
      dialog.close();
    }

    trigger.hidden = !daily;
    label.textContent = input.value ? fullDateLabel(input.value) : "Seleccionar fecha";
    shortLabel.textContent = input.value ? dateLabel(input.value) : "Elegir fecha";
    trigger.setAttribute("aria-label", "Cambiar fecha de consulta: " + label.textContent);
    trigger.disabled = input.disabled || !eligible().length;
  }
  function shift(n) {
    const d = new Date(month + "-01T12:00:00Z");
    d.setUTCMonth(d.getUTCMonth() + n);
    return d.toISOString().slice(0, 7);
  }
  function paint() {
    const days = eligible(),
      allowed = new Set(days),
      grid = $("diara-cal-grid");
    grid.replaceChildren();
    $("diara-cal-month-label").textContent = monthLabel(month);
    $("diara-cal-prev").disabled = month <= days[0]?.slice(0, 7);
    $("diara-cal-next").disabled = month >= days.at(-1)?.slice(0, 7);
    for (const name of ["L", "M", "X", "J", "V", "S", "D"]) {
      const s = document.createElement("span");
      s.className = "diara-cal-weekday";
      s.textContent = name;
      grid.append(s);
    }
    const first = new Date(month + "-01T12:00:00Z");
    const offset = (first.getUTCDay() + 6) % 7;
    const count = new Date(
      Date.UTC(first.getUTCFullYear(), first.getUTCMonth() + 1, 0),
    ).getUTCDate();
    for (let i = 0; i < offset; i++)
      grid.append(document.createElement("span"));
    for (let n = 1; n <= count; n++) {
      const date = month + "-" + String(n).padStart(2, "0"),
        b = document.createElement("button");
      b.type = "button";
      b.textContent = n;

      b.disabled = !allowed.has(date);

      // Comunicar el motivo por el que una fecha no está disponible.
      b.setAttribute(
        "aria-label",
        fullDateLabel(date) +
          (b.disabled
            ? availableDays().includes(date)
              ? " · fuera del intervalo permitido"
              : " · sin fotografías listas disponibles"
            : ""),
      );

      b.setAttribute(
        "aria-pressed",
        String(date === activeInput().value),
      );

      // Aplicar la fecha al control que abrió el calendario.
      b.onclick = () => {
        if (!eligible().includes(date)) return;

        const target = activeInput();

        dialog.close();
        target.value = date;

        if (target !== input) {
          text(target.id + "-label", fullDateLabel(date));
        }

        target.dispatchEvent(
          new Event("change", { bubbles: true }),
        );

        sync();
      };

      grid.append(b);
    }
  }

/* --- Apertura y posicionamiento del calendario de consulta --- */

  /* --- Apertura y posicionamiento del calendario compartido --- */

  function openCalendar(source) {
    // Cerrar el calendario si se presiona nuevamente el mismo botón.
    if (dialog.open && activeTrigger === source) {
      dialog.close();
      return;
    }

    // Actualizar el control que utiliza el calendario.
    if (dialog.open) {
      activeTrigger.setAttribute("aria-expanded", "false");
    }

    activeTrigger = source;

    const days = eligible();

    if (!days.length) {
      if (dialog.open) dialog.close();
      return;
    }

    // Adaptar el encabezado al contexto de selección.
    text(
      "diara-cal-title",
      source === trigger
        ? "Fecha de consulta"
        : source.id === "from"
          ? "Momento inicial"
          : "Momento posterior",
    );

    // Explicar las restricciones del calendario activo.
    dialog.querySelector(".diara-cal-note").textContent =
      source === trigger
        ? "Solo se pueden seleccionar días con fotografías listas después de la limpieza. Los demás días están deshabilitados."
        : source.id === "from"
          ? "Selecciona una fecha anterior o igual a la posterior, con horas compatibles."
          : "Selecciona una fecha posterior o igual a la inicial, con horas compatibles.";

    // Mostrar el mes correspondiente a la fecha seleccionada.
    month = (
      days.includes(activeInput().value)
        ? activeInput().value
        : days.at(-1)
    ).slice(0, 7);

    stop();
    paint();

    // Abrir el calendario sin bloquear el contenido de la página.
    if (!dialog.open) dialog.show();

    source.setAttribute("aria-expanded", "true");

    // Obtener la posición del botón que abrió el calendario.
    const rect = source.getBoundingClientRect();

    // Evitar desbordamientos horizontales.
    const left = Math.max(
      12,
      Math.min(
        rect.left,
        window.innerWidth - dialog.offsetWidth - 12,
      ),
    );

    // Posicionar el calendario debajo del botón.
    let top = rect.bottom + 8;

    // Abrir hacia arriba cuando no exista suficiente espacio inferior.
    if (top + dialog.offsetHeight > window.innerHeight - 12) {
      top = Math.max(12, rect.top - dialog.offsetHeight - 8);
    }

    dialog.style.left = `${left}px`;
    dialog.style.top = `${top}px`;
  }

  // Conectar los tres botones al mismo calendario.
  trigger.setAttribute("aria-expanded", "false");

  trigger.onclick = () => openCalendar(trigger);
  $("from").onclick = () => openCalendar($("from"));
  $("to").onclick = () => openCalendar($("to"));

  $("diara-cal-close").onclick = () => dialog.close();
  $("diara-cal-prev").onclick = () => {
    month = shift(-1);
    paint();
  };
  $("diara-cal-next").onclick = () => {
    month = shift(1);
    paint();
  };

  // Restablecer el estado accesible y devolver el foco al botón activo.
  dialog.addEventListener("close", () => {
    activeTrigger.setAttribute("aria-expanded", "false");

    if (
      (mode === "day" && activeTrigger === trigger) ||
      (mode === "range" && activeTrigger !== trigger)
    ) {
      activeTrigger.focus();
    }
  });

  const oldModes = updateModes;
  updateModes = function () {
    oldModes();
    sync();
  };
  const oldRender = render;
  render = function (result) {
    oldRender(result);
    sync();
  };
  sync();
})();
/* DIARA_CALENDARIO_RESUMEN_FIN */

/* DIARA_ENFOQUE_CIUDADANO_INICIO */
(() => {
  const reading = document.querySelector("#content .reading");
  const ai = document.querySelector(".ux-ai-panel"),
    metrics = $("ux-metrics"),
    filter = $("day-filter"),
    modeGroup = document.querySelector(".photo-filter-group");
  if (
    !reading ||
    !ai ||
    !metrics ||
    !filter ||
    !modeGroup ||
    !$("diara-calendar-trigger")
  ) {
    console.warn("dIAra: no se encontro el frontend esperado.");
    return;
  }
  const explore = document.createElement("span");
  explore.className = "diara-explore";
  explore.textContent = "Fecha";
  explore.hidden = true;
  modeGroup.prepend(explore);
  const dateSlot = document.createElement("div");
  dateSlot.id = "diara-date-left-slot";
  explore.after(dateSlot);
  const kicker = document.createElement("p");
  kicker.className = "diara-kicker summary-kicker";
  kicker.textContent = "RESUMEN DIARIO";
  function restore() {
    if (metrics.parentNode === ai) ai.before(metrics);
    kicker.remove();
    ai.classList.remove("diara-citizen-card", "summary-card");
    explore.hidden = true;
  }
  function sync() {
    if (mode !== "day") {
      restore();
      return;
    }
    explore.hidden = false;
    ai.classList.add("diara-citizen-card", "summary-card");
    if (filter.parentNode !== dateSlot) dateSlot.append(filter);
    if (kicker.parentNode !== ai) ai.prepend(kicker);
    ai.append(metrics);
    const title = metrics.querySelector("h3");
    if (title) title.textContent = "Sobre la muestra";
    $("findings-title").textContent = dailyQuestion;
  }
  const modesBefore = updateModes;
  updateModes = function () {
    if (mode !== "day") restore();
    modesBefore();
    sync();
  };
  const renderBefore = render;
  render = function (result) {
    renderBefore(result);
    sync();
  };
  sync();
})();
/* DIARA_ENFOQUE_CIUDADANO_FIN */

/* DIARA_MENSUAL_COHERENTE_INICIO */
(() => {
  const monthFilter = document.getElementById("month-filter");
  const group = document.querySelector(".photo-filter-group");
  const reading = document.querySelector("#content .reading");
  const gallery = document.getElementById("ux-gallery");
  if (!monthFilter || !group || !reading || !gallery) {
    console.warn("dIAra mensual: faltan componentes existentes");
    return;
  }
  const home = document.createComment("Ubicacion original del filtro mensual");
  monthFilter.before(home);
  const slot = document.createElement("div");
  slot.id = "diara-month-slot";
  const card = document.createElement("section");
  card.className = "diara-month-card summary-card";
  const periodRow = document.createElement("div");
  periodRow.className = "summary-period-row";
  const periodTitle = $("period");
  const monthCount = $("month-count");
  const moved = [];
  function restore() {
    if (monthFilter.parentNode === slot) home.after(monthFilter);
    slot.remove();
    for (const [node, anchor] of moved.splice(0)) {
      if (anchor.parentNode) {
        anchor.after(node);
        anchor.remove();
      }
    }
    card.remove();
    document.body.classList.remove("ux-month");
  }
  function sync() {
    if (mode !== "month") {
      restore();
      return;
    }
    document.body.classList.add("ux-month");
    const explore = group.querySelector(".diara-explore");
    if (explore) explore.hidden = false;
    if (slot.parentNode !== group) group.append(slot);
    if (monthFilter.parentNode !== slot) slot.append(monthFilter);
    const day = document.getElementById("day-filter");
    if (day) day.hidden = true;
    if (card.parentNode !== reading) reading.prepend(card);
    for (const node of [
      document.getElementById("summary-kind"),
      periodTitle,
      monthCount,
      reading.querySelector(".summary-tags"),
      document.getElementById("findings-title"),
      document.getElementById("description"),
    ]) {
      if (!node || card.contains(node)) continue;
      const anchor = document.createComment("ubicacion original mensual");
      node.before(anchor);
      moved.push([node, anchor]);
      if (node === periodTitle) card.append(periodRow);
      if (node === periodTitle || node === monthCount) periodRow.append(node);
      else card.append(node);
    }
    gallery.hidden = false;
    document.getElementById("ux-warning").hidden = false;
  }
  const beforeModes = updateModes;
  updateModes = function () {
    if (mode !== "month") restore();
    beforeModes.apply(this, arguments);
    sync();
  };
  const beforeRender = render;
  render = function (result) {
    if (mode !== "month") restore();
    beforeRender.apply(this, arguments);
    sync();
  };
  sync();
})();
/* DIARA_MENSUAL_COHERENTE_FIN */

/* --- Selector mensual desplegable con navegación por años --- */
(() => {
  // Referencias a los elementos definidos en index.html.
  const trigger = $("month-select");
  const dialog = $("diara-month-dialog");

  if (!trigger || !dialog) return;
  const shortMonth = document.createElement("span");
  shortMonth.className = "short-month";
  $("month-select-label").after(shortMonth);

  let year;

  // Sincronizar el botón con el período seleccionado.
  function sync() {
    $("month-select-label").textContent = selectedMonth
      ? monthLabel(selectedMonth)
      : "Seleccionar mes";
    shortMonth.textContent = selectedMonth ? monthLabel(selectedMonth, "short") : "Elegir mes";

    trigger.disabled = !monthsAvailable.length;

    if (mode !== "month" && dialog.open) {
      dialog.close();
    }
  }
  // Mostrar los doce meses del año y habilitar únicamente los disponibles.
  function paint() {
    const grid = $("diara-month-grid");
    grid.replaceChildren();

    const years = monthsAvailable.map(
      month => Number(month.slice(0, 4))
    );

    $("diara-year-label").textContent = year;
    $("diara-year-prev").disabled = year <= Math.min(...years);
    $("diara-year-next").disabled = year >= Math.max(...years);

    for (let i = 1; i <= 12; i++) {
      const value = `${year}-${String(i).padStart(2, "0")}`;
      const button = document.createElement("button");

      button.type = "button";

      button.textContent = new Intl.DateTimeFormat("es-CR", {
        month: "short",
        timeZone: "UTC"
      }).format(new Date(`${value}-01T12:00:00Z`));

      button.disabled = !monthsAvailable.includes(value);

      button.setAttribute("aria-label", monthLabel(value));
      button.setAttribute(
        "aria-pressed",
        String(value === selectedMonth)
      );
      // Aplicar el filtro mediante la función de navegación mensual existente.
      button.onclick = () => {
        if (!monthsAvailable.includes(value)) return;

        dialog.close();
        changeMonth(value);
        sync();
      };

      grid.append(button);
    }
  }

  // Abrir el selector junto al filtro sin bloquear la página.
  trigger.onclick = () => {
    if (!monthsAvailable.length) return;

    if (dialog.open) {
      dialog.close();
      return;
    }

    year = Number(
      (selectedMonth || monthsAvailable.at(-1)).slice(0, 4)
    );

    stop();
    paint();
    dialog.show();

    trigger.setAttribute("aria-expanded", "true");

    // Ajustar la posición al espacio disponible en la pantalla.
    const rect = trigger.getBoundingClientRect();

    const left = Math.max(
      12,
      Math.min(
        rect.left,
        window.innerWidth - dialog.offsetWidth - 12
      )
    );

    let top = rect.bottom + 8;

    if (top + dialog.offsetHeight > window.innerHeight - 12) {
      top = Math.max(12, rect.top - dialog.offsetHeight - 8);
    }

    dialog.style.left = `${left}px`;
    dialog.style.top = `${top}px`;
  };

  // Navegar entre años sin modificar el mes seleccionado.
  $("diara-year-prev").onclick = () => {
    year--;
    paint();
  };

  $("diara-year-next").onclick = () => {
    year++;
    paint();
  };

  $("diara-month-close").onclick = () => dialog.close();

  dialog.addEventListener("close", () => {
    trigger.setAttribute("aria-expanded", "false");

    if (mode === "month") {
      trigger.focus();
    }
  });

  // Mantener sincronizada la interfaz con la navegación mensual existente.
  const previousTimeline = updateTimeline;

  updateTimeline = function () {
    previousTimeline.apply(this, arguments);
    sync();
  };

  // Cerrar el selector al cambiar de modalidad de consulta.
  const previousModes = updateModes;

  updateModes = function () {
    previousModes.apply(this, arguments);
    sync();
  };

  sync();
})();
/* --- Fin del selector mensual desplegable --- */



/* DIARA_COMPARACION_REPARADA_INICIO */
(() => {
  const get = (id) => document.getElementById(id);
  const range = get("range-filter"),
    from = get("from"),
    to = get("to");
  if (!range || !from || !to) return;
  for (const node of [from, to]) {
    const label = document.querySelector('label[for="' + node.id + '"]');
    const wrap = document.createElement("div");
    wrap.className = "diara-compare-date date-pair";
    node.before(wrap);
    if (label) wrap.append(label);
    wrap.append(node);
  }
  const duration = document.createElement("span");
  duration.id = "diara-compare-duration";
  duration.setAttribute("aria-live", "polite");
  comparisonPeriodRow.append(duration);
  function sync() {
    const active = typeof mode !== "undefined" && mode === "range";
    document.body.classList.toggle("diara-range-active", active);
    if (!active) return;

    // Mostrar días entre fechas u horas y minutos dentro del mismo día.
    const days = (Date.parse(to.value) - Date.parse(from.value)) / 86400000;
    let value = "";

    if (Number.isFinite(days) && days > 0) {
      value = `${days} ${days === 1 ? "día" : "días"} entre fechas`;
    } else if (days === 0) {
      const initial = compareTimestamp(get("compare-photo-a").value);
      const posterior = compareTimestamp(get("compare-photo-b").value);
      const totalMinutes = Math.floor((posterior - initial) / 60000);

      if (Number.isFinite(totalMinutes) && totalMinutes >= 0) {
        const hours = Math.floor(totalMinutes / 60);
        const minutes = totalMinutes % 60;
        const parts = [];

        if (hours > 0) {
          parts.push(`${hours} ${hours === 1 ? "hora" : "horas"}`);
        }

        if (minutes > 0) {
          parts.push(`${minutes} ${minutes === 1 ? "minuto" : "minutos"}`);
        }

        value = parts.length
          ? `${parts.join(" y ")} entre fotografías`
          : "Menos de 1 minuto entre fotografías";
      }
    }

    if (duration.textContent !== value) duration.textContent = value;
  }
  if (typeof updateModes === "function") {
    const prior = updateModes;
    updateModes = function () {
      const result = prior.apply(this, arguments);
      sync();
      return result;
    };
  }
  if (typeof applyRange === "function") {
    const prior = applyRange;
    applyRange = function () {
      const result = prior.apply(this, arguments);
      sync();
      return result;
    };
  }

  // Actualizar el contador al cambiar las fechas o las horas.
  for (const node of [
    from,
    to,
    get("compare-photo-a"),
    get("compare-photo-b"),
  ]) {
    node.addEventListener("change", sync);
  }

  sync();

})();
/* DIARA_COMPARACION_REPARADA_FIN */

// Componentes visuales comunes a las consultas diaria, mensual y comparativa.
$("content").classList.add("summary-layout");
document.querySelector("#content .reading").classList.add("summary-reading");
for (const [id, className] of [
  ["summary-kind", "summary-kicker"],
  ["period", "summary-period"],
  ["findings-title", "summary-title"],
  ["description", "summary-text"],
  ["ux-warning", "summary-notice"],
  ["coverage-details", "summary-coverage"],
]) $(id).classList.add(className);

// Una jerarquía para las tres vistas: navegar, elegir fecha, ver fotos y leer el resumen.
const progressPanel = document.createElement("details");
progressPanel.className = "period-progress";
const progressLabels = {
  visible_progress: "Indicios de avance constructivo",
  visible_construction_change: "Cambio físico sin avance confirmado",
  no_identifiable_construction_change: "Sin cambios constructivos claros",
  insufficient_comparison: "Evidencia insuficiente para comparar",
};
function showPeriodProgress(progress) {
  progressPanel.remove();
  progressPanel.open = false;
  const stamp = (key) => {
    const image = data.images[progress.photos[key]];
    return mode === "day" ? timeLabel(image.reference_datetime) : imageDateLabel(image, false);
  };
  renderProgress(progressPanel, progress, stamp);
  if (progressLabels[progress?.status]) summaryStatus.after(progressPanel);
}

function renderProgress(panel, progress, stamp) {
  panel.replaceChildren();
  if (!progress || !progressLabels[progress.status]) return;
  const header = document.createElement("summary");
  const label = document.createElement("strong");
  label.textContent = "Avance visible";
  const state = document.createElement("span");
  state.textContent = progressLabels[progress.status];
  header.append(label, state);
  panel.append(header);

  for (const change of progress.changes) {
    const rows = [
      stamp(change.from_photo, "Antes") + " — " + change.before_evidence,
      stamp(change.to_photo, "Después") + " — " + change.after_evidence,
      ...change.limitations,
    ];
    section(panel, [change.element, change.location].filter(Boolean).join(" · "), rows);
  }
  section(panel, "Elementos que se mantienen", progress.unchanged);
  section(panel, "Límites de la comparación", progress.limitations);
}

// Cada etiqueta reúne fotos de la muestra, no cantidades de objetos.
function evidenceGroups(photos, observationFor = id => data.images[id].observations) {
  const elements = new Map(), machines = new Map();
  function add(group, value, id) {
    if (!value || value.certainty === "not_determinable") return;
    const name = (typeof value === "string" ? value : value.label || value.type || "").trim();
    if (!name) return;
    const key = name.toLocaleLowerCase("es").replace(/\s+/g, " ");
    if (!group.has(key)) group.set(key, { name, photos: new Set() });
    group.get(key).photos.add(id);
  }
  for (const id of photos) {
    const obs = observationFor(id);
    if (!obs) continue;
    for (const item of obs.construction_elements || []) add(elements, item, id);
    for (const item of obs.visible_materials || []) add(elements, item, id);
    for (const item of obs.machinery || []) add(machines, item, id);
  }
  return { elements, machines };
}

const evidencePanel = document.createElement("details");
evidencePanel.className = "period-progress period-evidence";
function markEvidencePhoto() {
  for (const button of evidencePanel.querySelectorAll("[data-photo]")) {
    button.setAttribute("aria-current", String(button.dataset.photo === ids[position]));
  }
}
function showPeriodEvidence() {
  evidencePanel.remove();
  evidencePanel.open = false;
  evidencePanel.replaceChildren();
  if (applied?.mode !== mode) return;
  const period = mode === "day" ? data.days[$("day").value] : data.months[selectedMonth];
  const sample = period?.period_analysis ? new Set(period.summary_image_ids) : null;
  const photos = analyzedPhotos(ids).filter(id => !sample || sample.has(id));
  if (mode === "day") $("ux-metrics").hidden = !photos.length;
  if (!photos.length) return;
  const { elements, machines } = evidenceGroups(photos);
  if (mode === "day") text("ux-metric-machinery", machines.size);
  const header = document.createElement("summary");
  const title = document.createElement("strong");
  title.textContent = "Consultar evidencias";
  header.append(title);
  evidencePanel.append(header);

  const status = document.createElement("p");
  status.setAttribute("role", "status");
  const strip = document.createElement("div");
  strip.className = "evidence-strip";
  addEvidenceFilters(evidencePanel, elements, machines, photos, (matches, tag) => {
    status.textContent = tag
      ? "Vuelve a tocar la etiqueta para quitar el filtro."
      : "Elige una foto para verla en la galería.";
    strip.replaceChildren();
    for (const id of matches) {
      const image = data.images[id];
      const button = document.createElement("button");
      button.type = "button";
      button.dataset.photo = id;
      button.setAttribute("aria-label", "Ver en la galería, " + imageStamp(image));
      const thumb = document.createElement("img");
      thumb.loading = "lazy";
      thumb.src = image.media_url;
      thumb.alt = "";
      const stamp = document.createElement("span");
      stamp.textContent = mode === "day" ? timeLabel(image.reference_datetime) : imageDateLabel(image, false);
      button.append(thumb, stamp);
      button.onclick = () => {
        if (loading) return;
        stop();
        position = ids.indexOf(id);
        draw();
        if (window.matchMedia("(max-width: 900px)").matches) {
          $("photo-frame").scrollIntoView({ block: "center" });
        }
      };
      strip.append(button);
    }
    markEvidencePhoto();
  });
  evidencePanel.append(status, strip);
  (progressPanel.isConnected ? progressPanel : summaryStatus).after(evidencePanel);
}

function addEvidenceFilters(panel, elements, machines, photos, onFilter) {
  const photoCount = n => n === 1 ? "1 foto" : n + " fotos";
  const filters = [];
  function filterBy(active, tag) {
    for (const button of filters) button.setAttribute("aria-pressed", String(button === active));
    const matches = tag ? photos.filter(id => tag.photos.has(id)) : photos;
    onFilter(matches, tag);
  }
  function addTags(label, group) {
    if (!group.size) return;
    const heading = document.createElement("h3");
    heading.textContent = label;
    const row = document.createElement("div");
    row.className = "evidence-tags";
    panel.append(heading, row);
    const tags = [...group.values()].sort((a, b) => b.photos.size - a.photos.size);
    const limit = 5;
    for (const tag of tags) {
      const chip = document.createElement("button");
      chip.type = "button";
      chip.hidden = row.childElementCount >= limit;
      chip.setAttribute("aria-label", tag.name + ", " + photoCount(tag.photos.size));
      const frequency = document.createElement("span");
      frequency.textContent = tag.photos.size;
      chip.append(tag.name, frequency);
      chip.onclick = () => chip.getAttribute("aria-pressed") === "true"
        ? filterBy(null, null) : filterBy(chip, tag);
      filters.push(chip);
      row.append(chip);
    }
    if (tags.length > limit) {
      const more = document.createElement("button");
      more.type = "button";
      more.className = "summary-more";
      more.textContent = "Ver " + (tags.length - limit) + " más";
      more.setAttribute("aria-expanded", "false");
      more.onclick = () => {
        const expand = more.getAttribute("aria-expanded") === "false";
        const extra = Array.from(row.children).slice(limit, -1);
        for (const chip of extra) chip.hidden = !expand;
        if (!expand && extra.some(chip => chip.getAttribute("aria-pressed") === "true")) filterBy(null, null);
        more.setAttribute("aria-expanded", String(expand));
        more.textContent = expand ? "Ver menos" : "Ver " + extra.length + " más";
      };
      row.append(more);
    }
  }
  if (elements.size || machines.size) {
    paragraph(panel, "Cada número indica en cuántas fotos se identificó el elemento. Toca una etiqueta para filtrar.", "note");
  }
  addTags("Elementos y materiales", elements);
  addTags("Equipos", machines);
  filterBy(null, null);
}

// Conservar el texto original y plegar únicamente las notas extensas.
function compactDescription(description = $("description")) {
  if (description.childElementCount || description.textContent.length <= 360) return;
  const full = description.textContent;
  const lead = full.slice(0, 350);
  // Los puntos en «a. m.» y «p. m.» no indican por sí solos un fin de oración.
  const end = [...full.matchAll(/[.!?](?=\s+[¿¡\p{Lu}])/gu)]
    .filter(match => match.index < lead.length).at(-1)?.index;
  const short = end >= 100 ? lead.slice(0, end + 1)
    : lead.replace(/\s+(?:\d{1,2}:\d{2}\s+[ap]\.\s*)?\S*$/, "") + "…";
  const toggle = document.createElement("button");
  toggle.type = "button";
  toggle.className = "summary-more";
  const copy = document.createTextNode(short);
  function expand(open) {
    copy.textContent = open ? full : short;
    toggle.textContent = open ? "Mostrar menos" : "Leer resumen completo";
    toggle.setAttribute("aria-expanded", String(open));
  }
  toggle.onclick = () => expand(toggle.getAttribute("aria-expanded") === "false");
  expand(false);
  description.replaceChildren(copy, " ", toggle);
}


const summaryStatus = document.createElement("p");
summaryStatus.className = "note summary-status";
summaryStatus.setAttribute("role", "status");
const photoPanel = document.querySelector("#content .visual");
photoPanel.classList.add("consultation-viewer");
// Los controles ocupan la primera fila de la consulta activa.
const filterColumn = document.createElement("div");
filterColumn.className = "filter-column";
filterColumn.append(filtersHost);
viewerColumn.append(viewGroup);
function syncConsultationLayout() {
  const panel = mode === "range" ? comparisonPanel : photoPanel;
  if (modeGroup.parentNode !== panel.parentNode) {
    const focusedButton = modeGroup.querySelector("button:focus");
    panel.before(modeGroup, filterColumn);
    // El panel de destino se hace visible al terminar el cambio de modo.
    if (focusedButton) queueMicrotask(() => focusedButton.focus({ preventScroll: true }));
  }
  const label = datesGroup.querySelector(".diara-explore");
  label.textContent = mode === "month" ? "Mes" : "Fecha";
  timeCaption.textContent = mode === "month" ? "Foto" : "Hora";
  timeControl.hidden = mode === "range";
  label.hidden = mode === "range";
  if (mode !== "range") {
    const pending = Boolean(applied && applied.mode === mode && ids.length && !analyzedPhotos(ids).length);
    summaryStatus.hidden = !pending;
    summaryStatus.textContent = pending ? "Análisis de la obra pendiente." : "";
    $("description").after(summaryStatus);
    showPeriodProgress(applied?.mode === mode ? applied.progress : null);
    showPeriodEvidence();
  }
}
const modesBeforeLayout = updateModes;
updateModes = function () {
  modesBeforeLayout.apply(this, arguments);
  syncConsultationLayout();
};
const renderBeforeLayout = render;
render = function () {
  renderBeforeLayout.apply(this, arguments);
  compactDescription();
  syncConsultationLayout();
};
syncConsultationLayout();
