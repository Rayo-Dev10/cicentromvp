"""Sitio C.I. Centro. Genera páginas completas con Python 3.10+, sin dependencias."""
from pathlib import Path
from html import escape as esc, unescape
import re, json, shutil, argparse
from urllib.parse import urlsplit
ROOT=Path(__file__).resolve().parent
SRC=ROOT/'src'
args=argparse.ArgumentParser()
args.add_argument('--portal', help='Origen HTTPS real del portal habilitado')
args.add_argument('--live',action='store_true',help='Permite indexación y envío al servidor de solicitudes')
args.add_argument('--offline',action='store_true',help='Genera una copia navegable desde archivos en portable/')
args.add_argument('--without-case',action='store_true',help='Retira las referencias a empresas y proyectos')
args.add_argument('--base-path',default='',help='Prefijo de ruta para alojamientos bajo un subdirectorio')
args.add_argument('--out',type=Path,help='Directorio para publicar, separado de las fuentes')
args.add_argument('--host',help='Origen HTTPS público sin ruta')
args.add_argument('--pqr-url',default='https://pqr.rayogestion.com/',help='Enlace HTTPS al formulario de PQRS')
opt=args.parse_args()
if opt.live and opt.offline:args.error('La copia offline requiere contacto directo')
BASE_PATH=opt.base_path.rstrip('/')
if opt.base_path and (not re.fullmatch(r'(?:/[A-Za-z0-9._~-]+)+',BASE_PATH) or any(part in ('.','..') for part in BASE_PATH.split('/')[1:])):
 args.error('El prefijo de ruta debe contener segmentos URL simples, por ejemplo /cicentromvp')
if BASE_PATH and opt.offline:args.error('--base-path no se combina con la copia offline')
LIVE=opt.live
if opt.portal:
 host=urlsplit(opt.portal)
 if not LIVE or host.scheme!='https' or not host.hostname or host.username or host.password or host.path not in ('','/') or host.query or host.fragment:
  args.error('El portal requiere --live y un origen HTTPS sin credenciales ni parámetros')
CASE=not opt.without_case
def origin(value):
 parsed=urlsplit(value)
 if parsed.scheme!='https' or not parsed.hostname or parsed.username or parsed.password or parsed.path not in ('','/') or parsed.query or parsed.fragment:
  args.error('Se requiere un origen HTTPS sin ruta ni credenciales')
 return value.rstrip('/')
HOST=origin(opt.host or ('https://rayo-dev10.github.io' if BASE_PATH else 'https://cicentro.com.co'))+BASE_PATH
PQR=origin(opt.pqr_url)+'/'
UNIVERSIDAD='https://universidadcicentro.com/'
SUMINISTROS='https://suministros.cicentro.co/'
PORTAL=origin(opt.portal or 'https://pulso.cicentro.com.co')+'/ingresar'
OUT=opt.out or ROOT/('portable' if opt.offline else 'dist')
OUT.mkdir(exist_ok=True,parents=True)
ASSETS=ROOT/'dist/assets'
if (OUT/'assets').resolve()!=ASSETS.resolve():
 (OUT/'assets').mkdir(exist_ok=True)
 for f in ASSETS.iterdir():
  if f.is_file() and f.name not in ('pulso.css','pulso.js') and (CASE or not f.name.startswith('caso-')):
   shutil.copy2(f,OUT/'assets'/f.name)
paths={};titles={};pages={}
for row in (SRC/'rutas.txt').read_text().splitlines():
 i,url,title=row.split('|')
 paths[int(i)]=url.rstrip('/')+'/'
 titles[int(i)]=title
SECTOR_IDS=(5,6,7,17,27,28,29,30,31,32,33)
CASE_IDS=(9,23,34,35,36,37,38)
modules={**dict.fromkeys(SECTOR_IDS,'sectores'),**dict.fromkeys(CASE_IDS,'casos'),**dict.fromkeys((20,24,25),'guias'),
         10:'pulso',PQR:'pqr',UNIVERSIDAD:'universidad',SUMINISTROS:'suministros'}
def mod(i):
 name=modules.get(i)
 return f' data-module="{name}"' if name else ''
def enabled(i):
 if i in CASE_IDS:return CASE
 return LIVE or i not in (10,SUMINISTROS)
# Al reutilizar el directorio, retirar las antiguas rutas desactivadas.
(OUT/'pulso/demo/index.html').unlink(missing_ok=True)
for i,path in paths.items():
 if not enabled(i):(OUT/path.strip('/')/'index.html').unlink(missing_ok=True)
titles.update({1:'Combustible para obras, minería e industria',2:'Suministro de ACPM',6:'ACPM para minería',7:'Combustible para obras viales',10:'CI Pulso',12:'Nuestra empresa',14:'Cotizar combustible',15:'Canales de atención',17:'Suministro para industria'})
icons={
'pin':'<path d="M20 10c0 5-8 12-8 12S4 15 4 10a8 8 0 0 1 16 0Z"/><circle cx="12" cy="10" r="2.8"/>',
'doc':'<path d="M5 2h10l5 5v15H5zM14 2v6h6M9 12h7M9 16h5"/>',
'pulse':'<path d="M2 12h5l3-9 4 18 3-9h5"/>',
'headset':'<path d="M3 15V11a9 9 0 0 1 18 0v5q0 5-5 5h-3M3 12h4v6H5q-2 0-2-2zM21 12h-4v6h3"/>',
'chev':'<path d="m6 9 6 6 6-6"/>',
'guide':'<path d="M2 4q5-2 10 1 5-3 10-1v15q-5-2-10 1-5-3-10-1zM12 5v15"/>',
'arr':'<path d="M4 12h16m-7-7 7 7-7 7"/>',
'plus':'<path d="M5 12h14M12 5v14"/>',
'check':'<path d="m4 12 5 5L20 6"/>',
'phone':'<path d="m5 3 4-1 2 6-3 2a14 14 0 0 0 6 6l2-3 6 2-1 4q-1 4-6 2A21 21 0 0 1 3 9Q1 4 5 3Z"/>',
'mail':'<rect x="2" y="4" width="20" height="16" rx="2"/><path d="m3 6 9 7 9-7"/>',
'menu':'<path d="M3 6h18M3 12h18M3 18h18"/>',
'close':'<path d="M5 5l14 14M5 19 19 5"/>',
'print':'<path d="M6 8V2h12v6M6 17H2V8h20v9h-4M6 14h12v8H6zM17 11h1"/>',
'link':'<path d="m10 13 4-4m-4 8-2 2a4 4 0 1 1-6-6l5-5a4 4 0 0 1 6 0m1-3 2-2a4 4 0 1 1 6 6l-5 5a4 4 0 0 1-6 0"/>',
'truck':'<path d="M1 17V5h13v12H8M14 9h5l4 5v3h-2m-7 0h3M1 17h3"/><circle cx="6" cy="17" r="2"/><circle cx="19" cy="17" r="2"/>',
'fuel':'<path d="M2 21h13M4 21V3h9v18M4 10h9m0 3h2q2 0 2 2v2a2 2 0 0 0 4 0V8l-4-4M18 6v4h3"/>',
}
def ic(name):return f'<svg class="ic" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">{icons[name]}</svg>'
def href(i):
 return i if isinstance(i,str) else paths[i]
