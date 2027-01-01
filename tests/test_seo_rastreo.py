"""Regresión de rastreo sin MySQL. PHP CLI usa un catálogo temporal sin acceso a red."""
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
ROBOTS = "User-agent: *\nAllow: /\nDisallow: /admin\nSitemap: https://ejemplo.invalid/sitemap.xml\n"
CLI = """
require 'layout.php';
require 'cms.php';
$_SERVER['REQUEST_METHOD']=$argv[3];
$cfg=['indexed'=>$argv[2]==='public'];
$db=null;
http_response_code(200);
register_shutdown_function(static function(){fwrite(STDERR,(string)http_response_code());});
cms_public($argv[1]);
"""


@unittest.skipUnless(shutil.which('php'), 'Requiere PHP')
class Rastreo(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.work = Path(tmp.name)
        for script in ('cms.php', 'layout.php'):
            shutil.copy(ROOT / 'production' / script, cls.work)
        pages = cls.work / 'pages'
        pages.mkdir()
        (pages/'catalog.json').write_text(json.dumps({
            'origin': 'https://ejemplo.invalid', 'robots': ROBOTS, 'pages': {}
        }))

    def request(self, path, mode='public', method='GET'):
        response = subprocess.run(['php', '-r', CLI, path, mode, method],
                                  cwd=self.work, check=True, capture_output=True, text=True)
        return int(response.stderr), response.stdout

    def test_robots_usa_catalogo_sin_dependencia_sql(self):
        self.assertEqual(self.request('/robots.txt'), (200, ROBOTS))
        self.assertEqual(self.request('/robots.txt','preview'),(200, "User-agent: *\nDisallow: /\n"))
        self.assertNotIn('<loc>', self.request('/sitemap.xml','preview')[1])
        self.assertEqual(self.request('/llms.txt','preview')[0],404)

    def test_caida_sql_no_simula_retiro_de_contenido(self):
        for path in ('/noticias', '/noticias/', '/noticias/nota/', '/sitemap.xml', '/llms.txt'):
            for method in ('GET','HEAD'):
                with self.subTest(path=path,method=method):
                    self.assertEqual(self.request(path,method=method)[0],503)


if __name__ == '__main__':
    unittest.main()
