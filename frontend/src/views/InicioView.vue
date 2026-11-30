<script setup>
import { onMounted, ref } from "vue";
import { api } from "@/api";
import { usd } from "@/formato";

const termino = ref("");
const agentes = ref([]);
const cursor = ref(null);
const cargando = ref(true);
const error = ref("");
let consulta = "";

async function cargar(reiniciar = true) {
  cargando.value = true;
  error.value = "";
  if (reiniciar) consulta = termino.value.trim();
  const params = new URLSearchParams({ q: consulta });
  if (!reiniciar && cursor.value) params.set("antes_de", cursor.value);
  try {
    const datos = await api("/catalogo?" + params);
    agentes.value = reiniciar ? datos.agentes : [...agentes.value, ...datos.agentes];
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
  <section class="hero mb-4">
    <h1 class="display-6 fw-bold">Catálogo de agentes</h1>
    <p class="mb-4">Encuentra un agente y ejecútalo con tus créditos de demostración.</p>
    <form class="d-flex flex-wrap gap-2" @submit.prevent="cargar()">
      <div class="col-12 col-sm-7 col-lg-5">
        <label for="busqueda" class="visually-hidden">Buscar por nombre o categoría</label>
        <input id="busqueda" v-model="termino" type="search" class="form-control" maxlength="120" placeholder="Buscar por nombre o categoría" />
      </div>
      <button type="submit" class="btn btn-light" :disabled="cargando">Buscar</button>
    </form>
  </section>

  <p v-if="error" class="alert alert-danger" role="alert">{{ error }}</p>
  <p v-if="cargando && !agentes.length" class="dato" role="status">Cargando agentes…</p>
  <p v-else-if="!error && !agentes.length" class="superficie">No hay agentes que coincidan con la búsqueda.</p>
  <div v-if="agentes.length" class="row g-3">
    <div v-for="agente in agentes" :key="agente.id" class="col-md-6 col-xl-4">
      <article class="superficie agente-tarjeta">
        <div class="d-flex flex-wrap justify-content-between align-items-center gap-2">
          <span class="etiqueta">{{ agente.categoria }}</span>
          <strong class="monto">{{ usd(agente.precio_centavos) }}</strong>
        </div>
        <h2 class="h5 mb-0 mt-2">{{ agente.nombre }}</h2>
        <p class="dato mb-2">{{ agente.descripcion }}</p>
        <div class="accion d-flex flex-wrap align-items-center justify-content-between gap-2">
          <span class="small dato">{{ agente.autor }}</span>
          <RouterLink class="btn btn-sm btn-outline-primary" :to="{ name: 'agente', params: { id: agente.id } }">
            Ver agente<span class="visually-hidden"> {{ agente.nombre }}</span>
          </RouterLink>
        </div>
      </article>
    </div>
  </div>
  <button v-if="cursor" class="btn btn-outline-primary mt-3" :disabled="cargando" @click="cargar(false)">Ver más agentes</button>
</template>