def a(i,s='',cls='',params=''):
 if not enabled(i):return ''
 if not params:
  if i==15 and s in ('Consultar un soporte','Contactar a Logística','Reportar una diferencia','Solicitar revisión'):params='#logistica'
  if i==12 and s=='Ubicar la sede':params='#sede'
 return f'<a{mod(i)} href="{esc(href(i)+params)}" class="{cls}">{s or titles[i]}</a>'
def ct(i,s,kind='',q=''):return a(i,s,'btn '+kind,q)
def links(*btns):return '<div class="actions">'+''.join(btns)+'</div>'
def kicker(t):return f'<div class="kicker">{t}</div>'
def page(i,desc,body):
 if enabled(i):pages[i]=(desc,body)
def photo(pic,alt='',cl='',early=False):
 if not alt and not cl:
  alt={'maquina':'Entrega de combustible a una excavadora','tanque':'Tanques de almacenamiento','operador':'Operario en el equipo de suministro','tirilla':'Comprobante de una entrega de combustible','flota':'Carrotanques en la base de C.I. Centro','equipo':'Equipo de C.I. Centro','ruta':'Carrotanque en una vía de montaña','campo-energia':'Equipo de generación eléctrica'}.get(pic,'')
 return f'<img class="{cl}" src="/assets/{pic}.webp" alt="{esc(alt)}" '+('fetchpriority="high"' if early else 'loading="lazy"')+' decoding="async">'
def mast(label,title,desc,actions='',image='',style=''):
 return f'<section class="mast {style} {"withpic" if image else ""}"><div class="wrap"><div>{kicker(label)}<h1>{title}</h1><p>{desc}</p>{actions}</div>{photo(image,early=True) if image else ""}</div></section>'
def morecases(i):
 return '<section class="wrap band" data-module="casos">'+kicker('Experiencia en campo')+'<h2>Proyectos de suministro</h2>'+case_links(i)+'</section>' if CASE else ''
def nextlinks(t,*items):
 items=[i for i in items if enabled(i[0])]
 if not items:return ''
 return '<section class="next wrap"><h2>'+t+'</h2><div>'+''.join(a(i,s+ic('plus')) for i,s in items)+'</div></section>'
def notes(label,title,rows):
 return '<section class="wrap band duo top"><div>'+kicker(label)+'<h2>'+title+'</h2></div><div class="rows">'+''.join(f'<div><h3>{t}</h3><p>{s}</p></div>' for t,s in rows)+'</div></section>'
def story(pic,label,h,txt,actions='',reverse=False,alt=''):
 return '<section '+('id="sede" ' if label=='Nuestra base' else '')+'class="wrap band duo story '+('reverse' if reverse else '')+'">'+photo(pic,alt)+'<div>'+kicker(label)+'<h2>'+h+'</h2><p>'+txt+'</p>'+actions+'</div></section>'
def quote(title='Revisemos tu proyecto',query='',s='Cuéntanos dónde necesitas el combustible y quién lo recibe. Si aún no conoces el volumen, podemos empezar con los datos de tu obra.'):
 return '<section class="pitch"><div class="wrap"><div><h2>'+title+'</h2><p>'+s+'</p></div>'+ct(14,'Solicitar cotización','',query)+'</div></section>'
def cards(rows):
 return '<div class="scenes">'+''.join(a(i,photo(pic)+f'<div><h3>{h}</h3><p>{p}</p></div>','scene') for i,pic,h,p in rows)+'</div>'
def nav(pageid):
 navitems=[(2,'Soluciones',[(3,'ACPM a boca de máquina'),(4,'ACPM a tanque'),(21,'Almacenamiento y mantenimiento'),(22,'Respaldo energético')]),(5,'Sectores',sector_menu()),(8,'Cómo entregamos',[]),(10,'CI Pulso',[]),(12,'Empresa',[(16,'Ficha para Compras'),(26,'Calidad y seguridad'),(23,'Experiencias'),(24,'Guías técnicas')])]
 body=''
 for i,n,sub in navitems:
  if not enabled(i):continue
  sub=[(j,b) for j,b in sub if enabled(j)]
  exp='<button class="expand" aria-label="Más de '+n+'" aria-expanded="false" aria-controls="drop'+str(i)+'">'+ic('chev')+'</button><div class="drop" hidden id="drop'+str(i)+'">'+''.join(a(*z) for z in sub)+'</div>' if sub else ''
  on='active' if i==pageid or pageid in dict(sub) else ''
  body+=f'<div{mod(i)} class="navgroup {on}">'+a(i,n)+exp+'</div>'
 return f'''<a class="skip" href="#main">Saltar al contenido</a>
<header class="bar"><div class="wrap navrow"><a class="logo" href="/" aria-label="C.I. Centro Combustibles · Inicio">{photo('marca','C.I. Centro Combustibles',early=True)}</a>
<nav aria-label="Principal" id="nav">{body}<div class="onlymob">{a(13,'Cobertura')}{a(15,'Atención')}{a(PQR,'Radicar PQRS')}{a(16,'Ficha para Compras')}{a(24,'Guías técnicas')}</div></nav>
<div class="userlinks">{a(15,ic('headset')+'Atención','att')}{ct(14,'Cotizar','navbtn',sector_params(pageid))}<button id="burger" aria-label="Menú principal" aria-expanded="false" aria-controls="nav">{ic('menu')}{ic('close')}</button></div></div></header>'''
def footer():
 def col(n,ls):return '<div><h3>'+n+'</h3>'+''.join(a(i,t) for i,t in ls if CASE or i!=23)+'</div>'
 return f'''<footer><div class="wrap">
<div class="footgrid"><div><h3>C.I. Centro Combustibles</h3><p>Km 11, vía al Magdalena<br>Manizales, Caldas · Colombia</p><a href="tel:+573128711065">+57 312 871 1065</a><a href="mailto:comercial@cicentro.com.co">comercial@cicentro.com.co</a></div>
{col('Soluciones',[(2,'Comparar modalidades'),(5,'Sectores'),(8,'Cómo entregamos'),(13,'Cobertura'),(14,'Cotización')])}
{col('Empresa',[(12,'Quiénes somos'),(23,'Experiencias'),(16,'Ficha para Compras'),(24,'Guías técnicas'),(26,'Calidad y seguridad')])}
{col('Canales',[(15,'Atención'),(PQR,'Radicar PQRS'),(10,'CI Pulso'),(SUMINISTROS,'Suministros industriales'),(UNIVERSIDAD,'Universidad para colaboradores'),('https://instagram.com/ci_centro','Instagram')])}</div>
<div class="footlow"><span>© 2026 C.I. Centro S.A.S.</span>{a(18,'Privacidad')}{a(19,'Información legal')}</div></div></footer>'''
def trail(i):
 parent={3:2,4:2,21:2,22:2,**dict.fromkeys(SECTOR_IDS[1:],5),**dict.fromkeys(CASE_IDS[2:],23),9:23,16:12,26:12,20:24,25:24}
 if i in (1,0):return '',[]
 ls=[1]+([parent[i]] if i in parent else [])+[i]
 k={1:'Inicio',2:'Soluciones',5:'Sectores',12:'Empresa'}
 return '<div class="crumb"><nav aria-label="Ruta de navegación" class="wrap">'+''.join(a(z,k.get(z,titles[z]))+'<span>/</span>' for z in ls[:-1])+f'<b aria-current="page">{titles[i]}</b></nav></div>',ls

from src.industrias import SECTORES
from src.proyectos import PROYECTOS

