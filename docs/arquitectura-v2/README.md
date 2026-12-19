# Arquitectura de C.I. Centro · Propuesta 02

**19 de diciembre de 2026 · Uso interno · Se solicita aprobación del alcance.** Este directorio sustituye la parte de arquitectura de la propuesta anterior. No cambia el sitio, las integraciones ni la publicación.

[Documento visual para gerencia](CICENTRO_Arquitectura_v2.pdf) · [Inventario completo de páginas](Rutas.md) · [Decisiones de producto y pruebas](Pruebas.md)

## Qué falló y qué se deja de hacer

En la [versión revisada](https://github.com/Rayo-Dev10/cicentromvp/blob/c0aa25484900fb2de0692623fd7cc6e7d7ec1367/index.html), los cuatro enlaces de navegación se desplazan a fragmentos de un mismo documento. La cotización se abre en un diálogo, sin destino al que volver. En la portada conviven una historia de marca, un tablero, un proyecto y un directorio mínimo. Una persona que busca condiciones de recepción a tanque no puede enviarle a Compras la respuesta como una página autónoma.

Conservar el lenguaje directo de abastecimiento y los filtros de la demo. Retirar del inicio el carrusel como navegación, el tablero completo, la narración íntegra del caso y el diálogo como único acceso a cotizar. Los enlaces con fragmentos sirven para subsecciones dentro de una página. No sustituyen las rutas del menú.

**Prueba decisiva.** Dar a un comprador únicamente la URL de minería. Sin volver a Inicio, debe entender qué se entrega, examinar la experiencia pertinente, compartir una ficha con otra persona y preparar una evaluación de su sede. La persona que recibe el enlace debe entenderlo sin la sesión del remitente.

## Cómo se orienta el visitante

![Mapa con las 16 rutas previstas para la primera revisión privada](Mapa.png)

| Posición | Destinos | Comportamiento |
|---|---|---|
| Marca | Inicio P01 | Vuelve al inicio. Promesa concreta y acceso directo a elegir destino, sector o revisión de cobertura. |
| Soluciones P02 | A máquina P03, a tanque P04 | El nombre del menú abre la comparación. Los enlaces secundarios saltan a las fichas. |
| Sectores P05 | Minería P06, infraestructura vial P07 | La página explica necesidades distintas. Industria P17 se activa al validar su contenido. |
| Cómo entregamos P08 | Procedimiento, caso P09, ficha de proveedor P16 | Mostrar el caso también desde Minería. La ficha se comparte sin registro. |
| CI Pulso P10 | Demo P11 | Explicar el producto antes de pedir interacción. Botón de ingreso solo cuando exista el servicio. |
| Empresa P12 | Identidad, experiencia autorizada, ficha P16 | Un responsable de compras puede llegar a la ficha desde aquí. |
| Utilidades | Cobertura P13, atención P15, cotización P14 | Atención fuera del embudo comercial. Cotizar abre una ruta, conserva el contexto necesario y permite editarlo. |
| Pie | Datos corporativos, sedes verificadas, canales y sitios externos | Distinguir Suministros y Universidad del sitio de combustibles. En producción incluir P18 y P19. |

En escritorio, cinco opciones principales con paneles breves y una franja de utilidades. En móvil, marca, cotización y menú accesible con utilidades al inicio, grupos desplegables y enlace al índice de cada grupo. Conservar «Atrás», foco y posición en listados. Sin acciones exclusivas al pasar el cursor. El plan no requiere buscador global para el primer conjunto de contenidos. Revisar su necesidad después de probar tareas.

## Qué cambia de una página a otra

| Página | Primer plano | Profundidad y salida |
|---|---|---|
| Inicio | Un encuadre real del punto de entrega y una frase sobre ACPM a máquina y a tanque. | Seleccionar el destino. Una muestra breve del proceso enlaza a P08. Mantener visibles las rutas a cobertura y atención. |
| Comparador | Dos modalidades al mismo nivel, en columnas o en filas pareadas en móvil. | Comparar quién recibe, qué se registra, qué falta confirmar y qué soporte puede solicitarse. Permitir «Necesito asesoría». |
| Ficha de solución | Entrega concreta, destinatario y límites en el primer bloque. | Ver ejemplo de soporte, requisitos de acceso y ficha de Compras. Si elige cotizar, conservar modalidad. |
| Sector | Minería abre con contratistas y equipos compartidos. Vías abre con un frente que cambia de tramo. | Relacionar problema, solución, evidencia y siguiente paso. Nunca replicar un mismo texto con otra palabra clave. |
| Proceso | Una entrega de ejemplo enlaza el destino, la tirilla y el informe. | Recorrido manual de cuatro momentos, lectura estática equivalente y acceso a demo o canal de diferencia. |
| Caso | Alcance documentado y papel contractual de C.I. Centro. | Distinguir lo ejecutado, lo verificable y lo omitido. Enlazar al procedimiento actual sin atribuir la demo a la obra real. |
| Ficha para comité | Identificación, fecha de revisión, alcance y restricciones. | Página legible e imprimible, enlace limpio, fuentes públicas y dudas que requieren evaluación. |
| CI Pulso | P10 explica qué pregunta responde. P11 abre un espacio de trabajo con datos ficticios. | Elegir frente, consultar registro, exportar y reiniciar. Mantener una alternativa en texto. |
| Cobertura y cotización | P13 explica factibilidad. P14 abre la solicitud con contexto editable y contacto alterno. | Admitir información incompleta, revisión y corrección. Sin promesa de disponibilidad automática. |
| Atención | Elegir «Entrega», «Facturación», «Otro canal» o «Nueva compra». | Resolver la solicitud por área. Solo la última opción produce una consulta comercial. |
| Empresa | Sede, equipo, capacidades y acreditaciones vigentes. | Facilitar homologación y contacto. Mostrar solo identidad gráfica aprobada y aliados autorizados. |

## Identidad e inmersión

La pregunta que da unidad al sitio es **«¿Cómo compruebo qué recibió cada frente?»** La medida en galones y el identificador del destino conectan el relato con el dato. La pieza distintiva se reserva para P08. El resto se diseña según la tarea, con páginas de lectura tranquila y vistas utilitarias compactas.

1. **Campo.** Tomar una escena propia, autorizada, con maquinaria, entorno colombiano y personal real. Dejar espacio para texto y definir recorte móvil independiente. Sustituir la foto ilustrativa cuando se disponga del activo.
2. **Entrega.** Al avanzar por el proceso, el rótulo del destino y los galones reaparecen junto a la tirilla de muestra. El visitante controla el ritmo y puede saltar al resumen.
3. **Documento.** Un recurso legible indica qué acredita cada campo. El vínculo con una remisión puede ser colectivo. Distinguir hallazgos de calidad, cantidad y documentación.
4. **Informe.** La misma referencia aparece resaltada en la fila correspondiente de la demo. Un acceso directo a P11 abre esa fila con contexto, aun sin ver la animación.

**Sistema visual provisional.** Contrastar foto documental de campo con composición editorial clara en fichas. Tipografía legible, cifras tabulares, espacio en blanco, escala de subtítulos consistente y una señal de acción principal. Validar símbolo, tipo y color con identidad corporativa antes de aprobar pantallas. El naranja y el emblema de la demo siguen siendo provisionales. Sin contadores como única fuente, fondos de video obligatorios, carruseles automáticos ni desplazamiento forzado. Sin animación, los cuatro pasos conservan orden, datos y enlaces.

## Alcance y secuencia de inversión

| Etapa | Trabajo propuesto | Condición de salida |
|---|---|---|
| A · Arquitectura actual | Mapa, rutas, reglas, evidencia faltante y pruebas. | Acordar prioridad de compra, uso interno del caso y límites del producto. |
| B · Validación sin programación | Revisar marca, dos modalidades, directorio y permisos. Probar nombres de menú con compradores y personal de obra. | Cada promesa tiene responsable. Resolver las dudas sobre «Cómo entregamos», «Ficha para Compras» y «CI Pulso» antes de maquetar. |
| C · Prototipo de recorrido | Tras autorización, diseñar primero P06 → P09 → P16 → P13 → P14, con salida alternativa por P08 y entrada directa desde un enlace. | Probar en móvil y escritorio con cinco participantes objetivo. Si la tarea falla, corregirla antes de replicar plantillas. Este prototipo parcial no se presenta como vista final. |
| D · Vista privada multipágina | Con aprobación, completar P01–P16, navegación real y demo sintética. | Aprobar los recorridos y pruebas de la matriz. Cero enlaces vacíos, pantallas de relleno o envíos reales. |
| E · Salida comercial | Revisar permisos, textos P18–P19, medición, migración y recepción real. P17 y P20 dependen de fuente. | Probar recepción en entorno controlado, asignación, contingencia y reversión. Publicar solo con aprobación expresa. |
| F · Crecimiento | P21–P26 según demanda y evidencia. P27–P30 son un proyecto privado independiente. | Recursos con dueño y revisión. Para clientes, datos conciliados, permisos y auditoría antes de abrir acceso. |

Los cambios son reversibles por fase. La demo histórica sigue en la raíz del repositorio. Los índices futuros se crean cuando ya reúnen material útil. El contenido especializado puede ser una buena página de llegada desde buscadores sin obligar a pasar por la portada.

## Fuentes de decisión

- [Sitio vigente](https://www.cicentro.co/), [demo privada](../../VISTA_PREVIA.md) y [presentación de minería en Drive, acceso restringido](https://drive.google.com/file/d/1VWQtIc7-3l0mc3J1my4wetOohhtwuw_Z/view), diapositivas 5 y 9. La presentación orienta la investigación. No equivale a certificación de calidad ni autorización de publicación.
- Brief comercial H1 2027, pp. 1–3, plan web anterior, pp. 5–7, y matriz de insumos. Se conserva el objetivo de propuestas y reuniones con decisores. La nueva prioridad de demostración es minería por el único caso disponible.
- [4Refuel · minería](https://4refuel.com/industry/mining/) enlaza necesidades de sector, entrega y reportes por equipo. [Booster](https://boosterusa.com/) separa servicios, beneficios, ubicaciones y cotización. [Cat · 320 GC](https://www.cat.com/es_US/products/new/equipment/excavators/medium-excavators/126504.html) sitúa especificaciones y contacto en la misma ficha. Son patrones de navegación observados, sin asumir resultados comerciales ni equivalencia de capacidades.
- [Dispetrocom](https://dispetrocom.com/servicios/) devolvió una verificación durante la lectura directa. No se afirma paridad de CI Pulso con DispetroSmart. Los ejemplos de diseño del encargo sirven de dirección visual, sin reutilizar identidad ni activos de terceros.
