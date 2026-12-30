"""Comptes officiels publiés à la SEC (EDGAR) : BPA, ROE, dette."""
import time
from datetime import date

import requests

J = date.fromisoformat


def telecharger(tickers, contact):
    s = requests.Session()
    s.headers["User-Agent"] = f"Application personnelle {contact}"   # exigé par la SEC
    r = s.get("https://www.sec.gov/files/company_tickers.json", timeout=30)
    r.raise_for_status()
    cik = {v["ticker"]: v["cik_str"] for v in r.json().values()}
    for t in tickers:
        k = cik.get(t) or cik.get(t.replace(".", "-"))
        faits = None
        for essai in range(3):
            if not k:
                break
            try:
                r = s.get(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{k:010d}.json", timeout=60)
                if r.status_code == 404:
                    break
                r.raise_for_status()
                faits = r.json().get("facts", {})
                break
            except requests.RequestException:
                time.sleep(3 * (essai + 1))
        yield t, faits
        time.sleep(0.2)


def valeurs(faits, tag, unite):
    return faits.get("us-gaap", {}).get(tag, {}).get("units", {}).get(unite, [])


def periodes(entrees, splits=()):
    """Dernière valeur publiée pour chaque période, ramenée au nombre d'actions actuel."""
    der = {}
    for e in entrees:
        if "start" not in e:
            continue
        k = (e["start"], e["end"])
        if k not in der or e["filed"] > der[k]["filed"]:
            der[k] = e
    out = {}
    for k, e in der.items():
        v = e["val"]
        for jour, ratio in splits:
            if jour > e["filed"] and ratio > 0:
                v /= ratio
        out[k] = v
    return out


def duree(k):
    return (J(k[1]) - J(k[0])).days


def trimestres_annees(p):
    ans = {k[1]: v for k, v in p.items() if 345 <= duree(k) <= 385}
    tri = {k[1]: v for k, v in p.items() if 75 <= duree(k) <= 105}
    for (deb, fin), v in p.items():          # le 4e trimestre n'est pas publié seul
        if 345 <= duree((deb, fin)) <= 385 and fin not in tri:
            neuf = [w for k, w in p.items() if k[0] == deb and 255 <= duree(k) <= 290]
            if neuf:
                tri[fin] = v - neuf[0]
    return sorted(tri.items()), sorted(ans.items())


def tcam(ans, n):
    """Croissance annuelle moyenne en % sur n ans ; None si la base est négative."""
    if len(ans) <= n:
        return None
    a, b = ans[-1 - n][1], ans[-1][1]
    if a <= 0:
        return None
    return -100.0 if b <= 0 else ((b / a) ** (1 / n) - 1) * 100


def diagnostic(faits):
    """Pourquoi un titre n'a pas de comptes exploitables (affiché dans le journal)."""
    if not faits:
        return "aucun fichier SEC"
    u = faits.get("us-gaap", {}).get("EarningsPerShareDiluted", {}).get("units", {})
    if "USD/shares" not in u:
        return f"référentiels {list(faits)}, unités du BPA {list(u)}"
    tri, ans = trimestres_annees(periodes(u["USD/shares"]))
    return f"{len(tri)} trimestres, derniers {[d for d, _ in tri[-4:]]}, dernier exercice {ans[-1][0] if ans else None}"


def dernier(faits, tag, jour, max_jours=420):
    e = [x for x in valeurs(faits, tag, "USD") if (jour - J(x["end"])).days <= max_jours]
    return max(e, key=lambda x: (x["end"], x["filed"]))["val"] if e else None


def analyser(faits, splits, jour):
    if not faits:
        return None
    ent = valeurs(faits, "EarningsPerShareDiluted", "USD/shares") \
        or valeurs(faits, "EarningsPerShareBasicAndDiluted", "USD/shares")
    tri, ans = trimestres_annees(periodes(ent, splits))
    if len(tri) < 4 or (jour - J(tri[-1][0])).days > 200:     # absent ou périmé
        return None
    q = tri[-4:]
    if (J(q[-1][0]) - J(q[0][0])).days > 290:                 # trimestre manquant
        return None
    out = {"bpa": sum(v for _, v in q), "arrete": tri[-1][0]}
    an_avant = [v for d, v in tri if 345 <= (J(tri[-1][0]) - J(d)).days <= 385]
    if an_avant and an_avant[0] > 0:
        out["bpa_trim"] = (tri[-1][1] / an_avant[0] - 1) * 100
    elif tri[-1][1] <= 0:
        out["bpa_trim"] = -100.0
    out["bpa_annuel"] = tcam(ans, 3)
    out["croissance"] = next((x for x in (tcam(ans, n) for n in (5, 4, 3)) if x is not None), None)

    fp = dernier(faits, "StockholdersEquity", jour)
    rn = sorted((k[1], v) for k, v in periodes(valeurs(faits, "NetIncomeLoss", "USD")).items()
                if 345 <= duree(k) <= 385)
    if fp and fp > 0:
        if rn and (jour - J(rn[-1][0])).days <= 460:
            out["roe"] = rn[-1][1] / fp * 100
        lt = dernier(faits, "LongTermDebtNoncurrent", jour)
        dette = lt + (dernier(faits, "LongTermDebtCurrent", jour) or 0) if lt is not None \
            else dernier(faits, "LongTermDebt", jour)
        if dette is not None:
            out["dette_fp"] = dette / fp
    elif fp is not None:
        out["dette_fp"] = 99.0      # fonds propres négatifs : traité comme très endetté
    return out
