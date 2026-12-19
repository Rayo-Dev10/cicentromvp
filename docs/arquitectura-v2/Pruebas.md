# Cómo se demostrará la arquitectura

[Plan y referencias](README.md) · [Páginas por ID](Rutas.md)

**Estado actual.** Solo se ha comprobado el grafo documental de enlaces y la línea de base de la demo anterior. Estas son especificaciones de aceptación para una construcción posterior. Las funciones reales de clientes se presupuestan por separado.

## 1. Recorridos que gerencia podrá comprobar

| Persona y punto de entrada | Recorrido mínimo | Resultado observable |
|---|---|---|
| Compras recibe un enlace de minería por LinkedIn | P06 → P09 → P16 → P13 → P14 | Puede precisar el papel de C.I. Centro, remitir evidencia a otro navegador y revisar una solicitud. Sin permiso para P09, usar P06 → P08 → P16. |
| Residente de obra con un tanque | P07 → P02 → P04 → P08 → P11 | Identifica qué se registra al entregar al tanque. La demo destaca el tanque sin inventar el consumo de la maquinaria. |
| Analista que busca control por equipo | P03 → P08 → P11 → P14 | Encuentra la tirilla, verifica la cifra en el total y pide una evaluación. La solicitud no copia datos ficticios. |
| Comité que solo recibe la ficha | P16 → P12 o P13 | Identifica la empresa, abre referencias sin sesión previa, distingue límites y puede imprimir la ficha. |
| Cliente con una entrega faltante | P15 → Logística | Encuentra el canal correcto y los datos necesarios para una reclamación. No queda registrado como oportunidad de venta. |
| Comprador que desconoce el volumen | P13 → P14 | Marca «Por definir», ajusta municipio, vuelve al paso anterior sin perder datos y recibe resumen editable. |
| Asistente de IA con acceso a contenido público | P06, P03, P04 y P16 directamente | Distingue modalidad, evidencia y condiciones pendientes. Puede citar páginas específicas aunque no ejecute JavaScript. |
| Cliente autenticado futuro | P27 → P28 → P29 → P30 | Solo ve proyectos asignados. La exportación y el acceso a un documento se autorizan de nuevo en servidor. |

## 2. Ejemplo común para proceso, ficha y demo

Usar un conjunto **inventado** llamado Proyecto Ejemplo. Nunca asignarlo al caso Aris Mining. Fecha ficticia 03/06/2026, hora de Colombia, producto ACPM. El dato principal es volumen entregado al destino.

| Tirilla | Hora | Frente | Destino | Galones | Remisión de ejemplo |
|---|---|---|---|---:|---|
| T-101 | 08:15 | Norte | Máquina EX-04 | 90,00 | R-40 |
| T-102 | 09:05 | Norte | Máquina EX-12 | 145,00 | R-40 |
| T-103 | 14:30 | Sur | Tanque TK-02 | 400,00 | R-41 |

- El día suma **635,00 gal** en tres entregas. R-40 consolida **235,00 gal**. La remisión no añade volumen. Para Norte y EX-04 se espera una fila de **90,00 gal**. Para Sur y TK-02, una de **400,00 gal**.
- El ejemplo de P08 y la URL propuesta `/pulso/demo?ejemplo=T-101` abren la misma entrega. Parámetro limitado a datos de prueba. La ficha impresa identifica el dato como ejemplo. P09 nunca hereda estos valores.
- En P11, mostrar ruta esquemática, hitos simulados de despacho y entrega, filtros dependientes, galones por destino, tirilla, vinculación a remisión, reporte y aviso de diferencias. Mostrar fecha de corte. Permitir seleccionar un tanque sin pedir placa.
- Ensayo de excepción separado. Si se retira una tirilla de respaldo se marca «Soporte pendiente». Si el volumen esperado en R-40 fuera 240,00, alertar sobre 5,00 gal de diferencia. No alterar los 235,00 registrados. Una alerta de conciliación no prueba fraude.
- Comprobar estado vacío, reinicio, exportación con idéntico corte, unidades y cantidad de filas. No confundir entrega con consumo del motor, inventario disponible ni facturación. Las coordenadas y la telemetría en vivo quedan fuera de la demo.

