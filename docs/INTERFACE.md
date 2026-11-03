# Interfaz de consulta por período

Implementación local basada en DIARA_CAMBIOS_INTERFAZ_CODEX.md y DIARA_VISOR_UNICO.html aportados por la usuaria. Se adaptaron la organización y las interacciones, sin copiar cifras, ilustraciones ni descripciones de la demo.

Las preferencias expresadas después del documento prevalecen: conservar el azul y el estilo anterior, hacerlo más minimalista y reducir el espacio entre elementos. El verde y la composición amplia del HTML de referencia se descartaron. No se modificaron los análisis ni se hicieron llamadas nuevas a Gemini para este cambio.

## Comportamiento

- Un único resumen de período y carrusel. Inicio: último día analizado elegible, con fecha explícita.
- Día: fotografías válidas del mismo día ordenadas por hora. Una fecha vacía permanece vacía, sin sustitución silenciosa.
- Mes: timeline conectado con selección indicada también por texto y conteo de días únicos analizados. Fotos representativas y resumen mensual persistido.
- Rango inclusivo: consolidación local de resultados diarios mediante GET /api/range?from=YYYY-MM-DD&to=YYYY-MM-DD. No compara extremos ni ejecuta IA. Un rango inválido conserva el resultado anterior y muestra el error junto al control.
- La carga del intervalo usa cancelación y un identificador de solicitud; cambiar rápido de filtro descarta respuestas obsoletas. Se detiene la reproducción al cambiar de período y nunca empieza sola.
- Volver al último registro restablece modo diario, fecha, resumen y fotos.
- Observaciones de esta imagen abre la foto visible y su análisis con procedencia, incertidumbre y limitaciones. El diálogo nativo admite Escape, foco contenido y retorno al botón de origen.
- Detalles contiene información contractual y plazos; todavía no hay fuentes oficiales incorporadas y se indica sin datos inventados.
- Comentario desplegable al final, sin nombre/correo. Envío simulado, sin almacenamiento ni transmisión.

La vista normal conserva la restricción de análisis aprobados. /?preview=1 mantiene el aviso de resultados pendientes y no cambia sus aprobaciones. Con los datos actuales: 35 fotos válidas, 9 días de abril/mayo/junio, una solicitud interrumpida pendiente.

## Verificación

32 pruebas locales pasaron, incluidas fechas inválidas, intervalo entre meses, extremos inclusivos, días sin datos y separación de días pendientes frente a analizados. En navegador se comprobó inicio en el 30 de junio de 2026, un solo visor/resumen, conteos mensuales de 3 días, rango de 17 de abril a 1 de mayo (4 días y 15 fotos analizadas), conservación del resultado ante rango invertido, fecha sin fotos, retorno al último registro, cambio rápido de filtro, foto correspondiente en el diálogo, Escape y foco de retorno, comentario simulado y ausencia de errores de consola. Se inspeccionaron escritorio (1280 px) y vista móvil (483 px) sin desbordamiento de página. El timeline admite desplazamiento horizontal dentro de su contenedor.

No se desplegó ni publicó la plataforma. Las observaciones pendientes requieren revisión humana y los datos oficiales de contratación siguen pendientes de incorporación.


## Selector mensual y acabado visual

Por solicitud posterior de la usuaria, el timeline se sustituyó por un selector nativo etiquetado Mes, con flechas anterior/siguiente. No hay navegación circular: las flechas se deshabilitan en los extremos. Se muestran días analizados reales junto al control, se conserva elección directa y funciona con teclado. Verificación en navegador: junio como último mes sin flecha siguiente; paso a mayo; abril sin flecha anterior; selección directa de junio y ausencia de desbordamiento en vista de 483 px.

