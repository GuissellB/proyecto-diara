const $ = (id) => document.getElementById(id);
const preview = new URLSearchParams(location.search).get("preview") === "1";
const suffix = preview ? "?preview=1" : "";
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
const dateLabel = (d) =>
  new Intl.DateTimeFormat("es-CR", {
    day: "numeric",
    month: "short",
    year: "numeric",
    timeZone: "UTC",
  }).format(new Date(d + "T12:00:00Z"));
function timeLabel(value) {
  const match = (value || "").match(/T(\d{2}):(\d{2})/);
  if (!match) return "Hora no disponible";
  const hour = Number(match[1]);
  return `${hour % 12 || 12}:${match[2]} ${hour < 12 ? "a. m." : "p. m."}`;
}
function imageDateLabel(image) {
  const date =
    image.reference_date || (image.reference_datetime || "").slice(0, 10);
  return date ? dateLabel(date) : "Fecha no disponible";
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
const monthLabel = (d) =>
  new Intl.DateTimeFormat("es-CR", {
    month: "long",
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
  return candidates.filter((id) => data?.images?.[id]?.media_url);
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
  //$("month-select").value = selectedMonth || "";
  $("month-prev").disabled = index <= 0;
  $("month-next").disabled = index < 0 || index >= monthsAvailable.length - 1;
  const days = monthDays(selectedMonth),
    analyzed = days.filter(
      (d) => analyzedPhotos(readyPhotos("days", d)).length,
    ).length;
  text(
    "month-count",
    `${days.length} días con fotos listas · ${analyzed} días analizados`,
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
    result.mode === "day"
      ? "Qué se observa este día"
      : result.mode === "month"
        ? "Qué se observa este mes"
        : "Qué se observa en este período",
  );
  text("summary-kind", result.kind);
  text("period", result.title);
  renderSummary(result.summary);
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
      : `${photos.length} fotografías listas para consultar este día. El análisis de la obra está pendiente; la limpieza no determina avances.`;
  render({
    mode: "day",
    kind: "Resumen diario",
    title: fullDateLabel(value),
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
  const analyzed = analyzedPhotos(photos).length,
    analyzedDays = days.filter(
      (d) => analyzedPhotos(readyPhotos("days", d)).length,
    ).length;
  render({
    mode: "month",
    kind: "Resumen mensual",
    title: selectedMonth
      ? monthLabel(selectedMonth)
      : "Sin fotografías listas disponibles",
    summary:
      analyzed && month?.summary
        ? month.summary
        : `${photos.length} fotografías listas en ${days.length} días de este mes. El análisis de la obra está pendiente; la limpieza no determina avances.`,
    ids: photos,
    compactCoverage: [
      `${photos.length} fotos listas`,
      `${analyzedDays} días analizados`,
    ],
    coverage: [
      `${days.length} días con fotografías listas`,
      `${photos.length} fotografías listas para mostrar`,
      `${analyzed} fotos con observaciones de obra disponibles de ${photos.length} listas`,
    ],
    state:
      "Se muestran las fotos que aprobaron calidad. La cobertura disponible no certifica que estén todas las capturas esperadas.",
  });
}

// Cambio 7
/* ==================== TEST ==================== */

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

/* ==================== TEST ==================== */


// FIN Cambio 7

// ---------------------TEStig -------------------------- //

/* ==================== TEST ==================== */

// Inicializar los selectores de fecha del comparador de fotografías.
function initCompareDates() {

  // Cambio 14
  const days = availableDays();

  // TEST: Permitir comparaciones entre fechas o dentro del mismo día.
  const canCompare =
    days.length >= 2 || days.some(canCompareSameDay);

  for (const id of ["from", "to"]) {
    $(id).disabled = !canCompare;
  }

  if (!canCompare) {
    text("range-error", "Se necesitan dos momentos distintos con fotos listas.");
  // Fin Cambio 14
    $("apply").disabled = true;
    for (const side of ["a", "b"]) {
      const img = $("compare-img-" + side);
      img.removeAttribute("src");
      img.hidden = true;
      $("compare-photo-" + side).replaceChildren();
      text(
        "compare-title-" + side,
        side === "a" ? "Momento inicial" : "Momento posterior",
      );
      text(
        "compare-description-" + side,
        "No hay dos momentos distintos con fotografías listas disponibles.",
      );
      const button = $("compare-observations-" + side);
      if (button) button.disabled = true;
    }
    return;
  }

  $("apply").disabled = false;

  // Cambio 15
  // TEST: Conservar las fechas válidas, incluso si son iguales.
  if (
    !days.includes($("from").value) ||
    !days.includes($("to").value) ||
    $("from").value > $("to").value ||
    (
      $("from").value === $("to").value &&
      !canCompareSameDay($("from").value)
    )
  ) {
    $("from").value = days.length >= 2 ? days.at(-2) : days[0];
    $("to").value = days.at(-1);
  }

  // Fin   // Cambio 15

  // Actualizar el texto sin eliminar los iconos de calendario.
  text("from-label", fullDateLabel($("from").value));
  text("to-label", fullDateLabel($("to").value));

  applyRange();
}

/* ==================== TEST ==================== */

// ---------------------TEStig -------------------------- //
function applyRange() {
  const first = $("from").value,
    last = $("to").value;

    // Cambio 9
  /* ==================== TEST ==================== */

  if (
    !first ||
    !last ||
    first > last ||
    (first === last && !canCompareSameDay(first))
  ) {
    text("range-error", "Selecciona dos momentos cronológicamente distintos.");
    return;
  }

  /* ==================== TEST ==================== */

  // Fin cambio 9
  text("range-error", "");
  for (const [side, date] of [
    ["a", first],
    ["b", last],
  ]) {
    const select = $("compare-photo-" + side);
    select.replaceChildren();
    const photos = readyPhotos("days", date);
    photos.forEach((id, index) => {
      const option = document.createElement("option");
      option.value = id;
      option.textContent = `Foto ${index + 1} de ${photos.length} · ${(data.images[id].reference_datetime || "").slice(11, 19)}`;
      select.append(option);
    });
  }
  drawComparison();
}
// Cambio 10
/* ==================== TEST ==================== */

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

/* ==================== TEST ==================== */
// Fin cambio 10





function drawComparison() {
  //for (const side of ["a", "b"]) {
  //Cambio 11
  // TEST: Validar las horas antes de mostrar las fotografías.
  validateCompareHours();

  for (const side of ["a", "b"]) {
  // Fin cambio 11
    const image = data.images[$("compare-photo-" + side).value],
      img = $("compare-img-" + side),
      button = $("compare-observations-" + side);
    if (button) button.disabled = !image;
    img.hidden = !image;
    if (!image) {
      img.removeAttribute("src");
      text(
        "compare-description-" + side,
        "No hay fotografías listas para esta fecha.",
      );
      continue;
    }
    img.src = image.media_url;
    img.alt = "Fotografía de la obra: " + image.name;
    text(
      "compare-title-" + side,
      fullDateLabel(
        image.reference_date || (image.reference_datetime || "").slice(0, 10),
      ) +
        " · " +
        timeLabel(image.reference_datetime),
    );
    text(
      "compare-description-" + side,
      image.observations?.description ||
        "Fotografía preparada. Análisis de obra pendiente; esta vista permite comparar las imágenes visualmente.",
    );
  }
  updateComparisonSlider();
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
  openDialog("image-dialog", $("compare-observations"));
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
  img.onload = () => {};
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
  else {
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
    text("name", data.project.nombre);
    text("status", "");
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


    /* ==================== TEST ==================== */

    // Habilitar el selector mensual cuando existan meses disponibles.
    $("month-select").disabled = !monthsAvailable.length;

    /* ==================== TEST ==================== */




    if (latest) {
      $("from").value = latest.slice(0, 7) + "-01";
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
$("apply").onclick = applyRange;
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

//$("month-select").onchange = () => changeMonth($("month-select").value);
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

// Preferencia visual local; no modifica registros ni solicita análisis.
(() => {
  const palettes = [
    ["terracota", "Terracota", "#B65D45", "#F5F5F4"],
    ["acero", "Azul acero", "#36566F", "#F2F2F0"],
    ["indigo", "Índigo", "#514B82", "#F5F4F7"],
    ["cobre", "Concreto y cobre", "#B66B45", "#F6F5F2"],
    ["ocre", "Azul y ocre", "#28435F", "#FFFFFF"],
    ["ambar", "Ámbar", "#A97120", "#F5F5F4"],
    ["ciruela", "Ciruela", "#73536D", "#F5F5F4"],
  ];
  const toggle = $("theme-toggle"),
    panel = $("theme-options"),
    list = $("theme-list");
  function darken(hex, f) {
    return (
      "#" +
      hex
        .slice(1)
        .match(/../g)
        .map((v) =>
          Math.round(parseInt(v, 16) * f)
            .toString(16)
            .padStart(2, "0"),
        )
        .join("")
    );
  }
  function apply(id) {
    const p = palettes.find((p) => p[0] === id) || palettes[0];
    const root = document.documentElement;
    // Más oscuro para texto y botones; la tonalidad de referencia se mantiene en las muestras.
    const accent = darken(
      p[2],
      p[0] === "ambar" || p[0] === "cobre" ? 0.86 : 0.95,
    );
    root.style.setProperty("--theme-accent", accent);
    root.style.setProperty("--theme-text", darken(p[2], 0.78));
    root.style.setProperty("--theme-hover", darken(p[2], 0.72));
    root.style.setProperty(
      "--theme-soft",
      (p[0] === "ocre" ? "#C18A32" : p[2]) + "18",
    );
    root.style.setProperty(
      "--theme-secondary",
      p[0] === "ocre" ? "#C18A32" : accent,
    );
    root.style.setProperty("--theme-bg", p[3]);
    list
      .querySelectorAll("button")
      .forEach((b) =>
        b.setAttribute("aria-pressed", String(b.dataset.palette === p[0])),
      );
    try {
      localStorage.setItem("diara-palette", p[0]);
    } catch {}
  }
  function close() {
    panel.hidden = true;
    toggle.setAttribute("aria-expanded", "false");
  }
  for (const p of palettes) {
    const b = document.createElement("button");
    b.type = "button";
    b.dataset.palette = p[0];
    b.setAttribute("aria-pressed", "false");
    const sw = document.createElement("span");
    sw.className = "theme-swatch";
    sw.style.setProperty("--swatch", p[2]);
    sw.setAttribute("aria-hidden", "true");
    b.append(sw, document.createTextNode(p[1]));
    b.onclick = () => {
      apply(p[0]);
      close();
      toggle.focus();
    };
    list.append(b);
  }
  let saved = "terracota";
  try {
    saved = localStorage.getItem("diara-palette") || saved;
  } catch {}
  apply(saved);
  toggle.onclick = () => {
    const open = panel.hidden;
    panel.hidden = !open;
    toggle.setAttribute("aria-expanded", String(open));
    if (open) list.querySelector('[aria-pressed="true"]').focus();
  };
  document.addEventListener("click", (e) => {
    if (!e.target.closest(".theme-control")) close();
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && !panel.hidden) {
      close();
      toggle.focus();
    }
  });
})();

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
$("compare-observations").onclick = compareObservations;

function setComparisonLayout(overlay) {
  document
    .querySelector(".compare-view")
    .classList.toggle("side-by-side", !overlay);
  $("compare-side").setAttribute("aria-pressed", String(!overlay));
  $("compare-overlay").setAttribute("aria-pressed", String(overlay));
  $("compare-slider").hidden = !overlay;
  document.querySelector(".compare-slider-label").hidden = !overlay;
}
$("compare-side").onclick = () => setComparisonLayout(false);
$("compare-overlay").onclick = () => setComparisonLayout(true);
setComparisonLayout(false);

// Agrupar las decisiones de cada momento junto a su fotografía.
const comparePickers = document.querySelectorAll(".compare-pickers>div");
for (const [index, dateId, labelText] of [
  [0, "from", "Momento inicial"],
  [1, "to", "Momento posterior"],
]) {
  const group = comparePickers[index];
  const label = document.querySelector('label[for="' + dateId + '"]');
  label.textContent = labelText;
  group.prepend($(dateId));
  group.prepend(label);
}
$("apply").hidden = true;
document.querySelector(".compare-layout-toggle").id = "compare-layout-toggle";
document.querySelector(".filters").append($("compare-layout-toggle"));
$("compare-layout-toggle").hidden = true;
const previousUpdateModes = updateModes;
updateModes = function () {
  previousUpdateModes();
  $("compare-layout-toggle").hidden = mode !== "range";
  $("range-filter").hidden = true;
  $("latest").hidden = mode === "range";
};
  // Cambio #6
/* ==================== TEST ==================== */

// Actualizar la comparación sin modificar automáticamente
// la fecha seleccionada en el otro calendario.
for (const id of ["from", "to"]) {
  $(id).onchange = () => {
    applyRange();
  };
}

/* ==================== TEST ==================== */


$("comparison").prepend($("range-error"));

// Fechas en la barra común; selección horaria compacta junto a cada foto.
for (const id of ["from", "to"]) {
  const label = document.querySelector('label[for="' + id + '"]');
  $("range-filter").append(label, $(id));
}
const compactUpdateModes = updateModes;
updateModes = function () {
  compactUpdateModes();
  $("range-filter").hidden = mode !== "range";
};
const fullApplyRange = applyRange;
applyRange = function () {
  fullApplyRange();
  for (const side of ["a", "b"]) {
    const select = $("compare-photo-" + side);
    for (const option of select.options) {
      const image = data.images[option.value];
      option.textContent =
        (image.reference_datetime || "").slice(11, 19) || "Hora no disponible";
    }
    select.setAttribute(
      "aria-label",
      side === "a" ? "Hora de la foto inicial" : "Hora de la foto posterior",
    );
    document.querySelector(
      'label[for="compare-photo-' + side + '"]',
    ).textContent = "Hora";
  }
};

// Elegir la toma desde la etiqueta de fecha y hora sobre cada imagen.
for (const side of ["a", "b"]) {
  const select = $("compare-photo-" + side);
  $("compare-label-" + side).replaceWith(select);
  select.classList.add(
    "compare-photo-overlay",
    side === "a" ? "left" : "right",
  );
}
document.querySelector(".compare-pickers").hidden = true;
const hourApplyRange = applyRange;
applyRange = function () {
  hourApplyRange();
  refreshComparePhotoLabels();
};
function refreshComparePhotoLabels() {
  for (const side of ["a", "b"]) {
    const select = $("compare-photo-" + side);
    for (const option of select.options) {
      const image = data.images[option.value];
      const date =
        image.reference_date || (image.reference_datetime || "").slice(0, 10);
      const stamp = new Intl.DateTimeFormat("es-CR", {
        day: "numeric",
        month: "short",
        year: "numeric",
        timeZone: "UTC",
      }).format(new Date(date + "T12:00:00Z"));
      option.textContent = imageStamp(image);
    }
  }
}
// Las etiquetas ahora son selectores y se actualizan sin reconstruir sus opciones.

const comparisonShell = document.createElement("div");
comparisonShell.className = "comparison-shell";
const viewerColumn = document.createElement("div");
viewerColumn.className = "comparison-viewer-column";
const descriptionColumns = document.querySelectorAll(
  ".compare-descriptions>article",
);
const comparisonView = document.querySelector(".compare-view");
comparisonView.before(comparisonShell);
viewerColumn.append(
  comparisonView,
  document.querySelector(".compare-slider-label"),
  $("compare-slider"),
);
comparisonShell.append(
  descriptionColumns[0],
  viewerColumn,
  descriptionColumns[1],
);
document.querySelector(".compare-descriptions").remove();
const layoutBeforeColumns = setComparisonLayout;
setComparisonLayout = function (overlay) {
  layoutBeforeColumns(overlay);
  comparisonShell.classList.toggle("overlay-layout", overlay);
};
setComparisonLayout(
  $("compare-overlay").getAttribute("aria-pressed") === "true",
);

$("compare-observations").hidden = true;
for (const [side, label] of [
  ["a", "Ver observaciones de la foto inicial"],
  ["b", "Ver observaciones de la foto posterior"],
]) {
  const b = document.createElement("button");
  b.type = "button";
  b.className = "individual-observations";
  b.id = "compare-observations-" + side;
  b.textContent = label;
  b.setAttribute("aria-haspopup", "dialog");
  b.onclick = () => {
    compareObservations(side);
    $("image-dialog").returnFocus = b;
  };
  $("compare-description-" + side).after(b);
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
setComparisonLayout(true);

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

const layoutWithExpand = setComparisonLayout;
setComparisonLayout = function (overlay) {
  layoutWithExpand(overlay);
  expandCompare.hidden = !overlay;
};
expandCompare.hidden =
  $("compare-overlay").getAttribute("aria-pressed") !== "true";

const titlesBeforeIcons = drawComparison;
drawComparison = function () {
  titlesBeforeIcons();
  for (const side of ["a", "b"]) {
    const title = $("compare-title-" + side);
    const icon = document.createElement("span");
    icon.className = "date-title-icon";
    icon.setAttribute("aria-hidden", "true");
    icon.innerHTML =
      '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="#596474" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><rect x="4" y="5" width="16" height="16" rx="2"/><path d="M8 3v4m8-4v4M4 10h16"/></svg>';
    title.prepend(icon);
  }
};
$("compare-photo-a").onchange = drawComparison;
$("compare-photo-b").onchange = drawComparison;

// Fecha y hora del carrusel sobre la fotografía, con selección directa de toma.
const carouselTime = document.createElement("select");
carouselTime.id = "carousel-photo-time";
carouselTime.setAttribute(
  "aria-label",
  "Fecha y hora de la fotografía del carrusel",
);
document.querySelector(".photo-viewer").append(carouselTime);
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
  host.append(mainPhotoViewer);
  text("expanded-title", "Fotografía ampliada");
  openDialog("expanded-dialog", $("expand-image"));
};
$("expanded-dialog").addEventListener("close", () => {
  stop();
  if (mainViewerPlaceholder) {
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
const modeGroup = filterGroup("Modo de consulta", "mode-filter-group");
filtersHost.prepend(modeGroup);
modeGroup.append(document.querySelector(".segment"));
const datesGroup = filterGroup("Fecha de consulta", "date-filter-group");
modeGroup.after(datesGroup);
datesGroup.append($("day-filter"), $("month-filter"), $("range-filter"));
const viewGroup = filterGroup("Modo de visualización", "view-filter-group");
datesGroup.after(viewGroup);
viewGroup.append($("compare-layout-toggle"));
viewGroup.hidden = true;
const groupedUpdateModes = updateModes;
updateModes = function () {
  groupedUpdateModes();
  viewGroup.hidden = mode !== "range";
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
    tags = $("ux-tags"),
    warning = $("ux-warning");
  const findings = $("findings-title"),
    description = $("description");
  const aiPanel = document.createElement("section");
  aiPanel.className = "ux-ai-panel";
  findings.before(aiPanel);
  aiPanel.append(findings, description, tags);
  const originalParent = aiPanel.parentNode;
  // En los otros modos se conservan los elementos y su presentación previa.
  function syncMode() {
    const daily = mode === "day";
    document.body.classList.toggle("ux-day", daily);
    gallery.hidden = !daily;
    metrics.hidden = !daily;
    warning.hidden = !daily;
    tags.hidden = !daily;
    if (daily && findings.parentNode !== aiPanel) {
      metrics.after(aiPanel);
      aiPanel.append(findings, description, tags);
    }
    if (!daily && findings.parentNode === aiPanel) {
      aiPanel.before(findings, description, tags);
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
    button.setAttribute(
      "aria-label",
      `Fotografía ${index + 1}: ${timeLabel(image.reference_datetime)}`,
    );
    button.setAttribute("aria-pressed", String(index === position));
    button.disabled = loading;
    const img = document.createElement("img");
    img.src = image.media_url;
    img.alt = image.name || `Fotografía ${index + 1}`;
    img.loading = "lazy";
    button.append(img);
    if (large) {
      const label = document.createElement("span");
      label.textContent = timeLabel(image.reference_datetime);
      button.append(label);
    }
    button.onclick = () => {
      stop();
      position = index;
      if (large) $("ux-gallery-dialog").close();
      draw();
    };
    return button;
  }
  let lastKey = "";
  function gallerySync() {
    if (mode !== "day" && mode !== "month") return; /* DIARA_MENSUAL_GALERIA */
    const key = JSON.stringify(ids);
    if (key !== lastKey || thumbs.children.length !== ids.length) {
      thumbs.replaceChildren();
      ids.forEach((id, i) => {
        const b = thumbnail(id, i);
        if (b) thumbs.append(b);
      });
      lastKey = key;
    }
    Array.from(thumbs.children).forEach((b, i) => {
      b.setAttribute("aria-pressed", String(i === position));
      b.disabled = loading;
    });
    const selected = thumbs.children[position];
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
    text("ux-gallery-count", `(${ids.length} fotos)`);
    $("ux-open-gallery").disabled = loading || !ids.length;
  }
  slider.oninput = () => {
    if (loading) return;
    stop();
    position = Number(slider.value);
    draw();
  };
  $("ux-open-gallery").onclick = () => {
    const grid = $("ux-gallery-grid");
    grid.replaceChildren();
    ids.forEach((id, i) => {
      const b = thumbnail(id, i, true);
      if (b) grid.append(b);
    });
    openDialog("ux-gallery-dialog", $("ux-open-gallery"));
  };
  function summarySync() {
    if (mode !== "day" || !applied || applied.mode !== "day") return;
    const day = data?.days?.[$("day").value];
    const obs = ids
      .map((id) => data?.images?.[id]?.observations)
      .filter(Boolean);
    text("ux-metric-photos", obs.length);
    const people = obs
      .map((o) => o.people_visible)
      .filter((n) => typeof n === "number" && Number.isFinite(n));
    text(
      "ux-metric-people",
      people.length
        ? `${Math.min(...people)} – ${Math.max(...people)}`
        : obs.length
          ? "No determinable"
          : "Análisis pendiente",
    );
    const machinery = [
      ...new Set(
        obs.flatMap((o) =>
          (o.machinery || []).map((m) => m.type).filter(Boolean),
        ),
      ),
    ];
    text(
      "ux-metric-machinery",
      machinery.length
        ? machinery.join(", ")
        : obs.length
          ? "Sin identificación en la muestra"
          : "Análisis pendiente",
    );
    tags.replaceChildren();
    const labels = [
      ...new Set(
        obs.flatMap((o) =>
          ["construction_elements", "visible_materials"].flatMap((k) =>
            (o[k] || [])
              .filter((v) => v.certainty !== "not_determinable")
              .map((v) => v.label)
              .filter(Boolean),
          ),
        ),
      ),
    ];
    labels.forEach((label) => {
      const el = document.createElement("span");
      el.className = "ux-tag";
      el.textContent = label;
      tags.append(el);
    });
    tags.hidden = !labels.length;
    findings.textContent = "Observaciones de la IA";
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
      if (label === "Equipos identificados por el modelo:" && machinery.length)
        continue;
      clean += label + body;
    }
    // Si no hay una separación fiable, se mantiene el texto completo en Cobertura y alcance.
    if (clean.trim()) description.textContent = clean.trim();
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
  const icon = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  icon.setAttribute("viewBox", "0 0 24 24");
  icon.setAttribute("width", "20");
  icon.setAttribute("height", "20");
  icon.setAttribute("aria-hidden", "true");
  icon.innerHTML =
    '<rect x="3" y="5" width="18" height="16" rx="2" fill="none" stroke="currentColor" stroke-width="1.8"/><path d="M7 3v4M17 3v4M3 10h18" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/>';
  trigger.append(label, icon);
  input.after(trigger);
  const dialog = document.createElement("dialog");
  dialog.id = "diara-calendar-dialog";
  dialog.setAttribute("aria-labelledby", "diara-cal-title");
  dialog.innerHTML =
    '<div class="diara-cal-head"><h2 id="diara-cal-title">Fecha de consulta</h2><button type="button" id="diara-cal-close" aria-label="Cerrar calendario">✕</button></div><div class="diara-cal-month"><button type="button" id="diara-cal-prev" aria-label="Mes anterior">‹</button><strong id="diara-cal-month-label" aria-live="polite"></strong><button type="button" id="diara-cal-next" aria-label="Mes siguiente">›</button></div><div class="diara-cal-grid" id="diara-cal-grid"></div><p class="diara-cal-note">Solo se pueden seleccionar días con fotografías listas después de la limpieza. Los demás días están deshabilitados.</p>';
  document.body.append(dialog);
 // ---------------- Cambio TEST ----------------- //

  /* ==================== TEST ==================== */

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

    /* ==================== Cambio 8 ==================== */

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

    /* ==================== Fin Cambio 8 ==================== */

    return days;
  }

  /* ==================== TEST ==================== */
// ---------------- TEST ----------------- //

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
      //if (dialog.open) dialog.close();
            // Cerrar el calendario diario al abandonar su modalidad.
      if (dialog.open && activeTrigger === trigger) {
        dialog.close();
      }

    }
    //trigger.hidden = !daily;
        // Cerrar el calendario del comparador al abandonar esa modalidad.
    if (
      dialog.open &&
      activeTrigger !== trigger &&
      mode !== "range"
    ) {
      dialog.close();
    }

    trigger.hidden = !daily;
    label.textContent = input.value
      ? fullDateLabel(input.value)
      : "Seleccionar fecha";
    trigger.setAttribute(
      "aria-label",
      "Cambiar fecha de consulta: " + label.textContent,
    );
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

      // ------------------ Cambio TEST ----------------- //
      /* ==================== TEST ==================== */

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

      /* ==================== TEST ==================== */
// ------------------ Cambio TEST ----------------- //

      grid.append(b);
    }
  }

/* --- Apertura y posicionamiento del calendario de consulta --- */

// Cambio #4
  /* ==================== TEST ==================== */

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

  /* ==========Fin Cambio #4 ============= */

/* ---------------- TESTING ---------------- */

  $("diara-cal-close").onclick = () => dialog.close();
  $("diara-cal-prev").onclick = () => {
    month = shift(-1);
    paint();
  };
  $("diara-cal-next").onclick = () => {
    month = shift(1);
    paint();
  };
  // Cambio 5
  /* ==================== TEST ==================== */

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

  /* ==================== TEST ==================== */

  // FIN Cambio 5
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
  const reading = document.querySelector("#content .reading"),
    viewer = document.querySelector(".photo-viewer");
  const ai = document.querySelector(".ux-ai-panel"),
    metrics = $("ux-metrics"),
    tags = $("ux-tags"),
    filter = $("day-filter"),
    hour = $("carousel-photo-time"),
    modeGroup = document.querySelector(".mode-filter-group");
  if (
    !reading ||
    !viewer ||
    !ai ||
    !metrics ||
    !tags ||
    !filter ||
    !hour ||
    !modeGroup ||
    !$("diara-calendar-trigger")
  ) {
    console.warn("dIAra: no se encontro el frontend esperado.");
    return;
  }
  const toolbar = document.createElement("div");
  toolbar.className = "diara-photo-toolbar";
  toolbar.hidden = true;
  const explore = document.createElement("span");
  explore.className = "diara-explore";
  explore.textContent = "Explora las fotografías";
  explore.hidden = true;
  modeGroup.prepend(explore);
  const dateSlot = document.createElement("div");
  dateSlot.id = "diara-date-left-slot";
  explore.after(dateSlot);
  const kicker = document.createElement("p");
  kicker.className = "diara-kicker";
  kicker.textContent = "RESUMEN DIARIO";
  const action = document.createElement("button");
  action.type = "button";
  action.className = "diara-evidence-open";
  action.textContent = "Ver observaciones y evidencias →";
  action.setAttribute("aria-haspopup", "dialog");
  const equipment = document.createElement("button");
  equipment.type = "button";
  equipment.className = "diara-evidence-link";
  equipment.textContent = "Consultar evidencias";
  equipment.setAttribute("aria-haspopup", "dialog");
  const dialog = document.createElement("dialog");
  dialog.id = "diara-evidence-dialog";
  dialog.setAttribute("aria-label", "Observaciones y evidencias del día");
  const head = document.createElement("div");
  head.className = "diara-evidence-head";
  const heading = document.createElement("h2");
  heading.textContent = "Observaciones y evidencias";
  const close = document.createElement("button");
  close.type = "button";
  close.textContent = "✕";
  close.setAttribute("aria-label", "Cerrar");
  head.append(heading, close);
  const host = document.createElement("div");
  dialog.append(head, host);
  document.body.append(dialog);
  close.onclick = () => dialog.close();
  let returnFocus = null;
  dialog.addEventListener("close", () => returnFocus?.focus());
  function evidence(button) {
    stop();
    returnFocus = button;
    host.replaceChildren();
    paragraph(host, applied?.title || "Fecha no disponible", "note");
    paragraph(host, applied?.summary || "No hay resumen disponible.");
    section(host, "Equipos identificados por el modelo", [
      $("ux-metric-machinery").textContent || "No disponible",
    ]);
    section(
      host,
      "Elementos y materiales identificados por el modelo",
      Array.from(tags.children).map((n) => n.textContent),
    );
    paragraph(
      host,
      "Las identificaciones son automáticas y están sujetas a revisión. Seleccioná una fotografía para consultar las observaciones, evidencias y limitaciones de esa toma.",
      "note",
    );
    const list = document.createElement("div");
    list.className = "diara-evidence-list";
    ids.forEach((id, index) => {
      const image = data?.images?.[id];
      if (!image) return;
      const b = document.createElement("button");
      b.type = "button";
      const im = document.createElement("img");
      im.src = image.media_url;
      im.alt = image.name || "Fotografía de la obra";
      const label = document.createElement("span");
      label.textContent = timeLabel(image.reference_datetime);
      b.append(im, label);
      b.onclick = () => {
        returnFocus = null;
        dialog.close();
        position = index;
        draw();
        $("observations").click();
      };
      list.append(b);
    });
    host.append(list);
    dialog.showModal();
    close.focus();
  }
  action.onclick = () => evidence(action);
  equipment.onclick = () => evidence(equipment);
  function restore() {
    if (metrics.parentNode === ai) ai.before(metrics);
    if (hour.parentNode === toolbar) viewer.append(hour);
    toolbar.remove();
    kicker.remove();
    action.remove();
    equipment.remove();
    ai.classList.remove("diara-citizen-card");
    explore.hidden = true;
  }
  function sync() {
    if (mode !== "day") {
      restore();
      return;
    }
    explore.hidden = false;
    ai.classList.add("diara-citizen-card");
    if (toolbar.parentNode !== viewer) viewer.append(toolbar);
    toolbar.hidden = false;
    if (filter.parentNode !== dateSlot) dateSlot.append(filter);
    if (hour.parentNode !== toolbar) toolbar.append(hour);
    if (kicker.parentNode !== ai) ai.prepend(kicker);
    ai.append(metrics, action);
    $("ux-metric-machinery").after(equipment);
    const title = metrics.querySelector("h3");
    if (title) title.textContent = "Sobre la muestra";
    $("findings-title").textContent = analyzedPhotos(ids).length
      ? "Qué se observó este día"
      : "Análisis de obra pendiente";
    // El resumen original queda accesible íntegro en el diálogo y en cobertura.
    // Se usa la síntesis estructurada anterior, sin generar afirmaciones nuevas.
    action.disabled = !applied || applied.mode !== "day";
    equipment.disabled = action.disabled;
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
  const group = document.querySelector(".mode-filter-group");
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
  card.className = "diara-month-card";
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
      document.getElementById("period"),
      reading.querySelector(".summary-tags"),
      document.getElementById("findings-title"),
      document.getElementById("description"),
    ]) {
      if (!node || node.parentNode === card) continue;
      const anchor = document.createComment("ubicacion original mensual");
      node.before(anchor);
      moved.push([node, anchor]);
      card.append(node);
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
/* ==================== TEST ==================== */

/* --- Selector mensual desplegable con navegación por años --- */
(() => {
  // Referencias a los elementos definidos en index.html.
  const trigger = $("month-select");
  const dialog = $("diara-month-dialog");

  if (!trigger || !dialog) return;

/* ==================== TEST ==================== */
  let year;

  // Sincronizar el botón con el período seleccionado.
  function sync() {
    $("month-select-label").textContent = selectedMonth
      ? monthLabel(selectedMonth)
      : "Seleccionar mes";

    trigger.disabled = !monthsAvailable.length;

    if (mode !== "month" && dialog.open) {
      dialog.close();
    }
  }
/* ==================== TEST ==================== */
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
// --------------------- TESTing  -------------------------- //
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
// --------------------- TESTing  -------------------------- //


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
  // Preserve the real select elements and all existing change handlers.
  for (const node of [from, to]) {
    const label = document.querySelector('label[for="' + node.id + '"]');
    const wrap = document.createElement("div");
    wrap.className = "diara-compare-date";
    node.before(wrap);
    if (label) wrap.append(label);
    wrap.append(node);
  }
  const duration = document.createElement("span");
  duration.id = "diara-compare-duration";
  duration.setAttribute("aria-live", "polite");
  range.append(duration);
  function sync() {
    const active = typeof mode !== "undefined" && mode === "range";
    document.body.classList.toggle("diara-range-active", active);
    if (!active) return;
    //Cambio 12
    /* ==================== TEST ==================== */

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

    /* ==================== TEST ==================== */
    // Fin cambio 12
    for (const side of ["a", "b"]) {
      const select = get("compare-photo-" + side);
      if (!select) continue;
      for (const option of select.options) {
        const img =
          typeof data !== "undefined" ? data?.images?.[option.value] : null;
        if (img) {
          const time = timeLabel(img.reference_datetime);
          if (option.textContent !== time) option.textContent = time;
        }
      }
    }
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
  // Cambio 13
  /* ==================== TEST ==================== */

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

  /* ==================== TEST ==================== */
  // FIN Cambio 13
})();
/* DIARA_COMPARACION_REPARADA_FIN */
