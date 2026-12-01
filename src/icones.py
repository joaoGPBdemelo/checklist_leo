"""
Ícones do site (logo Rekovery) para o separador do navegador e para
"Adicionar ao ecrã principal" no iPhone/Android.

- build.py chama copiar_assets() e injetar() nas páginas antes da encriptação.
- O workflow volta a correr este script DEPOIS do StaticCrypt, porque a página
  de senha é a que o telemóvel lê quando guardas o atalho:
      python src/icones.py site/index.html site/leo.html
"""
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
OUT_DIR = ROOT / "site"
MARCA = "<!--icones-rekovery-->"

HEAD = f"""{MARCA}
<link rel="icon" href="./assets/favicon.ico" sizes="any">
<link rel="icon" type="image/png" sizes="32x32" href="./assets/favicon-32.png">
<link rel="apple-touch-icon" sizes="180x180" href="./assets/apple-touch-icon.png">
<link rel="manifest" href="./manifest.webmanifest">
<meta name="theme-color" content="#000000">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="black">
<meta name="apple-mobile-web-app-title" content="Rekovery">
"""

MANIFEST = {
    "name": "Rekovery · Checklist",
    "short_name": "Rekovery",
    "start_url": "./index.html",
    "scope": "./",
    "display": "standalone",
    "background_color": "#000000",
    "theme_color": "#000000",
    "icons": [
        {"src": "assets/icon-192.png", "sizes": "192x192", "type": "image/png"},
        {"src": "assets/icon-512.png", "sizes": "512x512", "type": "image/png"},
        {"src": "assets/icon-maskable-512.png", "sizes": "512x512",
         "type": "image/png", "purpose": "maskable"},
    ],
}


def copiar_assets() -> None:
    destino = OUT_DIR / "assets"
    if destino.exists():
        shutil.rmtree(destino)
    shutil.copytree(ASSETS, destino)
    (OUT_DIR / "manifest.webmanifest").write_text(
        json.dumps(MANIFEST, ensure_ascii=False, indent=2), encoding="utf-8")


def injetar(html: str) -> str:
    """Põe as tags de ícone logo a seguir a <head> (uma vez só)."""
    if MARCA in html:
        return html
    i = html.lower().find("<head>")
    if i == -1:
        return HEAD + html
    i += len("<head>")
    return html[:i] + "\n" + HEAD + html[i:]


def lembrar_por_defeito(html: str) -> str:
    """Deixa 'Lembrar neste dispositivo' já marcado na página de senha,
    para não pedir a senha a cada troca entre Rekovery e Léo."""
    alvo = 'id="staticrypt-remember"'
    if alvo in html and alvo + " checked" not in html:
        html = html.replace(alvo, alvo + " checked", 1)
    return html


if __name__ == "__main__":
    for f in sys.argv[1:]:
        p = Path(f)
        html = lembrar_por_defeito(injetar(p.read_text(encoding="utf-8")))
        p.write_text(html, encoding="utf-8")
        print(f"ícones + lembrar em {p}")
