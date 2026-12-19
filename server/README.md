# Recepción comercial opcional

El sitio de revisión funciona como contenido estático. Esta aplicación independiente permite operar la ruta de cotización en un servidor propio cuando se apruebe la publicación. **Instalar solo los HTML en un alojamiento estático no activa la recepción.** Se necesitan el HTML de producción con `data-mode="live"`, el servidor y las variables siguientes. Desactivar cualquiera de los dos primeros mecanismos de activación impide completar envíos desde el formulario.

## Entorno

Usar Python 3.11 o posterior, un único host Linux con disco persistente y un usuario de servicio dedicado. El módulo WSGI y las pruebas usan la biblioteca estándar. Para el despliegue descrito, instalar Gunicorn en el entorno virtual del servicio. Ejecutar desde el directorio que contiene `dist/` y `server/`.

```sh
python -B -m unittest server.test_app -v
export CI_LIVE=1
export CI_ORIGIN=https://www.cicentro.co
export CI_DATA_DIR=/var/lib/cicentro-comercial
export CI_TRUST_PROXY=1
gunicorn --workers 2 --bind 127.0.0.1:8040 --timeout 30 server.app:application
```

Establecer el origen HTTPS real, sin ruta. Crear `CI_DATA_DIR` fuera del repositorio con permisos 0700 y propiedad del usuario del servicio. Conservar este directorio entre despliegues. La base `comercial.sqlite3` y los informes no pertenecen al árbol servido. Impedir que otros procesos o usuarios accedan al directorio. Usar disco y respaldos cifrados, asignar acceso mínimo, aprobar plazos de conservación y verificar restauraciones antes de recibir datos reales.

El proxy HTTPS termina TLS y reenvía al servicio mediante el puerto local. Solo el proxy debe poder conectarse a Gunicorn. Con `CI_TRUST_PROXY=1`, sobrescribir siempre `X-Real-IP` con la dirección del cliente obtenida de un origen fiable. Sin esa variable se usa la IP del par inmediato, que puede ser la misma para todos los usuarios. Limitar a 16 KiB el cuerpo, transferirlo con su longitud, imponer límites de tasa y tiempo, preservar `Origin` y `Idempotency-Key`, desactivar la caché del API y evitar registrar cuerpos, cabeceras de autorización, parámetros o datos personales en todas las capas. No exponer el repositorio como directorio estático.

## Comportamiento

- `POST /api/solicitudes` requiere JSON, el origen configurado y `Idempotency-Key` con un UUID generado en el navegador. Se admiten hasta 25 intentos por IP en ventanas fijas de 10 minutos, con alias rotativos. No se guarda la dirección IP como tal.
- La primera recepción devuelve 201 con `{"reference":"CI-…"}` tras confirmar la transacción. La repetición idéntica con la misma clave devuelve 200 con la misma referencia. Una modificación con esa clave devuelve 409. Una nueva solicitud independiente usa otro UUID. El control cubre reintentos de la misma operación, no deduplica todas las solicitudes de la misma empresa.
- Los códigos 400, 403, 405, 411, 413 y 415 distinguen datos o clave inválidos, origen, método, longitud ausente, exceso de tamaño y tipo de contenido. El límite devuelve 429. El modo deshabilitado o un fallo de acceso a datos devuelve 503. El usuario debe conservar su borrador y reintentar.
- No hay consulta de solicitudes por URL ni acceso web administrativo. La base almacena la información presentada, la autorización, la referencia, la clave de reintento, marcas temporales, estado y control de avisos. Validar el texto de tratamiento de datos y los canales antes de activar la recepción.

## Gestión local

Ejecutar como usuario del servicio con el mismo directorio de datos. La consulta muestra referencia, hora de ingreso UTC, estado y avisos pendientes. Reemplazar la referencia del ejemplo por una real.

```sh
python -B -m server.gestion listar --estado recibida
python -B -m server.gestion exportar --referencia CI-0123456789ABCDEF
python -B -m server.gestion estado CI-0123456789ABCDEF viabilidad
python -B -m server.gestion exportar --estado viabilidad
```

Las etapas son `recibida`, `viabilidad`, `en_gestion`, `propuesta`, `ganada` y `descartada`. La exportación genera un CSV con separador de punto y coma en el directorio protegido, con permisos 0600. Contiene datos de contacto. Abrir únicamente en equipos autorizados y retirar el archivo al terminar la gestión. No adjuntar datos de clientes al repositorio ni a documentación pública. La CLI no sustituye un CRM multiusuario.

## Avisos sin datos de contacto

El aviso es opcional. Configurar `CI_NOTIFY=1` en el servidor al recibir nuevas solicitudes y en la tarea de notificación. Los registros previos a su activación no generan avisos retrospectivos. Solo la tarea de notificación necesita `CI_SMTP_HOST`, `CI_SMTP_PORT` (465 por defecto, TLS implícito), `CI_SMTP_USER`, `CI_SMTP_PASSWORD`, `CI_SMTP_FROM` y `CI_SMTP_TO`. Usar un gestor de secretos y una sola dirección de destino interna. Nunca incluir credenciales en el HTML, repositorio o línea de comandos.

Programar con el supervisor del host `python -B -m server.gestion notificar` cada minuto, en el mismo directorio del proyecto y con el mismo usuario, `CI_LIVE=1` y `CI_DATA_DIR`. La tarea toma hasta 20 pendientes, envía solo la referencia y reintenta los fallos con espera progresiva de hasta una hora. El envío es independiente de la confirmación al cliente. Una interrupción justo después del envío podría repetir el aviso, sin duplicar la solicitud. Supervisar el código de salida y los pendientes. Con SMTP apagado, Comercial debe consultar el registro local.

## Comprobaciones previas a publicación

Probar con datos ficticios en una instancia aislada y SMTP deshabilitado. Confirmar que la referencia recibida existe en la CLI, un reintento no duplica, el CSV coincide con el registro y la base sobrevive a un reinicio. Ensayar caída de la base, recuperación desde copia y reversión del sitio por separado. Las pruebas incluidas simulan el servicio WSGI y el avisador, sin abrir puertos, sin enviar correos y sin validar la configuración del proxy o del transporte SMTP real.
