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
        'Suministro con flota propia a maquinaria, a tanque o a ambos destinos. La programación se acuerda por sede, horario y volumen de cada visita.',
        (
            ('A boca de máquina', 'Abastecemos cada equipo en el frente de trabajo. Indica cuántas máquinas coinciden por turno y cómo se identifica cada una.', 3),
            ('A tanque', 'Entregamos a granel en el depósito de tu sede. Distingue la capacidad total del tanque de los galones que necesitas reponer por visita.', 4),
            ('Soportes de entrega', 'Registra el número de recibo de la remisión, la fecha, el frente y los galones por destino. Deja definidos los soportes de calidad y el corte del informe que necesitas.', 8),
        ),
        '¿Se pueden combinar las dos modalidades?',
        'Sí. Indica por separado los galones para maquinaria y para el tanque. Acordemos cómo identificar cada destino en los soportes.',
        'Cotizar ACPM',
        'Quisiera cotizar el suministro de ACPM. ¿Podemos revisar las modalidades de entrega, los galones por visita, la frecuencia y los soportes disponibles?',
    ),
    'almacenamiento': Linea(
        'Almacenamiento', 'Tanques y estaciones industriales',
        'Ingeniería, montaje o adecuación de tanques y estaciones industriales. La propuesta distingue el almacenamiento de los equipos de despacho y medición.',
        (
            ('Instalación nueva', 'Indica el espacio disponible, los equipos que abastecerá el sistema y la capacidad que estás considerando.'),
            ('Adecuación', 'Describe el depósito actual, sus conexiones y qué necesitas cambiar. Acuerda con el equipo técnico un canal para intercambiar planos.'),
            ('Propuesta técnica', 'Separa diseño, equipos, conexiones, obra a cargo de la sede y pruebas de recibo. Presupuesta la primera carga de combustible por separado.'),
        ),
        '¿Puedo consultar si aún no sé qué capacidad necesito?',
        'Sí. Con el consumo por jornada y los días previstos entre reposiciones podemos iniciar la evaluación de tu instalación.',
        'Evaluar mi instalación',
        'Quisiera revisar un proyecto de almacenamiento de combustible. ¿Qué información necesitan para evaluar la capacidad, los equipos y el alcance del montaje?',
    ),
    'mantenimiento': Linea(
        'Mantenimiento', 'Mantenimiento industrial',
        'Intervención preventiva o correctiva de equipos e instalaciones. Distingue el precio de la visita de diagnóstico del valor de la reparación.',
        (
            ('Prevención', 'Identifica el equipo, su uso y la fecha de la última intervención. Indica cuándo podría detenerse sin interrumpir la operación.'),
            ('Atención de fallas', 'Describe el síntoma, cuándo comenzó y qué función se vio afectada. Si tienes la referencia del equipo, inclúyela en la consulta.'),
            ('Cierre del servicio', 'Define quién autoriza repuestos y trabajos adicionales. Al recibir el equipo, contrasta el registro de actividades con la prueba de funcionamiento acordada.'),
        ),
        '¿Qué conviene acordar antes de una parada de planta?',
        'Confirma con Mantenimiento el horario de ingreso, el tiempo previsto de intervención y quién recibirá el equipo al terminar.',
        'Consultar mantenimiento',
        'Necesito evaluar una intervención de mantenimiento industrial. ¿Podemos revisar el equipo, la disponibilidad para la visita y los trabajos que incluiría la oferta?',
    ),
    'respaldo': Linea(
        'Respaldo energético', 'Respaldo para plantas eléctricas',
        'Abastecimiento de plantas eléctricas para cortes, pruebas o paradas. Si todavía necesitas equipo, consulta por separado la disponibilidad de evaluación, compra o alquiler.',
        (
            ('Procesos críticos', 'Enumera los equipos que deben seguir activos al mismo tiempo y las horas de autonomía que necesita la sede.'),
            ('Planta instalada', 'Indica potencia, consumo por hora si lo conoces, capacidad del depósito y reserva disponible al comenzar la prueba o el turno.'),
            ('Programación', 'Acuerda el momento del primer despacho y el de una posible reposición. Identifica el responsable de solicitarla y el horario de recibo por sede.'),
        ),
        '¿Puedo pedir solo la reposición para una prueba?',
        'Sí. Indica el municipio, la fecha de la prueba, la cantidad estimada y el horario en que puedes recibir el suministro.',
        'Consultar respaldo eléctrico',
        'Quisiera revisar las necesidades de respaldo eléctrico de mi sede y las opciones de atención para una planta eléctrica.',
    ),
    'solar': Linea(
        'Energía solar', 'Energía solar fotovoltaica',
        'Consulta de equipos o evaluación de un proyecto fotovoltaico por sede. Define si necesitas cotizar componentes específicos o revisar el consumo y la generación estimada.',
        (
            ('Perfil de consumo', 'Indica el municipio, el consumo mensual en kWh y los turnos de trabajo. Si hay varias sedes, separa los datos de cada una.'),
            ('Espacio y conexión', 'Describe la cubierta o el terreno, el área aproximada y las sombras. Señala si hay conexión a la red o equipos de generación existentes.'),
            ('Equipos y alcance', 'Por cada panel e inversor, pide referencia y garantía. Distingue el precio de los equipos de los costos de diseño, montaje, conexión y seguimiento que cubra la oferta.'),
        ),
        '¿Cómo comparo dos propuestas solares?',
        'Compara la potencia instalada y la generación anual estimada para la misma sede. Pide que cada oferta indique los supuestos de consumo y los costos excluidos.',
        'Consultar un proyecto solar',
        'Quisiera consultar por paneles solares para una sede. ¿Qué datos de consumo, espacio y conexión necesitan para evaluar el proyecto y precisar los equipos y servicios incluidos?',
    ),
    'urea': Linea(
        'Urea', 'Urea para vehículos y maquinaria',
        'Consulta de urea de uso automotor para vehículos y maquinaria. Compara únicamente ofertas que correspondan a la especificación requerida por el fabricante.',
        (
            ('Uso previsto', 'Indica el tipo de equipo, el modelo y la referencia del producto que utilizas. Si tu empresa exige una especificación, inclúyela en la solicitud.'),
            ('Cantidad y envase', 'Expresa el volumen por pedido y la presentación requerida. Para compras periódicas, señala cuántas reposiciones prevés por sede.'),
            ('Recepción', 'Confirma la referencia, el lote y la vigencia al recibir los envases. Solicita ficha técnica y hoja de seguridad de la presentación ofrecida.'),
        ),
        '¿Cómo pido una oferta si compro en varias presentaciones?',
        'Separa las cantidades por envase y solicita el precio por unidad de medida, con los costos de entrega para cada sede.',
        'Cotizar urea',
        'Quisiera cotizar urea. ¿Podemos revisar la especificación requerida, las presentaciones disponibles y la documentación del producto?',
    ),
    'lubricantes': Linea(
        'Lubricantes', 'Lubricantes para equipos y maquinaria',
        'Lubricantes por componente y referencia. Separa motor, transmisión e hidráulicos, incluso cuando los productos correspondan a un mismo equipo.',
        (
            ('Especificación', 'Identifica el componente, la viscosidad y las especificaciones de desempeño indicadas en el manual del fabricante.'),
            ('Pedido por referencia', 'Detalla el producto, la presentación, el número de envases y la frecuencia. Separa las necesidades de cada taller o frente de trabajo.'),
            ('Documentos del producto', 'Solicita la ficha técnica y la hoja de seguridad. Si cambia el producto ofertado, deja la sustitución sujeta a aprobación de Mantenimiento antes del despacho.'),
        ),
        '¿Qué envío si mi flota tiene distintos modelos?',
        'Una lista por equipo con modelo, componente y referencia utilizada permite cotizar cada producto sin mezclar aplicaciones.',
        'Cotizar lubricantes',
        'Quisiera cotizar lubricantes para varios equipos. ¿A qué canal puedo enviar las referencias y cantidades para revisar las fichas técnicas y presentaciones?',
    ),
    'microfiltracion': Linea(
        'Microfiltración', 'Microfiltración de combustible',
        'Consulta de tratamiento del combustible por depósito. Identifica aparte la limpieza del tanque y los análisis adicionales que pudiera requerir la sede.',
        (
            ('Producto y volumen', 'Identifica el combustible, el tanque y el volumen que quieres tratar. Si son varios depósitos, indica la cantidad de cada uno.'),
            ('Condición inicial', 'Describe el motivo de la consulta y las restricciones de acceso al depósito. Si ya cuentas con un análisis, acuerda cómo compartirlo.'),
            ('Criterio de aceptación', 'Acuerda el parámetro, el punto de control y la fecha de la revisión inicial y final. Pide un registro por tanque que permita comparar ambos resultados.'),
        ),
        '¿Cómo cotizar si la sede tiene varias reservas?',
        'Identifica la reserva que originó la consulta y pide que el valor del tratamiento y los controles se detallen por depósito.',
        'Consultar microfiltración',
        'Quisiera conocer el alcance de una microfiltración de combustible. ¿Qué información requieren sobre el tanque y qué controles se pueden acordar para el servicio?',
    ),
    'suministros': Linea(
        'Suministros', 'Suministros industriales y consumibles',
        'Suministros para mantenimiento industrial y consumibles de estaciones de servicio. Agrupa las referencias por sede y conserva el código de cada renglón al cotizar.',
        (
            ('Lista de productos', 'Pega una fila por artículo con referencia, unidad, cantidad y sede. Si debe ajustarse a un equipo, identifica el modelo. Para catálogos extensos, acuerda el envío con Comercial.'),
            ('Distribución', 'Indica cantidades por punto de entrega, fechas y si aceptas despachos parciales. Distingue la cantidad de cajas de las unidades por caja.'),
            ('Comparación de ofertas', 'Compara precio por unidad, empaque, disponibilidad y flete por destino. Aclara qué referencias pueden sustituirse y quién aprueba el cambio.'),
        ),
        '¿Puedo consolidar varias estaciones en una solicitud?',
        'Sí. Identifica cada estación por municipio y sede, con su lista de artículos y cantidades, para consultar disponibilidad y condiciones de entrega.',
        'Cotizar suministros',
        'Quisiera cotizar suministros industriales. ¿Por qué canal puedo enviar el listado de referencias, cantidades y puntos de entrega?',
    ),
    'calidad': Linea(
        'Calidad', 'Control de calidad del combustible',
        'Verificaciones al recibir combustible. El control en el punto de entrega y un eventual ensayo de laboratorio tienen alcances y soportes distintos.',
        (
            ('Requisitos de compra', 'Indica el producto, el punto de entrega y los controles exigidos por tu empresa antes de emitir la orden.'),
            ('Verificaciones', 'Consulta el alcance de las revisiones de transparencia y presencia de agua, el método aplicable y quién debe estar presente.'),
            ('Soporte de calidad', 'Define qué documento recibirá tu empresa, en qué momento y quién atenderá una novedad. Vincula cada soporte con la sede, la fecha y el número de remisión.'),
        ),
        '¿La remisión acredita la calidad del producto?',
        'La remisión identifica el suministro y su volumen. Si necesitas resultados de una verificación, acuerda el soporte de calidad antes del despacho.',
        'Consultar controles de calidad',
        'Quisiera revisar los controles de calidad requeridos en una entrega de combustible y la disponibilidad de los soportes para mi empresa.',
    ),
    'formacion': Linea(
        'Formación', 'Formación y capacitación',
        'Consulta de capacitación para empresas por tarea y grupo. La disponibilidad de cada actividad se confirma según los perfiles, turnos y modalidad solicitados.',
        (
            ('Objetivo', 'Describe la tarea que tu equipo debe aprender o reforzar y qué se espera que pueda hacer al terminar.'),
            ('Participantes', 'Indica los perfiles, la experiencia previa y el número de personas por turno. Incluye la sede y el tiempo disponible para la actividad.'),
            ('Programa y soportes', 'Registra duración, modalidad, cupos y costo por grupo. Si la compra exige constancia o evaluación, confirma su alcance documental antes de convocar al personal.'),
        ),
        '¿Puedo consultar por varios turnos?',
        'Sí. Comparte cuántas personas hay en cada grupo y sus horarios para revisar si es posible organizar sesiones separadas.',
        'Consultar capacitación',
        'Quisiera conocer la disponibilidad y el alcance de las opciones de capacitación para el personal de mi empresa.',
    ),
}
