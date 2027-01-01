"""Comprobación independiente de los archivos producidos, sin servidores ni tráfico."""
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit
from xml.etree import ElementTree
import sys, subprocess, tempfile, shutil, json

ROOT=Path(__file__).resolve().parent
class Doc(HTMLParser):
    def __init__(self,path):
        super().__init__()
        self.mode='';self.module='';self.keys=[];self.refs=[]; self.meta={};self.h1=0;self.ids=set();self.jsonld=False
        self.copy=[];self.in_main=False
        self.feed(path.read_text())
    def handle_starttag(self,tag,attrs):
        obj=dict(attrs)
        if tag=='main': self.in_main=True
        if 'id' in obj:
            assert obj['id'] not in self.ids, obj['id']
            self.ids.add(obj['id'])
        if tag=='h1': self.h1+=1
        if tag=='meta': self.meta[obj.get('name')]=obj.get('content')
        if tag=='link' and obj.get('rel')=='canonical': self.canonical=obj['href']
        if tag=='body':
            self.mode=obj['data-mode'];self.module=obj.get('data-module','')
        if 'data-edit' in obj:self.keys.append(obj['data-edit'])
        if tag=='script':
            self.jsonld=obj.get('type')=='application/ld+json'
            if 'src' in obj:
                src=(obj['src'] or '').strip()
                parts=urlsplit(src)
                assert src and not parts.scheme and not parts.netloc and '\\' not in src and not src.startswith('//'), ('Script externo',src)
            else:
                assert self.jsonld, 'Solo se admite JSON-LD como script en línea en el sitio generado'
        if tag in ('img','a','link','script'):
            addr=obj.get('href') or obj.get('src')
            if addr:self.refs.append(addr)
    def handle_endtag(self,tag):
        if tag=='script':self.jsonld=False
        if tag=='main':self.in_main=False
    def handle_data(self,data):
        if self.jsonld:self.graph=json.loads(data)['@graph']
        if self.in_main:self.copy.append(data)
def sector_contract(folder,docs):
    """La comparación contempla publicación normal, subdirectorio y copia portátil."""
    from hashlib import sha256
    from urllib.parse import parse_qs
    headers=set()
    photos=set()
    questions=set()
    sectors=[f for f in docs if f.parent.parent==folder/'sectores']
    assert len(sectors)>=10
    for idx in (folder/'index.html',folder/'sectores/index.html'):
        page=idx.read_text()
        assert page.count('class="si-item"')==len(sectors),idx
    for path in sectors:
        slug=path.parent.name
        doc=docs[path]
        page=path.read_text()
        photos_here=[Path(urlsplit(ref).path).name for ref in doc.refs if ref.endswith('.webp') and 'marca.webp' not in ref]
        cover='sector-'+slug+'.webp'
        assert photos_here[0]==cover and len(photos_here)>=2,(path,photos_here)
        for file in photos_here[:2]:
            digest=sha256((folder/'assets'/file).read_bytes()).digest()
            assert digest not in photos,(path,file)
            photos.add(digest)
        assert 'content="'+doc.canonical.split('/sectores/')[0]+'/assets/'+cover+'"' in page,path
        assert all(cover in (folder/f).read_text() for f in ['index.html','sectores/index.html'])
        faq=next(e['mainEntity'] for e in doc.graph if e['@type']=='FAQPage')
        assert len(faq)>=2 and page.count('<details>')==len(faq)
        for q in faq:
            assert q['name'] not in questions and q['acceptedAnswer']['text']
            questions.add(q['name'])
        assert doc.meta['description'] not in headers
        headers.add(doc.meta['description'])
        for target in ('cotizar','cobertura'):
            assert any(target+'/' in ref and parse_qs(urlsplit(ref).query).get('sector')==[slug]
                       and 'modalidad=' in ref for ref in doc.refs), (slug,target)

def public_copy_contract(folder,docs,live):
    """Detecta retrocesos de contenido y de los recorridos por canal al compilar."""
    from urllib.parse import unquote
    blocked=('lorem ipsum','lorep ipsum','pendiente de revisión','insumo interno',
             'uso interno','texto de prueba','por validar con','pendiente de desarrollo',
             'ejemplo.com','@example.com','pruebas-pulso.','00000000','@localhost')
    legal='Comercializadora Industrial Centro S.A.S.'
    for f,d in docs.items():
        visible=' '.join(' '.join(d.copy).lower().split())
        assert visible, f
        for phrase in blocked:
            assert phrase not in visible and phrase not in d.meta['description'].lower(),(f,phrase)
        organization=next(obj for obj in d.graph if obj['@type']=='Organization')
        assert organization['legalName']==legal and organization['taxID']=='900.253.903-6', f
        assert all('pruebas-pulso.' not in ref for ref in d.refs),f
        assert f.parent.parent!=folder/'experiencia',f
        if f==folder/'experiencia/index.html':
            assert 'marca-empresa-' not in f.read_text()
            assert f.read_text().count('<details id="')>=24
            assert f.read_text().count('class="field-set"')==7
            assert f.read_text().count('class="field-example"')>=10
    path=folder/'compras/ficha-de-proveedor/index.html'
    sheet=docs[path]
    text=' '.join(sheet.copy)
    for label in [legal,'900.253.903-6','131667','Matrícula mercantil','Sede operativa','Imprimir o guardar PDF','Copiar enlace']:
        assert label in text,label
    for label in ('A boca de máquina','A tanque','Soportes de entrega','Cotización y cobertura','Registro en tu empresa','Contactos por servicio'):
        assert label in text,label
    for label in ('Por confirmar','Fuentes','Propuesta de valor'):
        assert label not in text,label
    assert any(ref.startswith('mailto:lidercomercial@') and 'RUT' in unquote(ref) for ref in sheet.refs)
    for account in ('lidercomercial','liderlogistica','facturacion'):
        assert 'mailto:'+account+'@cicentro.com.co' in sheet.refs
    assert 'ya tienes un radicado' in ' '.join(docs[folder/'atencion/index.html'].copy).lower()
    if live:
        pulso=docs[folder/'pulso/index.html']
        assert 'remisión' in ' '.join(pulso.copy)
        for action in ('ingresar','activar'):
            assert any(urlsplit(r).scheme=='https' and urlsplit(r).path=='/'+action for r in pulso.refs)
        for page in ('cotizar','cobertura'):
            assert 'máquina y tanque' in ' '.join(docs[folder/page/'index.html'].copy).lower(),page

