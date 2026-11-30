"""Monedero y libro de movimientos de crédito ficticio."""
from flask import abort

from .db import consultar, ejecutar, transaccion

SALDO_MAXIMO = 1_000_000_000_000


def monedero(cuenta_id: int, bloquear: bool = False):
    lectura = """
        SELECT cuenta_id, saldo_centavos, reservado_centavos,
               saldo_centavos - reservado_centavos AS disponible_centavos
        FROM monederos WHERE cuenta_id = %s
    """
    return consultar(lectura + (" FOR UPDATE" if bloquear else ""), (cuenta_id,), uno=True)


def movimiento(cuenta_id: int, monto: int, tipo: str, referencia: int):
    """Aplica un movimiento dentro de la transacción que bloqueó el monedero."""
    ejecutar("UPDATE monederos SET saldo_centavos = saldo_centavos + %s WHERE cuenta_id = %s", (monto, cuenta_id))
    ejecutar(
        "INSERT INTO movimientos (cuenta_id, monto_centavos, tipo, referencia) VALUES (%s, %s, %s, %s)",
        (cuenta_id, monto, tipo, referencia),
    )


def transferir(emisor_id: int, receptor_email: str, monto: int, identificador: str):
    with transaccion():
        receptor = consultar(
            """SELECT id FROM cuentas
               WHERE email = %s AND estado = 'activo' AND rol IN ('empresa', 'desarrollador')""",
            (receptor_email,), uno=True,
        )
        if receptor is None:
            abort(404, description="No se encontró una cuenta activa que pueda recibir créditos.")
        receptor_id = receptor["id"]
        if receptor_id == emisor_id:
            abort(422, description="Seleccione otra cuenta como destinataria.")
        # El orden de bloqueo es el mismo para transferencias en ambos sentidos.
        cajas = {cuenta_id: monedero(cuenta_id, bloquear=True) for cuenta_id in sorted((emisor_id, receptor_id))}
        anterior = consultar(
            "SELECT id, receptor_id, monto_centavos FROM transferencias WHERE emisor_id = %s AND identificador = %s",
            (emisor_id, identificador), uno=True,
        )
        if anterior:
            if anterior["receptor_id"] != receptor_id or anterior["monto_centavos"] != monto:
                abort(409, description="La clave de la operación ya identifica otra transferencia.")
            return anterior["id"], False
        if cajas[emisor_id]["disponible_centavos"] < monto:
            abort(409, description="El saldo disponible es insuficiente.")
        if cajas[receptor_id]["saldo_centavos"] + monto > SALDO_MAXIMO:
            abort(409, description="El destinatario alcanzaría el saldo máximo permitido.")
        transferencia_id = ejecutar(
            "INSERT INTO transferencias (emisor_id, receptor_id, monto_centavos, identificador) VALUES (%s, %s, %s, %s)",
            (emisor_id, receptor_id, monto, identificador),
        )
        movimiento(emisor_id, -monto, "envio", transferencia_id)
        movimiento(receptor_id, monto, "recepcion", transferencia_id)
        return transferencia_id, True
