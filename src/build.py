"""
Rekovery · Checklist de despesas
--------------------------------
Lê os exports em data/*.xlsx, compara as saídas com config/orcamento.yaml
e gera um site estático em site/index.html.

Uso:
    python src/build.py                 # usa a data de hoje (fuso do config)
    python src/build.py --hoje 2026-11-15   # simula outro dia (testes)
"""
from __future__ import annotations

import argparse
import calendar
import json
import re
import sys
import unicodedata
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from icones import copiar_assets, injetar  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
CONFIG = ROOT / "config" / "orcamento.yaml"
TEMPLATE = ROOT / "src" / "template.html"
OUT_DIR = ROOT / "site"

MESES_PT = ["Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho", "Julho",
            "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro"]

# Colunas do export que usamos. Dados de pacientes NUNCA são lidos.
COLS = {
    "Data": "data",
    "Descrição": "descricao",
    "Valor pago": "valor",
    "Tipo": "tipo",
    "Status": "status",
    "Categoria": "categoria",
    "Método de pagamento": "metodo",
}


def norm(txt) -> str:
    """minúsculas e sem acentos, para comparar descrições."""
    if txt is None or (isinstance(txt, float) and pd.isna(txt)):
        return ""
    txt = unicodedata.normalize("NFKD", str(txt))
    return "".join(c for c in txt if not unicodedata.combining(c)).lower().strip()


# ---------------------------------------------------------------- leitura
def ler_exports() -> pd.DataFrame:
    ficheiros = sorted(DATA_DIR.glob("*.xlsx"))
    ficheiros = [f for f in ficheiros if not f.name.startswith("~$")]
    if not ficheiros:
        sys.exit("Nenhum export .xlsx encontrado em data/")

    frames = []
    for f in ficheiros:
        df = pd.read_excel(f, usecols=lambda c: c in COLS)
        falta = set(COLS) - set(df.columns)
        if falta:
            sys.exit(f"{f.name}: faltam colunas {sorted(falta)}")
        df = df.rename(columns=COLS)
        df["data"] = pd.to_datetime(df["data"], dayfirst=True, errors="coerce")
        df = df.dropna(subset=["data"])
        if not df.empty:
            frames.append(df)
        print(f"  lido {f.name}: {len(df)} linhas")

    # Exports com períodos sobrepostos: o export que chega mais longe no
    # tempo manda no seu intervalo de datas (não se apagam lançamentos
    # iguais legítimos, ex.: dois "1 sessão 30€" no mesmo dia).
    frames.sort(key=lambda d: (d["data"].max(), len(d)))
    final = pd.DataFrame()
    for d in frames:
        ini, fim = d["data"].min(), d["data"].max()
        if not final.empty:
            final = final[(final["data"] < ini) | (final["data"] > fim)]
        final = pd.concat([final, d], ignore_index=True)
    df = final
    df["valor"] = pd.to_numeric(df["valor"], errors="coerce").fillna(0.0)
    df = df.dropna(subset=["data"])
    df["status"] = df["status"].fillna("").astype(str)
    df["mes"] = df["data"].dt.strftime("%Y-%m")
    return df


# ---------------------------------------------------------- classificação
def preparar_itens(cfg: dict) -> list[dict]:
    itens = []
    for i, it in enumerate(cfg.get("itens", [])):
        if it["grupo"] not in cfg["grupos"]:
            sys.exit(f"Item '{it['nome']}' usa grupo inexistente '{it['grupo']}'")
        itens.append({
            **it,
            "id": i,
            "_cats": {norm(c) for c in it.get("categorias", [])},
            "_re": re.compile(it["descricao"]) if it.get("descricao") else None,
        })
    return itens


def classificar(row, itens, cat_map, grupo_padrao):
    desc, cat = norm(row["descricao"]), norm(row["categoria"])
    for it in itens:
        if cat in it["_cats"] or (it["_re"] and it["_re"].search(desc)):
            return it["id"], it["grupo"], True
    grupo = cat_map.get(cat)
    if grupo:
        return None, grupo, True
    return None, grupo_padrao, False


# --------------------------------------------------------------- cálculo
def dia_vencimento(ano: int, mes: int, dia: int) -> date:
    ultimo = calendar.monthrange(ano, mes)[1]
    return date(ano, mes, min(int(dia), ultimo))


def status_item(pago: float, previsto: float, venc: date, hoje: date,
                opcional: bool) -> tuple[str, int | None]:
    """devolve (status, dias_para_vencer)."""
    if pago > 0:
        if previsto and pago > previsto * 1.10:
            return "acima", None
        return "pago", None
    if opcional:
        return "opcional", None
    dias = (venc - hoje).days
    if dias < 0:
        return "atrasado", dias
    return "pendente", dias


