import { reactive } from "vue";
import { api } from "./api";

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
  },

  async salir() {
    await api("/auth/salir", { metodo: "POST" });
    this.usuario = null;
  },
});
