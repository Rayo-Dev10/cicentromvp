"""Pruebas locales de la ficha. Ejecutar con python -B tests/test_ficha_areas.py -v.

Las pruebas de interacción requieren Playwright y Chromium (o CI_QA_CHROMIUM).
Para comprobar el PDF se utiliza pdftotext. No se escribe en dist ni se contacta
ningún servidor. El navegador recibe únicamente archivos del directorio temporal.
"""
from html.parser import HTMLParser
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from urllib.parse import parse_qs, unquote, urlsplit

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None


ROOT = Path(__file__).resolve().parents[1]
PATH = '/compras/ficha-de-proveedor/'
ORIGIN = 'https://ficha.invalid'
DETAILS = {
    'acpm': 'suministro-de-acpm', 'almacenamiento': 'almacenamiento-de-combustible',
    'mantenimiento': 'mantenimiento-industrial', 'respaldo': 'respaldo-energetico',
    'solar': 'paneles-solares', 'suministros': 'suministros-industriales',
    'formacion': 'formacion', 'calidad': 'control-de-calidad', 'urea': 'urea',
    'lubricantes': 'lubricantes', 'microfiltracion': 'microfiltracion',
}
LINES = set(DETAILS)
FUEL = re.compile(r'\b(?:acpm|di[eé]sel|galones?|tirillas?|carrotanques?)\b|boca de m[aá]quina', re.I)


def build(out, *options):
    subprocess.run([sys.executable, '-B', str(ROOT / 'build.py'), '--out', str(out), *options],
                   cwd=ROOT, check=True, stdout=subprocess.DEVNULL)


class Sheet(HTMLParser):
    """Contrato mínimo que también debe cumplirse con JavaScript desactivado."""
    def __init__(self, path):
        super().__init__()
        self.checkboxes, self.sections, self.related = [], [], set()
        self.active, self.email = None, {}
        self.feed(path.read_text(encoding='utf-8'))

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'input' and attrs.get('name') == 'linea' and attrs.get('type') == 'checkbox':
            self.checkboxes.append(attrs['value'])
        if 'sup-line' in attrs.get('class', '').split() and 'hidden' not in attrs:
            self.active = attrs['id'].removeprefix('linea-')
            self.sections.append(self.active)
        if self.active and tag == 'a' and attrs.get('href', '').startswith('mailto:'):
            self.email[self.active] = urlsplit(attrs['href'])
        self.related.update(attrs.get('data-sup-lines', '').split())

    def handle_endtag(self, tag):
        if tag == 'section':
            self.active = None


class SheetContract(unittest.TestCase):
    def test_global_default_in_all_builds(self):
        for options in [('--live',), ('--base-path', '/cicentromvp'), ('--offline',)]:
            with self.subTest(options=options), tempfile.TemporaryDirectory() as tmp:
                build(tmp, *options)
                sheet = Sheet(Path(tmp) / PATH.strip('/') / 'index.html')
                self.assertTrue(LINES <= set(sheet.checkboxes), LINES - set(sheet.checkboxes))
                self.assertEqual(len(sheet.checkboxes), len(set(sheet.checkboxes)))
                self.assertCountEqual(sheet.sections, sheet.checkboxes)
                self.assertFalse(sheet.related - set(sheet.checkboxes) - {'global', 'selected'})
                if '--live' not in options:
                    self.assertCountEqual(sheet.email, sheet.checkboxes)
                    self.assertTrue(all(url.path == 'lidercomercial@cicentro.com.co' for url in sheet.email.values()))
                    bodies = {parse_qs(url.query)['body'][0] for url in sheet.email.values()}
                    self.assertEqual(len(bodies), len(sheet.email))
                    self.assertNotRegex(unquote(sheet.email['solar'].query), FUEL)