def construir(df: pd.DataFrame, cfg: dict, hoje: date) -> dict:
    itens = preparar_itens(cfg)
    cat_map = {norm(k): v for k, v in cfg.get("categorias_para_grupo", {}).items()}
    grupo_padrao = cfg.get("grupo_padrao", "Extra")
    grupos_cfg = cfg["grupos"]

    conf = df[df["status"].str.lower().isin(["confirmado", ""])]
    saidas = conf[conf["tipo"].str.lower().str.startswith("sa")].copy()
    entradas = conf[conf["tipo"].str.lower().str.startswith("en")]

    cls = saidas.apply(lambda r: classificar(r, itens, cat_map, grupo_padrao),
                       axis=1, result_type="expand")
    saidas[["item", "grupo", "classificado"]] = cls

    # meses: do primeiro lançamento até max(último lançamento, mês atual)
    primeiro = df["data"].min().to_period("M")
    ultimo = max(df["data"].max().to_period("M"), pd.Period(hoje, "M"))
    meses = pd.period_range(primeiro, ultimo, freq="M")

    out = {}
    for p in meses:
        chave = p.strftime("%Y-%m")
        s_mes = saidas[saidas["mes"] == chave]
        fat = float(entradas.loc[entradas["mes"] == chave, "valor"].sum())

        # --- checklist
        lista = []
        for it in itens:
            if it.get("meses") and p.month not in it["meses"]:
                continue
            lanc = s_mes[s_mes["item"] == it["id"]]
            pago = float(lanc["valor"].sum())
            venc = dia_vencimento(p.year, p.month, it["dia"])
            st, dias = status_item(pago, float(it["previsto"]), venc, hoje,
                                   bool(it.get("opcional")))
            if st == "opcional":
                continue  # opcional e não pago: não aparece
            lista.append({
                "nome": it["nome"], "grupo": it["grupo"],
                "previsto": float(it["previsto"]), "pago": round(pago, 2),
                "vencimento": venc.isoformat(), "status": st, "dias": dias,
                "datas_pagamento": sorted({d.strftime("%d/%m") for d in lanc["data"]}),
            })

        # --- grupos
        grupos = []
        for nome, g in grupos_cfg.items():
            gasto = float(s_mes.loc[s_mes["grupo"] == nome, "valor"].sum())
            teto = float(g.get("teto", 0))
            dinamico = round(fat * float(g.get("meta_pct", 0)) / 100, 2)
            grupos.append({
                "nome": nome, "gasto": round(gasto, 2), "teto": teto,
                "meta_pct": float(g.get("meta_pct", 0)),
                "teto_dinamico": dinamico,
                "pct": round(gasto / teto * 100, 1) if teto else None,
            })

        # --- lançamentos (só saídas; sem dados de pacientes)
        nomes_itens = {it["id"]: it["nome"] for it in itens}
        lancs = [{
            "data": r.data.strftime("%d/%m"),
            "ordem": r.data.strftime("%Y%m%d"),
            "descricao": str(r.descricao),
            "valor": round(float(r.valor), 2),
            "categoria": "" if pd.isna(r.categoria) else str(r.categoria),
            "metodo": "" if pd.isna(r.metodo) else str(r.metodo),
            "grupo": r.grupo,
            "item": nomes_itens.get(r.item) if pd.notna(r.item) else None,
            "classificado": bool(r.classificado),
        } for r in s_mes.sort_values("data", ascending=False).itertuples()]

        out[chave] = {
            "label": f"{MESES_PT[p.month - 1]} {p.year}",
            "entradas": round(fat, 2),
            "saidas": round(float(s_mes["valor"].sum()), 2),
            "teto_total": round(sum(g["teto"] for g in grupos), 2),
            "checklist": lista,
            "grupos": grupos,
            "lancamentos": lancs,
        }

    tz = ZoneInfo(cfg.get("fuso_horario", "Europe/Lisbon"))
    return {
        "gerado_em": datetime.now(tz).strftime("%d/%m/%Y %H:%M"),
        "hoje": hoje.isoformat(),
        "mes_atual": pd.Period(hoje, "M").strftime("%Y-%m"),
        "moeda": cfg.get("moeda", "€"),
        "meses": out,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--hoje", help="AAAA-MM-DD (simula a data de hoje)")
    args = ap.parse_args()

    cfg = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))
    tz = ZoneInfo(cfg.get("fuso_horario", "Europe/Lisbon"))
    hoje = date.fromisoformat(args.hoje) if args.hoje else datetime.now(tz).date()

    print(f"Rekovery checklist · hoje = {hoje}")
    df = ler_exports()
    dados = construir(df, cfg, hoje)

    OUT_DIR.mkdir(exist_ok=True)
    copiar_assets()
    html = TEMPLATE.read_text(encoding="utf-8").replace(
        "/*__DADOS__*/null", json.dumps(dados, ensure_ascii=False))
    (OUT_DIR / "index.html").write_text(injetar(html), encoding="utf-8")

    # Página manual do Léo (só configuração; os gastos ficam no navegador)
    cfg_leo_path = ROOT / "config" / "leo.yaml"
    if cfg_leo_path.exists():
        cfg_leo = yaml.safe_load(cfg_leo_path.read_text(encoding="utf-8"))
        html_leo = (ROOT / "src" / "template_leo.html").read_text(encoding="utf-8").replace(
            "/*__CONFIG__*/null", json.dumps(cfg_leo, ensure_ascii=False))
        (OUT_DIR / "leo.html").write_text(injetar(html_leo), encoding="utf-8")
        print(f"  página do Léo gerada em {OUT_DIR / 'leo.html'}")

    m = dados["meses"][dados["mes_atual"]]
    atrasados = [c["nome"] for c in m["checklist"] if c["status"] == "atrasado"]
    print(f"  {m['label']}: saídas {m['saidas']:.2f} / teto {m['teto_total']:.2f}")
    print(f"  atrasados: {', '.join(atrasados) or 'nenhum'}")
    print(f"  site gerado em {OUT_DIR / 'index.html'}")


if __name__ == "__main__":
    main()