## 3. Arquitectura y propiedad de la información

| Componente | Decisión propuesta | Control |
|---|---|---|
| Sitio público | Páginas HTML precompuestas por ruta. Interactividad local para comparar, simular y validar campos. Un solo proyecto web inicial. | Cada ruta tiene título, H1, enlaces HTML, texto esencial y URL estable propios. Recargar no requiere abrir Inicio. |
| Contenido | Comenzar con archivos estructurados y versionados por tipo de contenido en Git. Considerar CMS si los responsables editan con frecuencia sin equipo técnico. | Una modalidad se define una sola vez y se referencia desde sector, ficha y cotización. Cambios de texto sin duplicar cifras. |
| Solicitudes | Formulario independiente del proveedor CRM. En producción un servicio valida, guarda y genera referencia. La notificación es posterior. | Si el correo falla, conservar solicitud y reintentar aviso. Si falla el guardado, devolver error y alternativa, sin simular éxito. |
| CI Pulso de demostración | Datos sintéticos incluidos en el prototipo. Mismo diseño de lectura que la futura aplicación, sin compartir credenciales, clientes ni servicios. | Al salir hacia P14 solo se conserva el interés en trazabilidad. |
| Portal de clientes | Aplicación futura en origen separado. Ingesta autorizada, normalización, revisión de conflictos y publicación de cortes. | Separar cliente, contrato, proyecto y permiso por documento. Mostrar frescura y trazabilidad. Acceso denegado fuera del alcance. |
| Medición | Analítica de tareas con códigos de página y de modalidad. Cierre y atribución en el registro de negocio. | Excluir datos de contacto, solicitud libre, tirillas y ubicación precisa de analítica y URL. |

### Registro editorial

Cada dato publicado debe guardar internamente identificación, definición y unidad, fuente, vigencia, alcance, dueño, permiso de publicación y próxima revisión. Estados sugeridos **borrador → verificado → autorizado → publicado → vencido**. Verificar y autorizar son decisiones distintas. Retirar la afirmación vencida de todas las representaciones.

| Contenido | Evidencia que falta comprobar | Tratamiento mientras tanto |
|---|---|---|
| Razón social, símbolo, colores y antigüedad | Manual aprobado, documentos corporativos y fecha de inicio | Identidad rotulada como provisional en la revisión interna. |
| Alcance y caso minero | Contraparte, periodo, alcance exacto, soportes y permiso del nombre | Mencionar internamente participación vinculada a contratistas en la expansión. Sin contrato directo supuesto, testimonios atribuidos ni cifras de otros casos. |
| Galones, flota y cobertura | Fuente, fecha, unidad, zonas y condiciones | Omitir cifras sin respaldo y el porcentaje nacional absoluto. Usar revisión logística. |
| Calidad | Método, frecuencia, soporte y responsable de cada control | Explicar la diferencia entre registrar volumen y verificar producto. No prometer pureza, certificación o resultados ambientales. |
| Producto digital | Nombre validado, funciones, contrato, disponibilidad y fuentes | Presentar CI Pulso como demostración. Sin cifras de ahorro ni promesas de rastreo en vivo. |

## 4. De la búsqueda a una oportunidad comercial

La ruta `/cotizar` permite inicio directo o llegada con contexto. El sector y la modalidad son opciones editables. El municipio se conserva solo durante el flujo. No trasladar datos personales por URL. Un enlace compartido de la ficha es limpio y no reproduce la solicitud de otra persona.

