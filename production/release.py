"""Compila una actualización de aplicaciones existentes sin credenciales, SQL de reinicio ni datos."""
import argparse
import hashlib
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from oficial import prepare
from package import package, ROOT

def release(out: Path):
    if out.exists():
        raise FileExistsError('Elige una carpeta de salida nueva.')
    with tempfile.TemporaryDirectory() as temp:
        root=Path(temp)
        web=root/'actualizacion'
        web.mkdir()
        prepare(web)
        rendered=root/'paquetes'
        package(rendered,'https://portalci.rayogestion.com','https://pulso.rayogestion.com',
                'https://pqr.rayogestion.com')
        for name in ('cicentro-site','cicentro-pulso'):
            shutil.move(rendered/name,web/name)
        pqrs=root/'pqrs'
        subprocess.run([sys.executable,'-B',str(ROOT/'pqrs/instalar.py'),str(pqrs),'--estable'],
                       stdout=subprocess.DEVNULL,check=True)
        shutil.move(pqrs/'AppsScript',web/'AppsScript')
        shutil.move(pqrs/'cicentro-pqrs',web/'cicentro-pqrs')
        checks=[]
        for path in sorted(web.rglob('*')):
            if not path.is_file():
                continue
            rel=path.relative_to(web)
            if path.name.lower().startswith(('client_secret','oauth-client','credentials.json')):
                raise ValueError(rel)
            if path.name in {'config.php','connection.txt','activation.txt','search-console.json','indexable','enviar.php'}:
                raise ValueError(rel)
            if path.suffix=='.sql' and path.name not in {'seguimiento_comercial.sql','noticias.sql','analitica.sql','lead_attribution.sql'}:
                raise ValueError(rel)
            checks.append(hashlib.sha256(path.read_bytes()).hexdigest()+'  '+rel.as_posix())
        (web/'SHA256SUMS').write_text('\n'.join(checks)+'\n')
        shutil.copytree(web,out)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destino',type=Path)
    release(parser.parse_args().destino)
