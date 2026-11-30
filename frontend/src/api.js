let csrfToken;

export class ErrorApi extends Error {
  constructor(mensaje, estado) {
    super(mensaje);
    this.estado = estado;
  }
}

export async function api(ruta, { metodo = "GET", cuerpo, clave, operacion } = {}) {
  const headers = { Accept: "application/json" };
  const opciones = { method: metodo, headers, credentials: clave ? "omit" : "same-origin" };
  if (clave) headers.Authorization = "Bearer " + clave;
  if (operacion) headers["Idempotency-Key"] = operacion;
  if (metodo !== "GET") {
    headers["Content-Type"] = "application/json";
    if (!clave && csrfToken) headers["X-CSRF-Token"] = csrfToken;
    opciones.body = JSON.stringify(cuerpo ?? {});
  }
  const respuesta = await fetch("/api" + ruta, opciones);
  const datos = await respuesta.json().catch(() => ({}));
  if (!respuesta.ok) throw new ErrorApi(datos.error || "La petición falló (" + respuesta.status + ").", respuesta.status);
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
