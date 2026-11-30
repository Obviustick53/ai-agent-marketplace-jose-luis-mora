let csrfToken;
export const SESION_INVALIDA = "marketplace:sesion-invalida";

export class ErrorApi extends Error {
  constructor(mensaje, estado) {
    super(mensaje);
    this.estado = estado;
  }
}

export async function api(ruta, { metodo = "GET", cuerpo, clave, operacion, conSesion = !clave } = {}) {
  const headers = { Accept: "application/json" };
  const opciones = { method: metodo, headers, credentials: conSesion ? "same-origin" : "omit" };
  if (clave) headers.Authorization = "Bearer " + clave;
  if (operacion) headers["Idempotency-Key"] = operacion;
  if (metodo !== "GET") {
    headers["Content-Type"] = "application/json";
    if (conSesion && csrfToken) headers["X-CSRF-Token"] = csrfToken;
    opciones.body = JSON.stringify(cuerpo ?? {});
  }
  let respuesta;
  try {
    respuesta = await fetch("/api" + ruta, opciones);
  } catch {
    throw new ErrorApi("No se pudo conectar con Marketplace. Comprueba la conexión y vuelve a intentar.", 0);
  }
  const datos = await respuesta.json().catch(() => ({}));
  if (!respuesta.ok) {
    if (conSesion && (datos.codigo === "csrf_invalido" || (respuesta.status === 401 && !clave && ruta !== "/auth/ingresar"))) {
      window.dispatchEvent(new Event(SESION_INVALIDA));
    }
    throw new ErrorApi(datos.error || "La petición falló (" + respuesta.status + ").", respuesta.status);
  }
  if (datos.csrf_token) csrfToken = datos.csrf_token;
  return datos;
}

// Conserva la identidad de la acción si se reintenta con los mismos datos.
export function nuevaOperacion() {
  let anterior = null;
  return {
    clave(cuerpo) {
      const firma = JSON.stringify(cuerpo);
      if (anterior?.firma !== firma) anterior = { firma, id: crypto.randomUUID() };
      return anterior.id;
    },
    terminar() { anterior = null; },
  };
}
