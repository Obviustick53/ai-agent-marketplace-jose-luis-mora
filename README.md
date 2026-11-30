# AI Agent Marketplace - Jose Luis Mora

Aplicación de Seguridad en Software para publicar agentes de IA, ejecutarlos con créditos ficticios y programar invocaciones. El proyecto conserva la interfaz Vue y Bootstrap servida por nginx, Flask con Gunicorn, MySQL 8.4, los robots C++, Mailpit y el simulador de OpenRouter.

## Arranque local

Necesitas Docker Desktop o Docker Engine con Compose v2, y Python 3 para generar la configuración local. Ejecuta estos comandos desde la carpeta que contiene `docker-compose.yml`.

```bash
python scripts/configurar.py
docker compose up --build -d
docker compose ps -a
```

- [Aplicación](http://127.0.0.1:8080)
- [Mailpit para el equipo evaluador](http://mailpit.localhost:8025) con el usuario `operador` y `MAILPIT_PASSWORD` del archivo local.

El primer comando genera `.env` con secretos propios de la instalación o completa las credenciales nuevas si ya existe. El servicio `seed` instala y migra las tablas con el usuario local de instalación, prepara el usuario de operación y carga las cuentas y agentes. Cuando termine, aparecerá con estado `Exited (0)`. Si un puerto está ocupado, cambia `WEB_PORT` o `MAILPIT_PORT` en `.env` y vuelve a ejecutar Compose. Usa el nombre `mailpit.localhost` para el buzón.

| Rol | Correos de demostración | Contraseña |
| --- | --- | --- |
| Administración | `admin@marketplace.test`, `admin2@marketplace.test` | `ADMIN_PASSWORD` |
| Desarrollador | `dev1@marketplace.test`, `dev2@marketplace.test` | `SEED_PASSWORD` |
| Empresa | `empresa1@marketplace.test`, `empresa2@marketplace.test` | `SEED_PASSWORD` |

Las contraseñas se consultan en el `.env` local. Cada empresa comienza con USD 40 y cada desarrollador con USD 25 ficticios. Para ensayar la revisión manual de `pendiente@marketplace.test`, abre su enlace de confirmación en Mailpit y usa `SEED_PASSWORD`. Si el enlace venció, solicita otro desde el formulario de confirmación.

## Recorrido de verificación

1. Ingresa como empresa y consulta **Mi cuenta** para obtener su código de referido. En otra sesión registra una cuenta ficticia con ese código y una presentación breve. Abre en Mailpit el enlace de confirmación para esa cuenta y confirma con la contraseña del registro. Apruébala desde **Administración** y comprueba el abono de USD 5 en el monedero del referidor. Para probar el robot, confirma otra cuenta con una presentación de al menos 24 caracteres y un nombre de al menos 3. El robot revisa los perfiles completos con correo confirmado cada minuto.
2. Ingresa como desarrollador y envía una publicación desde **Mis agentes**. Elige un modelo simulado y una ruta de prueba. Aprueba la publicación desde **Administración** y búscala en el **Catálogo**. El catálogo inicial incluye *Eco de mensajes*, *Resumen de texto* y *Respuesta pausada*.
3. Ingresa como empresa o desarrollador, abre **Mi cuenta**, confirma tu contraseña y selecciona **Emitir clave**. Copia la clave al formulario de un agente y escribe un prompt ficticio. En **Ejecuciones**, comprueba el cargo y el resultado. El saldo se reserva al enviar la solicitud, se cobra al completarse y vuelve a estar disponible si falla o vence la espera.
4. Crea una programación recurrente de 10 segundos y revisa su resultado. Pásala a pausa para detener nuevos disparos. Crea otra por umbral y transfiere créditos para cruzarlo. Una condición vuelve a dispararse después de que el saldo retorna al umbral o por debajo y luego lo supera.
5. Transfiere créditos desde **Créditos** a la otra cuenta de empresa. Comprueba el débito y el abono desde ambos monederos.

Para comprobar la recuperación en una copia local de pruebas, detén `mock-api` y solicita una ejecución de **Eco de mensajes**. Comprueba que la ejecución termina como fallida y que el saldo reservado vuelve a estar disponible. Reinicia `mock-api` para continuar.

## Actualizar una instalación previa

Respalda la base y conserva `MYSQL_ROOT_PASSWORD`, `MYSQL_DATABASE` y las claves de sesión y cifrado del correo de la instalación. Ejecuta estos comandos con el mismo proyecto y su volumen existente.

```bash
python scripts/configurar.py
docker compose stop web backend worker worker-ejecucion worker-correo worker-aprobacion
docker compose up --build -d
docker compose ps -a
```

`seed` aplica las migraciones y configura `marketplace_operacion` con `MYSQL_APP_PASSWORD`. La cuenta MySQL anterior se identifica por `MYSQL_USER` del archivo previo. Se bloquean esa identidad y el acceso remoto heredado de `root` en la instancia de Marketplace. El administrador de la instalación conserva `root@localhost` mediante el socket.

Los enlaces de confirmación son necesarios para las solicitudes pendientes. Solicita un nuevo enlace con el correo y la contraseña que usaste en el registro. Las claves de API previas al cambio se invalidan. Emite una nueva en **Mi cuenta** y actualiza el valor que usan tus integraciones. Puedes revocarla desde el mismo panel. Para rotar `MYSQL_APP_PASSWORD`, actualiza el archivo local, detén la aplicación y sus robots, ejecuta `docker compose up --force-recreate --build -d` y comprueba el estado de `seed` y `backend`.

## Acceso de red mediante TLS

El perfil académico publica Marketplace y el acceso de operador a Mailpit en loopback. Para acceso de red, configura un proxy HTTPS con un certificado válido para el nombre de Marketplace, redirige HTTP a HTTPS y reenvía el host público a nginx. Mantén el upstream privado. Configura `MARKETPLACE_ORIGEN=https://<host-publico>` y `COOKIE_SECURA=1`. Al verificar `GET /api/auth/yo`, la sesión debe tener `Secure`, `HttpOnly` y `SameSite=Lax`. Conserva Mailpit en loopback. Si el proxy TLS agrega una capa de reenvío, configura en nginx la interpretación del origen únicamente desde la dirección de ese proxy de confianza.

## API de ejecución

La ruta principal es `POST /api/v1/agentes/<id>/ejecutar`. El endpoint de prueba de cada ficha es un alias funcional que aplica la misma autenticación y el mismo precio. En ambos casos envía `Authorization: Bearer <clave>` y un cuerpo JSON de la forma `{"prompt":"Texto ficticio"}`. La creación responde con estado HTTP 202 y un encabezado `Location` para obtener el resultado con la misma clave. Conserva un `Idempotency-Key` por solicitud lógica para reintentar sin duplicar una ejecución, transferencia o programación.

## Organización

| Ruta | Contenido |
| --- | --- |
| `frontend/src` | Catálogo, formularios y paneles por rol |
| `backend/app` | Rutas, validación, autorización y servicios de negocio |
| `database/init` | Esquema idempotente instalado por el servicio seed |
| `worker/src` | Robot C++ usado con frecuencias independientes |
| `mock-api` | Servicio de modelos para datos y respuestas ficticias |
| `scripts` | Configuración, verificación y empaquetado |

La URL del proveedor se configura únicamente en el servidor. El arranque académico utiliza el simulador y Mailpit en el equipo local. El [modelo de amenazas y las decisiones de seguridad](SEGURIDAD.md) documentan las fronteras de confianza, los controles y el tratamiento de fallos.

## Entrega

Consulta los datos del grupo y la versión en [ENTREGA.md](ENTREGA.md). Para generar una copia ZIP del código fuente, usa el identificador del grupo.

```bash
python scripts/empaquetar.py --grupo grupo-jose-luis-mora
```

El script escribe el ZIP y un archivo `.sha256` en `entregas/`. El `.env`, los metadatos de Git, las dependencias instaladas y los compilados quedan excluidos. La [guía para el equipo auditor](GUIA_AUDITOR.md) describe cómo levantar la misma versión.
