# Ficha de entrega

- **Grupo e integrantes** — por diligenciar con los datos del equipo.
- **Caso** — AI Agent Marketplace.
- **Fecha límite actualizada** — 3 de diciembre de 2026.
- **Versión** — registrar la revisión de Git o la huella del ZIP que se comparta.

## Arranque

```bash
python scripts/configurar.py
docker compose up --build -d
```

Abre [Marketplace](http://127.0.0.1:8080) y [Mailpit](http://127.0.0.1:8025). El [README](README.md) contiene el recorrido y [GUIA_AUDITOR.md](GUIA_AUDITOR.md) explica la revisión desde una copia limpia.

## Cuentas de prueba

| Rol | Correo | Contraseña en `.env` | Datos |
| --- | --- | --- | --- |
| Administración | `admin@marketplace.test` | `ADMIN_PASSWORD` | Revisión de cuentas y publicaciones |
| Administración | `admin2@marketplace.test` | `ADMIN_PASSWORD` | Segunda cuenta de revisión |
| Desarrollador | `dev1@marketplace.test` | `SEED_PASSWORD` | USD 25 y agentes de ejemplo |
| Desarrollador | `dev2@marketplace.test` | `SEED_PASSWORD` | USD 25 para publicar y ejecutar |
| Empresa | `empresa1@marketplace.test` | `SEED_PASSWORD` | USD 40, clave y referido |
| Empresa | `empresa2@marketplace.test` | `SEED_PASSWORD` | USD 40, clave y referido |
| Empresa pendiente | `pendiente@marketplace.test` | `SEED_PASSWORD` | Perfil breve para revisión manual |

## Estado de los módulos

| Módulo | Estado | Recorrido |
| --- | --- | --- |
| Registro y verificación | Completo | Aprobación manual y automática, rechazo, código de referido, crédito y clave en Mailpit |
| Catálogo de agentes | Completo | Envío, aprobación, rechazo, búsqueda y endpoint de prueba |
| Ejecución de agentes | Completo | API key, simulador, reserva y cargo, resultado e historial |
| Ejecuciones programadas | Completo | Ciclo recurrente y por saldo, pausa y reactivación |
| Transferencias | Completo | Débito, abono, conciliación en ambos historiales e idempotencia |

## Alcance de la demostración

El saldo es ficticio. La integración de modelos se valida contra el simulador compatible con OpenRouter y el correo llega a Mailpit. Los servicios web y correo se exponen en la interfaz local.
