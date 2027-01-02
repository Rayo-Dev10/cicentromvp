"""Variantes de entrega para el sitio oficial. Conserva originales y créditos."""
import hashlib
import re
import shutil
import subprocess


def optimizar(dest):
    exe = shutil.which('magick') or shutil.which('convert')
    if not exe:
        print('Sin ImageMagick, se conservan los originales.')
        return
    assets = dest / 'web/assets'
    cache = assets / 'variantes'
    cache.mkdir(exist_ok=True)
    (cache / '.htaccess').write_text('<IfModule mod_headers.c>\nHeader set Cache-Control "public, max-age=31536000, immutable"\n</IfModule>\n')
    pages = dest / 'app/pages'
    variants = {}

    def variant(src, width):
        key = (src, width)
        if key not in variants:
            source = assets / src
            data = subprocess.check_output([exe, str(source), '-resize', f'{width}x>',
                                            '-quality', '81', 'webp:-'])
            if len(data) >= source.stat().st_size * .91:
                variants[key] = None
            else:
                name = f'opt-{source.stem}-{hashlib.sha256(data).hexdigest()[:14]}.webp'
                (cache / name).write_bytes(data)
                variants[key] = '/assets/variantes/' + name
        return variants[key]

    def image(match):
        tag = match[0]
        if 'srcset=' in tag:
            return tag
        name = match['name']
        if name == 'portada.webp':
            return tag.replace(' src=', f' srcset="{cover}" sizes="100vw" src=') if cover else tag
        if name.startswith('marca-empresa-') or name == 'marca.webp':
            size = re.search(r'width="(\d+)"', tag)
            if size:
                url = variant(name, 160 if name == 'marca.webp' else int(size[1])*2)
                if url:
                    return tag.replace(' src=', f' srcset="{url} 1x" src=')
        if int(match[3]) > 480 and name.startswith(('linea-', 'sector-')) and 'loading="lazy"' in tag:
            url = variant(name, 480)
            if url:
                return tag.replace(' src=', f' srcset="{url} 480w, {match[1]} {match[3]}w" sizes="(max-width: 720px) 94vw, 33vw" src=')
        return tag

    cover = ', '.join(f'{url} {width}w' for width in (840, 1360)
                      if (url := variant('portada.webp', width)))
    if cover:
        cover += ', /assets/portada.webp?v=' + hashlib.sha256((assets / 'portada.webp').read_bytes()).hexdigest()[:12] + ' 1942w'
    for path in pages.rglob('*.html'):
        html = path.read_text()
        html = re.sub(r'<img [^>]*?src="(?P<src>/assets/(?P<name>[\w-]+\.webp)[^"]*)"[^>]*?width="(\d+)"[^>]*>', image, html)
        if cover:
            html = html.replace('as="image" type="image/webp" href="/assets/portada.webp',
                                f'as="image" imagesrcset="{cover}" imagesizes="100vw" type="image/webp" href="/assets/portada.webp')
        path.write_text(html)