def check(folder,count,live,case,base_path=''):
    docs={f:Doc(f) for f in folder.rglob('*.html')}
    assert len(docs)==count+1,len(docs)
    sector_contract(folder,docs)
    public_copy_contract(folder,docs,live)
    assert len({d.meta['description'] for d in docs.values()})==len(docs)
    assert len({d.canonical for d in docs.values()})==len(docs)
    home=(folder/'index.html').read_text()
    assert 'data-module="pqr"' in home
    if live:
        quote=(folder/'cotizar/index.html').read_text()
        assert 'name="autorizacion"' in quote and 'name="interes"' not in quote
        assert '/api/solicitudes' in (folder/'assets/compra.js').read_text()
    else:
        assert 'mailto:lidercomercial@cicentro.com.co' in (folder/'cotizar/index.html').read_text()
    lists=[x for x in docs[folder/'index.html'].graph if x['@type']=='ItemList']
    assert len(lists)==int(case)
    if case:
        brands=lists[0]['itemListElement']
        assert len(brands)==lists[0]['numberOfItems']>=40
        assert len(set(m['item']['logo'] for m in brands))==len(brands)
        for n,m in enumerate(brands,1):
            assert m['position']==n and m['item']['name'] in docs[folder/'index.html'].copy
            if 'url' in m['item']:assert m['item']['url'].startswith('https://')
            assert m['item']['logo'].split('/')[-1] in home
    graph={}
    for f,d in docs.items():
        graph[f]=set()
        assert d.h1==1 and d.graph and d.mode==('live' if live else 'contact'),f
        if not live:assert 'noindex' in d.meta['robots']
        html=f.read_text().lower()
        assert 'simulación, sin envío' not in html and '/pulso/demo/' not in html
        if not live:
            assert 'ci pulso' not in html and 'suministros.cicentro.co' not in html
            assert '<form' not in html
        if not case:assert 'marca-empresa-' not in html and '/experiencia/' not in html
        if f.name!='404.html':assert any(key.endswith('.title') for key in d.keys),f
        if f.relative_to(folder).parts[0]=='pulso':assert d.module=='pulso'
        for prefix,module in [('sectores','sectores'),('experiencia','casos'),('guias','guias')]:
            if f.relative_to(folder).parts[0]==prefix:assert d.module==module,f
        if base_path:assert d.canonical.startswith('https://rayo-dev10.github.io'+base_path+'/'),d.canonical
        for ref in d.refs:
            part=urlsplit(ref)
            if part.scheme:continue
            if folder.name=='portable':assert not part.path.startswith('/'),ref
            path=part.path
            if path.startswith('/') and base_path:
                assert path==base_path or path.startswith(base_path+'/'),ref
                path=path[len(base_path):]
            target=((folder/path.lstrip('/')) if path.startswith('/') else (f.parent/path) if path else f).resolve()
            if target.is_dir():target/='index.html'
            assert target.is_relative_to(folder) and target.is_file(),(f,ref)
            if part.fragment:assert part.fragment in docs[target].ids,(f,part.fragment)
            if target in docs:graph[f].add(target)
    reachable=set();pending=[folder/'index.html']
    while pending:
        page=pending.pop()
        if page in reachable:continue
        reachable.add(page);pending.extend(graph[page]-reachable)
    assert len(reachable)==count,set(graph)-reachable
    if live:
        urls={node.text for node in ElementTree.parse(folder/'sitemap.xml').iter() if node.tag=='{http://www.sitemaps.org/schemas/sitemap/0.9}loc'}
        assert urls=={d.canonical for d in docs.values() if 'noindex' not in d.meta['robots']}
    print(folder.name,live,case,len(reachable),'rutas accesibles',sum(len(d.refs) for d in docs.values()),'referencias examinadas')
if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp).resolve()
        shutil.copy2(ROOT/'build.py',root)
        shutil.copytree(ROOT/'src',root/'src')
        shutil.copytree(ROOT/'dist/assets',root/'dist/assets')
        for flags,base_path in [([],''),(['--base-path','/cicentromvp'],'/cicentromvp'),(['--offline'],''),(['--live'],''),(['--live','--without-case'],'')]:
            subprocess.run([sys.executable,'-B','build.py',*flags],cwd=root,check=True)
            case='--without-case' not in flags
            check(root/('portable' if '--offline' in flags else 'dist'),40+int('--live' in flags)-int(not case),'--live' in flags,case,base_path)

