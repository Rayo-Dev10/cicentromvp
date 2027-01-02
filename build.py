"""Sitio C.I. Centro. Genera páginas completas con Python 3.10+, sin dependencias."""
from pathlib import Path
from html import escape as esc, unescape
import re, json, shutil, argparse, hashlib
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
args.add_argument('--tienda-cms',action='store_true',help='Genera el catálogo privado que controla el CMS')
opt=args.parse_args()
if opt.tienda_cms and not opt.live:args.error('La tienda requiere el panel del sitio oficial')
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
TIENDA=44
PORTAL=origin(opt.portal or 'https://pulso.cicentro.com.co')+'/ingresar'
OUT=opt.out or ROOT/('portable' if opt.offline else 'dist')
OUT.mkdir(exist_ok=True,parents=True)
ASSETS=ROOT/'dist/assets'
FOTOS=json.loads((SRC/'fotografias.json').read_text(encoding='utf-8'))
ALT_FOTO={Path(r['ruta']).stem:r['alt'] for r in FOTOS}
# El CDN puede conservar una foto anterior bajo la misma ruta. El identificador
# depende del archivo, por lo que las imágenes sin cambios siguen en caché.
PHOTO_REV={}
if opt.tienda_cms:
 for name in ALT_FOTO:
  key='/assets/'+name+'.webp'
  digest=hashlib.sha256((ASSETS/(name+'.webp')).read_bytes()).hexdigest()[:12]
  PHOTO_REV[key]=key+'?v='+digest
def versioned_photos(markup):
 if not PHOTO_REV:return markup
 return re.sub(r'/assets/[a-zA-Z0-9_-]+\.webp(?=")',lambda m:PHOTO_REV.get(m[0],m[0]),markup)

if (OUT/'assets').resolve()!=ASSETS.resolve():
 (OUT/'assets').mkdir(exist_ok=True)
 for f in ASSETS.iterdir():
  if f.is_file() and f.name not in ('pulso.css','pulso.js') and (CASE or not f.name.startswith('marca-empresa-')):
   shutil.copy2(f,OUT/'assets'/f.name)
paths={};titles={};pages={}
for row in (SRC/'rutas.txt').read_text().splitlines():
 i,url,title=row.split('|')
 paths[int(i)]=url.rstrip('/')+'/'
 titles[int(i)]=title
paths[TIENDA]='/tienda/'
titles[TIENDA]='Tienda de suministros'
LINE_IDS={'acpm':34,'almacenamiento':35,'mantenimiento':36,'respaldo':22,'solar':37,'suministros':38,'formacion':39,'calidad':40,'lubricantes':41,'urea':42,'microfiltracion':43}
SECTOR_IDS=(5,6,7,17,27,28,29,30,31,32,33)
CASE_IDS=(23,)
modules={**dict.fromkeys(SECTOR_IDS,'sectores'),**dict.fromkeys(CASE_IDS,'casos'),**dict.fromkeys((20,24,25),'guias'),
         10:'pulso',PQR:'pqr',UNIVERSIDAD:'universidad',TIENDA:'tienda'}
def mod(i):
 name=modules.get(i)
 return f' data-module="{name}"' if name else ''
def enabled(i):
 if i in CASE_IDS:return CASE
 if i==TIENDA:return opt.tienda_cms
 return LIVE or i!=10
# En una compilación incremental también se retiran los índices anteriores del generador.
for outdated in (OUT/'experiencia').glob('*/index.html'):
 if 'data-module="casos"' in outdated.read_text():outdated.unlink()
if (OUT/'assets').resolve()!=ASSETS.resolve():
 for old in (OUT/'assets').glob('marca-empresa-*.webp'):
  if not CASE or not (ASSETS/old.name).is_file():old.unlink()
 for old in (OUT/'assets').glob('caso-*.png'):old.unlink()
# Al reutilizar el directorio, retirar las antiguas rutas desactivadas.
(OUT/'pulso/demo/index.html').unlink(missing_ok=True)
for i,path in paths.items():
 if not enabled(i):(OUT/path.strip('/')/'index.html').unlink(missing_ok=True)
titles.update({1:'Combustibles, energía y servicios industriales',2:'Soluciones para empresas',6:'ACPM para minería',7:'Combustible para obras viales',10:'CI Pulso',12:'Nuestra empresa',14:'Solicitar cotización',15:'Canales de atención',17:'Suministro para industria'})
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
RAZON='Comercializadora Industrial Centro S.A.S.'
NIT='900.253.903-6'
SEDE='Km 11, vía al Magdalena, Manizales, Caldas, Colombia'
def href(i):
 return i if isinstance(i,str) else paths[i]
def a(i,s='',cls='',params=''):
 if not enabled(i):return ''
 if not params:
  if i==15 and s in ('Consultar un soporte','Contactar a Logística','Reportar una diferencia','Solicitar revisión'):params='#logistica'
  if i==12 and s=='Ubicar la sede':params='#sede'
 return f'<a{mod(i)} href="{esc(href(i)+params)}" class="{cls}">{s or titles[i]}</a>'
def whatsapp(phone):
 digits=phone.replace(' ','')
 assert re.fullmatch(r'3[0-9]{9}',digits)
 icon='<svg aria-hidden="true" width="18" height="18" viewBox="0 0 24 24"><path fill="#128c50" stroke="white" stroke-width="1.3" d="M2 22l1.45-5.2A10 10 0 1 1 7.3 20.6Z"/><path fill="white" d="M8 6.5q.8-.3 1.15.45l1.05 2.4q.15.4-.25.9l-.85 1q1.3 2.55 4.05 3.65l1.15-1.35q.25-.35.75-.15l2.35 1.1q.45.2.28.96-.42 2.7-3.65 2-4.55-1.2-7.13-5.89Q5.15 8.6 7.4 6.6Z"/></svg>'
 return f'<a class="ci-wa" href="https://wa.me/57{digits}" aria-label="WhatsApp +57 {phone}">{icon}+57 {phone}</a>'
def ct(i,s,kind='',q=''):return a(i,s,'btn '+kind,q)
def links(*btns):return '<div class="actions">'+''.join(btns)+'</div>'
def kicker(t):return f'<div class="kicker">{t}</div>'
def page(i,desc,body):
 if enabled(i):pages[i]=(DESCRIPCIONES.get(i,desc),body)
def photo(pic,alt='',cl='',early=False,visible=False):
 if not alt and not cl:
  alt={'viaducto':'Viaducto en una zona montañosa de Colombia','maquina':'Entrega de combustible a una excavadora','tanque':'Tanques de almacenamiento','operador':'Operario en el equipo de suministro','tirilla':'Comprobante de una entrega de combustible','flota':'Carrotanques en la base de C.I. Centro','equipo':'Equipo de C.I. Centro','ruta':'Carrotanque en una vía de montaña','campo-energia':'Equipo de generación eléctrica'}.get(pic,'')
 if alt or not cl:alt=ALT_FOTO.get(pic,alt)
 # Reserva el espacio antes de descargar. El logo y las tarjetas vecinas
 # se solicitan de inmediato sin competir por la prioridad de la portada.
 width,height=dimensiones_webp(ASSETS/(pic+'.webp'))
 load='fetchpriority="high"' if early else ('loading="eager"' if visible else 'loading="lazy"')
 return f'<img data-photo class="{cl}" src="/assets/{pic}.webp" alt="{esc(alt)}" width="{width}" height="{height}" {load} decoding="async">'
def mast(label,title,desc,actions='',image='',style=''):
 return f'<section class="mast {style} {"withpic" if image else ""}"><div class="wrap"><div>{kicker(label)}<h1>{title}</h1><p>{desc}</p>{actions}</div>{photo(image,early=True) if image else ""}</div></section>'
def morecases(i):
 return '<section class="wrap band" data-module="casos">'+kicker('Experiencias')+'<h2>Decisiones de suministro en campo</h2>'+case_links(i)+'</section>' if CASE else ''
def nextlinks(t,*items):
 items=[i for i in items if enabled(i[0])]
 if not items:return ''
 return '<section class="next wrap"><h2>'+t+'</h2><div>'+''.join(a(i,s+ic('plus')) for i,s in items)+'</div></section>'
def notes(label,title,rows):
 return '<section class="wrap band duo top"><div>'+kicker(label)+'<h2>'+title+'</h2></div><div class="rows">'+''.join(f'<div><h3>{t}</h3><p>{s}</p></div>' for t,s in rows)+'</div></section>'
def story(pic,label,h,txt,actions='',reverse=False,alt=''):
 return '<section '+('id="sede" ' if label=='Nuestra sede' else '')+'class="wrap band duo story '+('reverse' if reverse else '')+'">'+photo(pic,alt)+'<div>'+kicker(label)+'<h2>'+h+'</h2><p>'+txt+'</p>'+actions+'</div></section>'
def quote(title='Revisemos tu proyecto',query='',s='Cuéntanos dónde necesitas el combustible y quién lo recibe. Si aún no conoces el volumen, podemos empezar con los datos de tu obra.'):
 return '<section class="pitch"><div class="wrap"><div><h2>'+title+'</h2><p>'+s+'</p></div>'+ct(14,'Solicitar cotización','',query)+'</div></section>'
def cards(rows):
 return '<div class="scenes">'+''.join(a(i,photo(pic)+f'<div><h3>{h}</h3><p>{p}</p></div>','scene') for i,pic,h,p in rows)+'</div>'
def nav(pageid):
 navitems=[(2,'Soluciones',[(2,'Todas las soluciones'),(TIENDA,'Tienda de suministros')]+[(LINE_IDS[key],esc(PORTAFOLIO[key]['nombre'])) for key in ORDER]),(5,'Sectores',sector_menu()),(8,'Cómo entregamos',[]),(10,'CI Pulso',[]),(12,'Empresa',[(16,'Ficha para Compras'),(26,'Calidad y seguridad'),(23,'Experiencias'),(24,'Guías técnicas')])]
 body=''
 for i,n,sub in navitems:
  if not enabled(i):continue
  sub=[(j,b) for j,b in sub if enabled(j)]
  exp='<button class="expand" aria-label="Más de '+n+'" aria-expanded="false" aria-controls="drop'+str(i)+'">'+ic('chev')+'</button><div class="drop" hidden id="drop'+str(i)+'">'+''.join(a(*z) for z in sub)+'</div>' if sub else ''
  on='active' if i==pageid or pageid in dict(sub) else ''
  body+=f'<div{mod(i)} class="navgroup {on}">'+a(i,n)+exp+'</div>'
 return f'''<a class="skip" href="#main">Saltar al contenido</a>
<header class="bar"><div class="wrap navrow"><a class="logo" href="/" aria-label="C.I. Centro Combustibles · Inicio">{photo('marca','C.I. Centro Combustibles',visible=True)}</a>
<nav aria-label="Principal" id="nav">{body}<div class="onlymob">{a(13,'Cobertura')}{a(15,'Atención')}{a(PQR,'Radicar o consultar PQRS')}{a(16,'Ficha para Compras')}{a(24,'Guías técnicas')}</div></nav>
<div class="userlinks">{a(15,ic('headset')+'Atención','att')}{ct(14,'Cotizar','navbtn',('?linea='+BY_PAGE[pageid]) if pageid in BY_PAGE else sector_params(pageid))}<button id="burger" aria-label="Menú principal" aria-expanded="false" aria-controls="nav">{ic('menu')}{ic('close')}</button></div></div></header>'''
REDES_OFICIALES={
 'Facebook':'https://www.facebook.com/cicentro/',
 'Instagram':'https://www.instagram.com/ci_centro/',
 'YouTube':'https://www.youtube.com/@cicentrocombustibles3167',
}
def footer():
 def col(n,ls):return '<div><h3>'+n+'</h3>'+''.join(a(i,t) for i,t in ls if CASE or i!=23)+'</div>'
 return f'''<footer><div class="wrap">
<div class="footgrid"><div><h3>C.I. Centro Combustibles</h3><p>Km 11, vía al Magdalena<br>Manizales, Caldas · Colombia</p>{whatsapp('310 334 2007')}<a href="mailto:lidercomercial@cicentro.com.co">lidercomercial@cicentro.com.co</a></div>
{col('Soluciones',[(2,'Servicios y productos'),(5,'Sectores'),(8,'Cómo entregamos'),(13,'Cobertura'),(14,'Cotización')])}
{col('Empresa',[(12,'Quiénes somos'),(23,'Experiencias'),(16,'Ficha para Compras'),(24,'Guías técnicas'),(26,'Calidad y seguridad')])}
{col('Canales',[(15,'Atención'),(PQR,'Radicar o consultar PQRS'),(10,'CI Pulso'),(TIENDA,'Tienda de suministros'),(UNIVERSIDAD,'Universidad para colaboradores'),*[(url,label) for label,url in REDES_OFICIALES.items()]])}</div>
<div class="footlow"><span>© 2027 {RAZON} · NIT {NIT}</span>{a(18,'Privacidad')}{a(19,'Información legal')}{a(19,'Créditos fotográficos','','#fotografias')}</div></div></footer>'''
def trail_label(i):
 return {1:'Inicio',2:'Soluciones'}.get(i,titles[i])
