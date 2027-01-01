#!/usr/bin/env python3
"""Convertir un corte de libros XLSX a CSV privado por cliente y proyecto.

Python 3.10+ en un entorno virtual exclusivo. Ejecutar fuera del directorio web.
En esta carpeta, instalar con python -m pip install -r requirements.txt.
El archivo exige versiones exactas y huellas de los paquetes de distribución.
Uso: python normalizar.py mapa.csv --corte AAAA-MM-DD --salida carpeta-nueva
El CSV interno contiene diez columnas. Use --sin-medicion para producir nueve.
La medición es texto privado opcional y no participa en filtros ni coincidencias.
audit/mediciones.jsonl conserva los originales que no caben en el CSV o podrían
interpretarse como fórmulas. No publique el directorio de trabajo ni sus fuentes.

mapa.csv usa el encabezado archivo,miembro,cliente,proyecto,clave
Una fila por proyecto autorizado para cada archivo. archivo es ruta relativa a mapa.csv.
miembro es la ruta de un libro dentro de ZIP, o vacío para un XLSX independiente.
cliente debe ser un identificador único de cliente. proyecto es el valor de PROYECTO.
clave es el nombre único del archivo destino sin extensión. No mezclar cortes.
El proceso no abre enlaces externos, ni lee operadores, soportes o archivos de imágenes.
Las referencias de documentos son datos de negocio, sin deducciones por vecindad.
"""
import argparse
import csv
import hashlib
import io
import json
import os
import re
import unicodedata
import zipfile
from collections import Counter, defaultdict
from datetime import date, datetime, time
from decimal import Decimal as D
from pathlib import Path
from openpyxl import load_workbook

SHEET = 'CONSOLIDADO ENTREGAS'
SOURCE = ['NO. RECIBO','AÑO','FECHA SUMINISTRO','MES','HORA','PLACA','CANTIDAD COMBUSTIBLE (GAL)','PROYECTO']
FIELDS = ['source_ref','delivered_on','delivered_time','front','destination','gallons','remision','ticket','odometer','receipt']
MONTHS = 'ENERO FEBRERO MARZO ABRIL MAYO JUNIO JULIO AGOSTO SEPTIEMBRE OCTUBRE NOVIEMBRE DICIEMBRE'.split()
RECEIPT = re.compile(r'[1-9][0-9]{4}')
GENERIC = re.compile(r'\b(?:SIN|N/?A|S/?N|NN|DESCONOCID[OA]|VARIOS|PENDIENTE|OTROS?|PRUEBA|GENERICO|CANECA|CANECAS|BIDON|RECIPIENTE|TAMBOR|TANQUEO|GALONES?)\b')

def save(path,head,rows):
    with path.open('x',encoding='utf-8',newline='') as f:
        writer=csv.writer(f,lineterminator='\n')
        writer.writerow(head)
        writer.writerows(rows)

def plain(value):
    return '' if value is None else str(value).strip()

def label(s):
    return unicodedata.normalize('NFKD',plain(s).upper()).encode('ascii','ignore').decode()

def equipment_id(destination):
    # Mantener la placa original en la entrega. Solo la comparación omite
    # espacios y guiones de formato. Misma regla que pulso_equipment_id en PHP.
    return re.sub(r'[\s\-\u2010-\u2015\u2212]+','',destination.upper())

def meter_for_csv(value):
    # El marcador "-" aislado no es una fórmula y cabe en la columna privada.
    if (len(value)>64 or re.search(r'[\x00-\x1f\x7f-\x9f]',value)
            or any(unicodedata.category(c)=='Cf' for c in value)
            or (value!='-' and re.match(r'\s*[=+@-]',value))):
        return None
    return value

def require(cond,reason):
    if not cond:raise ValueError(reason)

def number(obj):
    s=plain(obj)
    if re.fullmatch(r'\d{1,3}(?:\.\d{3})+,\d+',s):s=s.replace('.','')
    if not re.fullmatch(r'-?\d{1,15}(?:[,.]\d{1,3})?',s):return None
    return D(s.replace(',','.'))

