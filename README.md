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
- [Mailpit](http://127.0.0.1:8025)

El primer comando genera `.env` con secretos propios de la instalación y reutiliza el archivo si ya existe. El servicio `seed` instala el esquema y carga las cuentas y agentes. Cuando termine, aparecerá con estado `Exited (0)`. El resto de los servicios debe seguir activo. Si un puerto está ocupado, cambia `WEB_PORT` o `MAILPIT_PORT` en `.env` y vuelve a ejecutar Compose.

| Rol | Correos de demostración | Contraseña |
| --- | --- | --- |
| Administración | `admin@marketplace.test`, `admin2@marketplace.test` | `ADMIN_PASSWORD` |
| Desarrollador | `dev1@marketplace.test`, `dev2@marketplace.test` | `SEED_PASSWORD` |
| Empresa | `empresa1@marketplace.test`, `empresa2@marketplace.test` | `SEED_PASSWORD` |

Las contraseñas se consultan en el `.env` local. Cada empresa comienza con USD 40 y cada desarrollador con USD 25 ficticios. `pendiente@marketplace.test` permite ensayar la revisión manual y luego ingresar con `SEED_PASSWORD`. Las claves se envían a Mailpit. Si el buzón se vacía después de un reinicio, abre **Mi cuenta** y rota la clave para recibir otra.

## Recorrido de verificación

1. Ingresa como empresa y consulta **Mi cuenta** para obtener su código de referido. En otra sesión registra una cuenta ficticia con ese código y una presentación breve. Apruébala desde **Administración**. Revisa el correo de activación y un movimiento de USD 5 en el monedero del referidor. Para probar el robot, registra otra cuenta con una presentación de al menos 24 caracteres y un nombre de al menos 3. El robot revisa perfiles completos cada minuto.
2. Ingresa como desarrollador y envía una publicación desde **Mis agentes**. Elige un modelo simulado y una ruta de prueba. Aprueba la publicación desde **Administración** y búscala en el **Catálogo**. El catálogo inicial incluye *Eco de mensajes*, *Resumen de texto* y *Respuesta pausada*.
3. Abre un agente como empresa o desarrollador. Pega la clave de API del correo de la cuenta con la que ingresaste y escribe un prompt ficticio. En **Ejecuciones**, verifica el agente, la fecha, el cargo y el resultado. El saldo se reserva al enviar la solicitud y se cobra al completarse.
4. Crea una programación recurrente de 10 segundos y revisa su resultado. Pásala a pausa para detener nuevos disparos. Crea otra por umbral y transfiere créditos para cruzarlo. Una condición vuelve a dispararse después de que el saldo retorna al umbral o por debajo y luego lo supera.
5. Transfiere créditos desde **Créditos** a la otra cuenta de empresa. Comprueba el débito y el abono desde ambos monederos.

La verificación automatizada recorre la instalación local con cuentas, publicaciones y transferencias ficticias adicionales. Ejecútala con la aplicación y el simulador activos.

```bash
python scripts/verificar.py
```

Para ensayar el fallo de proveedor en una instancia local de pruebas, detén solo `mock-api`, ejecuta `python scripts/verificar.py --fallo-proveedor` y vuelve a iniciar ese servicio. La comprobación espera una ejecución fallida y la liberación del saldo reservado.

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