# Orden, contextos de servicio, material visual y subtítulos del catálogo.
SECTOR_VIEW={
 6:('Minería','maquina tanque','Camión de acarreo en una mina a cielo abierto','mina','Excavadora frente a las terrazas de la explotación','De la cantera a la planta de beneficio'),
 7:('Infraestructura vial','maquina tanque','Pavimentadora y rodillo en una carretera de montaña','via','Calzada entre taludes y montañas','Cómo cambia el suministro al avanzar la obra'),
 17:('Industria','tanque respaldo','Silos y tuberías de una planta industrial','campo-industria','Operarios frente a los tanques de recepción','Del pedido al ingreso a planta'),
 27:('Obra civil','maquina tanque','Excavadora en una edificación en construcción','campo-obra-civil','Mezcladora de concreto en una obra urbana','El suministro cambia con la etapa de obra'),
 28:('Agro','maquina tanque','Tractor en un cultivo de montaña','campo-agro','Cosechadora trabajando en un arrozal','Un plan para cada labor de la finca'),
 29:('Avicultura','respaldo','Galpones con ventilación y silos de alimento','campo-avicola','Interior de un galpón avícola con comederos','Qué cambia entre unidades de producción'),
 30:('Transporte','tanque maquina','Tractocamiones estacionados junto a los muelles de un patio','campo-transporte','Vehículo de carga en una vía de montaña','Del regreso a patio a la siguiente ruta'),
 31:('Energía','respaldo tanque','Generador de respaldo junto a una subestación','campo-energia','Motor diésel de un grupo electrógeno','Qué activa la necesidad de combustible'),
 32:('Telecomunicaciones','respaldo','Antenas de una estación de telecomunicaciones en la cordillera','campo-telecomunicaciones','Planta de respaldo al pie de una torre rural','Cómo coordinar una red de estaciones'),
 33:('Comercio','respaldo','Fachada de un centro comercial al anochecer','campo-comercio','Zona de recibo de un establecimiento comercial','Una solicitud distinta para cada sede'),
}
def sector_slug(i):return paths[i].split('/')[-2]
def sector_params(i):
 if i not in SECTOR_VIEW:return ''
 slug=sector_slug(i)
 return '?sector='+slug+'&modalidad='+MODES[SECTORES[slug]['modalidad']][0]
MODES={3:('maquina','ACPM a boca de máquina'),4:('tanque','ACPM a tanque'),21:('ingenieria','Almacenamiento y mantenimiento'),22:('respaldo','Respaldo energético')}
assert set(SECTOR_VIEW)==set(SECTOR_IDS[1:]) and {sector_slug(i) for i in SECTOR_VIEW}==set(SECTORES)
def sector_menu():
 return [(i,v[0]) for i,v in SECTOR_VIEW.items()]
def directory(homepage=False):
 rows=[]
 for i,(label,filters,alt,*_) in SECTOR_VIEW.items():
  slug=sector_slug(i)
  copy=SECTORES[slug]
  tag='h3' if homepage else 'h2'
  pic=photo('sector-'+slug,alt,early=not homepage and len(rows)<2)
  content=f'<div class="si-visual">{pic}</div><div class="si-copy"><{tag}>{label}</{tag}>'+ic('arr')+f'<p>{esc(copy["resumen"])}</p></div>'
  rows.append(f'<a{mod(i)} href="{href(i)}" class="si-item" data-use="{filters}">{content}</a>')
 if homepage:
  return '<div class="si-rail"><div class="si-track" tabindex="0" aria-label="Sectores económicos">'+''.join(rows)+'</div><div class="si-nav" hidden><button aria-label="Sectores anteriores">'+ic('arr')+'</button><button aria-label="Sectores siguientes">'+ic('arr')+'</button></div></div>'
 filters=''.join(f'<button type="button" data-type="{key}" aria-pressed="{str(not key).lower()}">{text}</button>' for key,text in [('','Todos'),('maquina','Maquinaria y flota'),('tanque','Recepción en tanque'),('respaldo','Respaldo eléctrico')])
 return f'<div class="si-filter" hidden><div role="group" aria-label="Filtrar sectores por necesidad">{filters}</div><span role="status"></span></div><div class="si-grid">'+''.join(rows)+'</div>'

def customer_marks():
 if not CASE:return ''
 logos=[('argos','Argos'),('colpatria','Constructora Colpatria'),('chec','CHEC Grupo EPM'),('alpina','Alpina'),('luker','Casa Luker'),('ingevias','Ingevías')]
 return '<section class="wrap marks" data-module="casos"><h2>Empresas que han confiado en C.I. Centro</h2><div>'+''.join(f'<img src="/assets/caso-{file}.png" alt="{label}" loading="lazy" decoding="async">' for file,label in logos)+'</div></section>'
cases=[(34,'MINCIVIL','Charalá, Sogamoso, Tesalia y Timaná',7),(35,'KMA','Curumaní y Pailitas',7),
 (36,'ADEX','Quindío',27),(37,'INGEVÍAS','Pueblo Rico',7),(38,'GISAICO','Alvarado y Marmato',27)]
CASE_PICS={9:('obra','Obra en montaña'),34:('viaducto','Viaducto en zona de montaña'),35:('via','Tramo de carretera'),36:('excavacion','Movimiento de tierras'),37:('sector-infraestructura','Trabajos de pavimentación'),38:('maquina','Suministro a maquinaria en obra')}
def case_links(sector_id):
 refs=[(i,name,place) for i,name,place,*_,related in cases if sector_id in (None,related)]
 if sector_id in (None,6):refs.insert(0,(9,'Aris Mining','Suministro a contratistas de la expansión'))
 return '<div class="case-index">'+''.join(a(i,photo(*CASE_PICS[i])+f'<strong>{name}</strong><span>{place}</span>' +ic('plus')) for i,name,place in refs)+'</div>'

home=f'''<section class="home">
{photo("portada","","landscape",True)}
<div class="wrap intro">{kicker('Logística de combustibles en Colombia')}
<h1><span data-edit="p1.title">Combustible a boca de máquina</span><span aria-hidden="true">.</span></h1>
<p>Llevamos ACPM a tus equipos y tanques en obra, mina y planta. Cada entrega queda registrada por destino.</p>
{links(ct(14,"Solicitar cotización"),ct(2,"Ver soluciones","glass"))}</div>
<div class="quick"><div class="wrap">{a(13,ic('pin')+'Consultar cobertura')}{a(16,ic('doc')+'Ficha para Compras')}{a(PQR,ic('headset')+'Radicar PQRS')}</div></div></section>
{customer_marks()}<section class="wrap band" data-module="sectores">{kicker('Sectores')}<div class="spread"><h2>¿Dónde trabajas?</h2>{a(5,'Explorar sectores','line')}</div>
{directory(True)}</section>'''
page(1,'Suministro de ACPM a boca de máquina y a tanque para minería, infraestructura vial e industria en Colombia. Consulta cobertura y prepara una cotización por sede.',home+story('maquina','Nuestra operación','¿Qué recibió cada equipo?','Sigue un suministro desde la programación en campo hasta el registro de galones en la tirilla y la remisión.',links(ct(8,'Seguir una entrega','ink'),a(26,'Calidad y seguridad','line')),True)+morecases(None)+story('flota','Desde Manizales','Más de 20 años en logística de combustible.','Coordinamos el suministro con quienes compran, reciben y revisan cada entrega. Conoce la sede y las áreas que coordinan cada proyecto.',links(ct(12,'Conoce C.I. Centro','ink'),a(15,'Contactar un área','line')),alt='Carrotanques en las instalaciones de C.I. Centro')+quote())
def services():
 pairs=[
  (3,'maquina','Entrega a maquinaria en el frente de trabajo','A boca de máquina','Entrega directa al equipo identificado por placa o código. Permite revisar los galones recibidos por cada máquina.','Indica equipos, frentes y horas de acceso.'),
  (4,'tanque','Depósitos de combustible en superficie','A tanque','Recibe un volumen a granel en tu instalación. El control de las salidas posteriores queda a cargo de quien administra el tanque.','Identifica el depósito, el volumen por visita y quién lo recibe.'),
  (21,'campo-industria','Equipo de planta en una instalación de almacenamiento','Almacenamiento y mantenimiento','Evalúa una instalación nueva, el montaje o una intervención de mantenimiento en el punto de recepción.','Describe la sede, los equipos existentes y el alcance esperado.'),
  (22,'sector-energia','Grupo electrógeno para respaldo de energía','Respaldo energético','Evalúa el suministro para una planta eléctrica de emergencia, pruebas programadas o generación regular.','Indica el proceso que requiere respaldo y las horas de operación.')]
 return '<section class="wrap si-solutions">'+''.join(a(i,photo(pic,alt,early=i in (3,4))+f'<h2>{title}</h2><p>{desc}</p><p>{tip}</p><span>Ver servicio {ic("arr")}</span>') for i,pic,alt,title,desc,tip in pairs)+'</section>'
