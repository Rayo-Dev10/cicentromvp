# Inventario de páginas y recorridos

[Volver al plan](README.md) · [Reglas de producto y pruebas](Pruebas.md)

Cada fila describe una **decisión distinta**. Cada ficha define lo que debe contener la página, quién responde por sus afirmaciones y qué otras páginas se pueden abrir desde el cuerpo. Los códigos P son internos. Las URL son propuestas, sin desarrollo ni publicación.

- **Vista privada** comprende P01 a P16. Todas las rutas deben ser completas y recargables en el entorno de revisión. Sin formularios reales. P09 se reserva para revisión interna.
- **Salida pública** exige validar de nuevo el contenido de la vista privada. P18 y P19 se revisan antes de recibir datos. P17 y P20 se añaden cuando exista evidencia. Si una pieza no es publicable, también se retiran su enlace, vista previa, texto estructurado y entrada de mapa web.
- **Ampliación** incorpora P21 a P26 de una en una, cuando se cumplan las condiciones indicadas. No se activan enlaces vacíos.
- **Operación privada** separa P27 a P30 en un origen autenticado propio por definir. Las rutas son relativas a ese origen. No hay acceso de clientes desde la demostración.

## Directorio

| ID | Ruta propuesta | Página | Acción principal |
|---|---|---|---|
| [P01](#p01) | `/` | Inicio | Vea las dos modalidades |
| [P02](#p02) | `/soluciones` | Comparar modalidades | Compare requisitos |
| [P03](#p03) | `/soluciones/acpm-a-boca-de-maquina` | ACPM a boca de máquina | Ver una tirilla |
| [P04](#p04) | `/soluciones/acpm-a-tanque` | ACPM a tanque | Revisar el punto de descarga |
| [P05](#p05) | `/sectores` | Sectores | Elegir entorno de trabajo |
| [P06](#p06) | `/sectores/mineria` | Minería | Examinar una experiencia minera |
| [P07](#p07) | `/sectores/infraestructura` | Infraestructura vial | Comparar modalidades por frente |
| [P08](#p08) | `/como-entregamos` | Cómo entregamos | Seguir un registro |
| [P09](#p09) | `/experiencia/aris-mining` | Aris Mining | Revisar el alcance |
| [P10](#p10) | `/pulso` | CI Pulso | Probar con datos ficticios |
| [P11](#p11) | `/pulso/demo` | Demostración de CI Pulso | Abrir tirilla y exportar |
| [P12](#p12) | `/empresa` | Empresa | Abrir ficha de proveedor |
| [P13](#p13) | `/cobertura` | Cobertura | Solicitar revisión logística |
| [P14](#p14) | `/cotizar` | Cotizar | Revisar solicitud |
| [P15](#p15) | `/atencion` | Atención | Elegir área |
| [P16](#p16) | `/compras/ficha-de-proveedor` | Ficha para Compras | Compartir o imprimir ficha |
| [P17](#p17) | `/sectores/industria` | Industria | Evaluar una sede |
| [P18](#p18) | `/privacidad` | Privacidad | Consultar el canal de privacidad |
| [P19](#p19) | `/legal` | Información legal | Consultar información oficial |
| [P20](#p20) | `/guias/solicitar-acpm-para-obra` | Guía de cotización | Preparar consulta |
| [P21](#p21) | `/soluciones/almacenamiento-y-mantenimiento` | Infraestructura de combustible | Delimitar proyecto |
| [P22](#p22) | `/soluciones/respaldo-energetico` | Respaldo energético | Revisar alcance |
| [P23](#p23) | `/experiencia` | Experiencias | Explorar por necesidad |
| [P24](#p24) | `/guias` | Guías técnicas | Buscar por tarea |
| [P25](#p25) | `/guias/conciliar-entregas` | Conciliar entregas | Consultar ejemplo |
| [P26](#p26) | `/empresa/calidad-y-seguridad` | Calidad y seguridad | Ver alcance y vigencia |
| [P27](#p27) | `/acceso` | Acceso de clientes | Autenticar |
| [P28](#p28) | `/proyectos` | Proyectos autorizados | Elegir contrato y frente |
| [P29](#p29) | `/entregas` | Entregas del cliente | Consultar y conciliar |
| [P30](#p30) | `/informes` | Informes del cliente | Exportar informe |

## Integridad de la primera vista

Se verificaron los enlaces propuestos entre páginas en el modelo, sin contar menú ni pie. Las 16 son alcanzables desde el inicio, incluso si nadie usa el menú permanente. Al excluir P09 y sus enlaces quedan 15 alcanzables. Las pruebas del navegador se harán tras implementar. Las distancias miden enlaces en el plano, no clics de usuarios observados.

| Saltos mínimos desde Inicio | Páginas |
|---|---|
| 0 | P01 |
| 1 | P02, P05, P08, P10, P12, P13, P14, P15 |
| 2 | P03, P04, P06, P07, P09, P11, P16 |

La vuelta a la portada se hace con la marca. En cada página interior habrá ruta de navegación y un enlace lateral por tarea. P15 dirige a P14 solo cuando la persona selecciona ventas. Un usuario que requiere soporte debe poder resolverlo en P15.

## Fichas de contenido

### Primera revisión privada

#### P01

**Inicio** · `/` · Responsable propuesto — Marca

¿C.I. Centro puede abastecer mi operación?

- **Contenido.** Selector por destino y sector, muestra de una entrega, acceso a clientes.
- **Condición de aceptación.** Una sola escena de campo, con la propuesta de valor en texto. Indicadores solo con periodo y fuente.
- **Acción.** Vea las dos modalidades.
- **Enlaces relacionados.** [P02 Comparar modalidades](#p02) · [P05 Sectores](#p05) · [P08 Cómo entregamos](#p08) · [P10 CI Pulso](#p10) · [P12 Empresa](#p12) · [P13 Cobertura](#p13) · [P14 Cotizar](#p14) · [P15 Atención](#p15)

#### P02

**Comparar modalidades** · `/soluciones` · Responsable propuesto — Comercial

¿Conviene abastecer un equipo o un tanque?

- **Contenido.** Tabla por destino, dato necesario, soporte y limitación. Opción «Aún no sé».
- **Condición de aceptación.** El comprador debe reconocer la unidad de registro. Mostrar las dos alternativas sin inventar mínimos.
- **Acción.** Compare requisitos.
- **Enlaces relacionados.** [P03 ACPM a boca de máquina](#p03) · [P04 ACPM a tanque](#p04) · [P13 Cobertura](#p13) · [P14 Cotizar](#p14)

#### P03

**ACPM a boca de máquina** · `/soluciones/acpm-a-boca-de-maquina` · Responsable propuesto — Operaciones

¿Cómo reviso cada tanqueo?

- **Contenido.** Alcance del servicio, acceso al frente, identificación del equipo, ejemplo y exclusiones.
- **Condición de aceptación.** El ejemplo enlaza equipo, hora y galones. Un registro de despacho no mide el consumo del motor.
- **Acción.** Ver una tirilla.
- **Enlaces relacionados.** [P08 Cómo entregamos](#p08) · [P11 Demostración de CI Pulso](#p11) · [P16 Ficha para Compras](#p16) · [P13 Cobertura](#p13) · [P14 Cotizar](#p14)

#### P04

**ACPM a tanque** · `/soluciones/acpm-a-tanque` · Responsable propuesto — Logística

¿Quién recibe el producto y qué queda registrado?

- **Contenido.** Receptor, acceso, almacenamiento y constancia de la entrega a granel. Comparación con entrega directa.
- **Condición de aceptación.** Validar requisitos con Logística. Si el destino es un tanque, el informe no atribuye galones a máquinas posteriores.
- **Acción.** Revisar el punto de descarga.
- **Enlaces relacionados.** [P02 Comparar modalidades](#p02) · [P08 Cómo entregamos](#p08) · [P16 Ficha para Compras](#p16) · [P13 Cobertura](#p13) · [P14 Cotizar](#p14)

#### P05

**Sectores** · `/sectores` · Responsable propuesto — Comercial

¿Qué cambia según mi operación?

- **Contenido.** Cruce de sector y necesidad. Minería por control de equipos, infraestructura por cambios de frente.
- **Condición de aceptación.** Explicar cuándo conviene cada ruta. Para otra actividad, consulta abierta. Evitar un catálogo de logos.
- **Acción.** Elegir entorno de trabajo.
- **Enlaces relacionados.** [P06 Minería](#p06) · [P07 Infraestructura vial](#p07) · [P02 Comparar modalidades](#p02) · [P14 Cotizar](#p14)

#### P06

**Minería** · `/sectores/mineria` · Responsable propuesto — Comercial minero

¿Cómo coordino contratistas y equipos que cambian de frente?

- **Contenido.** Situación minera, programación, acceso, alternativas de suministro, trazabilidad y experiencia.
- **Condición de aceptación.** Distinguir lugar de entrega y condiciones pendientes. No inferir autorización para operación subterránea ni disponibilidad regional.
- **Acción.** Examinar una experiencia minera.
- **Enlaces relacionados.** [P09 Aris Mining](#p09) · [P03 ACPM a boca de máquina](#p03) · [P04 ACPM a tanque](#p04) · [P08 Cómo entregamos](#p08) · [P13 Cobertura](#p13) · [P14 Cotizar](#p14)

#### P07

**Infraestructura vial** · `/sectores/infraestructura` · Responsable propuesto — Comercial de obra

¿Cómo concilio el abastecimiento de una obra que avanza por tramos?

- **Contenido.** Ejemplo ficticio de traslado entre frentes, corte de periodo y datos para cotizar.
- **Condición de aceptación.** Explicar qué se conserva al cambiar de tramo. No reutilizar el proyecto minero como referencia vial.
- **Acción.** Comparar modalidades por frente.
- **Enlaces relacionados.** [P02 Comparar modalidades](#p02) · [P03 ACPM a boca de máquina](#p03) · [P04 ACPM a tanque](#p04) · [P08 Cómo entregamos](#p08) · [P11 Demostración de CI Pulso](#p11) · [P13 Cobertura](#p13) · [P14 Cotizar](#p14)

#### P08

**Cómo entregamos** · `/como-entregamos` · Responsable propuesto — Calidad

¿Cómo se comprueban cantidad, destino y calidad?

- **Contenido.** Programación, entrega, tirilla, remisión e informe. Qué verifica cada soporte y cómo reportar una diferencia.
- **Condición de aceptación.** La remisión puede agrupar entregas. Separar control de calidad de medición. Aprobación de Calidad y Logística.
- **Acción.** Seguir un registro.
- **Enlaces relacionados.** [P03 ACPM a boca de máquina](#p03) · [P04 ACPM a tanque](#p04) · [P09 Aris Mining](#p09) · [P10 CI Pulso](#p10) · [P11 Demostración de CI Pulso](#p11) · [P16 Ficha para Compras](#p16) · [P15 Atención](#p15) · [P14 Cotizar](#p14)

#### P09

**Aris Mining** · `/experiencia/aris-mining` · Responsable propuesto — Gerencia

¿Qué participación tuvo C.I. Centro?

- **Contenido.** Contexto minero, contratistas, participación documentada, límites y fuente interna para validación.
- **Condición de aceptación.** Único caso. Nombre sujeto a permiso, sin logos ni volúmenes importados. Sin autorización, retirar ruta y enlaces públicos.
- **Acción.** Revisar el alcance.
- **Enlaces relacionados.** [P06 Minería](#p06) · [P08 Cómo entregamos](#p08) · [P16 Ficha para Compras](#p16) · [P14 Cotizar](#p14)

#### P10

**CI Pulso** · `/pulso` · Responsable propuesto — Producto

¿Qué información podría consultar mi equipo?

- **Contenido.** Preguntas que responde, definiciones, muestra estática, estado del producto y límites de la demo.
- **Condición de aceptación.** Nombre provisional. No activar ingreso de clientes, seguimiento en vivo ni promesa de integración real.
- **Acción.** Probar con datos ficticios.
- **Enlaces relacionados.** [P11 Demostración de CI Pulso](#p11) · [P08 Cómo entregamos](#p08) · [P15 Atención](#p15) · [P14 Cotizar](#p14)

#### P11

**Demostración de CI Pulso** · `/pulso/demo` · Responsable propuesto — Producto

¿Cómo encuentro el soporte de una entrega?

- **Contenido.** Proyecto de ejemplo, periodo, frente, equipo o tanque, detalle, ruta simulada, alertas y archivo filtrado.
- **Condición de aceptación.** Datos sintéticos, sin API de producción. Conservar filtros al cerrar el detalle. Probar sin resultados y restablecer.
- **Acción.** Abrir tirilla y exportar.
- **Enlaces relacionados.** [P10 CI Pulso](#p10) · [P08 Cómo entregamos](#p08) · [P16 Ficha para Compras](#p16) · [P14 Cotizar](#p14)

#### P12

**Empresa** · `/empresa` · Responsable propuesto — Gerencia

¿A quién estoy evaluando como proveedor?

- **Contenido.** Identidad, sede, personas, capacidades comprobadas, responsables, canales y vínculos a portales externos.
- **Condición de aceptación.** Revisar razón social, dominio, permisos fotográficos, antigüedad y documentación. Diferenciar terceros y marca propia.
- **Acción.** Abrir ficha de proveedor.
- **Enlaces relacionados.** [P16 Ficha para Compras](#p16) · [P08 Cómo entregamos](#p08) · [P09 Aris Mining](#p09) · [P15 Atención](#p15) · [P14 Cotizar](#p14)

#### P13

**Cobertura** · `/cobertura` · Responsable propuesto — Logística

¿Cómo se evalúa mi ubicación?

- **Contenido.** Municipio y departamento, acceso, modalidad y frecuencia. Explicar factores de viabilidad y opción sin ubicación definida.
- **Condición de aceptación.** Una coincidencia geográfica no confirma atención. Sin datos vigentes, usar revisión manual. No publicar rutas sensibles.
- **Acción.** Solicitar revisión logística.
- **Enlaces relacionados.** [P14 Cotizar](#p14) · [P02 Comparar modalidades](#p02) · [P15 Atención](#p15)

#### P14

**Cotizar** · `/cotizar` · Responsable propuesto — Comercial

¿Puedo recibir una propuesta para una sede?

- **Contenido.** Necesidad, contacto, revisión editable, resultado y alternativa de atención. Permitir asesoría y volumen desconocido.
- **Condición de aceptación.** En vista privada no enviar ni almacenar. En producción confirmar únicamente con radicado persistido. Diferenciar error y reintento.
- **Acción.** Revisar solicitud.
- **Enlaces relacionados.** [P13 Cobertura](#p13) · [P15 Atención](#p15) · [P02 Comparar modalidades](#p02)

#### P15

**Atención** · `/atencion` · Responsable propuesto — Servicio

¿Con quién resuelvo una novedad o una consulta?

- **Contenido.** Logística, facturación, soporte, compras a proveedores, empleo y contacto comercial. Canal alterno por área.
- **Condición de aceptación.** Validar contactos y horarios. No pedir soportes sensibles en público. Un incidente no registra un prospecto.
- **Acción.** Elegir área.
- **Enlaces relacionados.** [P12 Empresa](#p12) · [P14 Cotizar](#p14) · [P10 CI Pulso](#p10)

#### P16

**Ficha para Compras** · `/compras/ficha-de-proveedor` · Responsable propuesto — Compras y Comercial

¿Qué puedo remitir al comité de proveedores?

- **Contenido.** Resumen fechado de identidad, modalidades, soportes, alcance, pendientes y canal. Enlace limpio y versión imprimible.
- **Condición de aceptación.** HTML abierto sin captura de correo. Datos aprobados, fuente, revisión y advertencias visibles incluso en impresión.
- **Acción.** Compartir o imprimir ficha.
- **Enlaces relacionados.** [P12 Empresa](#p12) · [P02 Comparar modalidades](#p02) · [P08 Cómo entregamos](#p08) · [P09 Aris Mining](#p09) · [P13 Cobertura](#p13) · [P14 Cotizar](#p14)

### Preparación de salida pública

#### P17

**Industria** · `/sectores/industria` · Responsable propuesto — Comercial industrial

¿Cómo abastezco una planta con ventanas de recepción?

- **Contenido.** Frecuencia, recepción, tanque, coordinación y contingencias permitidas.
- **Condición de aceptación.** Publicar con proceso sectorial validado y revisión de un responsable de planta. Entrada desde P05.
- **Acción.** Evaluar una sede.
- **Enlaces relacionados.** [P04 ACPM a tanque](#p04) · [P08 Cómo entregamos](#p08) · [P13 Cobertura](#p13) · [P14 Cotizar](#p14)

#### P18

**Privacidad** · `/privacidad` · Responsable propuesto — Responsable de privacidad

¿Cómo se usan mis datos?

- **Contenido.** Finalidad, responsable, canal y versión aprobada. Acceso desde pie y formulario antes del envío.
- **Condición de aceptación.** Validar texto y tratamiento con el área competente antes de captar datos.
- **Acción.** Consultar el canal de privacidad.
- **Enlaces relacionados.** [P15 Atención](#p15) · [P12 Empresa](#p12)

#### P19

**Información legal** · `/legal` · Responsable propuesto — Gerencia

¿Quién responde por este sitio y sus documentos?

- **Contenido.** Titular, términos, vigencia y procedimientos de contacto. Acceso desde el pie.
- **Condición de aceptación.** Revisión interna de datos de identificación y documentos aplicables.
- **Acción.** Consultar información oficial.
- **Enlaces relacionados.** [P12 Empresa](#p12) · [P15 Atención](#p15) · [P18 Privacidad](#p18)

#### P20

**Guía de cotización** · `/guias/solicitar-acpm-para-obra` · Responsable propuesto — Comercial

¿Qué debo preparar para pedir una oferta comparable?

- **Contenido.** Ejemplo de pliego breve, galones por entrega frente a volumen mensual y lista imprimible.
- **Condición de aceptación.** Validar con preguntas de solicitudes reales anonimizadas. Entradas desde P02 y P14.
- **Acción.** Preparar consulta.
- **Enlaces relacionados.** [P02 Comparar modalidades](#p02) · [P13 Cobertura](#p13) · [P14 Cotizar](#p14) · [P16 Ficha para Compras](#p16)

### Ampliaciones condicionales

#### P21

**Infraestructura de combustible** · `/soluciones/almacenamiento-y-mantenimiento` · Responsable propuesto — Ingeniería

¿Qué trabajos se pueden contratar por separado?

- **Contenido.** Separar ingeniería, instalación y mantenimiento. Diferenciar infraestructura vial de infraestructura de almacenamiento.
- **Condición de aceptación.** Entrada desde P02. Solo después de validar alcance, licencias pertinentes y responsable técnico.
- **Acción.** Delimitar proyecto.
- **Enlaces relacionados.** [P04 ACPM a tanque](#p04) · [P14 Cotizar](#p14)

#### P22

**Respaldo energético** · `/soluciones/respaldo-energetico` · Responsable propuesto — Dirección técnica

¿Qué equipos, condiciones y soporte ofrecen?

- **Contenido.** Definir si se vende energía, equipo, mantenimiento o suministro. Requisitos y condiciones de atención.
- **Condición de aceptación.** Entrada desde P02. Conservar canal vigente mientras se valida la oferta. Sin promesas de respuesta inmediata.
- **Acción.** Revisar alcance.
- **Enlaces relacionados.** [P13 Cobertura](#p13) · [P14 Cotizar](#p14)

#### P23

**Experiencias** · `/experiencia` · Responsable propuesto — Gerencia

¿En qué entornos han operado?

- **Contenido.** Índice con referencias autorizadas, por aplicación y periodo.
- **Condición de aceptación.** Abrir al disponer de varios casos publicables. Entrada desde P12 y P05. Nunca inventar proyectos de relleno.
- **Acción.** Explorar por necesidad.
- **Enlaces relacionados.** [P06 Minería](#p06) · [P08 Cómo entregamos](#p08) · [P09 Aris Mining](#p09)

#### P24

**Guías técnicas** · `/guias` · Responsable propuesto — Marketing

¿Qué documentos facilitan comprar y controlar?

- **Contenido.** Índice de guías validadas con revisión editorial y fecha.
- **Condición de aceptación.** Abrir al disponer de varias guías y responsable. Entrada desde P08 y pie. Antes, enlazar cada guía directamente.
- **Acción.** Buscar por tarea.
- **Enlaces relacionados.** [P20 Guía de cotización](#p20) · [P25 Conciliar entregas](#p25) · [P16 Ficha para Compras](#p16)

#### P25

**Conciliar entregas** · `/guias/conciliar-entregas` · Responsable propuesto — Operaciones

¿Cómo confronto tirillas y remisiones?

- **Contenido.** Ejemplo sintético con relaciones de varias entregas por remisión, faltantes y correcciones.
- **Condición de aceptación.** Entrada desde P08. Revisión de Operaciones y de quien concilia la entrega.
- **Acción.** Consultar ejemplo.
- **Enlaces relacionados.** [P08 Cómo entregamos](#p08) · [P11 Demostración de CI Pulso](#p11) · [P15 Atención](#p15)

#### P26

**Calidad y seguridad** · `/empresa/calidad-y-seguridad` · Responsable propuesto — Calidad

¿Qué controles y acreditaciones aplican a mi contrato?

- **Contenido.** Control, responsable, alcance documental y límites de cada prueba.
- **Condición de aceptación.** Entrada desde P12 y P08. Habilitar solo con evidencia vigente y permiso. Quitar acreditaciones vencidas.
- **Acción.** Ver alcance y vigencia.
- **Enlaces relacionados.** [P08 Cómo entregamos](#p08) · [P16 Ficha para Compras](#p16) · [P15 Atención](#p15)

### Portal autenticado futuro

#### P27

**Acceso de clientes** · `/acceso` · Responsable propuesto — TI

¿Cómo entro a mi cuenta?

- **Contenido.** Dominio privado. Inicio de sesión, recuperación y asistencia.
- **Condición de aceptación.** Entrada desde P10 y P15 únicamente tras habilitación real. Revisión de permisos por cliente y rol.
- **Acción.** Autenticar.
- **Enlaces relacionados.** [P28 Proyectos autorizados](#p28)

#### P28

**Proyectos autorizados** · `/proyectos` · Responsable propuesto — Producto

¿Qué puedo consultar?

- **Contenido.** Proyectos permitidos, periodo disponible y hora del último dato.
- **Condición de aceptación.** Si no hay proyectos asignados, indicar el canal de soporte. Comprobar autorización en servidor.
- **Acción.** Elegir contrato y frente.
- **Enlaces relacionados.** [P29 Entregas del cliente](#p29) · [P30 Informes del cliente](#p30)

#### P29

**Entregas del cliente** · `/entregas` · Responsable propuesto — Operaciones

¿Dónde está el soporte de una entrega específica?

- **Contenido.** Filtros, hora local, tirilla, remisión, calidad y novedad. Detalle por identificador autorizado.
- **Condición de aceptación.** Verificar pertenencia de cada registro, documento y descarga. No confiar en el filtro visual.
- **Acción.** Consultar y conciliar.
- **Enlaces relacionados.** [P28 Proyectos autorizados](#p28) · [P30 Informes del cliente](#p30)

#### P30

**Informes del cliente** · `/informes` · Responsable propuesto — Producto

¿Qué cantidad se registró por periodo?

- **Contenido.** Corte, proyecto, modalidad, versión de datos, exportación y registro de actividad.
- **Condición de aceptación.** No equiparar entregas, consumo, inventario y facturación. Exportación restringida al contrato y filtros.
- **Acción.** Exportar informe.
- **Enlaces relacionados.** [P28 Proyectos autorizados](#p28) · [P29 Entregas del cliente](#p29)
