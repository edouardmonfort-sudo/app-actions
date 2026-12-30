import base64
import json
from datetime import date
from pathlib import Path

import pytest
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from moteur import coffre, ibkr, scores as s, sec

CFG = json.loads((Path(__file__).parent.parent / "config.json").read_text())


def test_graham_exemple_de_la_page():
    g = s.graham(5, 8, 5, 100, None, CFG)
    assert g["valeur"] == 107.80 and g["achat_max"] == 80.85


def test_graham_reperes():
    v = s.graham(5, 8, 5, 1, None, CFG)["valeur"]
    note = lambda p, d=None: s.graham(5, 8, 5, p, d, CFG)["score"]
    assert (note(v * .75), note(v), note(v * 2)) == (100, 60, 0)
    assert note(v, 3) == 45
    assert s.graham(-1, 8, 5, 10, None, CFG)["score"] == 0
    assert s.graham(None, 8, 5, 10, None, CFG) is None


def test_canslim_bornes_et_donnees_absentes():
    assert s.canslim(25, 25, 17, -15, 1.3, 80, 2)["score"] == 100
    assert s.canslim(0, 0, 5, -40, .8, 40, 0)["score"] == 0
    assert s.canslim(None, None, None, -15, 1.3, 80, 2) is None


def test_technique():
    hausse = [100 * 1.002 ** i for i in range(300)]
    assert s.technique(hausse, hausse, hausse)["score"] == 100
    baisse = hausse[::-1]
    assert s.technique(baisse, baisse, baisse)["score"] == 0
    assert s.technique(hausse[:200], hausse[:200], hausse[:200]) is None


def test_note_finale():
    n = lambda a, b, c: s.note({"score": a}, {"score": b}, {"score": c}, CFG)
    assert [n(x, x, x)["note"] for x in (0, 30, 45, 60, 75, 100)] == [1, 2, 3, 4, 5, 5]
    assert n(100, 0, 0)["total"] == 40 and n(100, 0, 0)["desaccord"]
    assert s.note(None, {"score": 1}, {"score": 1}, CFG) is None


def test_rangs():
    r = s.rangs({"a": 1, "b": 3, "c": 2, "d": None})
    assert r == {"a": 1, "c": 50, "b": 99}


def faits():
    """BPA trimestriel 1,2,3,4 puis hausse de 20 % par an ; T4 non publié seul."""
    e = []
    for i, an in enumerate(range(2019, 2026)):
        k = 1.2 ** i
        f = f"{an + 1}-02-10"
        for deb, fin, v in ((f"{an}-01-01", f"{an}-03-31", 1), (f"{an}-04-01", f"{an}-06-30", 2),
                            (f"{an}-07-01", f"{an}-09-30", 3), (f"{an}-01-01", f"{an}-09-30", 6),
                            (f"{an}-01-01", f"{an}-12-31", 10)):
            e.append({"start": deb, "end": fin, "val": v * k, "filed": f, "form": "10-K"})
    usd = lambda v: {"units": {"USD": [{"start": "2025-01-01", "end": "2025-12-31", "val": v, "filed": "2026-02-10"}]}}
    return {"us-gaap": {"EarningsPerShareDiluted": {"units": {"USD/shares": e}}, "NetIncomeLoss": usd(20),
                        "StockholdersEquity": usd(100), "LongTermDebt": usd(50)}}


def test_sec():
    a = sec.analyser(faits(), [], date(2026, 3, 1))
    assert a["bpa"] == pytest.approx(10 * 1.2 ** 6)
    assert a["bpa_trim"] == pytest.approx(20) and a["croissance"] == pytest.approx(20)
    assert a["roe"] == 20 and a["dette_fp"] == .5


def test_sec_division_du_titre():
    avant = sec.analyser(faits(), [], date(2026, 3, 1))
    apres = sec.analyser(faits(), [("2026-02-20", 10.0)], date(2026, 3, 1))
    assert apres["bpa"] == pytest.approx(avant["bpa"] / 10)
    # division entre deux publications : seules les anciennes valeurs sont corrigées
    p = sec.periodes([{"start": "a", "end": "b", "val": 10, "filed": "2024-01-01"},
                      {"start": "c", "end": "d", "val": 1, "filed": "2025-01-01"}], [("2024-06-01", 10)])
    assert p == {("a", "b"): 1, ("c", "d"): 1}


def test_sec_comptes_perimes():
    assert sec.analyser(faits(), [], date(2027, 1, 1)) is None


def test_ibkr():
    x = """<FlexQueryResponse><FlexStatements><FlexStatement><OpenPositions>
    <OpenPosition symbol="BRK B" description="X" assetCategory="STK" position="2" markPrice="10" costBasisPrice="8"
     positionValue="20" fifoPnlUnrealized="4" currency="USD" fxRateToBase="0.5" levelOfDetail="SUMMARY"/>
    <OpenPosition symbol="BRK B" position="2" levelOfDetail="LOT"/>
    </OpenPositions></FlexStatement></FlexStatements></FlexQueryResponse>"""
    p = ibkr.positions(x, "Compte 1")
    assert len(p) == 1 and p[0]["ticker"] == "BRK.B" and p[0]["valeur"] == 10 and p[0]["gain"] == 2


def test_coffre():
    mdp = "une phrase assez longue"
    c = coffre.chiffrer({"é": 1}, mdp, CFG["sel"])
    d = lambda k: base64.b64decode(c[k])
    clair = AESGCM(coffre.cle(mdp, d("sel"))).decrypt(d("iv"), d("donnees"), None)
    assert json.loads(clair) == {"é": 1}
    with pytest.raises(SystemExit):
        coffre.chiffrer({}, "court", CFG["sel"])


def test_sec_trimestres_de_12_et_16_semaines():
    """Calendrier type Costco : 12, 12, 12 puis 16 semaines, 4e trimestre non publié seul."""
    p = {("2025-09-01", "2025-11-23"): 4, ("2025-11-24", "2026-02-15"): 5, ("2026-02-16", "2026-05-10"): 4,
         ("2025-09-01", "2026-05-10"): 13, ("2025-09-01", "2026-08-30"): 19}
    tri, ans = sec.trimestres_annees(p)
    assert dict(tri)["2026-08-30"] == 6 and len(tri) == 4 and ans == [("2026-08-30", 19)]


def test_sec_premier_trimestre_absent():
    p = {("2026-04-01", "2026-06-30"): 2, ("2026-01-01", "2026-06-30"): 5}
    assert dict(sec.trimestres_annees(p)[0]) == {"2026-03-31": 3, "2026-06-30": 2}


def test_sec_bpa_recalcule():
    e = lambda v: [{"start": "2026-01-01", "end": "2026-03-31", "val": v, "filed": "2026-05-01"}]
    f = {"us-gaap": {"NetIncomeLoss": {"units": {"USD": e(100)}},
                     "WeightedAverageNumberOfDilutedSharesOutstanding": {"units": {"shares": e(50)}}}}
    assert sec.bpa_periodes(f, ()) == {("2026-01-01", "2026-03-31"): 2}
