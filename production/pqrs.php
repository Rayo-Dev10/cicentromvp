<?php
declare(strict_types=1);
/** Adaptador de las versiones 2 y 3 hasta completar el despliegue de Apps Script.
 * El formulario permanece deshabilitado hasta el final del script que intercepta el envío.
 * La versión 4 ya incorpora el control también en la entrada independiente.
 */
function pqrs_copy(string $html):string {
    if(str_contains($html,'data-pqrs="4"') || str_contains($html,'data-pqrs="3-ticket"'))return $html;
    $privacy='<a href="/privacidad/" target="_blank" rel="noopener">Aviso de privacidad</a>';
    $contact='<a href="mailto:lidercomercial@cicentro.com.co">lidercomercial@cicentro.com.co</a>';
    $alternate='<div id="pqrs-alternate" class="pqrs-help"><h2>¿No aparece el formulario?</h2>'.
        '<p>Activa JavaScript y recarga la página o utiliza nuestros <a href="/atencion/">canales de atención</a>.</p>'.
        '<p>Para consultar un radicado, escribe a '.$contact.' con el número. Evita reenviar soportes.</p></div>';
    if(stripos($html,'<form')!==false){
        if(substr_count($html,'<form novalidate>')!==1 || substr_count($html,'</form>')!==1 ||
           substr_count($html,'<script>')!==1 || substr_count($html,'</script>')!==1){
            return '<!doctype html><html lang="es"><meta charset="utf-8"><title>Atención | C.I. Centro</title>'.$alternate.'</html>';
        }
        // Las versiones anteriores calculaban la hora al recibir la respuesta.
        // Usar la marca almacenada si está disponible y nunca inventar una hora.
        $html=preg_replace('~q\(["\x27]#stamp["\x27]\)\.textContent=e\.tipo\.value[^;]+;~',
            'q("#stamp").textContent=result.fecha?"Registro del "+result.fecha+" (hora de Colombia)":"";', $html);
        $html=strtr($html,[
            '<form novalidate>'=>$alternate.'<form hidden novalidate method="post" action="/pqr/enviar.php"><fieldset disabled id="pqrs-guard">',
            '</form>'=>'</fieldset></form>',
            '</script>'=>"
;(()=>{const g=document.getElementById('pqrs-guard');if(typeof g.form.onsubmit==='function'){g.disabled=false;g.form.hidden=false;document.getElementById('pqrs-alternate').hidden=true;}})();</script>",
        ]);
    }
    return strtr($html,[
        '</style>'=>'a{color:#332b84;font-weight:600;text-underline-offset:3px}a:focus-visible{outline:3px solid #453d90;outline-offset:3px}.pqrs-help{font-size:15px;padding:12px 16px;background:#f3f5fa;border-radius:9px}.pqrs-help a{display:inline-block}article #stamp{margin-top:6px}article button{margin-top:8px}</style>',
        'Radique su solicitud'=>'Radica tu solicitud',
        'Puede usar cualquier correo electrónico. Al finalizar recibirá un número de radicado en pantalla.'=>
            'Describe tu solicitud, indica cómo prefieres recibir la respuesta y revisa los datos antes de enviarlos.',
        '¿Cómo podemos ayudarle?'=>'¿Cómo podemos ayudarte?',
        '<p>Complete todos los campos salvo los marcados como opcionales.</p>'=>
            '<p>Usa el correo que prefieras, sin iniciar sesión. Completa los campos obligatorios y guarda el número de radicado que verás al finalizar.</p>'.
            '<p class="pqrs-help">¿Ya tienes un radicado? Indica el número a '.$contact.'. Evita reenviar soportes.</p>',
        'Procesos relacionados · elija uno o varios'=>'Áreas relacionadas · elige una o varias',
        '¿Cuál proceso?'=>'¿Con qué otra área o tema se relaciona?',
        'Indique qué ocurrió y dónde. Si aplica, incluya la remisión.'=>
            'Cuéntanos qué ocurrió y dónde. Si se trata de una entrega, incluye el número de remisión.',
        '¿Qué solución o respuesta espera recibir?'=>'¿Qué solución o respuesta esperas recibir?',
        'Evidencia opcional · PDF, JPG o PNG de hasta 10 MB'=>'Soporte opcional · un archivo PDF, JPG o PNG de hasta 10 MB',
        '<p>Usaremos estos datos para gestionar su solicitud.</p>'=>
            '<p>Usaremos estos datos para registrar tu caso, enviarlo al área responsable y responderte. '.$privacy.'.</p>',
        'Nombre del solicitante'=>'Tu nombre completo',
        'Nombre completo o razón social'=>'Razón social o, si actúas en nombre propio, tu nombre completo',
        '¿Cómo desea recibir respuesta?'=>'¿Cómo prefieres recibir la respuesta?',
        'Seleccione un medio'=>'Elige un medio',
        'Indique el medio'=>'Indica el medio de contacto',
        '<h2 tabindex="-1">Revise su solicitud</h2>'=>'<h2 tabindex="-1">Revisa tu solicitud</h2>'.
            '<p>Verifica tus datos de contacto y el contenido de la solicitud. Para corregir algo, selecciona «Atrás».</p>',
        'de acuerdo con su Política de Tratamiento de Datos Personales.'=>'según los fines descritos en el aviso de privacidad.',
        '<label><input type="checkbox" name="acepto"'=>'<p>'.$privacy.' (se abre en otra pestaña).</p><label><input type="checkbox" name="acepto"',
        '<p>Conserve este número para consultar su caso con C.I. Centro.</p>'=>'<p>Guarda tu número de radicado.</p>',
        '<p id="stamp"></p>'=>'<p id="stamp"></p><p>Para hacer seguimiento, indica tu radicado a '.$contact.'. Evita reenviar soportes.</p>',
        'Seleccione al menos un proceso.'=>'Elige al menos un área.',
        'Seleccione un PDF, JPG o PNG de hasta 10 MB.'=>'Elige un archivo PDF, JPG o PNG de hasta 10 MB.',
        'Revise el dominio del correo.'=>'Revisa que el correo esté completo.',
        'Ingrese al menos siete dígitos.'=>'Escribe un teléfono de al menos siete dígitos.',
        'Vista local. El envío solo funciona desde la aplicación publicada.'=>'Abre el formulario en línea para enviar tu solicitud.',
        'No se confirmó el registro. Reintente sin recargar la página.'=>
            'No pudimos confirmar la radicación. Sin recargar la página, selecciona «Reintentar» para conservar los datos de tu solicitud.',
    ]);
}
function pqrs_channel(string $path):void {
    global $cfg,$db;
    header('Cache-Control: private, no-store');
    header('Referrer-Policy: no-referrer');
    header('X-Robots-Tag: noindex, nofollow');
    $write=$path==='/pqr/enviar.php';
    if(!$db){
        if($write) abort_http(503);
        header('Location: '.$cfg['fallback_pqr'],true,302);exit;
    }
    $mode=cms_preview();
    $state=cms_get_public_state(cms_catalog(),$mode);
    if(empty($state['modules']['pqr'])) abort_http(404);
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
    $html=pqrs_copy($html);
    $print='';
    if(str_contains($html,'onclick="window.print()"')){
        $html=str_replace('onclick="window.print()"','id="print-ticket"',$html);
        $print='document.getElementById("print-ticket")?.addEventListener("click",()=>window.print());';
    }
    $html=str_replace('<script>','<script nonce="'.$nonce.'">'.$print,$html);
    header("Content-Security-Policy: default-src 'self'; script-src 'nonce-$nonce'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; font-src 'self' data:; object-src 'none'; base-uri 'self'; frame-ancestors 'none'; form-action 'self'");
    header('Content-Type: text/html; charset=UTF-8');
    echo $html;exit;
}
