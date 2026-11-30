<script setup>
import { onMounted, ref } from "vue";
import { useRoute } from "vue-router";
import { api, nuevaOperacion } from "@/api";
import { aCentavos, estados, fecha, usd } from "@/formato";

const route = useRoute();
const agentes = ref([]);
const programas = ref([]);
const formulario = ref({ agente_id: "", tipo: "recurrente", intervalo_segundos: 3600, umbral: "10", prompt: "" });
const ocupado = ref(false);
const mensaje = ref("");
const error = ref("");
const aviso = ref("");
const operacion = nuevaOperacion();

async function cargar() {
  ocupado.value = true;
  error.value = "";
  try {
    programas.value = (await api("/programaciones")).programaciones;
  } catch (e) {
    error.value = e.message;
  } finally {
    ocupado.value = false;
  }
}

onMounted(async () => {
  ocupado.value = true;
  try {
    const [catalogo, listado] = await Promise.all([api("/catalogo"), api("/programaciones")]);
    agentes.value = catalogo.agentes;
    programas.value = listado.programaciones;
    const sugerido = Number(route.query.agente);
    if (Number.isSafeInteger(sugerido) && sugerido > 0 && !agentes.value.some((agente) => agente.id === sugerido)) {
      try {
        agentes.value.unshift((await api("/catalogo/" + sugerido)).agente);
      } catch (problema) {
        if (problema.estado !== 404) throw problema;
        aviso.value = "El agente de este enlace ya no está disponible. Puedes seleccionar otro o revisar tus programaciones.";
      }
    }
    if (agentes.value.some((agente) => agente.id === sugerido)) formulario.value.agente_id = sugerido;
  } catch (e) {
    error.value = e.message;
  } finally {
    ocupado.value = false;
  }
});

async function programar() {
  ocupado.value = true;
  mensaje.value = error.value = "";
  try {
    const { agente_id, tipo, prompt, intervalo_segundos, umbral } = formulario.value;
    const cuerpo = { agente_id, tipo, prompt };
    if (tipo === "recurrente") cuerpo.intervalo_segundos = intervalo_segundos;
    else cuerpo.umbral_centavos = aCentavos(umbral);
    const datos = await api("/programaciones", { metodo: "POST", cuerpo, operacion: operacion.clave(cuerpo) });
    operacion.terminar();
    formulario.value.prompt = "";
    mensaje.value = "Programación #" + datos.id + " creada.";
    await cargar();
  } catch (e) {
    error.value = e.message;
  } finally {
    ocupado.value = false;
  }
}

async function alternar(programa) {
  ocupado.value = true;
  mensaje.value = error.value = "";
  try {
    await api("/programaciones/" + programa.id, { metodo: "PATCH", cuerpo: { activa: !programa.activa } });
    mensaje.value = programa.activa ? "Programación pausada." : "Programación reactivada.";
    await cargar();
  } catch (e) {
    error.value = e.message;
  } finally {
    ocupado.value = false;
  }
}
</script>

<template>
  <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-3">
    <h1 class="h2 fw-bold mb-0">Programaciones</h1>
    <button class="btn btn-outline-primary" :disabled="ocupado" @click="cargar">Actualizar</button>
  </div>
  <p v-if="error" class="alert alert-danger" role="alert">{{ error }}</p>
  <p v-if="aviso" class="alert alert-warning" role="status">{{ aviso }}</p>
  <p v-if="mensaje" class="alert alert-success" role="status">{{ mensaje }}</p>

  <div class="row g-3">
    <div class="col-xl-5">
      <section class="superficie">
        <h2 class="h5 fw-bold">Programar un agente</h2>
        <form @submit.prevent="programar">
          <label for="agente" class="form-label">Agente</label>
          <select id="agente" v-model="formulario.agente_id" class="form-select mb-3" required>
            <option value="" disabled>Selecciona un agente aprobado</option>
            <option v-for="agente in agentes" :key="agente.id" :value="agente.id">{{ agente.nombre }} · {{ usd(agente.precio_centavos) }}</option>
          </select>
          <label for="tipo" class="form-label">Tipo de activación</label>
          <select id="tipo" v-model="formulario.tipo" class="form-select mb-3">
            <option value="recurrente">Recurrente</option>
            <option value="condicional">Por umbral de saldo</option>
          </select>
          <div v-if="formulario.tipo === 'recurrente'" class="mb-3">
            <label for="intervalo" class="form-label">Intervalo</label>
            <select id="intervalo" v-model.number="formulario.intervalo_segundos" class="form-select">
              <option :value="10">Cada 10 segundos (demostración)</option>
              <option :value="60">Cada minuto</option>
              <option :value="3600">Cada hora</option>
              <option :value="86400">Cada día</option>
            </select>
          </div>
          <div v-else class="mb-3">
            <label for="umbral" class="form-label">Saldo debe superar (USD)</label>
            <input id="umbral" v-model="formulario.umbral" type="number" min="0" step="0.01" class="form-control" required />
            <p class="form-text mb-0">Se dispara una vez y se rearma cuando el saldo vuelve al umbral o baja de él.</p>
          </div>
          <label for="prompt" class="form-label">Prompt</label>
          <textarea id="prompt" v-model="formulario.prompt" class="form-control mb-3" rows="4" maxlength="2000" required></textarea>
          <button class="btn btn-primary" :disabled="ocupado || !agentes.length">Guardar programación</button>
        </form>
      </section>
    </div>

    <div class="col-xl-7">
      <section class="superficie">
        <h2 class="h5 fw-bold">Tus programaciones</h2>
        <p v-if="!programas.length" class="dato mb-0">{{ ocupado ? "Cargando…" : "Todavía no hay programaciones." }}</p>
        <ul v-else class="list-group list-group-flush">
          <li v-for="programa in programas" :key="programa.id" class="list-group-item px-0 py-3">
            <div class="d-flex flex-wrap justify-content-between align-items-start gap-2">
              <div>
                <strong>{{ programa.agente }}</strong> <span class="dato">#{{ programa.id }}</span>
                <div class="small dato">
                  <span v-if="programa.tipo === 'recurrente'">Intervalo de {{ programa.intervalo_segundos }} s</span>
                  <span v-else>Por encima de {{ usd(programa.umbral_centavos) }}</span>
                </div>
                <span class="etiqueta mt-2">{{ programa.ultimo_estado === "en_cola" ? "Disparo registrado" : estados[programa.ultimo_estado] }}</span>
                <div v-if="programa.activa && programa.tipo === 'recurrente'" class="small dato mt-1">Próximo ciclo {{ fecha(programa.proxima_en) }}</div>
              </div>
              <button class="btn btn-sm btn-outline-secondary" :disabled="ocupado" @click="alternar(programa)">
                {{ programa.activa ? "Pausar" : "Reactivar" }}<span class="visually-hidden"> #{{ programa.id }}</span>
              </button>
            </div>
          </li>
        </ul>
        <RouterLink v-if="programas.length" class="d-inline-block mt-3" :to="{ name: 'historial' }">Ver resultados en ejecuciones</RouterLink>
      </section>
    </div>
  </div>
</template>