def trail(i):
 parent={3:2,4:2,21:2,**dict.fromkeys(LINE_IDS.values(),2),**dict.fromkeys(SECTOR_IDS[1:],5),16:12,26:12,20:24,25:24}
 if i in (1,0):return '',[]
 ls=[1]+([parent[i]] if i in parent else [])+[i]
 return '<div class="crumb"><nav aria-label="Ruta de navegación" class="wrap">'+''.join(a(z,trail_label(z))+'<span>/</span>' for z in ls[:-1])+f'<b aria-current="page">{titles[i]}</b></nav></div>',ls

from src.industrias import SECTORES
from src.experiencias import EXPERIENCIAS
from src.referencias import MARCAS
from src.entregas import ejemplo_entrega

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
for sid,view in SECTOR_VIEW.items():titles[sid]='Soluciones para '+view[0].lower()
def sector_menu():
 return [(i,v[0]) for i,v in SECTOR_VIEW.items()]
def directory(homepage=False):
 rows=[]
 for i,(label,filters,alt,*_) in SECTOR_VIEW.items():
  slug=sector_slug(i)
  copy=SECTORES[slug]
  tag='h3' if homepage else 'h2'
  pic=photo('sector-'+slug,alt,early=not homepage and not rows,visible=not homepage and len(rows)<2)
  content=f'<div class="si-visual">{pic}</div><div class="si-copy"><{tag}>{label}</{tag}>'+ic('arr')+f'<p>{esc(copy["resumen"])}</p></div>'
  if not homepage:
   uses=''.join(f'<p hidden data-guide="{key}" data-service="{paths[LINE_IDS[key]]}">{esc(g["sectores"][slug])}</p>' for key,g in GUIAS.items() if slug in g["sectores"])
   content=content[:-6]+uses+'</div>'
  rows.append(f'<a{mod(i)} href="{href(i)}" class="si-item" data-use="{filters}">{content}</a>')
 if homepage:
  return ('<div class="si-rail" role="region" aria-label="Sectores económicos">'
          '<div class="si-nav" hidden><button type="button" class="si-play" aria-controls="si-cards">Pausar</button>'
          '<button type="button" aria-label="Sectores anteriores" class="si-prev" aria-controls="si-cards">'+ic('arr')+'</button>'
          '<button type="button" aria-label="Sectores siguientes" class="si-next" aria-controls="si-cards">'+ic('arr')+'</button></div>'
          '<div id="si-cards" class="si-track" tabindex="0" role="group" aria-label="Explorar sectores">'+''.join(rows)+'</div></div>')
 filters=''.join(f'<button type="button" data-type="{key}" aria-pressed="{str(not key).lower()}">{text}</button>' for key,text in [('','Todos'),('maquina','Maquinaria y flota'),('tanque','Recepción en tanque'),('respaldo','Respaldo eléctrico')])
 selection=''.join(f'<option data-service="{paths[LINE_IDS[key]]}" value="{key}">{esc(PORTAFOLIO[key]["nombre"])}</option>' for key in ORDER)
 return f'<div class="si-filter" hidden><label>Filtrar por servicio<select id="pf-sector-filter"><option value="">Todos los servicios</option>{selection}</select></label><div role="group" aria-label="Filtrar sectores por necesidad">{filters}</div><span role="status"></span></div><div class="si-grid">'+''.join(rows)+'</div>'

BRAND_TITLE='Empresas que han confiado en C.I. Centro'
SCENES={
 'Maquinaria en obra':('excavacion','¿Dónde puede recibir combustible cada máquina?'),
 'Flotas y recorridos':('campo-transporte','¿Qué cambia cuando los vehículos salen del patio?'),
 'Tanques y reservas':('tanque','¿Cuándo conviene reponer el inventario?'),
 'Energía de respaldo':('campo-energia','¿Qué reserva necesita la planta eléctrica?'),
 'Instalaciones':('familia-instalaciones','¿Qué revisar antes de intervenir un sistema?'),
 'Control de entregas':('tirilla','¿Cómo cruzar cada entrega con su soporte?'),
 'Decisiones de compra':('linea-solar','¿Qué conviene comparar antes de contratar?')
}
def brand_file(m):return '/assets/marca-empresa-'+m['slug']+'.webp'
def brand_graph():
 items=[]
 for n,m in enumerate(MARCAS,1):
  org={'@type':'Organization','name':m['nombre'],'logo':HOST+brand_file(m)}
  if m.get('perfil'):org['sameAs']=[m['web']]
  elif m['web'].startswith('https://'):org['url']=m['web']
  if m['legal']:org['legalName']=m['legal']
  items.append({'@type':'ListItem','position':n,'item':org})
 return {'@type':'ItemList','@id':HOST+'/#referencias','name':BRAND_TITLE,'numberOfItems':len(items),'itemListElement':items}
def customer_marks():
 if not CASE:return ''
 def mark(m):
  label=esc(m['nombre'])
  img=f'<img src="{brand_file(m)}" alt="{label}" width="{m["w"]}" height="{m["h"]}" style="transform:translateY({m["dy"]}px)" loading="lazy" decoding="async" fetchpriority="low">'
  if m['slug']=='m3tracom':
   return f'<li class="brand-symbol">{img}<strong aria-hidden="true">{label}</strong></li>'
  return '<li>'+img+'</li>'
 marks=''.join(map(mark,MARCAS))
 def entry(m):
  label=f'<strong>{esc(m["nombre"])}</strong>'
  if m['legal'] and m['legal']!=m['nombre']:label+=f'<span>{esc(m["legal"])}</span>'
  return f'<li><img src="{brand_file(m)}" width="90" height="48" alt="" loading="lazy" decoding="async"><div>{label}</div></li>'
 names=''.join(map(entry,sorted(MARCAS,key=lambda m:m['nombre'].casefold())))
 return f'''<section id="referencias" class="wrap references" data-module="casos" aria-labelledby="brands-label">
 <h2 id="brands-label">{BRAND_TITLE}</h2>
 <p class="brand-note">Referencias de empresas y marcas vinculadas a las sedes y proyectos que hemos atendido.</p>
 <div class="brand-window" role="group" aria-label="Logos de empresas" tabindex="0"><div class="brand-track"><ul>{marks}</ul></div></div>
 <div class="brand-tools"><div class="brand-paging"><button type="button" aria-label="Pausar el movimiento de los logos" hidden>Pausar</button>
 <button type="button" class="brand-step" aria-label="Logo anterior" data-logo-prev hidden>←</button>
 <button type="button" class="brand-step" aria-label="Logo siguiente" data-logo-next hidden>→</button></div>
 <details><summary>Ver las {len(MARCAS)} empresas</summary><ul>{names}</ul></details></div></section>'''
def case_links(i):
 rows={6:[0,1,23],7:[3,5,22],27:[2,8,20]}.get(i,[0,8,12,20])
 def link(row):
  # El tipo de trabajo determina la foto, independientemente del orden editorial.
  pic={'cargue-y-acarreo':'sector-mineria','compactacion':'sector-infraestructura',
       'mezcla-de-concreto':'campo-obra-civil','paradas-en-ruta':'viaducto',
       'equipos-de-contratistas':'obra','compras-centralizadas':'flota'}.get(
       row['slug'],SCENES[row['familia']][0])
  return a(23,photo(pic,'','case-view')+'<strong>'+esc(row['titulo'])+'</strong><span>'+row['familia']+'</span>'+ic('plus'),'','#'+row['slug'])
 return '<div class="case-index">'+''.join(link(EXPERIENCIAS[n]) for n in rows)+'</div>'+links(a(23,'Explorar todas las experiencias','line'))
def field_experience():
 body=mast('Experiencias','Decisiones en campo y en planta',
  'Conoce cómo coordinamos las entregas y revisa ejemplos de compra para tu operación. Las situaciones se presentan sin identificar a clientes, sedes o contratos.',image='viaducto')
 filters='<button type="button" data-scene="0" aria-pressed="true">Todas</button>'
 groups=''
 for n,(family,(pic,question)) in enumerate(SCENES.items(),1):
  filters+=f'<button type="button" data-scene="{n}" aria-pressed="false">{family}</button>'
  rows=''
  for item in EXPERIENCIAS:
   if item['familia']!=family:continue
   mode,label=MODES[item['solucion']]
   query='?modalidad='+mode if item['slug']!='suministro-mixto' else '?modalidad=asesoria&ambas=1'
   actions=links(a(item['solucion'],label,'line'),a(14,'Solicitar cotización','line',query))
   story_html=('<p class="field-example"><strong>En nuestras entregas</strong>'+esc(item['historia'])+'</p>') if item.get('historia') else ''
   opened=' open' if not rows and n==1 else ''
   rows+=f'''<details id="{item['slug']}"{opened}><summary>{esc(item['titulo'])}{ic("plus")}</summary>
   <div>{story_html}<p>{esc(item['necesidad'])}</p><p>{esc(item['respuesta'])}</p><p class="outcome">{esc(item['valor'])}</p>{actions}</div></details>'''
  if family=='Decisiones de compra':
   for key in ('solar','mantenimiento','respaldo','urea','microfiltracion','suministros','lubricantes','formacion','calidad','almacenamiento'):
    item=GUIAS[key]
    rows+=f'''<details id="ejemplo-{key}" data-service="{paths[LINE_IDS[key]]}"><summary>{esc(item['titulo'])}{ic('plus')}</summary>
    <div><p class="field-example"><strong>Ejemplo de compra</strong>{esc(item['ejemplo'])}</p><p class="outcome">{esc(item['pregunta'])}</p>
    {links(a(LINE_IDS[key],esc(PORTAFOLIO[key]['nombre']),'line'),a(24,'Comparar propuestas','line','#guia-'+key))}</div></details>'''
  visual=ejemplo_entrega('remision') if family=='Control de entregas' else photo(pic,'','field-photo')
  groups+=f'''<section class="field-set" data-has-services data-group="{n}"><div>{visual}{kicker(family)}
  <h2>{question}</h2></div><div class="field-rows">{rows}</div></section>'''
 return body+f'''<div class="wrap experience"><div class="field-tabs" role="group" aria-label="Filtrar por necesidad" hidden>{filters}</div>
 <div role="status" class="field-count"></div>{groups}</div>'''+quote('¿Cómo es tu operación?','','Indica la sede y el servicio que buscas. Te ayudamos a preparar una solicitud para una o varias áreas.')

