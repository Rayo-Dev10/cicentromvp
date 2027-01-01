<?php
declare(strict_types=1);
require_once __DIR__.'/edicion.php';
const NEWS_BASE='/admin/noticias';
const NEWS_FIELDS=['title'=>'Título','summary'=>'Resumen','body'=>'Texto del artículo','sources'=>'Fuentes'];
const NEWS_CONFLICT='Otra persona guardó cambios en esta noticia. Abre la última versión y coteja los dos textos antes de continuar.';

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
          WHERE s.id=1 AND s.enabled=1 AND s.initialized=1 ORDER BY i.published DESC,i.slug');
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
        $label=NEWS_FIELDS[$key];
        if (!is_string($_POST[$key]??null)) throw new DomainException('Revisa el campo «'.$label.'».');
        $v=trim(str_replace(["\r\n","\r"],"\n",field($key)));
        if ($key!=='sources' && $v==='') throw new DomainException('Completa el campo «'.$label.'».');
        if (!mb_check_encoding($v,'UTF-8') || mb_strlen($v)>$limit || preg_match('/[\x00-\x08\x0B-\x1F\x7F]/',$v))
            throw new DomainException('Revisa el campo «'.$label.'». Admite hasta '.$limit.' caracteres de texto.');
        if (in_array($key,['title','summary'],true) && str_contains($v,"\n"))
            throw new DomainException('Escribe «'.$label.'» en una sola línea.');
        $values[$key]=$v;
    }
    $links=[];
    foreach (explode("\n",$values['sources']) as $line=>$url) {
        $url=trim($url);
        if ($url==='') continue;
        if (strlen($url)>1000 || !filter_var($url,FILTER_VALIDATE_URL) || parse_url($url,PHP_URL_SCHEME)!=='https'
            || parse_url($url,PHP_URL_USER)!==null || !str_contains((string)parse_url($url,PHP_URL_HOST),'.'))
            throw new DomainException('Revisa la línea '.($line+1).' de «Fuentes». Usa una dirección HTTPS completa por línea, sin credenciales.');
        $links[]=$url;
    }
    $values['sources']=implode("\n",array_unique($links));
    return $values;
}
// El alta inicial y la acción manual comparten el mismo control. Los DDL
// se ejecutan fuera de la transacción y nunca se restablecen notas existentes.
function noticias_preparar(): void {
    global $user,$db;
    if (($user['role']??'')!=='admin' || !noticias_disponibles()) abort_http(403);
    foreach (explode(';',file_get_contents(__DIR__.'/noticias.sql')) as $sql)
        if (trim($sql)!=='') $db->exec($sql);
    $db->beginTransaction();
    try {
        $head=noticias_estado(true);
        if (!$head) throw new DomainException('No fue posible preparar Noticias.');
        if (!$head['initialized']) {
            foreach (NEWS_SEEDS as $key=>$seed) noticias_escribir($key,1,$seed);
            q('UPDATE news_settings SET initialized=1, revision=revision+1 WHERE id=1');
            audit('noticias.prepare','seccion');
        }
        $db->commit();
    } catch (Throwable $e) {
        if ($db->inTransaction()) $db->rollBack();
        throw $e;
    }
}
// La selección es independiente de la visibilidad y siempre apunta a la versión
// aprobada. En instalaciones anteriores, la ausencia de la tabla significa auto.
function noticias_elegidas(): array {
    try {return q('SELECT slug FROM news_home ORDER BY slug')->fetchAll(PDO::FETCH_COLUMN);}
    catch (PDOException $e) {
        if ($e->getCode()!=='42S02') throw $e;
        return [];
    }
}
function noticias_instalar_inicio(): void {
    global $db;
    // MySQL realiza un commit implícito con DDL. Nunca migrar dentro del cambio.
    try {q('SELECT slug FROM news_home LIMIT 0');return;}
    catch (PDOException $e) {if ($e->getCode()!=='42S02') throw $e;}
    foreach (explode(';',file_get_contents(__DIR__.'/noticias.sql')) as $sql)
        if (str_starts_with(trim($sql),'CREATE TABLE IF NOT EXISTS news_home (')) {
            $db->exec($sql);return;
        }
    throw new DomainException('La configuración de Inicio aún no está disponible.');
}
function noticias_guardar_inicio(bool $auto): string {
    $slugs=$auto?[]:($_POST['destacadas']??[]);
    if (!is_array($slugs) || (!$auto && (!$slugs || field('completa')!=='1')))
        throw new DomainException('Marca al menos una noticia o elige la opción automática.');
    $allowed=q('SELECT slug FROM news_items WHERE enabled=1 AND live IS NOT NULL')->fetchAll(PDO::FETCH_COLUMN);
    $selected=[];
    foreach ($slugs as $slug) {
        if (!is_string($slug) || !in_array($slug,$allowed,true) || isset($selected[$slug]))
            throw new DomainException('La selección cambió. Revisa las noticias encendidas.');
        $selected[$slug]=true;
    }
    q('DELETE FROM news_home');
    foreach ($slugs as $slug) q('INSERT INTO news_home(slug) VALUES (?)',[$slug]);
    return $auto?'Inicio mostrará la noticia más reciente.':'Selección guardada. Las demás noticias siguen en Noticias del sector.';
}
function noticias_panel_inicio(array $head,array $rows): void {
    $eligible=array_values(array_filter($rows,fn($r)=>$r['enabled'] && $r['live']));
    if (!$eligible) return;
    $pins=noticias_elegidas();
    usort($eligible,fn($a,$b)=>($b['published']<=>$a['published'])?:strcmp($a['slug'],$b['slug']));
    ?><section class="panel n-picks" aria-labelledby="inicio-titulo" id="destacadas">
      <h2 id="inicio-titulo">Noticias en el inicio</h2>
      <?php if (!$head['enabled']): ?><p class="notice">La selección se verá cuando enciendas la sección.</p><?php endif; ?>
      <?php if ($pins): ?><p><strong>Selección manual.</strong> Las nuevas publicaciones aparecerán en Noticias. Agrégalas aquí si quieres destacarlas.</p>
      <?php else: ?><p><strong>Automático.</strong> El inicio muestra la noticia de publicación más reciente<?php if ($head['enabled']): ?>, «<?=h($eligible[0]['approved_title'])?>»<?php endif; ?>.</p><?php endif; ?>
      <?=noticias_form('home',$head)?>
      <fieldset><legend>Elige una o varias noticias para destacar</legend>
      <p>Las demás seguirán en Noticias del sector. Solo se muestran versiones aprobadas, de la más reciente a la más antigua.</p>
      <?php foreach ($eligible as $r): ?>
        <label><input type="checkbox" name="destacadas[]" value="<?=h($r['slug'])?>" <?=in_array($r['slug'],$pins,true)?'checked':''?>>
        <span><?=h($r['approved_title'])?><?php if ($r['published']): ?><small><?=date('d/m/Y',(int)$r['published'])?></small><?php endif; ?></span></label>
      <?php endforeach; ?></fieldset>
      <input type="hidden" name="completa" value="1">
      <button>Guardar destacadas</button></form>
      <?php if ($pins): ?><?=noticias_form('automatic',$head)?><button class="secondary">Volver a la más reciente</button></form><?php endif; ?>
      <?php if ($head['enabled']): ?><a href="/#noticias-inicio">Ver en el inicio</a><?php endif; ?>
    </section><?php
}
function noticias_inicio(string $html,array $news): string {
    if (!$news) return $html;
    $selected=array_intersect_key($news,array_flip(noticias_elegidas()));
    $manual=(bool)$selected;
    if (!$manual) $selected=array_slice($news,0,1,true);
    ob_start();
    ?><section class="wrap n-front" id="noticias-inicio" aria-labelledby="titular-inicio" data-track="noticias-inicio">
      <div class="n-front-label"><h2 id="titular-inicio"><?=$manual?(count($selected)===1?'Noticia destacada':'Noticias destacadas'):'Última noticia'?></h2>
        <a href="/noticias/">Ver todas las noticias <span aria-hidden="true">→</span></a></div>
      <div class="n-front-list"><?php foreach ($selected as $slug=>$n): ?>
        <article><time datetime="<?=date('c',(int)$n['published'])?>"><?=date('d/m/Y',(int)$n['published'])?></time>
          <h3><a href="/noticias/<?=h((string)$slug)?>/"><?=h($n['title'])?>&nbsp;<svg aria-hidden="true" viewBox="0 0 20 20" width="18" height="18" fill="none" stroke="#b41530" stroke-width="1.8"><path d="M3 10h14m-7-7 7 7-7 7"/></svg></a></h3>
          <p><?=h($n['summary'])?></p></article>
      <?php endforeach; ?></div>
    </section><?php
    $block=ob_get_clean();
    $start=strpos($html,'<main');
    $hero=$start!==false?strpos($html,'</section>',$start):false;
    $pos=$hero!==false?$hero+strlen('</section>'):strpos($html,'</main>');
    if ($pos===false) return $html;
    $html=substr_replace($html,$block,$pos,0);
    return str_replace('</head>','<link rel="stylesheet" href="/assets/noticias.css?v=270101c"></head>',$html);
}

