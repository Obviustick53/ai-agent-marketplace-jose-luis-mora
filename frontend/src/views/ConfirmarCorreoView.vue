<script setup>
import { onMounted, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import { api } from "@/api";
import { sesion } from "@/sesion";

const route = useRoute();
const router = useRouter();
const token = ref(new URLSearchParams(route.hash.slice(1)).get("token") || "");
const formulario = ref({ email: "", password: "" });
const mensaje = ref("");
const error = ref("");
const ocupado = ref(false);

onMounted(() => {
  if (route.hash) router.replace({ name: "confirmar" });
});

async function enviar(ruta, cuerpo) {
  if (ocupado.value) return;
  ocupado.value = true;
  mensaje.value = error.value = "";
  try {
    if (!sesion.cargada) await sesion.cargar();
    mensaje.value = (await api(ruta, { metodo: "POST", cuerpo })).mensaje;
    token.value = "";
  } catch (e) {
    error.value = e.message;
    if (e.estado === 410) token.value = "";
  } finally {
    formulario.value.password = "";
    ocupado.value = false;
  }
}
</script>

<template>
  <section class="superficie col-md-8 col-xl-6 mx-auto">
    <h1 class="h3 fw-bold mb-3">Confirmar correo</h1>
    <p v-if="mensaje" class="alert alert-success" role="status">{{ mensaje }}</p>
    <p v-if="error" class="alert alert-danger" role="alert">{{ error }}</p>
    <form v-if="token" @submit.prevent="enviar('/auth/confirmar', { token, password: formulario.password })">
      <div class="mb-3">
        <label class="form-label" for="contrasena-registro">Contraseña del registro</label>
        <input id="contrasena-registro" v-model="formulario.password" class="form-control" type="password" maxlength="128" autocomplete="current-password" required />
      </div>
      <button class="btn btn-primary" :disabled="ocupado">Confirmar dirección</button>
    </form>
    <form v-else-if="!mensaje" @submit.prevent="enviar('/auth/confirmacion/reenviar', formulario)">
      <div class="mb-3">
        <label class="form-label" for="correo-confirmacion">Correo del registro</label>
        <input id="correo-confirmacion" v-model="formulario.email" class="form-control" type="email" maxlength="254" autocomplete="email" required />
      </div>
      <div class="mb-3">
        <label class="form-label" for="contrasena-confirmacion">Contraseña</label>
        <input id="contrasena-confirmacion" v-model="formulario.password" class="form-control" type="password" maxlength="128" autocomplete="current-password" required />
      </div>
      <button class="btn btn-primary" :disabled="ocupado">Enviar un enlace nuevo</button>
    </form>
    <RouterLink class="btn btn-link px-0 mt-2" :to="{ name: 'ingresar' }">Ir a ingresar</RouterLink>
  </section>
</template>
