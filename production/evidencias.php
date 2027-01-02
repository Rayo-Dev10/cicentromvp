<?php
declare(strict_types=1);

require_once __DIR__.'/ev_drive.php';
require_once __DIR__.'/ev_catalogo.php';

function ev_param(string $k):string {
    $v=$_GET[$k]??'';
    return is_string($v)?mb_substr(trim($v),0,120):'';
}
function ev_select(string $key,string $label,array $options,string $value='',bool $all=false):void {
    echo '<label>'.h($label).'<select name="'.h($key).'">';
    if($all)echo '<option value="">Todos</option>';
    foreach($options as $k=>$title)echo '<option value="'.h($k).'"'.($value===$k?' selected':'').'>'.h($title).'</option>';
    echo '</select></label>';
}
function ev_form(string $action):string {
    return '<form method="post" action="'.EV_PANEL.'">'.csrf().'<input type="hidden" name="op" value="'.h($action).'">';
}
function ev_url(array $values):string {
    return EV_PANEL.'?'.h(http_build_query($values,'','&',PHP_QUERY_RFC3986));
}
function ev_file(array $row):string {
    return '<a class="ev-open" target="_blank" rel="noopener noreferrer" href="https://drive.google.com/open?id='.h(ev_id($row['drive_id'])).'">Abrir en Drive ↗</a>';
}
// Solo se previsualiza una copia que ya se sirve como parte del sitio institucional.
// El nombre de un archivo importado desde Drive nunca basta para vincularla.
function ev_cover(array $r):string {
    $file=$r['source_name'];
    if(!$r['site_sha256'] || !preg_match('/^[a-z0-9-]+\.webp$/D',$file))return '';
    $asset=dirname(__DIR__).'/web/assets/'.$file;
    if(!is_file($asset) || is_link($asset) || !hash_equals($r['site_sha256'],(string)hash_file('sha256',$asset)))return '';
    return '<img src="/assets/'.h($file).'" class="ev-cover" alt="'.h($r['description']).'" loading="lazy" decoding="async">';
}
function ev_status(array $row):string {
    $k=$row['status'];
    $due=$k==='aprobado' && (!$row['review_on'] || $row['review_on']<=date('Y-m-d'));
    return '<span class="ev-state ev-'.($due?'pendiente':h($k)).'">'.h($due?'Revisión vencida':EV_STATES[$k]).'</span>';
}
function ev_fold(string $value):string {
    return strtr(mb_strtolower($value,'UTF-8'),['á'=>'a','é'=>'e','í'=>'i','ó'=>'o','ú'=>'u','ü'=>'u']);
}
function ev_search(string $needle,array &$args):string {
    if(preg_match('/^ev-([0-9]{1,18})$/iD',$needle,$match)){
        $args[]=(int)$match[1];return 'id=?';
    }
    $terms=preg_split('/\s+/u',$needle,8,PREG_SPLIT_NO_EMPTY);
    if(!$terms)throw new DomainException('Revisa la búsqueda.');
    $groups=[];
    foreach(array_unique($terms) as $term){
        $marks=["CONCAT_WS(' ',source_name,title,description,tags,credit,claim,folder_name) COLLATE utf8mb4_unicode_ci LIKE ? ESCAPE '!'"];
        $args[]='%'.strtr($term,['!'=>'!!','%'=>'!%','_'=>'!_']).'%';
        $folded=ev_fold($term);
        foreach(['kind'=>EV_TYPES,'origin_kind'=>EV_ORIGINS,'sector'=>EV_SECTORS,'business'=>EV_LINES,'area'=>EV_AREAS] as $column=>$labels){
            foreach($labels as $code=>$label){
                if(str_contains(ev_fold($label),$folded)){
                    $marks[]=$column.'=?';$args[]=$code;
                }
            }
        }
        $groups[]='('.implode(' OR ',$marks).')';
    }
    return implode(' AND ',$groups);
}
function ev_home():void {
    $filters=['kind'=>EV_TYPES,'origin_kind'=>EV_ORIGINS,'business'=>EV_LINES,'sector'=>EV_SECTORS,'status'=>EV_STATES,'area'=>EV_AREAS,'rights'=>EV_RIGHTS];
    $labels=['kind'=>'Formato','origin_kind'=>'Procedencia','business'=>'Línea de negocio','sector'=>'Sector','status'=>'Estado','area'=>'Área responsable','rights'=>'Derechos'];
    $filters['status']['vencida']='Revisión vencida';
    $conditions=[];$args=[];$active=[];
    foreach($filters as $k=>$list){
        $v=ev_param($k);
        if(!isset($list[$v]))continue;
        $active[$k]=$v;
        if($k==='status' && $v==='vencida'){$conditions[]="status='aprobado' AND (review_on IS NULL OR review_on<=CURDATE())";continue;}
        $conditions[]=$k.'=?';$args[]=$v;
        if($k==='status' && $v==='aprobado') $conditions[]="review_on>CURDATE()";
    }
    $needle=ev_param('q');
    if($needle!==''){
        $active['q']=$needle;
        $conditions[]=ev_search($needle,$args);
    }
    $where=$conditions?' WHERE '.implode(' AND ',$conditions):'';
    $stats=q("SELECT COUNT(*) total, SUM(status='pendiente' OR (status='aprobado' AND (review_on IS NULL OR review_on<=CURDATE()))) pending,
       SUM(status='aprobado' AND review_on>CURDATE()) approved,SUM(status='interno') internal_count FROM ev_assets")->fetch();
    $n=(int)q('SELECT COUNT(*) FROM ev_assets'.$where,$args)->fetchColumn();
    $pages=max(1,(int)ceil($n/15));
    $page=min($pages,max(1,(int)ev_param('pagina')));
    $rows=q("SELECT * FROM ev_assets".$where." ORDER BY changed_at DESC,id DESC LIMIT 15 OFFSET ".(($page-1)*15),$args)->fetchAll();
    ?><div class="ev-stats"><?php foreach(['total'=>'Fichas','pending'=>'Por revisar o vencidas','approved'=>'Aprobadas vigentes','internal_count'=>'Solo internas'] as $k=>$v):?>
        <div><strong><?=(int)$stats[$k]?></strong><span><?=h($v)?></span></div>
    <?php endforeach;?></div>
    <section class="panel"><form class="ev-search" method="get" action="<?=EV_PANEL?>">
    <label>Buscar en el catálogo<input name="q" maxlength="120" type="search" value="<?=h($needle)?>" placeholder="Sector, título, autor o EV-…"></label>
    <?php foreach($filters as $k=>$list)ev_select($k,$labels[$k],$list,$active[$k]??'',true);?>
    <div class="row"><button>Filtrar</button><a href="<?=EV_PANEL?>">Limpiar filtros</a></div></form></section>
    <div class="ev-heading"><h2><?=$n?> <?=$n===1?'resultado':'resultados'?></h2><span>Página <?=$page?> de <?=$pages?></span></div>
    <div class="ev-cards"><?php foreach($rows as $r):?>
    <article><?=ev_cover($r)?><div class="ev-heading"><small>EV-<?=sprintf('%05d',$r['id'])?> · <?=h(EV_TYPES[$r['kind']])?></small><?=ev_status($r)?></div>
    <h3><a href="<?=ev_url(['id'=>$r['id']])?>"><?=h($r['title']?:$r['source_name'])?></a></h3>
    <p><?=h(EV_ORIGINS[$r['origin_kind']])?> · <?=h(EV_SECTORS[$r['sector']])?></p>
    <p><?=h(EV_LINES[$r['business']])?><?=$r['credit']?' · '.h($r['credit']):''?></p>
    <?php if($r['description']!==$r['title']):?><p><?=h(mb_strimwidth((string)($r['description']?:$r['folder_name']),0,125,'…'))?></p><?php endif;?>
    <div class="ev-heading"><a href="<?=ev_url(['id'=>$r['id']])?>">Revisar ficha</a><?=ev_file($r)?></div></article>
    <?php endforeach;?></div>
    <?php if(!$n):?><p class="panel">No hay fichas que coincidan. Prueba otros filtros o <a href="<?=EV_PANEL?>?vista=drive">revisa una carpeta de Drive</a>.</p><?php endif;?>
    <nav class="row" aria-label="Paginación"><?php foreach([-1=>'Anterior',1=>'Siguiente'] as $step=>$label)if($page+$step>0 && $page+$step<=$pages)echo '<a href="'.ev_url($active+['pagina'=>$page+$step]).'">'.$label.'</a>';?></nav><?php
}
function ev_detail(int $id):void {
    $r=q('SELECT * FROM ev_assets WHERE id=?',[$id])->fetch();
    if(!$r)abort_http(404);
    $changes=q('SELECT * FROM ev_history WHERE asset_id=? ORDER BY id DESC LIMIT 20',[$id])->fetchAll();
    $similar=q('SELECT id,folder_name FROM ev_assets WHERE id<>? AND source_name=? AND bytes=? AND mime=? LIMIT 5',[$id,$r['source_name'],$r['bytes'],$r['mime']])->fetchAll();
    ?><section class="panel"><div class="ev-heading"><h2>EV-<?=sprintf('%05d',$id)?> · <?=h($r['source_name'])?></h2><?=ev_status($r)?></div>
    <?=ev_cover($r)?><p><?=ev_file($r)?> · <?=h($r['folder_name'])?> · <?=h(EV_TYPES[$r['kind']])?></p>
    <p>Última modificación en Drive <?=h($r['source_modified']?(new DateTimeImmutable($r['source_modified']))->setTimezone(new DateTimeZone('America/Bogota'))->format('d/m/Y H:i').' COT':'sin fecha')?> · Inventario <?=h($r['indexed_at'])?> COT</p>
    <?php if(!$r['source_modified']):?><p>Registro manual por enlace. Para cotejar los metadatos, incorpora este archivo desde Drive y carpetas.</p><?php endif;?>
    <?php if($similar):?><p>Coinciden el nombre, formato y tamaño con otras fichas. Verifica el contenido antes de elegir una versión.</p>
    <?php foreach($similar as $s):?><a href="<?=ev_url(['id'=>$s['id']])?>"><?=h($s['folder_name'])?></a><br><?php endforeach;endif;?>
    <?php if($r['origin_kind']==='referencia'):?><p class="notice">Esta imagen ilustra un tema. No acredita que la empresa haya ejecutado el trabajo mostrado.</p><?php endif;?>
    </section><section class="panel"><h2>Ficha de uso</h2>
    <?=ev_form('save')?><input type="hidden" name="id" value="<?=$id?>"><input type="hidden" name="revision" value="<?=(int)$r['revision']?>">
    <label>Título comercial<input name="title" maxlength="220" value="<?=h($r['title'])?>"></label>
    <div class="ev-search"><?php foreach(['origin_kind'=>['Procedencia',EV_ORIGINS],'business'=>['Línea de negocio',EV_LINES],'sector'=>['Sector',EV_SECTORS],'area'=>['Responsable',EV_AREAS]] as $k=>[$label,$list])ev_select($k,$label,$list,$r[$k]);?></div>
    <label>Descripción accesible<textarea name="description" maxlength="1800"><?=h($r['description'])?></textarea></label>
    <label>¿Qué afirmación respalda y dónde se puede usar?<textarea name="claim" maxlength="1800"><?=h($r['claim'])?></textarea></label>
    <label>Etiquetas<input name="tags" maxlength="400" value="<?=h($r['tags'])?>"></label>
    <div class="grid"><?php ev_select('rights','Derechos de uso',EV_RIGHTS,$r['rights']);?>
    <label>Crédito o autor<input name="credit" maxlength="220" value="<?=h($r['credit'])?>"></label></div>
    <label>Fuente y soporte de la autorización<textarea name="proof" maxlength="1500"><?=h($r['proof'])?></textarea></label>
    <div class="grid"><?php ev_select('status','Estado editorial',EV_STATES,$r['status']);?>
    <label>Próxima revisión<input type="date" name="review_on" value="<?=h($r['review_on'])?>"></label></div>
    <label><input type="checkbox" name="confirmed" value="1">Para aprobar, confirmo que revisé el original, los derechos, la privacidad y el alcance técnico de la afirmación.</label>
    <p>La aprobación es interna. No publica el archivo ni cambia permisos en Drive. Archivar conserva la ficha.</p>
    <button>Guardar ficha</button></form></section>
    <section class="panel"><h2>Últimos movimientos</h2><?php foreach($changes as $c):?>
    <p>Versión <?=(int)$c['rev']?> · <?=h($c['recorded'])?> COT · <?=h(['alta'=>'Registro inicial','revision'=>'Revisión editorial','cambio_drive'=>'Cambio en Drive'][$c['action_key']]??'Revisión')?> · <?=h(EV_STATES[$c['status']])?></p>
    <?php endforeach;?></section><?php
}
function ev_browse(string $folder,string $cursor=''):void {
    throttle('ev-metadata',70);
    $page=ev_drive_list(ev_id($folder),$cursor);
    $_SESSION['ev_preview']=['expires'=>time()+600,'folder'=>$folder,'nonce'=>bin2hex(random_bytes(16))]+$page;
    redirect_to(EV_PANEL.'?vista=drive');
}
function ev_import(string $action):void {
    global $db;
    $page=$_SESSION['ev_preview']??[];
    if(!ev_drive_connected()||($page['expires']??0)<time()||!hash_equals($page['nonce']??'',field('nonce')))
        throw new DomainException('La selección venció. Vuelve a abrir la carpeta en Drive.');
    if($action==='more'){
        if($page['nextPageToken']==='') throw new DomainException('No hay otra página disponible.');
        ev_browse($page['folder'],$page['nextPageToken']);
    }
    $ids=$_POST['selected']??[];
    if(!is_array($ids)||!count($ids)||count($ids)>100)throw new DomainException('Selecciona los archivos que deseas inventariar.');
    $db->beginTransaction();
    $counts=['nuevas'=>0,'actualizadas'=>0,'conservadas'=>0];
    ev_folder_record($page['folder'],$page['folderName']);
    foreach(array_unique($ids,SORT_REGULAR) as $i){
        if(!is_string($i)||!ctype_digit($i)||!isset($page['files'][$i]))throw new DomainException('Revisa la selección.');
        $file=$page['files'][$i];
        $counts[ev_merge($file+['folderId'=>$page['folder'],'folderName'=>$page['folderName']])]++;
    }
    q('UPDATE ev_sources SET reviewed_at=NOW() WHERE folder_id=?',[$page['folder']]);
    audit('evidencias.importar',array_sum($counts));
    $db->commit();
    unset($_SESSION['ev_preview']);
    $_SESSION['flash']="Fichas nuevas {$counts['nuevas']} · Actualizadas {$counts['actualizadas']} · Sin cambios {$counts['conservadas']}.";
    if($page['nextPageToken']!==''){
        $page['nonce']=bin2hex(random_bytes(16));
        $page['files']=[];
        $page['imported']=true;
        $_SESSION['ev_preview']=$page;
        redirect_to(EV_PANEL.'?vista=drive');
    }
    redirect_to(EV_PANEL);
}
// Registro asistido sin token. No se hacen peticiones al enlace indicado.
// El ID es la única parte que se conserva. Un alta manual nunca actualiza otra ficha.
const EV_LINK_TYPES=['image/jpeg'=>'JPG','image/webp'=>'WebP','image/png'=>'PNG','image/heic'=>'HEIC','image/avif'=>'AVIF',
    'video/mp4'=>'MP4','video/quicktime'=>'MOV','audio/mpeg'=>'MP3','application/pdf'=>'PDF',
    'application/vnd.google-apps.document'=>'Documento de Google','application/vnd.google-apps.presentation'=>'Presentación de Google'];
function ev_link_id(string $url):string {
    if(preg_match('~^https://(?:drive\.google\.com/file/(?:u/\d+/)?d/|docs\.google\.com/(?:document|presentation)/(?:u/\d+/)?d/)([A-Za-z0-9_-]+)(?:[/?#].*)?$~D',$url,$m))return ev_id($m[1]);
    if(preg_match('~^https://drive\.google\.com/open\?id=([A-Za-z0-9_-]+)(?:[&#].*)?$~D',$url,$m))return ev_id($m[1]);
    throw new DomainException('Usa el enlace de un archivo de Drive, no el de una carpeta.');
}
function ev_link_import():void {
    global $db;
    $id=ev_link_id(ev_input('link',900));
    $mime=field('mime');$name=ev_input('name',255);
    $folder=ev_id(field('source'));
    $label=q('SELECT label FROM ev_sources WHERE folder_id=?',[$folder])->fetchColumn();
    if(!isset(EV_LINK_TYPES[$mime]) || $name==='' || !$label || field('reviewed')!=='1')
        throw new DomainException('Verifica el archivo, su formato y la carpeta de origen.');
    $db->beginTransaction();
    $state=ev_merge(['id'=>$id,'name'=>$name,'mimeType'=>$mime,'folderId'=>$folder,'folderName'=>$label],true);
    $pk=(int)q('SELECT id FROM ev_assets WHERE drive_id=?',[$id])->fetchColumn();
    if($state==='nuevas')audit('evidencias.enlace',$pk);
    $db->commit();
    $_SESSION['flash']=$state==='nuevas'?'Enlace registrado. Completa la ficha y valida su procedencia.':'El archivo ya estaba registrado. Se conservó la ficha existente.';
    redirect_to(EV_PANEL.'?id='.$pk);
}
function ev_drive_ui():void {
    $linked=ev_drive_connected();
    $folders=q('SELECT * FROM ev_sources ORDER BY label')->fetchAll();
    ?><section class="panel">
    <div class="ev-heading"><h2>Drive institucional</h2><span class="ev-state <?=$linked?'ev-aprobado':'ev-interno'?>"><?=$linked?'Conexión temporal activa':'Sin conexión temporal'?></span></div>
    <p><?=h(GSC_ADMIN)?> · La consulta de carpetas solicita permiso temporal para leer metadatos de la cuenta. No descarga, edita ni comparte los originales.</p>
    <?php if(!$linked):?>
    <?=ev_form('connect')?><button>Conectar Drive</button></form>
    <p>Puedes revisar las fichas ya cargadas sin conectar. Para incorporar archivos nuevos, autoriza la lectura de metadatos y abre su carpeta.</p>
    <?php else: ?>
    <?=ev_form('browse')?><label>Enlace o identificador de una carpeta<input type="text" name="folder" maxlength="600" required placeholder="https://drive.google.com/drive/folders/…"></label><button>Consultar carpeta</button></form>
    <?=ev_form('disconnect')?><button class="light">Cerrar conexión temporal</button></form>
    <?php endif;?></section>
    <?php $page=$_SESSION['ev_preview']??[];
    if($linked && ($page['expires']??0)>time()):?>
    <section class="panel"><h2><?=h($page['folderName'])?></h2>
    <?php if(!empty($page['imported'])):?>
    <?=ev_form('more')?><input type="hidden" name="nonce" value="<?=h($page['nonce'])?>"><button>Continuar a la siguiente página</button></form>
    <?php else:?>
    <p>Selecciona solo material comercial. La consulta se limita a esta carpeta. Volver a importar el mismo archivo conserva la ficha. Si Drive registra cambios, se exigirá otra revisión.</p>
    <?php $eligible=[];foreach($page['files'] as $i=>$item):
        if($item['mimeType']===EV_DRIVE_FOLDER):?>
        <?=ev_form('browse')?><input type="hidden" name="folder" value="<?=h($item['id'])?>"><button class="light">Abrir carpeta · <?=h($item['name'])?></button></form>
        <?php elseif(ev_kind($item['mimeType'])):$eligible[$i]=$item;endif;endforeach;
    if($eligible):?>
    <?=ev_form('import')?><input type="hidden" name="nonce" value="<?=h($page['nonce'])?>">
    <?php foreach($eligible as $i=>$item):?>
    <label class="ev-check"><input type="checkbox" name="selected[]" value="<?=(int)$i?>"><?=h($item['name'])?> · <?=h(EV_TYPES[ev_kind($item['mimeType'])])?></label>
    <?php endforeach;?><button>Incorporar selección</button></form>
    <?php else:?><p>No hay archivos compatibles en esta página.</p><?php endif;?>
    <?php if($page['nextPageToken']!==''):?><?=ev_form('more')?><input type="hidden" name="nonce" value="<?=h($page['nonce'])?>"><button class="light">Siguiente página sin importar la selección</button></form><?php endif;?>
    <?php endif;?></section><?php endif;?>
    <?php if($folders):?><details class="panel"><summary>Registrar un archivo por enlace</summary>
    <p>Para material de las carpetas registradas. Abre el original y copia el enlace sin cambiar el acceso. El registro manual queda por revisar hasta que compruebes sus datos.</p>
    <?=ev_form('link')?><label>Enlace del archivo de Drive<input type="url" name="link" maxlength="900" required></label>
    <label>Nombre del archivo<input name="name" maxlength="255" required></label>
    <?php ev_select('source','Carpeta de origen',[''=>'Selecciona la carpeta']+array_column($folders,'label','folder_id'));ev_select('mime','Formato del archivo',[''=>'Selecciona el formato']+EV_LINK_TYPES);?>
    <label><input type="checkbox" name="reviewed" value="1" required>Verifiqué que el archivo está en esa carpeta y corresponde al inventario comercial.</label>
    <button>Registrar enlace</button></form></details><?php endif;?>
    <h2>Carpetas de referencia</h2><div class="ev-cards">
    <?php foreach($folders as $f):?><article><h3><?=h($f['label'])?></h3>
    <p><a href="https://drive.google.com/drive/folders/<?=h(ev_id($f['folder_id']))?>" target="_blank" rel="noopener noreferrer">Abrir en Drive ↗</a></p>
    <?php if($linked):?><?=ev_form('browse')?><input type="hidden" name="folder" value="<?=h($f['folder_id'])?>"><button>Consultar carpeta</button></form><?php endif;?></article><?php endforeach;?>
    </div><?php
}
function ev_admin():void {
    global $post;
    ev_drive_guard();
    header('Referrer-Policy: no-referrer');
    ev_schema();
    ev_seed();
    if($post){
        switch(field('op')){
            case 'connect':ev_drive_start();
            case 'disconnect':
                ev_drive_disconnect();unset($_SESSION['ev_preview']);
                $_SESSION['flash']='Conexión finalizada. Las fichas siguen disponibles.';
                redirect_to(EV_PANEL.'?vista=drive');
            case 'browse':ev_browse(ev_folder(field('folder')));break;
            case 'import':case 'more':ev_import(field('op'));break;
            case 'save':ev_save();break;
            case 'link':ev_link_import();break;
            default:abort_http(400);
        }
    }
    $drive=ev_param('vista')==='drive';
    ?><div class="ev"><p>Catálogo privado · Los archivos permanecen en Google Drive. Ninguna ficha se publica automáticamente.</p>
    <nav aria-label="Biblioteca" class="ev-tabs"><a href="<?=EV_PANEL?>" <?=$drive?'':'aria-current="page"'?>>Catálogo</a>
        <a href="<?=EV_PANEL?>?vista=drive" <?=$drive?'aria-current="page"':''?>>Drive y carpetas</a></nav>
    <?php if($drive)ev_drive_ui();
    elseif(ev_param('id')!=='') ev_detail((int)ev_param('id'));
    else ev_home();
    echo '</div>';
}
