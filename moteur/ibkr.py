"""Positions IBKR par le Flex Web Service : lecture de rapports, aucun ordre possible."""
import time
import xml.etree.ElementTree as ET

import requests

BASE = "https://ndcdyn.interactivebrokers.com/AccountManagement/FlexWebService/"


def appel(chemin, jeton, q):
    try:
        r = requests.get(BASE + chemin, params={"t": jeton, "q": q, "v": 3}, timeout=60,
                         headers={"User-Agent": "Python"})
        r.raise_for_status()
        return r.text
    except requests.RequestException as e:   # l'URL contient le jeton : ne jamais l'afficher
        raise RuntimeError(f"IBKR injoignable ({type(e).__name__})") from None


def rapport(jeton, requete, attente=10):
    x = ET.fromstring(appel("SendRequest", jeton, requete))
    if x.findtext("Status") != "Success":
        raise RuntimeError(f"IBKR refuse la requête : code {x.findtext('ErrorCode')}, {x.findtext('ErrorMessage')}")
    ref = x.findtext("ReferenceCode")
    for _ in range(12):
        time.sleep(attente)
        txt = appel("GetStatement", jeton, ref)
        x = ET.fromstring(txt)
        if x.tag == "FlexQueryResponse":
            return txt
        if x.findtext("ErrorCode") not in ("1018", "1019"):    # 1019 : rapport en préparation
            raise RuntimeError(f"IBKR : code {x.findtext('ErrorCode')}, {x.findtext('ErrorMessage')}")
    raise RuntimeError("IBKR : rapport toujours en préparation")


def positions(xml, compte):
    out = []
    n = lambda a, k: float((a.get(k) or "0").replace(",", ""))
    for p in ET.fromstring(xml).iter("OpenPosition"):
        if p.get("levelOfDetail", "SUMMARY").upper() != "SUMMARY":
            continue
        fx = n(p, "fxRateToBase") or 1.0
        out.append({"compte": compte, "ticker": (p.get("symbol") or "").strip().replace(" ", "."),
                    "nom": p.get("description") or "", "type": p.get("assetCategory") or "",
                    "quantite": n(p, "position"), "cours": n(p, "markPrice"),
                    "prix_revient": n(p, "costBasisPrice"), "devise": p.get("currency") or "",
                    "valeur": round(n(p, "positionValue") * fx, 2),
                    "gain": round(n(p, "fifoPnlUnrealized") * fx, 2), "jour": p.get("reportDate") or ""})
    return out
