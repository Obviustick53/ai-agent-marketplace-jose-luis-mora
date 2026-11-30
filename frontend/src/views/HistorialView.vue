<script setup>
import { onMounted, ref } from "vue";
import { api } from "@/api";
import { estados, fecha, usd } from "@/formato";

const ejecuciones = ref([]);
const cursor = ref(null);
const error = ref("");
const cargando = ref(true);
const origenes = { api: "API", recurrente: "Recurrente", condicional: "Por saldo" };

async function cargar(reiniciar = true) {
  cargando.value = true;
  error.value = "";
  try {
    const filtro = reiniciar ? "" : "?antes_de=" + cursor.value;
    const datos = await api("/ejecuciones" + filtro);
    ejecuciones.value = reiniciar ? datos.ejecuciones : [...ejecuciones.value, ...datos.ejecuciones];
    cursor.value = datos.antes_de;
  } catch (e) {
    error.value = e.message;
  } finally {
    cargando.value = false;
  }
}

onMounted(cargar);
</script>

<template>
  <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-3">
    <h1 class="h2 fw-bold mb-0">Historial de ejecuciones</h1>
    <button class="btn btn-outline-primary" :disabled="cargando" @click="cargar()">Actualizar</button>
  </div>
  <p v-if="error" class="alert alert-danger" role="alert">{{ error }}</p>
  <p v-if="cargando && !ejecuciones.length" class="dato" role="status">Cargando historial…</p>
  <p v-else-if="!error && !ejecuciones.length" class="superficie">Aquí aparecerán tus ejecuciones manuales y programadas.</p>
  <section v-if="ejecuciones.length" class="superficie table-responsive">
    <table class="table align-middle mb-0">
      <caption class="visually-hidden">Ejecuciones de tu cuenta</caption>
      <thead>
        <tr><th>Agente</th><th>Fecha</th><th>Origen</th><th>Estado</th><th>Cargo</th><th>Resultado</th></tr>
      </thead>
      <tbody>
        <tr v-for="item in ejecuciones" :key="item.id">
          <td>
            <RouterLink :to="{ name: 'agente', params: { id: item.agente_id } }">{{ item.agente }}</RouterLink>
            <div class="small dato">#{{ item.id }}</div>
          </td>
          <td class="text-nowrap">{{ fecha(item.solicitada_en) }}</td>
          <td>{{ origenes[item.origen] }}</td>
          <td><span class="etiqueta">{{ estados[item.estado] }}</span></td>
          <td class="monto text-nowrap">{{ usd(item.estado === 'completada' ? item.costo_centavos : 0) }}</td>
          <td class="respuesta">{{ item.resultado || "—" }}</td>
        </tr>
      </tbody>
    </table>
  </section>
  <button v-if="cursor" class="btn btn-outline-primary mt-3" :disabled="cargando" @click="cargar(false)">Ver ejecuciones anteriores</button>
</template>
