<script setup>
import { onMounted, ref } from "vue";
import { api, nuevaOperacion } from "@/api";
import { aCentavos, fecha, usd } from "@/formato";

const caja = ref(null);
const movimientos = ref([]);
const cursor = ref(null);
const email = ref("");
const monto = ref("");
const mensaje = ref("");
const error = ref("");
const ocupado = ref(false);
const operacion = nuevaOperacion();
const conceptos = { saldo_inicial: "Saldo inicial", referido: "Referido aprobado", cargo: "Ejecución", envio: "Transferencia enviada", recepcion: "Transferencia recibida" };

async function cargar(reiniciar = true) {
  ocupado.value = true;
  error.value = "";
  try {
    const filtro = reiniciar ? "" : "?antes_de=" + cursor.value;
    const [balance, datos] = await Promise.all([api("/monedero"), api("/movimientos" + filtro)]);
    caja.value = balance.monedero;
    movimientos.value = reiniciar ? datos.movimientos : [...movimientos.value, ...datos.movimientos];
    cursor.value = datos.antes_de;
  } catch (e) {
    error.value = e.message;
  } finally {
    ocupado.value = false;
  }
}

async function transferir() {
  ocupado.value = true;
  mensaje.value = error.value = "";
  try {
    const cuerpo = { email: email.value, monto_centavos: aCentavos(monto.value) };
    const datos = await api("/transferencias", { metodo: "POST", cuerpo, operacion: operacion.clave(cuerpo) });
    operacion.terminar();
    monto.value = "";
    mensaje.value = "Transferencia #" + datos.id + " registrada.";
    await cargar();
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
    <h1 class="h2 fw-bold mb-0">Créditos</h1>
    <button class="btn btn-outline-primary" :disabled="ocupado" @click="cargar()">Actualizar</button>
  </div>
  <p v-if="error" class="alert alert-danger" role="alert">{{ error }}</p>
  <p v-if="mensaje" class="alert alert-success" role="status">{{ mensaje }}</p>
  <p v-if="!caja && !error" class="dato" role="status">Cargando monedero…</p>
  <div v-if="caja" class="row g-3 mb-4">
    <div class="col-lg-6">
      <section class="superficie h-100">
        <h2 class="h5 fw-bold">Saldo disponible</h2>
        <p class="display-6 fw-bold monto">{{ usd(caja.disponible_centavos) }}</p>
        <p class="dato mb-0">Reservado en ejecuciones pendientes <strong class="monto">{{ usd(caja.reservado_centavos) }}</strong></p>
      </section>
    </div>
    <div class="col-lg-6">
      <section class="superficie">
        <h2 class="h5 fw-bold">Transferir créditos</h2>
        <form @submit.prevent="transferir">
          <div class="mb-3">
            <label for="receptor" class="form-label">Correo del destinatario</label>
            <input id="receptor" v-model="email" class="form-control" type="email" maxlength="254" required />
          </div>
          <div class="mb-3">
            <label for="monto" class="form-label">Monto en USD</label>
            <input id="monto" v-model="monto" class="form-control" type="number" min="0.01" max="1000000" step="0.01" required />
          </div>
          <button class="btn btn-primary" :disabled="ocupado">Transferir</button>
        </form>
      </section>
    </div>
  </div>

  <section v-if="caja" class="superficie table-responsive">
    <h2 class="h5 fw-bold">Movimientos</h2>
    <p v-if="!movimientos.length" class="dato mb-0">Todavía no hay movimientos.</p>
    <table v-else class="table align-middle mb-0">
      <caption class="visually-hidden">Movimientos del monedero</caption>
      <thead><tr><th>Fecha</th><th>Concepto</th><th>Contraparte</th><th>Importe</th></tr></thead>
      <tbody>
        <tr v-for="item in movimientos" :key="item.id">
          <td>{{ fecha(item.creado_en) }}</td>
          <td>{{ conceptos[item.tipo] }} <span class="dato">#{{ item.referencia }}</span></td>
          <td>{{ item.contraparte || "—" }}</td>
          <td class="monto text-nowrap">{{ item.monto_centavos > 0 ? "+" : "" }}{{ usd(item.monto_centavos) }}</td>
        </tr>
      </tbody>
    </table>
    <button v-if="cursor" class="btn btn-outline-primary mt-3" :disabled="ocupado" @click="cargar(false)">Ver movimientos anteriores</button>
  </section>
</template>
