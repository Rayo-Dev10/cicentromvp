<?php
declare(strict_types=1);

// Contrato de ingestión futura. Recibe solo una referencia por ejecución
// local. No navega, no consume credenciales de CMS, no escribe en la portada.
function propuesta_validar(string $json): array {
    if (strlen($json)>4096) throw new DomainException('Entrada excesiva.');
    $p=json_decode($json,true,4,JSON_THROW_ON_ERROR);
    if (!is_array($p) || count($p)!==2 || !is_string($p['url']??null) || !is_string($p['title']??null))
        throw new DomainException('Se requiere URL y título.');
    $url=$p['url'];
    $host=parse_url($url,PHP_URL_HOST);
    if (!is_string($host) || !in_array($host,['www.minenergia.gov.co','gestornormativo.creg.gov.co','www.creg.gov.co'],true)
        || strlen($url)>1000 || !filter_var($url,FILTER_VALIDATE_URL)
        || !str_starts_with($url,'https://'.$host.'/')
        || preg_match('~[?#\\\\]~',$url) || strlen($url)<strlen($host)+10)
        throw new DomainException('No es una referencia oficial admitida.');
    $title=trim($p['title']);
    if (mb_strlen($title)<10 || mb_strlen($title)>200 || preg_match('/[\p{C}<>]/u',$title)) throw new DomainException('Titular no válido.');
    return [hash('sha256',rtrim($url,'/')),$url,$title];
}
if (PHP_SAPI!=='cli') {http_response_code(404);exit;}
if (realpath($_SERVER['SCRIPT_FILENAME']??'')!==__FILE__) return;
if (getenv('CI_NOTICIAS_BUZON')!=='solo-propuestas') {fwrite(STDERR,"Buzón apagado.\n");exit(2);}
try {
    $data=propuesta_validar((string)stream_get_contents(STDIN,4097));
    require __DIR__.'/db.php';
    if (($cfg['app']??'')!=='site' || ($cfg['origin']??'')!=='https://cicentro.com.co') throw new DomainException();
    $r=q('INSERT INTO news_inbox(fingerprint,source_url,headline) VALUES(?,?,?)
        ON DUPLICATE KEY UPDATE fingerprint=fingerprint',$data);
    echo $r->rowCount()?"Referencia pendiente de revisión.\n":"Ya registrada.\n";
} catch(Throwable $e) {
    fwrite(STDERR,"No se registró la referencia.\n");exit(1);
}
