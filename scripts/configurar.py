"""Crea la configuración local con secretos distintos por instalación."""
import argparse
from base64 import urlsafe_b64encode
from pathlib import Path
import os
import secrets


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--env-file", type=Path, default=Path(".env"), help="archivo de configuración del proyecto")
    parser.add_argument("--web-port", type=int, help="puerto web para una instalación nueva")
    parser.add_argument("--mailpit-port", type=int, help="puerto del buzón para una instalación nueva")
    args = parser.parse_args()
    raiz = Path(__file__).resolve().parents[1]
    destino = raiz / args.env_file
    valores = {
        "SECRET_KEY": secrets.token_hex(32),
        "MAIL_ENCRYPTION_KEY": urlsafe_b64encode(secrets.token_bytes(32)).decode(),
        "WORKER_TOKEN": secrets.token_hex(32),
        "MYSQL_ROOT_PASSWORD": secrets.token_urlsafe(32),
        "MYSQL_APP_PASSWORD": secrets.token_urlsafe(32),
        "MAILPIT_PASSWORD": secrets.token_urlsafe(32),
        "ADMIN_PASSWORD": secrets.token_urlsafe(16),
        "SEED_PASSWORD": secrets.token_urlsafe(16),
    }
    for variable, puerto in (("WEB_PORT", args.web_port), ("MAILPIT_PORT", args.mailpit_port)):
        if puerto is not None:
            if not 1 <= puerto <= 65535:
                parser.error(f"{variable} debe estar entre 1 y 65535.")
            valores[variable] = str(puerto)
    try:
        descriptor = os.open(destino, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        contenido = destino.read_text(encoding="utf-8")
        presentes = {
            clave.strip() for linea in contenido.splitlines() if not linea.lstrip().startswith("#") and "=" in linea
            for clave, valor in [linea.split("=", 1)] if valor.strip().strip("'\"")
        }
        nuevas = [clave for clave in ("MYSQL_APP_PASSWORD", "MAILPIT_PASSWORD") if clave not in presentes]
        if nuevas:
            with destino.open("a", encoding="utf-8") as archivo:
                if contenido and not contenido.endswith("\n"):
                    archivo.write("\n")
                for clave in nuevas:
                    archivo.write(f"{clave}={valores[clave]}\n")
            print("Se añadieron las credenciales de operación y buzón que faltaban.")
        else:
            print("Se usará el archivo de configuración existente.")
        return
    lineas = (raiz / ".env.example").read_text(encoding="utf-8").splitlines()
    with os.fdopen(descriptor, "w", encoding="utf-8") as archivo:
        for linea in lineas:
            clave = linea.split("=", 1)[0]
            archivo.write(f"{clave}={valores[clave]}\n" if clave in valores else linea + "\n")
    print("Configuración creada. Las contraseñas de prueba están en el archivo local.")


if __name__ == "__main__":
    main()
