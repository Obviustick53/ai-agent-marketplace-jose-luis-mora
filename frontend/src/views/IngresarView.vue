<script setup>
import { ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import { api } from "@/api";
import { sesion } from "@/sesion";

const route = useRoute();
const router = useRouter();
const email = ref("");
const password = ref("");
const error = ref("");
const enviando = ref(false);

async function ingresar() {
  if (enviando.value) return;
  enviando.value = true;
  error.value = "";
  try {
    if (!sesion.cargada) await sesion.cargar();
    const datos = await api("/auth/ingresar", { metodo: "POST", cuerpo: { email: email.value, password: password.value } });
    sesion.iniciar(datos.usuario);
    const agente = route.query.agente;
    if (datos.usuario.rol === "admin") await router.push({ name: "admin" });
    else if (/^[1-9]\d{0,15}$/.test(agente ?? "")) await router.push({ name: "agente", params: { id: agente } });
    else await router.push({ name: "panel" });
  } catch (e) {
    error.value = e.message;
  } finally {
    enviando.value = false;
  }
}
</script>

<template>
  <section class="superficie col-md-7 col-xl-5 mx-auto">
    <h1 class="h3 fw-bold mb-3">Ingresar</h1>
    <p v-if="error" class="alert alert-danger" role="alert">{{ error }}</p>
    <form @submit.prevent="ingresar">
      <div class="mb-3">
        <label class="form-label" for="email">Correo</label>
        <input id="email" v-model="email" type="email" class="form-control" autocomplete="username" maxlength="254" required />
      </div>
      <div class="mb-3">
        <label class="form-label" for="password">Contraseña</label>
        <input id="password" v-model="password" type="password" class="form-control" autocomplete="current-password" maxlength="128" required />
      </div>
      <button class="btn btn-primary" :disabled="enviando">{{ enviando ? "Ingresando…" : "Ingresar" }}</button>
    </form>
    <p class="mb-0 mt-3"><RouterLink :to="{ name: 'registro' }">Crear una cuenta</RouterLink></p>
  </section>
</template>
