<script setup>
import { onMounted, ref } from "vue";
import { api } from "@/api";
import { sesion } from "@/sesion";

const roles = ref([]);
const formulario = ref({ nombre: "", email: "", password: "", rol: "", presentacion: "", referido: "" });
const mensaje = ref("");
const error = ref("");
const enviando = ref(false);

onMounted(async () => {
  try {
    const config = await api("/config");
    roles.value = Object.entries(config.roles).filter(([, datos]) => datos.registro_publico);
    formulario.value.rol = roles.value.some(([rol]) => rol === "empresa") ? "empresa" : roles.value[0]?.[0];
  } catch (e) {
    error.value = e.message;
  }
});

async function registrar() {
  if (enviando.value) return;
  enviando.value = true;
  error.value = "";
  try {
    if (!sesion.cargada) await sesion.cargar();
    const datos = await api("/auth/registro", { metodo: "POST", cuerpo: formulario.value });
    mensaje.value = datos.mensaje;
    formulario.value.password = "";
  } catch (e) {
    error.value = e.message;
  } finally {
    enviando.value = false;
  }
}
</script>

<template>
  <section class="superficie col-md-8 col-xl-6 mx-auto">
    <h1 class="h3 fw-bold mb-3">Crear una cuenta</h1>
    <p v-if="error" class="alert alert-danger" role="alert">{{ error }}</p>
    <div v-if="mensaje">
      <p class="alert alert-success" role="status">{{ mensaje }}</p>
      <RouterLink class="btn btn-outline-primary" :to="{ name: 'ingresar' }">Ir a ingresar</RouterLink>
      <RouterLink class="btn btn-link" :to="{ name: 'confirmar' }">Solicitar otro enlace</RouterLink>
    </div>
    <form v-else @submit.prevent="registrar">
      <div class="mb-3">
        <label class="form-label" for="nombre">Nombre</label>
        <input id="nombre" v-model="formulario.nombre" class="form-control" autocomplete="name" minlength="2" maxlength="120" required />
      </div>
      <div class="mb-3">
        <label class="form-label" for="email">Correo de prueba</label>
        <input id="email" v-model="formulario.email" type="email" class="form-control" autocomplete="email" maxlength="254" required />
      </div>
      <div class="mb-3">
        <label class="form-label" for="password">Contraseña</label>
        <input id="password" v-model="formulario.password" type="password" class="form-control" autocomplete="new-password" minlength="12" maxlength="128" required />
        <div class="form-text">Usa entre 12 y 128 caracteres.</div>
      </div>
      <div class="mb-3">
        <label class="form-label" for="rol">Tipo de cuenta</label>
        <select id="rol" v-model="formulario.rol" class="form-select" required>
          <option v-for="[clave, datos] in roles" :key="clave" :value="clave">{{ datos.etiqueta }}</option>
        </select>
      </div>
      <div class="mb-3">
        <label class="form-label" for="presentacion">Presentación <span class="fw-normal dato">(opcional)</span></label>
        <textarea id="presentacion" v-model="formulario.presentacion" class="form-control" rows="2" maxlength="500" aria-describedby="revision"></textarea>
        <div id="revision" class="form-text">Una presentación de al menos 24 caracteres permite la aprobación automática de perfiles completos.</div>
      </div>
      <div class="mb-3">
        <label class="form-label" for="referido">Código de referido <span class="fw-normal dato">(opcional)</span></label>
        <input id="referido" v-model="formulario.referido" class="form-control" maxlength="16" />
      </div>
      <button class="btn btn-primary" :disabled="enviando || !roles.length">{{ enviando ? "Registrando…" : "Solicitar registro" }}</button>
      <RouterLink class="btn btn-link" :to="{ name: 'confirmar' }">Solicitar otro enlace</RouterLink>
    </form>
  </section>
</template>
