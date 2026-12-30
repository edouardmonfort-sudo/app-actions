"""Fabrique site/demo.json : sociétés et cours inventés, notés par le vrai moteur."""
import json
import random
from pathlib import Path

from moteur.lancer import assembler

random.seed(11)
R = Path(__file__).parent.parent
A = ["Alto", "Brise", "Cobalt", "Delta", "Ember", "Fjord", "Gamme", "Halo", "Iris", "Jade",
     "Kelvo", "Lumen", "Mistral", "Nacre", "Opale", "Prisme", "Quartz", "Rivage", "Silex", "Tundra"]
B = [("Systems", "SY"), ("Bio", "BX"), ("Foods", "FD"), ("Micro", "MC"), ("Cloud", "CL")]


def serie(derive, vol, n=1300, p=100):
    c, h, b, v = [], [], [], []
    for _ in range(n):
        r = random.gauss(derive, vol)
        p *= 1 + r
        c.append(p); h.append(p * (1 + vol / 2)); b.append(p * (1 - vol / 2))
        v.append(1e6 * random.uniform(.6, 1.4) * (1 + 6 * abs(r)))
    return {"clo": c, "haut": h, "bas": b, "vol": v, "splits": [], "jour": "2026-12-29"}


lignes, cours, comptes = [], {"QQQ": serie(.0008, .006)}, {}
for a in A:
    for nom, s in B:
        t = "." + a[:2].upper() + s
        lignes.append((t, f"{a} {nom}"))
        q = random.gauss(0, 1)
        k = cours[t] = serie(.0004 + .0006 * q, random.uniform(.009, .022))
        f = 100 / k["clo"][-1] * random.uniform(.3, 4)
        for z in ("clo", "haut", "bas"):
            k[z] = [x * f for x in k[z]]
        g = random.gauss(11 + 6 * q, 9)
        if random.random() > .06:
            comptes[t] = {"bpa": k["clo"][-1] / random.uniform(9, 48) * (1 if random.random() > .07 else -1),
                          "croissance": g, "bpa_trim": g + random.gauss(3, 12), "bpa_annuel": g + random.gauss(0, 5),
                          "roe": random.uniform(4, 34), "dette_fp": random.choice([.1, .3, .6, 1, 1.4, 2.6]),
                          "arrete": "2026-09-30"}
cfg = json.loads((R / "config.json").read_text())
d = assembler(lignes, cours, comptes, 5.0, "2026-11-01", cfg)
d["demo"] = True
for t in random.sample([x for x in d["titres"] if x["note"]], 7):
    q, pr = random.randint(5, 60), t["prix"] * random.uniform(.7, 1.2)
    d["positions"].append({"compte": "Compte 1", "ticker": t["t"], "nom": t["nom"], "type": "STK", "quantite": q,
                           "cours": t["prix"], "prix_revient": round(pr, 2), "devise": "USD",
                           "valeur": round(q * t["prix"], 2), "gain": round(q * (t["prix"] - pr), 2), "jour": "2026-12-29"})
d["positions"].append({"compte": "Compte 2", "ticker": "FICTIF", "nom": "Société hors Nasdaq-100", "type": "STK",
                       "quantite": 20, "cours": 61.2, "prix_revient": 55.0, "devise": "EUR", "valeur": 1224.0,
                       "gain": 124.0, "jour": "2026-12-29"})
(R / "site" / "demo.json").write_text(json.dumps(d, ensure_ascii=False, allow_nan=False))
from collections import Counter
print(Counter(x["note"]["note"] if x["note"] else None for x in d["titres"]), len({x["t"] for x in d["titres"]}))
