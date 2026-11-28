"""Tests : les montants N calculés doivent correspondre à la liasse Excel d'origine."""
import os

import pytest

from efs.engine import compute, line_detail
from efs.importer import import_liasse, rows_to_balance
from efs.model import Project

XLSX = os.path.join(os.path.dirname(__file__), "..", "exemples", "BILAN_EXEMPLE.xlsx")


@pytest.fixture(scope="module")
def proj():
    if not os.path.exists(XLSX):
        pytest.skip("Classeur d'exemple absent (données client non publiées)")
    p, _ = import_liasse(XLSX)
    return p


def test_import(proj):
    assert proj.entity.denomination
    assert proj.entity.fin_exercice == "2025-12-31"
    assert len(proj.balance_n.accounts) == 72
    assert len(proj.balance_n1.accounts) == 68


def test_bilan_n_matches_excel(proj):
    r = compute(proj)
    # Valeurs de la feuille ACTIF / PASSIF du classeur (colonne N)
    assert r.N.brut["BZ"] == 1144923250
    assert r.N.amort["BZ"] == 118486015
    assert r.N.net["BZ"] == 1026437235
    assert r.N.net["AI"] == 20585479
    assert r.N.passif["CP"] == 351447237
    assert r.N.passif["DP"] == 251835754
    assert r.N.passif["DT"] == 423154244
    assert r.N.passif["DZ"] == 1026437235


def test_cr_n_matches_excel(proj):
    r = compute(proj)
    expected = {"XA": 107935659, "XB": 771286269, "XC": 68597392, "XD": 62044269,
                "XE": 52653301, "XF": -7718806, "XI": 44934495}
    for k, v in expected.items():
        assert r.N.cr[k] == pytest.approx(v), k
    assert r.N.tft["FA"] == pytest.approx(54325463)  # CAFG identique au TBFT


def test_n1_is_computed(proj):
    r = compute(proj)
    assert r.N1.net["BB"] == 208338455
    assert r.N1.cr["XB"] == 623536050
    assert r.N.tft["ZA"] == pytest.approx(-37886788)


def test_override_and_reload(proj, tmp_path):
    proj.overrides["TFT|FN|N"] = -1000
    r = compute(proj)
    assert r.N.tft["FN"] == -1000 and r.is_overridden("TFT", "FN", "N")
    f = tmp_path / "t.efs"
    proj.save(str(f))
    r2 = compute(Project.load(str(f)))
    assert r2.N.tft["FN"] == -1000
    proj.overrides.clear()


def test_detail(proj):
    rows = line_detail(proj, "ACTIF", "AM", "net_N")
    assert sum(x["contrib"] for x in rows) == pytest.approx(20585479)


def test_generic_balance_header():
    rows = [["Compte", "Libellé", "Solde débiteur", "Solde créditeur"],
            [601100, "Achats", 1000, None], [701100, "Ventes", None, 1500], [521000, "Banque", 500, None]]
    b = rows_to_balance(rows)
    assert [a.num for a in b.accounts] == ["601100", "701100", "521000"]
    p = Project(balance_n=b)
    r = compute(p)
    assert r.N.cr["XI"] == 500