page(2,'Suministro de ACPM a máquina o tanque, almacenamiento, mantenimiento y respaldo eléctrico. Compara los servicios para tu operación.',mast('Soluciones','¿Qué necesita tu operación?','Compara las formas de entrega del combustible o consulta el alcance de un proyecto de almacenamiento, mantenimiento o respaldo eléctrico.')+services()+nextlinks('Para preparar tu compra',(20,'Preparar una solicitud'),(13,'Evaluar cobertura'),(5,'Buscar por sector'))+quote('¿Necesitas ambas modalidades?','?modalidad=asesoria&ambas=1','Cuéntanos qué equipos reciben ACPM directamente y qué volumen se entrega al tanque de la sede.'))
def solution(i,tag,h,lead,pic,q,rows,pr,caption,copy,links2):
 desc=lead
 page(i,desc,mast(tag,h,lead,links(ct(14,'Solicitar evaluación','',q),a(13,'Consultar cobertura','line',q)),pic)+notes('Alcance','Para coordinar la entrega' if i in [3,4] else 'Qué necesitamos saber',rows)+f'<section class="pale"><div class="wrap band duo"><div>{kicker(pr)}<h2>{caption}</h2></div><div><p class="big">{copy}</p>{links2}</div></div></section>'+nextlinks('Continúa tu evaluación',(2,'Comparar modalidades'),(8,'Cómo entregamos'),(16,'Ficha para Compras')))
solution(3,'Suministro directo','ACPM a boca de máquina','Abastecemos la maquinaria en el frente de trabajo. Identifica cada equipo para saber cuántos galones recibió y a qué hora.','maquina','?modalidad=maquina',[('Equipos','Indica el tipo de maquinaria y el código con el que la reconocen en obra.'),('Punto de encuentro','Comparte el municipio y las condiciones generales de acceso. Logística revisa la viabilidad antes de programar.'),('Ventana de trabajo','Señala los turnos y la frecuencia estimada. Si un equipo cambia de frente, confirma el destino antes del despacho.')],'Tirilla de ejemplo','EX-04 recibió 90 galones.','La tirilla T-101 registra una entrega a las 08:15. Es un dato de suministro. Para calcular el consumo del motor se necesitan otras mediciones.',ct(8,'Seguir el registro de una entrega','ink'))
solution(4,'Suministro a granel','ACPM a tanque','Coordinamos el suministro en el depósito de tu obra o planta. La entrega queda asociada al tanque que recibe el producto.','tanque','?modalidad=tanque',[('Tanque receptor','Señala la sede, la identificación del tanque y el volumen que esperas recibir.'),('Acceso','Describe restricciones de ingreso y horario. El equipo de Logística revisará las condiciones del punto de descarga.'),('Recepción','Define quién estará a cargo de la recepción y qué referencia interna necesita para cotejar la entrega.')],'Entrega de ejemplo','400 galones en TK-02','El registro acredita el volumen entregado al tanque. La distribución posterior a máquinas requiere sus propios registros internos.',ct(25,'Conciliar los soportes','ink'))
solution(21,'Servicios industriales','Almacenamiento y mantenimiento','Revisamos las necesidades de tu instalación para delimitar trabajos de ingeniería, montaje y mantenimiento industrial.','tanque','?modalidad=ingenieria',[('Obra nueva','Describe la operación, el espacio previsto y la capacidad que deseas evaluar.'),('Instalación existente','Indica tipo de equipo, ubicación y objetivo de la intervención. Evita adjuntar planos sensibles a una solicitud abierta.'),('Mantenimiento','Distingue una revisión preventiva de una novedad de servicio y señala cuándo puede detenerse el equipo.')],'Alcance técnico','Antes de intervenir','La propuesta específica debe indicar trabajos incluidos, requisitos del sitio y responsabilidades. El suministro de ACPM se evalúa por separado.',ct(4,'Explorar suministro a tanque','ink'))
solution(22,'Servicios industriales','Respaldo energético','¿Necesitas continuidad durante un corte o una parada programada? Evaluamos las necesidades de energía y combustible de tu operación.','campo-energia','?modalidad=respaldo',[('Operación crítica','Describe el proceso que debe mantenerse activo y la duración prevista.'),('Equipo disponible','Indica si cuentas con planta eléctrica y almacenamiento o necesitas evaluar el conjunto.'),('Plan de atención','Comparte las ventanas de acceso y la periodicidad de los eventos para evaluar el servicio.')],'Alcance comercial','Una evaluación por sede','Disponibilidad, tiempos y equipos se confirman en la propuesta. Para cambios en un suministro ya programado, contacta a Logística.',ct(15,'Contactar al equipo','ink'))

page(5,'Encuentra opciones de suministro de ACPM para maquinaria, tanques y plantas de respaldo según tu actividad en Colombia.',
    '<section class="wrap si-directory"><div class="si-opening"><h1>Combustible para tu sector</h1><p>Elige tu actividad para comparar formas de entrega, revisar los requisitos de acceso y preparar tu cotización.</p></div>'+directory()+'</section>'+
    nextlinks('¿Otra actividad?',(2,'Comparar formas de entrega'),(14,'Consultar mi proyecto'),(15,'Hablar con el equipo comercial')))