@unittest.skipUnless(sync_playwright, 'Requiere Playwright y Chromium')
class SheetBrowser(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.site = Path(tmp.name).resolve()
        build(cls.site, '--live')
        playwright = sync_playwright().start()
        cls.addClassCleanup(playwright.stop)
        cls.browser = playwright.chromium.launch(executable_path=os.getenv('CI_QA_CHROMIUM'))
        cls.addClassCleanup(cls.browser.close)

    def serve(self, route):
        request = route.request
        if request.method != 'GET' or not request.url.startswith(ORIGIN + '/'):
            return route.abort()
        path = (self.site / unquote(urlsplit(request.url).path).lstrip('/')).resolve()
        if path.is_dir():
            path /= 'index.html'
        if not path.is_relative_to(self.site) or not path.is_file():
            return route.fulfill(status=404, body='')
        route.fulfill(path=path)

    def setUp(self):
        self.page = self.browser.new_page(reduced_motion='reduce', service_workers='block')
        self.addCleanup(self.page.close)
        self.page.route('**/*', self.serve)
        self.page.set_default_timeout(4500)
        self.errors = []
        self.page.on('pageerror', lambda error: self.errors.append(str(error)))
        self.page.add_init_script("""Object.defineProperty(navigator, 'clipboard', {
            value: {writeText: async text => { window.copied = text; }}
        });""")
        self.sheet = self.page.locator('[data-supplier]')
        self.navigate()
        self.order = self.sheet.locator('input[name=linea]').evaluate_all('els => els.map(e => e.value)')
        self.assertTrue(LINES <= set(self.order))

    def tearDown(self):
        self.assertEqual(self.errors, [])

    def navigate(self, query=''):
        self.page.goto(ORIGIN + PATH + query)
        self.sheet.locator('.sup-filter').wait_for(state='visible')

    def toggle(self, slug):
        self.sheet.locator(f'label:has(input[name=linea][value="{slug}"])').click()

    def assert_selection(self, *slugs):
        chosen = [slug for slug in self.order if slug in slugs]
        visible = self.sheet.locator('.sup-line:visible').evaluate_all(
            "els => els.map(e => e.id.replace(/^linea-/, ''))")
        self.assertCountEqual(visible, chosen or self.order)
        checked = self.sheet.locator('input[name=linea]:checked').evaluate_all('els => els.map(e => e.value)')
        self.assertEqual(checked, chosen)
        pressed = self.sheet.locator('[data-sup-reset]').get_attribute('aria-pressed')
        self.assertEqual(pressed, str(not chosen).lower())
        for selector in ['.sup-id', '.sup-keys', '.sup-doc', '.sup-people']:
            self.assertTrue(self.sheet.locator(selector).is_visible(), selector)
        self.assertIn('900.253.903-6', self.sheet.inner_text())
        if slugs:
            self.assertFalse(self.sheet.locator('[data-sup-lines="global"]:visible').count())

    def test_no_script_and_compact_selector(self):
        plain = self.browser.new_page(java_script_enabled=False)
        self.addCleanup(plain.close)
        plain.route('**/*', self.serve)
        plain.goto(ORIGIN + PATH + '?lineas=solar')
        self.assertIn('ficha global', plain.locator('[data-sup-warning]').inner_text())
        self.assertFalse(plain.locator('.sup-filter').is_visible())
        self.page.set_viewport_size({'width': 390, 'height': 800})
        self.navigate('?lineas=solar')
        self.assertFalse(self.sheet.locator('.sup-options').is_visible())
        jump = self.sheet.locator('[data-sup-jump]')
        self.assertLess(jump.bounding_box()['y'], 700)
        self.sheet.locator('.sup-toggle').click()
        self.assertTrue(self.sheet.locator('.sup-options').is_visible())

    def test_all_choices_keep_sector_and_web_channel(self):
        self.navigate('?sector=industria')
        summary = self.page.evaluate("""() => {
            const checks = [...document.querySelectorAll('.sup-options input[name=linea]')];
            const top = document.querySelector('.userlinks a.navbtn');
            const footer = document.querySelector('.sup-offer a.btn');
            const joint = document.querySelector('.sup-feedback a');
            const result = {checked:0, failures:[]};
            for(let mask=0;mask<2**checks.length;mask++){
              const selected=checks.filter((_,i)=>mask&(1<<i)).map(el=>el.value);
              const url=new URL(location.href);
              url.searchParams.set('lineas',selected.join(','));
              history.replaceState(null,'',url);
              window.dispatchEvent(new PopStateEvent('popstate'));
              const visible=[...document.querySelectorAll('.sup-line:not([hidden])')].map(el=>el.id.slice(6));
              const group=selected.length>1;
              const target=new URL(top.href);
              const param=group?'lineas':'linea';
              if(visible.join(',')!==(selected.length?selected:checks.map(el=>el.value)).join(',') ||
                 target.pathname!=='/cotizar/' || target.searchParams.get('sector')!=='industria' ||
                 (target.searchParams.get(param)||'')!==selected.join(',') ||
                 footer.href!==top.href || group===joint.hidden || (group && joint.href!==top.href))
                result.failures.push(mask);
              result.checked++;
            }
            return result;
        }""")
        self.assertEqual(summary['checked'],2**len(self.order))
        self.assertEqual(summary['failures'][:10],[])

    def test_each_area_and_clear_last(self):
        self.assert_selection()
        for slug in self.order:
            with self.subTest(area=slug):
                self.toggle(slug)
                self.assert_selection(slug)
                self.toggle(slug)
                self.assert_selection()

    def test_quote_and_return_for_all_lines(self):
        for slug, detail in DETAILS.items():
            with self.subTest(area=slug):
                self.navigate('?lineas=' + slug)
                line = self.sheet.locator(f'#linea-{slug}')
                self.assertTrue(line.locator(f'a[href="/soluciones/{detail}/"]').first.is_visible())
                quote = line.locator('a[href^="/cotizar/"]').first
                self.assertTrue(quote.is_visible())
                self.assertEqual(parse_qs(urlsplit(quote.get_attribute('href')).query), {'linea': [slug]})
                header = self.page.locator('.userlinks a.navbtn')
                self.assertEqual(header.get_attribute('href'), quote.get_attribute('href'))
                quote.click()
                control = self.page.locator('#cp-cotizar select[name=linea]')
                control.wait_for(state='visible')
                self.assertEqual(control.input_value(), slug)
                closed = self.page.locator('#cp-options:not([open]) > summary')
                if closed.is_visible():
                    closed.click()
                volume = self.page.locator('#cp-cotizar select[name=volumen]')
                self.assertEqual(volume.is_visible(), slug == 'acpm')
                self.assertEqual(volume.is_enabled(), slug == 'acpm')
                back = self.page.locator('#cp-sheet').evaluate('el => el.href')
                self.assertEqual(back, ORIGIN + PATH + '?lineas=' + slug)
                self.page.goto(back)
                self.assert_selection(slug)

    def test_header_combined_quote_with_email_alternative(self):
        self.page.set_viewport_size({'width': 320, 'height': 750})
        header = self.page.locator('.userlinks a.navbtn')
        combined = self.sheet.locator('.sup-feedback a')
        self.assertEqual(header.get_attribute('href'), '/cotizar/')
        self.toggle('solar')
        self.assertFalse(combined.is_visible())
        self.toggle('urea')
        self.assertTrue(combined.is_visible())
        self.assertIn('2 líneas en una solicitud', combined.inner_text())
        self.assertEqual(combined.get_attribute('href'), '/cotizar/?lineas=solar,urea')
        self.assertEqual(header.get_attribute('href'), combined.get_attribute('href'))
        self.assertEqual(self.sheet.locator('.sup-offer a.btn').get_attribute('href'), combined.get_attribute('href'))
        mail = self.sheet.locator('.sup-offer a[data-sup-mail]').get_attribute('href')
        self.assertEqual(urlsplit(mail).scheme, 'mailto')
        body = parse_qs(urlsplit(mail).query)['body'][0]
        self.assertRegex(body, r'(?i)solar')
        self.assertRegex(body, r'(?i)urea')
        self.assertNotRegex(body, FUEL)
        self.assertLessEqual(self.page.evaluate('document.documentElement.scrollWidth'), 321)
        self.page.go_back()
        self.assertEqual(header.get_attribute('href'), '/cotizar/?linea=solar')
        self.assertFalse(combined.is_visible())
        self.sheet.locator('.sup-toggle').click()
        self.sheet.locator('[data-sup-reset]').click()
        self.assertEqual(header.get_attribute('href'), '/cotizar/')

    def test_joint_sector_and_sheet_round_trip(self):
        self.navigate('?lineas=solar&sector=industria')
        self.toggle('acpm')
        expected = {'lineas':['acpm,solar'], 'sector':['industria']}
        for query in ('.sup-feedback a','.sup-offer a.btn','.userlinks a.navbtn'):
            target = self.page.locator(query).get_attribute('href')
            self.assertEqual(parse_qs(urlsplit(target).query),expected)
        self.sheet.locator('[data-share]').click()
        self.page.wait_for_function('window.copied !== undefined')
        self.assertEqual(parse_qs(urlsplit(self.page.evaluate('window.copied')).query),expected)
        self.sheet.locator('.sup-feedback a').click()
        self.assertEqual(self.page.locator('[name=sector]').input_value(),'industria')
        self.assertEqual(self.page.locator('#cp-additional fieldset').count(),1)
        back = self.page.locator('#cp-sheet').evaluate('el=>el.href')
        self.assertEqual(parse_qs(urlsplit(back).query),expected)
        self.page.goto(back)
        self.assert_selection('acpm','solar')

    def test_cms_closed_quote_and_one_available_area(self):
        # Reproducir el HTML ya filtrado que recibiría el navegador.
        original = (self.site / PATH.strip('/') / 'index.html').read_text(encoding='utf-8')
        html = self.page.evaluate("""source => {
            const copy = new DOMParser().parseFromString(source, 'text/html').documentElement;
            copy.querySelectorAll('a[href^="/cotizar/"]').forEach(el => el.remove());
            copy.querySelectorAll('[data-service]').forEach(el => {
                if (!el.dataset.service.includes('paneles-solares')) el.remove();
            });
            return '<!doctype html>' + copy.outerHTML;
        }""", original)
        self.page.route(ORIGIN + PATH + '**', lambda r: r.fulfill(content_type='text/html', body=html))
        self.navigate('?lineas=acpm,urea')
        self.assertTrue(self.sheet.locator('[data-sup-warning]').is_visible())
        self.assertIn('global', self.sheet.locator('[data-sup-warning]').inner_text())
        self.assertEqual(self.sheet.locator('[data-sup-status]').inner_text(), 'Se muestra 1 línea.')
        self.toggle('solar')
        self.assertFalse(self.page.locator('a[href^="/cotizar/"]').count())
        self.assertFalse(self.sheet.locator('.sup-feedback a').count())
        self.assertTrue(self.sheet.locator('.sup-offer a[data-sup-mail]').is_visible())

    def test_multi_history_share_and_reset(self):
        self.navigate('?utm_source=test&lineas=solar,solar,invalid&linea=solar#tmp')
        self.assert_selection('solar')
        self.assertTrue(self.sheet.locator('[data-sup-warning]').is_visible())
        self.toggle('acpm')
        self.assertFalse(self.sheet.locator('[data-sup-warning]').is_visible())
        self.assert_selection('solar', 'acpm')
        self.page.go_back()
        self.assert_selection('solar')
        self.page.go_forward()
        self.assert_selection('solar', 'acpm')
        self.sheet.locator('[data-share]').click()
        self.page.wait_for_function('window.copied !== undefined')
        url = self.page.evaluate('window.copied')
        parts = urlsplit(url)
        self.assertEqual(parts._replace(query='').geturl(), ORIGIN + PATH)
        self.assertEqual(parse_qs(parts.query), {'lineas': [','.join(s for s in self.order if s in {'solar', 'acpm'})]})
        self.page.goto(url)
        self.assert_selection('solar', 'acpm')
        self.sheet.locator('[data-sup-reset]').click()
        self.assert_selection()
        self.assertNotIn('lineas', parse_qs(urlsplit(self.page.url).query))
        self.page.reload()
        self.assert_selection()

    def test_mobile_and_solar_isolation(self):
        self.page.set_viewport_size({'width': 320, 'height': 760})
        self.navigate('?lineas=desconocido&linea=')
        self.assert_selection()
        self.toggle('solar')
        self.assert_selection('solar')
        # La lista de opciones siempre ofrece ACPM. Solo la ficha resultante debe aislarse.
        text = self.sheet.evaluate("""e => Array.from(
            e.querySelectorAll(':scope > :not(.sup-filter), a, img'),
            a => a.getClientRects().length && !a.closest('.sup-filter')
                ? (a.href || a.alt || a.innerText) : ''
        ).join(' ')""")
        self.assertNotRegex(unquote(text), FUEL)
        self.assertRegex(text, r'(?i)solar|fotovoltaic')
        self.assertLessEqual(self.page.evaluate('document.documentElement.scrollWidth'), 321)
        self.sheet.locator('[data-sup-jump]').click()
        self.assertTrue(self.sheet.locator('#linea-solar h2:focus').is_visible())
        self.assertFalse(self.sheet.locator('.sup-people a[href*="liderlogistica"]:visible').count())
        self.page.evaluate('window.print = () => { window.requestedPrint = true; }')
        self.sheet.locator('[data-print]').click()
        self.assertTrue(self.page.evaluate('window.requestedPrint'))

    def test_selected_mail_and_clipboard_fallback(self):
        mail = self.sheet.locator('a[data-sup-mail]:visible').first
        original = mail.get_attribute('href')
        self.page.evaluate("Object.defineProperty(navigator.clipboard, 'writeText', {value: null})")
        self.toggle('solar')
        self.toggle('urea')
        body = parse_qs(urlsplit(mail.get_attribute('href')).query)['body'][0]
        self.assertRegex(body, r'(?i)solar')
        self.assertRegex(body, r'(?i)urea')
        self.assertNotRegex(body, FUEL)
        self.sheet.locator('[data-share]').click()
        self.assertEqual(self.sheet.locator('.printbar [role=status]').inner_text(),
                         ORIGIN + PATH + '?lineas=solar,urea')
        self.sheet.locator('[data-sup-reset]').click()
        self.assertEqual(mail.get_attribute('href'), original)

    @unittest.skipUnless(shutil.which('pdftotext'), 'Requiere pdftotext')
    def test_pdf_matches_selection_and_preserves_view(self):
        self.toggle('solar')
        for slugs, paper in [(('solar',), 'Letter'), (('solar', 'acpm'), 'A4'), ((), 'A4')]:
            if not slugs:
                self.sheet.locator('[data-sup-reset]').click()
            elif 'acpm' in slugs:
                self.toggle('acpm')
            self.assert_selection(*slugs)
            if 'acpm' in slugs:
                self.sheet.locator('#linea-acpm details summary').first.click()
            opened = self.sheet.locator('details[open] summary').all_text_contents()
            pdf = self.page.pdf(format=paper)
            text = subprocess.check_output(['pdftotext', '-', '-'], input=pdf).decode()
            self.assertEqual(self.sheet.locator('details[open] summary').all_text_contents(), opened)
            self.assert_selection(*slugs)
            self.assertIn('900.253.903-6', text)
            for folio in text.strip().split('\f'):
                self.assertIn('Ficha de proveedor', folio)
                self.assertIn('Página', folio)
            self.assertNotRegex(text, r'(?i)copiar enlace|imprimir o guardar PDF|vista global')
            if slugs == ('solar',):
                self.assertNotRegex(text, FUEL)
            compact = ''.join(text.lower().split())
            for slug in slugs or self.order:
                heading = self.sheet.locator(f'#linea-{slug} h2').first.inner_text()
                self.assertIn(''.join(heading.lower().split()), compact)
                answer = self.sheet.locator(f'#linea-{slug} details p').first.text_content()
                self.assertIn(''.join(answer.lower().split()), compact)


if __name__ == '__main__':
    unittest.main()
