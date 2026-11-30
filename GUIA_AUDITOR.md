# Guía para revisar AI Agent Marketplace

## 1. Prepara la copia de revisión

Si recibiste un ZIP, compara su SHA-256 con la huella de la entrega y descomprímelo en una carpeta propia. En Windows puedes calcularla con `Get-FileHash -Algorithm SHA256`. Si recibiste acceso a Git, usa la versión indicada en la ficha de entrega.

## 2. Inicia la aplicación

Genera la configuración y levanta los servicios desde la carpeta que contiene `docker-compose.yml`.

```bash
python scripts/configurar.py
docker compose up --build -d
docker compose ps -a
```

Abre [Marketplace](http://127.0.0.1:8080) y [Mailpit](http://127.0.0.1:8025). Las cuentas están en [ENTREGA.md](ENTREGA.md) y sus contraseñas de demostración en tu `.env` local. Si cambias los puertos en `.env`, usa los valores correspondientes.

## 3. Recorre los módulos

- **Cuentas y referidos.** Registra perfiles ficticios para aprobación manual, rechazo y aprobación por el robot. Comprueba los correos y el abono del referido desde el monedero.
- **Catálogo.** Publica como desarrollador. Confirma que la ficha aparece en el catálogo después de la aprobación administrativa.
- **Ejecuciones.** Abre una ficha, pega la clave de API del buzón y envía un prompt ficticio. Comprueba el resultado y el cargo en el historial. La ficha muestra la URL de prueba.
- **Programaciones.** Configura una recurrente y una por saldo. Revisa sus resultados y pausa los disparos cuando termines.
- **Transferencias.** Envía un monto a una segunda cuenta y verifica el libro de movimientos de ambas.

Para repetir el recorrido automatizado, ejecuta `python scripts/verificar.py`. Esa prueba crea sus propias cuentas y publicaciones ficticias. El [README](README.md) incluye los pasos para repetir cada flujo a mano.

## 4. Diagnóstico

| Situación | Qué revisar |
| --- | --- |
| La aplicación no responde | `docker compose ps -a` y `docker compose logs web backend` |
| La base está vacía | `docker compose logs seed db` |
| El correo no aparece | `docker compose logs worker-correo mailpit` y el destinatario en el buzón |
| La ejecución tarda | `docker compose logs worker worker-ejecucion mock-api` |
| Una cuenta sigue pendiente | La presentación, el nombre y `docker compose logs worker-aprobacion` |
| El puerto está ocupado | `WEB_PORT` y `MAILPIT_PORT` en `.env` |

Detén los servicios con `docker compose down`. Conserva la carpeta y su `.env` si quieres retomar la misma demostración. Usa datos ficticios y el simulador local durante la revisión.
