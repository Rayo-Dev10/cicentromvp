<?php
// CLI solo en base efímera de QA. Deshabilitar las funciones cURL indicadas.
if(PHP_SAPI!=='cli'||!getenv('CI_QA_MYSQL_PORT'))exit(1);
require __DIR__.'/../production/search_console.php';
require __DIR__.'/../production/bing.php';
$db=new PDO('mysql:host=127.0.0.1;port='.intval(getenv('CI_QA_MYSQL_PORT')),'root','');
$db->exec('CREATE DATABASE qa_bwt');$db->exec('USE qa_bwt');
function q($sql,$args=[]){global $db;$s=$db->prepare($sql);$s->execute($args);return $s;}
if(!function_exists("curl_init")){
function curl_init($url){return (object)['query'=>str_contains($url,'GetQueryStats')];}
function curl_setopt_array($ch,$opts){$ch->write=$opts[CURLOPT_WRITEFUNCTION];}
function curl_exec($ch){
    global $mode;
    $r=['Date'=>'/Date(1316156400000-0700)/','Impressions'=>55,'Clicks'=>4];
    $items=$ch->query?[$r+['Query'=>'diesel','AvgImpressionPosition'=>2.5],$r+['Query'=>'a@example.com']]:[$r];
    ($ch->write)($ch,json_encode(['d'=>$mode==='empty'?[]:$items]));return true;
}
function curl_getinfo($ch,$flag){global $mode;return $mode==='fail'?403:200;}
}else exit(1);
$cfg=['app'=>'site','origin'=>'https://cicentro.com.co','key'=>random_bytes(32)];
$user=['role'=>'admin','id'=>1,'email'=>GSC_ADMIN];
$mode='ok';$key=bin2hex(random_bytes(16));
function verify($ok){if(!$ok)throw new Exception('Fallo en prueba Bing');}
verify(!bwt_read());
bwt_sync($key);$row=bwt_read();
verify(!str_contains($row['sealed'],$key));
$r=json_decode($row['report'],true);
verify($r['days']['2011-09-16']['clicks']===4&&count($r['cuts']['2011-09-16'])===1);
$mode='empty';bwt_sync();verify(bwt_read()['report']===$row['report']);
$mode='fail';try{bwt_sync();verify(false);}catch(DomainException $e){}
verify(bwt_read()['failed']&&bwt_read()['report']===$row['report']);
$user['role']='editor';try{bwt_sync(null,true);verify(false);}catch(DomainException $e){}
$user['role']='admin';bwt_sync(null,true);verify(!bwt_read());
echo "Bing QA OK\n";