def loadmap(mapping):
    groups=defaultdict(dict);catalog={}
    with mapping.open(encoding='utf-8-sig',newline='') as f:
        reader=csv.DictReader(f)
        require(reader.fieldnames==['archivo','miembro','cliente','proyecto','clave'],'Cabecera de mapa no válida.')
        for item in reader:
            file=(mapping.parent/item['archivo']).resolve()
            group=(file,item['miembro'])
            owner,project,key=item['cliente'],label(item['proyecto']),item['clave']
            require(owner and project and re.fullmatch(r'[a-z0-9_-]+',key),'Identificadores del mapa no válidos.')
            require(project not in groups[group] and key not in catalog,'Mapa ambiguo o duplicado.')
            groups[group][project]=key
            catalog[key]=(owner,project)
    require(groups,'No hay libros en el mapa.')
    return groups,catalog

def readbooks(mapping,cut):
    groups,catalog=loadmap(mapping)
    source=[];origins=[];hashes=set();measurements={}
    for (path,member),projects in groups.items():
        if member:
            with zipfile.ZipFile(path) as z:raw=z.read(member)
        else:raw=path.read_bytes()
        sha=hashlib.sha256(raw).hexdigest()
        require(sha not in hashes,'Libro repetido en el mapa.')
        hashes.add(sha)
        wb=load_workbook(io.BytesIO(raw),read_only=True,data_only=True,keep_links=False)
        try:
            ws=wb[SHEET]
            ws.reset_dimensions()
            header=False;count=0;has_meter=False
            for n,r in enumerate(ws.iter_rows(values_only=True),1):
                if n<10:continue
                # La columna G es independiente de los campos sujetos a revisión.
                if n==10:
                    has_meter=len(r)>6 and label(r[6]) in ('ODO/HORO METRO','ODOMETRO','HOROMETRO','')
                cells=r[:6]+r[7:] if has_meter else r
                row=(cells+(None,)*8)[:8]
                if not any(plain(x) for x in cells):continue
                if n==10:
                    names=[plain(v).upper() for v in row]
                    if names[0] in ('NO RECIBO','N° RECIBO','N.º RECIBO'):names[0]=SOURCE[0]
                    require(names==SOURCE,'Cabecera del consolidado inesperada.')
                    header=True
                    continue
                require(header and not any(plain(v) for v in cells[8:]),'Estructura de columnas inesperada.')
                group=projects.get(label(row[7]))
                require(group,'Proyecto sin asignación. Revise el mapa antes de continuar.')
                ref=f'{sha}:{SHEET}:{n}'
                source.append((ref,group,row))
                if has_meter and r[6] is not None:measurements[ref]=str(r[6])
                count+=1
            require(header and count,'No se encontraron entregas.')
            origins.append([sha,count,','.join(sorted(projects.values()))])
        finally:wb.close()
    return source,catalog,origins,measurements