def sector(i):
 label,filters,alt,second,alt2,subtitle=SECTOR_VIEW[i]
 slug=sector_slug(i)
 data=SECTORES[slug]
 service=data['modalidad']
 q=sector_params(i)
 intro=f"""<section class="wrap si-top"><div>{kicker(label)}
 <h1>{esc(data['titulo'])}</h1><p>{esc(data['entrada'])}</p>
 {links(ct(14,esc(data['cta']),'',q),a(13,'Evaluar cobertura','line',q))}</div>
 {photo('sector-'+slug,alt,early=True)}</section>"""
 scenarios=''.join(f'<article><h3>{esc(h)}</h3><p>{esc(d)}</p></article>' for h,d in data['escenarios'])
 situations=f'<section class="pale"><div class="wrap si-situations">{kicker("En campo")}<h2>{subtitle}</h2><div>{scenarios}</div></div></section>'
 modes=[service]+[s for s in (3,4,22) if s!=service and MODES[s][0] in filters.split()]
 if i in (17,31):modes.append(21)
 elif i in (29,32,33):modes.append(4)
 options=''.join(a(s,MODES[s][1]+ic('arr'),'si-service','?sector='+slug) for s in modes)
 planning=f"""<section class="wrap si-plan">{photo(second,alt2)}
 <div>{kicker('Antes de pedir')}<h2>Cómo coordinar la entrega</h2>
 <h3>Compras</h3><p>{esc(data['compra'])}</p>
 <h3>Logística</h3><p>{esc(data['logistica'])}</p>
 <div class="si-options">{options}</div></div></section>"""
 checks=''.join('<li>'+ic('check')+esc(t)+'</li>' for t in data['confirmar'])
 checklist=f"""<section class="si-list wrap"><div><h2>Prepara tu solicitud</h2>
 <p>{esc(data['accion'])}</p>{ct(14,'Solicitar cotización','',q)}</div><ul>{checks}</ul></section>"""
 faq=''.join(f'<details><summary>{esc(t)}{ic("plus")}</summary><p>{esc(p)}</p></details>' for t,p in data['faq'])
 questions=f'<section class="wrap si-answers"><h2>Preguntas frecuentes</h2><div>{faq}</div></section>'
 related=morecases(i) if i in (6,7,27) else ''
 page(i,data['resumen'],intro+situations+planning+checklist+questions+related+
      nextlinks('Recursos para tu equipo',(5,'Ver otros sectores'),(8,'Seguir una entrega'),(16,'Ficha para Compras'),(15,'Hablar con un asesor')))
for sid in SECTOR_VIEW:sector(sid)
def journey():
 steps=[('maquina','Destino','Máquina EX-04','El frente Norte programa el suministro para la excavadora EX-04. Su código permite distinguirla de los demás equipos de la obra.','EX-04','Frente Norte'),('operador','Medición','90 galones de ACPM','A las 08:15 se registra el volumen que recibió el equipo. Para conocer cuánto consumió después se necesitan mediciones adicionales.','90,00 gal','3 de junio de 2026'),('tirilla','Soporte','Tirilla T-101','El identificador une fecha, equipo y volumen en un registro. Si falta el soporte, el responsable puede solicitarlo sin cambiar la cantidad original.','T-101','EX-04 · 08:15'),('obra','Conciliación','Una fila en el informe','La remisión R-40 reúne los 90 galones de EX-04 y otros 145 de EX-12. El total del frente es 235 galones. La remisión agrupa las entregas y no se suma de nuevo.','235,00 gal','R-40 · Dos entregas')]
 block='<div class="journey wrap"><nav class="steps" aria-label="Etapas de la entrega">'+''.join(a('#etapa-'+str(j),step) for j,(_,step,*rest) in enumerate(steps))+'</nav>' 
 for j,(img,step,h,txt,v,d) in enumerate(steps):
  block+=f'<article id="etapa-{j}" class="stage"><figure>{photo(img)}<figcaption><strong>{v}</strong>{d}</figcaption></figure><div>{kicker(step)}<h2>{h}</h2><p>{txt}</p>'+([a(3,'Ver la entrega a máquina','line'),a(26,'Conocer controles de calidad','line'),a(25,'Cómo cotejar soportes','line'),ct(25,'Revisar diferencias','ink')][j])+'</div></article>'
 return block+'</div>'
page(8,'Conoce cómo se registra una entrega de ACPM en campo y qué relación hay entre la tirilla del equipo, la remisión y el informe.',mast('Cómo entregamos','El recorrido de una entrega','Sigue una entrega desde la programación hasta el informe. Este ejemplo utiliza dos equipos y una sola remisión.',links(ct(25,'Conciliar una remisión','ink'),a(4,'¿Y si recibo en tanque?','line')))+journey()+nextlinks('También puedes consultar',(26,'Calidad y seguridad'),(9,'Experiencia minera'),(15,'Reportar una diferencia'),(10,'Conocer CI Pulso'),(16,'Ficha para Compras')))
if CASE:
 page(9,'Conoce la participación de C.I. Centro en el suministro de combustible a contratistas vinculados a la expansión de Aris Mining.',f'''<section class="casehead wrap">{kicker("Experiencia en minería")}<h1>Aris Mining</h1><p>Abastecimiento para contratistas durante la expansión de infraestructura minera.</p></section><figure class="wrap casephoto">{photo('obra','Movimiento de tierras en terreno de montaña',early=True)}<figcaption>Ilustración de obra en montaña. La imagen no corresponde al proyecto.</figcaption></figure>'''+notes('Participación','El trabajo detrás de la expansión',[('El contexto','Las obras de ampliación movilizaron contratistas dedicados al movimiento de tierras, adecuación de vías, taludes e infraestructura para tanques.'),('Nuestra participación','C.I. Centro acompañó con suministro de combustible a contratistas vinculados a distintas fases de la expansión.'),('Una pregunta para tu proyecto','Cuando coinciden varias empresas en una obra, ¿cómo identificar el equipo de cada contratista? La referencia de destino y el frente permiten ordenar los soportes para el cierre.')])+nextlinks('Evalúa el suministro en tu mina',(6,'Soluciones para minería'),(8,'Ejemplo de una entrega'),(16,'Ficha para Compras'))+quote('Cuéntanos qué necesita tu mina','?sector=mineria'))
 page(23,'Experiencia en suministro de ACPM a contratistas de minería e infraestructura en Colombia.',mast('Experiencia','Proyectos de suministro','Explora referencias por proyecto y lugar de entrega. Cada ficha incluye una recomendación para organizar los soportes de una operación similar.')+'<section class="wrap band compact">'+case_links(None)+'</section>'+nextlinks('Información complementaria',(6,'Soluciones para minería'),(8,'Entender los soportes de entrega')))
 for i,name,place,related in cases:
  detail=PROYECTOS[i]
  pic,caption=CASE_PICS[i]
  head=f"""<section class="wrap si-top si-reference"><div>{kicker('Experiencia en campo')}
  <h1>{esc(detail['titulo'])}</h1><p>{esc(detail['entrada'])}</p>
  {links(a(23,'Ver todas las experiencias','line'))}</div>
  <figure>{photo(pic,caption,early=True)}<figcaption>Imagen ilustrativa. {caption}.</figcaption></figure></section>"""
  page(i,detail['entrada'],head+notes(name,place,detail['parrafos'])+
       quote('¿Tienes un proyecto similar?',sector_params(related),detail['accion'])+
       nextlinks('Para tu operación',(related,'Ver opciones de abastecimiento'),(25,'Cómo conciliar entregas'),(15,'Consultar un soporte')))
if LIVE:
 page(10,'Acceso de clientes a CI Pulso para la consulta de soportes de entrega de C.I. Centro.',mast('Acceso de clientes','CI Pulso','Accede con la cuenta asignada a tu empresa. Para solicitar acceso o revisar una entrega, contacta al equipo de Logística.',links(ct(PORTAL,'Ingresar a CI Pulso','ink'),a(15,'Contactar a Logística','line')),'equipo')+nextlinks('Recursos de consulta',(8,'Cómo entregamos'),(25,'Conciliar una remisión')))

