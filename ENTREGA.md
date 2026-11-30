# Ficha de entrega

- **Nombre del grupo** — Grupo Jose Luis Mora.
- **Integrantes** — Jose Luis Mora Serrano.
- **Caso** — AI Agent Marketplace.
- **Fecha límite actualizada** — 3 de diciembre de 2026.
- **Versión auditada** — `v1.0.2`. La revisión local de remediación parte de esta versión.

## Arranque

```bash
python scripts/configurar.py
docker compose up --build -d
```

Abre [Marketplace](http://127.0.0.1:8080) y [Mailpit](http://mailpit.localhost:8025). El equipo evaluador accede al buzón con el usuario `operador` y `MAILPIT_PASSWORD`. Emite la clave de API desde **Mi cuenta** después de ingresar y confirmar la contraseña. Consulta el [README](README.md) y la [guía de revisión](GUIA_AUDITOR.md).

## Cuentas de prueba

| Rol | Correo | Contraseña en `.env` | Datos |
| --- | --- | --- | --- |
| Administración | `admin@marketplace.test` | `ADMIN_PASSWORD` | Revisión de cuentas y publicaciones |
| Administración | `admin2@marketplace.test` | `ADMIN_PASSWORD` | Segunda cuenta de revisión |
| Desarrollador | `dev1@marketplace.test` | `SEED_PASSWORD` | USD 25 y agentes de ejemplo |
| Desarrollador | `dev2@marketplace.test` | `SEED_PASSWORD` | USD 25 para publicar y ejecutar |
| Empresa | `empresa1@marketplace.test` | `SEED_PASSWORD` | USD 40 y código de referido |
| Empresa | `empresa2@marketplace.test` | `SEED_PASSWORD` | USD 40 y código de referido |
| Empresa pendiente | `pendiente@marketplace.test` | `SEED_PASSWORD` | Confirmación de correo y revisión manual |

## Estado de los módulos

| Módulo | Estado | Recorrido |
| --- | --- | --- |
| Registro y verificación | Completo | Confirmación de correo, aprobación manual y automática, rechazo y crédito por referido |
| Catálogo de agentes | Completo | Envío, aprobación, rechazo, búsqueda y endpoint de prueba |
| Ejecución de agentes | Completo | Clave emitida desde la cuenta, simulador, reserva y cargo, resultado e historial |
| Ejecuciones programadas | Completo | Ciclo recurrente y por saldo, pausa y reactivación |
| Transferencias | Completo | Débito, abono, conciliación en ambos historiales e idempotencia |

## Alcance de la demostración

El saldo es ficticio. La integración de modelos se valida contra el simulador compatible con OpenRouter y el correo llega a Mailpit. Los servicios web y correo se exponen en la interfaz local.
