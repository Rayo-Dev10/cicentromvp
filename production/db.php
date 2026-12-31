<?php
declare(strict_types=1);
ini_set('display_errors','0');
date_default_timezone_set('America/Bogota');
$configRoot=defined('CI_CONFIG_ROOT')?CI_CONFIG_ROOT:dirname(__DIR__);
$cfg=require $configRoot.'/config.php';
$db=null;
function q(string $sql,array $values=[]): PDOStatement {
    global $db;
    $s=$db->prepare($sql);
    $s->execute($values);
    return $s;
}
function audit(string $event,$target): void {
    global $user;
    q('INSERT INTO audit_events(actor_id,action_key,target) VALUES(?,?,?)',
        [$user['id']??null,mb_substr($event,0,120),mb_substr((string)$target,0,250)]);
}
function throttle(string $scope,int $limit): void {
    global $cfg;
    $slot=intdiv(time(),600);
    $ip=strpos($scope,'account:')===0?'':($_SERVER['REMOTE_ADDR']??'local');
    $id=hash_hmac('sha256',$scope.'|'.$slot.'|'.$ip,$cfg['key']);
    q('INSERT INTO access_rates(token,hits,expires) VALUES(?,1,?) ON DUPLICATE KEY UPDATE hits=hits+1',[$id,($slot+1)*600]);
    if(random_int(1,30)===1) q('DELETE FROM access_rates WHERE expires<? LIMIT 500',[time()]);
    if(q('SELECT hits FROM access_rates WHERE token=?',[$id])->fetchColumn()>$limit)
        throw new DomainException('Demasiados intentos. Espera diez minutos antes de volver a intentarlo.',429);
}
try {
    $file=$configRoot.'/connection.txt';
    $pass=is_file($file)?trim(preg_replace('/^\xEF\xBB\xBF/','',file_get_contents($file))):'';
    if($pass==='' && PHP_SAPI!=='cli-server' && PHP_SAPI!=='cli') throw new RuntimeException();
    $db=new PDO($cfg['dsn'],$cfg['dbuser'],$pass,[
        PDO::ATTR_ERRMODE=>PDO::ERRMODE_EXCEPTION,PDO::ATTR_DEFAULT_FETCH_MODE=>PDO::FETCH_ASSOC,
        PDO::ATTR_EMULATE_PREPARES=>false,PDO::ATTR_TIMEOUT=>5
    ]);
    $db->exec("SET time_zone='-05:00'");
    $db->exec("SET SESSION sql_mode='STRICT_TRANS_TABLES,NO_ENGINE_SUBSTITUTION'");
} catch(Throwable $e) {
    $db=null;
    error_log('CIC DB unavailable '.(int)$e->getCode().' app='.$cfg['app'].' PHP '.PHP_VERSION);
    if(PHP_SAPI==='cli') exit(1);
}
