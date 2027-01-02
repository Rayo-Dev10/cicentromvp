"""Variantes de entrega para el sitio oficial. Conserva originales y créditos."""
import hashlib
import re
import shutil
import subprocess
import tempfile
from pathlib import Path


def optimizar(dest):
    exe = shutil.which('magick') or shutil.which('convert')
    if not exe:
        print('Sin ImageMagick, se conservan los originales.')
        return
    assets = dest / 'web/assets'
    cache = assets / 'variantes'
    cache.mkdir(exist_ok=True)
    (cache / '.htaccess').write_text('<IfModule mod_mime.c>\nAddType image/avif .avif\n</IfModule>\n<IfModule mod_headers.c>\nHeader set Cache-Control "public, max-age=31536000, immutable"\n</IfModule>\n')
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

    # Sólo fotografías opacas. Rechazar conversiones más pesadas, sin codificador
    # AV1 o sin una imagen AVIF decodificable. Los originales siguen en la web.
    ffmpeg = shutil.which('ffmpeg')
    encoded = {}

    def render(source, extension):
        key = (source, extension)
        if key in encoded:
            return encoded[key]
        result = None
        if extension == 'jpg':
            data = subprocess.check_output([exe, str(source), '-resize', '1360x>', '-strip',
                                            '-sampling-factor', '4:2:0', '-quality', '84', 'jpg:-'])
        else:
            data = b''
            if ffmpeg and source.stat().st_size >= 14000:
                with tempfile.TemporaryDirectory() as tmp:
                    output = Path(tmp) / 'photo.avif'
                    args = [ffmpeg, '-v', 'error', '-nostdin', '-i', str(source), '-map_metadata',
                            '-1', '-frames:v', '1', '-pix_fmt', 'yuv420p', '-c:v', 'libaom-av1',
                            '-still-picture', '1', '-cpu-used', '6', '-crf', '28', '-threads', '2', str(output)]
                    if subprocess.run(args).returncode == 0 and output.is_file():
                        if output.stat().st_size < source.stat().st_size * .9:
                            check = [ffmpeg, '-v', 'error', '-xerror', '-nostdin', '-i',
                                     str(output), '-frames:v', '1', '-f', 'null', '-']
                            if subprocess.run(check).returncode == 0:
                                data = output.read_bytes()
        if data:
            filename = f'{source.stem}-{hashlib.sha256(data).hexdigest()[:14]}.{extension}'
            (cache / filename).write_bytes(data)
            result = '/assets/variantes/' + filename
        encoded[key] = result
        return result

    def avif_candidates(srcset):
        result = []
        for candidate in srcset.split(', '):
            url, width = candidate.split()
            alt = render(dest / 'web' / url.split('?')[0].lstrip('/'), 'avif')
            if not alt:
                return ''
            result.append(f'{alt} {width}')
        return ', '.join(result)

    def picture(match):
        tag = image(match)
        name = match['name']
        if 'data-photo' not in tag or name.startswith('marca') or name in ('tirilla.webp','ranita.webp'):
            return tag
        srcset = re.search(r' srcset="([^"]+)"', tag)
        sizes = re.search(r' sizes="([^"]+)"', tag)
        avif = avif_candidates(srcset[1]) if srcset else render(assets / name, 'avif')
        backup = render(assets / name, 'jpg')
        tag = tag.replace('<img ', f'<img data-jpeg="{backup}" ', 1)
        if not avif:
            return tag
        hint = sizes[0] if sizes else ''
        return f'<picture class="ci-photo"><source type="image/avif" srcset="{avif}"{hint}>{tag}</picture>'

    cover = ', '.join(f'{url} {width}w' for width in (840, 1360)
                      if (url := variant('portada.webp', width)))
    if cover:
        cover += ', /assets/portada.webp?v=' + hashlib.sha256((assets / 'portada.webp').read_bytes()).hexdigest()[:12] + ' 1942w'
    avif_cover = avif_candidates(cover) if cover else ''
    for path in pages.rglob('*.html'):
        html = path.read_text()
        html = re.sub(r'<img [^>]*?src="(?P<src>/assets/(?P<name>[\w-]+\.webp)[^"]*)"[^>]*?width="(\d+)"[^>]*>', picture, html)
        if cover:
            kind = 'avif' if avif_cover else 'webp'
            hint = avif_cover or cover
            html = re.sub(r'as="image" type="image/webp" href="/assets/portada\.webp[^"]*"',
                          f'as="image" imagesrcset="{hint}" imagesizes="100vw" type="image/{kind}"', html)
        path.write_text(html)
