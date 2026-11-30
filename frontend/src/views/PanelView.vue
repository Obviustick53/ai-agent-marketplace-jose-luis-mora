<script setup>
import { computed, onMounted, ref } from "vue";
import { api } from "@/api";
import { negocio, roles } from "@/formato";
import { sesion } from "@/sesion";

const cuenta = ref(null);
const nombre = ref("");
const puerto = ref(8025);
const mensaje = ref("");
const error = ref("");
const ocupado = ref(false);
const urlBuzon = computed(() => "http://" + window.location.hostname + ":" + puerto.value);

onMounted(async () => {
  try {
    const [perfil, config] = await Promise.all([api("/perfil"), api("/config")]);
    cuenta.value = perfil.cuenta;
    nombre.value = perfil.cuenta.nombre;
    puerto.value = config.puerto_buzon;
  } catch (e) {
    error.value = e.message;
  }
});

async function guardarPerfil() {
  ocupado.value = true;
  mensaje.value = error.value = "";
  try {
    const { usuario } = await api("/perfil", { metodo: "PUT", cuerpo: { nombre: nombre.value } });
    sesion.iniciar(usuario);
    cuenta.value = { ...cuenta.value, ...usuario };
    mensaje.value = "Perfil actualizado.";
  } catch (e) {
    error.value = e.message;
  } finally {
    ocupado.value = false;
  }
}

async function rotar() {
  ocupado.value = true;
  mensaje.value = error.value = "";
  try {
    mensaje.value = (await api("/auth/clave", { metodo: "POST" })).mensaje;
  } catch (e) {
    error.value = e.message;
  } finally {
    ocupado.value = false;
  }
}
</script>

<template>
  <h1 class="h2 fw-bold mb-3">Mi cuenta</h1>
  <p v-if="error" class="alert alert-danger" role="alert">{{ error }}</p>
  <p v-if="mensaje" class="alert alert-success" role="status">{{ mensaje }}</p>
  <p v-if="!cuenta && !error" class="dato" role="status">Cargando perfil…</p>
  <div v-if="cuenta" class="row g-3">
    <div class="col-lg-6">
      <section class="superficie">
        <h2 class="h5 fw-bold">Perfil</h2>
        <p class="dato">{{ cuenta.email }} · {{ roles[cuenta.rol] }}</p>
        <form @submit.prevent="guardarPerfil">
          <label for="nombre" class="form-label">Nombre</label>
          <input id="nombre" v-model="nombre" class="form-control mb-3" minlength="2" maxlength="120" autocomplete="name" required />
          <button class="btn btn-primary" :disabled="ocupado">Guardar perfil</button>
        </form>
      </section>
    </div>
    <div v-if="negocio(cuenta.rol)" class="col-lg-6 d-grid gap-3">
      <section class="superficie">
        <h2 class="h5 fw-bold">Credencial de API</h2>
        <p>Consulta la clave de {{ cuenta.email }} en el <a :href="urlBuzon" target="_blank" rel="noopener noreferrer">buzón de pruebas</a>.</p>
        <button class="btn btn-outline-primary" :disabled="ocupado" @click="rotar">Rotar clave y enviar correo</button>
        <p class="form-text mb-0">La clave anterior deja de funcionar cuando se emite una nueva.</p>
      </section>
      <section class="superficie">
        <h2 class="h5 fw-bold">Referidos</h2>
        <p class="dato">Comparte este código. Recibes USD 5 en créditos por cada referido que completa el registro y es aprobado.</p>
        <code class="fs-5">{{ cuenta.codigo_referido }}</code>
      </section>
    </div>
  </div>
</template>
