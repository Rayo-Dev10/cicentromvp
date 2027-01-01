<?php
declare(strict_types=1);
namespace CICentro\Tienda;

/**
 * Contrato para Checkout Web de Wompi Colombia. Este archivo no registra rutas.
 * Una lista de cotización no es una orden. Antes de implementar el adaptador,
 * el servidor debe fijar precios, impuestos, envío, vigencia y una referencia
 * única por intento sobre una orden aceptada. Jamás usar importes del navegador.
 * https://docs.wompi.co/docs/colombia/widget-checkout-web/
 * https://docs.wompi.co/docs/colombia/eventos/
 */
final readonly class OrdenAprobada {
    public function __construct(public string $referencia,public int $centavosCOP){
        if (!preg_match('/\ACI-[A-Z0-9-]{8,48}\z/D',$referencia) || $centavosCOP<=0)
            throw new \InvalidArgumentException('Revisa la referencia y el importe aprobado.');
    }
    /** Datos incompletos por diseño, sin llaves, firma, tokens ni URL de acción. */
    public function importes(): array {
        return ['reference'=>$this->referencia,'currency'=>'COP','amount-in-cents'=>$this->centavosCOP];
    }
}
interface Pasarela {
    public function disponible(): bool;
    public function iniciar(OrdenAprobada $orden): string;
    // Un adaptador futuro debe validar el evento original, ambiente, integridad,
    // referencia, moneda e importe, consultar al proveedor y deduplicar en BD.
    // Una página de retorno no es evidencia de pago.
    public function recibirEvento(#[\SensitiveParameter] string $cuerpo): void;
}
final class WompiDesconectada implements Pasarela {
    public function disponible(): bool { return false; }
    public function iniciar(OrdenAprobada $orden): never {
        throw new \LogicException('Los pagos de la tienda están deshabilitados.');
    }
    public function recibirEvento(#[\SensitiveParameter] string $cuerpo): never {
        throw new \LogicException('La tienda no acepta avisos de pago.');
    }
}
