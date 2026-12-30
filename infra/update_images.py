"""Despliega en Azure las imágenes de un commit y comprueba que funcionan.

Solo cambia las imágenes: conserva variables, secretos y escalado. Actualiza los dos
contenedores en una sola petición para no crear una revisión intermedia con versiones
mezcladas. Necesita Azure CLI con la sesión iniciada.

Uso: python infra/update_images.py <sha completo del commit>
"""

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

API_VERSION = "2024-03-01"
DEPLOY_TIMEOUT = 600
CHECK_TIMEOUT = 180


def az(*args: str) -> str:
    executable = shutil.which("az")
    if not executable:
        sys.exit("No se encuentra Azure CLI (az).")
    result = subprocess.run(
        [executable, *args], capture_output=True, text=True, encoding="utf-8"
    )
    if result.returncode != 0:
        sys.exit(f"Azure CLI ha fallado:\n{result.stderr.strip()}")
    return result.stdout


def get(url: str) -> dict:
    return json.loads(
        az("rest", "--method", "get", "--url", f"{url}?api-version={API_VERSION}")
    )


def patch(url: str, body: dict) -> None:
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "body.json"
        path.write_text(json.dumps(body), encoding="utf-8")
        az(
            *("rest", "--method", "patch", "--output", "none"),
            *("--url", f"{url}?api-version={API_VERSION}"),
            *("--headers", "Content-Type=application/json", "--body", f"@{path}"),
        )


def with_tag(containers: list[dict], tag: str) -> list[dict]:
    return [
        {**container, "image": f"{container['image'].rsplit(':', 1)[0]}:{tag}"}
        for container in containers
    ]


def wait_for_revision(app_url: str, tag: str) -> None:
    """Espera a que la última revisión use las imágenes nuevas y esté sana."""
    deadline = time.monotonic() + DEPLOY_TIMEOUT
    state = "desconocido"
    while time.monotonic() < deadline:
        app = get(app_url)["properties"]
        name = app["latestRevisionName"]
        revision = get(f"{app_url}/revisions/{name}")["properties"]
        containers = revision["template"]["containers"]
        is_new = all(c["image"].endswith(f":{tag}") for c in containers)
        state = f"{name}: {revision.get('runningState')}, {revision.get('healthState')}"
        if (
            is_new
            and revision.get("healthState") == "Healthy"
            and app.get("latestReadyRevisionName") == name
        ):
            print(f"Revisión lista: {name}")
            return
        time.sleep(10)
    sys.exit(
        "La revisión nueva no ha arrancado a tiempo; Azure mantiene la anterior. "
        f"Último estado: {state}"
    )


def status_of(url: str) -> int | None:
    try:
        with urllib.request.urlopen(url, timeout=60) as response:
            return response.status
    except urllib.error.HTTPError as error:
        return error.code
    except OSError:
        return None


def check(url: str, expected: int) -> None:
    deadline = time.monotonic() + CHECK_TIMEOUT
    while (status := status_of(url)) != expected:
        if time.monotonic() > deadline:
            sys.exit(f"{url} devuelve {status}; se esperaba {expected}.")
        time.sleep(5)
    print(f"Correcto: {url} -> {expected}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tag", help="SHA completo de un commit de master")
    parser.add_argument("--resource-group", default="ai-chat-rg")
    parser.add_argument("--app", default="ai-chat")
    args = parser.parse_args()
    if not re.fullmatch(r"[0-9a-f]{40}", args.tag):
        sys.exit("La etiqueta debe ser el SHA completo de un commit.")

    subscription = json.loads(az("account", "show", "--output", "json"))["id"]
    app_url = (
        f"https://management.azure.com/subscriptions/{subscription}/resourceGroups/"
        f"{args.resource_group}/providers/Microsoft.App/containerApps/{args.app}"
    )
    app = get(app_url)["properties"]
    containers = with_tag(app["template"]["containers"], args.tag)
    patch(app_url, {"properties": {"template": {"containers": containers}}})
    print(f"Desplegando {args.tag}...")
    wait_for_revision(app_url, args.tag)

    site = f"https://{app['configuration']['ingress']['fqdn']}"
    check(f"{site}/", 200)
    # Sin sesión, un 401 demuestra que nginx llega al backend y que está protegido
    check(f"{site}/api/conversations", 401)


if __name__ == "__main__":
    main()