from src.proveedor import LINEAS
from src.descubrimiento import (EDICIONES, DECISIONES, TITULOS, DESCRIPCIONES, ImagenesPublicas, dimensiones_webp,
                                mapa_publico, robots_publico, zonas_publicas)
from src.portafolio import PORTAFOLIO
from src.guias_areas import GUIAS
assert PORTAFOLIO.keys()==LINEAS.keys()==LINE_IDS.keys()==GUIAS.keys()==DECISIONES.keys()
BY_PAGE={i:slug for slug,i in LINE_IDS.items()}
FAMILIES=[
 ('energia','Energía',('acpm','solar','respaldo')),
 ('instalaciones','Instalaciones',('almacenamiento','mantenimiento','microfiltracion')),
 ('productos','Productos',('lubricantes','urea','suministros')),
 ('equipo','Calidad y formación',('calidad','formacion')),
]
ORDER=[slug for _,_,slugs in FAMILIES for slug in slugs]
assert set(ORDER)==LINE_IDS.keys() and len(ORDER)==len(LINE_IDS)
SECTOR_PAGES={sector_slug(i):i for i in SECTOR_VIEW}

def request_line(slug,label='Solicitar cotización',style='ink'):
 if LIVE:return ct(14,label,style,'?linea='+slug)
 from urllib.parse import quote as encode
 text=LINEAS[slug]
 return ct('mailto:lidercomercial@cicentro.com.co?subject='+encode('Consulta de '+text.etiqueta)+'&body='+encode(text.solicitud),'Escribir a Comercial',style)

def intro_links(*,illustrated=False):
 groups=''
 prefix='.' if opt.offline else BASE_PATH
 for key,family,slugs in FAMILIES:
  cover=(f'<picture><source media="(max-width:570px)" srcset="{prefix}/assets/familia-{key}-movil.webp">'
         f'<img src="/assets/familia-{key}.webp" width="800" height="400" alt="" loading="lazy" decoding="async"></picture>'
         if illustrated else '')
  items=''.join(a(LINE_IDS[slug],esc(PORTAFOLIO[slug]['nombre'])+ic('arr')) for slug in slugs)
  groups+=f'<div data-has-services data-track="familia-{key}"><h3>{cover}{family}</h3>{items}</div>'
 return f'''<section class="wrap pf-directory" data-has-services="directory">
 <div class="spread"><h2>Servicios y productos</h2>{a(2,'Explorar soluciones','line')}</div>
 <div class="pf-columns">{groups}</div></section>'''

def catalogue():
 tabs='<button type="button" data-topic="todo" aria-pressed="true">Todas</button>'
 tiles=''
 for group,title,slugs in FAMILIES:
  tabs+=f'<button type="button" data-topic="{group}" aria-pressed="false">{title}</button>'
  for slug in slugs:
   line=PORTAFOLIO[slug]
   pic=photo(line['imagen'],line['alt'],early=not tiles,visible=slug in ORDER[:3])
   info=f"""<div class="pf-ctitle"><h2>{esc(line['nombre'])}</h2>{ic('arr')}</div><p>{esc(line['resumen'])}</p>"""
   tiles+=f'<article data-service="{paths[LINE_IDS[slug]]}" data-family="{group}">'+a(LINE_IDS[slug],pic+info)+'</article>'
 return f'''<section class="wrap pf-catalog"><div class="pf-head"><div>{kicker("Portafolio")}<h1>Soluciones para tu operación</h1></div>
 <div><p>Elige un servicio para conocer el alcance y preparar tu cotización. Puedes reunir varias líneas en una sola solicitud.</p>{a(16,"Armar mi ficha de proveedor","line")}</div></div>
 <div class="pf-tabs" role="group" aria-label="Filtrar soluciones" hidden>{tabs}</div>
 <span class="pf-announce" role="status"></span><div class="pf-products">{tiles}</div></section>'''

def service_detail(slug):
 i=LINE_IDS[slug]
 line=PORTAFOLIO[slug]
 guide=GUIAS[slug]
 key_links=links(request_line(slug,LINEAS[slug].accion),a(16,'Ficha para Compras','line','?lineas='+slug))
 if slug=='suministros' and enabled(TIENDA):
  key_links+=a(TIENDA,'Explorar la tienda de suministros','line shop-access')
 lead=f'''<section class="wrap pf-hero"><div>{kicker(esc(line['nombre']))}<h1>{esc(line['titulo'])}</h1><p>{esc(line['intro'])}</p>{key_links}</div>
 {photo(line["imagen"],line["alt"],early=True)}</section>'''
 parts=''.join(f'<div><h3>{esc(h)}</h3><p>{esc(t)}</p></div>' for h,t in line['alcance'])
 sub={34:[(3,'ACPM a boca de máquina'),(4,'ACPM a tanque'),(13,'Cobertura')],35:[(21,'Ingeniería y mantenimiento')],36:[(21,'Instalaciones de combustible')],22:[(15,'Coordinar una entrega con Logística','line','#logistica')],40:[(26,'Qué se verifica en una entrega')]}
 choices=links(*(a(j[0],j[1],'line',j[3] if len(j)>3 else '') for j in sub[i])) if i in sub else ''
 scope=f'<section class="wrap pf-scope"><h2>Alcance del servicio</h2><div class="pf-parts">{parts}</div>{choices}</section>'
 facts=''.join(f'<div><dt>{esc(name)}</dt><dd>{esc(t)}</dd></div>' for name,t in line['datos'])
 example=(a(20,'Cómo pedir ACPM para una obra','line') if slug=='acpm' else
          a(23,'Ver un ejemplo de compra','line','#ejemplo-'+slug))
 ask=f'''<section class="pale"><div class="wrap pf-request"><div>{kicker("Para cotizar")}<h2>Qué datos compartir</h2>
 {links(request_line(slug),a(24,'Guía para comparar ofertas','line','#guia-'+slug),example)}</div><dl>{facts}</dl></div></section>'''
 examples=''.join(a(SECTOR_PAGES[s],'<h3>'+esc(SECTOR_VIEW[SECTOR_PAGES[s]][0])+ic('arr')+'</h3><p>'+esc(t)+'</p>','', '#aplicacion-'+slug) for s,t in guide['sectores'].items())
 uses=f'<section class="wrap pf-use" data-module="sectores" data-has-services><h2>Aplicaciones por sector</h2><div>{examples}</div></section>'
 answers=''.join(f'<details><summary>{esc(t)}{ic("plus")}</summary><p>{esc(p)}</p></details>' for t,p in line['faq'])
 faq=f'<section class="wrap si-answers"><h2>Preguntas frecuentes</h2><div>{answers}</div></section>'
 related=nextlinks('Servicios relacionados',*((LINE_IDS[s],esc(PORTAFOLIO[s]['nombre'])) for s in line['relacionadas']),(2,'Todas las soluciones'))
 question,decision,action=DECISIONES[slug]
 closing=f'<section class="pitch"><div class="wrap"><div><h2>{esc(question)}</h2><p>{esc(decision)}</p></div>{request_line(slug,action,"")}</div></section>'
 page(i,line['meta'],lead+scope+ask+uses+faq+closing+related)

def sector_services(i):
 slug=sector_slug(i)
 rows=''
 for key in ORDER:
  if slug not in GUIAS[key]['sectores']:continue
  line=PORTAFOLIO[key]
  label=esc(line['nombre'])
  # Cuando una línea cubre varios sectores, elegir el equipo que necesita el comprador.
  visual={(28,'acpm'):'apoyo-agro',(7,'acpm'):'ruta',(31,'respaldo'):'apoyo-energia'}.get((i,key),line['imagen'])
  rows+=f'''<article id="aplicacion-{key}" data-service="{paths[LINE_IDS[key]]}">
  {photo(visual,line['alt'] if visual==line['imagen'] else '')}<div><h3>{a(LINE_IDS[key],label+ic("arr"),'','?sector='+slug)}</h3><p>{esc(GUIAS[key]['sectores'][slug])}</p>
  {a(14,'Solicitar cotización','line','?linea='+key+'&sector='+slug) if LIVE else a(16,'Ficha para Compras','line','?lineas='+key)}</div></article>'''
 return f'<section id="compras-sector" class="wrap pf-sector" data-has-services><h2>Decisiones de compra en {esc(SECTOR_VIEW[i][0].lower())}</h2><div>{rows}</div></section>'

def buying_guides():
 blocks=''
 for key in ORDER:
  info=GUIAS[key]
  steps=''.join(f'<li><h3>{esc(h)}</h3><p>{esc(t)}</p></li>' for h,t in info['pasos'])
  go=links(a(LINE_IDS[key],esc(PORTAFOLIO[key]['nombre']),'line'),a(16,'Ficha de esta línea','line','?lineas='+key),request_line(key))
  blocks+=f'''<details id="guia-{key}" data-service="{paths[LINE_IDS[key]]}">
  <summary>{photo(PORTAFOLIO[key]['imagen'],PORTAFOLIO[key]['alt'])}<span><small>{esc(PORTAFOLIO[key]['nombre'])}</small>{esc(info['titulo'])}</span>{ic('plus')}</summary>
  <div class="pf-reader"><div><p class="big">{esc(info['entrada'])}</p><ol>{steps}</ol></div>
  <aside><h3>Ejemplo</h3><p>{esc(info['ejemplo'])}</p><h3>Pregunta al proveedor</h3><p>{esc(info['pregunta'])}</p></aside></div>
  {go}</details>'''
 return '<section class="wrap pf-guides" data-has-services><h2>Cómo comparar propuestas</h2>'+blocks+'</section>'

home=f'''<section class="home">
{photo("portada","","landscape",True)}
<div class="wrap intro">{kicker('C.I. Centro · Colombia')}
<h1><span data-edit="p1.title">Energía y servicios industriales</span><span aria-hidden="true">.</span></h1>
<p>Desde Manizales llevamos ACPM a maquinaria y tanques. También ofrecemos energía solar, respaldo eléctrico y mantenimiento industrial.</p>
{links(ct(14,"Solicitar cotización"),ct(2,"Ver soluciones","glass"))}</div>
<div class="quick"><div class="wrap">{a(13,ic('pin')+'Consultar cobertura')}{a(16,ic('doc')+'Ficha para Compras')}{a(PQR,ic('headset')+'Radicar o consultar PQRS')}</div></div></section>
{customer_marks()}
<section class="ci-stats" aria-label="C.I. Centro en cifras"><div class="wrap">
<p><strong>+<span>9</span> M</strong> Galones suministrados al año</p>
<p><strong>+<span>1,5</span> M</strong> Kilómetros recorridos</p>
<p><strong>+<span>20</span></strong> Años de experiencia</p>
</div></section>{intro_links(illustrated=True)}<section class="wrap band" data-module="sectores">{kicker('Sectores')}<div class="spread"><h2>¿En qué sector trabajas?</h2>{a(5,'Explorar sectores','line')}</div>
{directory(True)}</section>'''
page(1,'ACPM a boca de máquina y a tanque, energía y servicios industriales para empresas en Colombia. Consulta la cobertura o prepara una ficha para Compras.',
 home+f'<div data-service="{paths[37]}">'+story('linea-solar','Energía solar','¿Qué parte del consumo ocurre durante el día?',
 'Dos sedes con una factura similar pueden requerir proyectos distintos. Comparemos los turnos, los medidores y la superficie disponible en cada una.',
 links(ct(37,'Explorar energía solar','ink'),a(16,'Ficha de energía solar','line','?lineas=solar')),alt=PORTAFOLIO['solar']['alt'])+'</div>'+
 story('maquina','Registro en campo','¿Cuánto recibió cada equipo?',
 'Una remisión puede reunir varias entregas. Revisa qué recibió cada máquina y cómo comparar la suma de los galones con el total de la remisión al cerrar la jornada.',
 links(ct(8,'Cómo registramos una entrega','ink'),a(25,'Guía para conciliar entregas','line')),True)+morecases(None)+
 story('flota','Desde Manizales','¿Dónde necesitas el suministro?',
 'Coordinamos las rutas desde nuestra sede en la vía al Magdalena. Para una obra nueva revisamos contigo los accesos y las horas de recibo. Si ya tienes una entrega programada, habla directamente con Logística.',
 links(ct(13,'Consultar cobertura','ink'),a(15,'Hablar con Logística','line','#logistica')),alt='Carrotanques en las instalaciones de C.I. Centro')+quote('¿Qué necesita tu operación?','','Indica el municipio, la fecha y los servicios que necesitas. Si participan varias áreas, puedes reunir sus solicitudes en una sola cotización.'))
