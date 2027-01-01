"""Pruebas aisladas de demanda, atribución y montos de oportunidades ganadas.

CI_QA_MYSQL_PORT=3307 python -B tests/test_inteligencia_metricas.py -v
Solo usa datos sintéticos y una base efímera de MySQL/MariaDB en 127.0.0.1.
"""
import json
import os
from pathlib import Path
import secrets
import subprocess
import unittest

PROD = Path(__file__).resolve().parents[1] / 'production'
PORT = os.getenv('CI_QA_MYSQL_PORT')
DB = r"""
$name=getenv('CI_STATS_TEST_DB');
if(!preg_match('/^ic_test_[a-f0-9]{16}$/D',$name)) exit(1);
$db=new PDO('mysql:host=127.0.0.1;port='.(int)getenv('CI_QA_MYSQL_PORT').';charset=utf8mb4',
    getenv('CI_QA_MYSQL_USER')?:'root',getenv('CI_QA_MYSQL_PASS')?:'',
    [PDO::ATTR_ERRMODE=>PDO::ERRMODE_EXCEPTION, PDO::ATTR_EMULATE_PREPARES=>false]);
$db->exec("SET time_zone='-05:00'");
"""
APP = DB + r"""
$db->exec("USE `$name`");
require 'inteligencia_metricas.php';
function ref_test(int $n): string { return sprintf('CI-%016X',$n); }
function fixture(int $n,string $stage,string $json,string $time='2027-01-01 12:00:00'): void {
    global $db;
    $db->prepare('INSERT INTO leads(reference,token,payload,stage,created_at,updated_at)
        VALUES(?,?,?,?,?,?)')->execute([ref_test($n),'test-'.$n,$json,$stage,$time,$time]);
}
function snapshot(): array {
    global $db;
    return ic_metricas($db,'2027-01-01','2027-01-01');
}
function rejects(callable $f): bool {
    try {$f();return false;} catch (DomainException $e) {return true;}
}
"""


