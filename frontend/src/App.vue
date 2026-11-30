<script setup>
import { onMounted, onUnmounted, ref } from "vue";
import { useRouter } from "vue-router";
import { SESION_INVALIDA } from "@/api";
import { CAMBIO_SESION, sesion } from "@/sesion";
import { negocio } from "@/formato";

const router = useRouter();
const error = ref("");

async function refrescarSesion() {
  try {
    await sesion.cargar();
    const { meta } = router.currentRoute.value;
    const usuario = sesion.usuario;
    if (meta.sesion && !usuario) {
      await router.replace({ name: "ingresar" });
    } else if ((meta.rol && usuario?.rol !== meta.rol) || (meta.negocio && !negocio(usuario?.rol))) {
      await router.replace({ name: "panel" });
    }
  } catch (problema) {
    error.value = problema.message;
  }
}

function sincronizar(evento) {
  if (evento.key === CAMBIO_SESION) refrescarSesion();
}

onMounted(() => {
  window.addEventListener("storage", sincronizar);
  window.addEventListener(SESION_INVALIDA, refrescarSesion);
});

onUnmounted(() => {
  window.removeEventListener("storage", sincronizar);
  window.removeEventListener(SESION_INVALIDA, refrescarSesion);
});

async function salir() {
  error.value = "";
  try {
    await sesion.salir();
    await router.push({ name: "catalogo" });
  } catch (problema) {
    error.value = problema.message;
  }
}
</script>

<template>
  <a href="#contenido" class="visually-hidden-focusable px-3">Saltar al contenido</a>
  <header class="cabecera">
    <div class="container barra">
      <RouterLink class="marca" :to="{ name: 'catalogo' }">
        <span class="marca-simbolo" aria-hidden="true">AI</span>
        <span>Agent Marketplace</span>
      </RouterLink>
      <nav aria-label="Navegación principal">
        <RouterLink :to="{ name: 'catalogo' }">Catálogo</RouterLink>
        <template v-if="negocio(sesion.usuario?.rol)">
          <RouterLink :to="{ name: 'historial' }">Ejecuciones</RouterLink>
          <RouterLink :to="{ name: 'programaciones' }">Programaciones</RouterLink>
          <RouterLink :to="{ name: 'creditos' }">Créditos</RouterLink>
        </template>
        <RouterLink v-if="sesion.usuario?.rol === 'desarrollador'" :to="{ name: 'publicaciones' }">Mis agentes</RouterLink>
        <RouterLink v-if="sesion.usuario?.rol === 'admin'" :to="{ name: 'admin' }">Administración</RouterLink>
      </nav>
      <div v-if="sesion.usuario" class="d-flex align-items-center gap-2 cuenta-nav">
        <RouterLink class="btn btn-sm btn-outline-secondary" :to="{ name: 'panel' }">Mi cuenta</RouterLink>
        <button class="btn btn-sm btn-outline-secondary" @click="salir">Salir</button>
      </div>
      <div v-else class="d-flex gap-2 cuenta-nav">
        <RouterLink class="btn btn-sm btn-outline-secondary" :to="{ name: 'ingresar' }">Ingresar</RouterLink>
        <RouterLink class="btn btn-sm btn-primary" :to="{ name: 'registro' }">Registrarse</RouterLink>
      </div>
    </div>
  </header>

  <main id="contenido" class="container py-4 py-lg-5">
    <p v-if="error" class="alert alert-danger" role="alert">{{ error }}</p>
    <RouterView :key="$route.path + ':' + (sesion.usuario?.id ?? 'visita')" />
  </main>
</template>
