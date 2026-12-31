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
        fixture.sql("""$db->exec("UPDATE deliveries SET ticket='INVISIBLE-ZX91' WHERE id=2");""")
        self.password=password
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
        self.assertEqual(len(self.export()[0]), 8)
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
        self.assertEqual(len(self.export('&remision=11002')[0]), 8)
        self.assertIn('100,00', self.deliveries('&remision=11001'))
        self.assertIn('2 entregas · 1 remisión', self.deliveries('&remision=11001'))
        self.submit_admin('meter_disable', project_id=1, batch_id=1, meter_revision=self.revision())
        self.assertEqual(len(self.export()[0]), 8)
        self.submit_admin('meter_enable', status=422, **params)
        params['meter_revision'] = self.revision()
        self.submit_admin('meter_enable', **params)
        self.submit_admin('publish', status=422, batch_id=3, current_id=1, confirm=1)
        self.assertIn('528741,5', self.deliveries())
        self.submit_admin('publish', batch_id=3, current_id=1, confirm=1, confirm_loss=1)
        self.assertEqual(len(self.export()[0]), 8)
        self.submit_admin('restore', status=422, batch_id=1, current_id=3, confirm=1)
        self.submit_admin('restore', batch_id=1, current_id=3, confirm=1, confirm_loss=1)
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

    def test_client_isolation_and_receipt_only(self):
        # La presencia de una tirilla histórica no debe cambiar interfaz ni exportación.
        page = self.deliveries()
        self.assertIn('Remisión (N.º de recibo)',page)
        self.assertIn('6 entregas · 5 remisiones', page)
        self.assertIn('No se encontraron registros',self.deliveries('&documento=INVISIBLE-ZX91'))
        self.assertEqual(len(self.export('&documento=11001')),3)
        self.assertEqual(self.export()[0],['Cliente','Proyecto','Fecha','Hora','Frente','Destino','Galones','Remisión'])
        for result in (page,str(self.export()),self.deliveries('&tirilla=INVISIBLE-ZX91')):
            for word in ('tirilla','invisible-zx91','privado77','otro88','odómetro'):
                self.assertNotIn(word,result.lower())
        self.site.sql("""
            $db->exec("INSERT INTO users(id,name,role,email,password_hash)
                SELECT 3,'Otro cliente','cliente','segundo@example.invalid',password_hash FROM users WHERE id=1;
            INSERT INTO grants_project(user_id,project_id,can_export) VALUES (3,2,1)");
        """)
        other=access.client()
        self.site.post(other,'/ingresar',dict(email='segundo@example.invalid',password=self.password),dest='/entregas')
        for path in ('/entregas','/entregas?csv=1'):
            body=self.site.req(other,path)
            self.assertIn('PRIVADO77',body)
            self.assertNotIn('EQ02',body)
            self.assertNotIn('921731',body)
        for path in ('/entregas?proyecto=1','/entregas?proyecto=1&csv=1'):
            self.site.req(other,path,status=403)

    def ingest(self, rows):
        with (self.site.dir/'prueba.csv').open('w',encoding='utf8',newline='') as f:
            w=csv.writer(f)
            w.writerow('source_ref,delivered_on,delivered_time,front,destination,gallons,remision,ticket,odometer,receipt'.split(','))
            w.writerows(rows)
        return self.site.sql("""require 'app/import.php';
            try { echo ingest($db,1,'prueba.csv',1); }
            catch (DomainException $e) { echo $e->getMessage(); }""")

    def test_import_and_snapshot_comparison(self):
        duplicate = ['origen1','2026-01-04','13:00:00','Norte','EX01',60,'11001','RX12','-','11001']
        other = ['origen2','2026-01-04','13:00:00','Sur','ex – 01',60,'11001','RX13','2880','11001']
        self.assertIn('mismo equipo',self.ingest([duplicate,other]))
        other[5]=70
        self.assertIn('mismo equipo',self.ingest([duplicate,other]))
        self.assertEqual(self.site.sql("echo $db->query('SELECT COUNT(*) FROM batches')->fetchColumn();"),'4')
        other[4]='EX02'
        batch=int(self.ingest([duplicate,other]))
        self.assertEqual(self.site.sql(f"""echo $db->query("SELECT GROUP_CONCAT(odometer ORDER BY id) FROM deliveries WHERE batch_id={batch}")->fetchColumn();"""),'-,2880')
        # Un archivo importado antes de este control también debe validarse al publicarlo.
        self.site.sql(f"""$db->exec("UPDATE deliveries SET destination='ex-01' WHERE batch_id={batch}");""")
        self.submit_admin('publish',status=422,batch_id=batch,current_id=1,confirm=1,confirm_loss=1)
        self.assertIn('mismo equipo',self.site.req(self.admin,'/admin/datos?lote='+str(batch)))
        # Un volumen acumulado mayor no compensa la pérdida de una remisión.
        additions=[
            ['r'+str(i),day,clock,'',f'eq-0{i}',gal,rem,'','-',rem]
            for i,day,clock,gal,rem in [
              (1,'2026-01-04','13:00:00','40','11001'), (2,'2026-01-04','12:00:00','60','11001'),
              (3,'2026-01-04','11:00:00','25','11002'), (4,'2026-01-03','15:00:00','25','11003'),
              (5,'2026-01-05','12:00:00','25','11004'), (6,'2026-01-06','12:00:00','25','11005'),
              (7,'2026-01-09','12:00:00','200','11006')]]
        partial=additions[:5]+additions[6:]
        partial[1]=list(partial[1]); partial[1][5]='49.985'
        partial_id=int(self.ingest(partial))
        page=self.site.req(self.admin,'/admin/datos?lote='+str(partial_id))
        for expected in ('Entregas ausentes 1','Remisiones afectadas 2','Días que desaparecerán 1','Volumen retirado 35,015 gal','name="confirm_loss"'):
            self.assertIn(expected,page)
        self.submit_admin('publish',status=422,batch_id=partial_id,current_id=1,confirm=1)
        self.assertIn('EQ06',self.deliveries())
        full_id=int(self.ingest(additions))
        page=self.site.req(self.admin,'/admin/datos?lote='+str(full_id))
        self.assertNotIn('name="confirm_loss"',page)
        self.submit_admin('publish',batch_id=full_id,current_id=1,confirm=1)
        self.assertIn('7 entregas · 6 remisiones',self.deliveries())
        self.assertIn('400,00',self.deliveries())
        self.submit_admin('publish',status=422,batch_id=partial_id,current_id=1,confirm=1,confirm_loss=1)
        self.submit_admin('publish',batch_id=partial_id,current_id=full_id,confirm=1,confirm_loss=1)
        self.assertIn('pulso.batch.coverage_loss',self.site.req(self.admin,'/admin/actividad'))
        self.assertIn('6 entregas · 5 remisiones',self.deliveries())

    def test_meter_start_and_invalid_readings(self):
        self.site.sql("""$db->exec("UPDATE deliveries SET delivered_time='14:00:00',odometer='921902' WHERE id=3;
            UPDATE deliveries SET odometer='-' WHERE id=6");""")
        self.submit_admin('meter_enable',project_id=1,batch_id=1,confirm_meter=1,
                          meter_revision=self.revision(),meter_from_id=2)
        page=self.deliveries()
        self.assertIn('528741,5',page)
        self.assertIn('921902',page)
        self.assertNotIn('498720',page)
        rows=self.export()
        self.assertEqual(len(rows[0]),9)
        self.assertNotIn('Tirilla',rows[0])
        self.assertEqual([row[-1] for row in rows[1:] if row[-1]],['921902','528741,5'])
        self.assertNotIn('INVISIBLE-ZX91',str(rows))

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
