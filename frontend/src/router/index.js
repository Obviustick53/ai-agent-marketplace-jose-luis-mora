import { createRouter, createWebHistory } from "vue-router";
import { sesion } from "@/sesion";
import { negocio } from "@/formato";
import InicioView from "@/views/InicioView.vue";
import AgenteView from "@/views/AgenteView.vue";
import IngresarView from "@/views/IngresarView.vue";
import RegistroView from "@/views/RegistroView.vue";
import ConfirmarCorreoView from "@/views/ConfirmarCorreoView.vue";
import PanelView from "@/views/PanelView.vue";
import HistorialView from "@/views/HistorialView.vue";
import ProgramacionesView from "@/views/ProgramacionesView.vue";
import CreditosView from "@/views/CreditosView.vue";
import PublicacionesView from "@/views/PublicacionesView.vue";
import AdminView from "@/views/AdminView.vue";

const router = createRouter({
  history: createWebHistory(),
  scrollBehavior: () => ({ top: 0 }),
  routes: [
    { path: "/", redirect: { name: "catalogo" } },
    { path: "/catalogo", name: "catalogo", component: InicioView },
    { path: "/catalogo/:id", name: "agente", component: AgenteView },
    { path: "/ingresar", name: "ingresar", component: IngresarView },
    { path: "/registro", name: "registro", component: RegistroView },
    { path: "/confirmar", name: "confirmar", component: ConfirmarCorreoView },
    { path: "/panel", name: "panel", component: PanelView, meta: { sesion: true } },
    { path: "/ejecuciones", name: "historial", component: HistorialView, meta: { sesion: true, negocio: true } },
    { path: "/programaciones", name: "programaciones", component: ProgramacionesView, meta: { sesion: true, negocio: true } },
    { path: "/creditos", name: "creditos", component: CreditosView, meta: { sesion: true, negocio: true } },
    { path: "/publicaciones", name: "publicaciones", component: PublicacionesView, meta: { sesion: true, rol: "desarrollador" } },
    { path: "/administracion", name: "admin", component: AdminView, meta: { sesion: true, rol: "admin" } },
    { path: "/:ruta(.*)*", redirect: { name: "catalogo" } },
  ],
});

router.beforeEach(async (destino) => {
  if (!sesion.cargada || destino.meta.sesion) await sesion.cargar().catch(() => {});
  if (destino.meta.sesion && !sesion.usuario) return { name: "ingresar" };
  if (destino.meta.rol && sesion.usuario?.rol !== destino.meta.rol) return { name: "panel" };
  if (destino.meta.negocio && !negocio(sesion.usuario?.rol)) return { name: "panel" };
  return true;
});

export default router;