page(12,'C.I. Centro Combustibles, empresa colombiana de comercialización y distribución de combustibles con sede en Manizales, Caldas.',mast('Nuestra empresa','De Manizales a tu frente de trabajo','Somos una empresa colombiana con más de 20 años de trayectoria en comercialización y distribución de combustibles.',links(ct(16,'Ficha para Compras','ink'),a(15,'Hablar con el equipo','line')),'equipo','team')+story('flota','Nuestra base','Una operación coordinada en campo','Desde el km 11 de la vía al Magdalena, en Manizales, conectamos al equipo comercial con Logística para evaluar cada sede, coordinar entregas y resolver novedades de los proyectos.',links(ct(13,'Consultar cobertura','ink'),a(8,'Cómo entregamos','line')),alt='Vehículos de la flota de C.I. Centro')+nextlinks('Conoce la empresa',(9,'Experiencia en minería'),(26,'Calidad y seguridad'),(24,'Guías para tu equipo'),(15,'Canales de atención')))
for i,file,desc in [(13,'cobertura','Evalúa con Logística la ubicación, el acceso y la frecuencia del suministro de combustible para tu proyecto en Colombia.'),(14,'cotizar','Prepara una solicitud de ACPM por empresa, municipio, modalidad y frecuencia de entrega, incluso si no conoces el volumen.')]:
 if LIVE:
  page(i,desc,(SRC/(file+'.html')).read_text())
 else:
  intro=mast('Comercial','Cotiza por teléfono o correo','Indica el municipio, el destino y los galones estimados por entrega. Si todavía no tienes una cantidad, cuéntanos qué equipos necesitas abastecer.',links(ct('tel:+573128711065','Llamar a Comercial','ink'),a('mailto:comercial@cicentro.com.co','comercial@cicentro.com.co','line')),'flota')
  if i==13:intro=mast('Cobertura','¿Llegamos hasta tu proyecto?','Logística evalúa la ruta, el acceso del vehículo y la ventana para recibir el producto. La disponibilidad se confirma después de revisar cada sede.',links(ct(14,'Consultar a Comercial','ink'),a(15,'Directorio','line')),'via')
  page(i,desc,intro+notes('Solicitud de suministro','Tres datos para comenzar',[('Lugar','Municipio y departamento del proyecto. Omite coordenadas y rutas de seguridad.'),('Destino','Equipos en el frente de trabajo o un tanque receptor en la sede.'),('Frecuencia','Indica si se trata de una única entrega o si necesitas programar varias.')])+nextlinks('Para tu equipo',(2,'Comparar modalidades'),(20,'Preparar una solicitud'),(15,'Canales de atención')))
areas=[('Comercial','Cotizaciones y nuevas sedes','comercial','312 871 1065','Para una nueva obra, indica el municipio y el destino del suministro.'),('Logística','Entrega programada o faltante','liderlogistica','311 867 2447','Ten a mano el proyecto, la fecha y la referencia del soporte si la conoces.'),('Facturación','Consulta de factura o remisión','facturacion','300 391 3858','Identifica la empresa y el periodo que necesitas consultar.'),('Mantenimiento','Equipos e infraestructura','lidermantenimiento','310 446 1126','Indica la sede y el tipo de equipo que requiere atención.'),('Compras','Atención a proveedores','compras','301 629 0472','Para presentar bienes o servicios a C.I. Centro.'),('Talento humano','Consultas laborales','talentohumano','310 336 6552','Consulta primero el canal de recepción de documentos.')]
areas.insert(1,('Liderazgo comercial','Proyectos con varias sedes','lidercomercial','310 334 2007','Para coordinar condiciones de compra entre varios municipios o frentes.'))
areas.insert(3,('Apoyo logístico','Seguimiento a entregas','analistas','314 618 6200','Indica el proyecto y la fecha de la entrega que necesitas consultar.'))
def phonegroup():
 body='<section class="wrap directory">'
 for area,need,email,phone,txt in areas:
  anchor={'liderlogistica':'logistica','lidermantenimiento':'mantenimiento'}.get(email,email)
  body+=f'''<article id="{anchor}"><div>{kicker(area)}<h2>{need}</h2><p>{txt}</p></div><div><a href="tel:+57{phone.replace(" ","")}">{ic("phone")} +57 {phone}</a><a href="mailto:{email}@cicentro.com.co">{ic("mail")} {email}@cicentro.com.co</a></div></article>'''
 return body+'</section>'
page(15,'Teléfonos y correos de Comercial, Logística, Facturación, Mantenimiento, Compras y Talento Humano de C.I. Centro en Manizales.',mast('Atención','¿Con quién necesitas hablar?','Elige el área que gestiona tu solicitud. Para una entrega en curso, comunícate directamente con Logística.',links(ct(14,'Cotizar una compra nueva','ink'),a(12,'Ubicar la sede','line')))+f'<section class="wrap pqr-band" data-module="pqr"><div><h2>¿Necesitas un radicado?</h2><p>Presenta una petición, queja, reclamo, sugerencia o felicitación. Puedes adjuntar un soporte y guardar tu comprobante sin una cuenta de Google.</p></div>{ct(PQR,"Radicar PQRS")}</section>'+phonegroup()+nextlinks('Recursos de consulta',(10,'CI Pulso'),(25,'Cotejar una remisión')))
def record(rows):
 return '<dl class="record">'+''.join(f'<div{mod(9) if k=="Experiencia" else ""}><dt>{k}</dt><dd>{v}</dd></div>' for k,v in rows)+'</dl>'
def printbar():
 return '<div class="printbar actions"><button type="button" class="btn ink" data-print>'+ic('print')+'Imprimir o guardar PDF</button><button class="btn light" data-share>'+ic('link')+'Copiar enlace</button><span role="status"></span></div>'
facts=[('Identificación','C.I. Centro S.A.S. · C.I. Centro Combustibles'),('Sede','Km 11, vía al Magdalena, Manizales, Caldas, Colombia.'),('Actividad','Comercialización y distribución de combustible para proyectos de minería, infraestructura e industria.'),('Modalidades',a(3,'ACPM por equipo')+' o '+a(4,'suministro a tanque')+'. El registro identifica el destino de la entrega.'),('Soportes','Tirilla, remisión e informe según alcance acordado. '+a(8,'Ver cómo se relacionan.')),('Por confirmar','Municipio, acceso, frecuencia, volumen, condiciones comerciales, fecha de atención y documentación específica de homologación.'),('Experiencia',a(9,'Participación en suministro a contratistas del proyecto de expansión de Aris Mining.')) if CASE else ('Operación',a(8,'Consulta del procedimiento de entrega.')),('Contacto comercial',a('mailto:comercial@cicentro.com.co','comercial@cicentro.com.co')+' · '+a('tel:+573128711065','+57 312 871 1065')),('Fuentes',a(12,'Perfil empresarial')+' · '+a(26,'Controles y alcance')+' · '+a(15,'Directorio'))]
page(16,'Ficha de C.I. Centro para evaluación de proveedores. Identificación, sede, modalidades, soportes y requisitos de cotización.',f'<article class="wrap fact">{photo("marca","CI Centro","printmark")}'+kicker('Compras · Colombia')+'<h1>Ficha de proveedor</h1>'+printbar()+record(facts)+'<p>Documento informativo. La cobertura y las condiciones de cada sede se confirman en la propuesta comercial.</p>'+links(ct('mailto:comercial@cicentro.com.co?subject=Documentos%20para%20homologaci%C3%B3n','Pedir documentos de homologación','ink'),a(14,'Cotizar','line'))+'</article>')
page(24,'Guías para pedir una oferta de ACPM y cotejar tirillas y remisiones de suministro de combustible en obra.',mast('Centro de conocimiento','Guías para tu operación','Desde la primera solicitud hasta la revisión del informe de entrega.')+'<section class="wrap band compact">'+cards([(20,'operador','Preparar una cotización','Qué necesita saber el proveedor para evaluar tu obra.'),(25,'tirilla','Conciliar una remisión','Cómo comparar tirillas sin duplicar el volumen.')])+'</section>'+nextlinks('Para evaluar proveedores',(16,'Ficha de C.I. Centro'),(26,'Calidad y seguridad')))
def article(i,tag,title,desc,pic,rows,cta):
 page(i,desc,'<article class="wrap guide">'+kicker(tag)+'<h1>'+title+'</h1><p class="big">'+desc+'</p>'+printbar()+photo(pic,early=True)+''.join(f'<section><h2>{h}</h2><p>{p}</p></section>' for h,p in rows)+links(*cta)+'</article>')
