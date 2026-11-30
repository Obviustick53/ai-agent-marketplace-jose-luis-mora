const moneda = new Intl.NumberFormat("es-CO", { style: "currency", currency: "USD", currencyDisplay: "code" });
const calendario = new Intl.DateTimeFormat("es-CO", { dateStyle: "medium", timeStyle: "short" });

export function usd(centavos) {
  return moneda.format(centavos / 100);
}

export function fecha(iso) {
  return iso ? calendario.format(new Date(iso)) : "—";
}

export function aCentavos(valor) {
  const limpio = String(valor).trim().replace(",", ".");
  if (!/^\d+(?:\.\d{1,2})?$/.test(limpio)) {
    throw new Error("Introduce un importe en USD con hasta dos decimales.");
  }
  const [entero, decimales = ""] = limpio.split(".");
  const resultado = Number(entero) * 100 + Number(decimales.padEnd(2, "0"));
  if (!Number.isSafeInteger(resultado)) throw new Error("El importe es demasiado alto.");
  return resultado;
}

export function negocio(rol) {
  return rol === "empresa" || rol === "desarrollador";
}

export const estados = {
  cupo_agotado: "Cupo de ejecuciones agotado",
  pendiente: "Pendiente",
  aprobado: "Aprobado",
  rechazado: "Rechazado",
  en_cola: "En cola",
  ejecutando: "Ejecutando",
  completada: "Completada",
  fallida: "Fallida",
  programada: "Programada",
  esperando_umbral: "Esperando saldo",
  saldo_insuficiente: "Saldo insuficiente",
  pausada: "Pausada",
};

export const roles = { desarrollador: "Desarrollador", empresa: "Empresa", admin: "Administración" };
