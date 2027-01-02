"""Genera dos raíces independientes de aplicación y dos migraciones limpias."""
import argparse,os,secrets,shutil,subprocess,sys,re
from pathlib import Path
from urllib.parse import urlsplit

SRC=Path(__file__).resolve().parent
ROOT=SRC.parent
def origin(url):
    p=urlsplit(url)
    if p.scheme!='https' or not re.fullmatch('[a-z0-9.-]+',p.netloc) or url!='https://'+p.netloc:raise ValueError('Origen HTTPS sin ruta requerido')
    return url

def package(out,site,portal,pqr,settings=False,index=False):
    site,portal,pqr=map(origin,(site,portal,pqr))
    if len({site,portal,pqr})!=3:raise ValueError('Usar tres orígenes independientes')
    for target in ('site','pulso'):
        name='cicentro-'+target
        dest=out/name
        is_site=target=='site'
        web=dest/'web'
        app=dest/'app'
        web.mkdir(parents=True)
        app.mkdir()
        src=ROOT/'dist/assets'
        for file in ['index.php','htaccess']:
            shutil.copy2(SRC/file,web/('.htaccess' if file=='htaccess' else file))
        files=['layout','auth','db','users']
        if is_site:
            shutil.copy2(SRC/'migrations/seguimiento_comercial.sql',app)
            for module in ('noticias','analitica'):
                shutil.copy2(SRC/(module+'.sql'),app)
            shutil.copy2(SRC/'migrations/lead_attribution.sql',app)
            files+=['ev_drive','ev_catalogo','evidencias']
            files+=['bing','indexnow','pagos_tienda','mapa','inteligencia','inteligencia_metricas','ic_fuentes','ic_diario','gsc_oauth','search_console']
            files+=['noticias','edicion','propuestas','analitica','cms','leads','aviso','notificar','pqrs']
            subprocess.run([sys.executable,'-B',str(ROOT/'build.py'),'--live','--tienda-cms','--host',site,'--portal',portal,
                            '--pqr-url',pqr,'--out',str(app/'pages')],check=True)
            assets=app/'pages/assets'
            (web/'assets').mkdir()
            for f in list(assets.iterdir()):
                # Solo las marcas de la portada forman parte de los recursos
                # públicos. Descartar las imágenes heredadas de fichas retiradas.
                if f.name.lower().startswith('caso-'):
                    f.unlink()
                else:
                    shutil.move(f,web/'assets'/f.name)
            assets.rmdir()
            shutil.copy2(SRC/'evidencias.css',web/'assets/evidencias.css')
            shutil.copy2(SRC/'inteligencia.css',web/'assets/inteligencia.css')
            for module in ('noticias','analitica','mapa'):
                for ext in ('css','js'):
                    shutil.copy2(SRC/(module+'.'+ext),web/'assets')
        else:
            files+=['management','import']
            (app/'pulso').mkdir()
            shutil.copy2(SRC/'pulso/dashboard.php',app/'pulso')
            shutil.copy2(SRC/'pulso/modules.php',app/'pulso')
            shutil.copytree(SRC/'pulso/assets',web/'assets/pulso')
            for filename in ('marca.webp','flota.webp','regular.ttf','bold.ttf','OFL.txt'):
                shutil.copy2(src/filename,web/'assets')
        shutil.copy2(SRC/'console.css',web/'assets')
        for file in files:shutil.copy2(SRC/(file+'.php'),app)
        modules=['common']+(['leads','cms','analitica','noticias'] if is_site else ['pulso'])
        (out/(name+'.sql')).write_text('\n'.join((SRC/(m+'.sql')).read_text() for m in modules))
        if settings:
            host=os.environ[target.upper()+'_DB_HOST']
            db=os.environ[target.upper()+'_DB_NAME']
            if not all(re.fullmatch('[A-Za-z0-9_.-]+',s) for s in (host,db)):raise ValueError('Destino MySQL no válido')
            config=f"""<?php
return [
 'app'=>'{target}', 'origin'=>'{site if is_site else portal}',
 'indexed'=>{'true' if index and is_site else 'false'},
 'local_pqr'=>true, 'pqr'=>'{site}/pqr', 'fallback_pqr'=>'{pqr}/',
 'notify'=>{"['lidercomercial@cicentro.com.co']" if is_site else '[]'},
 'dsn'=>'mysql:host={host};dbname={db};charset=utf8mb4',
 'dbuser'=>'{db}', 'key'=>'{secrets.token_hex(32)}'
];
"""
            (dest/'config.php').write_text(config)
            (dest/'activation.txt').write_text(secrets.token_hex(32))
            (dest/'connection.txt').touch()
            for f in ('config.php','activation.txt','connection.txt'):(dest/f).chmod(0o600)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('out',type=Path)
    p.add_argument('--site',default='https://cicentro.com.co')
    p.add_argument('--portal',default='https://pulso.cicentro.com.co')
    p.add_argument('--pqr',default='https://pqr.rayogestion.com')
    p.add_argument('--initial-config',action='store_true')
    p.add_argument('--index',action='store_true')
    args=p.parse_args()
    package(args.out,args.site,args.portal,args.pqr,args.initial_config,args.index)