article(20,'Guía de Compras','Cómo solicitar ACPM para una obra','Una solicitud útil distingue el volumen mensual del volumen por entrega y deja claro quién recibirá el producto.','ruta',[('Define el destino','Indica municipio, departamento y sede. Elige si el producto se entrega a la maquinaria, a un tanque o a ambos. Si todavía estás evaluando ubicaciones, dilo en la solicitud.'),('Aclara la unidad y la frecuencia','Si planeas cuatro entregas de 500 galones, pide una oferta para 500 galones por entrega y 2.000 galones en total. Un promedio mensual por sí solo no describe la operación.'),('Describe el acceso','Resume restricciones de ingreso y horarios. Comparte los detalles sensibles únicamente por el canal acordado con Logística.'),('Pide ofertas comparables','Incluye el mismo punto de entrega, fechas, frecuencia, unidad y alcance de transporte en cada consulta. Solicita el detalle de los soportes disponibles antes de decidir.')],[ct(14,'Preparar solicitud','ink'),a(13,'Cobertura','line'),a(2,'Modalidades','line'),a(16,'Ficha para Compras','line')])
article(25,'Guía de Operaciones','Cómo conciliar las entregas','Una remisión puede reunir varias tirillas. Compara los dos totales por separado para evitar que una entrega figure dos veces.','tirilla',[('Delimita el corte','Usa el mismo proyecto, frente, fecha de corte y unidad. Distingue el equipo o tanque y verifica que cada identificador de tirilla pertenezca a la entrega revisada.'),('Agrupa los soportes','En este ejemplo, T-101 registra 90 galones y T-102 registra 145. La remisión R-40 reúne esas dos entregas. El total es 235 galones.'),('Revisa las diferencias','Si la remisión indicara 240 galones, habría 5 galones por aclarar. Conserva el dato original y solicita la revisión. Una diferencia no determina por sí sola la causa.'),('Separa los hechos','La entrega al tanque, el consumo posterior y la facturación son eventos distintos. Para conciliarlos se necesitan registros independientes.')],[ct(PQR,'Radicar una diferencia','ink'),a(8,'Cómo entregamos','line'),a(15,'Solicitar revisión','line'),a(15,'Consultar una factura','line','#facturacion')])
article(26,'Calidad y seguridad','Qué se verifica en una entrega','La medición del volumen y la revisión de la calidad del producto responden a preguntas diferentes.','operador',[('Volumen y destino','Compara el registro de entrega con la identificación del equipo o tanque y la referencia del frente. Verifica cómo se agrupan los soportes en el informe.'),('Control de producto','Consulta con el equipo técnico el alcance de las revisiones de transparencia y presencia de agua, el método aplicable y los documentos que pueden acompañar la entrega.'),('Condiciones del sitio','La evaluación incluye las reglas de ingreso de cada operación y las condiciones del punto de entrega. Las obligaciones específicas se acuerdan con el responsable del proyecto.'),('Homologación','Solicita los documentos y acreditaciones vigentes que tu proceso de compras requiera. Confirma su alcance antes de incorporarlos al expediente.')],[ct(16,'Ficha para Compras','ink'),a(8,'Ver proceso','line'),a(15,'Consultar con Logística','line','#logistica')])

privacy='Al enviar una solicitud, autorizas a C.I. Centro S.A.S. a registrar tus datos para analizar la viabilidad, preparar la oferta y contactarte sobre esta consulta. El equipo comercial gestiona la solicitud y coordina la revisión logística.' if LIVE else 'Para solicitar una oferta puedes llamar o escribir a Comercial desde tu aplicación de correo. Revisa el destinatario y el contenido antes de enviar el mensaje.'
def info(i,title,lead,items):
 page(i,lead,'<article class="wrap guide legal">'+kicker('C.I. Centro S.A.S.')+f'<h1>{title}</h1><p class="big">{lead}</p>'+''.join(f'<section><h2>{k}</h2><p>{v}</p></section>' for k,v in items)+a(15,'Canales de atención','line')+'</article>')
