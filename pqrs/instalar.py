"""Crea una distribución nueva sin leer credenciales ni alterar la instalación activa."""
import argparse
from pathlib import Path
from shutil import copyfile


def formulario(origen: Path, estable: bool) -> bytes:
    # Una sola fuente para la identidad, el aviso y el comprobante. El contrato de
    # datos lo decide el paquete, nunca una opción de URL ni el estado del navegador.
    html = (origen / 'index.html').read_bytes()
    marca = b'<main data-pqrs="4">'
    if html.count(marca) != 1:
        raise ValueError('No se pudo identificar inequívocamente el contrato del formulario PQRS.')
    return html.replace(marca, b'<main data-pqrs="3-ticket">') if estable else html


def preparar(destino: Path, nuevo: bool = False, estable: bool = False) -> None:
    origen = Path(__file__).resolve().parent
    if destino.exists():
        raise FileExistsError('Elige un directorio de salida nuevo para preservar la versión anterior.')
    pagina = formulario(origen, estable)
    apps = destino / 'AppsScript'
    web = destino / 'cicentro-pqrs' / 'web'
    apps.mkdir(parents=True)
    web.mkdir(parents=True)
    base = origen / 'estable' if estable else origen
    copyfile(base / 'Codigo.gs', apps / 'Codigo.gs')
    (apps / 'index.html').write_bytes(pagina)
    if not estable:
        copyfile(origen / 'conservar_rutas.gs', apps / 'conservar_rutas.gs')
    (web / 'index.html').write_bytes(pagina)
    # La actualización conserva el enviar.php con la implementación ya configurada.
    if nuevo:
        copyfile(origen / 'enviar.php', web / 'enviar.php')
    print('Apps Script ·', apps)
    print('ServerByt ·', web)
    if nuevo:
        print('Configura CI_PQRS_EXEC o cicentro-pqrs/pqrs-exec.txt fuera de web.')
    elif estable:
        print('Actualiza primero Codigo.gs en la misma implementación de Apps Script. Después copia solo cicentro-pqrs/web/index.html. Conserva enviar.php y la implementación /exec.')
    else:
        print('Actualiza primero Apps Script. Copia solo index.html y conserva enviar.php.')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('destino', type=Path)
    p.add_argument('--nuevo', action='store_true', help='Incluir intermediario sin configuración para una instalación desde cero.')
    p.add_argument('--estable', action='store_true', help='Usar la versión 3.1 del registro A:T existente.')
    args = p.parse_args()
    preparar(args.destino, args.nuevo, args.estable)
