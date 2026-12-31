"""
Converte as fichas semanais de atendimentos em ficheiros anónimos para a aba KPI.

O repositório é público: nunca envies as fichas originais (têm nomes de pacientes).

Uso:
    python src/limpar_fichas.py "~/repasse rk"/ficha_semanal_*.xlsx
    -> cria data/atendimentos/<nome da ficha>.csv (um por ficha)

Lê todas as abas de colaborador (as que têm "Colaborador:" na célula A3 e não
são modelo). Cada atendimento fica com: data, hora, quem atendeu, código anónimo
do paciente, se é novo no mês, o profissional do paciente e o tipo.
"""
import re
import sys
from pathlib import Path

import openpyxl
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from anon import codigo  # noqa: E402

OUT_DIR = Path(__file__).resolve().parent.parent / "data" / "atendimentos"


def ler_ficha(f: Path) -> pd.DataFrame:
    wb = openpyxl.load_workbook(f, data_only=True)
    linhas = []
    for ws in wb:
        if "modelo" in ws.title.lower() or str(ws["A3"].value or "").strip() != "Colaborador:":
            continue
        if str(ws["A5"].value or "").strip() != "Nº" or str(ws["D5"].value or "").strip() != "Paciente":
            continue  # aba de vendas ou outro formato
        colab = str(ws["B3"].value or ws.title).strip()
        for r in ws.iter_rows(min_row=6, max_col=7, values_only=True):
            _, data, hora, paciente, novo, prof, tipo = r
            if not hasattr(data, "year") or not paciente or not str(paciente).strip():
                continue
            linhas.append({
                "data": data.strftime("%Y-%m-%d"),
                "hora": hora.hour if hasattr(hora, "hour") else "",
                "profissional": colab,
                "paciente": codigo(paciente),
                "novo": "Sim" if str(novo or "").strip().lower().startswith("s") else "Não",
                "prof_paciente": str(prof or "").strip() or colab,
                "tipo": str(tipo or "").strip() or "Outro",
            })
    return pd.DataFrame(linhas)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for arg in sys.argv[1:]:
        f = Path(arg).expanduser()
        if f.name.startswith("~$"):
            continue
        df = ler_ficha(f)
        nome = re.sub(r"[^A-Za-z0-9_-]+", "_", f.stem).strip("_") + ".csv"
        df.to_csv(OUT_DIR / nome, index=False)
        por = df.groupby("profissional").size().to_dict() if len(df) else {}
        print(f"{f.name}: {len(df)} atendimentos {por} -> data/atendimentos/{nome}")
