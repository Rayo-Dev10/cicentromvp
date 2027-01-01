# Diseño del sitio de C.I. Centro

La portada atiende a responsables de compras y operación en Colombia. La primera acción sigue siendo solicitar una cotización. Los estilos locales de `dist/assets/base.css` fijan Manrope y el ancho del 88 % con máximo de 1.440 px. Se mantienen el índigo #231e5c, tinta #181644, rojo #c11c2c, amarillo #ffdf24 y divisores #d9deeb.

## Actualidad del sector

Después del encabezado de portada, la sección de `production/noticias.php` separa el acceso al archivo y los titulares. Una nota ocupa la fila, con fecha a la derecha. Varias se ordenan por primera publicación en una retícula flexible. A 800 px o menos la fecha precede al titular. La lectura, el enlace y el resumen funcionan sin JavaScript y sin rotación. Los estilos viven en `production/noticias.css`.

## Gestión web

En Noticias, los controles de visibilidad y la selección de Inicio son independientes. Se lee el título aprobado antes de marcarlo. Una fila de selección completa resulta pulsable con teclado o tacto. El estado se expresa en palabras y con una casilla. La configuración nunca muestra un borrador en una página pública.

## Verificación

Revisar con teclado, movimiento reducido y anchos de 320, 390, 768 y 1440 px. Comprobar ausencia de desplazamiento lateral, orden del foco, titulares largos, una selección vacía y varias noticias. Validar la misma selección con una sesión anónima y con la sección apagada.

## Inteligencia comercial

En el sitio oficial, la ruta de administración /admin/inteligencia agrupa seis vistas con enlaces permanentes. Las fechas, la fuente y la cobertura acompañan a las cifras. La búsqueda usa días del Pacífico, las ventas y la medición usan días de Colombia. Un guion indica que falta información. Los colores del área privada y las cifras tabulares de console.css se mantienen. Las tablas tienen encabezados, foco y desplazamiento propio. En pantallas pequeñas, los filtros se apilan y las seis vistas siguen accesibles sin deslizar toda la página. Ninguna recomendación modifica el sitio.

## Sectores y control de contenido

La portada usa las mismas tarjetas que el directorio. Solo la portada baraja sus enlaces visibles por visita. La lista se mueve a la izquierda a 23 px por segundo mientras está en pantalla. El botón de pausa y las flechas miden al menos 44 px. La lectura por teclado, los gestos y la preferencia de reducir movimiento tienen prioridad. El directorio mantiene su orden y sus filtros. Con JavaScript desactivado las tarjetas siguen siendo enlaces navegables.

En Contenido, la publicación, el borrador compartido y la vista previa son estados distintos. Los filtros combinables de la lista de páginas tienen Todos como valor inicial. Descartar requiere confirmación y debe conservar la publicación anterior. La tienda propia en `/tienda/` tiene sección y página independientes del catálogo externo retirado. Requiere que Suministros industriales y Cotizar estén activos. La lista traslada cantidades enteras y referencias a la cotización. Los pagos quedan inhabilitados.
