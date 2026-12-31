"""
Códigos anónimos de pacientes (o repositório é público: nomes nunca saem do Mac).

Cada nome vira um código tipo "P-3f9a1c2e", sempre igual para o mesmo nome, o
que permite contar pacientes, novos e retorno sem saber quem são. O código usa
um segredo guardado no ficheiro .salt (fica só no computador, nunca vai para o
GitHub). Sem o mesmo .salt os códigos mudam e a contagem de novos deixa de bater.
"""
import hashlib
import re
import secrets
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SALT_FILE = ROOT / ".salt"


def _salt() -> str:
    if not SALT_FILE.exists():
        SALT_FILE.write_text(secrets.token_hex(16), encoding="utf-8")
        print(f"  criado {SALT_FILE.name} (guarda este ficheiro; não vai para o GitHub)")
    return SALT_FILE.read_text(encoding="utf-8").strip()


def sem_acentos(txt) -> str:
    txt = unicodedata.normalize("NFKD", str(txt))
    return "".join(c for c in txt if not unicodedata.combining(c)).lower().strip()


def codigo(nome) -> str:
    """Nome -> código anónimo ('' se não houver nome)."""
    if nome is None or str(nome).strip() == "" or str(nome).lower() == "nan":
        return ""
    chave = re.sub(r"\s+", " ", sem_acentos(nome))
    return "P-" + hashlib.sha256((_salt() + chave).encode()).hexdigest()[:8]