info(18,'Privacidad','Cómo utilizamos tu información para evaluar solicitudes comerciales y atender tus consultas.',[('Solicitud de suministro',privacy),('Datos solicitados','Empresa, persona de contacto, teléfono o correo, municipio y necesidades de suministro. Evita indicar coordenadas, documentos de identidad, claves, rutas de seguridad o datos de terceros.'),*([('Continuidad entre formularios','La consulta de cobertura utiliza el almacenamiento temporal de esta pestaña para transferir los datos de ubicación a la solicitud. La página de cotización los retira al leerlos y descarta transferencias de más de dos minutos.')] if LIVE else []),('Consulta y actualización','Para conocer, actualizar o rectificar tus datos, solicitar su supresión o consultar la autorización, escribe a <a href="mailto:comercial@cicentro.com.co">comercial@cicentro.com.co</a>. Incluye la referencia de tu solicitud si la tienes. Sede de C.I. Centro S.A.S., km 11 vía al Magdalena, Manizales, Caldas.'),('Atención y seguimiento','Si presentas una PQRS, los datos de contacto y los soportes permiten registrar el caso, asignarlo al área responsable y comunicar la respuesta. Conserva el radicado para hacer seguimiento. Revisa el aviso del formulario antes de enviarlo.'),('Acceso de clientes','Las cuentas autorizadas utilizan el correo para verificar la identidad y administrar permisos. La consulta de entregas se limita a los proyectos asignados. Informa al equipo de atención si cambia el responsable de tu empresa.'),('Otros canales','Los enlaces de teléfono y correo abren aplicaciones externas.')])
info(19,'Información legal','Información sobre el alcance de la oferta comercial de C.I. Centro S.A.S. en este sitio.',[('Identificación','C.I. Centro S.A.S., km 11 vía al Magdalena, Manizales, Caldas, Colombia. Contacto comercial +57 312 871 1065.'),('Condiciones comerciales','La disponibilidad, los volúmenes, las rutas y los horarios se evalúan por proyecto. Una consulta de cobertura no confirma un despacho ni constituye una oferta de precio.'),('Imágenes y ejemplos','El sitio combina fotografías institucionales con imágenes ilustrativas generadas mediante inteligencia artificial, incluidas escenas de la portada, los sectores y los proyectos. Estas ilustraciones no acreditan lugares, activos, contratos ni resultados de clientes específicos.'),('Tratamiento de datos',a(18,'Consultar el aviso de privacidad'))])
page(0,'La dirección solicitada no existe.',mast('Página no encontrada','¿Qué necesitas consultar?','Esta dirección pudo haber cambiado. Retoma la búsqueda desde las soluciones o contacta al equipo.',links(ct(2,'Ver soluciones','ink'),a(15,'Atención','line'),a(1,'Inicio','line'))))
paths[0]='/404.html';titles[0]='Página no encontrada'
def html(i,desc,body):
 routes=paths[i]
 crumbs,trailids=trail(i)
 url=HOST+routes
 idx=LIVE and i not in [0,10,11]
 og={i:'sector-'+sector_slug(i) for i in SECTOR_VIEW}
 og.update({j:pic[0] for j,pic in CASE_PICS.items()})
 og.update({5:'sector-infraestructura',2:'maquina',13:'ruta',14:'portada',15:'equipo',16:'flota',20:'obra',21:'tanque',22:'sector-energia',23:'viaducto',24:'operador',25:'tirilla',26:'operador',1:'portada',3:'maquina',4:'tanque',8:'tirilla',12:'equipo'})
 og=og.get(i,'flota')
 ld=[{'@type':'Organization','@id':HOST+'/#empresa','name':'C.I. Centro S.A.S.','alternateName':'C.I. Centro Combustibles','url':HOST+'/','logo':HOST+'/assets/ranita.webp','telephone':'+573128711065','email':'comercial@cicentro.com.co','address':{'@type':'PostalAddress','addressLocality':'Manizales','addressRegion':'Caldas','addressCountry':'CO','streetAddress':'Km 11, vía al Magdalena'}}]
 if trailids:ld.append({'@type':'BreadcrumbList','itemListElement':[{'@type':'ListItem','position':k+1,'name':titles[j] if j!=1 else 'Inicio','item':HOST+paths[j]} for k,j in enumerate(trailids)]})
 if i in (3,4,21,22) or i in SECTOR_VIEW:ld.append({'@type':'Service','name':titles[i],'provider':{'@id':HOST+'/#empresa'},'url':url,'description':desc})
 data=json.dumps({'@context':'https://schema.org','@graph':ld},ensure_ascii=False)
 extra='compra' if LIVE and i in (13,14) else ''
 head=f'<link rel="stylesheet" href="/assets/{extra}.css"><script defer src="/assets/{extra}.js"></script>' if extra else ''
 if i in SECTOR_VIEW or i in (1,2,5) or i in CASE_IDS:head+='<link rel="stylesheet" href="/assets/sectores.css">'
 if i in SECTOR_VIEW:
  ld.append({'@type':'FAQPage','mainEntity':[{'@type':'Question','name':h,'acceptedAnswer':{'@type':'Answer','text':txt}} for h,txt in SECTORES[sector_slug(i)]['faq']]})
  data=json.dumps({'@context':'https://schema.org','@graph':ld},ensure_ascii=False)
 metatitle=esc(titles[i]+' | C.I. Centro Combustibles')
 if i==10:metatitle='CI Pulso | Control de entregas de combustible'
 # Solo se editan títulos y entradas sin etiquetas, el resto requiere revisión de código.
 if i and i!=1:
  body=re.sub(r'<h1>([^<]+)</h1>',rf'<h1><span data-edit="p{i}.title">\1</span></h1>',body,count=1)
 if i and i!=16:
  body=re.sub(r'<p( class="big")?>([^<]+)</p>',rf'<p\1><span data-edit="p{i}.lead">\2</span></p>',body,count=1)
 if i==1:
  body=body.replace('<section class="home">','<section class="home" id="inicio">')
 markup=f'''<!doctype html>
<html lang="es-CO"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{metatitle}</title><meta name="description" content="{esc(desc)}">
<meta name="robots" content="{'index,follow' if idx else 'noindex,nofollow'}">
<meta name="theme-color" content="#231e5c"><link rel="canonical" href="{url}">
<meta property="og:title" content="{metatitle}"><meta property="og:description" content="{esc(desc)}">
<meta property="og:type" content="website"><meta property="og:locale" content="es_CO">
<meta property="og:image" content="{HOST}/assets/{og}.webp"><meta property="og:url" content="{url}">
<link rel="icon" type="image/webp" href="/assets/marca.webp"><link rel="preload" href="/assets/bold.ttf" as="font" type="font/ttf" crossorigin>
<link rel="stylesheet" href="/assets/base.css"><noscript><style>#burger,.expand{{display:none!important}}@media(max-width:995px){{.bar{{position:static}}.navrow{{height:auto;flex-wrap:wrap}}#nav{{display:grid;grid-template-columns:1fr 1fr;position:static;order:3;width:100%;padding:8px 0;box-shadow:none}}.onlymob{{grid-column:1/-1}}.onlymob a{{display:inline-block;margin-right:12px}}.navgroup>a{{white-space:normal}}}}</style></noscript><script src="/assets/site.js" defer></script>{head}
<script type="application/ld+json">{data}</script>
</head><body data-mode="{'live' if LIVE else 'contact'}" data-page="{i}"{mod(i)}>{nav(i)}<main id="main">{crumbs}
{body}</main>{footer()}</body></html>'''
 if not opt.offline:
  markup=re.sub(r'(/assets/(?:site|sectores|compra)\.(?:js|css))"',r'\1?v=261230b"',markup)
 if opt.offline:
  depth=len([t for t in routes.strip('/').split('/') if t]) if i else 0
  def transform(m):
   x=m.group(2)
   path,sep,query=x.partition('?')
   return m.group(1)+'../'*depth+path[1:]+('index.html' if path.endswith('/') else '')+sep+query+'"'
  markup=re.sub(r'((?:href|src)=")(/[^"]*)"',transform,markup)
 elif BASE_PATH:
  markup=re.sub(r'((?:href|src)=")(/[^"]*)"',lambda m:m.group(1)+BASE_PATH+m.group(2)+'"',markup)
 return markup
assert sorted(pages)==sorted(i for i in paths if enabled(i))
catalog={}
for i,p in pages.items():
 target=OUT/paths[i].lstrip('/')
 if i:target=target/'index.html'
 target.parent.mkdir(parents=True,exist_ok=True)
 document=html(i,*p)
 target.write_text(document)
 if LIVE and i:
  fields={k:unescape(v) for k,v in re.findall(r'<span data-edit="p[0-9]+\.(title|lead)">([^<]+)</span>',document)}
  catalog[paths[i]]={'id':i,'name':titles[i],'module':modules.get(i,''),'fields':fields}
manifest=OUT/'catalog.json'
if LIVE:
 manifest.write_text(json.dumps({'origin':HOST,'modules':{'pqr':'Radicación de PQRS','sectores':'Sectores','casos':'Experiencias y marcas','guias':'Guías técnicas','universidad':'Universidad','pulso':'CI Pulso','suministros':'Suministros industriales'},'pages':catalog},ensure_ascii=False,indent=2))
else:manifest.unlink(missing_ok=True)
(OUT/'robots.txt').write_text('User-agent: *\nAllow: /\nSitemap: '+HOST+'/sitemap.xml\n' if LIVE else 'User-agent: *\nDisallow: /\n')
sitemap=OUT/'sitemap.xml'
if LIVE:sitemap.write_text('<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'+''.join(f'<url><loc>{HOST}{paths[i]}</loc></url>' for i in pages if i not in (0,10,11))+'</urlset>')
else:sitemap.unlink(missing_ok=True)
print(len(pages)-1,'rutas y 404 en',OUT,'producción' if LIVE else 'contacto directo')

