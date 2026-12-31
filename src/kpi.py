"""
KPIs da Rekovery para a aba KPI.

Fontes (ambas já anónimas):
  - exports financeiros (data/*.xlsx): faturamento, pacientes pagantes, novos,
    retorno, serviços vendidos, métodos de pagamento;
  - fichas semanais (data/atendimentos/*.csv): atendimentos por profissional,
    tipo, dia da semana e hora.
"""
from __future__ import annotations

from datetime import date
from pathlib import Path

import pandas as pd

MESES_PT = ["Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho", "Julho",
            "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro"]
DIAS = ["Segunda", "Terça", "Quarta", "Quinta", "Sexta", "Sábado", "Domingo"]


def _rank(serie_n, serie_v=None, top=12):
    out = []
    for nome, n in serie_n.sort_values(ascending=False).items():
        item = {"nome": str(nome), "n": int(n)}
        if serie_v is not None:
            item["valor"] = round(float(serie_v.get(nome, 0)), 2)
        out.append(item)
    if serie_v is not None:
        out.sort(key=lambda x: -x["valor"])
    return out[:top]


def ler_atendimentos(pasta: Path) -> pd.DataFrame:
    cols = ["data", "hora", "profissional", "paciente", "novo", "prof_paciente", "tipo"]
    fs = sorted(pasta.glob("*.csv")) if pasta.exists() else []
    frames = [pd.read_csv(f, dtype=str) for f in fs]
    frames = [f for f in frames if len(f)]
    if not frames:
        return pd.DataFrame(columns=cols + ["mes"])
    at = pd.concat(frames, ignore_index=True).drop_duplicates()
    at["data"] = pd.to_datetime(at["data"], errors="coerce")
    at = at.dropna(subset=["data"])
    at["mes"] = at["data"].dt.strftime("%Y-%m")
    at["hora"] = pd.to_numeric(at["hora"], errors="coerce")
    print(f"  atendimentos: {len(at)} em {len(fs)} ficha(s)")
    return at


def construir_kpi(df: pd.DataFrame, hoje: date, pasta_atend: Path) -> dict:
    conf = df[df["status"].str.lower().isin(["confirmado", ""])].copy()
    ent = conf[conf["tipo"].str.lower().str.startswith("en")].copy()
    sai = conf[conf["tipo"].str.lower().str.startswith("sa")]
    ent["paciente"] = ent["paciente"].fillna("").astype(str).replace("nan", "")
    ent["servico"] = ent["servico"].fillna("Sem detalhe").astype(str)
    tem_pac = bool((ent["paciente"] != "").any())
    at = ler_atendimentos(pasta_atend)

    # 1.º mês em que cada paciente pagou (novo = 1.º pagamento nos dados)
    com_pac = ent[ent["paciente"] != ""]
    primeiro = com_pac.groupby("paciente")["mes"].min() if tem_pac else pd.Series(dtype=str)

    meses = sorted(set(df["mes"]) | set(at["mes"]))
    base = meses[0] if meses else None
    out, anteriores = {}, None
    for k in meses:
        ano, mm = int(k[:4]), int(k[5:])
        e, s = ent[ent["mes"] == k], sai[sai["mes"] == k]
        fat, saidas = float(e["valor"].sum()), float(s["valor"].sum())
        n_rec = int((e["valor"] > 0).sum())
        pacs = set(e.loc[e["paciente"] != "", "paciente"])
        novos = {p for p in pacs if primeiro.get(p) == k}
        retorno = None
        if anteriores:
            retorno = round(len(pacs & anteriores) / len(anteriores) * 100, 1)
        sess = pd.to_numeric(e["sessoes"], errors="coerce")
        m = {
            "label": f"{MESES_PT[mm - 1]} {ano}",
            "faturamento": round(fat, 2), "saidas": round(saidas, 2),
            "resultado": round(fat - saidas, 2),
            "margem": round((fat - saidas) / fat * 100, 1) if fat else None,
            "recebimentos": n_rec,
            "ticket": round(fat / n_rec, 2) if n_rec else None,
            "pacientes": len(pacs) if tem_pac else None,
            "novos": (len(novos) if k != base else None) if tem_pac else None,
            "recorrentes": (len(pacs - novos) if k != base else None) if tem_pac else None,
            "retorno": retorno,
            "receita_paciente": round(fat / len(pacs), 2) if pacs else None,
            "sessoes_vendidas": int(sess.sum()) if sess.notna().any() else None,
            "avaliacoes": int(e["servico"].eq("Avaliação").sum()),
            "servicos": _rank(e.groupby("servico").size(), e.groupby("servico")["valor"].sum()),
            "categorias": _rank(e.groupby("categoria").size(), e.groupby("categoria")["valor"].sum()),
            "metodos": _rank(e.groupby("metodo").size(), e.groupby("metodo")["valor"].sum()),
            "ate": e["data"].max().strftime("%d/%m") if len(e) else None,
            "atend": None,
        }
        a = at[at["mes"] == k]
        if len(a):
            pac_at = a["paciente"].nunique()
            dias = a["data"].dt.date.nunique()
            profs = []
            for nome, g in a.groupby("profissional"):
                profs.append({
                    "nome": nome, "n": int(len(g)),
                    "proprios": int((g["prof_paciente"] == nome).sum()),
                    "pacientes": int(g["paciente"].nunique()),
                    "novos": int(g.loc[g["novo"] == "Sim", "paciente"].nunique()),
                })
            profs.sort(key=lambda x: -x["n"])
            dsem = a["data"].dt.dayofweek.value_counts()
            horas = a["hora"].dropna().astype(int).value_counts().sort_index()
            m["atend"] = {
                "total": int(len(a)),
                "de": a["data"].min().strftime("%d/%m"), "ate": a["data"].max().strftime("%d/%m"),
                "pacientes": int(pac_at),
                "novos": int(a.loc[a["novo"] == "Sim", "paciente"].nunique()),
                "por_paciente": round(len(a) / pac_at, 1) if pac_at else None,
                "dias": int(dias), "por_dia": round(len(a) / dias, 1) if dias else None,
                "receita_atend": round(fat / len(a), 2) if fat else None,
                "profissionais": profs,
                "tipos": _rank(a.groupby("tipo").size()),
                "dias_semana": [{"nome": DIAS[i], "n": int(dsem.get(i, 0))} for i in range(7) if dsem.get(i, 0)],
                "horas": [{"nome": f"{h}h", "n": int(n)} for h, n in horas.items()],
            }
        out[k] = m
        anteriores = pacs if tem_pac else None

    atual = pd.Period(hoje, "M").strftime("%Y-%m")
    return {"meses": out, "mes_atual": atual if atual in out else (meses[-1] if meses else None),
            "mes_base": base, "hoje": hoje.isoformat()}
