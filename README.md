# C.I. Centro Combustibles

[Versión de revisión para el propietario](https://ci-centro-propuesta-comercial.swoonylamb8192.chatgpt.site) · [Guion para gerencia](PRESENTACION.md) · [Arquitectura](docs/arquitectura-v2/README.md)

El sitio corporativo entrega 26 páginas HTML autónomas. La gestión comercial y el portal se habilitan en entornos separados. En la revisión privada, el formulario permite revisar, copiar y descargar una solicitud sin transmitirla. Los enlaces de teléfono y correo abren las aplicaciones del visitante.

## Componentes y versiones

| Directorio | Función |
|---|---|
| `dist/` | Sitio generado en modo revisión. Servir esta carpeta como raíz, con soporte para index.html en cada directorio. |
| `dist/assets/` | Fuentes, logotipo, fotos, estilos y JavaScript originales. Esta carpeta es parte del código fuente. No limpiarla al compilar. |
| `src/` y `build.py` | Rutas, formularios, componentes, contenidos y generación de HTML, metadatos y JSON-LD. |
| [server](server/README.md) | WSGI, solicitudes idempotentes, SQLite, gestión de oportunidades, CSV y avisos opcionales por SMTP. |
| [portal](portal/README.md) | Aplicación separada para acceso, proyectos, entregas e informes por cliente. Requiere servidor, cuentas e importación. |
| [docs](docs/arquitectura-v2/README.md) | Plan, decisiones y criterios. La primera landing se conserva como referencia histórica en docs/historico. |

## Revisión y prueba

Usar Python 3.11 o posterior. El sitio estático no requiere dependencias de terceros ni una cadena de compilación JavaScript. Ejecutar desde la raíz.

```bash
python -B build.py
python -B test_site.py
python -B -m unittest server.test_app -v
python -B build.py --offline
```

La última instrucción produce `portable/` con rutas relativas para abrir su `index.html` sin servidor. En navegadores que aíslan cada archivo local, la transferencia temporal de municipio a cotización puede requerir reingreso. Se puede imprimir la ficha para compartirla sin exponer una ruta local. Para probar la navegación con URLs limpias, usar un servidor local de pruebas restringido a la propia máquina, con raíz en `dist/`.

## Demostración visual en GitHub Pages

El workflow `.github/workflows/pages.yml` publica `dist/` en `https://rayo-dev10.github.io/cicentromvp/` al actualizar `main`. Genera el sitio con `--base-path /cicentromvp` para que las rutas y los recursos funcionen bajo el subdirectorio del repositorio. La demostración usa la versión de revisión: el formulario permite simular y revisar una solicitud, pero no la envía. GitHub Pages es público y no ejecuta el servidor ni el portal.

## Preparación de producción

1. Confirmar contactos, evidencia de servicios y autorización del caso Aris Mining. La presentación interna de minería sustenta la referencia a contratistas de expansión, sin afirmar contrato directo ni resultados de otros proyectos. Usar `--without-case` para retirar por completo esa referencia y su índice.
2. Confirmar textos de privacidad y condiciones, conservación, atención de solicitudes, viabilidad por sede y permisos de los recursos. Revisar la publicación de material ilustrativo y reemplazarlo por fotografía real de campo cuando esté disponible.
3. Para el dominio canónico actual ejecutar `python -B build.py --live`. El comando activa el formulario, genera sitemap.xml y permite indexación de contenido publicable. Si se cambia el dominio, actualizar HOST. Desplegar únicamente la versión ya probada en un entorno con servicio de recepción activado y almacenamiento persistente. No subir esta compilación a un alojamiento puramente estático.
4. Si el portal ya está operativo, añadir el parámetro `--portal` con su origen HTTPS verificado. Mientras se prepara, la demo solo muestra datos sintéticos. Las instrucciones de aislamiento, importación y alta están en [portal](portal/README.md).
5. Probar una solicitud de control, recepción en el registro, aviso al responsable, canal alterno y restauración. Conservar el respaldo de la web previa y una copia recuperable de los datos. El cambio de dominio y la activación de usuarios requieren la decisión comercial correspondiente.

## Descubrimiento y medición

El contenido principal está en el HTML inicial. Cada página incorpora título, descripción, ruta canónica y datos estructurados de organización y, donde corresponda, navegación o servicio. La variante privada utiliza noindex y un archivo robots restrictivo. La variante pública excluye del mapa la demo de CI Pulso y la página de error. No se garantiza una posición o una recomendación de terceros.

En modo público, `ci:actividad` emite en la ventana solo el código de página y el tipo de acción. Se incluyen visitas a soluciones, comparaciones, apertura de evidencia, intención de imprimir ficha, interacción con tirillas, inicio, recepción y atención. No se incluyen campos del formulario. No se conectó ningún servicio externo de analítica. Para evaluar propuestas únicas usar el registro de negocio, no los clics.

## Dirección de marca y procedencia

- La ranita de [C.I. Centro](https://www.cicentro.co/) se conserva en `ranita.webp`. La cabecera usa una variante optimizada. Las imágenes de equipo, flota y vía proceden del mismo sitio. Fuentes directas [marca](https://www.cicentro.co/_astro/logo.B9JoWjpK_2iNnOk.webp), [equipo](https://www.cicentro.co/_astro/ci-centro.DTqDVsny_Z1KfWqO.webp), [flota](https://www.cicentro.co/_astro/hero-2.pM6VKr-o_1a4HdB.webp) y [vía](https://www.cicentro.co/_astro/hero-1.BFTOv2KW_Z2tPQko.webp).
- Se aproximaron colores del archivo actual para diseñar la jerarquía. Índigo #231E5C en marca y navegación, amarillo #FFDF24 en acciones e indicadores y rojo #C11C2C en énfasis y avisos. La tipografía Manrope se sirve en local con su licencia OFL.
- Las escenas de portada, maquinaria, tanque, operador, mina, ruta, tirilla y obra son ilustraciones fotográficas generadas para la propuesta. No son evidencia de clientes ni de activos concretos.
- Páginas de sector y oferta contrastadas con el sitio de C.I. Centro y el material comercial de minería. La revisión técnica de privacidad tiene como referencia la [orientación sobre autorización de la SIC](https://sedeelectronica.sic.gov.co/sites/default/files/boletin-juridico/conceptos/23281341.pdf). El aviso de este proyecto se refiere a las operaciones descritas y requiere validación empresarial.

## Comprobación

Se comprobaron enlaces, destinos, ID de los fragmentos, estructura de metadatos y accesibilidad de las rutas desde Inicio en las cuatro variantes generadas. El ensayo en navegador abarcó el ancho de 26 páginas en 360, 390, 768, 1024 y 1440 píxeles. Se recorrieron menú móvil, caso minero, ficha, simulación de solicitud y tirilla filtrada. Las pruebas funcionales de servidor y portal usan datos locales de ensayo. Quedan pendientes validación con compradores reales, auditoría completa de accesibilidad, métricas con tráfico, operación de correo, copias de seguridad en el alojamiento y conexión al origen de datos corporativo.