page(2,'Explora las soluciones de energía, instalaciones, productos, calidad y formación de C.I. Centro para empresas en Colombia.',
     catalogue()+nextlinks('Herramientas para Compras',(16,'Armar mi ficha de proveedor'),(24,'Comparar propuestas'),(5,'Explorar por sector'),(21,'Almacenamiento y mantenimiento'))+
     quote('¿Necesitas varios servicios?','','Cuéntanos qué necesitas resolver en tu sede. Podemos revisar los productos y servicios que requiere cada área.'))
for slug in ORDER:service_detail(slug)
def solution(i,tag,h,lead,pic,q,rows,pr,caption,copy,links2):
 supply=i in (3,4)
 actions=links(ct(14,'Solicitar cotización' if supply else 'Solicitar evaluación','',q),a(13,'Consultar cobertura','line',q))
 page(i,lead,mast(tag,h,lead,actions,pic)+notes('Para cotizar','Cómo coordinamos la entrega' if supply else 'Qué necesitamos saber',rows)+
      f'<section class="pale"><div class="wrap band duo"><div>{kicker(pr)}<h2>{caption}</h2></div><div><p class="big">{copy}</p>{links2}</div></div></section>'+
      nextlinks('Para tu compra',*(([(35,'Almacenamiento'),(36,'Mantenimiento')] if i==21 else [(34,'Suministro de ACPM'),(8,'Cómo entregamos')])+[(16,'Ficha para Compras'),(2,'Todas las soluciones')])))
solution(3,'Suministro directo','ACPM a boca de máquina','Abastecemos la maquinaria en el frente de trabajo. Puedes revisar cuántos galones recibió cada equipo y a qué hora.','maquina','?modalidad=maquina',[
 ('Maquinaria por frente','Para empezar, indica el tipo y la cantidad de equipos. Antes de la primera entrega acordamos cómo identificar cada máquina en los soportes.'),
 ('Acceso al equipo','Con el municipio y una descripción del acceso, Logística puede evaluar si el vehículo de suministro llega hasta la maquinaria.'),
 ('Turnos y frecuencia','Cuéntanos cuándo coinciden los equipos en el frente y cada cuánto necesitan ACPM. Si cambian de lugar, revisamos el nuevo punto antes del despacho.')],
 'Comprobante de entrega','Qué datos recibes por equipo','En la tirilla puedes cotejar la placa o el código del equipo, la fecha, la hora y los galones entregados. Para calcular el consumo posterior necesitas también los registros de operación de la máquina.',ct(8,'Cómo leer una tirilla','ink','#etapa-2'))
solution(4,'Suministro a granel','ACPM a tanque','Llevamos ACPM al depósito de tu obra o planta. El comprobante identifica el tanque receptor y el volumen que recibió.','tanque','?modalidad=tanque',[
 ('Cantidad por visita','Indica cuántos galones quieres reponer. Si solo conoces la capacidad del tanque, podemos empezar con ese dato.'),
 ('Ingreso a la sede','Describe el acceso y el horario de recepción. Logística revisa contigo las condiciones para llegar al punto de descarga.'),
 ('Varios depósitos','Si la sede tiene más de un tanque, acordamos cómo distinguirlos y qué cantidad debe recibir cada uno.')],
 'Control de inventario','Del tanque a tus equipos','Compara el volumen de la remisión con la entrada que registraste en el depósito. Para saber cuánto recibió después cada máquina, consulta los registros de salida de tu tanque.',ct(25,'Cómo conciliar entregas','ink'))
solution(21,'Servicios industriales','Almacenamiento y mantenimiento','Evaluamos la ingeniería y el montaje de instalaciones para almacenar combustible y el mantenimiento de los equipos que ya tienes.','tanque','?modalidad=ingenieria',[
 ('Instalación nueva','Cuéntanos qué equipos abastecerá el depósito, dónde estará ubicado y qué capacidad estás considerando.'),
 ('Adecuación de una instalación','Describe el equipo y el cambio que necesitas. Si hacen falta planos, acuerda con el equipo técnico cómo compartirlos.'),
 ('Mantenimiento','Indica si buscas una revisión preventiva o necesitas atender una falla. Si la intervención exige detener el equipo, señala cuándo sería posible hacerlo.')],
 'Alcance técnico','Qué revisar en la propuesta','Antes de programar los trabajos, revisa qué intervenciones incluye la oferta, qué debe preparar tu sede y quién se encarga de cada tarea. El suministro de ACPM se cotiza por separado.',ct(4,'Consultar suministro a tanque','ink'))
page(5,'Encuentra los servicios para tu actividad y compara opciones de energía, instalaciones, calidad y suministro industrial.',
    '<section class="wrap si-directory"><div class="si-opening"><h1>Soluciones por sector</h1><p>Elige tu actividad o busca por servicio para conocer las aplicaciones en tu sector y preparar tu cotización.</p></div>'+directory()+'</section>'+
    nextlinks('¿Tu actividad es otra?',(2,'Comparar servicios'),(14,'Cotizar para mi proyecto'),(href(15)+'#comercial','Hablar con Comercial')))
PREGUNTAS_SECTOR={
 6:('¿Qué máquina necesita atención primero?', 'Agrupa los equipos por frente y separa los que pueden esperar una parada de los que necesitan atención antes del siguiente turno.'),
 7:('¿Qué cambia al mover el frente de obra?', 'Separa las necesidades del campamento y las del tramo activo. Un tanque fijo y una pavimentadora en movimiento requieren horarios y formas de recibo diferentes.'),
 17:('¿Cuándo consume más energía tu planta?', 'Compara los medidores de cada nave con sus turnos. La demanda durante las horas de sol orienta el análisis solar. Las paradas programadas permiten coordinar intervenciones en tanques y equipos.'),
 27:('¿En qué etapa está la obra?', 'La excavación, la estructura y los acabados tienen consumos distintos. Identifica qué equipos siguen en obra, qué materiales deben llegar juntos y quién recibe cada pedido.'),
 28:('¿Qué cambia al llegar la cosecha?', 'Haz una lista de las labores que coinciden en la misma semana. Separa el combustible y la lubricación de los equipos móviles del consumo eléctrico de las instalaciones.'),
 29:('¿Qué cargas deben seguir funcionando?', 'Distingue ventilación, alimentación y bombeo. Compara la demanda diurna de cada galpón con las cargas que requieren respaldo durante un corte.'),
 30:('¿Qué vehículos coinciden en el patio?', 'Cruza los horarios de salida con el tipo de motor y los productos que requiere cada vehículo. Así puedes agrupar la reposición sin mezclar especificaciones.'),
 31:('¿Cuánto debe durar el respaldo?', 'Indica qué equipos trabajan al mismo tiempo y durante cuántas horas. Si ya cuentas con un depósito, reúne además las fechas de la última carga y de su revisión.'),
 32:('¿Qué estaciones requieren una visita prioritaria?', 'Agrupa los puntos por autonomía disponible y ventana de acceso. Una visita de abastecimiento y una revisión del combustible almacenado pueden exigir recursos diferentes.'),
 33:('¿Qué necesita cada sede?', 'Distingue los locales que consumen más energía durante el día de los que deben mantener refrigeración o servicios esenciales fuera del horario comercial.')
}
def sector(i):
 label,filters,alt,second,alt2,subtitle=SECTOR_VIEW[i]
 slug=sector_slug(i)
 data=SECTORES[slug]
 service=data['modalidad']
 q=sector_params(i)
 intro=f"""<section class="wrap si-top"><div>{kicker(label)}
 <h1>{esc(data['titulo'])}</h1><p>{esc(data['entrada'])}</p>
 {links(ct(14,'Cotizar para mi operación','','?sector='+slug),a("#compras-sector","Servicios para tu sector","line"),a(13,'Cobertura de combustible','line',q))}</div>
 {photo('sector-'+slug,alt,early=True)}</section>"""
 scenarios=''.join(f'<article><h3>{esc(h)}</h3><p>{esc(d)}</p></article>' for h,d in data['escenarios'])
 situations=f'<section class="pale"><div class="wrap si-situations">{kicker("En campo")}<h2>{subtitle}</h2><div>{scenarios}</div></div></section>'
 modes=[service]+[s for s in (3,4,22) if s!=service and MODES[s][0] in filters.split()]
 if i in (17,31):modes.append(21)
 elif i in (29,32,33):modes.append(4)
 options=''.join(a(s,MODES[s][1]+ic('arr'),'si-service','?sector='+slug) for s in dict.fromkeys(modes))
 guide=a(20,'Cómo solicitar ACPM para una obra'+ic('arr'),'si-service') if i in (7,27) else ''
 planning=f"""<section class="wrap si-plan">{photo(second,alt2)}
 <div>{kicker('Antes de cotizar')}<h2>{PREGUNTAS_SECTOR[i][0]}</h2>
 <p>{PREGUNTAS_SECTOR[i][1]}</p>
 <div class="si-options">{a(16,'Preparar ficha de compra'+ic('arr'),'si-service','?sector='+slug)}{guide}</div></div></section>"""
 checks=''.join('<li>'+ic('check')+esc(t)+'</li>' for t in data['confirmar'])
 offer_q='?sector='+slug+'&modalidad=asesoria&ambas=1' if i==30 else q
 checklist=f"""<section class="si-list wrap" data-service="{paths[34]}"><div><h2>Para cotizar el suministro de ACPM</h2>
 <p>{esc(data['compra'])}</p><p>{esc(data['logistica'])}</p><p>{esc(data['accion'])}</p><div class="si-options">{options}</div>{ct(14,'Cotizar ambas modalidades' if i==30 else 'Solicitar cotización','',offer_q)}</div><ul>{checks}</ul></section>"""
 faq=''.join(f'<details><summary>{esc(t)}{ic("plus")}</summary><p>{esc(p)}</p></details>' for t,p in data['faq'])
 questions=f'<section class="wrap si-answers"><h2>Preguntas frecuentes</h2><div>{faq}</div></section>'
 related=morecases(i) if i in (6,7,27) else ''
 page(i,data['resumen'],intro+planning+sector_services(i)+situations+checklist+questions+related+
      nextlinks('Para tu equipo',(5,'Ver otros sectores'),(8,'Cómo registramos una entrega'),(16,'Ficha para Compras'),(href(15)+'#comercial','Hablar con Comercial')))
