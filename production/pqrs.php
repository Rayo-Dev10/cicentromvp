<?php
declare(strict_types=1);
function pqrs_channel(string $path):void {
    global $cfg,$db;
    $write=$path==='/pqr/enviar.php';
    if(!$db){
        if($write) abort_http(503);
        header('Location: '.$cfg['fallback_pqr'],true,302);exit;
    }
    $mode=cms_preview();
    $state=cms_get_public_state(cms_catalog(),$mode);
    if(empty($state['modules']['pqr'])) abort_http(404);
    header('X-Robots-Tag: noindex, nofollow');
    $root=dirname(__DIR__,2).'/cicentro-pqrs/web';
    if($write){
        if($_SERVER['REQUEST_METHOD']!=='POST') abort_http(405);
        if($mode!=='' || ($_SERVER['HTTP_ORIGIN']??'')!==$cfg['origin']) abort_http(403);
        if(!is_file($root.'/enviar.php')) abort_http(503);
        require $root.'/enviar.php';exit;
    }
    if(!in_array($_SERVER['REQUEST_METHOD'],['GET','HEAD'],true)) abort_http(405);
    if($mode!=='') page('Vista privada','<p>La radicación está deshabilitada durante la vista previa.</p><a href="/admin/contenido">Volver a contenido</a>');
    if(!is_file($root.'/index.html')||!is_file($root.'/enviar.php')){
        header('Location: '.$cfg['fallback_pqr'],true,302);exit;
    }
    $html=file_get_contents($root.'/index.html');
    $nonce=base64_encode(random_bytes(24));
    $html=preg_replace('/<!--.*?-->/s','',$html);
    $html=str_replace('onclick="window.print()"','id="print-ticket"',$html);
    $html=str_replace('<script>','<script nonce="'.$nonce.'">document.getElementById("print-ticket")?.addEventListener("click",()=>window.print());',$html);
    header("Content-Security-Policy: default-src 'self'; script-src 'nonce-$nonce'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; font-src 'self' data:; object-src 'none'; base-uri 'self'; frame-ancestors 'none'; form-action 'self'");
    header('Content-Type: text/html; charset=UTF-8');
    echo $html;exit;
}
