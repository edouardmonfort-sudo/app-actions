"""Mise à jour quotidienne : python -m moteur.lancer"""
import json
import os
from datetime import date, datetime, timezone
from pathlib import Path

from . import coffre, ibkr, marche, scores, sec

RACINE = Path(__file__).parent.parent


def courbe(clo):
    """Un an de cours, un point par semaine, avec la moyenne 200 jours."""
    n = len(clo)
    pts = [i for i in range(n - 1, max(-1, n - 253), -5)][::-1]
    arr = lambda x: None if x is None else float(f"{x:.5g}")
    return {"c": [arr(clo[i]) for i in pts], "m": [arr(scores.moyenne(clo, 200, n - 1 - i)) for i in pts]}


def assembler(lignes, cours, comptes, aaa, aaa_jour, cfg):
    etat = scores.etat_marche(cours["QQQ"]["clo"])
    rang = scores.rangs({t: scores.perf_ponderee(cours[t]["clo"]) for t, _ in lignes if t in cours})
    titres = []
    for t, nom in lignes:
        if t not in cours:
            titres.append({"t": t, "nom": nom, "prix": None, "note": None,
                           "graham": None, "canslim": None, "technique": None})
            continue
        c = cours[t]
        n = scores.noter({**c, "comptes": comptes.get(t)}, aaa, etat, rang.get(t), cfg)
        titres.append({"t": t, "nom": nom, "prix": round(c["clo"][-1], 2),
                       "var": round((c["clo"][-1] / c["clo"][-2] - 1) * 100, 2),
                       "courbe": courbe(c["clo"]),
                       "arrete": (comptes.get(t) or {}).get("arrete"), **n})
    return {"maj": datetime.now(timezone.utc).isoformat(timespec="minutes"), "seance": cours["QQQ"]["jour"],
            "aaa": aaa, "aaa_mois": aaa_jour[:7], "marche": etat, "cfg": {k: cfg[k] for k in cfg if k != "sel"},
            "titres": titres, "positions": [], "alertes": []}


def controler(titres):
    """Compare le BPA sur 4 trimestres calculé ici à celui affiché par Yahoo."""
    import yfinance as yf
    ecarts, n = [], 0
    for x in titres:
        if x["graham"]:
            try:
                y = yf.Ticker(x["t"].replace(".", "-")).info.get("trailingEps")
            except Exception:
                y = None
            if y:
                n += 1
                b = x["graham"]["bpa"]
                if abs(b - y) > max(.05, .05 * abs(y)):
                    ecarts.append(f"{x['t']} SEC {b} ({x['arrete']}) Yahoo {y}")
    print(f"Contrôle BPA : {n} comparés, {len(ecarts)} écarts de plus de 5 %")
    for e in ecarts:
        print("Écart :", e)


def main():
    cfg = json.loads((RACINE / "config.json").read_text())
    mdp = os.environ.get("MOT_DE_PASSE") or exit("Secret MOT_DE_PASSE absent")
    contact = os.environ.get("SEC_CONTACT") or exit("Secret SEC_CONTACT absent (ton e-mail, exigé par la SEC)")
    lignes = marche.composition()
    tickers = [t for t, _ in lignes]
    aaa, aaa_jour = marche.taux_aaa()
    cours = marche.cours([*tickers, "QQQ"])
    if "QQQ" not in cours or len(cours) < 0.9 * len(tickers):
        exit(f"Cours incomplets ({len(cours)} sur {len(tickers) + 1}) : rien n'est publié")
    comptes = {}
    for t, faits in sec.telecharger(tickers, contact):
        try:
            comptes[t] = sec.analyser(faits, cours.get(t, {}).get("splits", []), date.today())
        except (KeyError, ValueError, ZeroDivisionError) as e:
            print("Comptes illisibles", t, type(e).__name__)
        if not comptes.get(t):
            print("Sans comptes :", t, "-", sec.diagnostic(faits))
    d = assembler(lignes, cours, comptes, aaa, aaa_jour, cfg)
    notes = sum(1 for x in d["titres"] if x["note"])
    print(f"{notes} titres notés sur {len(tickers)}")
    for x in d["titres"]:
        if not x["note"]:
            print("Non noté :", x["t"], [k for k in ("prix", "graham", "canslim", "technique") if x[k] is None],
                  len(cours.get(x["t"], {}).get("clo", [])), "séances")
    if notes < 0.7 * len(tickers):
        exit("Trop de titres sans note : rien n'est publié")
    age = (date.today() - date.fromisoformat((RACINE / "data" / "liste_date.txt").read_text().strip())).days
    if age > 100:
        d["alertes"].append(f"La composition du Nasdaq-100 date de {age} jours, elle est à vérifier.")
    if os.environ.get("CONTROLE") == "true":
        controler(d["titres"])
    for i, nom in ((1, "Compte 1"), (2, "Compte 2")):
        j, q = os.environ.get(f"IBKR_JETON_{i}"), os.environ.get(f"IBKR_REQUETE_{i}")
        if j and q:
            try:
                d["positions"] += ibkr.positions(ibkr.rapport(j, q), nom)
            except Exception as e:           # les notes restent utiles sans le portefeuille
                msg = str(e) if isinstance(e, RuntimeError) else type(e).__name__
                d["alertes"].append(f"{nom} : {msg}")
                print("::warning::Portefeuille", nom, "non lu")
    (RACINE / "site" / "donnees.enc.json").write_text(json.dumps(coffre.chiffrer(d, mdp, cfg["sel"])))


if __name__ == "__main__":
    main()
