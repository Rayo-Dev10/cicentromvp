<?php
declare(strict_types=1);
function h($s): string {return htmlspecialchars((string)$s,ENT_QUOTES|ENT_SUBSTITUTE,'UTF-8');}
function csrf(): string {return '<input type="hidden" name="_csrf" value="'.h($_SESSION['csrf']).'">';}
function redirect_to(string $path): void {
    if(!preg_match('#^/(?!/)[A-Za-z0-9_/?=&.%+-]*$#D',$path)) abort_http(400);
    header('Location: '.$path,true,303);
    exit;
}
function abort_http(int $code): void {
    http_response_code($code);
    if($code===503) header('Retry-After: 300');
    echo [400=>'Solicitud no válida.',403=>'Acceso restringido.',404=>'Página no encontrada.',405=>'Método no permitido.',429=>'Inténtalo más tarde.',503=>'El servicio está temporalmente en mantenimiento. Vuelve en unos minutos.'][$code]??'Servicio no disponible.';
    exit;
}
function routes(): array {
    global $cfg,$user;
    if(!$user) return [];
    $role=$user['role']; $links=[];
    if($cfg['app']==='pulso'){
        $links['/entregas']='Entregas';
        if($role==='admin') $links['/admin/datos']='Proyectos y entregas';
    }else{
        if(in_array($role,['admin','editor','publicador'],true)){
            $links['/admin/contenido']='Contenido';
            if(function_exists('noticias_disponibles') && noticias_disponibles()) $links['/admin/noticias']='Noticias';
        }
        if($role==='admin' && function_exists('an_site') && an_site() && is_file(__DIR__.'/inteligencia.php')) $links['/admin/inteligencia']='Inteligencia comercial';
        if($role==='admin' && ($cfg['origin']??'')==='https://cicentro.com.co' &&
            strtolower((string)($user['email']??''))==='analistadata@cicentro.com.co' &&
            is_file(__DIR__.'/evidencias.php')) $links['/admin/evidencias']='CI Evidencias';
        if($role==='admin' && function_exists('an_site') && an_site()) $links['/admin/analitica']='Analítica';
        if(in_array($role,['admin','comercial'],true)) $links['/admin/solicitudes']='Solicitudes';
    }
    if($role==='admin') $links+=['/admin/usuarios'=>'Usuarios','/admin/actividad'=>'Actividad'];
    return $links+['/cuenta'=>'Mi cuenta'];
}
function layout_start($title): void {
    global $cfg,$path,$user;
    $pulso=$cfg['app']==='pulso'; $brand=$pulso?'CI Pulso':'C.I. Centro';
    $training=$pulso && ($cfg['training']??false)===true;
    ?><!doctype html><html lang="es-CO"><head><meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex,nofollow">
    <meta name="theme-color" content="#231e5c"><title><?=$training?'Pruebas · ':''?><?=h($title)?> | <?=$brand?></title>
    <link rel="icon" href="/assets/marca.webp"><link rel="stylesheet" href="/assets/console.css?v=270101d">
    <?php if($path==='/entregas'): ?><link rel="stylesheet" href="/assets/pulso/dashboard.css?v=261230d"><script src="/assets/pulso/dashboard.js?v=261230d" defer></script><?php endif; ?>
    <?php if($path==='/admin/analitica'): ?><link rel="stylesheet" href="/assets/mapa.css?v=270101m"><?php endif; ?>
    <?php if($path==='/admin/inteligencia'): ?><link rel="stylesheet" href="/assets/inteligencia.css?v=270101bing"><?php endif; ?>
    <?php if($path==='/admin/noticias'): ?><link rel="stylesheet" href="/assets/noticias.css?v=270101c"><?php endif; ?>
    <?php if($path==='/admin/evidencias'): ?><link rel="stylesheet" href="/assets/evidencias.css?v=270101"><?php endif; ?>
    </head><body><?php if($training): ?>
    <aside class="training-banner" aria-label="Entorno de pruebas"><strong>Modo de prueba</strong> <span>Datos ficticios de proyectos y entregas.</span></aside>
    <?php endif; ?><header class="mast"><div><a href="/" aria-label="Inicio"><img src="/assets/marca.webp" alt="C.I. Centro"></a>
    <strong><?=$pulso?'CI Pulso':'Gestión web'?></strong><nav aria-label="Cuenta">
    <?php foreach(routes() as $url=>$label): ?><a <?=$url===$path?'aria-current="page"':''?> href="<?=$url?>"><?=$label?></a><?php endforeach;?>
    <?php if($user):?><form method="post" action="/salir"><?=csrf()?><button>Salir</button></form><?php endif;?></nav></div></header><?php
}
function layout_end(): void {echo '</body></html>';}
function page($title,$body,$error=''): void {
    global $user,$cfg;
    layout_start($title);
    echo '<main class="console'.($user?'':' entry').'">';
    if(!$user) echo '<div class="entry-photo" aria-hidden="true"></div><div class="entry-form">';
    if(!$user && $cfg['app']==='pulso') {
        $label=($cfg['training']??false)===true?'Demostración · Datos ficticios':'Acceso exclusivo para clientes';
        echo '<p class="access-context">'.h($label).'</p>';
    }
    echo '<h1>'.h($title).'</h1>';
    if($error!=='') echo '<p role="alert" class="notice">'.h($error).'</p>';
    if(isset($_SESSION['flash'])) {echo '<p role="status" class="notice">'.h($_SESSION['flash']).'</p>';unset($_SESSION['flash']);}
    echo $body;
    if(!$user) echo '</div>';
    echo '</main>';layout_end();exit;
}