for sid in SECTOR_VIEW:sector(sid)
def journey():
 steps=[
  ('obra','Destino','¿Qué equipo recibirá el ACPM?','Antes del despacho acordamos el frente de trabajo y cómo reconocer la máquina. Si hay varios contratistas, la referencia de la empresa ayuda a distinguir equipos con el mismo código.',a(3,'Suministro a boca de máquina','line')),
  ('medicion','Medición','¿Cuántos galones recibió?','Al abastecer el equipo registramos el volumen entregado. Si quieres saber cuánto combustible usó durante el turno, necesitas además las mediciones y los registros de la máquina.',a(26,'Qué verificamos en la entrega','line')),
  ('tirilla','Tirilla','Cómo leer el comprobante','Busca la referencia del equipo en la tirilla. Compara la fecha, la hora y los galones con el registro de tu jornada. Si necesitas una copia, indica a Logística el proyecto y la fecha de la entrega.',a(15,'Pedir una copia a Logística','line','#logistica')),
  ('remision','Remisión','Dos entregas en una remisión','Por ejemplo, si una máquina recibe 90 galones y otra recibe 145, las dos tirillas suman 235 galones. Si la remisión agrupa esas entregas, su total también debe ser 235. Cuenta ese volumen una sola vez.',ct(25,'Cómo revisar una diferencia','ink'))]
 block='<div class="journey wrap"><nav class="steps" aria-label="Etapas de la entrega">'+''.join(a('#etapa-'+str(j),step) for j,(_,step,*rest) in enumerate(steps))+'</nav>'
 for j,(img,step,h,txt,action) in enumerate(steps):
  visual=ejemplo_entrega(img) if j else f'<figure>{photo(img)}<figcaption><strong>EX-04</strong>Ejemplo de código de equipo</figcaption></figure>'
  block+=f'<article id="etapa-{j}" class="stage">{visual}<div>{kicker(step)}<h2>{h}</h2><p>{txt}</p>{action}</div></article>'
 return block+'</div>'
page(8,'Cómo se registra una entrega de ACPM a maquinaria y cómo revisar el volumen de las tirillas frente al total de la remisión.',
 mast('Cómo entregamos','Del equipo a la remisión','En el suministro a boca de máquina puedes revisar cada entrega por equipo. Conoce los datos de la tirilla y cómo comprobar el total de la remisión.',links(ct(25,'Conciliar una remisión','ink'),a(4,'¿Recibes en tanque?','line')))+journey()+
 nextlinks('Para revisar una entrega',(href(15)+'#logistica','Consultar con Logística'),(PQR,'Radicar o consultar una PQRS'),(10,'Consultar acceso a CI Pulso'),(26,'Calidad y seguridad')))
if CASE:
 page(23,'Experiencias de suministro de ACPM en Colombia. Abastecimiento de maquinaria, flotas, tanques y plantas eléctricas, mantenimiento y control de entregas.',field_experience())

if LIVE:
 page(10,'Consulta las entregas de ACPM de tu empresa por proyecto, periodo, equipo y número de remisión en CI Pulso.',
  mast('Acceso de clientes','CI Pulso','Busca una remisión, identifica qué equipos o tanques recibieron ACPM y revisa los galones entregados en cada proyecto.',links(ct(PORTAL,'Ingresar a CI Pulso','ink'),a(PORTAL.replace('/ingresar','/activar'),'Activar mi cuenta','line')),'equipo')+
  notes('Tu cuenta','Consulta de entregas',[('Primer ingreso','Al activar tu cuenta por primera vez, usa el correo y el código de tu invitación junto con la contraseña inicial. Luego crea una frase personal de al menos 15 caracteres.'),('Consulta por remisión','Elige el proyecto y el periodo de la entrega. En el filtro de remisión, escribe el número que figura en el primer campo del comprobante, «No. recibo».'),('Acceso a otro proyecto','Para solicitar acceso, escribe a '+a(15,'Logística','','#logistica')+' con el nombre de tu empresa y del proyecto. Conserva en privado tus claves y códigos.')])+
  nextlinks('Ayuda con una entrega',(8,'Cómo entregamos'),(25,'Conciliar una remisión'),(15,'Contactar a Logística')))
page(12,'Conoce a C.I. Centro Combustibles y su equipo de suministro de ACPM para obras, minas y plantas industriales desde Manizales, Caldas.',
 mast('C.I. Centro Combustibles','De Manizales a tu frente de trabajo','Distribuimos ACPM desde Manizales. También acompañamos a las empresas en el almacenamiento de combustible, la continuidad del suministro eléctrico y el mantenimiento de sus instalaciones.',links(ct(16,'Ficha de proveedor','ink'),a(15,'Hablar con el equipo','line')),'equipo','team')+
 intro_links()+story('flota','Nuestra sede','Km 11, vía al Magdalena','En Manizales, Caldas, coordinamos las solicitudes de suministro. Nuestro equipo comercial prepara la oferta con las cantidades y la frecuencia que necesitas. Logística revisa la ruta y acuerda contigo a qué hora y en qué punto se puede recibir el combustible.',links(ct(13,'Consultar cobertura','ink'),a(8,'Cómo entregamos','line')),alt='Vehículos de la flota de C.I. Centro')+
 nextlinks('Conoce nuestro trabajo',(23,'Decisiones de suministro en campo'),(26,'Calidad y seguridad'),(24,'Guías para tu equipo'),(15,'Canales de atención')))
for i,file,desc in [(13,'cobertura','Consulta la cobertura de entregas o visitas para tu proyecto en Colombia. Indica ubicación, frecuencia y condiciones de acceso.'),(14,'cotizar','Cotiza combustibles, energía solar, mantenimiento, productos o servicios para tu empresa. Reúne varias líneas en una solicitud para tu proyecto.')]:
 if LIVE:
  page(i,desc,(SRC/(file+'.html')).read_text()+(nextlinks('¿Buscas otro servicio?',(2,'Servicios y productos'),(14,'Solicitar una propuesta')) if i==13 else ''))
 else:
  intro=mast('Comercial','Cotiza por WhatsApp o correo','Indica el servicio que te interesa, el municipio y la fecha prevista. Puedes preparar la consulta con la ficha de tu área.',links(whatsapp('310 334 2007'),a('mailto:lidercomercial@cicentro.com.co','lidercomercial@cicentro.com.co','line')),'flota')
  if i==13:intro=mast('Cobertura','¿Llegamos hasta tu proyecto?','Logística evalúa la ruta, el acceso del vehículo y la ventana para recibir el producto. La disponibilidad se confirma después de revisar cada sede.',links(ct(14,'Consultar a Comercial','ink'),a(15,'Directorio','line')),'via')
  if i==14:
   page(i,desc,intro+intro_links()+nextlinks('Para tu compra',(16,'Ficha de proveedor'),(24,'Guías de compra')))
   continue
  page(i,desc,intro+notes('Solicitud de suministro','Tres datos para comenzar',[('Lugar','Municipio y departamento del proyecto. Omite coordenadas y rutas de seguridad.'),('Destino','Equipos en el frente de trabajo o un tanque receptor en la sede.'),('Frecuencia','Indica si se trata de una única entrega o si necesitas programar varias.')])+nextlinks('Para tu equipo',(2,'Servicios y productos'),(20,'Preparar una solicitud'),(15,'Canales de atención')))
areas=[('Comercial','Cotizaciones y nuevas sedes','comercial','312 871 1065','Indica qué producto o servicio necesitas, el municipio y la fecha prevista.'),('Logística','Programación y novedades de entrega','liderlogistica','311 867 2447','Ten a mano el proyecto, la fecha y la referencia del soporte si la conoces.'),('Facturación','Consulta de factura o remisión','facturacion','300 391 3858','Identifica la empresa y el periodo que necesitas consultar.'),('Mantenimiento','Equipos e infraestructura','lidermantenimiento','310 446 1126','Indica la sede y el tipo de equipo que requiere atención.'),('Compras','Atención a proveedores','compras','301 629 0472','Escríbenos con el nombre de tu empresa y los productos o servicios que ofreces.'),('Talento humano','Consultas laborales','talentohumano','310 336 6552','Si quieres trabajar con nosotros, pregunta por las vacantes y el canal de postulación.')]
areas.insert(1,('Liderazgo comercial','Proyectos con varias sedes','lidercomercial','310 334 2007','Para coordinar condiciones de compra entre varios municipios o frentes.'))
areas.insert(3,('Apoyo logístico','Seguimiento a entregas','analistas','314 618 6200','Indica el proyecto y la fecha de la entrega que necesitas consultar.'))
def phonegroup():
 body='<section class="wrap directory">'
 for area,need,email,phone,txt in areas:
  anchor={'liderlogistica':'logistica','lidermantenimiento':'mantenimiento'}.get(email,email)
  body+=f'''<article id="{anchor}"><div>{kicker(area)}<h2>{need}</h2><p>{txt}</p></div><div>{whatsapp(phone)}<a href="mailto:{email}@cicentro.com.co">{ic("mail")} {email}@cicentro.com.co</a></div></article>'''
 return body+'</section>'
page(15,'Encuentra el canal de C.I. Centro para consultar una entrega, dar seguimiento a una PQRS o hablar con Comercial, Logística, Facturación y otras áreas.',mast('Atención','¿Con quién necesitas hablar?','Elige el área que gestiona tu solicitud. Para una entrega en curso, comunícate directamente con Logística.',links(ct(14,'Cotizar una compra nueva','ink'),a(12,'Ubicar la sede','line')))+f'<section class="wrap pqr-band" data-module="pqr"><div><h2>Radicación y seguimiento de PQRS</h2><p>Presenta una petición, queja, reclamo, sugerencia o felicitación. Al terminar, guarda el comprobante con tu número de radicado.</p><p><strong>¿Ya tienes un radicado?</strong> Abre el canal de PQRS, pega el número completo y selecciona «Consultar estado». No necesitas llenar el formulario otra vez.</p><p>Si tu solicitud sigue abierta, verás el plazo de respuesta. Si ya se resolvió, verás la fecha y hora de cierre cuando estén registradas.</p></div>{ct(PQR,"Radicar o consultar PQRS")}</section>'+phonegroup()+nextlinks('Recursos de consulta',(10,'CI Pulso'),(25,'Cotejar una remisión')))

def printbar():
 return '<div class="printbar actions"><button type="button" class="btn ink" data-print>'+ic('print')+'Imprimir o guardar PDF</button><button class="btn light" data-share>'+ic('link')+'Copiar enlace</button><span role="status"></span></div>'
from urllib.parse import quote as urlquote

def commercial_mail(subject,body):
 return 'mailto:lidercomercial@cicentro.com.co?subject='+urlquote(subject)+'&body='+urlquote(body)

request_docs=commercial_mail('Documentos de C.I. Centro para registro de proveedor','Buenos días. Para registrar a '+RAZON+' como proveedor, solicitamos el RUT y el certificado de existencia y representación legal actualizados. Por favor, indíquennos el canal de entrega de estos documentos. Gracias.')

def supplier_action(mail,label):
 return links(f'<a class="btn ink" data-sup-mail href="{esc(mail)}">{ic("mail")}{esc(label)}</a>')

def supplier_line(slug,line):
 rows=[]
 for title,body,*route in line.datos:
  term=a(route[0],esc(title)) if route else esc(title)
  rows.append(f'<div><dt>{term}</dt><dd>{esc(body)}</dd></div>')
 if LIVE:
  primary=ct(14,esc(line.accion),'ink','?linea='+slug)
 else:
  primary=ct(commercial_mail(line.titulo,'Buenos días. '+line.solicitud+' Gracias.'),ic('mail')+esc(line.accion),'ink')
 service=LINE_IDS[slug]
 secondary=a(service,'Ver detalles de '+esc(line.etiqueta if slug=='acpm' else line.etiqueta.lower()),'line')
 return f'''<section class="sup-line" id="linea-{slug}" data-sup-lines="{slug}" data-service="{paths[service]}" aria-labelledby="titulo-{slug}" tabindex="-1">
  <h2 id="titulo-{slug}">{esc(line.titulo)}</h2>
  <div class="sup-content">
   <p>{esc(line.resumen)}</p>
   <dl>{''.join(rows)}</dl>
   <details><summary>{esc(line.pregunta)}</summary><p>{esc(line.respuesta)}</p></details>
   {links(primary,secondary)}
  </div>
 </section>'''

