"""Calcul des notes. Fonctions pures : aucun accès réseau, tout est vérifiable à la main."""
import math


def lin(x, bas, haut):
    """0 à `bas`, 1 à `haut`, proportionnel entre les deux (fonctionne aussi si bas > haut)."""
    return max(0.0, min(1.0, (x - bas) / (haut - bas)))


def absent(x):
    return x is None or (isinstance(x, float) and not math.isfinite(x))


def graham(bpa, croissance, aaa, prix, dette_fp, cfg):
    """Valeur = BPA x (8,5 + 2g) x 4,4 / AAA. `croissance` et `aaa` en %."""
    if absent(bpa) or absent(prix) or absent(aaa):
        return None
    g = 0.0 if absent(croissance) else max(0.0, min(cfg["croissance_max"], croissance))
    valeur = max(0.0, bpa * (8.5 + 2 * g) * 4.4 / aaa)
    achat = valeur * (1 - cfg["marge_securite"])
    if valeur == 0:
        score = 0.0
    else:
        r = prix / valeur
        if r <= 1:       # 100 au prix d'achat maximal, 60 à la valeur exacte
            score = 60 + 40 * lin(r, 1, 1 - cfg["marge_securite"])
        else:            # 0 quand le cours atteint deux fois la valeur
            score = 60 * lin(r, 2, 1)
    endettee = not absent(dette_fp) and dette_fp > cfg["dette_fp_max"]
    if endettee:
        score = max(0.0, score - 15)
    return {"score": round(score), "valeur": round(valeur, 2), "achat_max": round(achat, 2),
            "potentiel": round((valeur / prix - 1) * 100, 1), "bpa": round(bpa, 2),
            "croissance": round(g, 1), "dette_fp": None if absent(dette_fp) else round(dette_fp, 2),
            "endettee": endettee}


def canslim(bpa_trim, bpa_annuel, roe, ecart_haut, ratio_volume, force_relative, marche):
    """Croissances et écarts en %. Le critère I (institutionnels) n'est pas noté."""
    crit = [
        ("C", "BPA du trimestre sur un an", bpa_trim, 20, lambda x: lin(x, 0, 25)),
        ("A", "Croissance annuelle sur 3 ans", bpa_annuel, 12, lambda x: lin(x, 0, 25)),
        ("A", "Rentabilité des fonds propres", roe, 8, lambda x: lin(x, 5, 17)),
        ("N", "Écart au plus haut d'un an", ecart_haut, 15, lambda x: lin(x, -40, -15)),
        ("S", "Volume en hausse / en baisse", ratio_volume, 10, lambda x: lin(x, 0.8, 1.3)),
        ("L", "Force relative (1 à 99)", force_relative, 20, lambda x: lin(x, 40, 80)),
        ("M", "Tendance du Nasdaq (0 à 2)", marche, 15, lambda x: x / 2),
    ]
    detail, points, possible = [], 0.0, 0
    for lettre, nom, val, pts, f in crit:
        if absent(val):
            detail.append([lettre, nom, None, None, pts])
            continue
        p = pts * f(val)
        points += p
        possible += pts
        detail.append([lettre, nom, round(val, 2), round(p, 1), pts])
    if possible < 70:   # trop de données absentes pour conclure
        return None
    return {"score": round(points / possible * 100), "detail": detail, "couverture": possible}


def moyenne(serie, n, fin=0):
    s = serie[-n - fin: len(serie) - fin]
    return sum(s) / n if len(s) == n else None


def technique(clo, haut, bas):
    """Séries quotidiennes, de la plus ancienne à la plus récente."""
    if len(clo) < 253:
        return None
    prix, m50, m200, m200_1m = clo[-1], moyenne(clo, 50), moyenne(clo, 200), moyenne(clo, 200, 21)
    mom = (clo[-22] / clo[-253] - 1) * 100    # 12 mois hors dernier mois
    tr = [max(haut[i] - bas[i], abs(haut[i] - clo[i - 1]), abs(bas[i] - clo[i - 1]))
          for i in range(len(clo) - 14, len(clo))]
    score = (35 * (prix > m200) + 20 * (m50 > m200) + 15 * (m200 > m200_1m) + 30 * lin(mom, 0, 30))
    return {"score": round(score), "au_dessus_m200": prix > m200, "m50_sup_m200": m50 > m200,
            "m200_monte": m200 > m200_1m, "m200": round(m200, 2),
            "momentum": round(mom, 1), "atr_pct": round(sum(tr) / 14 / prix * 100, 1)}


def ecart_plus_haut(clo, haut):
    return (clo[-1] / max(haut[-252:]) - 1) * 100


def ratio_volume(clo, vol, n=50):
    """Volume des séances de hausse divisé par celui des séances de baisse."""
    h = sum(vol[i] for i in range(len(clo) - n, len(clo)) if clo[i] > clo[i - 1])
    b = sum(vol[i] for i in range(len(clo) - n, len(clo)) if clo[i] < clo[i - 1])
    return h / b if b else None


def perf_ponderee(clo):
    """Performance sur 3, 6, 9 et 12 mois, le dernier trimestre comptant double."""
    if len(clo) < 253:
        return None
    return sum(p * (clo[-1] / clo[-1 - j] - 1) for p, j in ((.4, 63), (.2, 126), (.2, 189), (.2, 252)))


def rangs(perfs):
    """Classement de 1 à 99 au sein de l'univers."""
    ok = sorted((v, k) for k, v in perfs.items() if not absent(v))
    n = len(ok)
    return {k: round(1 + 98 * i / max(1, n - 1)) for i, (_, k) in enumerate(ok)}


def etat_marche(clo):
    m50, m200 = moyenne(clo, 50), moyenne(clo, 200)
    if m200 is None:
        return None
    return int(clo[-1] > m200) + int(m50 > m200)


def note(g, c, t, cfg):
    """Note finale de 1 à 5. Aucune note si l'une des trois méthodes manque."""
    if g is None or c is None or t is None:
        return None
    s = {"graham": g["score"], "canslim": c["score"], "technique": t["score"]}
    total = sum(s[k] * cfg["poids"][k] for k in s) / sum(cfg["poids"].values())
    return {"total": round(total), "note": 1 + sum(total >= p for p in cfg["paliers"]),
            "desaccord": max(s.values()) - min(s.values()) >= 50}


def noter(brut, aaa, marche, rang, cfg):
    """`brut` : prix, series (clo/haut/bas/vol) et comptes d'une société."""
    clo, haut, bas, vol = brut["clo"], brut["haut"], brut["bas"], brut["vol"]
    f = brut.get("comptes") or {}
    g = graham(f.get("bpa"), f.get("croissance"), aaa, clo[-1], f.get("dette_fp"), cfg)
    assez = len(clo) >= 253
    c = canslim(f.get("bpa_trim"), f.get("bpa_annuel"), f.get("roe"),
                ecart_plus_haut(clo, haut) if assez else None,
                ratio_volume(clo, vol) if assez else None, rang, marche)
    t = technique(clo, haut, bas)
    return {"graham": g, "canslim": c, "technique": t, "note": note(g, c, t, cfg)}
