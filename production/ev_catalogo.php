<?php
declare(strict_types=1);

// El catálogo conserva referencias, nunca contenido binario ni permisos de Drive.
const EV_PANEL='/admin/evidencias';
const EV_ORIGINS=['pendiente'=>'Sin clasificar','propio'=>'Material propio','referencia'=>'Referencia externa','gestion'=>'Documento interno','identidad'=>'Identidad visual'];
const EV_TYPES=['foto'=>'Fotografía','video'=>'Video','documento'=>'Documento','audio'=>'Audio'];
const EV_STATES=['pendiente'=>'Por revisar','interno'=>'Uso interno','aprobado'=>'Aprobada','archivo'=>'Archivada'];
const EV_RIGHTS=['pendiente'=>'Sin verificar','propio'=>'Derechos propios documentados','permiso'=>'Autorización documentada','licencia'=>'Licencia verificada','interno'=>'Solo uso interno'];
const EV_LINES=['general'=>'Institucional','acpm'=>'Suministro de ACPM','tanques'=>'Almacenamiento','calidad'=>'Calidad y medición','mantenimiento'=>'Mantenimiento','solar'=>'Energía solar','respaldo'=>'Respaldo eléctrico','lubricantes'=>'Lubricantes','urea'=>'Urea','microfiltracion'=>'Microfiltración','formacion'=>'Formación','suministros'=>'Suministros industriales'];
const EV_SECTORS=['general'=>'Transversal','mineria'=>'Minería','infraestructura'=>'Obras viales','obra'=>'Obra civil','industria'=>'Industria','agro'=>'Agricultura','avicola'=>'Avicultura','transporte'=>'Transporte','energia'=>'Energía','telecom'=>'Telecomunicaciones','comercio'=>'Comercio'];
const EV_AREAS=['pendiente'=>'Por asignar','comercial'=>'Comercial','logistica'=>'Logística','operaciones'=>'Operaciones','iso'=>'Calidad e ISO','sst'=>'SST','mantenimiento'=>'Mantenimiento','datos'=>'Datos y Marketing','direccion'=>'Gerencia'];

