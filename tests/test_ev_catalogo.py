"""Controles de integración y ejercicios del catálogo sin credenciales reales."""
import unittest
import shutil
import subprocess
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
APP=ROOT/'production'
def php(name):
    return (APP/(name+'.php')).read_text()

class Catalogo(unittest.TestCase):
    def test_solo_panel_y_acceso_restringido(self):
        router=php('index')
        self.assertLess(router.index("if(!isset($links[$path]))"),router.index("case '/admin/evidencias'"))
        self.assertLess(router.index("hash_equals($_SESSION['csrf']"),router.index("case '/admin/evidencias'"))
        self.assertIn("strlen($_GET['state'])===46",router)
        self.assertIn("str_starts_with($_GET['state'],'ev_')",router)
        self.assertRegex(php('evidencias'),r'ev_drive_guard\(\);\s+header\(.+?\);\s+ev_schema\(\);\s+ev_seed\(\);')
        self.assertIn("===GSC_ADMIN",php('gsc_oauth'))
        self.assertIn("===\x27analistadata@cicentro.com.co\x27",php('layout'))

    def test_inventario_privado_fuera_del_paquete(self):
        script=(APP/'package.py').read_text()
        self.assertNotIn('ev-inicial.json',script)
        self.assertIn('**/ev-inicial.json',(ROOT/'.gitignore').read_text())
        self.assertIn("ev_drive','ev_catalogo','evidencias",script)
        self.assertIn("web/'assets/evidencias.css'",script)
        self.assertIn("__DIR__.'/ev-inicial.json'",php('ev_catalogo'))
        self.assertNotRegex(php('ev_catalogo'),r'(?i)\b(DROP|TRUNCATE|DELETE|BLOB|REPLACE)\b')

    def test_ficha_preserva_decisiones_salvo_cambio_de_fuente(self):
        s=php('ev_catalogo')
        self.assertRegex(s,'drive_id .*ascii_bin NOT NULL UNIQUE')
        self.assertIn('INSERT IGNORE INTO ev_seeds',s)
        self.assertIn("if($initial)return 'conservadas';",s)
        self.assertIn("rights='pendiente', site_sha256=NULL",s)
        self.assertIn("IF(status='archivo','archivo','pendiente')",s)
        self.assertIn("WHERE id=? AND revision=?",s)
        self.assertIn("field('confirmed')!=='1'",s)
        self.assertIn("ev_note($pk,'cambio_drive')",s)
        self.assertIn("hash_file('sha256',$asset)",php('evidencias'))

    @unittest.skipUnless(shutil.which('php'),'Requiere PHP CLI')
    def test_funciones_sin_base_de_datos(self):
        script="""<?php
require 'layout.php';
require 'evidencias.php';
function check_it($cond){if(!$cond)throw new Exception('Contrato inválido');}
$cfg=['app'=>'site','origin'=>'https://cicentro.com.co'];
$user=['role'=>'admin','email'=>GSC_ADMIN,'id'=>1];
check_it(isset(routes()[EV_PANEL]) && gsc_oauth_manage());
$user['role']='editor';
check_it(!isset(routes()[EV_PANEL]) && !gsc_oauth_manage());
$user['role']='admin';$cfg['app']='pulso';
check_it(!isset(routes()[EV_PANEL]) && !gsc_oauth_manage());
check_it(ev_kind('image/webp')==='foto' && ev_kind('application/zip')==='');
check_it(ev_folder('https://drive.google.com/drive/u/2/folders/folder_1234?x=1')==='folder_1234');
foreach (['../folder_1234','https://wrong.example/drive/folders/folder_1234','1'] as $bad){
    try{ev_folder($bad);throw new Exception('ID inválido');}catch(DomainException $ok){}
}
check_it(ev_cover(['source_name'=>'../algo.webp','site_sha256'=>'abc'])==='');
check_it(ev_cover(['source_name'=>'portada.webp','site_sha256'=>null])==='');
echo 'OK';
"""
        result=subprocess.run(['php'],cwd=APP,input=script,text=True,capture_output=True,timeout=10)
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(result.stdout,'OK')

if __name__=='__main__':
    unittest.main()