@unittest.skipUnless(PORT, 'Configure CI_QA_MYSQL_PORT para habilitar la prueba aislada.')
class Metricas(unittest.TestCase):
    def setUp(self):
        self.env = dict(os.environ, CI_STATS_TEST_DB='ic_test_' + secrets.token_hex(8))
        self.run_php(DB + '$db->exec("CREATE DATABASE `$name` CHARACTER SET utf8mb4");')
        self.addCleanup(self.run_php, DB + '$db->exec("DROP DATABASE `$name`");')

    def run_php(self, source):
        return subprocess.run(['php', '-d', 'display_errors=stderr', '-r', source], cwd=PROD, env=self.env, check=True,
                              stdout=subprocess.PIPE, text=True).stdout

    def run_case(self, code, with_leads=True):
        sql = '$db->exec(file_get_contents("leads.sql"));' if with_leads else ''
        return json.loads(self.run_php(APP + sql + code))

    def test_instalacion_parcial_y_periodo_sin_datos(self):
        missing, empty, invalid = self.run_case(r"""
$missing=snapshot();
$db->exec(file_get_contents("leads.sql"));
$db->exec("DROP TABLE IF EXISTS lead_attribution");
echo json_encode([$missing,snapshot(),[
  rejects(fn()=>ic_metricas($db,'2027-02-29','2027-03-01')),
  rejects(fn()=>ic_metricas($db,'2027-01-02','2027-01-01')),
  rejects(fn()=>ic_metricas($db,'2027-1-1','2027-01-01'))
]]);
""", with_leads=False)
        self.assertFalse(missing['disponible'])
        self.assertTrue(empty['disponible'])
        self.assertFalse(empty['atribucion'])
        self.assertFalse(empty['valores'])
        self.assertEqual(empty['servicios'], [])
        self.assertEqual(empty['total']['solicitudes'], 0)
        self.assertIsNone(empty['total']['tasa'])
        self.assertIsNone(empty['total']['cop'])
        self.assertEqual(invalid, [True, True, True])

    def test_fechas_bogota_anteriores_sin_canal_y_sin_identificadores(self):
        rows = self.run_case(r"""
fixture(1,'recibida','{}','2027-01-01 04:59:59');
fixture(2,'ganada','{"modalidad":"maquina","sector":"agro","telefono":"privado"}','2027-01-01 05:00:00');
fixture(3,'propuesta','{"modalidad":"tanque","sector":"agro","email":"privado"}','2027-01-02 04:59:59');
fixture(4,'en_gestion','{}','2027-01-02 05:00:00');
fixture(5,'descartada','privado');
fixture(6,'viabilidad','{"linea":"privado","sector":"privado","adicionales":[{"linea":"privado"}]}');
echo json_encode(snapshot());
""")
        self.assertNotIn('privado', json.dumps(rows))
        self.assertNotIn('CI-0000', json.dumps(rows))
        self.assertEqual(rows['total']['solicitudes'], 4)
        self.assertEqual(rows['total']['ganada'], 1)
        self.assertEqual(rows['total']['propuesta'], 1)
        self.assertEqual(rows['total']['atribuidas'], 0)
        self.assertEqual(rows['total']['tasa'], 25)
        self.assertEqual(rows['fuentes'][0]['id'], 'sin_atribucion')
        self.assertEqual(rows['paginas'][0]['id'], 'sin_pagina')
        self.assertEqual({x['id']:x['solicitudes'] for x in rows['servicios']}['acpm'], 2)

    def test_cohorte_servicios_adicionales_enlaces_y_valores_parciales(self):
        rows = self.run_case(r"""
ic_valor_instalar($db);
fixture(1,'ganada','{"linea":"solar","sector":"agro","adicionales":[{"linea":"urea","notas":"privado"},{"linea":"urea"}]}');
fixture(2,'ganada','{"linea":"solar","sector":"agro"}');
fixture(3,'recibida','{"linea":"urea","sector":"mineria"}');
fixture(4,'ganada','{"linea":"acpm","sector":"mineria"}');
fixture(5,'en_gestion','{"linea":"acpm","sector":"otro"}');
$ins=$db->prepare('INSERT INTO lead_attribution(reference,source,landing,notice_version,created_at) VALUES(?,?,?,1,UTC_TIMESTAMP())');
$ins->execute([ref_test(1),'google','/soluciones/paneles-solares/']);
$ins->execute([ref_test(2),'google','/noticias/']);
$ins->execute([ref_test(3),'comercial','/admin/privado/']);
$ins->execute([ref_test(4),'privado','/soluciones/?privado']);
ic_valor_guardar($db,ref_test(1),2500000,0);
ic_valor_guardar($db,ref_test(4),1750000,0);
echo json_encode(snapshot());
""")
        self.assertTrue(rows['valores'])
        self.assertTrue(rows['atribucion'])
        self.assertEqual(rows['total']['solicitudes'], 5)
        self.assertEqual(rows['total']['atribuidas'], 3)
        self.assertEqual(rows['total']['cop'], 4250000)
        self.assertEqual(rows['total']['con_valor'], 2)
        self.assertEqual(rows['total']['ganada'], 3)
        self.assertEqual(rows['total']['tasa'], 60)
        self.assertNotIn('privado', json.dumps(rows))
        for field in ['servicios', 'sectores', 'fuentes', 'paginas']:
            self.assertEqual(sum(r['solicitudes'] for r in rows[field]), 5)
            self.assertEqual(sum(r['cop'] or 0 for r in rows[field]), 4250000)
        sources={r['id']:r for r in rows['fuentes']}
        self.assertEqual(sources['google']['cop'], 2500000)
        self.assertEqual(sources['google']['ganada'], 2)
        self.assertEqual(sources['sin_atribucion']['solicitudes'], 2)
        pages={r['id']:r for r in rows['paginas']}
        self.assertEqual(pages['sin_pagina']['solicitudes'], 3)
        services={r['id']:r for r in rows['servicios']}
        self.assertEqual(services['urea']['solicitudes'], 1)
        self.assertEqual(services['urea']['interes'], 2)
        self.assertIsNone(services['urea']['cop'])

    def test_guardado_concurrente_retiro_y_reapertura(self):
        results = self.run_case(r"""
fixture(1,'ganada','{"linea":"solar"}');
fixture(2,'propuesta','{}');
$ref=ref_test(1);
ic_valor_instalar($db);
ic_valor_instalar($db);
$deny=[
    rejects(fn()=>ic_valor_guardar($db,ref_test(2),1,0)),
    rejects(fn()=>ic_valor_guardar($db,ref_test(3),1,0)),
    rejects(fn()=>ic_valor_guardar($db,$ref,0,0)),
    rejects(fn()=>ic_valor_guardar($db,$ref,-1,0)),
    rejects(fn()=>ic_valor_guardar($db,$ref,1000000000000000,0))
];
ic_valor_guardar($db,$ref,200000,0);
$deny[]=rejects(fn()=>ic_valor_guardar($db,$ref,100000,0));
$original=ic_valor_leer($db,$ref);
$db->beginTransaction();
ic_valor_guardar($db,$ref,98000,1);
$db->rollBack();
$restored=ic_valor_leer($db,$ref);
ic_valor_guardar($db,$ref,null,1);
$cleared=ic_valor_leer($db,$ref);
$version=ic_valor_revision($db,$ref);
$deny[]=rejects(fn()=>ic_valor_guardar($db,$ref,1,0));
ic_valor_guardar($db,$ref,999999999999999,2);
$rows=ic_valores_ganadas($db,'2027-01-01','2027-01-01');
$db->exec("UPDATE leads SET stage='en_gestion'");
$after=snapshot();
echo json_encode([$deny,$original,$restored,$cleared,$version,$rows,$after['total']['cop'],
    $db->query('SELECT MAX(revision) FROM leads')->fetchColumn()]);
""")
        deny, original, restored, cleared, version, rows, after, rev = results
        self.assertEqual(deny, [True] * 7)
        self.assertEqual([original, restored, cleared, version], [200000, 200000, None, 2])
        self.assertEqual(rows, [{'referencia':'CI-0000000000000001','fecha':'2027-01-01',
                                 'revision':3,'cop':999999999999999}])
        self.assertIsNone(after)
        self.assertEqual(rev, 1)

    def test_grupos_multilinea_distintos_y_tasas_sin_base(self):
        rows = self.run_case(r"""
$db->beginTransaction();
for($i=1;$i<=500;$i++){
    $line=$i%2 ? 'solar' : 'mantenimiento';
    fixture($i,'propuesta',json_encode(['linea'=>'acpm','sector'=>'infraestructura',
        'adicionales'=>[['linea'=>$line],['linea'=>'calidad']]]));
}
$db->commit();
echo json_encode(snapshot());
""")
        self.assertEqual(rows['total']['solicitudes'], 500)
        self.assertEqual(rows['total']['propuesta'], 500)
        self.assertEqual(rows['total']['tasa'], 0)
        lines = {r['id']: r for r in rows['servicios']}
        self.assertEqual(lines['acpm']['solicitudes'], 500)
        for line, n in [('calidad',500), ('solar',250), ('mantenimiento',250)]:
            self.assertEqual(lines[line]['interes'], n)
            self.assertEqual(lines[line]['solicitudes'], 0)
            self.assertIsNone(lines[line]['tasa'])
            self.assertIsNone(lines[line]['cop'])

    def test_paginacion_estable_de_ganadas(self):
        first, second = self.run_case(r"""
ic_valor_instalar($db);
for($i=1;$i<=25;$i++) fixture($i,'ganada','{}');
echo json_encode([ic_valores_ganadas($db,'2027-01-01','2027-01-01'),
                  ic_valores_ganadas($db,'2027-01-01','2027-01-01',2)]);
""")
        self.assertEqual([len(first), len(second)], [20, 5])
        self.assertEqual(len({r['referencia'] for r in first + second}), 25)


if __name__ == '__main__':
    unittest.main()