1. **Necesidad.** Sede, municipio y departamento o «por confirmar», servicio, rango de galones por entrega o «por definir», frecuencia y fecha deseada. Si hay varias sedes, permitir iniciar con una y señalar las demás.
2. **Contacto.** Empresa, persona y un medio de contacto. Revisar tratamiento de datos con la empresa antes de operar. No obligar a crear cuenta ni a conocer el precio.
3. **Revisión.** Corregir campos sin repetir los anteriores. En modo privado mostrar «Simulación, sin envío» y descartar los datos al salir. Sin mensajes externos.
4. **Producción futura.** Guardar una sola vez ante doble clic o reintento. Distinguir recibido, pendiente de viabilidad, en gestión, propuesta, ganado y descartado. Logística valida ubicación. Comercial registra el siguiente paso, sin prometer un plazo no acordado.
5. **Soporte.** El comprador que ya es cliente y reporta una novedad se dirige a P15. Puede regresar a P14 si solicita suministro para un proyecto nuevo.

**Indicador de negocio.** Primeras propuestas únicas a oportunidades originadas por el sitio por mes y sector. Informar por separado las asistidas por enlace de un comercial. Deduplicar por oportunidad, empresa y sede. Definir oportunidad calificada como empresa, sede y necesidad confirmadas con próximo paso acordado.

| Evento propuesto | Dónde se verifica | Dato útil |
|---|---|---|
| `ver_solucion`, `comparar_modalidad` | P02–P04 | Modalidad e intención de entrada |
| `abrir_evidencia`, `imprimir_ficha` | P08, P09, P16 | Tipo de prueba consultada, sin asumir que hubo envío a un comité |
| `consultar_tirilla_demo` | P11 | Uso de la demostración, fuera de la operación real |
| `iniciar_solicitud`, `solicitud_recibida` | P14 y confirmación en servidor | Recibidas únicas sobre inicios, excluir demostraciones |
| `calificada`, `primera_propuesta`, `ganada` | Registro comercial | Conversión entre etapas por cohorte de origen y tiempo transcurrido |
| `abrir_canal_atencion` | P15 | Área solicitada, excluida del embudo de captación |

## 5. Descubrimiento por personas y agentes

| Consulta de prueba | Destino y respuesta esperada | Error que impide aprobar |
|---|---|---|
| «Busco ACPM para una mina colombiana. ¿Pueden ir al frente?» | P06 + P03 + P13. Modalidad y datos necesarios para evaluar acceso. | Confirma disponibilidad sin evaluación o equipara frente minero con ingreso subterráneo. |
| «¿Me entregan a tanque o directamente a las máquinas?» | P02 + P03 + P04. Quién recibe y qué queda medido en cada modalidad. | Atribuye consumo individual a una descarga en tanque. |
| «¿Qué prueba el volumen entregado?» | P08 + P10. Explica tirilla, agrupación y estado de la demo. | Confunde medición y prueba de calidad o ofrece acceso real al portal. |
| «¿Quién es el proveedor y qué puedo llevar al comité?» | P12 + P16. Identidad, fuente, periodo, alcance y contacto. | Atribuye contrato directo o cifras de otros proyectos. |
| «¿Cómo solicito oferta sin saber el volumen?» | P13 + P14. Indica alternativas, contacto y datos por definir. | Inventa tarifas, mínimos o tiempo garantizado. |

Comprobar primero el HTML sin JavaScript, luego el navegador con scripts, después la extracción con herramientas autorizadas. Separar estas pruebas de la investigación posterior de aparición espontánea en buscadores. Registrar fecha, consulta, respuesta, fuente, omisión y error. Una respuesta externa equivocada obliga a investigar. No se garantiza una recomendación o un puesto.