def supplier():
 directory={email:(team,phone) for team,_,email,phone,_ in areas}
 contacts=[]
 for email,task,scope in [
  ('comercial','Registro de proveedor y cotizaciones',''),
  ('lidercomercial','Negociación para varias sedes',''),
  ('facturacion','Facturas y documentos de cobro',''),
  ('liderlogistica','Programación y novedades de entrega','acpm respaldo urea lubricantes suministros calidad'),
  ('lidermantenimiento','Equipos e instalaciones','almacenamiento mantenimiento microfiltracion'),
 ]:
  team,phone=directory[email]
  address=email+'@cicentro.com.co'
  rule=f' data-sup-lines="{scope}"' if scope else ''
  contacts.append(f'''<div{rule}><dt>{esc(team)}</dt><dd>{esc(task)}</dd><dd>{whatsapp(phone)}{a('mailto:'+address,ic('mail')+address)}</dd></div>''')
 options=''.join(f'<label data-service="{paths[LINE_IDS[slug]]}"><input type="checkbox" name="linea" value="{slug}" aria-controls="linea-{slug}"> <span>{esc(line.etiqueta)}</span></label>' for slug,line in LINEAS.items())
 sections=''.join(supplier_line(slug,line) for slug,line in LINEAS.items())
 request_offer=commercial_mail('Consulta de compra para C.I. Centro','Buenos días. Quisiera consultar la disponibilidad y las condiciones de compra para mi empresa. ¿Qué información adicional necesitan para preparar la propuesta? Gracias.')
 more=''.join(a(i,label+ic('arr')) for i,label in [(12,'Nuestra empresa'),(13,'Cobertura'),(26,'Calidad y seguridad'),(24,'Guías para comparar ofertas'),(23,'Experiencia'),(15,'Directorio completo'),(PQR,'Radicar o consultar PQRS')])
 quote=ct(14,'Cotizar en línea','ink') if LIVE else ''
 offer=f'<a data-sup-mail class="line" href="{esc(request_offer)}">{ic("mail")}Solicitar por correo</a>'
 return f'''<article class="wrap supplier" data-supplier>
 <p class="sup-paper-heading" aria-hidden="true">C.I. Centro · Ficha de proveedor · <span data-sup-scope>Portafolio completo</span></p>
 <p class="sup-warning" data-sup-warning role="status">Esta es la ficha global con todas las líneas disponibles. Activa JavaScript para elegir servicios antes de imprimir o compartir.</p>
 <header class="sup-tools">
  <div>{photo('marca','','printmark',visible=True)}{kicker('C.I. Centro')}<h1>Ficha de proveedor</h1><p data-sup-title>Portafolio completo</p></div>
  {printbar()}
 </header>
 <fieldset class="sup-filter" aria-describedby="sup-help" hidden>
  <legend>¿Qué necesitas comprar?</legend>
  <p id="sup-help">Elige una o varias líneas para compartir o imprimir una ficha con los datos de tu compra.</p>
  <div class="sup-feedback"><p data-sup-status role="status"></p><button type="button" data-sup-jump>Ver ficha</button></div>
  <button type="button" class="sup-toggle" aria-expanded="true" aria-controls="sup-options" hidden>Elegir líneas</button>
  <div class="sup-options" id="sup-options"><button type="button" data-sup-reset aria-pressed="true">Vista global</button>{options}</div>
 </fieldset>
 <div class="sup-id">
  <dl><div><dt>Razón social</dt><dd>{esc(RAZON)}</dd></div><div><dt>NIT</dt><dd>{esc(NIT)}</dd></div></dl>
  {photo('equipo','Equipo de C.I. Centro en la sede de Manizales','sup-photo',True)}
 </div>
 <dl class="sup-keys">
  <div><dt>Matrícula mercantil</dt><dd>131667 · Cámara de Comercio de Manizales por Caldas</dd></div>
  <div><dt>Sede operativa</dt><dd>{esc(SEDE)}</dd></div>
 </dl>
 <section class="sup-doc">
  <div><h2>Registro en tu empresa</h2><p>Solicita a Comercial el RUT y el certificado de existencia y representación legal. Si tu empresa utiliza un formato de vinculación, indica el canal para diligenciarlo y la vigencia exigida para los documentos.</p></div>
  {supplier_action(request_docs,'Solicitar documentos')}
 </section>
 {sections}
 <section class="sup-offer">
  <h2>Cotización y cobertura</h2>
  <div><p>Indica tu empresa, el municipio, el alcance y la fecha que necesitas. Si compras para varias sedes, detalla los requisitos de cada una.</p>
  <p>Comercial confirma la disponibilidad por sede. Antes de emitir la orden, revisa el precio, los impuestos, los plazos, la forma de pago y la vigencia de la oferta.</p>
  {links(quote,offer)}</div>
 </section>
 <section class="sup-people"><h2>Contactos por servicio</h2><dl>{''.join(contacts)}</dl></section>
 <nav class="sup-more" aria-label="Más información para Compras">{more}</nav>
 </article>'''
page(16,f'Ficha de proveedor de {RAZON}, NIT {NIT}. Datos de registro, documentos, líneas de servicio y contactos para Compras.',supplier())

page(24,'Guías para comparar ofertas por servicio, preparar una compra y conciliar entregas de combustible.',mast('Guías técnicas','Guías para Compras y Operaciones','Elige una guía para saber qué pedir, qué comparar y qué preguntas hacer antes de aprobar una oferta.')+buying_guides()+'<section class="wrap band compact"><h2>Pedidos y entregas de ACPM</h2>'+cards([(20,'ruta','Preparar una cotización de ACPM','Cómo especificar el destino, los galones y la frecuencia de suministro.'),(25,'tirilla','Conciliar una remisión','Cómo comparar tirillas sin duplicar el volumen.')])+'</section>'+nextlinks('Para evaluar proveedores',(16,'Ficha de C.I. Centro'),(26,'Calidad y seguridad')))

def article(i,tag,title,desc,pic,rows,cta):
 visual=photo(pic,early=True)
 if i==25:
  # La máquina representa el primer destino. El comprobante se lee en la tabla.
  visual=('<div class="eg-pair"><figure class="eg-destination">'+visual+
          '<figcaption>Primer equipo del ejemplo<br><strong>EX-04</strong></figcaption></figure>'+
          ejemplo_entrega('remision')+'</div>')
 page(i,desc,'<article class="wrap guide">'+kicker(tag)+'<h1>'+title+'</h1><p class="big">'+desc+'</p>'+printbar()+visual+''.join(f'<section><h2>{h}</h2><p>{p}</p></section>' for h,p in rows)+links(*cta)+'</article>')
article(20,'Guía de Compras','Cómo solicitar ACPM para una obra','Una solicitud útil distingue el volumen mensual del volumen por entrega y deja claro quién recibirá el producto.','ruta',[('Define el destino','Indica municipio, departamento y sede. Elige si el producto se entrega a la maquinaria, a un tanque o a ambos. Si todavía estás evaluando ubicaciones, dilo en la solicitud.'),('Aclara la unidad y la frecuencia','Si planeas cuatro entregas de 500 galones, pide una oferta para 500 galones por entrega y 2.000 galones en total. Un promedio mensual por sí solo no describe la operación.'),('Describe el acceso','Resume restricciones de ingreso y horarios. Comparte los detalles sensibles únicamente por el canal acordado con Logística.'),('Pide ofertas comparables','Incluye el mismo punto de entrega, fechas, frecuencia, unidad y alcance de transporte en cada consulta. Solicita el detalle de los soportes disponibles antes de decidir.'),('Ejemplo de solicitud de una obra','«Solicitamos una oferta para abastecer el tanque de nuestra obra en Manizales. Necesitamos cuatro entregas de 500 galones de ACPM, una por semana, los lunes de 8 a 10 a. m. Por favor, detallen el valor con transporte, la vigencia de la oferta y los soportes por despacho».')],[request_line('acpm','Cotizar ACPM para obra'),a(13,'Cobertura','line'),a(34,'Modalidades de entrega','line'),a(16,'Ficha para Compras','line','?lineas=acpm')])
article(25,'Guía de Operaciones','Cómo conciliar las entregas','Una remisión puede reunir varias tirillas. Compara los dos totales por separado para evitar que una entrega figure dos veces.','obra',[('Delimita el corte','Usa el mismo proyecto, frente, fecha de corte y unidad. Distingue el equipo o tanque y verifica que cada identificador de tirilla pertenezca a la entrega revisada.'),('Ejemplo de dos entregas en una remisión','Una máquina recibe 90 galones y otra recibe 145. Si ambas tirillas figuran en una misma remisión, el total que debe leerse en ella es de 235 galones. Para calcular el volumen entregado, suma las dos tirillas o toma una sola vez el total de la remisión.'),('Revisa las diferencias','Si la remisión indicara 240 galones, habría 5 galones por aclarar. Conserva el dato original y solicita la revisión. Una diferencia no determina por sí sola la causa.'),('Si recibiste el ACPM en un tanque','Para comparar la remisión usa los galones que entraron al tanque. Revisa por separado los retiros que hizo cada máquina después de la entrega.')],[ct(PQR,'Radicar una diferencia','ink'),a(8,'Cómo entregamos','line'),a(15,'Solicitar revisión','line'),a(15,'Consultar una factura','line','#facturacion')])
article(26,'Calidad y seguridad','Qué se verifica en una entrega','La medición del volumen y la revisión de la calidad del producto responden a preguntas diferentes.','operador',[('Volumen y destino','Compara el registro de entrega con la identificación del equipo o tanque y la referencia del frente. Verifica cómo se agrupan los soportes en el informe.'),('Control de producto','Consulta con el equipo técnico el alcance de las revisiones de transparencia y presencia de agua, el método aplicable y los documentos que pueden acompañar la entrega.'),('Condiciones del sitio','La evaluación incluye las reglas de ingreso de cada operación y las condiciones del punto de entrega. Las obligaciones específicas se acuerdan con el responsable del proyecto.'),('Documentos para tu empresa','Si tu obra exige un soporte de calidad específico, indícanos el nombre del documento y la sede de entrega para acordar el alcance antes del despacho.')],[ct(request_docs,'Solicitar documentos de registro','ink'),a(16,'Ficha de proveedor','line'),a(8,'Ver proceso','line'),a(40,'Control de calidad','line'),a(15,'Consultar con Logística','line','#logistica')])

# El identificador acompaña a cada autorización del formulario que muestra este aviso.
NOTICE='CI-2027-01-01'
privacy_email=a('mailto:lidercomercial@cicentro.com.co','lidercomercial@cicentro.com.co')
logistica_email=a('mailto:liderlogistica@cicentro.com.co','liderlogistica@cicentro.com.co')
def creditos_fotos():
 rows=[]
 seen=set()
 for r in FOTOS:
  if r['fuente'] in seen or r['licencia']=='Archivo institucional':continue
  seen.add(r['fuente'])
  adj=r['ajustes']
  if 'BY-SA' in r['licencia']:adj+=' La adaptación conserva la misma licencia.'
  rows.append(f'<li><strong>{esc(r["alt"])}</strong><br><a href="{esc(r["fuente"])}">{esc(r["titulo"])}</a>, de {esc(r["autor"])}. <a href="{esc(r["licencia_url"])}">{esc(r["licencia"])}</a>. {esc(adj)}</li>')
 aviso=''
 if any('dvidshub.net' in (r['fuente']+r.get('licencia_url','')) or 'DoW' in r['licencia'] for r in FOTOS):
  aviso=('<p>El uso de imágenes del Departamento de Guerra de Estados Unidos no implica su respaldo a C.I. Centro.</p>'
         '<p lang="en">The appearance of U.S. Department of War (DoW) visual information does not imply or constitute DoW endorsement.</p>')
 return ('<section id="fotografias"><h2>Créditos fotográficos</h2>'
         '<p>La portada pertenece al archivo de C.I. Centro. Cada fotografía de referencia tiene su propia licencia y conserva los créditos de su autor.</p>'
         '<p>Las escenas ilustran el tipo de trabajo. No identifican a nuestros clientes ni acreditan la participación de C.I. Centro en las obras retratadas.</p>'
         f'<details class="photo-credits"><summary>Consultar las {len(rows)} fotografías de referencia</summary><ul>{"".join(rows)}</ul></details>{aviso}</section>')

