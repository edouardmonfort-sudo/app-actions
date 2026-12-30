"""Composition du Nasdaq-100, cours (Yahoo) et taux AAA (FRED)."""
import csv
import io
import math
from datetime import date
from pathlib import Path

import requests

LISTE = Path(__file__).parent.parent / "data" / "nasdaq100.csv"


def composition():
    """Wikipédia si la page est lisible, sinon la dernière liste enregistrée."""
    import pandas as pd
    try:
        r = requests.get("https://en.wikipedia.org/wiki/Nasdaq-100", timeout=30,
                         headers={"User-Agent": "Application personnelle"})
        r.raise_for_status()
        vues = []
        for t in pd.read_html(io.StringIO(r.text)):
            col = {str(c[-1] if isinstance(c, tuple) else c).split("[")[0].strip(): c for c in t.columns}
            tic = next((col[c] for c in ("Ticker", "Symbol", "Ticker symbol") if c in col), None)
            nom = next((col[c] for c in ("Company", "Security", "Name") if c in col), None)
            vues.append((len(t), list(col)[:4]))
            if tic is not None and nom is not None and 95 <= len(t) <= 110:
                lignes = [(str(x).strip(), str(y).strip()) for x, y in zip(t[tic], t[nom])]
                with LISTE.open("w", newline="") as f:
                    csv.writer(f).writerows([("ticker", "nom"), *lignes])
                (LISTE.parent / "liste_date.txt").write_text(date.today().isoformat())
                return lignes
        print("Tables lues :", [v for v in vues if v[0] > 20])
        print("Table Wikipédia introuvable, liste enregistrée utilisée")
    except Exception as e:
        print("Wikipédia indisponible, liste enregistrée utilisée :", type(e).__name__)
    with LISTE.open() as f:
        return [(x["ticker"], x["nom"]) for x in csv.DictReader(f)]


def taux_aaa():
    r = requests.get("https://fred.stlouisfed.org/graph/fredgraph.csv?id=AAA", timeout=60)
    r.raise_for_status()
    lignes = [x for x in csv.reader(io.StringIO(r.text)) if len(x) == 2][1:]
    jour, v = [x for x in lignes if x[1] not in ("", ".")][-1]
    v = float(v)
    if not 1 < v < 20:
        raise ValueError("Taux AAA invraisemblable")
    return v, jour


def cours(tickers):
    """Séries ajustées sur 7 ans : {ticker: {clo, haut, bas, vol, splits, jour}}."""
    import yfinance as yf
    yahoo = {t.replace(".", "-"): t for t in tickers}
    out, reste = {}, list(yahoo)
    for _ in range(3):                       # nouvelle tentative pour les manquants
        if not reste:
            break
        df = yf.download(reste, period="7y", auto_adjust=True, actions=True,
                         group_by="ticker", threads=4, progress=False)
        for y in reste:
            try:
                d = df[y].dropna(subset=["Close", "High", "Low"])
            except KeyError:
                continue
            if len(d) < 60:
                continue
            sp = d["Stock Splits"] if "Stock Splits" in d else []
            out[yahoo[y]] = {
                "clo": d["Close"].tolist(), "haut": d["High"].tolist(), "bas": d["Low"].tolist(),
                "vol": [0 if math.isnan(v) else v for v in d["Volume"].tolist()],
                "splits": [(i.date().isoformat(), float(v)) for i, v in sp.items() if v] if len(sp) else [],
                "jour": d.index[-1].date().isoformat()}
        reste = [y for y in reste if yahoo[y] not in out]
    return out
