(() => {
  // Filtrar las tarjetas existentes sin duplicar su contenido en JavaScript.
  const search = document.getElementById('catalog-search');
  const sector = document.getElementById('catalog-sector');
  const cards = [...document.querySelectorAll('#catalog-projects .catalog-project')];
  const count = document.getElementById('catalog-count');
  const empty = document.getElementById('catalog-empty');
  const normalize = (value) => value.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLocaleLowerCase('es');

  // Construir los sectores a partir de las tarjetas disponibles.
  for (const name of [...new Set(cards.map(card => card.dataset.sector).filter(Boolean))].sort((a, b) => a.localeCompare(b, 'es'))) {
    sector.add(new Option(name, name));
  }

  function filterProjects() {
    const query = normalize(search.value.trim());
    let visible = 0;
    for (const card of cards) {
      const text = normalize(`${card.querySelector('h2').textContent} ${card.dataset.institution || ''}`);
      const matches = text.includes(query) && (!sector.value || card.dataset.sector === sector.value);
      card.hidden = !matches;
      if (matches) visible++;
    }
    count.textContent = `${visible} ${visible === 1 ? 'proyecto disponible' : 'proyectos disponibles'}`;
    empty.hidden = visible !== 0;
  }
  search.addEventListener('input', filterProjects);
  sector.addEventListener('change', filterProjects);
  filterProjects();
})();
