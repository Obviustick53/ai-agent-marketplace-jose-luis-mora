import { reactive } from "vue";
import { api } from "./api";

export const CAMBIO_SESION = "marketplace:sesion-cambio";

function avisar() {
  try {
    localStorage.setItem(CAMBIO_SESION, crypto.randomUUID());
  } catch {
    // La navegación protegida vuelve a comprobar la sesión si el almacenamiento está deshabilitado.
  }
}

export const sesion = reactive({
  usuario: null,
  cargada: false,

  async cargar() {
    this.usuario = (await api("/auth/yo")).usuario;
    this.cargada = true;
  },

  iniciar(usuario) {
    this.usuario = usuario;
    this.cargada = true;
    avisar();
  },

  async salir() {
    await api("/auth/salir", { metodo: "POST" });
    this.usuario = null;
    avisar();
  },
});
