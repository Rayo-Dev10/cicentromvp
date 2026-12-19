# CI Pulso · Portal privado opcional

Aplicación Flask y SQLite independiente del sitio corporativo y de la demostración. Sirve cuatro rutas del plan de arquitectura en un dominio exclusivo para clientes. La entrega no contiene cuentas, proyectos, datos de clientes ni claves preconfiguradas.

| Ruta | Función |
|---|---|
| `/acceso` | Autenticación y recuperación asistida. El administrador verifica la identidad por el procedimiento de la empresa y establece una contraseña nueva por consola. |
| `/proyectos` | Proyectos y contratos permitidos, fechas extremas de entrega y hora de publicación. |
| `/entregas` | Filtros por fecha, frente, modalidad, destino y tirilla. Detalle con calidad, novedad y soporte PDF si existe. |
| `/informes` | Suma de galones entregados, agrupación por modalidad y exportación del corte filtrado. |

Los volúmenes son suministros al destino. Para determinar consumo de equipos, inventarios o facturación se requieren fuentes adicionales.

## Instalación en entorno independiente

Desde este directorio, con Python 3.11 o superior y base de zonas horarias del sistema actualizada. Los únicos activos leídos desde el sitio hermano son `../dist/assets/ranita.webp`, `regular.ttf` y `bold.ttf`. Conservar esa ubicación al empaquetar.

```bash
umask 077
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest -v
```

Configure el entorno del servicio y de la consola con un secreto estable en `PULSO_SECRET` generado con un gestor de secretos o con `secrets.token_urlsafe(48)`. Use una clave exclusiva de al menos 40 caracteres. Defina `PULSO_DATA` como una ruta absoluta de un directorio privado de modo 0700 fuera del repositorio. La aplicación crea allí `pulso.sqlite3`. No publique esta carpeta en el servidor web.

```bash
flask --app app init
gunicorn --workers 2 --bind 127.0.0.1:8100 'app:create_app()'
```

Configurar un proxy HTTPS delante del servicio con validación de dominio, límite por origen de intentos de acceso, cabeceras adecuadas, caché desactivada y registros sin parámetros de consulta. La sesión utiliza cookies seguras de host y vence tras 30 minutos sin actividad o a las ocho horas. Hay un límite adicional de siete intentos de acceso por cuenta cada diez minutos. El servicio usa almacenamiento local compartido entre procesos en una sola máquina.

## Operación por consola

Ejemplos con identificadores ficticios. La contraseña se solicita de forma oculta. El código de cliente debe ser único y mantenerse idéntico en sus cuentas y proyectos. Verifique el código, el contrato y el alcance antes de conceder permisos.

```bash
flask --app app admin cuenta compras@empresa.example CLIENTE-EJEMPLO
flask --app app admin proyecto CLIENTE-EJEMPLO C-01 'Obra ejemplo'
flask --app app admin listar
```

Sustituir `ID_PROYECTO` por el identificador aleatorio que imprime la creación del proyecto. El rol `consulta` permite ver entregas, informes y detalle. El rol `informes` agrega descargas CSV y PDF de ese proyecto. Una cuenta no puede asociarse a un proyecto de otro cliente. Un cambio de permisos, clave o habilitación cierra las sesiones de esa persona.

```bash
flask --app app admin permiso compras@empresa.example ID_PROYECTO consulta
flask --app app admin permiso compras@empresa.example ID_PROYECTO informes
flask --app app admin cargar ID_PROYECTO /ruta/privada/lote.csv
flask --app app admin adjuntar ID_PROYECTO T-101 /ruta/privada/soporte.pdf
flask --app app admin retirar compras@empresa.example ID_PROYECTO
flask --app app admin clave compras@empresa.example
flask --app app admin baja compras@empresa.example
flask --app app admin alta compras@empresa.example
```

### Importación

Cada CSV corresponde a un proyecto. Encabezado exacto, UTF-8 y separador de punto y coma. El siguiente registro es ficticio.

```csv
fecha;hora;frente;modalidad;destino;galones;tirilla;remision;calidad;novedad
2026-06-03;08:15;Norte;maquina;EX-04;90,00;T-101;R-40;Control registrado;
```

- Hora local de Bogotá, sin fechas futuras. Modalidad `maquina` o `tanque`. Galones positivos con dos decimales, sin miles y con coma o punto. Solo calidad y novedad pueden quedar vacías.
- Cada tirilla debe ser única dentro de su proyecto. Si varios dispositivos reinician consecutivos, normalice la referencia con el dispositivo y el consecutivo antes de cargar. Una remisión se puede repetir en distintas entregas. Los importes se guardan en centésimas de galón.
- Se admiten hasta 50.000 filas por lote o descarga. Un dato inválido o una repetición rechaza todo el lote y conserva el corte previo. Cada lote válido agrega filas e incrementa la versión. El portal rechaza las exportaciones de un corte desactualizado.
- El administrador puede adjuntar un único soporte PDF por entrega, hasta 5 MB. La aplicación comprueba el encabezado PDF. Verificar identidad documental, autorización y sanidad del archivo antes de la carga. El alcance de acceso al documento es el proyecto y el rol, sin excepciones por persona dentro del mismo rol.

## Puesta en servicio

La tabla `events` registra marcas de tiempo Unix, identificadores internos y acciones de gestión, acceso, detalle y descarga. La exportación registra versión y cantidad de filas. La importación es manual y acumulativa. No hay telemetría, sincronización con SpeedFLOW ni recuperación automática de credenciales por correo. Los cambios históricos requieren una migración auditada. Antes de habilitar datos reales, acordar responsables, política de retención, copias cifradas, restauración probada, canal de asistencia, verificación de identidad y revisión de seguridad del despliegue. Activar el enlace de acceso desde el sitio público solo después de validar el dominio y los permisos.

Las pruebas `unittest` usan el cliente local de Flask sin servidor externo. Cubren dos clientes ficticios, contratos distintos, roles, descargas, expiración, revocación, sesión, errores de carga y cambios de corte.
