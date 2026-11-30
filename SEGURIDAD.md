# Diseño de seguridad de AI Agent Marketplace

## Flujos y fronteras de confianza

```mermaid
flowchart LR
  subgraph Equipo["Equipo revisor"]
    Navegador["Navegador Vue"]
    Cliente["Cliente de API"]
    CorreoUI["Buzón de pruebas"]
  end
  subgraph Red["Red privada de Docker Compose"]
    Ingreso["nginx"]
    API["API Flask"]
    BD[("MySQL")]
    Workers["Robots C++"]
    Mail["Mailpit"]
  end
  subgraph Proveedor["Servicio de modelos"]
    Modelo["Simulador local compatible con OpenRouter"]
  end

  Navegador -->|"Cookie de sesión y token CSRF"| Ingreso
  Cliente -->|"Clave de API y prompt"| Ingreso
  Ingreso -->|"Rutas públicas"| API
  API <-->|"Identidad, saldos, perfiles y operaciones"| BD
  Workers -->|"Token interno y tarea"| API
  API -->|"Confirmación y avisos"| Mail
  CorreoUI -->|"Host del buzón y autenticación de operador"| Ingreso
  Ingreso -->|"Acceso al buzón sin cookie de Marketplace"| Mail
  API <-->|"Prompt, modelo y resultado"| Modelo
```

Aplicamos las cuatro preguntas de Shostack al registro, al cobro y al despacho. Las fronteras principales son el cliente frente a nginx, nginx y los robots frente a Flask, y el acceso a la persistencia, al correo y al proveedor desde Flask.

## Amenazas y mitigaciones

| Prioridad | STRIDE | Riesgo | Mitigación | Enfoque |
| --- | --- | --- | --- | --- |
| Alta | Elevación de privilegios | Una cuenta solicita acciones administrativas o consulta el resultado de otra cuenta. | Flask verifica rol y titularidad en cada operación. El registro público usa roles permitidos y la sesión se verifica del lado del servidor. | Diseño |
| Alta | Manipulación | Dos ejecuciones o transferencias concurrentes consumen el mismo saldo. | Centavos enteros, monederos con bloqueo de filas ordenado, reserva de saldo y restricciones de unicidad. La liquidación y su movimiento se confirman juntos. | Diseño |
| Alta | Suplantación | Una credencial filtrada se usa para actuar en nombre de otra cuenta. | Hash scrypt con sal para contraseñas, huella SHA-256 para claves aleatorias y sesiones con expiración y revocación. La rotación invalida la clave anterior. | Control |
| Alta | Divulgación de información | Claves, identificadores de sesión o datos privados se exponen en respuestas o en el correo. | Claves completas solo al emitirlas en una sesión reautenticada. Confirmaciones en una cola cifrada con Fernet, acceso de operador al buzón por host propio y omisión de cookies en el proxy. | Control |
| Media | Repudio | Una aprobación o un cargo carece de un registro atribuible. | Eventos con actor, recurso y fecha. El historial relaciona el cargo con la ejecución y la decisión con el administrador o robot. | Control |
| Media | Denegación de servicio | Un proveedor lento bloquea el despacho o deja crédito reservado indefinidamente. | Cupos por cuenta y globales para los pendientes y las programaciones activas. Despacho y procesamiento independientes, vencimiento en cola y recuperación de ejecuciones interrumpidas. | Diseño y control |

## Decisiones y verificación

- La solicitud de ejecución verifica cupo y reserva saldo disponible en una transacción. Si el proveedor completa la ejecución, se liquida el cargo una sola vez. Si falla o vence en cola o durante el reclamo, la transición terminal y la liberación de la reserva se confirman juntas.
- Cada programación recurrente avanza al siguiente período futuro. Una programación por saldo dispara una vez al superar el umbral y se rearma cuando una evaluación observa saldo igual o inferior al umbral.
- El proveedor se elige en la configuración del servidor. Los endpoints de prueba se forman con rutas locales. Los prompts se envían como texto al modelo y se borran de cada ejecución después de liquidarla. La programación conserva su prompt para usos futuros.
- La ejecución iniciada desde la web exige que la titularidad de la clave coincida con la sesión. La API de integración sigue autenticando con la clave. Cuando cambia una sesión, las pestañas abiertas vuelven a verificar el usuario y las solicitudes pendientes requieren una nueva acción.
- La confirmación de correo exige un enlace de un solo uso y la contraseña. La activación y el abono de referido quedan sujetos a esa confirmación. Si SMTP falla, la cola reintenta el mensaje cifrado. La sesión autenticada y la revalidación de contraseña protegen la emisión y revocación de claves.
- El backend usa permisos DML por tabla. El instalador migra el esquema y aprovisiona esos permisos por el socket de MySQL.

Estas decisiones cubren gestión de identidades y permisos (PR.AA), protección de datos (PR.DS) y generación de registros para seguimiento (PR.PS-04). [NIST CSF 2.0](https://doi.org/10.6028/NIST.CSWP.29)

Los controles de navegador siguen las recomendaciones de cookies y CSRF de Flask. La verificación de saldo se apoya en las lecturas bloqueantes de InnoDB. [Flask](https://flask.palletsprojects.com/en/stable/web-security/) · [MySQL 8.4](https://dev.mysql.com/doc/refman/8.4/en/innodb-locking-reads.html)

**Unidad 3.** Adam Shostack, *Threat Modeling. Designing for Security* (2014). Dan Bergh Johnsson, Daniel Deogun y Daniel Sawano, *Secure by Design*, capítulo 1.