def convert(mapping,cut,out,include_meter=True):
    require(cut<=date.today(),'La fecha de corte debe haber transcurrido.')
    require(not out.exists(),'Indique una carpeta de salida nueva.')
    source,catalog,origins,measurements=readbooks(mapping,cut)
    exact=Counter(row for _,_,row in source)
    projects=defaultdict(set); dates=defaultdict(set)
    checked=[]; rejected=set(); details=Counter()
    for ref,group,row in source:
        a,b,c,d,e,f,h,_=row
        reasons=[]
        doc=plain(a)
        day=c.date() if isinstance(c,datetime) else c if isinstance(c,date) else None
        key=(group,day,doc)
        if doc:
            dates[group,doc].add(day)
            projects[doc].add(group)
        if not doc:reasons.append('SIN_REMISION')
        elif not RECEIPT.fullmatch(doc):reasons.append('REMISION_ATIPICA')
        if day is None or day>cut or day.year<1000:reasons.append('FECHA_INVALIDA')
        elif str(day.year)!=plain(b) or MONTHS[day.month-1]!=plain(d).upper():reasons.append('PERIODO_INCONSISTENTE')
        if isinstance(e,datetime):
            if e.date()!=day:reasons.append('FECHA_HORA_INCONSISTENTE')
            e=e.time()
        if not isinstance(e,time) or e.microsecond:reasons.append('HORA_AUSENTE_O_INVALIDA')
        dest=plain(f)
        if (not re.search('[1-9]',dest) or not re.search('[A-Z]',label(dest)) or GENERIC.search(label(dest))
                or len(dest)>160 or re.search(r'^[=+@-]|[\x00-\x1f\x7f]',dest)):
            reasons.append('DESTINO_GENERICO_O_INVALIDO')
        gal=number(h)
        if gal is None or gal<=0:reasons.append('VOLUMEN_INVALIDO')
        if exact[row]>1:reasons.append('COINCIDENCIA_EXACTA')
        checked.append((ref,group,key,day,e,dest,gal,doc,reasons))
    # La misma máquina, segundo y remisión con otro volumen es ambigua.
    # Apartar el documento completo para que el cliente nunca vea un parcial.
    normcounts=Counter((group,day,e,equipment_id(dest),doc)
                       for ref,group,key,day,e,dest,gal,doc,reasons in checked if not reasons)
    for ref,group,key,day,e,dest,gal,doc,reasons in checked:
        if doc and len(dates[group,doc])>1:reasons.append('REMISION_MULTIFECHA')
        if doc and len(projects[doc])>1:reasons.append('REMISION_MULTIPROYECTO')
        if normcounts[group,day,e,equipment_id(dest),doc]>1:reasons.append('DUPLICADO_NORMALIZADO')
        if reasons:rejected.add(key)
    private_meters=[]
    clean=defaultdict(list);removed=[];counts=Counter();totals=defaultdict(D)
    for ref,group,key,day,e,dest,gal,doc,reasons in checked:
        counts[group]+=1
        if gal is not None:totals[group]+=gal
        if key in rejected:
            if not reasons:reasons.append('OTRA_FILA_DE_REMISION_OBSERVADA')
            details.update(reasons)
            removed.append([ref,group,'|'.join(reasons),str(gal) if gal is not None else ''])
        else:
            record=[ref,day.isoformat(),e.isoformat(),'',dest,format(gal,'f'),doc,'']
            if include_meter:
                original=measurements.get(ref,'')
                meter=meter_for_csv(original)
                if meter is None:
                    private_meters.append({'source_ref':ref,'proyecto':group,'odometer':original})
                record.append(meter or '')
            clean[group].append(record+[doc])
    out.mkdir(parents=True,mode=0o700)
    csvdir=out/'clean';csvdir.mkdir()
    audit=out/'audit';audit.mkdir()
    if private_meters:
        with (audit/'mediciones.jsonl').open('x',encoding='utf8') as f:
            for raw_meter in private_meters:
                f.write(json.dumps(raw_meter,ensure_ascii=True)+'\n')
    save(audit/'fuentes.csv',['sha256','filas','proyectos'],origins)
    save(audit/'descartes.csv',['source_ref','proyecto','motivos','galones'],removed)
    stats=[]
    for group in sorted(catalog):
        rows=clean[group]
        require(len(rows)<=30000,'Proyecto superior al máximo de filas admitidas.')
        if rows:save(csvdir/(group+'.csv'),FIELDS if include_meter else FIELDS[:8]+FIELDS[9:],rows)
        amount=sum((D(row[5]) for row in rows),D(0))
        stats.append([group,counts[group],totals[group],len(rows),amount,len(set(r[6] for r in rows)),
                      counts[group]-len(rows),totals[group]-amount])
    save(out/'proyectos.csv',['proyecto','filas','galones','limpias','galones_limpios','remisiones','apartadas','galones_apartados'],stats)
    summary={'mediciones_separadas':len(private_meters),'corte':cut.isoformat(),'proyectos':len(catalog),'lotes':sum(row[3]>0 for row in stats),
             'filas':len(checked),'admitidas':sum(row[3] for row in stats),'remisiones':sum(row[5] for row in stats),
             'galones_admitidos':str(sum(row[4] for row in stats)),'apartadas':len(removed),
             'galones_apartados':str(sum(row[7] for row in stats)),'motivos_no_excluyentes':dict(details),
             'sha256':{p.relative_to(out).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(out.rglob('*')) if p.is_file()}}
    require(summary['admitidas']+summary['apartadas']==len(source),'Pérdida de filas.')
    (out/'control.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    return summary

if __name__=='__main__':
    os.umask(0o077)
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('mapa',type=Path)
    cli.add_argument('--corte',type=date.fromisoformat,required=True)
    cli.add_argument('--salida',type=Path,required=True)
    cli.add_argument('--sin-medicion',action='store_true',help='Omitir la columna interna opcional.')
    args=cli.parse_args()
    summary=convert(args.mapa,args.corte,args.salida,not args.sin_medicion)
    print('Lotes',summary['lotes'],'Admitidas',summary['admitidas'],'Apartadas',summary['apartadas'])