function noticias_cambiar(): void {
    global $db,$user;
    $action=field('action');
    $role=$user['role'];
    $edit=in_array($role,['admin','editor'],true);
    $publish=in_array($role,['admin','publicador'],true);
    if ($action==='prepare') {
        noticias_preparar();
        $_SESSION['flash']='La sección está preparada. Revisa los borradores antes de publicarlos.';
        redirect_to(NEWS_BASE);
    }
    if (in_array($action,['save','restore'],true) ? !$edit : !$publish) abort_http(403);
    $home=in_array($action,['home','automatic'],true);
    if ($home) noticias_instalar_inicio();
    $db->beginTransaction();
    $head=noticias_estado(true);
    $slug=in_array($action,['open','close'],true)?'':trim(field('slug'));
    $version=null;
    $target=NEWS_BASE;
    $stale='La edición cambió en otra sesión. Actualiza la página y comprueba la última versión.';
    if (!$head) throw new DomainException('Primero prepara la sección.');
    // Guardar o recuperar un borrador no altera lo publicado. Los cambios de
    // otra noticia no deben invalidar una edición de texto en curso.
    if (!$head['initialized'] || (!in_array($action,['save','restore'],true) && field('head')!==(string)$head['revision']))
        throw new DomainException($stale);
    if ($home) {
        $msg=noticias_guardar_inicio($action==='automatic');
        $slug='inicio';
        q('UPDATE news_settings SET revision=revision+1 WHERE id=1');
    } elseif ($action==='open' || $action==='close') {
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
        if ($action==='save' && $item && field('revision')==='0')
            throw new DomainException('Esta dirección ya está en uso. Escribe otra para crear la noticia.');
        if (field('revision')!==(string)($item['revision']??0)) throw new DomainException(NEWS_CONFLICT,409);
        if ($action==='save') {
            $version=1+(int)($item['draft']??0);
            noticias_escribir($slug,$version,noticias_entrada());
            $msg='Borrador guardado. La versión que ve el público sigue igual.';
            $target.='?preview='.$slug.'&v='.$version;
        } elseif ($item && $action==='publish') {
            if (field('version')!==(string)$item['draft'] || $item['live']===$item['draft']) throw new DomainException($stale);
            if (field('checked')!=='yes') throw new DomainException('Confirma que revisaste el texto y las fuentes.');
            $version=(int)$item['draft'];
            $draft=noticias_revision($slug,$version);
            if (trim($draft['sources'])==='') {
                if ($item['widget']==='precios-2027')
                    throw new DomainException('Cita las fuentes del ajuste de precios antes de aprobar esta noticia.');
                if (field('original')!=='yes')
                    throw new DomainException('Cita las fuentes o confirma que es una explicación de elaboración propia.');
            }
            $now=$head['enabled']?time():null;
            q('UPDATE news_items SET enabled=1,published=COALESCE(published,?),updated=?,live=draft,revision=revision+1 WHERE slug=?',[$now,$now,$slug]);
            $msg=$head['enabled']?'La noticia está publicada.':'Noticia aprobada y encendida. Para publicarla, pulsa «Encender sección».';
        } elseif ($item && $action==='resume') {
            if ($item['enabled'] || !$item['live'] || field('version')!==(string)$item['live']) throw new DomainException($stale);
            $version=(int)$item['live'];
            $now=$head['enabled']?time():null;
            q('UPDATE news_items SET enabled=1,published=COALESCE(published,?),updated=COALESCE(updated,?),revision=revision+1 WHERE slug=?',[$now,$now,$slug]);
            $msg='Se encendió la versión aprobada '.$version.'.'.($head['enabled']?'':' La sección sigue apagada.');
        } elseif ($item && $action==='off') {
            if (!$item['enabled']) throw new DomainException($stale);
            $version=$item['live'];
            q('UPDATE news_items SET enabled=0, revision=revision+1 WHERE slug=?',[$slug]);
            if (in_array($slug,noticias_elegidas(),true)) q('DELETE FROM news_home WHERE slug=?',[$slug]);
            $msg='Noticia apagada. Las demás conservan su estado.';
        } elseif ($item && $action==='restore' && $edit) {
            if (!preg_match('/\A[1-9][0-9]*\z/',field('version')) || (int)field('version')>=(int)$item['draft'])
                throw new DomainException('Selecciona una versión anterior del historial.');
            $old=noticias_revision($slug,(int)field('version'));
            $version=1+(int)$item['draft'];
            noticias_escribir($slug,$version,$old);
            $msg='Recuperamos la versión como borrador.';
            $target.='?preview='.$slug.'&v='.$version;
        } else throw new DomainException('Operación no disponible.');
        // Evita que una aprobación de portada en otra pestaña incluya una selección que no se revisó.
        q('UPDATE news_settings SET revision=revision+1 WHERE id=1');
    }
    $subject=$slug!==''?$slug:'seccion';
    if ($version!==null) $subject.=' · v'.$version;
    if ($action==='restore') $subject.=' desde v'.field('version');
    audit('noticias.'.$action,$subject);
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
function noticias_editor(array $head,?array $item,array $text,?DomainException $error=null): void {
    $conflict=$error?->getCode()===409;
    $slug=$item['slug']??'';
    ?>
    <section class="panel n-editor"><h2><?=$item?'Editar borrador':'Nueva noticia'?></h2>
    <?php if ($error): ?><p role="alert"><?=h($error->getMessage())?> Los cambios siguen en esta página. Aún no se guardaron.</p><?php endif; ?>
    <?php if ($conflict): ?>
      <p>Esta copia es de consulta. Copia lo que quieras conservar y
        <a href="<?=NEWS_BASE?>?edit=<?=h($slug)?>" target="_blank" rel="noopener">abre la última versión en otra pestaña</a>.</p>
      <div class="n-form">
    <?php else: ?>
      <?php if ($item): ?><p>Dirección permanente <code>/noticias/<?=h($slug)?>/</code></p><?php endif; ?>
      <p>Guardar crea una versión privada. <?php if ($item && $item['enabled'] && $head['enabled']): ?>La versión <?=$item['live']?> seguirá visible hasta que se apruebe un cambio.<?php else: ?>La noticia seguirá oculta hasta que estén encendidas la versión aprobada y la sección.<?php endif; ?></p>
      <?=noticias_form('save',$head,$item)?>
      <?php if (!$item): ?><label>Dirección después de /noticias/
      <small>Usa minúsculas sin tildes, números y guiones. La dirección queda fija al guardar.</small>
      <input required name="slug" maxlength="100" pattern="[a-z0-9]+(-[a-z0-9]+)*" placeholder="costos-de-transporte" value="<?=h($text['slug']??'')?>" autocapitalize="none" spellcheck="false"></label><?php endif; ?>
    <?php endif; ?>
    <?php $readonly=$conflict?'readonly':''; ?>
    <label>Título<input <?=$readonly?> required maxlength="140" name="title" value="<?=h($text['title']??'')?>"></label>
    <label>Resumen <small>Un solo párrafo de hasta 320 caracteres, sin saltos de línea.</small>
      <textarea <?=$readonly?> name="summary" required rows="3" maxlength="320"><?=h($text['summary']??'')?></textarea></label>
    <label>Texto del artículo <small>Separa los párrafos con una línea en blanco. Para cada subtítulo escribe ## y un espacio antes del texto.</small>
      <textarea <?=$readonly?> required name="body" rows="14" maxlength="14000"><?=h($text['body']??'')?></textarea></label>
    <label>Fuentes <small>Pega un enlace HTTPS por línea. Para noticias con cifras o anuncios, cita la publicación original.</small>
      <textarea <?=$readonly?> name="sources" rows="4" maxlength="6000" spellcheck="false"><?=h($text['sources']??'')?></textarea></label>
    <?php if (($item['widget']??'')==='precios-2027'): ?>
      <p class="muted">La comparación histórica solo aparece al citar las dos circulares de la CREG de diciembre de 2026 y enero de 2027. Revisa las referencias en la vista previa.</p>
    <?php endif; ?>
    <?php if ($conflict): ?></div><?php else: ?><button>Guardar borrador</button></form><?php endif; ?>
    </section><?php
}
function noticias_comparar(array $draft,array $approved): void {
    $changes=array_filter(NEWS_FIELDS,fn($key)=>$draft[$key]!==$approved[$key],ARRAY_FILTER_USE_KEY);
    if (!$changes) {
        echo '<p>El texto y las fuentes coinciden con la última versión aprobada.</p>';
        return;
    }
    ?><details class="panel n-diff"><summary>Comparar con la versión aprobada <?=$approved['version']?> · <?=h(implode(', ',array_values($changes)))?></summary>
    <?php foreach ($changes as $key=>$label): ?><h3><?=h($label)?></h3><div class="n-pair">
      <?php foreach (['Aprobada'=>$approved,'En revisión'=>$draft] as $name=>$row): ?>
        <div><strong><?=$name?> · Versión <?=$row['version']?></strong><p><?=h($row[$key]!==''?$row[$key]:'Sin fuentes externas')?></p></div>
      <?php endforeach; ?>
    </div><?php endforeach; ?></details><?php
}
function noticias_admin(): void {
    global $user,$db;
    if (!cms_staff()) abort_http(403);
    if (!noticias_disponibles()) abort_http(404);
    $edit=in_array($user['role'],['admin','editor'],true);
    $publish=in_array($user['role'],['admin','publicador'],true);
    if ($_SERVER['REQUEST_METHOD']==='POST') {
        try { noticias_cambiar(); }
        catch (DomainException $error) {
            if ($db->inTransaction()) $db->rollBack();
            if (!$edit || field('action')!=='save') throw $error;
            $head=noticias_estado();
            if (empty($head['initialized'])) throw $error;
            $item=field('revision')==='0'?null:q('SELECT * FROM news_items WHERE slug=?',[trim(field('slug'))])->fetch();
            if ($item===false) throw $error;
            if ($item && field('revision')!==(string)$item['revision']) $error=new DomainException(NEWS_CONFLICT,409);
            http_response_code($error->getCode()===409?409:422);
            $text=[];
            foreach (['slug',...array_keys(NEWS_FIELDS)] as $key) $text[$key]=field($key);
            echo '<a href="'.NEWS_BASE.'">← Volver a Noticias</a>';
            noticias_editor($head,$item,$text,$error);
            return;
        }
    }
    $head=noticias_estado();
    if (empty($head['initialized'])) {
        echo '<section class="panel"><h2>Noticias del sector</h2><p>La sección está apagada. Al prepararla se crean dos borradores privados.</p>';
        echo $user['role']==='admin'?noticias_form('prepare',[]).'<button>Preparar noticias</button></form>':'Una persona con perfil administrador debe preparar la sección.';
        echo '</section>';return;
    }
    $slug=$_GET['preview']??$_GET['edit']??'';
    if (!is_string($slug) || isset($_GET['edit'],$_GET['preview']) || (isset($_GET['v']) && !isset($_GET['preview']))) abort_http(400);
    $item=$slug!==''?q('SELECT * FROM news_items WHERE slug=?',[$slug])->fetch():null;
    if ($slug!=='' && !$item) abort_http(404);
    $base=NEWS_BASE;
    if (isset($_GET['edit'])||isset($_GET['preview'])) {
        if (isset($_GET['edit']) && !$edit) abort_http(403);
        $version=(int)($item['draft']??0);
        if (isset($_GET['preview'])) {
            if (!$item || (isset($_GET['v']) && (!is_string($_GET['v']) || !preg_match('/\A[1-9][0-9]*\z/',$_GET['v'])))) abort_http(404);
            $version=(int)($_GET['v']??$version);
        }
        $t=$item?noticias_revision($slug,$version):[];
        echo '<a href="'.$base.'">← Volver a Noticias</a>';
        if (isset($_GET['edit'])) {
            noticias_editor($head,$item,$t);
            return;
        }
        $latest=$version===(int)$item['draft'];
        $approved=$version===(int)$item['live'];
        $visible=$approved && $item['enabled'] && $head['enabled'];
        $preview=$base.'?preview='.h($slug);
        ?><p class="notice">Vista previa privada · Versión <?=$version?> · <?=$visible?'Visible en el sitio':($approved?'Aprobada y oculta':($latest?'Borrador pendiente':'Versión anterior'))?></p>
        <div class="n-actions">
          <?php if ($edit): ?><a class="button" href="<?=$base?>?edit=<?=h($slug)?>">Editar <?=$latest?'borrador':'el último borrador'?></a><?php endif; ?>
          <?php if (!$latest): ?><a href="<?=$preview?>">Ver último borrador</a><?php endif; ?>
          <?php if ($publish && $latest && !$approved): ?><a href="#aprobar">Ir a la aprobación</a><?php endif; ?>
          <a href="#historial">Historial</a>
        </div>
        <?php if ($latest && $item['live'] && !$approved) noticias_comparar($t,noticias_revision($slug,(int)$item['live']));
        noticias_articulo($t,true);
        if ($publish && $latest && !$approved) {
            $missing=trim($t['sources'])==='';
            if ($missing && $t['widget']==='precios-2027') {
                echo '<p class="notice" id="aprobar" tabindex="-1">Faltan las fuentes del ajuste de precios. Añádelas antes de aprobar esta versión.</p>';
            } else { ?>
              <section class="panel" id="aprobar" tabindex="-1"><h2>Revisar la versión <?=$version?></h2>
              <p><?=$head['enabled']?'Al aprobar, esta versión se verá de inmediato en el sitio.':'La sección está apagada. Esta versión se verá cuando enciendas la sección.'?></p>
              <?=noticias_form('publish',$head,$item)?><input type="hidden" name="version" value="<?=$version?>">
              <?php if ($missing): ?><label><input type="checkbox" required name="original" value="yes"> Es una explicación de elaboración propia que no requiere fuentes externas.</label><?php endif; ?>
              <label><input type="checkbox" required name="checked" value="yes"> Revisé el texto, los datos y las fuentes de la versión <?=$version?>.</label>
              <button><?=$item['enabled']?'Publicar esta versión':'Encender noticia'?></button></form></section>
            <?php }
        }
        if ($edit && !$latest) {
            echo noticias_form('restore',$head,$item).'<input type="hidden" name="version" value="'.$version.'"><button>Recuperar como borrador</button></form>';
        }
        ?><section id="historial" class="panel"><h2>Historial de versiones</h2>
        <p>Recuperar una versión crea un nuevo borrador y conserva la publicación actual.</p>
        <ul><?php foreach (q('SELECT version,saved_at FROM news_revisions WHERE slug=? ORDER BY version DESC',[$slug]) as $row): ?>
            <li><a href="<?=$preview?>&amp;v=<?=$row['version']?>">Versión <?=$row['version']?></a> · <?=h($row['saved_at'])?>
            <?=$row['version']===$item['draft']?' · Última guardada':''?><?=$row['version']===$item['live']?' · Aprobada':''?></li>
        <?php endforeach; ?></ul></section><?php return;
    }
    $rows=q('SELECT i.*,r.title,r.summary,a.title AS approved_title FROM news_items i
        JOIN news_revisions r ON i.slug=r.slug AND r.version=i.draft
        LEFT JOIN news_revisions a ON i.slug=a.slug AND a.version=i.live
        ORDER BY i.enabled DESC,r.saved_at DESC,i.slug')->fetchAll();
    $count=count(array_filter($rows,fn($i)=>$i['enabled']));
    ?><section class="panel n-head"><div><h2>Sección de noticias · <?=$head['enabled']?'Encendida':'Apagada'?></h2>
    <p><?=$count?> de <?=count($rows)?> noticias encendidas.</p>
    <?php if (!$count && $publish): ?>
      <p><strong><?=$head['enabled']?'La portada está oculta porque no hay noticias encendidas.':'Primero enciende una noticia.'?></strong>
      En el borrador que quieras publicar, pulsa <strong>Revisar para aprobar</strong>. Revisa el texto y las fuentes, marca la casilla y pulsa <strong>Encender noticia</strong>.
      <?=$head['enabled']?'Se publicará de inmediato.':'Al volver aquí podrás pulsar «Encender sección».'?></p>
      <?php if (array_filter($rows,fn($i)=>$i['live'])): ?><p>También puedes encender una versión aprobada sin publicar el borrador pendiente.</p><?php endif; ?>
    <?php elseif (!$head['enabled'] && $count && $publish): ?>
      <p><strong>Listas para publicar</strong></p>
      <ul><?php foreach ($rows as $r) if ($r['enabled']): ?><li><?=h($r['approved_title'])?></li><?php endif; ?></ul>
      <p>Al pulsar «Encender sección» solo se publicarán las versiones aprobadas de esta lista.</p>
    <?php endif; ?>
    <p class="muted">Publicación automática desactivada. Apagar la sección conserva la selección de noticias.</p></div>
    <?php if ($publish && ($count || $head['enabled'])): ?><?=noticias_form($head['enabled']?'close':'open',$head)?><button><?=$head['enabled']?'Apagar sección':'Encender sección'?></button></form>
    <?php elseif ($publish && $rows): ?><a href="#elegir-noticia" class="button">Elegir noticia</a><?php endif; ?>
    </section><?php if ($publish) noticias_panel_inicio($head,$rows); ?><div class="n-actions"><?php if ($edit): ?><a class="button" href="<?=$base?>?edit=">Nueva noticia</a><?php endif; ?>
    <?php if ($head['enabled']&&$count): ?><a href="/noticias/">Ver portada pública</a><?php endif; ?></div>
    <?php if (!$count && $publish && $rows): ?><h2 id="elegir-noticia" tabindex="-1">Elige la noticia que quieres mostrar</h2><?php endif; ?>
    <?php foreach ($rows as $r): $slug=h($r['slug']); $pending=$r['draft']!=$r['live']; ?>
      <section class="panel n-head"><div><strong class="n-status <?=$r['enabled']&&$head['enabled']?'n-visible':''?>"><?=$r['enabled']?($head['enabled']?'Visible':'Encendida · Sección apagada'):'Apagada'?></strong>
      <h2><?=h($r['title'])?></h2><p><?=h($r['summary'])?></p>
      <p class="muted"><?=$pending?'Borrador '.$r['draft']:'Versión aprobada '.$r['live']?> · <code>/noticias/<?=$slug?>/</code></p>
      <?php if ($pending && $r['live']): ?><p>Última versión aprobada · <?=$r['live']?> · <?=h($r['approved_title'])?></p><?php endif; ?>
      <div class="n-actions"><a href="<?=$base?>?preview=<?=$slug?>"><?=$pending&&$publish?'Revisar para aprobar':'Vista previa'?></a>
      <?php if ($edit): ?><a href="<?=$base?>?edit=<?=$slug?>">Editar</a><?php endif; ?>
      <?php if ($pending && $r['live']): ?><a href="<?=$base?>?preview=<?=$slug?>&amp;v=<?=$r['live']?>">Ver versión aprobada</a><?php endif; ?>
      <?php if ($head['enabled']&&$r['enabled']): ?><a href="/noticias/<?=$slug?>/">Ver publicación</a><?php endif; ?></div></div>
      <?php if ($publish && $r['enabled']): ?><?=noticias_form('off',$head,$r)?><button class="secondary">Apagar noticia</button></form>
      <?php elseif ($publish && $r['live']): ?><?=noticias_form('resume',$head,$r)?><input type="hidden" name="version" value="<?=$r['live']?>"><button>Encender versión aprobada <?=$r['live']?></button>
      <?php if ($pending): ?><small>El borrador <?=$r['draft']?> seguirá privado.</small><?php endif; ?></form><?php endif; ?></section>
    <?php endforeach;
}
const NEWS_FEED_LINK='<link rel="alternate" type="application/rss+xml" title="Noticias del sector | C.I. Centro Combustibles" href="/noticias/rss.xml">';
function noticias_menu(string $html): string {
    $link='<a href="/noticias/">Noticias del sector</a>';
    $html=str_replace('<h3>Empresa</h3>','<h3>Empresa</h3>'.$link,$html);
    $html=preg_replace('~(<div [^>]*id="drop12"[^>]*>)~','$1'.$link,$html,1,$count);
    if (!$count) $html=str_replace('<div class="onlymob">','<div class="navgroup"><a href="/noticias/">Noticias</a></div><div class="onlymob">',$html);
    return str_replace('</head>',NEWS_FEED_LINK.'</head>',$html);
}
function noticias_calculo(): void {
    ?><section class="n-calc" data-track="calculadora-precios"><h2>Compare las referencias de la CREG</h2>
    <p>Esta estimación compara diciembre de 2026 y enero de 2027 con el mismo volumen de consumo. Los valores son referencias del sector. Para conocer las condiciones de su operación, solicite una cotización.</p>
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
    </tbody></table></details></section><script defer src="/assets/noticias.js?v=270101b"></script><?php
}
function noticias_articulo(array $row,bool $preview=false): void {
    ?><article class="n-story" data-track="nota">
    <header><p class="n-eyebrow">C.I. Centro Combustibles<?php if (!empty($row['published'])): ?> · <time datetime="<?=date('c',(int)$row['published'])?>"><?=date('d/m/Y',(int)$row['published'])?></time><?php endif; ?></p>
    <h1><?=h($row['title'])?></h1><p class="n-deck"><?=h($row['summary'])?></p></header>
    <?php foreach (preg_split('/\n\s*\n/',trim($row['body'])) as $part) {
        if (str_starts_with($part,'## ')) echo '<h2>'.h(substr($part,3)).'</h2>';
        else echo '<p>'.nl2br(h($part),false).'</p>';
    }
    $sources=array_filter(explode("\n",$row['sources']));
    // El comparador histórico depende de las dos circulares de esta versión,
    // nunca de las fuentes de un borrador posterior.
    if ($row['widget']==='precios-2027' && !array_diff([NEWS_JAN,NEWS_DEC],$sources)) noticias_calculo();
    if ($sources) {
        echo '<aside class="n-sources" data-track="fuentes"><h2>Fuentes</h2><ul>';
        foreach ($sources as $link) {
            $label=NEWS_REFERENCES[$link]??parse_url($link,PHP_URL_HOST);
            echo '<li><a rel="noopener noreferrer" href="'.h($link).'">'.h($label).'</a>';
            if ($preview) echo '<small>'.h($link).'</small>';
            echo '</li>';
        }
        echo '</ul></aside>';
    }
    echo '</article>';
}
// noticias_activas() ya filtra las versiones públicas y ordena por fecha de
// publicación descendente. La selección de Inicio nunca limita el canal.
function noticias_rss(array $notes,string $origin): never {
    $archive=rtrim($origin,'/').'/noticias/';
    $xml=static fn(string $s):string=>htmlspecialchars($s,
        ENT_XML1|ENT_QUOTES|ENT_SUBSTITUTE|ENT_DISALLOWED,'UTF-8');
    $items=[];
    foreach ($notes as $slug=>$note) {
        $slug=(string)$slug;
        $when=(int)$note['published'];
        if ($when<=0 || !preg_match('/\A[a-z0-9]+(?:-[a-z0-9]+)*\z/',$slug)) continue;
        $url=$xml($archive.$slug.'/');
        // Los lectores RSS interpretan description como HTML después de
        // decodificar el XML. El resumen editorial solo admite texto plano.
        $summary=htmlspecialchars($note['summary'],ENT_NOQUOTES|ENT_SUBSTITUTE,'UTF-8');
        $items[]='<item><title>'.$xml($note['title']).'</title><link>'.$url.'</link>'.
            '<guid isPermaLink="true">'.$url.'</guid><pubDate>'.gmdate(DATE_RSS,$when).'</pubDate>'.
            '<description>'.$xml($summary).'</description></item>';
        if (count($items)===30) break;
    }
    if (!$items) abort_http(404);
    header('Content-Type: application/rss+xml; charset=utf-8');
    header('X-Content-Type-Options: nosniff');
    echo '<?xml version="1.0" encoding="UTF-8"?>',
        '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom"><channel>',
        '<title>Noticias del sector | C.I. Centro Combustibles</title>',
        '<link>',$xml($archive),'</link>',
        '<atom:link href="',$xml($archive.'rss.xml'),'" rel="self" type="application/rss+xml"/>',
        '<description>Actualidad de combustibles y energía para empresas en Colombia.</description>',
        '<language>es-CO</language>',implode("\n",$items),'</channel></rss>';
    exit;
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
    $description=$row['summary']??'Actualidad del sector energético en Colombia y guías para planear el abastecimiento de su operación.';
    $url=$origin.$path;
    $publisher=['@type'=>'Organization','@id'=>$origin.'/#empresa','name'=>'C.I. Centro Combustibles','url'=>$origin.'/','logo'=>$origin.'/assets/marca.webp'];
    $coverSize=$catalog['pages']['/']['newsCoverSize']??null;
    $coverAlt='Carrotanques en el patio de C.I. Centro';
    $data=['@context'=>'https://schema.org','@type'=>$row?'NewsArticle':'CollectionPage','url'=>$url,
        'name'=>$title,'description'=>$description,'inLanguage'=>'es-CO','publisher'=>$publisher,'image'=>$origin.($catalog['pages']['/']['newsCover']??'/assets/portada.webp')];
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
    <?=NEWS_FEED_LINK?>
    <title><?=h($title)?> | C.I. Centro</title><meta name="description" content="<?=h($description)?>">
    <meta name="robots" content="<?=!empty($cfg['indexed'])&&$mode===''?'index,follow,max-image-preview:large':'noindex,nofollow'?>">
    <link rel="canonical" href="<?=h($url)?>"><meta property="og:title" content="<?=h($title)?>"><meta property="og:locale" content="es_CO">
    <meta property="og:description" content="<?=h($description)?>"><meta property="og:url" content="<?=h($url)?>">
    <meta property="og:type" content="<?=$row?'article':'website'?>"><meta property="og:image" content="<?=h($data['image'])?>">
    <meta property="og:site_name" content="<?=h($publisher['name'])?>">
    <meta property="og:image:type" content="image/webp"><meta property="og:image:alt" content="<?=h($coverAlt)?>">
    <?php if ($coverSize): ?><meta property="og:image:width" content="<?=(int)$coverSize[0]?>"><meta property="og:image:height" content="<?=(int)$coverSize[1]?>"><?php endif; ?>
    <?php if ($row): ?><meta property="article:published_time" content="<?=h($data['datePublished'])?>">
    <meta property="article:modified_time" content="<?=h($data['dateModified'])?>"><meta property="article:section" content="Noticias del sector"><?php endif; ?>
    <meta name="twitter:title" content="<?=h($title)?>"><meta name="twitter:description" content="<?=h($description)?>">
    <meta name="twitter:image" content="<?=h($data['image'])?>"><meta name="twitter:image:alt" content="<?=h($coverAlt)?>">
    <meta name="twitter:card" content="summary_large_image"><link rel="icon" href="/assets/marca.webp">
    <link rel="stylesheet" href="/assets/base.css"><link rel="stylesheet" href="/assets/noticias.css?v=270101c">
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
        <p class="n-deck"><?=h($description)?></p><p><a href="/noticias/rss.xml" type="application/rss+xml">Suscribirse por RSS</a></p><div data-track="portada-noticias">
        <?php foreach ($notes as $key=>$n): ?><article class="n-card">
        <time datetime="<?=date('c',(int)$n['published'])?>"><?=date('d/m/Y',(int)$n['published'])?></time>
        <h2><a href="/noticias/<?=h($key)?>/"><?=h($n['title'])?></a></h2><p><?=h($n['summary'])?></p></article><?php endforeach; ?></div>
    <?php } ?></main><?=$foot[0]??''?></body></html><?php
    $html=ob_get_clean();
    header('Content-Type: text/html; charset=utf-8');
    echo function_exists('analitica_inyectar')?analitica_inyectar($html,$path,$mode):$html;
    exit;
}
