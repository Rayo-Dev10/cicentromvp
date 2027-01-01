<?php
declare(strict_types=1);

// Solo se copian a borradores privados la primera vez que se prepara el módulo.
// Los títulos, textos y enlaces de cada versión posterior pertenecen a la base.
const NEWS_ADJUSTMENT='https://www.minenergia.gov.co/es/sala-de-prensa/noticias-index/gobierno-nacional-anuncia-ajuste-en-los-precios-de-la-gasolina-y-el-acpm-a-partir-del-1-de-enero-de-2027/';
const NEWS_JAN='https://gestornormativo.creg.gov.co/gestor/entorno/docs/originales/Circular_CREG_393_2026/index.htm';
const NEWS_DEC='https://gestornormativo.creg.gov.co/gestor/entorno/docs/originales/Circular_CREG_381_2026/Circular_CREG_381_2026.pdf#page=3';
const NEWS_REFERENCES=[
    NEWS_ADJUSTMENT=>'Ministerio de Minas y Energía · Ajuste del 1 de enero',
    NEWS_JAN=>'CREG · Circular 393 de 2026 · Enero',
    NEWS_DEC=>'CREG · Circular 381 de 2026 · Diciembre (PDF)',
];
// CREG 381 de 2026 (p. 3) y 393 de 2026. Por ciudad, ACPM y gasolina,
// con los valores de diciembre y enero en pesos por galón, en ese orden.
const NEWS_RATES = [
    'Manizales'=>[[11688, 12022], [16304, 18074]],
    'Pereira'=>[[11703, 12037], [16276, 18046]],
    'Barranquilla'=>[[11291, 11610], [15964, 17724]],
    'Bogotá'=>[[11616, 11944], [16331, 18101]],
    'Bucaramanga'=>[[11364, 11686], [16089, 17850]],
    'Cali'=>[[11763, 12100], [16339, 18111]],
    'Cartagena'=>[[11256, 11574], [15921, 17679]],
    'Cúcuta'=>[[9486, 9800], [14281, 14570]],
    'Ibagué'=>[[11607, 11936], [16245, 18012]],
    'Medellín'=>[[11641, 11973], [16251, 18019]],
    'Montería'=>[[11506, 11824], [16171, 17929]],
    'Pasto'=>[[10529, 10858], [13920, 14219]],
    'Villavicencio'=>[[11716, 12044], [16431, 18201]],
];
const NEWS_SEEDS = [
    'precios-gasolina-acpm-enero-2027'=>[
        'title'=>'Gasolina y ACPM en enero de 2027. ¿Cuánto cambia el gasto de una flota?',
        'summary'=>'En Manizales, el galón de ACPM subió $334. Compare el efecto en su presupuesto con las referencias de trece ciudades.',
        'body'=><<<'NOTA'
Este 1 de enero entró en vigor el aumento anunciado por el Gobierno nacional de $1.770 por galón de gasolina corriente y de $329 por galón de ACPM (diésel). Para calcular cuánto cambia el presupuesto de una flota, conviene mirar el precio de la ciudad donde se abastece.

Los impuestos explican la mayor parte del aumento anunciado. Por cada galón, representan $1.639 del alza de la gasolina y $277 del alza del ACPM. Estas cantidades ya están incluidas en el ajuste.

## El efecto en una flota de Manizales

En Manizales, el galón de ACPM pasó de $11.688 en diciembre de 2026 a $12.022 en enero. La diferencia local fue de $334 por galón, cinco pesos más que el ajuste anunciado para el país.

Una flota que compra 1.000 galones al mes en Manizales gastaría $334.000 más en enero si pagara esos precios y mantuviera el mismo consumo.

Los valores de la CREG son referencias de mercado y pueden diferir del precio pactado con el proveedor.

Para estimar el efecto en su empresa, multiplique la diferencia entre el precio anterior y el nuevo por los galones previstos en cada punto de abastecimiento. Así podrá separar el efecto del precio de los cambios en el consumo de sus vehículos.
NOTA,
        'sources'=>NEWS_ADJUSTMENT."\n".NEWS_JAN."\n".NEWS_DEC,
        'widget'=>'precios-2027'
    ],
    'precio-o-consumo-de-combustible'=>[
        'title'=>'¿Subió el precio o aumentó el consumo?',
        'summary'=>'Con dos facturas puede separar cuánto del aumento se debe al valor por galón y cuánto a los galones que compró.',
        'body'=><<<'NOTA'
Si la factura de combustible creció, revise dos datos antes de evaluar el rendimiento de la flota. ¿Cuántos galones compró en cada mes? ¿Cuánto pagó en promedio por galón?

## Un ejemplo con dos facturas

Imagine que en diciembre compró 1.000 galones a $11.000 cada uno. En enero compró 1.100 a $11.300. El gasto pasó de $11.000.000 a $12.430.000. ¿De dónde salen los $1.430.000 adicionales?

Precio. Aplique la diferencia de $300 a los 1.100 galones de enero. El aumento del precio explica $330.000.

Volumen. Valore los 100 galones adicionales al precio de diciembre. El mayor volumen explica los otros $1.100.000.

Si almacena combustible, revise también las existencias al comienzo y al cierre del mes. Una compra para reponer inventario puede subir la factura aunque los vehículos hayan consumido lo mismo.
NOTA,
        'sources'=>"",
        'widget'=>''
    ],
];
