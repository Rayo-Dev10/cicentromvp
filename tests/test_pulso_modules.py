"""Permisos y lecturas en una base local desechable, sin servicios externos.

CI_QA_MYSQL_PORT=3308 python -B tests/test_pulso_modules.py -v
Usa el mismo entorno de ensayo que tests/access.py. Las funciones de muestra
solo se instalan en el directorio temporal de la prueba.
"""
import csv
import re
import secrets
import unittest
try:
    from . import access
except ImportError:
    import access


@unittest.skipUnless(access.PORT, 'Configure CI_QA_MYSQL_PORT para el motor local de ensayo.')
class Portal(unittest.TestCase):
    def setUp(self):
        fixture = access.Access('test_access')
        self.addCleanup(fixture.doCleanups)
        fixture.setUp()
        self.site = fixture
        self.admin, self.person = access.client(), access.client()
        password = secrets.token_hex(16)
        fixture.post(self.admin, '/inicializar', dict(email=access.ADMIN, code=fixture.install_code,
                     newpassword=password, repeat=password), dest='/ingresar')
        fixture.post(self.admin, '/ingresar', dict(email=access.ADMIN, password=password), dest='/verificar')
        otp = fixture.capture(access.ADMIN, r'\b(\d{8})\b')
        fixture.post(self.admin, '/verificar', dict(code=otp), dest='/admin')
        fixture.sql("""
        $db->exec("INSERT INTO users(id,name,role,email,password_hash)
            SELECT 2,'Cuenta de prueba','cliente','cliente@example.invalid',password_hash FROM users WHERE id=1;
          INSERT INTO clients(id,name) VALUES (1,'Empresa A'),(2,'Empresa B');
          INSERT INTO projects(id,client_id,name) VALUES(1,1,'Norte'),(2,2,'Ajeno'),(3,1,'Sur');
          INSERT INTO grants_project(user_id,project_id,can_export) VALUES (2,1,1),(2,3,0);
          INSERT INTO batches(id,project_id,file_hash,status,row_count,volume) VALUES
            (1,1,REPEAT('1',64),'published',6,200),(2,2,REPEAT('2',64),'published',1,25),
            (3,1,REPEAT('3',64),'draft',1,75),(4,3,REPEAT('4',64),'published',1,25);
          INSERT INTO deliveries(id,batch_id,project_id,source_ref,delivered_on,delivered_time,
             destination,gallons,remision,receipt,odometer) VALUES
            (1,1,1,'a1','2026-01-04','13:00:00','EQ01',40,'11001','11001','498720'),
            (2,1,1,'a2','2026-01-04','12:00:00','EQ02',60,'11001','11001','528741.5'),
            (3,1,1,'a3','2026-01-04','11:00:00','EQ03',25,'11002','11002','657892'),
            (4,1,1,'a4','2026-01-03','15:00:00','EQ04',25,'11003','11003','715832'),
            (5,1,1,'a5','2026-01-05','12:00:00','EQ05',25,'11004','11004','1'),
            (6,1,1,'a6','2026-01-06','12:00:00','EQ06',25,'11005','11005','PENDIENTE'),
            (7,2,2,'b1','2026-01-07','12:00:00','PRIVADO77',25,'12001','12001','921731'),
            (8,3,1,'c1','2026-01-08','12:00:00','OTRO88',75,'13001','13001','527891'),
            (9,4,3,'d1','2026-01-09','12:00:00','EQ09',25,'14001','14001',NULL)");
        """)
        fixture.post(self.person, '/ingresar', dict(email=access.CLIENT, password=password), dest='/entregas')

    def deliveries(self, extra=''):
        return self.site.req(self.person, '/entregas?proyecto=1'+extra)

    def export(self, extra=''):
        return list(csv.reader(self.deliveries('&csv=1'+extra).lstrip('\ufeff').splitlines(), delimiter=';'))

    def submit_admin(self, action, status=303, **params):
        self.site.post(self.admin, '/admin/datos', dict(action=action, **params), status=status)

    def revision(self):
        page = self.site.req(self.admin, '/admin/datos?lote=1')
        self.assertIn('ID de entrega', page)
        self.assertNotIn('528741', page)
        return re.search('name="meter_revision" value="([0-9]+)"', page)[1]

    def test_visibility(self):
        self.assertIn('ticket,odometer,receipt', self.site.req(self.admin, '/admin/datos?plantilla=1'))
        self.assertIn('puede ser parcial', self.deliveries())
        self.assertNotIn('Odómetro', self.deliveries())
        self.assertNotIn('528741', self.deliveries())
        self.assertEqual(len(self.export()[0]), 9)
        for path in ('/entregas?proyecto=2', '/entregas?csv=1', '/entregas?proyecto=3&csv=1'):
            self.site.req(self.person, path, status=403)
        params = dict(project_id=1, batch_id=1, confirm_meter=1, meter_revision=self.revision(), meter_from_id=2)
        self.site.req(self.admin, '/admin/datos', dict(params, action='meter_enable'), status=403)
        for change in [dict(confirm_meter=0), dict(meter_from_id=7), dict(meter_from_id=8)]:
            self.submit_admin('meter_enable', status=422, **dict(params, **change))
        self.submit_admin('meter_enable', **params)
        page = self.deliveries()
        self.assertIn('528741,5', page)
        self.assertEqual(page.count('Odómetro'), 1)
        for text in ['498720', '657892', '715832', 'PENDIENTE', 'PRIVADO77', '921731', 'OTRO88', '527891']:
            self.assertNotIn(text, page)
        visible = self.export()
        self.assertEqual([row[-1] for row in visible[1:] if row[-1]], ['528741,5'])
        self.assertEqual(len(self.export('&remision=11002')[0]), 9)
        self.assertIn('100,00', self.deliveries('&remision=11001'))
        self.assertIn('2 entregas · 1 remisión', self.deliveries('&remision=11001'))
        self.submit_admin('meter_disable', project_id=1, batch_id=1, meter_revision=self.revision())
        self.assertEqual(len(self.export()[0]), 9)
        self.submit_admin('meter_enable', status=422, **params)
        params['meter_revision'] = self.revision()
        self.submit_admin('meter_enable', **params)
        self.submit_admin('publish', batch_id=3, current_id=1, confirm=1)
        self.assertEqual(len(self.export()[0]), 9)
        self.submit_admin('restore', batch_id=1, current_id=3, confirm=1)
        self.assertNotIn('Odómetro', self.deliveries())
        self.submit_admin('meter_enable', status=422, **params)
        self.submit_admin('meter_enable', **dict(params, meter_revision=self.revision()))
        self.submit_admin('withdraw', batch_id=1, current_id=1, confirm=1)
        self.submit_admin('restore', batch_id=1, current_id=0, confirm=1)
        self.assertNotIn('Odómetro', self.deliveries())
        events = self.site.req(self.admin, '/admin/actividad')
        for word in ('pulso.meter.enable', 'pulso.meter.reset', 'pulso.meter.disable',
                     'entregas.solicitud_csv', 'entregas.csv_generado', 'project:1/rows:6'):
            self.assertIn(word, events)
        self.assertNotIn('528741', events)

    def test_module_gate(self):
        self.site.sql("""$db->exec("INSERT INTO client_modules(client_id,module_key,enabled)
            VALUES(1,'ejemplo',0),(2,'ejemplo',1),(1,'desconocido',1)");""")
        self.assertNotIn('Prueba-autorizada', self.deliveries())
        module = self.site.dir/'app/pulso/modules.php'
        original = module.read_text()
        self.assertIn('const CI_PULSO_SECTIONS = [];', original)
        # Una implementación ficticia, registrada exclusivamente en esta copia temporal.
        module.write_text(original.replace('const CI_PULSO_SECTIONS = [];', """
        const CI_PULSO_SECTIONS = ['ejemplo'=>'seccion_ejemplo'];
        function seccion_ejemplo(PDO $db,array $grant): void {
            echo 'Prueba-autorizada-'.$grant['project_id'].'-'.$grant['batch_id'];
        }
        """))
        self.assertNotIn('Prueba-autorizada', self.deliveries())
        self.site.sql("""$db->exec("UPDATE client_modules SET enabled=1 WHERE client_id=1 AND module_key='ejemplo'");""")
        self.assertIn('Prueba-autorizada-1-1', self.deliveries())
        self.assertNotIn('Prueba-autorizada', self.site.req(self.person, '/entregas'))
        self.assertNotIn('Prueba-autorizada', self.site.req(self.admin, '/entregas?proyecto=1'))
        self.site.req(self.person, '/entregas?proyecto=2', status=403)
        self.submit_admin('revoke', user_id=2, project_id=1)
        self.site.req(self.person,'/entregas?proyecto=1',status=303,dest='/ingresar')


if __name__ == '__main__':
    unittest.main()
