<script setup>
import { onMounted, ref } from "vue";
import { api } from "@/api";
import { negocio, roles } from "@/formato";
import { sesion } from "@/sesion";

const cuenta = ref(null);
const nombre = ref("");
const password = ref("");
const clave = ref("");
const mensaje = ref("");
const error = ref("");
const ocupado = ref(false);

onMounted(async () => {
  try {
    const perfil = await api("/perfil");
    cuenta.value = perfil.cuenta;
    nombre.value = perfil.cuenta.nombre;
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

async function cambiarClave(metodo) {
  ocupado.value = true;
  mensaje.value = error.value = clave.value = "";
  try {
    const resultado = await api("/auth/clave", { metodo, cuerpo: { password: password.value } });
    cuenta.value.clave_activa = metodo === "POST";
    mensaje.value = resultado.mensaje;
    clave.value = resultado.clave || "";
  } catch (e) {
    error.value = e.message;
  } finally {
    password.value = "";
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
        <form @submit.prevent="cambiarClave('POST')">
          <label for="password-clave" class="form-label">Confirma tu contraseña</label>
          <input id="password-clave" v-model="password" class="form-control mb-3" type="password" maxlength="128" autocomplete="current-password" required />
          <div class="d-flex flex-wrap gap-2">
            <button class="btn btn-outline-primary" :disabled="ocupado">{{ cuenta.clave_activa ? "Rotar clave" : "Emitir clave" }}</button>
            <button v-if="cuenta.clave_activa" type="button" class="btn btn-outline-danger" :disabled="ocupado || !password" @click="cambiarClave('DELETE')">Revocar clave</button>
          </div>
        </form>
        <div v-if="clave" class="mt-3">
          <label for="clave-emitida" class="form-label">Clave de API emitida</label>
          <input id="clave-emitida" :value="clave" class="form-control font-monospace" readonly @focus="$event.target.select()" />
        </div>
      </section>
      <section class="superficie">
        <h2 class="h5 fw-bold">Referidos</h2>
        <p class="dato">Recibes USD 5 en créditos por cada referido que confirma su correo y es aprobado.</p>
        <code class="fs-5">{{ cuenta.codigo_referido }}</code>
      </section>
    </div>
  </div>
</template>
