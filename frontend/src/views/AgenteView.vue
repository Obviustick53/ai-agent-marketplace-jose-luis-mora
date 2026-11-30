<script setup>
import { onBeforeUnmount, onMounted, ref } from "vue";
import { useRoute } from "vue-router";
import { api, nuevaOperacion } from "@/api";
import { estados, negocio, usd } from "@/formato";
import { sesion } from "@/sesion";

const route = useRoute();
const agente = ref(null);
const ejecucion = ref(null);
const prompt = ref("");
const clave = ref("");
const error = ref("");
const enviando = ref(false);
const operacion = nuevaOperacion();
let timer;
let activa = true;

onBeforeUnmount(() => {
  activa = false;
  clearTimeout(timer);
});

onMounted(async () => {
  try {
    agente.value = (await api("/catalogo/" + route.params.id)).agente;
  } catch (e) {
    error.value = e.message;
  }
});

function esperarResultado(id) {
  if (!activa || !["en_cola", "ejecutando"].includes(ejecucion.value?.estado)) return;
  timer = setTimeout(async () => {
    try {
      ejecucion.value = (await api("/ejecuciones/" + id)).ejecucion;
      esperarResultado(id);
    } catch (e) {
      error.value = "La ejecución se registró. Puedes consultar su estado en el historial.";
    }
  }, 1200);
}

async function ejecutar() {
  if (enviando.value) return;
  enviando.value = true;
  error.value = "";
  clearTimeout(timer);
  ejecucion.value = null;
  const cuerpo = { prompt: prompt.value };
  try {
    const ruta = "/ejecuciones/agentes/" + agente.value.id;
    const datos = await api(ruta, {
      metodo: "POST", cuerpo, clave: clave.value.trim(), conSesion: true, operacion: operacion.clave(cuerpo),
    });
    ejecucion.value = datos.ejecucion;
    operacion.terminar();
    clave.value = "";
    esperarResultado(datos.ejecucion.id);
  } catch (e) {
    error.value = e.message;
  } finally {
    enviando.value = false;
  }
}
</script>

<template>
  <RouterLink class="d-inline-block mb-3" :to="{ name: 'catalogo' }">Volver al catálogo</RouterLink>
  <p v-if="error" class="alert alert-danger" role="alert">{{ error }}</p>
  <p v-if="!agente && !error" class="dato" role="status">Cargando agente…</p>

  <div v-if="agente" class="row g-3">
    <div class="col-lg-5">
      <section class="superficie">
        <span class="etiqueta">{{ agente.categoria }}</span>
        <h1 class="h2 fw-bold mt-3">{{ agente.nombre }}</h1>
        <p class="dato">{{ agente.descripcion }}</p>
        <dl class="mb-0">
          <dt>Publicado por</dt><dd>{{ agente.autor }}</dd>
          <dt>Modelo</dt><dd><code>{{ agente.modelo }}</code></dd>
          <dt>Precio por ejecución</dt><dd class="monto">{{ usd(agente.precio_centavos) }}</dd>
          <dt>Endpoint de prueba</dt><dd><code>POST {{ agente.endpoint_prueba }}</code></dd>
        </dl>
      </section>
    </div>
    <div class="col-lg-7">
      <section class="superficie">
        <h2 class="h4 fw-bold mb-3">Ejecutar agente</h2>
        <form v-if="negocio(sesion.usuario?.rol)" @submit.prevent="ejecutar">
          <div class="mb-3">
            <label class="form-label" for="prompt">Prompt</label>
            <textarea id="prompt" v-model="prompt" class="form-control" rows="4" maxlength="2000" required></textarea>
          </div>
          <div class="mb-3">
            <label class="form-label" for="clave">Clave de API</label>
            <input id="clave" v-model="clave" type="password" class="form-control" placeholder="mkt_…" autocomplete="off" maxlength="80" required />
            <div class="form-text">Emite o rota tu clave en <RouterLink :to="{ name: 'panel' }">Mi cuenta</RouterLink>.</div>
          </div>
          <div class="d-flex flex-wrap gap-2">
            <button class="btn btn-primary" :disabled="enviando">{{ enviando ? "Enviando…" : "Ejecutar" }}</button>
            <RouterLink class="btn btn-outline-secondary" :to="{ name: 'programaciones', query: { agente: agente.id } }">
              Programar
            </RouterLink>
          </div>
        </form>
        <RouterLink v-else-if="!sesion.usuario" class="btn btn-primary" :to="{ name: 'ingresar', query: { agente: agente.id } }">
          Ingresar para ejecutar
        </RouterLink>
        <p v-else class="dato mb-0">La ejecución está disponible para cuentas de empresa y desarrollador.</p>

        <div v-if="ejecucion" class="border-top pt-3 mt-4" role="status">
          <h3 class="h6">Ejecución #{{ ejecucion.id }} · {{ estados[ejecucion.estado] }}</h3>
          <p v-if="ejecucion.resultado" class="respuesta">{{ ejecucion.resultado }}</p>
          <RouterLink :to="{ name: 'historial' }">Ir al historial</RouterLink>
        </div>
      </section>
    </div>
  </div>
</template>
