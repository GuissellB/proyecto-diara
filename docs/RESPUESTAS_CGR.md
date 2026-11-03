# **Preguntas para la Contraloría General de la República**

## Proyecto dIAra – Consultas de los equipos

### **Grupo 1**

1. **Metadatos:** ¿Qué información genera Apps Script, dónde se almacena y cómo se relaciona cada fotografía con su proyecto y cámara? ¿La fecha registrada corresponde a la captura o a la recepción?

**R/** cada foto se asocia a su cámara y proyecto por carpeta y nombre de archivo, hasta ahora cada proyecto solo tiene una cámara. El nombre de la imagen lleva la fecha registrada de la captura. Apps Script funciona como un comunicador o puente entre la cámara y Google Drive: la cámara envía la imagen vía WiFi a Apps Script, que la recibe y la dirige a Drive, generándose allí mismo la información del metadato.

2. **Captura y almacenamiento:** ¿Cómo llegan las fotografías desde la ESP32-CAM hasta Google Drive? ¿Qué frecuencia de captura utilizan y por qué varía la cantidad diaria de imágenes?

**R/** Las fotografías llegan desde la ESP32-CAM a través de una conexión WiFi hacia el Apps Script, el cual actúa como intermediario para recibirlas y almacenarlas en Google Drive. La frecuencia depende de la programación de la ESP32, según el proyecto y su volumen, por lo que no hay un criterio estándar para la frecuencia.

3. **Selección de imágenes:** ¿Se analizan todas las fotografías capturadas o se aplica algún criterio de selección?

**R/** Se analiza una muestra sin un criterio estándar de selección.

4. **Procesamiento con Gemini:** ¿Podrían compartir el prompt utilizado, la estructura JSON de las respuestas y algún ejemplo de los resultados? ¿Las imágenes se procesan individualmente o por grupos?

**R/** Se comparte el prompt pero se espera que generen el propio. Las imágenes se procesan individualmente.

5. **Almacenamiento de resultados:** ¿Dónde se guardan los resultados del análisis, cómo se vinculan con las fotografías y cómo se incorporan a dIAra? ¿Existe algún proceso de revisión o corrección?

**R/** Se almacenan en JSON en un repositorio diferente y se incorporar en el visualizador directamente (no hay automatización). No existe un proceso de revisión y corrección.

6. **Seguimiento de errores:** ¿Cómo identifican las imágenes que ya fueron analizadas y aquellas cuyo procesamiento está pendiente o presentó errores?

**R/** las imágenes se procesan según día (tampoco es automatico) y no se tiene procesamiento pendiente o con error porque no es automático.

7. **Acceso al código:** ¿Sería posible revisar el código de Apps Script? ¿Qué componentes pueden modificarse y quién administra cada uno?

**R/** Sí, es posible revisarlo. Incluye funciones como doPost(e) para la recepción de imágenes vía HTTP POST y doGet(e) para pruebas de conectividad. Los componentes modificables clave son el identificador de la carpeta principal (FOLDER\_ID), la gestión de zonas horarias y la estructura de almacenamiento por carpetas diarias y nombres con marcas de tiempo. Su administración se realiza a través de la cuenta de Google Workspace del equipo responsable.

8. **Presupuesto e infraestructura:** ¿Existe presupuesto para servicios de inteligencia artificial y almacenamiento? ¿Qué cuentas o servicios institucionales podrían aprovecharse?

**R/** las cuentas individuales tienen una licencia pro pero no hay más presupuesto, ni hay estimaciones para solicitarlo (nos ayudan con eso?)

9. **Información geográfica:** ¿Existe un registro con los nombres y coordenadas de los proyectos, vinculado con sus respectivas carpetas de Drive?  
   **R/** No

### **Grupo 2**

1. ¿Qué protocolo utiliza actualmente la Contraloría para validar las imágenes o alertas cuando la inteligencia artificial detecta períodos prolongados de inactividad en una obra?  
   **R/** No hay

### **Grupo 3**

1. ¿Cómo podemos diferenciar la actividad detectada mediante inteligencia artificial del avance físico real de una obra?

**R/** Solo con un ingeniero. Nuestra hipotesis es usar también los cronogramas de la obra pero no han estado actualizados ni disponibles.

2. ¿Han considerado incorporar información contractual, como cronogramas, presupuestos y fechas de entrega, para complementar el análisis de imágenes? 

**R/** Si pero no los tenemos

3. ¿Existe la posibilidad de establecer alianzas para incorporar recursos visuales complementarios, como videos timelapse, imágenes de drones o cámaras de punto de vista (POV), que resulten útiles para auditores y ciudadanos?  
   **R/** Disponibilidad hay, recursos monetarios para hacerlo no.

### **Grupo 4**

1. **Propósito de dIAra:** Cuando diseñaron la plataforma, ¿qué pregunta principal buscaban que la ciudadanía pudiera responder: si una obra avanza según lo previsto o qué está ocurriendo físicamente en el sitio?

**R/** Que dirían uds como ciudadanos?

2. **Disponibilidad de cronogramas:** ¿Existen cronogramas oficiales en formatos consultables que puedan vincularse con las obras monitoreadas para comparar el avance observado con el planificado? 

**R/** Existen sí, disponibles para el prototipo no.

3. **Continuidad del monitoreo:** Las últimas imágenes disponibles de la Escuela de Limoncito corresponden al 17 de abril. ¿Esto significa que la obra finalizó o que las cámaras dejaron de funcionar? ¿Existe algún mecanismo para identificar e informar estas interrupciones?

**R/** Ya se retiró la cámara. La obra no ha finalizado pero ya terminamos ahí. No existe ese mecanismo (nos ayudan con uno?).

4. **Privacidad:** ¿Qué lineamientos de protección de datos personales se aplican cuando las cámaras capturan trabajadores o vecinos? ¿Sería conveniente implementar mecanismos automáticos para difuminar sus rostros antes de publicar las imágenes?

**R/** Los datos que se deben proteger según la normativa son los personales, este prototipo no recopila datos personales, no se puede identificar personas. Puede ser conveniente pero con la calidad de la imagen no es necesario.

5. **Evaluación del éxito:** ¿Qué indicadores consideran prioritarios para evaluar el funcionamiento de dIAra: consultas ciudadanas, detección de retrasos, oportunidad de los reportes u otros resultados?   
   **R/** Todos esos.

### **Grupo 5**

1. **Empresas ejecutoras:** ¿Cómo es la relación de la Contraloría con las empresas responsables de ejecutar las obras? ¿Sería viable habilitarles un perfil en dIAra para aportar información que pueda contrastarse con los análisis automatizados y los registros de auditoría?

**R/** Ha sido buena. Ellos tienen acceso a las imagenes, pero podrían tener un perfil propio pero debe tener una finalidad única para hacerle un perfil diferenciado.

2. **Herramientas de fiscalización:** ¿Qué sistemas, herramientas o fuentes de información utilizan actualmente los auditores que podrían integrarse con dIAra para complementar el seguimiento de las obras?

**R/** No hemos logrado ninguna al día de hoy pero piensen en SICOP, ePROERI, Banco de Proyectos de Inversión, CFIA.

3. **Capacidad de fiscalización:** ¿Cuántos proyectos supervisa normalmente un auditor y cuántos auditores participan en estos procesos?  
   **R/** La CGR no supervisa proyectos individuales. Por ejemplo, fiscaliza los recursos orientados a PROERI (sugiero investigar esto) que son 502 proyectos, los cuales visitamos y recabamos información, esto es costoso por eso analizamos alternativas como esta. La CGR realiza auditorías como producto principal (sugiero investigar esto) entonces qué producto CGR o del Sistema de Control podría ser interesante para aplicar dIAra?

### **Grupo 7**

1. **Participación ciudadana:** ¿Qué mecanismos existen o se contemplan para garantizar que las observaciones ciudadanas registradas en dIAra puedan generar revisiones o acciones concretas por parte de las instituciones responsables?

**R/** No existen mecanismos actuales funcionales. Observaciones ciudadanas deben ser atendidas por la institución responsable de la obra, ¿cómo las podríamos canalizar?. A menos que no sea una observación sino una denuncia en cuyo caso debe usar el mecanismo provisto para tales efectos (sugiero investigar)

2. **Medición del impacto:** Más allá de la cantidad de obras monitoreadas, ¿qué indicadores permitirían determinar si dIAra está contribuyendo efectivamente a mejorar la fiscalización y la participación ciudadana?  
   **R/** No hay. (Nos ayudan a determinar alguno?)

### **Grupo 8**

1. **Vinculación con SICOP:** ¿Existe un identificador común entre cada obra monitoreada y su contrato en SICOP que permita relacionar las fotografías con los plazos y montos contractuales?

**R/** Existen si, los tenemos disponibles no. La mayoría de las obras fiscalizadas pertenecen a PROERI (sugiero investigar) y no pasan por SICOP.

2. **Información de avance:** ¿Sería posible acceder a los cronogramas contractuales o informes de los ingenieros responsables para construir una curva comparativa entre el avance previsto y el avance real?  
   **R/** Es posible si, lo tenemos no. Cada administración del proyecto es responsable de llevar esos cronogramas.  
3. **Confianza del modelo:** ¿El modelo de inteligencia artificial proporciona un nivel de confianza para cada detección que pueda mostrarse a la ciudadanía?

**R/** El modelo previo (github) si lo tenía, la consulta actual con IA generativa no tiene eso.

4. **Alertas prioritarias:** ¿Qué alertas resultarían más útiles para la Contraloría y la ciudadanía: períodos sin actividad, prórrogas contractuales, modificaciones presupuestarias u otras situaciones?

**R/** Ese es su desafío. Cuáles son útiles. Recordar que están por equipos (CGR y Ciudadanía).

## **Anexos**

[Codigo Appscript](https://docs.google.com/document/d/1abMW6y0x2-s3kWHqpSrRLk-X44TNzJNWlGXmJ96vUhM/edit?usp=sharing)

[Promt analisis imagenes ](https://docs.google.com/document/d/1OnEE4MhfYeve7weU9ZDN9KAZH3FJsHOoIQOk4SgIgNE/edit?usp=sharing)

[Código para la cámara](https://docs.google.com/document/d/1VlYSqkKhsU_5zA6Yu87ZFI_0MEDz19mrWTjS-5vdwkw/edit?usp=sharing)

