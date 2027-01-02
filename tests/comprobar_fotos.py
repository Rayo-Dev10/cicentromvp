"""Valida una entrega generada por oficial.py antes de publicarla."""
from pathlib import Path
from urllib.parse import urlsplit
import json
import re
import sys


def verificar(raiz):
    referenciadas = set()
    paginas = list((raiz/'app/pages').rglob('*.html'))
    assert paginas
    creditos = 0
    for path in paginas:
        html = path.read_text()
        assert html.count('<picture') == html.count('</picture>')
        for nombre in re.findall(r'/assets/variantes/[-a-zA-Z0-9_.]+', html):
            recurso = raiz/'web'/nombre[1:]
            assert recurso.is_file(), (path, nombre)
            referenciadas.add(recurso)
        for bloque in re.findall(r'<script type="application/ld\+json">(.*?)</script>',html,re.S):
            for nodo in json.loads(bloque)['@graph']:
                foto = nodo.get('primaryImageOfPage')
                if not foto:
                    continue
                assert foto['width'] and foto['height'] and foto['caption']
                assert (raiz/'web'/urlsplit(foto['contentUrl']).path.lstrip('/')).is_file()
                if foto.get('creditText'):
                    creditos += 1
        for tag in re.findall(r'<img [^>]+>',html):
            if 'data-jpeg=' in tag:
                assert 'alt="' in tag and 'width="' in tag and 'height="' in tag
                assert '.webp' in tag and '.jpg' in tag
        if path.parent == raiz/'app/pages':
            preload = re.search(r'imagesrcset="([^"]+)"',html)
            if preload:
                assert f' srcset="{preload[1]}"' in html
    for recurso in referenciadas:
        head = recurso.read_bytes()[:16]
        if recurso.suffix=='.avif':
            assert head[4:12] == b'ftypavif'
        elif recurso.suffix=='.jpg':
            assert head.startswith(b'\xff\xd8')
        else:
            assert head[8:12] == b'WEBP'
    print(len(paginas), 'plantillas,', creditos, 'con crédito principal')
    for fmt in ['.avif','.jpg','.webp']:
        print(fmt, sum(r.suffix == fmt for r in referenciadas))


if __name__ == '__main__':
    verificar(Path(sys.argv[1]))
