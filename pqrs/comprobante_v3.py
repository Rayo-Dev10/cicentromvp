"""Aplica el comprobante de index.html sobre la plantilla 3 sin cambiar el contrato de envío."""
from pathlib import Path
import argparse
import hashlib

# Solo aceptamos la plantilla independiente exacta. La página /pqr/ ya está procesada por PHP.
ORIGINAL = '5ba24c004506e58bf2989fdaf64e5300ad2de4ba922ea752715b4447b065d47a'


def fragmento(texto: str, inicio: str, fin: str) -> str:
    pos = texto.index(inicio)
    return texto[pos:texto.index(fin, pos) + len(fin)]


def preparar(original: Path, destino: Path) -> None:
    if destino.exists():
        raise FileExistsError('Usa una ruta de salida nueva. Conserva el archivo anterior.')
    if hashlib.sha256(original.read_bytes()).hexdigest() != ORIGINAL:
        raise ValueError('La plantilla de origen no es la versión 3 verificada. Se conservó el original.')
    actual = Path(__file__).with_name('index.html').read_text(encoding='utf-8')
    previo = original.read_text(encoding='utf-8')
    pagina = previo[previo.index('<!doctype html>'):]
    html = fragmento(actual, '<article hidden', '</article>')
    css = fragmento(actual, '/* Comprobante PQRS */', '/* Fin comprobante */')
    js = fragmento(actual, '// Inicio de comprobante.', '// Fin de comprobante')
    recibo = fragmento(pagina, 'const id=result.id;', 'window.scrollTo(0,0)')
    pagina = pagina.replace(fragmento(pagina, '<article hidden', '</article>'), html, 1)
    pagina = pagina.replace(recibo, 'receipt(result)', 1)
    pagina = pagina.replace('</style>', css + '\n</style>', 1)
    pagina = pagina.replace('<script>', '<script>\n' + js + '\n', 1)
    # La presentación anterior no tiene el resguardo de la versión 4 ante un script interrumpido.
    pagina = pagina.replace('<main>', '<main data-pqrs="3-ticket">', 1)
    pagina = pagina.replace('<title>', '<meta name="referrer" content="no-referrer"><meta name="robots" content="noindex,nofollow"><title>', 1)
    pagina = pagina.replace('<form novalidate>', (
        '<div id="alternate" style="padding:22px">Activa JavaScript para diligenciar la solicitud '
        'o <a href="https://cicentro.com.co/atencion/">consulta los canales de atención</a>.</div>'
        '<form novalidate hidden method="post" action="./enviar.php"><fieldset id="form-fields" disabled>'
    ), 1).replace('</nav></form>', '</nav></fieldset></form>', 1)
    pagina = pagina.replace('</script>', (
        ';if(typeof f.onsubmit==="function"){q("#form-fields").disabled=false;'
        'f.hidden=false;q("#alternate").hidden=true}</script>'
    ), 1)
    destino.parent.mkdir(parents=True, exist_ok=True)
    with destino.open('x', encoding='utf-8', newline='\n') as out:
        out.write(pagina)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('original', type=Path)
    parser.add_argument('destino', type=Path)
    args = parser.parse_args()
    preparar(args.original, args.destino)
