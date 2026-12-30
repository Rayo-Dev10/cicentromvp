<?php
declare(strict_types=1);

// Sólo estos dos nombres pueden abrir la instalación oficial. No derivar el
// origen, el destino de redirección ni el espacio de sesión de la petición.
$host=strtolower($_SERVER['HTTP_HOST']??'');
if(!in_array($host,['cicentro.com.co','www.cicentro.com.co'],true)){
    http_response_code(404);
    exit;
}
$secure=(!empty($_SERVER['HTTPS']) && $_SERVER['HTTPS']!=='off')
    || (($_SERVER['HTTP_X_FORWARDED_PROTO']??'')==='https');
if($host==='www.cicentro.com.co' || !$secure){
    if(!in_array($_SERVER['REQUEST_METHOD'],['GET','HEAD'],true)){
        http_response_code(403);
        exit;
    }
    $uri=$_SERVER['REQUEST_URI']??'/';
    if(!preg_match('~^/(?!/)[a-zA-Z0-9_./-]*(?:\?[^\x00-\x20\x7f#]*)?$~D',$uri)
        || str_contains(explode('?',$uri,2)[0],'..')){
        http_response_code(400);
        exit;
    }
    header('Cache-Control: no-store');
    header('Location: https://cicentro.com.co'.$uri,true,308);
    exit;
}
require dirname(__DIR__).'/app/site.php';
