"""
Remove os dados de pacientes de um export ANTES de o enviar para o GitHub.

O repositório é público: nunca envies o export original para data/.

Uso:
    python src/limpar_export.py ~/Downloads/export_01-12-2026_31-12-2026.xlsx
    -> cria data/export_01-12-2026_31-12-2026.xlsx só com as colunas necessárias
"""
import sys
from pathlib import Path

import pandas as pd

MANTER = ["Data", "Descrição", "Valor pago", "Tipo", "Status",
          "Categoria", "Método de pagamento"]
DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def limpar(origem: Path) -> Path:
    df = pd.read_excel(origem)
    falta = [c for c in MANTER if c not in df.columns]
    if falta:
        sys.exit(f"{origem.name}: faltam colunas {falta}")
    removidas = [c for c in df.columns if c not in MANTER]
    df = df[MANTER].copy()
    # Descrições de entradas às vezes têm nomes de pacientes
    # ("VIP - Fulano"). O site só usa o total das entradas, por isso apagamos.
    entrada = df["Tipo"].astype(str).str.lower().str.startswith("en")
    df["Descrição"] = df["Descrição"].astype(object)
    df.loc[entrada, "Descrição"] = "Entrada"
    destino = DATA_DIR / origem.name
    DATA_DIR.mkdir(exist_ok=True)
    df.to_excel(destino, index=False, sheet_name="data")
    print(f"{origem.name}: {len(df)} linhas -> {destino}")
    print(f"  colunas removidas: {', '.join(removidas) or 'nenhuma'}")
    return destino


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    for f in sys.argv[1:]:
        limpar(Path(f).expanduser())