def info(i,title,lead,items):
 if not LIVE:
  items=[(key,label.replace('CI Pulso','portal de clientes'),text.replace('CI Pulso','portal de clientes')) for key,label,text in items]
 sections=''.join(f'<section id="{key}"><h2>{label}</h2><p>{text}</p></section>' for key,label,text in items)
 if i==19:sections+=creditos_fotos()
 page(i,lead,'<article class="wrap guide legal">'+kicker('C.I. Centro Combustibles')+f'<h1>{title}</h1><p class="big">{lead}</p>'+sections+a(15,'Canales de atención','line')+'</article>')
info(18,'Privacidad',f'{RAZON} trata tus datos para responder a tus solicitudes, preparar cotizaciones y gestionar el acceso a los proyectos de tu empresa.',[
 ('responsable','Quién responde por tus datos',f'{RAZON} · NIT {NIT}. {SEDE}. '+whatsapp('310 334 2007')+'. '+privacy_email+'.'),
 ('derechos','Consulta, corrección y supresión','Para conocer, actualizar o rectificar tus datos, solicitar prueba de tu autorización, preguntar por su uso, revocarla o pedir la supresión cuando proceda, escribe a '+privacy_email+' o dirígete a nuestra sede. Puedes solicitar gratuitamente la política de tratamiento vigente por estos medios. Indica tu nombre, cómo contactarte, qué necesitas y, si existe, la referencia del caso. Verificaremos tu identidad antes de entregar información. Si tu reclamo sigue sin resolverse, puedes acudir a la Superintendencia de Industria y Comercio después de agotar el trámite correspondiente.'),
 ('cotizaciones','Cuando pides una cotización','Comercial usa los datos de tu empresa, tu nombre, un correo o teléfono y la información del proyecto para evaluar tu solicitud y contactarte. Puede consultar a Logística o al equipo técnico para revisar la viabilidad. Solicitar una propuesta no te inscribe en campañas publicitarias.'),
 *([('canal','Cómo conociste a C.I. Centro','Si eliges un medio en el formulario de cotización, guardamos tu respuesta con la referencia de la solicitud para evaluar nuestros canales de atención. Solo si marcas la casilla adicional podemos incluir la página pública anterior de este sitio. Omitimos parámetros, búsquedas y direcciones externas. Puedes cotizar sin responder ni marcar la casilla.')] if LIVE and HOST=='https://cicentro.com.co' else []),
 ('pqrs','Cuando radicas una PQRS','Usamos la identificación, los datos de contacto, el relato y los soportes que aportas para distinguir tu caso, asignarlo, responder y hacer seguimiento. El equipo de mejora continua y los responsables autorizados tienen acceso al registro. <span data-module="pqr">Para '+a(PQR,'consultar el estado de tu PQRS')+', pega el número completo del radicado y selecciona «Consultar estado». Guarda ese número en privado. </span>Si el formulario solicita tu identificación o NIT, escribe solo el número. No adjuntes copias de documentos de identidad. Evita incluir datos sensibles o información innecesaria de terceros.'),
 ('pulso','Acceso a CI Pulso','Tu empresa designa a las personas autorizadas. Usamos su nombre y correo para invitarlas, identificar sus cuentas y administrar permisos. Registramos accesos y acciones de seguridad. Las entregas provienen de nuestra operación y de las mediciones disponibles. Una referencia de vehículo o equipo puede asociarse a una persona según el contexto. '+a(19,'Consulta las condiciones de CI Pulso',params='#ci-pulso')+'.'),
 ('conservacion','Conservación y proveedores','Conservamos el historial operativo de entregas para la trazabilidad interna. Los datos que identifican a personas se conservan mientras sean necesarios para la finalidad informada o exista un deber legal o contractual. Usamos servicios de alojamiento, correo y almacenamiento para gestionar las solicitudes y proteger el acceso. Desactivar una cuenta no elimina el historial de entregas de la empresa.'),
 *([('navegador','Datos en este navegador','Las sesiones de acceso usan cookies técnicas. Al pasar de Cobertura a Cotización, esta pestaña puede conservar ubicación, modalidad, frecuencia y condiciones de acceso. El formulario recupera esos datos durante dos minutos y los retira al leerlos. Para evitar solicitudes duplicadas puede reutilizar una referencia técnica de envío durante 24 horas.'),
 *([('mapa','Mapa de clics en páginas públicas','Para mejorar la navegación, contamos por defecto el primer clic o toque en una zona habilitada por cada carga de página. Tu navegador lo aproxima a una celda. Sumamos por página, sección, grupo de ancho de pantalla y semana. El mapa no instala cookies ni guarda direcciones IP, identificadores de visitante, datos de formularios, recorridos individuales o coordenadas exactas. Excluimos las áreas privadas y PQRS. Mostramos solo celdas con al menos 20 pulsaciones de semanas cerradas y conservamos la semana en curso y las 12 anteriores. El alojamiento procesa los datos técnicos necesarios para recibir las conexiones y proteger el sitio. Puedes desactivar este conteo en este navegador con el botón que aparece a continuación. También respetamos las señales de privacidad GPC y DNT.')] if HOST=='https://cicentro.com.co' else []),
 ('medicion','Medición detallada opcional','Si se ofrece la medición y la aceptas, resumimos clics por zonas, desplazamiento, visibilidad y tiempo de actividad. Excluimos formularios, PQRS y áreas privadas. La elección se guarda en este navegador hasta 180 días. En esta medición adicional, la depuración retira del mapa detallado los datos de más de 90 días y de los resúmenes los de más de 13 meses. Puedes retirar el permiso para futuras mediciones.'+
 '<br><button type="button" class="btn line" id="ci-rechazar" hidden>Desactivar la medición en este navegador</button> <button type="button" class="btn line" id="ci-restablecer" hidden>Restablecer preferencias</button> <span role="status" id="ci-eleccion"></span>')] if LIVE else []),
 ('version','Versión del aviso',NOTICE+' del 1 de enero de 2027. Este aviso resume el tratamiento de datos en los canales web de C.I. Centro.')
])
info(19,'Información legal',f'{RAZON} · NIT {NIT}',[
 ('contacto','Identificación y contacto',SEDE+'. '+whatsapp('310 334 2007')+' · '+privacy_email+' '+a(16,'Ficha de proveedor')),
 ('cotizacion','Cómo solicitar una propuesta','Este sitio recibe solicitudes de cotización. Comercial revisa contigo el alcance, la disponibilidad, las condiciones de entrega y la vigencia de la propuesta. Consultar cobertura o enviar una solicitud no confirma un pedido ni un despacho. Las condiciones se acuerdan para cada proyecto. '+a(14,'Solicitar cotización')),
 ('ci-pulso','Condiciones de uso de CI Pulso','C.I. Centro habilita el acceso por invitación para las personas designadas por cada empresa. Crea tu contraseña personal al activar la cuenta. No compartas claves ni códigos. Consulta únicamente los proyectos asignados y protege los informes que descargues. Si cambia la persona encargada, pierdes el acceso o necesitas solicitar una baja, escribe a Logística en '+logistica_email+'.'),
 ('entregas','Alcance del historial','El portal permite consultar los consumos registrados en nuestras entregas. El detalle disponible depende de los registros de la operación, de la información suministrada por el proveedor de medición electrónica y del último corte incorporado. La ausencia de un registro no implica consumo cero. Para revisar una diferencia, informa a Logística el proyecto, la fecha y la remisión.'),
 ('imagenes','Imágenes y ejemplos','El sitio combina imágenes del archivo de C.I. Centro con fotografías de referencia. Estas últimas ilustran actividades y sectores. No identifican operaciones, activos ni contratos de nuestros clientes.'),
 ('datos','Tratamiento de datos',a(18,'Consultar el aviso de privacidad')+' · '+a(18,'Ejercer mis derechos',params='#derechos'))
])

page(0,'La dirección solicitada no existe.',mast('Página no encontrada','¿Qué necesitas consultar?','Esta dirección pudo haber cambiado. Retoma la búsqueda desde las soluciones o contacta al equipo.',links(ct(2,'Ver soluciones','ink'),a(15,'Atención','line'),a(1,'Inicio','line'))))
if opt.tienda_cms:
 from src.tienda import tienda, ARTICULOS
 # Solo identificadores y nombres públicos. El CMS retira estos datos al apagar la tienda.
 desc,body=pages[14]
 options=''.join(f'<option value="{code}">{esc(name)}</option>' for code,_,name,_ in ARTICULOS)
 pages[14]=(desc,body+f'<datalist id="ti-articulos" data-module="tienda">{options}</datalist>')
 page(TIENDA,'Arma tu lista de filtros, acoples y suministros industriales para solicitar una cotización a C.I. Centro.',tienda(photo,a,kicker))
paths[0]='/404.html';titles[0]='Página no encontrada'
def indexable(i):return LIVE and i not in (0,10,11)

