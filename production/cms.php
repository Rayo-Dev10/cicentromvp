<?php
declare(strict_types=1);

// El catálogo y los HTML viven fuera de la raíz web. La base de datos guarda
// solo interruptores y texto plano, nunca HTML arbitrario ni archivos PHP.
const CMS_BASE='/admin/contenido';
const CMS_FIXED=['/','/atencion/','/privacidad/','/legal/'];
const CMS_EXPERIENCE='/experiencia/';
const CMS_OLD_ROUTES=['aris-mining','mincivil','kma','adex','ingevias','gisaico'];
const CMS_LEGACY_EXPERIENCE='~^/experiencia/([a-z0-9]+(?:-[a-z0-9]+)*)/?$~D';
function cms_catalog(): array {
    return json_decode(file_get_contents(__DIR__.'/pages/catalog.json'),true,32,JSON_THROW_ON_ERROR);
}
function cms_staff(): bool {
    global $user;
    return in_array($user['role']??'',['admin','editor','publicador'],true);
}
function cms_preview(): string {
    $mode=$_SESSION['cms_preview']??'';
    return cms_staff() && in_array($mode,['all','draft'],true)?$mode:'';
}
function cms_head(bool $lock=false): array {
    $head=q('SELECT draft,published FROM cms_head WHERE id=1'.($lock?' FOR UPDATE':''))->fetch();
    if (!$head) throw new RuntimeException('Falta la configuración editorial.');
    return $head;
}
function cms_snapshot(int $id, array $catalog, bool $publishedOnly=false): array {
    $s=q("SELECT snapshot FROM cms_versions WHERE id=?".($publishedOnly?" AND kind='publicada'":''),[$id])->fetchColumn();
    if (!$s) throw new DomainException('Versión no disponible.');
    $state=json_decode($s,true,32,JSON_THROW_ON_ERROR);
    // Las versiones anteriores persisten en la BD. Restaurarlas nunca debe volver
    // a publicar identificadores de las fichas antiguas, ni alterar los permisos.
    $retired=[];
    foreach ($state['pages'] as $route=>$page) {
        if (isset($catalog['pages'][$route]) || !preg_match(CMS_LEGACY_EXPERIENCE,$route,$match)) continue;
        unset($state['pages'][$route]);
        $retired[]=str_replace('-', '[^a-z0-9]*', $match[1]);
    }
    if ($retired) {
        // El índice cambió de formato. Conserva su interruptor, no su texto antiguo.
        unset($state['pages'][CMS_EXPERIENCE]['fields']);
        $pattern='~(?<![a-z0-9])(?:'.implode('|',$retired).')(?![a-z0-9])~';
        foreach ($state['pages'] as $route=>$page) {
            foreach ($page['fields']??[] as $key=>$text) {
                $plain=strtr(mb_strtolower($text,'UTF-8'),
                    ['á'=>'a','é'=>'e','í'=>'i','ó'=>'o','ú'=>'u','ü'=>'u','ñ'=>'n']);
                if (preg_match($pattern,$plain)) unset($state['pages'][$route]['fields'][$key]);
            }
        }
    }
    return $state;
}
function cms_active(string $route,array $catalog,array $state): bool {
    if (!isset($catalog['pages'][$route])) return false;
    if (in_array($route,CMS_FIXED,true)) return true;
    if (empty($state['pages'][$route]['on'])) return false;
    $module=$catalog['pages'][$route]['module'];
    if ($module!=='' && empty($state['modules'][$module])) return false;
    if ($route==='/tienda/' && (!cms_active('/cotizar/',$catalog,$state) ||
        !cms_active('/soluciones/suministros-industriales/',$catalog,$state))) return false;
    if ($route==='/cobertura/' && empty($state['pages']['/cotizar/']['on'])) return false;
    // Un directorio vacío se retira también de la navegación y del mapa del sitio.
    if (in_array($route,['/sectores/','/guias/'],true)) {
        foreach ($catalog['pages'] as $child=>$entry) {
            $partOfIndex=$child!==$route && str_starts_with($child,$route);
            if ($route==='/guias/' && !empty($entry['service'])) $partOfIndex=true;
            if ($partOfIndex && cms_active($child,$catalog,$state)) return true;
        }
        return false;
    }
    return true;
}
function cms_line_published(string $slug,?array $catalog=null,?array $state=null): bool {
    $catalog??=cms_catalog();
    $state??=cms_get_public_state($catalog,'');
    if ($slug==='ingenieria') return cms_active('/soluciones/almacenamiento-y-mantenimiento/',$catalog,$state);
    foreach ($catalog['pages'] as $path=>$entry) {
        if ($slug!=='' && ($entry['service']??'')===$slug) return cms_active($path,$catalog,$state);
    }
    return false;
}
function cms_get_public_state(array $catalog,string $mode): array {
    global $db;
    if ($db) {
        $head=cms_head();
        $state=cms_snapshot((int)$head[$mode!==''?'draft':'published'],$catalog);
        if ($mode==='all') {
            foreach ($catalog['modules'] as $key=>$label) $state['modules'][$key]=true;
            foreach ($catalog['pages'] as $route=>$entry) $state['pages'][$route]['on']=true;
        }
        return $state;
    }
    // Sin base de datos, solo se abren las rutas que no pueden retirarse.
    return ['pages'=>[],'modules'=>[]];
}
function cms_html(string $route,string $source,array $catalog,array $state,string $mode): string {
    global $cfg,$db;
    $dom=new DOMDocument('1.0','UTF-8');
    $dom->loadHTML($source,LIBXML_NONET|LIBXML_NOERROR|LIBXML_NOWARNING);
    $xp=new DOMXPath($dom);
    $remove=static function($node) { if ($node->parentNode) $node->parentNode->removeChild($node); };
    $experience=cms_active(CMS_EXPERIENCE,$catalog,$state);
    foreach ($xp->query('//*[@data-module]') as $node) {
        $module=$node->getAttribute('data-module');
        if (empty($state['modules'][$module]) || ($module==='tienda' && !cms_active('/tienda/',$catalog,$state)) || ($module==='casos' && !$experience)) $remove($node);
    }
    // Cada servicio tiene un solo interruptor para su página, guía, ficha y formulario.
    foreach ($xp->query('//*[@data-service]') as $node) {
        if (!cms_active($node->getAttribute('data-service'),$catalog,$state)) $remove($node);
        else $node->removeAttribute('data-service');
    }
    foreach ($xp->query('//select[@id="cp-linea"]/option') as $option) {
        $value=$option->getAttribute('value');
        if ($value!=='asesoria' && !cms_line_published($value,$catalog,$state)) $remove($option);
    }
    foreach ($xp->query('//a[@href]') as $link) {
        if ($link->getAttribute('data-module')==='pqr') {
            $link->setAttribute('href',$cfg['pqr']);
            $link->setAttribute('data-pqr','1');
            continue;
        }
        $href=$link->getAttribute('href');
        if (substr($href,0,1)!=='/') continue;
        $target=parse_url($href,PHP_URL_PATH);
        if (cms_active($target,$catalog,$state)) {
            if (in_array($target,['/cotizar/','/cobertura/'],true)) {
                parse_str((string)parse_url($href,PHP_URL_QUERY),$query);
                $key=$query['linea']??$query['modalidad']??'';
                if (in_array($key,['maquina','tanque','ambas'],true)) $key='acpm';
                if ($key!=='' && $key!=='asesoria' && !cms_line_published($key,$catalog,$state)) {
                    unset($query['linea'],$query['modalidad'],$query['ambas']);
                    $link->setAttribute('href',$target.($query?'?'.http_build_query($query):''));
                }
            }
            continue;
        }
        $parent=$link->parentNode;
        if ($parent && strpos(' '.$parent->getAttribute('class').' ',' navgroup ')!==false) $remove($parent);
        elseif ($parent && $parent->nodeName==='li') $remove($parent);
        elseif ($parent && $parent->nodeName==='dt') {
            // Un término de la ficha sigue siendo válido sin enlace a su modalidad.
            $parent->replaceChild($dom->createTextNode($link->textContent),$link);
        }
        else {
            // La barra de una ruta intermedia pertenece al enlace que se oculta.
            $separator=$link->nextSibling;
            if ($parent && $parent->nodeName==='nav' && $separator && $separator->nodeName==='span'
                && trim($separator->textContent)==='/') $remove($separator);
            if ($parent && $parent->nodeName==='dd') {
                foreach ([$link->nextSibling,$link->previousSibling] as $part) {
                    if ($part instanceof DOMText && in_array(trim($part->textContent),['·','o'],true)) {
                        $remove($part);
                        break;
                    }
                }
            }
            $remove($link);
        }
    }
    foreach (array_reverse(iterator_to_array($xp->query('//*[@data-has-services]'))) as $node) {
        // El enlace general a Soluciones no mantiene visible un directorio vacío.
        $content=$node->getAttribute('data-has-services')==='directory'
            ? './/div[@class="pf-columns"]//a[@href]'
            : './/a[@href]|.//article|.//details';
        if (!$xp->query($content,$node)->length) $remove($node);
        else $node->removeAttribute('data-has-services');
    }
    if (!$xp->query('//*[@id="compras-sector"]')->length)
        foreach ($xp->query('//a[@href="#compras-sector"]') as $node) $remove($node);
    foreach ($xp->query('//*[@data-edit]') as $node) {
        $key=explode('.',$node->getAttribute('data-edit'),2)[1]??'';
        $value=$state['pages'][$route]['fields'][$key]??null;
        if ($value!==null) {
            $node->textContent=$value;
            if ($key==='lead') {
                foreach ($xp->query('//meta[@name="description" or @property="og:description" or @name="twitter:description"]') as $meta) $meta->setAttribute('content',$value);
            } elseif ($key==='title') {
                $title=$value.' | C.I. Centro Combustibles';
                $dom->getElementsByTagName('title')->item(0)->textContent=$title;
                foreach ($xp->query('//meta[@property="og:title" or @name="twitter:title"]') as $meta) $meta->setAttribute('content',$title);
            }
        }
        $node->removeAttribute('data-edit');
    }
    foreach ($xp->query('//*[@data-module]') as $node) $node->removeAttribute('data-module');
    foreach ($xp->query('//div[contains(concat(" ",normalize-space(@class)," ")," drop ")]') as $box) {
        if (!$box->getElementsByTagName('a')->length) {
            $button=$box->previousSibling;
            if ($button && $button->nodeName==='button') $remove($button);
            $remove($box);
        }
    }
    // Ya se filtraron los enlaces individuales. No dejar encabezados o llamadas sin destino.
    foreach ($xp->query('//main//section[.//*[contains(concat(" ",normalize-space(@class)," ")," si-rail ") and not(.//a)]]') as $section) {
        if (!$section->getElementsByTagName('h1')->length) $remove($section);
    }
    foreach ($xp->query('//main//section[contains(concat(" ",normalize-space(@class)," ")," next ")
        or contains(concat(" ",normalize-space(@class)," ")," pitch ")
        or (contains(concat(" ",normalize-space(@class)," ")," pale ") and not(.//p))
        or .//*[contains(concat(" ",normalize-space(@class)," ")," scenes ")]]') as $section) {
        if (!$xp->query('.//a[@href]|.//button|.//h1',$section)->length) $remove($section);
    }
    foreach ($xp->query('//main//div[contains(concat(" ",normalize-space(@class)," ")," actions ")
        or contains(concat(" ",normalize-space(@class)," ")," scenes ")
        or contains(concat(" ",normalize-space(@class)," ")," si-options ")
        or contains(concat(" ",normalize-space(@class)," ")," sector-links ")]') as $box) {
        if (!$box->getElementsByTagName('a')->length && !$box->getElementsByTagName('button')->length
            && trim($box->textContent)==='') $remove($box);
    }
    foreach ($xp->query('//dl[contains(concat(" ",normalize-space(@class)," ")," record ")]
        /div[dd[not(normalize-space()) or starts-with(normalize-space(),". ")]]') as $row) {
        $remove($row);
    }
    foreach ($xp->query('//script[@type="application/ld+json"]') as $script) {
        $ld=json_decode($script->textContent,true,32,JSON_THROW_ON_ERROR);
        foreach ($ld['@graph'] as $key=>$entry) {
            if (!$experience && ($entry['@type']??'')==='ItemList') {
                unset($ld['@graph'][$key]);
                continue;
            }
            if (in_array($entry['@type']??'', ['Service','WebPage','Article'],true)) {
                $fields=$state['pages'][$route]['fields']??[];
                $label=$entry['@type']==='Article'?'headline':'name';
                if (isset($fields['title'])) $ld['@graph'][$key][$label]=$fields['title'];
                if (isset($fields['lead'])) $ld['@graph'][$key]['description']=$fields['lead'];
            }
            if (($entry['@type']??'')!=='BreadcrumbList') continue;
            $items=[];
            foreach ($entry['itemListElement'] as $item) {
                $target=parse_url($item['item'],PHP_URL_PATH);
                if (!cms_active($target,$catalog,$state)) continue;
                $item['position']=count($items)+1;
                $items[]=$item;
            }
            // Una ruta reducida a un único elemento no es válida para Google.
            if (count($items)<2) {
                unset($ld['@graph'][$key]);
                foreach ($ld['@graph'] as $index=>$node) {
                    if (($node['@type']??'')==='WebPage' && isset($entry['@id'])
                        && ($node['breadcrumb']['@id']??null)===$entry['@id']) {
                        unset($ld['@graph'][$index]['breadcrumb']);
                    }
                }
                continue;
            }
            $ld['@graph'][$key]['itemListElement']=$items;
        }
        $ld['@graph']=array_values($ld['@graph']);
        $script->textContent=json_encode($ld,JSON_HEX_TAG|JSON_HEX_AMP|JSON_UNESCAPED_SLASHES|JSON_THROW_ON_ERROR);
    }
    if ($mode!==''||!$db||empty($cfg['indexed'])) {
        foreach ($xp->query('//meta[@name="robots"]') as $meta) $meta->setAttribute('content','noindex,nofollow');
    }
    if (cms_staff() && $mode==='') {
        $staffLink=$dom->createElement('a','Administrar sitio');
        $staffLink->setAttribute('href',CMS_BASE);
        $foot=$xp->query('//div[@class="footlow"]')->item(0);
        if ($foot) $foot->appendChild($staffLink);
    }
    if ($mode!=='') {
        $body=$dom->getElementsByTagName('body')->item(0);
        $body->setAttribute('data-preview','true');
        $banner=$dom->createElement('a');
        $banner->setAttribute('href',CMS_BASE);
        $banner->setAttribute('class','editor-preview');
        $banner->textContent=($mode==='all'?'Vista privada de todas las secciones':'Vista privada del borrador').' · Volver al panel';
        $body->insertBefore($banner,$body->firstChild);
    }
    // El serializador HTML 4 de libxml añade un cierre a source, un elemento vacío en HTML 5.
    return str_replace('</source>', '', $dom->saveHTML());
}
// Los metadatos se generan junto al HTML. La revisión publicada decide qué
// páginas, tarjetas e imágenes son visibles en este momento.
function cms_indexable(string $route,array $catalog,array $state): bool {
    return $route!=='/pulso/' && ($catalog['pages'][$route]['indexable']??true)
        && cms_active($route,$catalog,$state);
}

function cms_sitemap_images(array $meta,array $catalog,array $state): array {
    $images=[];
    foreach ($meta['images']??[] as $image) {
        foreach ($image['modules']??[] as $module) if (empty($state['modules'][$module])) continue 2;
        foreach ($image['pages']??[] as $route) if (!cms_indexable($route,$catalog,$state)) continue 2;
        $images[]=$catalog['origin'].$image['src'];
    }
    return array_values(array_unique($images));
}

// Una sola lista pública para el sitemap e IndexNow. Nunca se consulta un borrador.
function cms_public_dates(array $catalog,array $state,array $news): array {
    global $db;
    $dates=[];
    foreach ($catalog['pages'] as $route=>$meta) {
        if (!cms_indexable($route,$catalog,$state)) continue;
        $base=$meta['lastmod']??null;
        $published=(int)($state['modified_at'][$route]??0);
        $dates[$route]=$published>($base?strtotime($base):0)?date('c',$published):$base;
    }
    ksort($dates,SORT_STRING);
    $section=$home=0;
    if ($db && function_exists('noticias_disponibles') && noticias_disponibles()) {
        // Retirar un artículo también actualiza el índice. Excluir guardar/restaurar borradores.
        try {
            $events=q("SELECT action_key, UNIX_TIMESTAMP(MAX(created_at)) AS stamp FROM audit_events
                   WHERE action_key IN ('noticias.open','noticias.close','noticias.resume',
                     'noticias.off','noticias.home','noticias.automatic') GROUP BY action_key");
        } catch (PDOException $e) {
            // En instalaciones sin el registro de actividad se usan las fechas de las notas.
            if ($e->getCode()!=='42S02') throw $e;
            $events=[];
        }
        foreach ($events as $event) {
            if (in_array($event['action_key'],['noticias.home','noticias.automatic'],true)) {
                if ($news) $home=max($home,(int)$event['stamp']);
            } else $section=max($section,(int)$event['stamp']);
        }
    }
    if ($news) {
        $dates['/noticias/']=null;
        foreach ($news as $slug=>$note) {
            $stamp=(int)($note['updated']??$note['published']??0);
            $dates['/noticias/'.$slug.'/']=$stamp>0?date('c',$stamp):null;
            $section=max($section,$stamp);
        }
        if ($section>0) $dates['/noticias/']=date('c',$section);
    }
    $home=max($home,$section);
    if (array_key_exists('/',$dates) && $home>strtotime($dates['/']??'')) $dates['/']=date('c',$home);
    return $dates;
}

function cms_sitemap_entry(string $url,array $images=[],?string $lastmod=null): string {
    $xml=static fn(string $text): string=>htmlspecialchars($text,ENT_XML1|ENT_QUOTES|ENT_SUBSTITUTE,'UTF-8');
    $out="  <url>\n    <loc>".$xml($url)."</loc>\n";
    // La fuente debe aportar la fecha del último cambio editorial real.
    // Nunca se sustituye por la fecha de despliegue ni por la de la consulta.
    if ($lastmod!==null && preg_match(
        '~^(\d{4})-(\d{2})-(\d{2})(?:T(?:[01]\d|2[0-3]):[0-5]\d:[0-5]\d(?:Z|[+-](?:0\d|1[0-4]):[0-5]\d))?$~D',
        $lastmod,$date) && checkdate((int)$date[2],(int)$date[3],(int)$date[1])) {
        $out.='    <lastmod>'.$lastmod."</lastmod>\n";
    }
    $host=parse_url($url,PHP_URL_HOST);
    $seen=[];
    foreach ($images as $image) {
        if (!is_string($image) || isset($seen[$image]) || !str_starts_with($image,'https://'.$host.'/')
            || !filter_var($image,FILTER_VALIDATE_URL)) continue;
        $seen[$image]=true;
        $out.='    <image:image><image:loc>'.$xml($image)."</image:loc></image:image>\n";
        if (count($seen)===1000) break;
    }
    return $out."  </url>\n";
}

function cms_public(string $path): void {
    global $cfg,$db;
    if (!in_array($_SERVER['REQUEST_METHOD'],['GET','HEAD'],true)) abort_http(405);
    $catalog=cms_catalog();
    $mode=$db?cms_preview():'';
    header('Cache-Control: private, no-store');
    header('Vary: Cookie');
    $index=!empty($cfg['indexed']) && $mode==='';
    if (!$index) header('X-Robots-Tag: noindex, nofollow');
    // Las reglas de rastreo proceden del catálogo. Un corte de MySQL no debe
    // convertirlas en una prohibición global que los buscadores puedan guardar.
    if ($path==='/robots.txt') {
        header('Content-Type: text/plain; charset=utf-8');
        $public=$catalog['robots']??"User-agent: *\nAllow: /\nDisallow: /admin\nSitemap: ".$catalog['origin']."/sitemap.xml\n";
        echo $index?$public:"User-agent: *\nDisallow: /\n";
        exit;
    }
    if (!$db) {
        // Sin acceso a la versión pública, evitar anunciar un mapa vacío o
        // dar por retirado un artículo. El manejador 503 envía Retry-After.
        if ($index && (in_array($path,['/sitemap.xml','/llms.txt','/noticias'],true)
            || str_starts_with($path,'/noticias/'))) abort_http(503);
        header('X-Robots-Tag: noindex, nofollow');
    }
    $state=cms_get_public_state($catalog,$mode);
    $news=function_exists('noticias_activas') ? noticias_activas() : [];
    if ($path==='/noticias' || str_starts_with($path,'/noticias/')) {
        if (!$news) abort_http(404);
        if ($path==='/noticias/rss.xml') noticias_rss($news,$catalog['origin']);
        noticias_publicas($path,$news,$catalog,$state,$mode);
    }
    if ($path==='/pqr'||$path==='/pqr/') {
        if (empty($state['modules']['pqr'])) abort_http(404);
        header('Location: '.$cfg['pqr'],true,302);exit;
    }
    // Direcciones aún difundidas por el dominio anterior. Evitar mapas competidores.
    if ($path==='/og-image.jpg') {
        header('Location: '.$catalog['origin'].'/assets/portada.webp',true,302);exit;
    }
    if (in_array($path,['/sitemap-index.xml','/sitemap-0.xml'],true)) {
        header('Location: '.$catalog['origin'].'/sitemap.xml',true,301);exit;
    }
    if ($path==='/llms.txt') {
        if (empty($cfg['indexed']) || !$db || $mode!=='') abort_http(404);
        header('Content-Type: text/plain; charset=utf-8');
        $origin=$catalog['origin'];
        echo "# C.I. Centro Combustibles\n\n> Comercializadora Industrial Centro S.A.S. Combustibles, energía y servicios industriales en Colombia.\n";
        // Cada línea describe una página publicada. El texto editable no puede
        // abrir enlaces Markdown ni introducir encabezados adicionales.
        $plain=static fn(string $text): string=>trim(preg_replace('/[\p{C}\s\[\]<>\x{005c}]+/u',' ',$text)??'');
        // Se agrupan las páginas indexables por decisión de compra, sin
        // repetir URL ni dejar títulos de categorías completamente ocultas.
        $groups=['Empresa y contacto'=>[],'Compras, cobertura y cotización'=>[],
            'Productos y servicios'=>[],'Aplicaciones por sector'=>[],'Guías técnicas'=>[]];
        foreach ($catalog['pages'] as $route=>$meta) {
            if (!cms_indexable($route,$catalog,$state)) continue;
            $fields=$state['pages'][$route]['fields']??[];
            $name=$plain($fields['title']??$meta['name']);
            $summary=$plain($fields['lead']??$meta['description']??'');
            $group=match(true) {
                str_starts_with($route,'/soluciones/')=>'Productos y servicios',
                str_starts_with($route,'/sectores/')=>'Aplicaciones por sector',
                str_starts_with($route,'/guias/')=>'Guías técnicas',
                str_starts_with($route,'/compras/'),
                in_array($route,['/cotizar/','/cobertura/','/como-entregamos/'],true)=>'Compras, cobertura y cotización',
                default=>'Empresa y contacto',
            };
            $groups[$group][]='- ['.$name.']('.$origin.$route.')'.($summary!==''?' — '.$summary:'');
        }
        foreach ($groups as $heading=>$lines) {
            if ($lines) echo "\n## ".$heading."\n\n".implode("\n",$lines)."\n";
        }
        if ($news) {
            echo "\n## Noticias del sector\n\n- [Noticias](".$origin."/noticias/)\n";
            echo '- [Suscripción RSS]('.$origin."/noticias/rss.xml)\n";
            foreach ($news as $slug=>$note) {
                $stamp=(int)($note['published']??0);
                $date=$stamp>0?date('Y-m-d',$stamp).' · ':'';
                echo '- ['.$plain($note['title']).']('.$origin.'/noticias/'.$slug.'/) — '.$date.$plain($note['summary'])."\n";
            }
        }
        if (!empty($catalog['marcas']) && cms_active(CMS_EXPERIENCE,$catalog,$state)) {
            echo "\n## Referencias comerciales\n\n[Empresas y marcas](".$origin."/#referencias)\n\n";
            echo "Las experiencias describen situaciones de suministro sin atribuirlas a empresas específicas.\n\n";
            foreach ($catalog['marcas'] as $brand) echo '- '.$plain($brand)."\n";
        }
        exit;
    }
    if ($path==='/sitemap.xml') {
        header('Content-Type: application/xml; charset=utf-8');
        echo '<?xml version="1.0" encoding="UTF-8"?>'."\n";
        echo '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">'."\n";
        if ($index) {
            foreach (cms_public_dates($catalog,$state,$news) as $route=>$date) {
                $images=cms_sitemap_images($catalog['pages'][$route]??[],$catalog,$state);
                echo cms_sitemap_entry($catalog['origin'].$route,$images,$date);
            }
        }
        echo '</urlset>';
        exit;
    }
    // Los enlaces históricos desembocan en la colección general sin reenviar
    // la consulta ni enlazar con un escenario individual.
    if (preg_match(CMS_LEGACY_EXPERIENCE,$path,$old) && in_array($old[1],CMS_OLD_ROUTES,true)
        && !isset($catalog['pages'][rtrim($path,'/').'/'])
        && cms_active(CMS_EXPERIENCE,$catalog,$state)) {
        header('Referrer-Policy: no-referrer');
        header('Location: '.CMS_EXPERIENCE,true,308);exit;
    }
    if ($path!=='/' && isset($catalog['pages'][$path.'/']) && cms_active($path.'/',$catalog,$state)) {
        $query=$_SERVER['QUERY_STRING']??'';
        header('Location: '.$path.'/'.($query===''?'':'?'.$query),true,308);exit;
    }
    $canonicalPath=rtrim($path,'/').'/';
    if (!$db && isset($catalog['pages'][$canonicalPath]) && !in_array($canonicalPath,CMS_FIXED,true)) {
        http_response_code(503);header('Retry-After: 300');
        echo '<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Servicio temporalmente interrumpido</title><h1>Estamos restableciendo esta página</h1><p><a href="/atencion/">Contacta a Comercial por teléfono o correo.</a></p></html>';exit;
    }
    if (!cms_active($path,$catalog,$state)) {
        http_response_code(404);$path='/404.html';
    }
    $source=__DIR__.'/pages'.($path==='/404.html'?$path:$path.'index.html');
    if (!is_file($source)) abort_http(404);
    header('Content-Type: text/html; charset=utf-8');
    $html=cms_html($path,file_get_contents($source),$catalog,$state,$mode);
    if ($news) $html=noticias_menu($html);
    if ($news && $path==='/' && function_exists('noticias_inicio')) $html=noticias_inicio($html,$news);
    echo function_exists('analitica_inyectar') ? analitica_inyectar($html,$path,$mode) : $html;
    exit;
}
function cms_channel_help(string $id): void {
    if ($id==='tienda') {
        echo '<p class="muted">Activa la sección y su página para mostrar la tienda en Soluciones y Canales. Requiere Cotizar y Suministros industriales. Los clientes pueden preparar una lista para cotización. Los pagos están deshabilitados.</p>'.
            '<p><a href="'.h(cms_link(['editar'=>'/tienda/']+cms_filters())).'">Revisar página de tienda</a></p>';
    } elseif ($id==='pulso') {
        echo '<p class="muted">Activa también la página CI Pulso en la lista de páginas. En Ver borrador, abre CI Pulso en el menú principal. El acceso de clientes requiere una cuenta del portal.</p>'.
            '<p><a href="'.h(cms_link(['editar'=>'/pulso/']+cms_filters())).'">Revisar página de CI Pulso</a></p>';
    }
}
function cms_stamp(array $head): string {
    // Tras descartar, los punteros pueden volver a sus valores iniciales.
    // La última revisión invalida también las pestañas anteriores al borrador.
    return $head['draft'].'-'.$head['published'].'-'.(int)q('SELECT MAX(id) FROM cms_versions')->fetchColumn();
}
function cms_comparable(array $catalog,array $state): array {
    // Comparar los valores del catálogo actual evita diferencias por orden, por
    // campos opcionales o por una página nueva que antes no existía y sigue apagada.
    $result=['modules'=>[],'pages'=>[]];
    foreach ($catalog['modules'] as $id=>$label) $result['modules'][$id]=!empty($state['modules'][$id]);
    foreach ($catalog['pages'] as $path=>$entry) {
        $current=$state['pages'][$path]??[];
        $page=['on'=>in_array($path,CMS_FIXED,true)||!empty($current['on'])];
        foreach ($entry['fields'] as $key=>$default) $page['fields'][$key]=$current['fields'][$key]??$default;
        $result['pages'][$path]=$page;
    }
    return $result;
}
function cms_close_draft(array $head,bool $discard): void {
    // Solo se retira el puntero al borrador compartido. Se conservan tanto las
    // instantáneas históricas como el identificador de la publicación en curso.
    q('UPDATE cms_head SET draft=published WHERE id=1');
    audit($discard?'contenido.discard':'contenido.revert','Borrador '.$head['draft'].' · Versión pública '.$head['published']);
}
function cms_mutate(array $catalog,string $action): void {
    global $user,$db;
    $publish=in_array($user['role'],['admin','publicador'],true);
    if (!in_array($action,['modules','page','publish','rollback','discard'],true)) abort_http(400);
    if (in_array($action,['publish','rollback','discard'],true) && !$publish) abort_http(403);
    if (in_array($action,['modules','page'],true) && !in_array($user['role'],['admin','editor'],true)) abort_http(403);
    $db->beginTransaction();
    try {
        $head=cms_head(true);
        if (($_POST['stamp']??'')!==cms_stamp($head)) throw new DomainException('El contenido cambió en otra sesión. Revisa la versión actual antes de guardar.');
        $pending=$head['draft']!==$head['published'];
        if (!$pending && in_array($action,['discard','publish'],true)) throw new DomainException('No hay un borrador pendiente.');
        if ($action==='discard') {
            if (($_POST['confirmar']??'')!==(string)$head['draft']) throw new DomainException('Confirma que quieres descartar el borrador compartido.');
            cms_close_draft($head,true);
            $db->commit();
            unset($_SESSION['cms_preview']);
            $_SESSION['flash']='Se descartó el borrador '.$head['draft'].'. Sigue publicada la versión '.$head['published'].'.';
            return;
        }
        $state=cms_snapshot((int)$head['draft'],$catalog);
        $draft=cms_comparable($catalog,$state);
        $live=$pending?cms_comparable($catalog,cms_snapshot((int)$head['published'],$catalog)):$draft;
        $kind='borrador';
        if ($action==='modules') {
            $selected=$_POST['modules']??[];
            if (!is_array($selected)) throw new DomainException('Revisa los módulos.');
            $changes=[];
            foreach ($catalog['modules'] as $key=>$label) {
                $on=in_array($key,$selected,true);
                if ($on!==!empty($state['modules'][$key])) $changes[]=$label.($on?' activo':' apagado');
                $state['modules'][$key]=$on;
            }
            $summary=implode(' · ',$changes);
        } elseif ($action==='page') {
            $path=$_POST['path']??'';
            if (!is_string($path) || !isset($catalog['pages'][$path])) throw new DomainException('Selecciona una página válida.');
            $entry=$catalog['pages'][$path];
            $page=['on'=>in_array($path,CMS_FIXED,true)||isset($_POST['on'])];
            foreach ($entry['fields'] as $k=>$default) {
                $text=$_POST[$k]??null;
                if (!is_string($text)||trim($text)===''||mb_strlen($text,'UTF-8')>($k==='title'?125:480)) throw new DomainException('Completa el título y la introducción dentro de los límites.');
                $text=preg_replace('/\s+/u',' ',trim($text));
                if (!is_string($text)||$text===''||preg_match('/[\p{Cc}\p{Cf}]/u',$text)) throw new DomainException('Revisa los caracteres del texto.');
                if ($text!==$default) $page['fields'][$k]=$text;
            }
            $state['pages'][$path]=$page;
            $summary='Edición de '.$entry['name'].($page['on']?'':' · página apagada');
        } elseif ($action==='publish') {
            $kind='publicada';$summary='Publicación del borrador '.$head['draft'];
        } else {
            $id=(int)($_POST['version']??0);
            $state=cms_snapshot($id,$catalog,true);
            $kind='publicada';$summary='Restauración de la versión '.$id;
        }
        $next=cms_comparable($catalog,$state);
        if ($kind==='publicada') {
            if ($next===$live) throw new DomainException('El contenido coincide con la versión pública. No hay nada que publicar.');
            // Al restaurar, conservar el reloj de la versión vigente en las páginas intactas.
            // Las marcas propias del borrador o de la versión restaurada no son autoritativas.
            $public=cms_snapshot((int)$head['published'],$catalog,true);
            $state['modified_at']=$public['modified_at']??[];
            $now=time();
            foreach ($next['pages'] as $route=>$page) {
                $was=cms_indexable($route,$catalog,$live);
                $is=cms_indexable($route,$catalog,$next);
                if ($is && (!$was || $page!==$live['pages'][$route])) $state['modified_at'][$route]=$now;
                if ($was===$is) continue;
                // Un cambio de visibilidad modifica también su directorio público.
                foreach (['/sectores/','/soluciones/','/guias/'] as $dir) {
                    if (str_starts_with($route,$dir)) $state['modified_at'][$dir]=$now;
                }
                $state['modified_at']['/']=$now;
            }
            if ($next['modules']!==$live['modules']) $state['modified_at']['/']=$now;
        } elseif ($next===$draft) {
            $db->commit();
            $_SESSION['flash']='Los valores ya estaban guardados. No se creó otra versión.';
            return;
        } elseif ($next===$live) {
            cms_close_draft($head,false);
            $db->commit();
            unset($_SESSION['cms_preview']);
            $_SESSION['flash']='El contenido vuelve a coincidir con la versión pública '.$head['published'].'. Se retiró el borrador sin crear otra versión.';
            return;
        }
        q('INSERT INTO cms_versions(kind,author_id,created_at,summary,snapshot) VALUES(?,?,UTC_TIMESTAMP(),?,?)',
          [$kind,(int)$user['id'],mb_substr($summary,0,255,'UTF-8'),json_encode($state,JSON_UNESCAPED_UNICODE|JSON_THROW_ON_ERROR)]);
        $id=(int)$db->lastInsertId();
        // Restaurar una publicación no debe destruir trabajo pendiente de otros editores.
        $keepDraft=$action==='rollback' && $pending && $draft!==$next && $draft!==$live;
        q('UPDATE cms_head SET draft=?,published=? WHERE id=1',[$keepDraft?$head['draft']:$id,$kind==='publicada'?$id:$head['published']]);
        audit('contenido.'.$action,$id.' · '.$summary);
        $db->commit();
        $_SESSION['flash']=$kind==='publicada'?'Versión '.$id.' publicada.':'Borrador '.$id.' guardado. Aún no cambia el sitio público.';
        if ($kind==='publicada') unset($_SESSION['cms_preview']);
    } catch(Throwable $e) {
        if ($db->inTransaction()) $db->rollBack();
        throw $e;
    }
}
function cms_filters(): array {
    $filters=[];
    foreach (['publica','borrador'] as $key) {
        $value=$_GET[$key]??'';
        if (in_array($value,['si','no'],true)) $filters[$key]=$value;
    }
    return $filters;
}
function cms_link(array $params): string {
    return CMS_BASE.($params?'?'.http_build_query($params,'','&',PHP_QUERY_RFC3986):'');
}
function cms_begin(string $action,string $stamp): string {
    return '<form method="post" action="'.h(cms_link(cms_filters())).'">'.csrf().'<input type="hidden" name="stamp" value="'.$stamp.'"><input type="hidden" name="action" value="'.$action.'">';
}
function cms_page_list(array $catalog,array $live,array $draft,array $filters,bool $pending): void {
    $matches=[];
    foreach ($catalog['pages'] as $path=>$entry) {
        // Estado efectivo, incluidas las dependencias de la sección y otras páginas.
        $public=cms_active($path,$catalog,$live);
        $preview=cms_active($path,$catalog,$draft);
        if (isset($filters['publica']) && $public!==($filters['publica']==='si')) continue;
        if (isset($filters['borrador']) && $preview!==($filters['borrador']==='si')) continue;
        $matches[$path]=[$public,$preview];
    }
    ?>
    <section class="panel" id="paginas" aria-labelledby="cms-paginas">
      <h2 id="cms-paginas">Páginas</h2>
      <p>«Pública» indica si la página está disponible hoy. «Borrador» muestra cómo quedaría al publicar, teniendo en cuenta si su sección está activa.</p>
      <?php if (!$pending): ?><p class="muted">Sin cambios pendientes, ambos estados coinciden.</p><?php endif; ?>
      <form class="row cms-filters" method="get" action="<?=CMS_BASE?>#paginas" aria-label="Filtrar páginas">
        <?php foreach (['publica'=>'Pública','borrador'=>'Borrador'] as $key=>$label): ?>
          <label><?=h($label)?>
            <select name="<?=$key?>">
              <?php foreach ([''=>'Todos','si'=>'Sí','no'=>'No'] as $value=>$text): ?>
                <option value="<?=$value?>" <?=($filters[$key]??'')===$value?'selected':''?>><?=$text?></option>
              <?php endforeach; ?>
            </select>
          </label>
        <?php endforeach; ?>
        <button>Filtrar páginas</button><a class="button secondary" href="<?=CMS_BASE?>#paginas">Limpiar filtros</a>
      </form>
      <p><strong><?=count($matches)?> de <?=count($catalog['pages'])?> páginas</strong></p>
      <?php if (!$matches): ?><p>Ninguna página coincide con esta combinación. Prueba otro filtro.</p>
      <?php else: ?>
      <p class="muted">Inicio, atención, privacidad y condiciones siguen disponibles. Al apagar la cotización se retira también el formulario de cobertura.</p>
      <div class="grid cms-pages">
        <?php foreach ($matches as $path=>[$public,$preview]):
            $changed=$draft['pages'][$path]!==$live['pages'][$path]; ?>
          <div>
            <a href="<?=h(cms_link(['editar'=>$path]+$filters))?>"><?=h($catalog['pages'][$path]['name'])?></a>
            <p class="cms-status">
              <span class="<?=$public?'is-on':'is-off'?>">Pública · <?=$public?'Sí':'No'?></span>
              <span class="<?=$preview?'is-on':'is-off'?>">Borrador · <?=$preview?'Sí':'No'?></span>
              <?php if ($changed||$public!==$preview): ?><strong><?=$changed?'Editada':'Cambio de visibilidad'?></strong><?php endif;?>
            </p>
          </div>
        <?php endforeach;?>
      </div>
      <?php endif; ?>
    </section>
    <?php
}
function cms_review(array $catalog,array $live,array $draft,array $head,string $stamp,bool $publish): void {
    $version=(int)$head['draft']; ?>
    <section class="panel cms-review" id="revision">
      <h2>Borrador <?=$version?></h2>
      <?php if ($live===$draft): ?>
        <p>Este borrador coincide con la versión pública. Puedes descartarlo sin publicar otra versión.</p>
      <?php else: ?>
        <ul>
          <?php foreach ($catalog['modules'] as $id=>$label):
            if ($draft['modules'][$id]===$live['modules'][$id]) continue; ?>
            <li><?=h($label)?> · <?=$draft['modules'][$id]?'Activar':'Apagar'?>
              <?php if ($draft['modules'][$id]):
                $routes=array_keys(array_filter($catalog['pages'],static fn($entry)=>$entry['module']===$id));
                if ($routes && !array_filter($routes,static fn($route)=>cms_active($route,$catalog,$draft))): ?>
                  <p class="notice">La sección quedará activa, pero ninguna de sus páginas estará visible.
                    <a href="<?=h(cms_link(['editar'=>$routes[0]]+cms_filters()))?>">Revisar página y requisitos</a></p>
                <?php endif;endif; ?>
            </li>
          <?php endforeach; foreach ($catalog['pages'] as $path=>$entry):
            $was=$live['pages'][$path];$now=$draft['pages'][$path];
            if ($was===$now) continue; ?>
            <li><strong><?=h($entry['name'])?></strong>
              <?php if ($was['on']!==$now['on']): ?> · <?=$now['on']?'Activar':'Apagar'?><?php endif;?>
              <?php foreach ($entry['fields'] as $key=>$default):
                $old=$was['fields'][$key];$new=$now['fields'][$key];
                if ($old===$new) continue; ?>
                <p><?=$key==='title'?'Título':'Introducción'?> · <del><?=h($old)?></del> → <ins><?=h($new)?></ins></p>
              <?php endforeach;?>
            </li>
          <?php endforeach;?>
        </ul>
        <?php if ($publish): ?>
          <?=cms_begin('publish',$stamp)?>
            <p>Se publicarán todos los cambios del equipo en una nueva versión.</p>
            <button>Publicar borrador <?=$version?></button>
          </form>
        <?php endif; ?>
      <?php endif; ?>
      <?php if ($publish): ?>
        <?=cms_begin('discard',$stamp)?>
          <label><input type="checkbox" name="confirmar" value="<?=$version?>" required> Confirmo que quiero descartar el borrador <?=$version?> de todo el equipo.</label>
          <p class="muted">La versión pública <?=(int)$head['published']?>, el historial de publicaciones y las noticias se conservarán.</p>
          <button class="cms-discard">Descartar borrador <?=$version?></button>
        </form>
      <?php else: ?>
        <p class="muted">Un administrador o publicador puede publicar o descartar el borrador compartido.</p>
      <?php endif; ?>
    </section>
    <?php
}
function cms_admin(): void {
    global $user;
    if (!cms_staff()) abort_http(403);
    $catalog=cms_catalog();
    $filters=cms_filters();
    $edit=in_array($user['role'],['admin','editor'],true);
    $publish=in_array($user['role'],['admin','publicador'],true);
    if ($_SERVER['REQUEST_METHOD']==='POST') {
        $action=$_POST['action']??'';
        if (!is_string($action)) abort_http(400);
        if ($action==='preview') {
            $mode=$_POST['mode']??'';
            if (!in_array($mode,['draft','all','off'],true)) abort_http(400);
            if ($mode==='off') { unset($_SESSION['cms_preview']);redirect_to(cms_link($filters)); }
            $_SESSION['cms_preview']=$mode;
            $path=$_POST['path']??'/';
            redirect_to(is_string($path) && isset($catalog['pages'][$path])?$path:'/');
        }
        cms_mutate($catalog,$action);
        redirect_to(cms_link($filters));
    }
    $head=cms_head();$stamp=cms_stamp($head);
    $live=cms_comparable($catalog,cms_snapshot((int)$head['published'],$catalog));
    $pending=$head['draft']!==$head['published'];
    $draft=$pending?cms_comparable($catalog,cms_snapshot((int)$head['draft'],$catalog)):$live;
    $history=max(1,(int)($_GET['historial']??1));
    $total=(int)q("SELECT COUNT(*) FROM cms_versions WHERE kind='publicada'")->fetchColumn();
    $last=max(1,(int)ceil($total/20));$history=min($history,$last);$offset=20*($history-1);
    $selected=$_GET['editar']??'';
    if (!is_string($selected) || ($selected!==''&&!isset($catalog['pages'][$selected]))) abort_http(404);
    ?>
    <section class="panel">
      <h2>Versión pública <?= (int)$head['published'] ?></h2>
      <p><?=$pending?'Borrador '.(int)$head['draft'].' compartido por el equipo.':'Sin cambios pendientes.'?> Guardar un borrador permite probar cambios en privado.</p>
      <?php if(cms_preview()!==''): ?><p class="notice">Tu sesión está en vista privada. Usa una ventana de incógnito para comparar con el sitio público.</p><?php endif; ?>
      <?=cms_begin('preview',$stamp)?>
      <input type="hidden" name="path" value="<?=h($selected?:'/')?>">
      <div class="row">
        <?php if (!$selected||cms_active($selected,$catalog,$draft)): ?><button name="mode" value="draft">Ver borrador</button><?php endif;?>
        <button name="mode" value="all" class="secondary">Explorar también las secciones apagadas</button>
        <?php if(cms_preview()!==''):?><button name="mode" value="off" class="secondary">Salir de vista privada</button><?php endif; ?>
      </div></form>
      <nav class="row" aria-label="Contenido">
        <?php if ($pending): ?><a href="<?=h(cms_link($filters))?>#revision">Revisar borrador</a><?php endif; ?>
        <a href="<?=h(cms_link($filters))?>#secciones">Secciones</a>
        <a href="<?=h(cms_link($filters))?>#paginas">Filtrar páginas</a>
        <a href="<?=h(cms_link($filters))?>#historial">Historial</a>
      </nav>
    </section>
    <?php if ($selected!==''):
        $entry=$catalog['pages'][$selected];$page=$draft['pages'][$selected]??[];
        $module=$entry['module']; ?>
      <p><a href="<?=h(cms_link($filters))?>#paginas">← Volver al catálogo</a></p>
      <section class="panel"><h2><?=h($entry['name'])?></h2><p class="muted"><?=h($selected)?></p>
      <?php if ($module!==''&&empty($draft['modules'][$module])): ?>
        <p>La sección está apagada. Actívala desde <a href="<?=h(cms_link($filters))?>#secciones">Secciones</a> para mostrar esta página.</p>
      <?php elseif (!empty($page['on'])&&!cms_active($selected,$catalog,$draft)): ?>
        <p class="notice">La página está activa y faltan otras páginas necesarias para mostrarla. Revisa <a href="<?=h(cms_link($filters))?>#secciones">Secciones</a>.</p>
      <?php endif;?>
      <?=cms_begin('page',$stamp)?>
      <input type="hidden" name="path" value="<?=h($selected)?>">
      <?php if (!in_array($selected,CMS_FIXED,true)): ?>
      <label><input type="checkbox" name="on" <?=!empty($page['on'])?'checked':''?> <?=$edit?'':'disabled'?>> Página activa</label>
      <?php endif;foreach ($entry['fields'] as $key=>$default): ?>
      <label><?=$key==='title'?'Título':'Introducción'?>
      <textarea rows="<?=$key==='title'?2:5?>" name="<?=h($key)?>" maxlength="<?=$key==='title'?125:480?>" required <?=$edit?'':'readonly'?>><?=h($page['fields'][$key]??$default)?></textarea>
      </label><p class="muted">Texto público actual · <?=h($live['pages'][$selected]['fields'][$key]??$default)?></p>
      <?php endforeach;if ($edit):?><button>Guardar en borrador</button><?php endif;?>
      </form></section>
    <?php return;endif; ?>
    <?php if ($pending) cms_review($catalog,$live,$draft,$head,$stamp,$publish); ?>
    <section class="panel" id="secciones"><h2>Secciones</h2>
    <p>Las secciones y páginas nuevas empiezan apagadas. Marca lo que quieres mostrar y guarda el borrador antes de revisar cada página.</p>
    <?=cms_begin('modules',$stamp)?><div class="cms-modules">
    <?php foreach ($catalog['modules'] as $id=>$label): ?>
        <div class="cms-module">
          <label><input type="checkbox" name="modules[]" value="<?=h($id)?>" <?=!empty($draft['modules'][$id])?'checked':''?> <?=$edit?'':'disabled'?>> <?=h($label)?> <span class="muted"><?=!empty($live['modules'][$id])?'Activa':'Apagada'?> en el sitio público</span></label>
          <?php cms_channel_help($id); ?>
        </div>
    <?php endforeach;?></div>
    <?php if ($edit):?><button>Guardar secciones en borrador</button><?php endif;?></form></section>
    <?php cms_page_list($catalog,$live,$draft,$filters,$pending); ?>
    <section class="panel" id="historial"><h2>Historial de publicación</h2>
      <p>Aquí se muestran solo las versiones publicadas. Un borrador descartado se registra en Actividad.</p>
      <p>Restaurar publica otra vez los textos y estados de una versión. Los archivos y el diseño se administran desde el repositorio.</p>
      <?php foreach (q("SELECT id,created_at,summary FROM cms_versions WHERE kind='publicada' ORDER BY id DESC LIMIT 20 OFFSET ".$offset)->fetchAll() as $row): ?>
      <div class="row"><p><strong>Versión <?= (int)$row['id']?></strong> · <?=h($row['summary'])?> · <?=h($row['created_at'])?> UTC</p>
      <?php if($publish&&(int)$row['id']!==(int)$head['published']): ?>
      <?=cms_begin('rollback',$stamp)?><input type="hidden" name="version" value="<?=(int)$row['id']?>">
      <label><input type="checkbox" required> Restaurar el sitio público y conservar cualquier borrador pendiente</label>
      <button class="secondary">Restaurar versión <?=(int)$row['id']?></button></form>
      <?php endif;?></div>
      <?php endforeach; ?>
      <?php if($last>1):?><nav class="row" aria-label="Historial">
      <?php if($history>1):?><a href="<?=h(cms_link($filters+['historial'=>$history-1]))?>#historial">Más recientes</a><?php endif;?>
      <span><?=$history?> de <?=$last?></span>
      <?php if($history<$last):?><a href="<?=h(cms_link($filters+['historial'=>$history+1]))?>#historial">Más antiguas</a><?php endif;?>
      </nav><?php endif;?>
    </section>
    <?php
}
