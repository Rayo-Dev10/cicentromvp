"""Pruebas del importador con libros y recibos ficticios, sin acceso a clientes."""
import csv
from datetime import date, time
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'production/tools'))
try:
    from openpyxl import Workbook
    import normalizar
except ModuleNotFoundError as err:
    if err.name!='openpyxl':raise
    raise unittest.SkipTest('Se requiere openpyxl para crear los libros de ensayo.') from err


class Consolidado(unittest.TestCase):
    def load(self, rows, meter=True, skip=False, first='NO. RECIBO'):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root=Path(tmp.name)
        book=Workbook()
        sheet=book.active
        sheet.title='CONSOLIDADO ENTREGAS'
        for _ in range(9):sheet.append([None])
        header=normalizar.SOURCE.copy()
        header[0]=first
        if meter:header.insert(6,'ODO/HORO METRO')
        sheet.append(header)
        for receipt,clock,plate,value,gallons in rows:
            row=[receipt,2025,date(2025,1,2),'ENERO',clock,plate,gallons,'Proyecto A']
            if meter:row.insert(6,value)
            sheet.append(row)
        book.save(root/'test.xlsx')
        book.close()
        mapping=root/'mapa.csv'
        mapping.write_text('archivo,miembro,cliente,proyecto,clave\ntest.xlsx,,uno,Proyecto A,proyecto-a\n',encoding='utf8')
        out=root/'result'
        result=normalizar.convert(mapping,date(2025,1,2),out,include_meter=not skip)
        def csv_rows(path):
            if not path.exists():return []
            with path.open(encoding='utf8',newline='') as f:return list(csv.DictReader(f))
        return result,csv_rows(out/'clean/proyecto-a.csv'),out

    def test_duplicated_equipment_excludes_whole_document_only(self):
        report,clean,_=self.load([
            [12345,time(9),'EX01','-',60],
            [12345,time(9),'ex – 01',1254,'60,000'],
            [12345,time(9),'EX02',1254,30],
            [12346,time(9),'EX01','-',25],
            [12346,time(9),'EX02',646,50],
            [12346,time(9,1),'EX01',647,20]])
        self.assertEqual((report['admitidas'],report['apartadas'],report['remisiones']),(3,3,1))
        self.assertEqual(report['motivos_no_excluyentes']['DUPLICADO_NORMALIZADO'],2)
        self.assertEqual(report['motivos_no_excluyentes']['OTRA_FILA_DE_REMISION_OBSERVADA'],1)
        self.assertEqual(report['galones_admitidos'],'95')
        self.assertEqual([r['odometer'] for r in clean],['-','646','647'])
        self.assertTrue(all(r['remision']==r['receipt']=='12346' for r in clean))

    def test_inconsistent_volumes_same_equipment(self):
        report,clean,_=self.load([[12345,time(1),'A-1','',90],[12345,time(1),'a1','',95]])
        self.assertEqual(report['apartadas'],2)
        self.assertEqual(clean,[])

    def test_private_meters_and_first_field(self):
        values=['-','+345','@value','5'*65,'lectura\nilegible',9450.5,'PENDIENTE']
        rows=[[12345,time(7,i),'EQ01',val,12.4] for i,val in enumerate(values)]
        report,clean,out=self.load(rows,first='NO RECIBO')
        self.assertEqual((report['admitidas'],report['mediciones_separadas']),(7,4))
        self.assertEqual([r['odometer'] for r in clean],['-','','','','','9450.5','PENDIENTE'])
        self.assertTrue(all(r['remision']==r['receipt']=='12345' and not r['ticket'] for r in clean))
        priv=[json.loads(s) for s in (out/'audit/mediciones.jsonl').read_text().splitlines()]
        self.assertEqual([r['odometer'] for r in priv],values[1:5])
        self.assertEqual([r['source_ref'] for r in priv],[r['source_ref'] for r in clean[1:5]])
        with self.assertRaisesRegex(ValueError,'Cabecera'):
            self.load(rows,first='OTRO DOCUMENTO')
        report,clean,out=self.load(rows,skip=True)
        self.assertNotIn('odometer',clean[0])
        self.assertFalse((out/'audit/mediciones.jsonl').exists())
        _,clean,_=self.load(rows,meter=False)
        self.assertTrue(all(r['odometer']=='' for r in clean))

    def test_invalid_receipt_and_destination_stay_out(self):
        report,clean,_=self.load([[None,time(1),'A-1','-',90],
                                    [12345,time(2),'SIN PLACA','-',95],
                                    [12346,time(3),'A-2','-',1]])
        self.assertEqual(report['apartadas'],2)
        self.assertEqual([r['receipt'] for r in clean],['12346'])


if __name__=='__main__':
    unittest.main()
