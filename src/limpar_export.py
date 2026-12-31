"""
Remove os dados de pacientes de um export ANTES de o enviar para o GitHub.

O repositório é público: nunca envies o export original para data/.

Uso:
    python src/limpar_export.py ~/Downloads/export_01-12-2026_31-12-2026.xlsx
    -> cria data/export_01-12-2026_31-12-2026.xlsx só com as colunas necessárias

Nas entradas, o nome do paciente é trocado por um código anónimo (coluna
"Paciente") e a descrição por um tipo de serviço sem nomes ("Serviço",
"Sessões"). É isso que alimenta a aba KPI.
"""
import re
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from anon import codigo, sem_acentos  # noqa: E402

MANTER = ["Data", "Descrição", "Valor pago", "Tipo", "Status",
          "Categoria", "Método de pagamento"]
COL_PACIENTE = "Paciente/Aluno Associado"
DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def servico(descricao) -> tuple[str, int | None]:
    """'3 Sessões - Fulano' -> ('Pacote 3 sessões', 3). Nunca devolve nomes."""
    d = sem_acentos(descricao).split(" - ")[0]
    m = re.search(r"(\d+)\s*sess", d)
    if m:
        n = int(m.group(1))
        return ("1 sessão", 1) if n == 1 else (f"Pacote {n} sessões", n)
    if "sess" in d:
        return "Sessões (sem nº)", None
    for chave, nome in [("vip", "VIP"), ("avalia", "Avaliação"), ("treino", "Treino"),
                        ("recupera", "Recuperação muscular"), ("massag", "Massagem"),
                        ("osteo", "Osteopatia"), ("loca", "Locação de espaço")]:
        if chave in d:
            return nome, None
    return "Outro", None


def limpar(origem: Path, destino_nome: str | None = None) -> Path:
    df = pd.read_excel(origem)
    falta = [c for c in MANTER if c not in df.columns]
    if falta:
        sys.exit(f"{origem.name}: faltam colunas {falta}")
    removidas = [c for c in df.columns if c not in MANTER]
    out = df[MANTER].copy()
    entrada = out["Tipo"].astype(str).str.lower().str.startswith("en")

    # Entradas: código anónimo do paciente + serviço sem nomes
    serv = df.loc[entrada, "Descrição"].map(servico)
    out["Serviço"] = None
    out["Sessões"] = None
    out.loc[entrada, "Serviço"] = serv.map(lambda t: t[0])
    out.loc[entrada, "Sessões"] = serv.map(lambda t: t[1])
    out["Paciente"] = None
    if COL_PACIENTE in df.columns:
        out.loc[entrada, "Paciente"] = df.loc[entrada, COL_PACIENTE].map(codigo)

    # Descrições de entradas às vezes têm nomes de pacientes ("VIP - Fulano")
    out["Descrição"] = out["Descrição"].astype(object)
    out.loc[entrada, "Descrição"] = "Entrada"

    destino = DATA_DIR / (destino_nome or origem.name)
    DATA_DIR.mkdir(exist_ok=True)
    out.to_excel(destino, index=False, sheet_name="data")
    print(f"{origem.name}: {len(out)} linhas -> {destino}")
    print(f"  colunas removidas: {', '.join(removidas) or 'nenhuma'}")
    return destino


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    for f in sys.argv[1:]:
        limpar(Path(f).expanduser())