function ev_schema():void {
    q("CREATE TABLE IF NOT EXISTS ev_assets (
        id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
        drive_id VARCHAR(255) CHARACTER SET ascii COLLATE ascii_bin NOT NULL UNIQUE,
        folder_id VARCHAR(255) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
        folder_name VARCHAR(255) NOT NULL, source_name VARCHAR(255) NOT NULL,
        origin_kind VARCHAR(20) NOT NULL DEFAULT 'pendiente',
        kind VARCHAR(16) NOT NULL, mime VARCHAR(145) NOT NULL, bytes BIGINT UNSIGNED NULL,
        source_modified VARCHAR(40) NOT NULL, site_sha256 CHAR(64) NULL, indexed_at DATETIME NOT NULL,
        title VARCHAR(220) NOT NULL DEFAULT '', business VARCHAR(24) NOT NULL DEFAULT 'general',
        sector VARCHAR(24) NOT NULL DEFAULT 'general', area VARCHAR(24) NOT NULL DEFAULT 'pendiente',
        status VARCHAR(16) NOT NULL DEFAULT 'pendiente', rights VARCHAR(16) NOT NULL DEFAULT 'pendiente',
        credit VARCHAR(220) NOT NULL DEFAULT '', description TEXT NULL, claim TEXT NULL,
        proof TEXT NULL, tags VARCHAR(400) NOT NULL DEFAULT '', review_on DATE NULL,
        revision INT UNSIGNED NOT NULL DEFAULT 1, changed_at DATETIME NOT NULL,
        INDEX ev_find(status,kind),INDEX ev_source(folder_id), INDEX ev_review(review_on)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4");
    q("CREATE TABLE IF NOT EXISTS ev_history (
        id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY, asset_id BIGINT UNSIGNED NOT NULL,
        actor BIGINT UNSIGNED NULL, action_key VARCHAR(36) NOT NULL, status VARCHAR(16) NOT NULL,
        rev INT UNSIGNED NOT NULL, recorded DATETIME NOT NULL, INDEX ev_asset(asset_id,id)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4");
    q("CREATE TABLE IF NOT EXISTS ev_sources (
        folder_id VARCHAR(255) CHARACTER SET ascii COLLATE ascii_bin PRIMARY KEY,
        label VARCHAR(255) NOT NULL, reviewed_at DATETIME NULL
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4");
    q("CREATE TABLE IF NOT EXISTS ev_seeds (digest CHAR(64) PRIMARY KEY, loaded_at DATETIME NOT NULL)
       ENGINE=InnoDB DEFAULT CHARSET=utf8mb4");
}
function ev_kind(string $mime):string {
    if(str_starts_with($mime,'image/'))return 'foto';
    if(str_starts_with($mime,'video/'))return 'video';
    if(str_starts_with($mime,'audio/'))return 'audio';
    if(in_array($mime,['application/pdf','application/vnd.google-apps.document','application/vnd.google-apps.presentation','application/vnd.openxmlformats-officedocument.wordprocessingml.document','application/vnd.openxmlformats-officedocument.presentationml.presentation'],true))return 'documento';
    return '';
}
function ev_id(string $value):string {
    if(!preg_match('/^[a-zA-Z0-9_-]{10,255}$/D',$value))throw new DomainException('Usa el enlace de una carpeta específica de Google Drive.');
    return $value;
}
function ev_folder(string $value):string {
    if(preg_match('~^https://drive\.google\.com/drive/(?:u/\d+/)?folders/([a-zA-Z0-9_-]+)/?(?:[?#].*)?$~D',trim($value),$match))return ev_id($match[1]);
    return ev_id(trim($value));
}
function ev_note(int $id,string $event):void {
    global $user;
    q("INSERT INTO ev_history(asset_id,actor,action_key,status,rev,recorded)
        SELECT id,?,?,status,revision,NOW() FROM ev_assets WHERE id=?",[$user['id']??null,$event,$id]);
}
function ev_folder_record(string $id,string $name):void {
    $label=mb_substr(trim($name),0,255);
    q("INSERT INTO ev_sources(folder_id,label) VALUES(?,?) ON DUPLICATE KEY UPDATE label=?", [ev_id($id),$label,$label]);
}
// Siempre dentro de una transacción. Una nueva versión debe volver a validarse.
function ev_merge(array $file,bool $initial=false):string {
    $id=ev_id($file['id']);$folder=ev_id($file['folderId']);
    $mime=$file['mimeType']; $kind=ev_kind($mime);
    if(!$kind || trim($file['name'])==='' || strlen($mime)>145) throw new DomainException('Formato no admitido para el catálogo.');
    $size=(string)($file['size']??'');
    $size=preg_match('/^\d{1,18}$/D',$size)?$size:null;
    $stamp=(string)($file['modifiedTime']??'');
    if($stamp!=='' && !preg_match('/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,9})?(?:Z|[+-]\d\d:\d\d)$/D',$stamp))throw new DomainException('La fecha recibida de Drive necesita validación.');
    if($stamp!=='')$stamp=(new DateTimeImmutable($stamp))->setTimezone(new DateTimeZone('UTC'))->format('Y-m-d\\TH:i:s.u\\Z');
    $meta=[$folder,mb_substr($file['folderName'],0,255),mb_substr($file['name'],0,255),$kind,$mime,$size,$stamp];
    $prior=q('SELECT * FROM ev_assets WHERE drive_id=? FOR UPDATE',[$id])->fetch();
    if(!$prior){
        q('INSERT INTO ev_assets(folder_id,folder_name,source_name,kind,mime,bytes,source_modified,drive_id,indexed_at,changed_at) VALUES(?,?,?,?,?,?,?,?,NOW(),NOW())',[...$meta,$id]);
        $pk=(int)q('SELECT id FROM ev_assets WHERE drive_id=?',[$id])->fetchColumn();
        if($initial){
            $origin=$file['origin']??'pendiente';
            if(!isset(EV_ORIGINS[$origin]))throw new DomainException('Clasificación desconocida.');
            q('UPDATE ev_assets SET origin_kind=?,title=?,description=?,credit=?,proof=?,status=?,rights=?,business=?,sector=?,tags=?,site_sha256=? WHERE id=?',
              [$origin,mb_substr($file['title']??'',0,220),$file['description']??'',mb_substr($file['credit']??'',0,220),$file['proof']??'',
               $origin==='gestion'?'interno':'pendiente',$origin==='gestion'?'interno':'pendiente',
               $file['business']??'general',$file['sector']??'general',$file['tags']??'',$file['siteSha256']??null,$pk]);
        }
        ev_note($pk,'alta');
        return 'nuevas';
    }
    if($initial)return 'conservadas';
    $pk=(int)$prior['id'];
    $changed=$prior['source_modified']!==$stamp || $prior['mime']!==$mime ||
        (string)$prior['bytes']!==(string)$size || $prior['source_name']!==$meta[2] || $prior['folder_id']!==$folder;
    if(!$changed) {
        q('UPDATE ev_assets SET indexed_at=NOW(),folder_name=? WHERE id=?',[$meta[1],$pk]);
        return 'conservadas';
    }
    q("UPDATE ev_assets SET folder_id=?,folder_name=?,source_name=?,kind=?,mime=?,bytes=?,source_modified=?,
        rights='pendiente', site_sha256=NULL, status=IF(status='archivo','archivo','pendiente'), indexed_at=NOW(), revision=revision+1,changed_at=NOW()
        WHERE id=?",[...$meta,$pk]);
    ev_note($pk,'cambio_drive');
    return 'actualizadas';
}
function ev_seed():void {
    global $db;
    $path=__DIR__.'/ev-inicial.json';
    if(!is_file($path) || is_link($path))return;
    $raw=file_get_contents($path);
    $key=hash('sha256',$raw);
    if(q('SELECT 1 FROM ev_seeds WHERE digest=?',[$key])->fetchColumn())return;
    $data=json_decode($raw,true,12,JSON_THROW_ON_ERROR);
    $db->beginTransaction();
    if(q('INSERT IGNORE INTO ev_seeds(digest,loaded_at) VALUES(?,NOW())',[$key])->rowCount()){
        foreach($data['folders'] as $folder)ev_folder_record($folder['id'],$folder['name']);
        foreach($data['files'] as $file)ev_merge($file,true);
        audit('evidencias.inventario',count($data['files']));
    }
    $db->commit();
}
function ev_input(string $key,int $max):string {
    $v=trim(field($key));
    if(!mb_check_encoding($v,'UTF-8')||mb_strlen($v)>$max)throw new DomainException('Revisa la extensión y el formato de los campos.');
    return $v;
}
function ev_save():void {
    global $db;
    $id=(int)field('id'); $rev=(int)field('revision');
    $params=[];
    foreach(['origin_kind'=>EV_ORIGINS,'business'=>EV_LINES,'sector'=>EV_SECTORS,'area'=>EV_AREAS,'rights'=>EV_RIGHTS,'status'=>EV_STATES] as $k=>$list){
        $params[$k]=field($k);
        if(!isset($list[$params[$k]]))throw new DomainException('Revisa las opciones seleccionadas.');
    }
    foreach(['title'=>220,'credit'=>220,'description'=>1800,'claim'=>1800,'proof'=>1500,'tags'=>400] as $k=>$len)$params[$k]=ev_input($k,$len);
    $day=trim(field('review_on'));
    if($day!=='' && (!preg_match('/^[1-9]\d{3}-\d\d-\d\d$/D',$day) || !checkdate((int)substr($day,5,2),(int)substr($day,8,2),(int)substr($day,0,4))))throw new DomainException('Revisa la fecha de próxima revisión.');
    $params['review_on']=$day!==''?$day:null;
    if($params['status']==='aprobado'){
        if($params['origin_kind']==='pendiente'||$params['origin_kind']==='gestion'||($params['origin_kind']==='referencia' && $params['rights']==='propio')||!in_array($params['rights'],['propio','permiso','licencia'],true)||$params['area']==='pendiente' ||
           !$params['title'] || !$params['claim'] || !$params['credit'] || !$params['description'] || !$params['proof'] ||
           $day<=date('Y-m-d') || field('confirmed')!=='1')
            throw new DomainException('Para aprobar registra título, área, descripción, afirmación validada, crédito y soporte de derechos, elige una revisión futura y confirma la revisión.');
    }
    $db->beginTransaction();
    $prior=q('SELECT origin_kind,site_sha256 FROM ev_assets WHERE id=? AND revision=? FOR UPDATE',[$id,$rev])->fetch();
    if(!$prior)throw new DomainException('La ficha cambió. Ábrela de nuevo antes de guardar.');
    if($prior['origin_kind']==='referencia' && $prior['site_sha256'] && $params['origin_kind']!=='referencia')
        throw new DomainException('Esta fotografía de banco solo se puede usar como referencia externa.');
    $sql='UPDATE ev_assets SET '.implode('=?,',array_keys($params)).'=?,revision=revision+1,changed_at=NOW() WHERE id=? AND revision=?';
    if(q($sql,[...array_values($params),$id,$rev])->rowCount()!==1) throw new DomainException('La ficha cambió. Ábrela de nuevo antes de guardar.');
    ev_note($id,'revision');
    audit('evidencias.'.$params['status'],$id);
    $db->commit();
    $_SESSION['flash']='Cambios guardados en la ficha. El original sigue en Drive.';
    redirect_to(EV_PANEL.'?id='.$id);
}
