"""El proceso de escucha no se instala ni publica artículos durante las pruebas."""
import json
import os
from pathlib import Path
import subprocess
import unittest

SOURCE=Path(__file__).resolve().parents[1]/'production/propuestas.php'


class Buzon(unittest.TestCase):
    def test_inactivo(self):
        env=dict(os.environ)
        env.pop('CI_NOTICIAS_BUZON',None)
        result=subprocess.run(['php',str(SOURCE)],input=b'{}',capture_output=True,env=env)
        self.assertEqual(result.returncode,2)
        self.assertIn('apagado',result.stderr.decode())

    def test_solo_metadatos(self):
        code="""require 'propuestas.php';
        try {echo json_encode(propuesta_validar(stream_get_contents(STDIN)));}
        catch(Throwable $e) {exit(3);}"""
        ok='https://www.minenergia.gov.co/sala-de-prensa/energia'
        def parse(url=ok,title='Cambios en las referencias',**other):
            return subprocess.run(['php','-r',code],cwd=SOURCE.parent,capture_output=True,
                input=json.dumps(dict(url=url,title=title,**other)).encode())
        ref=json.loads(parse().stdout)
        self.assertEqual(ref[0],json.loads(parse(ok+'/').stdout)[0])
        for case in [parse('https://example.org'),parse(ok+'?utm=canal'),
                     parse('https://www.minenergia.gov.co@example.org/ruta'),
                     parse(title='<h1>Titular</h1>'),parse(publish=True)]:
            self.assertEqual(case.returncode,3)

if __name__=='__main__':
    unittest.main()
