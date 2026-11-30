<script setup>
import { onMounted, ref } from "vue";
import { api } from "@/api";
import { fecha, roles, usd } from "@/formato";

const cuentas = ref([]);
const agentes = ref([]);
const eventos = ref([]);
const ocupado = ref(false);
const error = ref("");
const mensaje = ref("");
const acciones = {
  cuenta_registrada: "Registro recibido",
  cuenta_aprobada: "Cuenta aprobada",
  cuenta_aprobada_robot: "Cuenta aprobada por robot",
  cuenta_rechazada: "Cuenta rechazada",
  clave_rotada: "Clave de API rotada",
  agente_publicado: "Agente enviado a revisión",
  agente_aprobado: "Agente aprobado",
  agente_rechazado: "Agente rechazado",
};

async function cargar() {
  ocupado.value = true;
  error.value = "";
  try {
    const [solicitudes, publicaciones, bitacora] = await Promise.all([
      api("/admin/cuentas"), api("/admin/agentes"), api("/admin/eventos"),
    ]);
    cuentas.value = solicitudes.cuentas;
    agentes.value = publicaciones.agentes;
    eventos.value = bitacora.eventos;
  } catch (e) {
    error.value = e.message;
  } finally {
    ocupado.value = false;
  }
}

async function decidir(recurso, id, aceptar) {
  ocupado.value = true;
  error.value = mensaje.value = "";
  try {
    await api("/admin/" + recurso + "/" + id + "/decision", { metodo: "POST", cuerpo: { aceptar } });
    mensaje.value = aceptar ? "Solicitud aprobada." : "Solicitud rechazada.";
    await cargar();
  } catch (e) {
    error.value = e.message;
  } finally {
    ocupado.value = false;
  }
}

onMounted(cargar);
</script>

<template>
  <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-3">
    <h1 class="h2 fw-bold mb-0">Administración</h1>
    <button class="btn btn-outline-primary" :disabled="ocupado" @click="cargar">Actualizar solicitudes</button>
  </div>
  <p v-if="error" class="alert alert-danger" role="alert">{{ error }}</p>
  <p v-if="mensaje" class="alert alert-success" role="status">{{ mensaje }}</p>

  <div class="row g-3">
    <div class="col-xl-6">
      <section class="superficie h-100">
        <h2 class="h5 fw-bold">Solicitudes de cuenta</h2>
        <p v-if="!cuentas.length" class="dato mb-0">{{ ocupado ? "Cargando…" : "No hay cuentas pendientes." }}</p>
        <ul v-else class="list-group list-group-flush">
          <li v-for="cuenta in cuentas" :key="cuenta.id" class="list-group-item px-0 py-3">
            <strong>{{ cuenta.nombre }}</strong>
            <div class="small dato">{{ cuenta.email }} · {{ roles[cuenta.rol] }} · {{ fecha(cuenta.creado_en) }}</div>
            <div class="small dato">{{ cuenta.correo_confirmado ? "Correo confirmado" : "Pendiente de confirmar correo" }}</div>
            <p class="mt-2 mb-2 respuesta">{{ cuenta.presentacion || "Sin presentación." }}</p>
            <div class="d-flex gap-2">
              <button class="btn btn-sm btn-primary" :disabled="ocupado || !cuenta.correo_confirmado" @click="decidir('cuentas', cuenta.id, true)">Aprobar<span class="visually-hidden"> {{ cuenta.nombre }}</span></button>
              <button class="btn btn-sm btn-outline-danger" :disabled="ocupado" @click="decidir('cuentas', cuenta.id, false)">Rechazar<span class="visually-hidden"> {{ cuenta.nombre }}</span></button>
            </div>
          </li>
        </ul>
      </section>
    </div>
    <div class="col-xl-6">
      <section class="superficie h-100">
        <h2 class="h5 fw-bold">Publicaciones por revisar</h2>
        <p v-if="!agentes.length" class="dato mb-0">{{ ocupado ? "Cargando…" : "No hay publicaciones pendientes." }}</p>
        <ul v-else class="list-group list-group-flush">
          <li v-for="agente in agentes" :key="agente.id" class="list-group-item px-0 py-3">
            <strong>{{ agente.nombre }}</strong>
            <div class="small dato">{{ agente.autor }} · {{ agente.categoria }} · {{ usd(agente.precio_centavos) }}</div>
            <p class="mt-2 mb-1 respuesta">{{ agente.descripcion }}</p>
            <p class="small dato mb-2"><code>{{ agente.modelo }}</code> · <code>{{ agente.endpoint_prueba }}</code></p>
            <div class="d-flex gap-2">
              <button class="btn btn-sm btn-primary" :disabled="ocupado" @click="decidir('agentes', agente.id, true)">Aprobar<span class="visually-hidden"> {{ agente.nombre }}</span></button>
              <button class="btn btn-sm btn-outline-danger" :disabled="ocupado" @click="decidir('agentes', agente.id, false)">Rechazar<span class="visually-hidden"> {{ agente.nombre }}</span></button>
            </div>
          </li>
        </ul>
      </section>
    </div>
  </div>

  <section class="superficie table-responsive mt-3">
    <h2 class="h5 fw-bold">Actividad reciente</h2>
    <p v-if="!eventos.length" class="dato mb-0">Aquí se registrarán las decisiones y cambios de credenciales.</p>
    <table v-else class="table align-middle mb-0">
      <caption class="visually-hidden">Actividad de administración y acceso</caption>
      <thead><tr><th>Fecha</th><th>Acción</th><th>Recurso</th><th>Actor</th></tr></thead>
      <tbody>
        <tr v-for="evento in eventos" :key="evento.id">
          <td>{{ fecha(evento.creado_en) }}</td>
          <td>{{ acciones[evento.accion] }}</td>
          <td>#{{ evento.recurso_id }}</td>
          <td>{{ evento.actor || "Robot" }}</td>
        </tr>
      </tbody>
    </table>
  </section>
</template>
