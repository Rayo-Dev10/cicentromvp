"""Empaqueta el dominio corporativo sin cambiar la instalación temporal."""
import argparse
import shutil
import tempfile
from pathlib import Path

from package import SRC, package
from imagenes import optimizar


def prepare(out: Path, index: bool = False):
    dest = out / 'cicentro-oficial'
    if dest.exists():
        raise FileExistsError('Genera la versión en un destino nuevo.')
    with tempfile.TemporaryDirectory() as tmp:
        package(Path(tmp), 'https://cicentro.com.co', 'https://pulso.rayogestion.com',
                'https://pqr.rayogestion.com')
        shutil.copytree(Path(tmp) / 'cicentro-site', dest)
    app, web = dest / 'app', dest / 'web'
    # La cola sigue siendo única. Para un despliegue autónomo se programa solo este ejecutable.
    (app / 'aviso.php').rename(app / 'procesar_cola.php')
    (app / 'db.php').rename(app / 'connection.php')
    (web / 'index.php').rename(app / 'site.php')
    shutil.copy2(SRC / 'oficial/index.php', web / 'index.php')
    shutil.copy2(SRC / 'oficial/db.php', app / 'db.php')
    if index:
        (app / 'indexable').write_text('1\n')
    optimizar(dest)
    return dest


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('out', type=Path)
    parser.add_argument('--index', action='store_true')
    opts = parser.parse_args()
    prepare(opts.out, opts.index)
