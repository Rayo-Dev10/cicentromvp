"""Crea una distribución nueva sin leer credenciales ni alterar la instalación activa."""
import argparse
from pathlib import Path
from shutil import copyfile


def preparar(destino: Path, nuevo: bool = False, estable: bool = False) -> None:
    origen = Path(__file__).resolve().parent
    if destino.exists():
        raise FileExistsError('Elige un directorio de salida nuevo para preservar la versión anterior.')
    apps = destino / 'AppsScript'
    web = destino / 'cicentro-pqrs' / 'web'
    apps.mkdir(parents=True)
    web.mkdir(parents=True)
    base = origen / 'estable' if estable else origen
    copyfile(base / 'Codigo.gs', apps / 'Codigo.gs')
    copyfile(origen / 'index.html', apps / 'index.html')
    if not estable:
        copyfile(origen / 'conservar_rutas.gs', apps / 'conservar_rutas.gs')
    copyfile(origen / 'index.html', web / 'index.html')
    # La actualización conserva el enviar.php con la implementación ya configurada.
    if nuevo:
        copyfile(origen / 'enviar.php', web / 'enviar.php')
    print('Apps Script ·', apps)
    print('ServerByt ·', web)
    if nuevo:
        print('Configura CI_PQRS_EXEC o cicentro-pqrs/pqrs-exec.txt fuera de web.')
    else:
        print('Actualiza primero Apps Script. Copia solo index.html y conserva enviar.php.')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('destino', type=Path)
    p.add_argument('--nuevo', action='store_true', help='Incluir intermediario sin configuración para una instalación desde cero.')
    p.add_argument('--estable', action='store_true', help='Usar la versión 3.1 del registro A:T existente.')
    args = p.parse_args()
    preparar(args.destino, args.nuevo, args.estable)