Referencias públicas consultadas: [dashboards de Figma](https://www.figma.com/templates/dashboard-designs/) y [jerarquía visual de Figma](https://www.figma.com/resource-library/what-is-visual-hierarchy/). Se eligieron superficies claras, azul como acento, jerarquía tipográfica, contraste entre controles activos e inactivos y sombras discretas. Son decisiones adaptadas al proyecto, no una copia de un archivo privado de Figma ni una afirmación de que se aplicaron todas las tendencias del momento. Se conserva densidad compacta y no se añaden gráficos o cifras decorativas.

No se hicieron nuevas inferencias ni se alteraron datos del proyecto.


## Ajuste de legibilidad

Tras revisar la captura en pantalla amplia, la usuaria indicó que texto y controles se veían pequeños. Se mantuvo la densidad de separación y se aumentó el ancho máximo a 1320 px, el resumen a 17 px en escritorio y 16 px en móvil, las etiquetas secundarias a 13–14 px y los controles principales a 42–44 px. Se reforzó el contraste del texto. No se alteraron datos ni análisis.


La usuaria confirmó después que la vista pequeña tenía aproximadamente 75 % de zoom. Se ajustó a una escala intermedia para 100 %: resumen de 16 px, títulos de 24–25 px y ancho máximo de 1200 px. En móvil se mantienen controles de al menos 44 px. No se modifica el zoom del navegador.


## Simplificación de lectura

Se retiró la frase que repetía la fecha debajo de los filtros. La cobertura visible se resume a fotos analizadas en día, días analizados en mes y días/fotos en rango. Las cifras completas de selección, calendario e imágenes de la vista, el estado y las limitaciones permanecen en Cobertura y alcance. Los controles y el contador están superpuestos en la parte superior de la fotografía, con fondo de alto contraste y foco de teclado. Se verificó avance de 1/4 a 2/4 y conservación de la cobertura completa en el desplegable. No se modificó el análisis ni se llamó a Gemini.


Por preferencia posterior de la usuaria se restauraron los controles bajo la fotografía y se retiró el aviso superior de vista de prueba. Los estados pendientes siguen en Cobertura y alcance y en las observaciones individuales. No se modificó la elegibilidad ni se aprobaron resultados.


Las aclaraciones generales sobre presencia, operación, avance y conteos únicos se muestran en Cobertura y alcance en lugar de repetirse en el párrafo principal. Este ajuste es de presentación: conserva los textos originales en el JSON y no modifica dudas específicas, evidencias ni interpretaciones de procesos.


## Propuesta editorial con contraste

A petición de la usuaria se probó un cambio visual más evidente: encabezado azul oscuro, filtro activo y reproducción en azul, tipografía de títulos con más carácter y panel de resumen diferenciado. La foto permanece sin alteraciones y los controles debajo. Las etiquetas de personas y equipos se destacan dentro del mismo párrafo, conservando literalmente su contenido. Se verificaron ausencia de errores de consola y adaptación a escritorio y vista de 483 px sin desbordamiento. No hubo llamadas a Gemini.


## Paleta clara con acento amarillo

La usuaria prefirió la base clara anterior frente a la cabecera azul oscura y aportó tres referencias de paletas. Se probó una adaptación visual de la segunda: azul #3769bb, amarillo #f3c64b, marfil #faf8f3 y grafito #273440. Se conservó el énfasis tipográfico de personas/equipos. El amarillo se limita al indicador de título, reproducción y estado de muestra parcial; cabecera clara y controles bajo la foto. Los tonos se eligieron según la referencia visual, sin asumir exactitud de los códigos impresos en la imagen. No se modificaron los análisis.


Se retiraron amarillo y marfil según nueva preferencia de la usuaria. El selector de modo recupera la selección blanca con sombra tenue sobre fondo gris suave. Muestra parcial y el conteo de cobertura se alinean en una fila con envoltura en pantallas estrechas. Se mantiene azul discreto y fondo neutro, sin volver a verde.


Se probó por solicitud de la usuaria una paleta ciruela #75558b, lavanda clara #f1edf5, fondo gris perla #f7f8fa y grafito #30343b. Se conservan controles blancos, selección blanca y estructura; el acento cambia en enlaces, hover, etiquetas y texto destacado. Sin inferencia nueva ni alteración de los resultados.


La usuaria descartó la prueba ciruela. Se restauró la paleta azul discreta anterior, con fondo neutro, controles blancos, hover suave y destacados del resumen.


## Contraste: hallazgos de Silktide

Se corrigieron cinco textos secundarios y el borde de los campos de fecha sin alterar paleta ni tamaños. Mediciones con colores computados de la página: Prototipo local 5,54:1; subtítulo 5,35:1; pie de foto 5,78:1; Resumen diario 5,86:1; pie de página 5,35:1. Borde de Fecha respecto al área adyacente: 3,12:1. Superan respectivamente 4,5:1 y 3:1. Esto comprueba estos pares de colores, no constituye una auditoría completa ni certificación WCAG. Se recomienda volver a ejecutar Silktide en el navegador de la usuaria.


La usuaria aportó después una referencia nueva de carrusel: flechas circulares laterales, reproducción inferior izquierda y contador inferior derecho sobre la imagen. Se aplicó con superficies oscuras semitransparentes, hover/foco visibles, controles táctiles y botón de observaciones bajo la imagen. Se conserva la fotografía completa sin recorte y la identificación de cada toma; las observaciones mantienen su diálogo existente. Se probó avance a 2/4 y correspondencia del análisis con la segunda foto.


El carrusel incluye Ampliar imagen en la esquina inferior derecha. Abre la toma completa en un diálogo amplio con object-fit:contain, nombre/fecha de referencia y cierre por botón o Escape. La reproducción se pausa y la posición se conserva; el foco vuelve al control de ampliar. Se verificó apertura de la segunda foto, cierre con Escape y permanencia en 2/4. Se usa la copia cacheada; sin llamadas de IA ni lectura adicional de Drive.

## Estilo terracota aprobado (12 de octubre de 2026)
Se adopta la referencia aprobada: fondo neutro claro, acentos terracota, filtros con selección sólida, etiquetas en línea, separación entre fotografía y resumen, título de hallazgos adaptado al período e iconos decorativos. Se conservan los datos reales, controles sobre la fotografía y ampliación. El formulario queda visible y mantiene la indicación de envío simulado. Verificación en navegador: cambio de fotografía, apertura/cierre de ampliación y cambio de día a mes correctos.


Corrección de fidelidad a la referencia: fondo gris neutro #f6f6f6, bordes y divisores #e5e7eb, sombras suaves en tarjetas; terracota limitado a acentos. Comentarios simplificados a título, campo y botón en línea, con aviso breve de simulación. Captura verificada: data/INTERFAZ_TERRACOTA_AJUSTADA.png.


Selector de paletas: botón discreto junto a Prototipo local, siete opciones de referencia, selección indicada con marca y aria-pressed. Preferencia guardada en localStorage diara-palette; cierre al elegir, fuera del panel o con Escape. Filtros agrupados en cápsula. Los bordes y divisores se conservan neutros; los acentos y fondos de etiquetas varían. Algunos tonos se oscurecen para facilitar la lectura.


Prueba compacta en escritorio: reducción leve de espacios y títulos, columnas más equilibradas y altura máxima del visor según ventana. Se mantiene object-fit contain, el encuadre completo, paletas y funciones. Vista local comprobada desde inicio: carrusel completo dentro de una ventana de 676 píxeles de alto. Estilos móviles conservados. ZIP estático actualizado.

