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
        self.feed(path.read_text())
    def handle_starttag(self,tag,attrs):
        obj=dict(attrs)
        if 'id' in obj:
            assert obj['id'] not in self.ids, obj['id']
            self.ids.add(obj['id'])
        if tag=='h1': self.h1+=1
        if tag=='meta': self.meta[obj.get('name')]=obj.get('content')
        if tag=='link' and obj.get('rel')=='canonical': self.canonical=obj['href']
        if tag=='body':
            self.mode=obj['data-mode'];self.module=obj.get('data-module','')
        if 'data-edit' in obj:self.keys.append(obj['data-edit'])
        if tag=='script':self.jsonld=obj.get('type')=='application/ld+json'
        if tag in ('img','a','link','script'):
            addr=obj.get('href') or obj.get('src')
            if addr:self.refs.append(addr)
    def handle_endtag(self,tag):
        if tag=='script':self.jsonld=False
    def handle_data(self,data):
        if self.jsonld:self.graph=json.loads(data)['@graph']
def check(folder,count,live,case,base_path=''):
    docs={f:Doc(f) for f in folder.rglob('*.html')}
    assert len(docs)==count+1,len(docs)
    assert len({d.meta['description'] for d in docs.values()})==len(docs)
    assert len({d.canonical for d in docs.values()})==len(docs)
    home=(folder/'index.html').read_text()
    assert 'data-module="pqr"' in home
    if live:
        quote=(folder/'cotizar/index.html').read_text()
        assert 'name="autorizacion"' in quote and 'name="interes"' not in quote
        assert '/api/solicitudes' in (folder/'assets/compra.js').read_text()
    else:
        assert 'mailto:comercial@cicentro.com.co' in (folder/'cotizar/index.html').read_text()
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
        if not case:assert 'aris mining' not in html and '/experiencia/' not in html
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
        urls={node.text for node in ElementTree.parse(folder/'sitemap.xml').iter() if node.tag.endswith('}loc')}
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
            check(root/('portable' if '--offline' in flags else 'dist'),36+int('--live' in flags)-7*int(not case),'--live' in flags,case,base_path)