def html(i,desc,body):
 routes=paths[i]
 crumbs,trailids=trail(i)
 url=HOST+routes
 idx=indexable(i)
 og={i:'sector-'+sector_slug(i) for i in SECTOR_VIEW}
 og.update({TIENDA:'linea-suministros',5:'sector-infraestructura',2:'maquina',13:'ruta',14:'portada',15:'equipo',16:'equipo',20:'ruta',21:'tanque',22:'sector-energia',23:'viaducto',24:'flota',25:'obra',26:'operador',1:'portada',3:'maquina',4:'tanque',8:'obra',12:'equipo'})
 og.update({k:PORTAFOLIO[v]['imagen'] for k,v in BY_PAGE.items()})
 og=og.get(i,'flota')
 image=HOST+'/assets/'+og+'.webp'
 width,height=dimensiones_webp(ASSETS/(og+'.webp'))
 alt={'linea-suministros':PORTAFOLIO['suministros']['alt'],'portada':'Carrotanques en el patio de C.I. Centro','maquina':'Entrega de combustible a una excavadora',
      'ruta':'Carrotanque en una vía de montaña','equipo':'Equipo de C.I. Centro en Manizales',
      'tanque':'Tanques de almacenamiento de combustible','viaducto':'Viaducto en una zona montañosa de Colombia',
      'operador':'Operario en el equipo de suministro','tirilla':'Comprobante de una entrega de combustible',
      'flota':'Carrotanques en la base de C.I. Centro',
      **{'sector-'+sector_slug(k):v[2] for k,v in SECTOR_VIEW.items()}}
 if og in ALT_FOTO:image_alt=ALT_FOTO[og]
 elif i in BY_PAGE:image_alt=PORTAFOLIO[BY_PAGE[i]]['alt']
 else:image_alt=alt[og]
 article=i in (20,25,26)
 name=TITULOS.get(i,SECTORES[sector_slug(i)]['titulo'] if i in SECTOR_VIEW else titles[i])
 if i==12:metatitle=esc(name)
 elif i==10:metatitle='CI Pulso | Control de entregas de combustible'
 else:metatitle=esc(name+(' | C.I. Centro' if i in TITULOS or i in SECTOR_VIEW else ' | C.I. Centro Combustibles'))
 brand={'name':'C.I. Centro Combustibles','alternateName':'C.I. Centro'}
 ld=[{'@type':'Organization','@id':HOST+'/#empresa',**brand,'legalName':RAZON,'taxID':NIT,'url':HOST+'/','image':HOST+'/assets/portada.webp','logo':HOST+'/assets/marca.webp','telephone':'+573103342007','email':'lidercomercial@cicentro.com.co','address':{'@type':'PostalAddress','addressLocality':'Manizales','addressRegion':'Caldas','addressCountry':'CO','streetAddress':'Km 11, vía al Magdalena'}}]
 # Vincular la identidad comercial y los recursos públicos sin crear sucursales,
 # coberturas, tarifas, reseñas, fechas ni acreditaciones que no figuren en el sitio.
 empresa={'@id':HOST+'/#empresa'}
 ld[0].update({'sameAs':list(REDES_OFICIALES.values()),
               'description':'C.I. Centro Combustibles suministra ACPM a boca de máquina y ofrece almacenamiento, mantenimiento industrial y soluciones de energía solar.',
               'contactPoint':{'@type':'ContactPoint','contactType':'Ventas','availableLanguage':'es','url':HOST+paths[15],
                               'telephone':ld[0]['telephone'],'email':ld[0]['email']}})
 ld.append({'@type':'WebSite','@id':HOST+'/#sitio',**brand,
            'url':HOST+'/','publisher':empresa,'inLanguage':'es-CO'})
 foto={'@type':'ImageObject','@id':url+'#imagen','contentUrl':image,'url':image,'width':width,'height':height,'caption':image_alt}
 # Los créditos corresponden al archivo fuente. No atribuir a la empresa
 # fotografías de terceros ni ofrecer licencias sobre el archivo institucional.
 foto['encodingFormat']='image/webp'
 ref=next((v for v in FOTOS if Path(v['ruta']).stem==og),None)
 if ref:
  foto['creditText']=ref['autor']
  if ref['licencia_url'].startswith('https://') and not ref['licencia'].startswith('Dominio público'):
   foto['license']=ref['licencia_url']
  if ref['fuente'].startswith('https://'):
   foto['isBasedOn']=ref['fuente']
  if ref['licencia']=='Archivo institucional':
   foto['creator']={**empresa,'@type':'Organization','name':brand['name']}
 web={'@type':'WebPage','@id':url+'#pagina','url':url,'name':name,'description':desc,'inLanguage':'es-CO',
      'isPartOf':{'@id':HOST+'/#sitio'},'publisher':empresa,'primaryImageOfPage':foto}
 ld.append(web)
 if i in (1,12,15,16,19):web['about']=empresa
 if i in (1,12,16):web['mainEntity']=empresa
 if i==1 and CASE:ld.append(brand_graph())
 if trailids:
  web['breadcrumb']={'@id':url+'#ruta'}
  ld.append({'@type':'BreadcrumbList','@id':url+'#ruta','itemListElement':[
   {'@type':'ListItem','position':k+1,'name':trail_label(j) if j!=i else titles[i],'item':HOST+paths[j]} for k,j in enumerate(trailids)]})
 if i in (3,4,21) or i in BY_PAGE or i in SECTOR_VIEW:
  web['mainEntity']={'@id':url+'#servicio'}
  # El servicio conserva el nombre que ve Compras y distingue el sector al que va dirigido.
  service={'@type':'Service','@id':url+'#servicio','name':unescape(re.search(r'<h1>([^<]+)</h1>',body)[1]),
           'provider':empresa,'mainEntityOfPage':{'@id':web['@id']},'url':url,'description':desc,
           'image':image,'serviceType':PORTAFOLIO[BY_PAGE[i]]['nombre'] if i in BY_PAGE else titles[i]}
  if i in SECTOR_VIEW:
   service['audience']={'@type':'BusinessAudience','name':SECTOR_VIEW[i][0]}
  ld.append(service)
 if article:
  web['mainEntity']={'@id':url+'#articulo'}
  headline=unescape(re.search(r'<h1>([^<]+)</h1>',body)[1])
  ld.append({'@type':'Article','@id':url+'#articulo','url':url,'headline':headline,'description':desc,
             'author':{**empresa,'@type':'Organization','name':brand['name'],'url':HOST+'/'},'publisher':empresa,'image':image,'inLanguage':'es-CO','mainEntityOfPage':{'@id':url+'#pagina'}})
 extra='compra' if LIVE and i in (13,14) else ''
 head=f'<link rel="stylesheet" href="/assets/{extra}.css"><script defer src="/assets/{extra}.js"></script>' if extra else ''
 if i==TIENDA:head+='<link rel="stylesheet" href="/assets/tienda.css?v=270101t"><script defer src="/assets/tienda.js?v=270101t"></script>'
 if LIVE and i==18:head+='<script defer src="/assets/privacidad.js?v=270101m"></script>'
 if i in (1,23) and CASE:head+='<link rel="stylesheet" href="/assets/trayectoria.css"><script defer src="/assets/trayectoria.js"></script>'
 if i==16:head+='<link rel="stylesheet" href="/assets/proveedor.css"><script defer src="/assets/proveedor.js"></script>'
 if i in SECTOR_VIEW or i in BY_PAGE or i in (1,2,5) or i in CASE_IDS:head+='<link rel="stylesheet" href="/assets/sectores.css">'
 head+='<link rel="stylesheet" href="/assets/portafolio.css">'
 if i in (2,24):head+='<script defer src="/assets/portafolio.js"></script>'
 if i in SECTOR_VIEW or i in BY_PAGE:
  faq_data=PORTAFOLIO[BY_PAGE[i]] if i in BY_PAGE else SECTORES[sector_slug(i)]
  web['hasPart']={'@id':url+'#preguntas'}
  body=body.replace('<section class="wrap si-answers">','<section class="wrap si-answers" id="preguntas">')
  ld.append({'@type':'FAQPage','@id':url+'#preguntas','mainEntity':[{'@type':'Question','name':h,'acceptedAnswer':{'@type':'Answer','text':txt}} for h,txt in faq_data['faq']]})
 data=json.dumps({'@context':'https://schema.org','@graph':ld},ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')
 # Solo se editan títulos y entradas sin etiquetas, el resto requiere revisión de código.
 if i and i!=1:
  body=re.sub(r'<h1>([^<]+)</h1>',rf'<h1><span data-edit="p{i}.title">\1</span></h1>',body,count=1)
 if i and i not in (16,18,19):
  body=re.sub(r'<p( class="big")?>([^<]+)</p>',rf'<p\1><span data-edit="p{i}.lead">\2</span></p>',body,count=1)
 if i==1:
  body=body.replace('<section class="home">','<section class="home" id="inicio">')
 content=nav(i)+'<main id="main">'+crumbs+'\n'+body+'</main>'+footer()
 if i not in (0,10,13,14,18,19,TIENDA):
  content=zonas_publicas(content,{paths[num]:slug for slug,num in LINE_IDS.items()})
 bing_verification='<meta name="msvalidate.01" content="20E076359454FBC2CFBE7D58E0B87220" />' if i==1 and HOST=="https://cicentro.com.co" else ""
 markup=f'''<!doctype html>
<html lang="es-CO"><head><meta charset="utf-8">{bing_verification}
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{metatitle}</title><meta name="description" content="{esc(desc)}">
<meta name="robots" content="{'index,follow,max-image-preview:large' if idx else 'noindex,nofollow'}">
<meta name="theme-color" content="#231e5c"><link rel="canonical" href="{url}">
<meta property="og:title" content="{metatitle}"><meta property="og:description" content="{esc(desc)}">
<meta property="og:type" content="{'article' if article else 'website'}"><meta property="og:site_name" content="C.I. Centro Combustibles"><meta property="og:locale" content="es_CO">
<meta property="og:image" content="{image}"><meta property="og:url" content="{url}">
<meta property="og:image:type" content="image/webp"><meta property="og:image:width" content="{width}"><meta property="og:image:height" content="{height}">
<meta property="og:image:alt" content="{esc(image_alt)}"><meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{metatitle}"><meta name="twitter:description" content="{esc(desc)}">
<meta name="twitter:image" content="{image}"><meta name="twitter:image:alt" content="{esc(image_alt)}">
{'<link rel="preload" as="image" type="image/webp" href="/assets/portada.webp" fetchpriority="high">' if i==1 else ''}
<link rel="icon" type="image/webp" href="/assets/marca.webp"><link rel="preload" href="/assets/bold.woff" as="font" type="font/woff" crossorigin>
<link rel="stylesheet" href="/assets/base.css"><noscript><style>#burger,.expand{{display:none!important}}@media(max-width:995px){{.bar{{position:static}}.navrow{{height:auto;flex-wrap:wrap}}#nav{{display:grid;grid-template-columns:1fr 1fr;position:static;order:3;width:100%;padding:8px 0;box-shadow:none}}.onlymob{{grid-column:1/-1}}.onlymob a{{display:inline-block;margin-right:12px}}.navgroup>a{{white-space:normal}}}}</style></noscript><script src="/assets/site.js" defer></script>{head}
<script type="application/ld+json">{data}</script>
</head><body data-mode="{'live' if LIVE else 'contact'}" data-page="{i}"{mod(i)}>{content}</body></html>'''
 if not opt.offline:
  markup=re.sub(r'(/assets/(?:site\.js|sectores\.css))"',r'\1?v=270101iv"',markup)
  markup=markup.replace('/assets/base.css"', '/assets/base.css?v=270101iv"')
  markup=markup.replace('/assets/compra.js"', '/assets/compra.js?v=270101lista"')
  markup=markup.replace('/assets/portafolio.css"', '/assets/portafolio.css?v=261231f1"')
  markup=re.sub(r'(/assets/proveedor\.(?:js|css))"',r'\1?v=261230v4"',markup)
  markup=re.sub(r'(/assets/(?:site|sectores|compra|portafolio|trayectoria)\.(?:js|css))"',r'\1?v=261230v4"',markup)
 if opt.offline:
  depth=len([t for t in routes.strip('/').split('/') if t]) if i else 0
  def transform(m):
   x=m.group(2)
   route,fragment,anchor=x.partition('#')
   path,sep,query=route.partition('?')
   return m.group(1)+'../'*depth+path[1:]+('index.html' if path.endswith('/') else '')+sep+query+fragment+anchor+'"'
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
 document=versioned_photos(html(i,*p))
 target.write_text(document)
 if LIVE and i:
  fields={k:unescape(v) for k,v in re.findall(r'<span data-edit="p[0-9]+\.(title|lead)">([^<]+)</span>',document)}
  catalog[paths[i]]={'id':i,'lastmod':EDICIONES.get(i),'service':BY_PAGE.get(i,''),'name':titles[i],'description':p[0],
                     'module':modules.get(i,''),'fields':fields,'indexable':indexable(i),
                     'images':ImagenesPublicas(p[1]).images if indexable(i) else []}
  for image in catalog[paths[i]]['images']:
   image['src']=PHOTO_REV.get(image['src'],image['src'])
robots=robots_publico(HOST) if LIVE else 'User-agent: *\nDisallow: /\n'
manifest=OUT/'catalog.json'
if LIVE:
 # Medidas reales para la portada de Noticias, también al cambiar la fotografía.
 catalog['/']['newsCoverSize']=dimensiones_webp(ASSETS/'portada.webp')
 if PHOTO_REV:catalog['/']['newsCover']=PHOTO_REV['/assets/portada.webp']
 manifest.write_text(json.dumps({'origin':HOST,'robots':robots,'modules':{'pqr':'Radicación de PQRS','sectores':'Sectores','casos':'Experiencias y marcas','guias':'Guías técnicas','universidad':'Universidad','pulso':'CI Pulso',**({'tienda':'Tienda de suministros'} if opt.tienda_cms else {})},'pages':catalog,'marcas':[m['nombre'] for m in MARCAS] if CASE else []},ensure_ascii=False,indent=2))
else:manifest.unlink(missing_ok=True)
(OUT/'robots.txt').write_text(robots)
sitemap=OUT/'sitemap.xml'
if LIVE:sitemap.write_bytes(mapa_publico(HOST,catalog))
else:sitemap.unlink(missing_ok=True)
print(len(pages)-1,'rutas y 404 en',OUT,'producción' if LIVE else 'contacto directo')

