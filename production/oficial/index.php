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
// Search Console vuelve a comprobar el archivo instalado en web/ por el propietario.
// La ruta por sí sola nunca acredita la propiedad. El archivo se conserva fuera de Git.
$path=explode('?',$_SERVER['REQUEST_URI']??'/',2)[0];
if(preg_match('~^/(google[a-f0-9]{16}\.html)$~D',$path,$match)){
    header('Cache-Control: no-store');
    if(!in_array($_SERVER['REQUEST_METHOD'],['GET','HEAD'],true)){
        header('Allow: GET, HEAD');
        http_response_code(405);
        exit;
    }
    $file=__DIR__.$path;
    $proof=!is_link($file) && is_file($file) ? @file_get_contents($file,false,null,0,128) : false;
    $expected='google-site-verification: '.$match[1];
    if(!in_array($proof,[$expected,$expected."\n",$expected."\r\n"],true)){
        http_response_code(404);
        exit;
    }
    header('Content-Type: text/plain; charset=UTF-8');
    header('X-Content-Type-Options: nosniff');
    header('Content-Length: '.strlen($proof));
    if($_SERVER['REQUEST_METHOD']==='GET') echo $proof;
    exit;
}
// Solo la prueba pública instalada por el proceso IndexNow, sin rutas físicas arbitrarias.
if (preg_match('~^/([a-f0-9]{32})\.txt$~D',$path,$match)) {
    header('Cache-Control: no-store');
    header('X-Robots-Tag: noindex');
    if (!in_array($_SERVER['REQUEST_METHOD'],['GET','HEAD'],true)) {
        header('Allow: GET, HEAD');
        http_response_code(405);
        exit;
    }
    $proof=dirname(__DIR__).'/app/indexnow-public.txt';
    if (is_link($proof) || !is_file($proof) || @file_get_contents($proof,false,null,0,33)!==$match[1]) {
        http_response_code(404);
        exit;
    }
    header('Content-Type: text/plain; charset=UTF-8');
    header('X-Content-Type-Options: nosniff');
    header('Content-Length: 32');
    if ($_SERVER['REQUEST_METHOD']==='GET') echo $match[1];
    exit;
}
require dirname(__DIR__).'/app/site.php';