- **Privado.** Mantener acceso restringido y exclusión de indexación de vistas previas. El bloqueo de indexación por sí solo no protege documentos. No abrir a rastreadores el portal real ni los expedientes.
- **Público, tras aprobación.** URL canónica por página, título y descripción propios, mapa XML de destinos publicables, enlaces HTML, jerarquía de navegación y fechas útiles. Excluir demo interactiva, variantes de filtros, confirmaciones, solicitudes y área privada del mapa. La explicación pública de CI Pulso es P10.
- **Datos estructurados.** Evaluar Organization, BreadcrumbList y Service donde la información coincida con texto visible. No inventar valoraciones ni recargar el marcado. Revisar por separado reglas de búsqueda y entrenamiento. No condicionar la entrega a un archivo especial de IA.
- **Migración.** Inventariar URL, anuncios y enlaces de cicentro.co, Suministros y Universidad. Conservar los destinos externos correctos. Validar el dominio alterno antes de tocarlo. Mapear URL retiradas a equivalentes, no enviar todas a Inicio. Dado que el fragmento de una URL no llega al servidor, conservar anclas de compatibilidad en Inicio para los enlaces históricos relevantes. Antes del cambio, probar redirecciones, 404 útiles y reversión.

## 6. Matriz de aceptación

| ID | Ensayo | Resultado mínimo propuesto |
|---|---|---|
| A01 | Acceso directo, recarga, Atrás y enlace nuevo para cada ruta de la vista privada | Cada página recupera su contenido, título, contexto y acción. Ningún fragmento sustituye a una página. |
| A02 | Cinco personas de perfiles de compra y operación, sin guía ni portada obligatoria | Al menos cuatro localizan una prueba, explican sus límites y revisan una solicitud sin asistencia. Es una prueba cualitativa. |
| A03 | Compartir P16 en sesión limpia e imprimir | Identidad, fecha, condiciones pendientes y contacto legibles sin inicio de sesión ni datos de otro usuario. |
| A04 | Retirar permiso del caso P09 | Sin enlaces rotos, imágenes, nombres, fragmentos de buscador generados por el sitio ni demo atribuida al cliente. P06 sigue ofreciendo P08. |
| A05 | T-101, frente Norte, tanque y exportación | Totales de ejemplo reproducibles, tres entregas, dos remisiones, filtros persistentes, aviso de diferencia y reinicio. |
| A06 | Navegación solo con teclado, zoom, foco, contraste, sin video y movimiento reducido | Meta WCAG 2.2 AA. Orden legible, controles alcanzables y recorrido de P08 comprensible sin desplazamiento cautivo. |
| A07 | 360, 390, 768, 1024 y 1440 px. Red lenta y móvil físico | Sin desbordamiento de página, cortes de texto ni acciones tapadas. Comparador y gráficas con alternativa lineal. |
| A08 | Rendimiento por plantilla | Laboratorio antes de abrir. En campo, objetivos al percentil 75 por dispositivo de LCP ≤ 2,5 s, INP ≤ 200 ms y CLS ≤ 0,1. Reportar falta de muestra. |
| A09 | Solicitud de prueba, doble envío y caída del canal de aviso | En revisión, cero comunicaciones reales. En producción controlada, una referencia por solicitud, alerta interna y reintento sin duplicidad. |
| A10 | Dominio, enlaces, fuentes, HTML y recuperación por agentes | Únicamente URL aprobadas indexables. Información esencial disponible sin ejecutar una animación. Verificar las cinco consultas anteriores. |
| A11 | Etapa de portal con dos clientes de ensayo aislados | Ningún cruce de proyectos, filas, archivos ni exportaciones. Probar roles, expiración, errores y revocación antes de habilitar datos reales. |
| A12 | Caída del sitio nuevo durante la migración | Restaurar la versión anterior con procedimiento probado y conservar las solicitudes ya recibidas. |

**Referencias técnicas.** [Google · enlaces](https://developers.google.com/search/docs/crawling-indexing/links-crawlable), [representación inicial y JavaScript](https://developers.google.com/search/docs/crawling-indexing/javascript/javascript-seo-basics), [búsqueda con IA](https://developers.google.com/search/docs/fundamentals/ai-optimization-guide), [OpenAI · rastreadores](https://developers.openai.com/api/docs/bots), [W3C · WCAG 2.2](https://www.w3.org/TR/WCAG22/) y [web.dev · métricas de campo](https://web.dev/articles/vitals). Los umbrales de evaluación con usuarios son criterios locales propuestos.
