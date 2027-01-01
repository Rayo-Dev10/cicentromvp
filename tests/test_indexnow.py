"""No toca la red. Comprueba el límite público y el cursor de reintento."""
import subprocess
import unittest
from pathlib import Path

class IndexNow(unittest.TestCase):
    def test_publicacion(self):
        subprocess.run(['php','-d','zend.assertions=1','-d','assert.exception=1','-r',"""
        require 'production/indexnow.php';
        $old=['/'=>'1','/noticias/baja/'=>'z'];
        $new=['/'=>'2','/noticias/alta/'=>'x','/pulso/'=>'private','/admin/'=>'private','/pqr/'=>'private','/cotizar/?foo=1'=>'private'];
        $fail=indexnow_advance($old,$new,fn($urls)=>429);
        assert($fail['sent']===0 && $fail['snapshot']===$old);
        $ok=indexnow_advance($old,$new,function($urls){
            assert($urls===['/','/noticias/alta/','/noticias/baja/']);
            return 202;
        });
        assert($ok['sent']===3);
        assert(indexnow_diff($ok['snapshot'],$new)===[]);
        assert(!indexnow_run());
        """],check=True,cwd=Path(__file__).resolve().parents[1])
