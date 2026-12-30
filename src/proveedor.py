"""Contenido de Compras. Cada línea se puede leer, solicitar e imprimir por separado."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Linea:
    etiqueta: str
    titulo: str
    resumen: str
    datos: tuple[tuple[str, str] | tuple[str, str, int], ...]
    pregunta: str
    respuesta: str
    accion: str
    solicitud: str


LINEAS = {
    'acpm': Linea(
        'ACPM', 'Suministro de ACPM',
        'Distribuimos combustible con flota propia. Logística revisa el acceso a la sede, el horario de recibo y la frecuencia de las entregas.',
        (
            ('A boca de máquina', 'Abastecemos cada equipo en el frente de trabajo. Indica cuántas máquinas coinciden por turno y cómo se identifica cada una.', 3),
            ('A tanque', 'Entregamos a granel en el depósito de tu sede. Distingue la capacidad total del tanque de los galones que necesitas reponer por visita.', 4),
            ('Soportes de entrega', 'La remisión reúne las entregas. En el informe acordado puedes revisar fecha, destino y galones. Pide los soportes de calidad que exija la obra al cotizar.', 8),
        ),
        '¿Se pueden combinar las dos modalidades?',
        'Sí. Indica por separado los galones para maquinaria y para el tanque. Acordemos cómo identificar cada destino en los soportes.',
        'Cotizar ACPM',
        'Quisiera cotizar el suministro de ACPM. ¿Podemos revisar las modalidades de entrega, los galones por visita, la frecuencia y los soportes disponibles?',
    ),
    'almacenamiento': Linea(
        'Almacenamiento', 'Tanques y estaciones industriales',
        'Evaluamos la ingeniería y el montaje de tanques y estaciones de suministro industrial, así como la adecuación de instalaciones existentes.',
        (
            ('Instalación nueva', 'Indica el espacio disponible, los equipos que abastecerá el sistema y la capacidad que estás considerando.'),
            ('Adecuación', 'Describe el depósito actual, sus conexiones y qué necesitas cambiar. Acuerda con el equipo técnico un canal para intercambiar planos.'),
            ('Propuesta técnica', 'Pide que se distingan el diseño, los equipos, las obras a cargo de tu sede, el montaje y las pruebas de recibo que cubre la oferta.'),
        ),
        '¿Puedo consultar si aún no sé qué capacidad necesito?',
        'Sí. Con el consumo por jornada y los días previstos entre reposiciones podemos iniciar la evaluación de tu instalación.',
        'Evaluar mi instalación',
        'Quisiera revisar un proyecto de almacenamiento de combustible. ¿Qué información necesitan para evaluar la capacidad, los equipos y el alcance del montaje?',
    ),
    'mantenimiento': Linea(
        'Mantenimiento', 'Mantenimiento industrial',
        'Atendemos consultas de mantenimiento preventivo y correctivo para equipos e instalaciones industriales.',
        (
            ('Prevención', 'Identifica el equipo, su uso y la fecha de la última intervención. Indica cuándo podría detenerse sin interrumpir la operación.'),
            ('Atención de fallas', 'Describe el síntoma, cuándo comenzó y qué función se vio afectada. Si tienes la referencia del equipo, inclúyela en la consulta.'),
            ('Cierre del servicio', 'Acuerda cómo se aprobarán los repuestos y los trabajos adicionales. Solicita el detalle de las actividades realizadas y las verificaciones de funcionamiento.'),
        ),
        '¿Qué conviene acordar antes de una parada de planta?',
        'Confirma con Mantenimiento el horario de ingreso, el tiempo previsto de intervención y quién recibirá el equipo al terminar.',
        'Consultar mantenimiento',
        'Necesito evaluar una intervención de mantenimiento industrial. ¿Podemos revisar el equipo, la disponibilidad para la visita y los trabajos que incluiría la oferta?',
    ),
    'respaldo': Linea(
        'Respaldo energético', 'Respaldo para plantas eléctricas',
        'Evaluamos las necesidades de generación y el abastecimiento de plantas eléctricas para cortes, pruebas y paradas programadas.',
        (
            ('Procesos críticos', 'Enumera los equipos que deben seguir activos al mismo tiempo y las horas de autonomía que necesita la sede.'),
            ('Planta instalada', 'Indica potencia, consumo por hora si lo conoces, capacidad del depósito y reserva disponible al comenzar la prueba o el turno.'),
            ('Programación', 'Solicita por separado la evaluación de equipos y las reposiciones. Confirma en la propuesta la fecha de atención y las condiciones de acceso.'),
        ),
        '¿Puedo pedir solo la reposición para una prueba?',
        'Sí. Indica el municipio, la fecha de la prueba, la cantidad estimada y el horario en que puedes recibir el suministro.',
        'Consultar respaldo eléctrico',
        'Quisiera revisar las necesidades de respaldo eléctrico de mi sede y las opciones de atención para una planta eléctrica.',
    ),
    'solar': Linea(
        'Energía solar', 'Energía solar fotovoltaica',
        'Para consultar por paneles solares, cuéntanos qué parte del consumo de tu sede quieres cubrir y en qué horarios usas más energía.',
        (
            ('Perfil de consumo', 'Indica el municipio, el consumo mensual en kWh y los turnos de trabajo. Si hay varias sedes, separa los datos de cada una.'),
            ('Espacio y conexión', 'Describe la cubierta o el terreno, el área aproximada y las sombras. Señala si hay conexión a la red o equipos de generación existentes.'),
            ('Equipos y alcance', 'Solicita las fichas de paneles e inversores. Confirma qué incluye el precio en diseño, instalación, conexión, garantías y servicio posterior.'),
        ),
        '¿Cómo comparo dos propuestas solares?',
        'Compara la potencia instalada y la generación anual estimada para la misma sede. Pide que cada oferta indique los supuestos de consumo y los costos excluidos.',
        'Consultar un proyecto solar',
        'Quisiera consultar por paneles solares para una sede. ¿Qué datos de consumo, espacio y conexión necesitan para evaluar el proyecto y precisar los equipos y servicios incluidos?',
    ),
    'urea': Linea(
        'Urea', 'Suministro de urea',
        'Para cotizar urea, identifica la aplicación y la especificación que exige el fabricante del equipo.',
        (
            ('Uso previsto', 'Indica el tipo de equipo, el modelo y la referencia del producto que utilizas. Si tu empresa exige una especificación, inclúyela en la solicitud.'),
            ('Cantidad y envase', 'Expresa el volumen por pedido y la presentación requerida. Para compras periódicas, señala cuántas reposiciones prevés por sede.'),
            ('Recepción', 'Solicita la ficha técnica y la hoja de seguridad. Confirma cómo identificar el lote, la vigencia y las condiciones de almacenamiento del producto ofrecido.'),
        ),
        '¿Cómo pido una oferta si compro en varias presentaciones?',
        'Separa las cantidades por envase y solicita el precio por unidad de medida, con los costos de entrega para cada sede.',
        'Cotizar urea',
        'Quisiera cotizar urea. ¿Podemos revisar la especificación requerida, las presentaciones disponibles y la documentación del producto?',
    ),
    'lubricantes': Linea(
        'Lubricantes', 'Lubricantes para equipos y maquinaria',
        'Solicita lubricantes para motor, transmisión o sistema hidráulico según la especificación de cada equipo.',
        (
            ('Especificación', 'Identifica el componente, la viscosidad y las especificaciones de desempeño indicadas en el manual del fabricante.'),
            ('Pedido por referencia', 'Detalla el producto, la presentación, el número de envases y la frecuencia. Separa las necesidades de cada taller o frente de trabajo.'),
            ('Documentos del producto', 'Solicita la ficha técnica y la hoja de seguridad de la referencia ofertada. Si se propone una alternativa, revisa sus especificaciones antes de aprobarla.'),
        ),
        '¿Qué envío si mi flota tiene distintos modelos?',
        'Una lista por equipo con modelo, componente y referencia utilizada permite cotizar cada producto sin mezclar aplicaciones.',
        'Cotizar lubricantes',
        'Quisiera cotizar lubricantes para varios equipos. ¿A qué canal puedo enviar las referencias y cantidades para revisar las fichas técnicas y presentaciones?',
    ),
    'microfiltracion': Linea(
        'Microfiltración', 'Microfiltración de combustible',
        'Consulta el alcance de una intervención para el combustible almacenado en tu instalación.',
        (
            ('Producto y volumen', 'Identifica el combustible, el tanque y el volumen que quieres tratar. Si son varios depósitos, indica la cantidad de cada uno.'),
            ('Condición inicial', 'Describe el motivo de la consulta y las restricciones de acceso al depósito. Si ya cuentas con un análisis, acuerda cómo compartirlo.'),
            ('Criterio de aceptación', 'Pide que la propuesta precise el método, los puntos de revisión, las mediciones previstas y qué soporte documentará el resultado.'),
        ),
        '¿Cómo verifico el resultado de la intervención?',
        'Antes de contratar, acuerda qué se comparará antes y después del servicio, con qué método y quién recibirá los resultados.',
        'Consultar microfiltración',
        'Quisiera conocer el alcance de una microfiltración de combustible. ¿Qué información requieren sobre el tanque y qué controles se pueden acordar para el servicio?',
    ),
    'suministros': Linea(
        'Suministros', 'Suministros industriales y consumibles',
        'Consulta productos y materiales para tu operación industrial, incluidos los consumibles para estaciones de servicio.',
        (
            ('Lista de productos', 'Envía la referencia, la descripción, las dimensiones y la unidad de compra de cada artículo. Si debe ajustarse a un equipo, identifica el modelo.'),
            ('Distribución', 'Indica cantidades por punto de entrega, fechas y si aceptas despachos parciales. Distingue la cantidad de cajas de las unidades por caja.'),
            ('Comparación de ofertas', 'Pide el precio por referencia, la presentación y el plazo. Solicita las fichas o garantías que necesites antes de autorizar una sustitución.'),
        ),
        '¿Puedo consolidar varias estaciones en una solicitud?',
        'Sí. Identifica cada estación por municipio y sede, con su lista de artículos y cantidades, para consultar disponibilidad y condiciones de entrega.',
        'Cotizar suministros',
        'Quisiera cotizar suministros industriales. ¿Por qué canal puedo enviar el listado de referencias, cantidades y puntos de entrega?',
    ),
    'calidad': Linea(
        'Calidad', 'Control de calidad del combustible',
        'Acordamos contigo qué verificaciones del producto necesita tu operación y cómo documentarlas al recibir una entrega.',
        (
            ('Requisitos de compra', 'Indica el producto, el punto de entrega y los controles exigidos por tu empresa antes de emitir la orden.'),
            ('Verificaciones', 'Consulta el alcance de las revisiones de transparencia y presencia de agua, el método aplicable y quién debe estar presente.'),
            ('Soporte de calidad', 'Especifica el documento que necesitas y con qué entrega debe relacionarse. Confirma su disponibilidad y el momento en que se entregará.'),
        ),
        '¿La remisión acredita la calidad del producto?',
        'La remisión identifica el suministro y su volumen. Si necesitas resultados de una verificación, acuerda el soporte de calidad antes del despacho.',
        'Consultar controles de calidad',
        'Quisiera revisar los controles de calidad requeridos en una entrega de combustible y la disponibilidad de los soportes para mi empresa.',
    ),
    'formacion': Linea(
        'Formación', 'Formación y capacitación',
        'Consulta las opciones de capacitación para el personal que participa en tu operación.',
        (
            ('Objetivo', 'Describe la tarea que tu equipo debe aprender o reforzar y qué se espera que pueda hacer al terminar.'),
            ('Participantes', 'Indica los perfiles, la experiencia previa y el número de personas por turno. Incluye la sede y el tiempo disponible para la actividad.'),
            ('Programa y soportes', 'Consulta la disponibilidad para tu empresa, los temas, la modalidad y la duración. Si requieres constancia de asistencia o evaluación, solicítala antes de programar.'),
        ),
        '¿Puedo consultar por varios turnos?',
        'Sí. Comparte cuántas personas hay en cada grupo y sus horarios para revisar si es posible organizar sesiones separadas.',
        'Consultar capacitación',
        'Quisiera conocer la disponibilidad y el alcance de las opciones de capacitación para el personal de mi empresa.',
    ),
}
