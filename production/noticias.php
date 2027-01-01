<?php
declare(strict_types=1);
require_once __DIR__.'/edicion.php';
const NEWS_BASE='/admin/noticias';

// No hay ruta de publicación automática. Las propuestas externas se mantienen
// fuera de news_items y nunca participan en consultas públicas.
function noticias_disponibles(): bool {
    global $cfg;
    // La instancia anterior puede compartir MySQL con la oficial.
    return ($cfg['origin']??'')!=='https://portalci.rayogestion.com';
}
function noticias_estado(bool $lock=false): ?array {
    global $db;
    if (!$db) return null;
    try {
        return q('SELECT * FROM news_settings WHERE id=1'.($lock?' FOR UPDATE':''))->fetch()?:null;
    } catch (PDOException $e) {
        if ($e->getCode()!=='42S02') throw $e;
        return null;
    }
}
function noticias_activas(): array {
    global $db;
    if (!$db || !noticias_disponibles()) return [];
    try {
        $rows=q('SELECT i.slug,i.published,i.updated,r.title,r.summary
          FROM news_settings s JOIN news_items i ON i.enabled=1
          JOIN news_revisions r ON r.slug=i.slug AND r.version=i.live
          WHERE s.id=1 AND s.enabled=1 AND s.initialized=1 ORDER BY i.updated DESC,i.slug');
        return array_column($rows->fetchAll(),null,'slug');
    } catch (PDOException $e) {
        if ($e->getCode()!=='42S02') throw $e;
        return [];
    }
}
function noticias_revision(string $slug,int $version): array {
    $row=q('SELECT r.*,i.widget FROM news_revisions r JOIN news_items i ON i.slug=r.slug WHERE r.slug=? AND r.version=?',[$slug,$version])->fetch();
    if (!$row) abort_http(404);
    return $row;
}
function noticias_escribir(string $slug,int $v,array $text): void {
    global $user;
    if ($v===1) q('INSERT INTO news_items(slug,widget) VALUES (?,?)',[$slug,$text['widget']??'']);
    q('INSERT INTO news_revisions(slug,version,title,summary,body,sources,author) VALUES(?,?,?,?,?,?,?)',
        [$slug,$v,$text['title'],$text['summary'],$text['body'],$text['sources'],$user['id']]);
    if ($v>1) q('UPDATE news_items SET draft=?,revision=revision+1 WHERE slug=?',[$v,$slug]);
}
function noticias_entrada(): array {
    $values=[];
    foreach (['title'=>140,'summary'=>320,'body'=>14000,'sources'=>6000] as $key=>$limit) {
        $v=trim(str_replace(["\r\n","\r"],"\n",field($key)));
        if (($key!=='sources' && $v==='') || !mb_check_encoding($v,'UTF-8') || mb_strlen($v)>$limit ||
            preg_match('/[\x00-\x08\x0B-\x1F\x7F]/',$v) ||
            (in_array($key,['title','summary'],true) && str_contains($v,"\n")))
            throw new DomainException('Revisa la longitud y el contenido de los campos.');
        $values[$key]=$v;
    }
    $links=[];
    foreach (explode("\n",$values['sources']) as $url) {
        $url=trim($url);
        if ($url==='') continue;
        if (strlen($url)>1000 || !filter_var($url,FILTER_VALIDATE_URL) || parse_url($url,PHP_URL_SCHEME)!=='https'
            || parse_url($url,PHP_URL_USER)!==null || !str_contains((string)parse_url($url,PHP_URL_HOST),'.'))
            throw new DomainException('Usa una dirección HTTPS completa por línea para citar las fuentes.');
        $links[]=$url;
    }
    $values['sources']=implode("\n",array_unique($links));
    return $values;
}
function noticias_cambiar(): void {
    global $db,$user;
    $action=field('action');
    $role=$user['role'];
    $edit=in_array($role,['admin','editor'],true);
    $publish=in_array($role,['admin','publicador'],true);
    if ($action==='prepare') {
        if ($role!=='admin') abort_http(403);
        foreach (explode(';',file_get_contents(__DIR__.'/noticias.sql')) as $sql)
            if (trim($sql)!=='') $db->exec($sql);
    } elseif (in_array($action,['save','restore'],true) ? !$edit : !$publish) abort_http(403);
    $db->beginTransaction();
    $head=noticias_estado(true);
    $slug=trim(field('slug'));
    $target=NEWS_BASE;
    $stale='La edición cambió en otra sesión. Actualiza la página y comprueba la última versión.';
    if (!$head) throw new DomainException('Primero prepara la sección.');
    if ($action==='prepare') {
        if (!$head['initialized']) {
            foreach (NEWS_SEEDS as $key=>$seed) noticias_escribir($key,1,$seed);
            q('UPDATE news_settings SET initialized=1, revision=revision+1 WHERE id=1');
        }
        $msg='La sección está preparada. Revisa los borradores antes de publicarlos.';
    } else {
        if (!$head['initialized'] || field('head')!==(string)$head['revision']) throw new DomainException($stale);
        if ($action==='open' || $action==='close') {
            $on=$action==='open';
            if ($on && !q('SELECT COUNT(*) FROM news_items WHERE enabled=1 AND live IS NOT NULL')->fetchColumn())
                throw new DomainException('Primero enciende al menos una noticia. La sección sigue apagada.');
            q('UPDATE news_settings SET enabled=?,revision=revision+1 WHERE id=1',[(int)$on]);
            if ($on) {
                $now=time();
                q('UPDATE news_items SET published=COALESCE(published,?),updated=COALESCE(updated,?) WHERE enabled=1 AND live IS NOT NULL',[$now,$now]);
            }
            $msg=$on?'Sección encendida. Solo se ven las noticias encendidas.':'Sección apagada. Conservamos la selección de noticias.';
        } else {
            if (!preg_match('/\A[a-z0-9]+(?:-[a-z0-9]+)*\z/',$slug) || strlen($slug)>100)
                throw new DomainException('Usa letras minúsculas sin tildes, números y guiones simples en la dirección.');
            $item=q('SELECT * FROM news_items WHERE slug=? FOR UPDATE',[$slug])->fetch();
            if (field('revision')!==(string)($item['revision']??0)) throw new DomainException($stale);
            if ($action==='save') {
                $v=1+(int)($item['draft']??0);
                noticias_escribir($slug,$v,noticias_entrada());
                $msg='Borrador guardado. La versión que ve el público sigue igual.';
                $target.='?preview='.$slug;
            } elseif ($item && $action==='publish') {
                if (field('checked')!=='yes') throw new DomainException('Confirma que revisaste el texto y las fuentes.');
                $now=$head['enabled']?time():null;
                q('UPDATE news_items SET enabled=1, published=COALESCE(published,?),updated=IF(live=draft,updated,?),live=draft,revision=revision+1 WHERE slug=?',[$now,$now,$slug]);
                $msg=$head['enabled']?'La noticia está publicada.':'Noticia encendida. Sigue oculta hasta que enciendas la sección.';
            } elseif ($item && $action==='off') {
                q('UPDATE news_items SET enabled=0, revision=revision+1 WHERE slug=?',[$slug]);
                $msg='Noticia apagada. Las demás conservan su estado.';
            } elseif ($item && $action==='restore' && $edit) {
                $old=noticias_revision($slug,(int)field('version'));
                noticias_escribir($slug,1+(int)$item['draft'],$old);
                $msg='Recuperamos la versión como borrador.';
                $target.='?preview='.$slug;
            } else throw new DomainException('Operación no disponible.');
            // Evita que una aprobación de portada en otra pestaña incluya una selección que no se revisó.
            q('UPDATE news_settings SET revision=revision+1 WHERE id=1');
        }
    }
    audit('noticias.'.$action,$slug?:'seccion');
    $db->commit();
    $_SESSION['flash']=$msg;
    redirect_to($target);
}
function noticias_form(string $action,array $head,?array $item=null): string {
    return '<form method="post" action="'.NEWS_BASE.'" class="n-form">'.csrf().
        '<input type="hidden" name="action" value="'.h($action).'"><input type="hidden" name="head" value="'.(int)($head['revision']??0).'">'.
        '<input type="hidden" name="revision" value="'.(int)($item['revision']??0).'">'.
        ($item?'<input type="hidden" name="slug" value="'.h($item['slug']).'">':'');
}
function noticias_admin(): void {
    global $user;
    if (!cms_staff()) abort_http(403);
    if (!noticias_disponibles()) abort_http(404);
    if ($_SERVER['REQUEST_METHOD']==='POST') noticias_cambiar();
    $head=noticias_estado();
    $edit=in_array($user['role'],['admin','editor'],true);
    $publish=in_array($user['role'],['admin','publicador'],true);
    if (empty($head['initialized'])) {
        echo '<section class="panel"><h2>Noticias del sector</h2><p>La sección está apagada. Al prepararla se crean dos borradores privados.</p>';
        echo $user['role']==='admin'?noticias_form('prepare',[]).'<button>Preparar noticias</button></form>':'Una persona con perfil administrador debe preparar la sección.';
        echo '</section>';return;
    }
    $slug=$_GET['preview']??$_GET['edit']??'';
    if (!is_string($slug)) abort_http(400);
    $item=$slug!==''?q('SELECT * FROM news_items WHERE slug=?',[$slug])->fetch():null;
    if ($slug!=='' && !$item) abort_http(404);
    $base=NEWS_BASE;
    if (isset($_GET['edit'])||isset($_GET['preview'])) {
        $version=(int)($item['draft']??0);
        if (isset($_GET['preview'])) {
            if (!$item || (isset($_GET['v'])&&!is_string($_GET['v']))) abort_http(404);
            $version=(int)($_GET['v']??$version);
        }
        $t=$item?noticias_revision($slug,$version):[];
        echo '<a href="'.$base.'">← Volver a Noticias</a>';
        if (isset($_GET['edit'])) {
            if (!$edit) abort_http(403);
            ?><section class="panel"><h2><?=$item?'Editar borrador':'Nueva noticia'?></h2>
            <?=noticias_form('save',$head,$item)?>
            <?php if (!$item): ?><label>Dirección después de /noticias/<input required name="slug" maxlength="100" pattern="[a-z0-9]+(-[a-z0-9]+)*" placeholder="costos-de-transporte"></label><?php endif; ?>
            <label>Título<input required maxlength="140" name="title" value="<?=h($t['title']??'')?>"></label>
            <label>Resumen<textarea name="summary" required rows="3" maxlength="320"><?=h($t['summary']??'')?></textarea></label>
            <label>Texto del artículo <small>Separa los párrafos con una línea en blanco. Empieza los subtítulos con ## y un espacio.</small>
            <textarea required name="body" rows="14" maxlength="14000"><?=h($t['body']??'')?></textarea></label>
            <label>Fuentes <small>Un enlace HTTPS por línea</small><textarea name="sources" rows="4" maxlength="6000"><?=h($t['sources']??'')?></textarea></label>
            <button>Guardar borrador</button></form></section><?php return;
        }
        echo '<p class="notice">Vista previa privada · Versión '.$version.'</p>';
        noticias_articulo($t);
        if ($edit) echo '<p><a href="'.$base.'?edit='.h($slug).'">Editar borrador</a></p>';
        if ($publish && $version===(int)$item['draft']) {
            echo noticias_form('publish',$head,$item).'<label><input type="checkbox" required name="checked" value="yes"> Revisé el texto, los datos y las fuentes</label><button>'.
                ($item['enabled']?'Publicar esta versión':'Encender noticia').'</button></form>';
            if (!$head['enabled']) echo '<p>Para que se vea en el sitio también debes encender la sección.</p>';
        } elseif ($edit && $version!==(int)$item['draft']) {
            echo noticias_form('restore',$head,$item).'<input type="hidden" name="version" value="'.$version.'"><button>Recuperar como borrador</button></form>';
        }
        echo '<details><summary>Historial de versiones</summary>';
        foreach (q('SELECT version,saved_at FROM news_revisions WHERE slug=? ORDER BY version DESC',[$slug]) as $row)
            echo '<p><a href="'.$base.'?preview='.h($slug).'&amp;v='.(int)$row['version'].'">Versión '.(int)$row['version'].'</a> · '.h($row['saved_at']).'</p>';
        echo '</details>';return;
    }
    $rows=q('SELECT i.*, r.title,r.summary FROM news_items i JOIN news_revisions r ON i.slug=r.slug AND r.version=i.draft ORDER BY i.enabled DESC,r.saved_at DESC,i.slug')->fetchAll();
    $count=count(array_filter($rows,fn($i)=>$i['enabled']));
    ?><section class="panel n-head"><div><h2>Sección de noticias · <?=$head['enabled']?'Encendida':'Apagada'?></h2>
    <p><?=$count?> de <?=count($rows)?> noticias encendidas. La portada aparece cuando la sección y al menos una noticia están encendidas.</p>
    <p>Publicación automática desactivada</p></div>
    <?php if ($publish): ?><?=noticias_form($head['enabled']?'close':'open',$head)?><button <?=$count||$head['enabled']?'':'disabled'?>><?=$head['enabled']?'Apagar sección':'Encender sección'?></button></form><?php endif; ?>
    </section><div class="n-actions"><?php if ($edit): ?><a class="button" href="<?=$base?>?edit=">Nueva noticia</a><?php endif; ?>
    <?php if ($head['enabled']&&$count): ?><a href="/noticias/">Ver portada pública</a><?php endif; ?></div>
    <?php foreach ($rows as $r): $slug=h($r['slug']); ?>
      <section class="panel n-head"><div><strong><?=$r['enabled']?($head['enabled']?'Visible':'Encendida · Sección apagada'):'Apagada'?></strong>
      <?php if ($r['enabled'] && $r['draft']!=$r['live']): ?><p>Versión <?=$r['live']?> encendida · El título y el resumen corresponden al borrador pendiente.</p><?php endif; ?>
      <h2><?=h($r['title'])?></h2><p><?=h($r['summary'])?></p>
      <p>Borrador <?=$r['draft']?> · <?=$r['live']?'Última versión aprobada '.$r['live']:'Sin publicar'?></p>
      <div class="n-actions"><a href="<?=$base?>?preview=<?=$slug?>">Vista previa</a>
      <?php if ($edit): ?><a href="<?=$base?>?edit=<?=$slug?>">Editar</a><?php endif; ?>
      <?php if ($head['enabled']&&$r['enabled']): ?><a href="/noticias/<?=$slug?>/">Ver publicación</a><?php endif; ?></div></div>
      <?php if ($publish && $r['enabled']): ?><?=noticias_form('off',$head,$r)?><button class="secondary">Apagar noticia</button></form><?php endif; ?></section>
    <?php endforeach;
}

function noticias_menu(string $html): string {
    $link='<a href="/noticias/">Noticias del sector</a>';
    $html=str_replace('<h3>Empresa</h3>','<h3>Empresa</h3>'.$link,$html);
    $html=preg_replace('~(<div [^>]*id="drop12"[^>]*>)~','$1'.$link,$html,1,$count);
    if (!$count) $html=str_replace('<div class="onlymob">','<div class="navgroup"><a href="/noticias/">Noticias</a></div><div class="onlymob">',$html);
    return $html;
}
function noticias_calculo(): void {
    ?><section class="n-calc" data-track="calculadora-precios"><h2>Calcule el cambio en su factura</h2>
    <p>Referencias de venta al público de la CREG. El cálculo mantiene el mismo volumen en ambos meses.</p>
    <div class="n-fields" hidden>
      <label>Ciudad<select id="n-city"><?php foreach (NEWS_RATES as $name=>$rates): ?>
      <option value="<?=h(json_encode($rates))?>"><?=h($name)?></option><?php endforeach; ?></select></label>
      <label>Combustible<select id="n-fuel"><option>ACPM</option><option>Gasolina corriente</option></select></label>
      <label>Galones al mes<input id="n-gal" type="number" min="0" max="100000000" required step="0.01" inputmode="decimal" value="1000"></label>
    </div>
    <output id="n-cost" for="n-city n-fuel n-gal" aria-live="polite"></output>
    <details><summary>Ver las 13 ciudades</summary>
    <table><caption>Pesos por galón en enero de 2027</caption><thead><tr><th scope="col">Ciudad</th><th scope="col">ACPM</th><th scope="col">Gasolina corriente</th></tr></thead><tbody>
    <?php foreach (NEWS_RATES as $name=>$r): ?><tr><th scope="row"><?=h($name)?></th><td>$<?=number_format($r[0][1],0,',','.')?></td><td>$<?=number_format($r[1][1],0,',','.')?></td></tr><?php endforeach; ?>
    </tbody></table></details></section><script defer src="/assets/noticias.js?v=270101"></script><?php
}
function noticias_articulo(array $row): void {
    ?><article class="n-story" data-track="nota">
    <header><p class="n-eyebrow">C.I. Centro Combustibles<?php if (!empty($row['published'])): ?> · <time datetime="<?=date('c',(int)$row['published'])?>"><?=date('d/m/Y',(int)$row['published'])?></time><?php endif; ?></p>
    <h1><?=h($row['title'])?></h1><p class="n-deck"><?=h($row['summary'])?></p></header>
    <?php foreach (preg_split('/\n\s*\n/',trim($row['body'])) as $part) {
        if (str_starts_with($part,'## ')) echo '<h2>'.h(substr($part,3)).'</h2>';
        else echo '<p>'.nl2br(h($part),false).'</p>';
    }
    if ($row['widget']==='precios-2027') noticias_calculo();
    if ($row['sources']!=='') {
        echo '<aside class="n-sources" data-track="fuentes"><h2>Fuentes</h2><ul>';
        foreach (explode("\n",$row['sources']) as $link) {
            $label=parse_url($link,PHP_URL_HOST);
            if ($row['widget']==='precios-2027') {
                $index=array_search($link,explode("\n",NEWS_SEEDS['precios-gasolina-acpm-enero-2027']['sources']),true);
                if ($index!==false) $label=['Ministerio de Minas y Energía · Ajuste del 1 de enero','CREG · Circular 393 de 2026 · Enero','CREG · Circular 381 de 2026 · Diciembre (PDF)'][$index];
            }
            echo '<li><a rel="noopener noreferrer" href="'.h($link).'">'.h($label).'</a></li>';
        }
        echo '</ul></aside>';
    }
    echo '</article>';
}
function noticias_publicas(string $path,array $notes,array $catalog,array $state,string $mode): never {
    global $cfg;
    if (!preg_match('~^/noticias(?:/([a-z0-9-]+))?/?$~D',$path,$match)) abort_http(404);
    $slug=$match[1]??'';
    if ($slug!=='' && !isset($notes[$slug])) abort_http(404);
    if (!str_ends_with($path,'/')) {header('Location: '.$path.'/',true,308);exit;}
    $origin=$catalog['origin'];
    $row=null;
    if ($slug!=='') {
        $row=q('SELECT r.*, i.widget,i.published,i.updated FROM news_settings s JOIN news_items i ON i.enabled=1
            JOIN news_revisions r ON r.slug=i.slug AND r.version=i.live WHERE s.id=1 AND s.enabled=1 AND i.slug=?',[$slug])->fetch();
        if (!$row) abort_http(404);
    }
    $title=$row['title']??'Noticias del sector';
    $description=$row['summary']??'Precios de combustibles en Colombia y guías para planear las compras de su operación.';
    $url=$origin.$path;
    $publisher=['@type'=>'Organization','name'=>'C.I. Centro Combustibles','url'=>$origin.'/','logo'=>$origin.'/assets/marca.webp'];
    $data=['@context'=>'https://schema.org','@type'=>$row?'NewsArticle':'CollectionPage','url'=>$url,
        'name'=>$title,'description'=>$description,'inLanguage'=>'es-CO','publisher'=>$publisher,'image'=>$origin.'/assets/portada.webp'];
    if ($row) {
        $data+=['headline'=>$title,'datePublished'=>date('c',(int)$row['published']),'dateModified'=>date('c',(int)$row['updated']),
            'mainEntityOfPage'=>$url,'author'=>$publisher,'citation'=>array_values(array_filter(explode("\n",$row['sources'])))];
    } else {
        $data['hasPart']=array_map(fn($key)=>['@type'=>'NewsArticle','url'=>$url.$key.'/','name'=>$notes[$key]['title']],array_keys($notes));
    }
    $chrome=noticias_menu(cms_html('/',file_get_contents(__DIR__.'/pages/index.html'),$catalog,$state,$mode));
    preg_match('~<body[^>]*>(.*?)</header>~s',$chrome,$top);
    preg_match('~<footer[^>]*>.*?</footer>~s',$chrome,$foot);
    ob_start();
    ?><!doctype html><html lang="es-CO"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
    <title><?=h($title)?> | C.I. Centro</title><meta name="description" content="<?=h($description)?>">
    <meta name="robots" content="<?=!empty($cfg['indexed'])&&$mode===''?'index,follow,max-image-preview:large':'noindex,nofollow'?>">
    <link rel="canonical" href="<?=h($url)?>"><meta property="og:title" content="<?=h($title)?>"><meta property="og:locale" content="es_CO">
    <meta property="og:description" content="<?=h($description)?>"><meta property="og:url" content="<?=h($url)?>">
    <meta property="og:type" content="<?=$row?'article':'website'?>"><meta property="og:image" content="<?=h($data['image'])?>">
    <meta name="twitter:card" content="summary_large_image"><link rel="icon" href="/assets/marca.webp">
    <link rel="stylesheet" href="/assets/base.css"><link rel="stylesheet" href="/assets/noticias.css?v=270101">
    <script type="application/ld+json"><?=json_encode($data,JSON_HEX_TAG|JSON_HEX_AMP|JSON_UNESCAPED_SLASHES|JSON_THROW_ON_ERROR)?></script>
    <script defer src="/assets/site.js"></script></head><body data-mode="live">
    <?=isset($top[1])?$top[1].'</header>':'<a href="/">C.I. Centro</a>'?>
    <main class="n-main" id="main"><nav aria-label="Ruta de navegación"><a href="/">Inicio</a> / <?=$row?'<a href="/noticias/">Noticias del sector</a>':'Noticias del sector'?></nav>
    <?php if ($row) {
        noticias_articulo($row);
        if (cms_active('/cotizar/',$catalog,$state)) echo '<a class="n-cta" data-track="cotizar-noticia" href="/cotizar/">Solicitar una cotización</a>';
        echo '<p><a href="/noticias/">Volver a Noticias</a></p>';
    } else { ?>
        <p class="n-eyebrow">C.I. Centro Combustibles</p><h1>Noticias del sector</h1>
        <p class="n-deck"><?=h($description)?></p><div data-track="portada-noticias">
        <?php foreach ($notes as $key=>$n): ?><article class="n-card">
        <time datetime="<?=date('c',(int)$n['published'])?>"><?=date('d/m/Y',(int)$n['published'])?></time>
        <h2><a href="/noticias/<?=h($key)?>/"><?=h($n['title'])?></a></h2><p><?=h($n['summary'])?></p></article><?php endforeach; ?></div>
    <?php } ?></main><?=$foot[0]??''?></body></html><?php
    $html=ob_get_clean();
    header('Content-Type: text/html; charset=utf-8');
    echo function_exists('analitica_inyectar')?analitica_inyectar($html,$path,$mode):$html;
    exit;
}
