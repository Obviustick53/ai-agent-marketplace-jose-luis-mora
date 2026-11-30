<script setup>
import { onMounted, ref } from "vue";
import { api } from "@/api";
import { aCentavos, estados, usd } from "@/formato";

const modelos = ref([]);
const agentes = ref([]);
const error = ref("");
const mensaje = ref("");
const ocupado = ref(false);
const formulario = ref({ nombre: "", descripcion: "", categoria: "", precio: "", modelo: "", slug_prueba: "" });

async function cargar() {
  ocupado.value = true;
  error.value = "";
  try {
    agentes.value = (await api("/agentes/propios")).agentes;
    modelos.value = (await api("/agentes/modelos")).modelos;
  } catch (e) {
    error.value = e.message;
  } finally {
    ocupado.value = false;
  }
}

async function publicar() {
  ocupado.value = true;
  error.value = mensaje.value = "";
  try {
    const { precio, ...campos } = formulario.value;
    const cuerpo = { ...campos, precio_centavos: aCentavos(precio) };
    const datos = await api("/agentes", { metodo: "POST", cuerpo });
    mensaje.value = "Publicación #" + datos.id + " enviada a revisión.";
    formulario.value = { nombre: "", descripcion: "", categoria: "", precio: "", modelo: "", slug_prueba: "" };
    agentes.value = (await api("/agentes/propios")).agentes;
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
    <h1 class="h2 fw-bold mb-0">Mis agentes</h1>
    <button class="btn btn-outline-primary" :disabled="ocupado" @click="cargar">Actualizar</button>
  </div>
  <p v-if="error" class="alert alert-danger" role="alert">{{ error }}</p>
  <p v-if="mensaje" class="alert alert-success" role="status">{{ mensaje }}</p>

  <div class="row g-3">
    <div class="col-lg-6">
      <section class="superficie">
        <h2 class="h5 fw-bold mb-3">Nueva publicación</h2>
        <form @submit.prevent="publicar">
          <label for="nombre" class="form-label">Nombre</label>
          <input id="nombre" class="form-control mb-3" v-model="formulario.nombre" minlength="2" maxlength="120" required />
          <label for="descripcion" class="form-label">Descripción</label>
          <textarea id="descripcion" class="form-control mb-3" v-model="formulario.descripcion" rows="3" minlength="5" maxlength="1200" required></textarea>
          <div class="row g-2 mb-3">
            <div class="col-sm-6">
              <label for="categoria" class="form-label">Categoría</label>
              <input id="categoria" class="form-control" v-model="formulario.categoria" minlength="2" maxlength="60" required />
            </div>
            <div class="col-sm-6">
              <label for="precio" class="form-label">Precio por ejecución (USD)</label>
              <input id="precio" class="form-control" v-model="formulario.precio" type="number" step="0.01" min="0" max="1000000" required />
            </div>
          </div>
          <label for="modelo" class="form-label">Modelo</label>
          <select id="modelo" v-model="formulario.modelo" class="form-select mb-3" required>
            <option value="" disabled>Selecciona un modelo</option>
            <option v-for="modelo in modelos" :key="modelo.id" :value="modelo.id">{{ modelo.nombre }}</option>
          </select>
          <label for="ruta" class="form-label">Endpoint de prueba</label>
          <div class="input-group mb-3">
            <span class="input-group-text" id="ruta-prefijo">/api/v1/prueba/</span>
            <input id="ruta" class="form-control" aria-describedby="ruta-prefijo" v-model="formulario.slug_prueba" minlength="3" maxlength="60" placeholder="mi-agente" required />
          </div>
          <button class="btn btn-primary" :disabled="ocupado || !modelos.length">Enviar a revisión</button>
        </form>
      </section>
    </div>
    <div class="col-lg-6">
      <section class="superficie">
        <h2 class="h5 fw-bold">Estado de publicaciones</h2>
        <p v-if="!agentes.length" class="dato mb-0">{{ ocupado ? "Cargando…" : "Todavía no tienes agentes." }}</p>
        <ul v-else class="list-group list-group-flush">
          <li v-for="agente in agentes" :key="agente.id" class="list-group-item px-0 py-3">
            <div class="d-flex flex-wrap justify-content-between align-items-center gap-2">
              <strong>{{ agente.nombre }}</strong><span class="etiqueta">{{ estados[agente.estado] }}</span>
            </div>
            <div class="dato small mt-1">{{ agente.categoria }} · {{ usd(agente.precio_centavos) }}</div>
            <RouterLink v-if="agente.estado === 'aprobado'" :to="{ name: 'agente', params: { id: agente.id } }">Ver en catálogo</RouterLink>
          </li>
        </ul>
      </section>
    </div>
  </div>
</template>
