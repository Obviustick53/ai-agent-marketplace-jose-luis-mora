// Cada instancia invoca una tarea interna del marketplace con su propia frecuencia.
#include <curl/curl.h>

#include <algorithm>
#include <array>
#include <chrono>
#include <csignal>
#include <cstdlib>
#include <iostream>
#include <string>
#include <thread>

namespace {
volatile std::sig_atomic_t detener = 0;

void pedir_cierre(int) {
    detener = 1;
}

struct Tarea {
    std::string nombre;
    std::string ruta;
    long timeout;
};

const std::array<Tarea, 4> tareas{{
    {"aprobacion", "/api/internal/aprobaciones", 20},
    {"despacho", "/api/internal/programaciones/despachar", 15},
    {"ejecucion", "/api/internal/ejecuciones/procesar", 20},
    {"correo", "/api/internal/correos/despachar", 20},
}};

std::size_t descartar(char*, std::size_t bytes, std::size_t elementos, void*) {
    return bytes * elementos;
}

long llamar(const std::string& url, const std::string& token, long timeout) {
    CURL* conexion = curl_easy_init();
    if (conexion == nullptr) {
        return 0;
    }
    const std::string autorizacion = "X-Internal-Token: " + token;
    curl_slist* encabezados = curl_slist_append(nullptr, autorizacion.c_str());
    if (encabezados == nullptr) {
        curl_easy_cleanup(conexion);
        return 0;
    }
    curl_easy_setopt(conexion, CURLOPT_URL, url.c_str());
    curl_easy_setopt(conexion, CURLOPT_PROTOCOLS_STR, "http");
    curl_easy_setopt(conexion, CURLOPT_HTTPHEADER, encabezados);
    curl_easy_setopt(conexion, CURLOPT_CONNECTTIMEOUT, 3L);
    curl_easy_setopt(conexion, CURLOPT_TIMEOUT, timeout);
    curl_easy_setopt(conexion, CURLOPT_NOSIGNAL, 1L);
    curl_easy_setopt(conexion, CURLOPT_POSTFIELDS, "");
    curl_easy_setopt(conexion, CURLOPT_WRITEFUNCTION, descartar);

    long estado = 0;
    if (curl_easy_perform(conexion) == CURLE_OK) {
        curl_easy_getinfo(conexion, CURLINFO_RESPONSE_CODE, &estado);
    }
    curl_slist_free_all(encabezados);
    curl_easy_cleanup(conexion);
    return estado;
}
}  // namespace

int main() {
    const char* backend = std::getenv("BACKEND_URL");
    const char* token = std::getenv("WORKER_TOKEN");
    const char* nombre = std::getenv("WORKER_TAREA");
    const char* intervalo_texto = std::getenv("WORKER_INTERVAL_SECONDS");
    if (backend == nullptr || token == nullptr || nombre == nullptr || intervalo_texto == nullptr) {
        std::cerr << "Falta la configuración del robot." << std::endl;
        return EXIT_FAILURE;
    }
    char* fin = nullptr;
    const long intervalo = std::strtol(intervalo_texto, &fin, 10);
    const auto tarea = std::find_if(tareas.begin(), tareas.end(),
                                   [nombre](const Tarea& candidato) { return candidato.nombre == nombre; });
    if (tarea == tareas.end() || *fin != '\0' || intervalo < 1 || intervalo > 3600 ||
        std::string(token).size() < 32) {
        std::cerr << "La configuración del robot no es válida." << std::endl;
        return EXIT_FAILURE;
    }
    if (curl_global_init(CURL_GLOBAL_DEFAULT) != CURLE_OK) {
        return EXIT_FAILURE;
    }
    std::signal(SIGTERM, pedir_cierre);
    std::signal(SIGINT, pedir_cierre);

    const std::string url = backend + tarea->ruta;
    std::cout << "Robot de " << tarea->nombre << " iniciado. Intervalo de " << intervalo << " s." << std::endl;
    long anterior = 200;
    while (!detener) {
        const auto inicio = std::chrono::steady_clock::now();
        const long estado = llamar(url, token, tarea->timeout);
        if (estado != anterior) {
            std::cout << "Estado de " << tarea->nombre << ": " << estado << std::endl;
            anterior = estado;
        }
        const auto siguiente = inicio + std::chrono::seconds(intervalo);
        do {
            std::this_thread::sleep_for(std::chrono::milliseconds(100));
        } while (!detener && std::chrono::steady_clock::now() < siguiente);
    }
    curl_global_cleanup();
    return EXIT_SUCCESS;
}
