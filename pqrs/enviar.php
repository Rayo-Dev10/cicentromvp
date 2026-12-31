<?php
declare(strict_types=1);
// Un solo intermediario para la ruta oficial y el canal independiente.
// La URL activa pertenece al entorno, no al repositorio ni al navegador.
header('Content-Type: application/json; charset=UTF-8');
header('Cache-Control: private, no-store');
header('X-Robots-Tag: noindex, nofollow');
function pqrs_error(int $status,string $message):never {
    http_response_code($status);
    echo json_encode(['error'=>$message],JSON_UNESCAPED_UNICODE);
    exit;
}
if ($_SERVER['REQUEST_METHOD'] !== 'POST') pqrs_error(405, 'Método no válido.');
if (strtolower(trim(explode(';',$_SERVER['CONTENT_TYPE']??'')[0]))!=='application/json') pqrs_error(415, 'Formato no permitido.');
$url=trim((string)getenv('CI_PQRS_EXEC'));
$local=dirname(__DIR__).'/pqrs-exec.txt';
if ($url==='' && is_readable($local)) $url=trim((string)file_get_contents($local));
if (!preg_match('~^https://script\.google\.com/(?:a/[a-zA-Z0-9.-]+/)?macros/s/[a-zA-Z0-9_-]+/exec$~D',$url) || !function_exists('curl_init')) {
    pqrs_error(503,'El canal no está disponible. Conserva los datos para reintentar.');
}
$body=file_get_contents('php://input',false,null,0,14500001);
if (!$body || strlen($body)>14500000) pqrs_error(413,'Revisa el tamaño del adjunto.');
if (!is_array(json_decode($body,true,5))) pqrs_error(400,'Revisa la solicitud.');
$ch=curl_init($url);
curl_setopt_array($ch,[
    CURLOPT_POST=>true,CURLOPT_POSTFIELDS=>$body,CURLOPT_HTTPHEADER=>['Content-Type: application/json'],
    CURLOPT_FOLLOWLOCATION=>true,CURLOPT_MAXREDIRS=>3,CURLOPT_REDIR_PROTOCOLS=>CURLPROTO_HTTPS,
    CURLOPT_RETURNTRANSFER=>true,CURLOPT_CONNECTTIMEOUT=>8,CURLOPT_TIMEOUT=>90
]);
$result=curl_exec($ch);
$data=is_string($result)?json_decode($result,true,5):null;
if (!is_array($data)||(!isset($data['id'])&&!isset($data['error']))) pqrs_error(502,'No se confirmó la radicación.');
echo json_encode(array_intersect_key($data,array_flip(['id','fecha','cambio','error','estado'])),JSON_UNESCAPED_UNICODE);
