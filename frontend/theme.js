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
  const toggle = document.getElementById("theme-toggle"),
    panel = document.getElementById("theme-options"),
    list = document.getElementById("theme-list");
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
    const p = palettes.find((p) => p[0] === id) || palettes[1];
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
  let saved = "acero";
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