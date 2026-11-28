"""Import des balances et de l'identification depuis Excel (.xlsx) ou CSV."""
from __future__ import annotations

import csv
import datetime as dt
import unicodedata
from typing import List, Optional, Tuple

from .model import Account, Balance, Entity, Project


def _norm(s) -> str:
    s = "" if s is None else str(s)
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return " ".join(s.lower().replace(".", " ").replace("_", " ").split())


def _num(v) -> float:
    if v is None or v == "":
        return 0.0
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip().replace(" ", "").replace(" ", "").replace(",", ".")
    if s.startswith("#"):
        return 0.0
    try:
        return float(s)
    except ValueError:
        return 0.0


def _acc_num(v) -> Optional[str]:
    if v is None:
        return None
    if isinstance(v, float):
        if v != int(v):
            return None
        v = int(v)
    s = str(v).strip().replace(" ", "")
    return s if s.isdigit() else None


# Colonnes reconnues dans l'en-tête -> champ
_HEADER_KEYS = [
    ("num", ("compte", "cpte", "n compte", "numero", "account")),
    ("label", ("intitule", "libelle", "designation", "nom")),
    ("sid", ("s i debit", "si debit", "solde initial debit", "debit initial", "an debit", "ouverture debit")),
    ("sic", ("s i credit", "si credit", "solde initial credit", "credit initial", "an credit", "ouverture credit")),
    ("md", ("mouv debit", "mouvements debit", "mvt debit", "mouvement debit", "debit periode")),
    ("mc", ("mouv credit", "mouvements credit", "mvt credit", "mouvement credit", "credit periode")),
    ("sfd", ("s f debit", "sf debit", "solde final debit", "solde debiteur", "debit final", "solde debit")),
    ("sfc", ("s f credit", "sf credit", "solde final credit", "solde crediteur", "credit final", "solde credit")),
]
_DEFAULT_ORDER = ["num", "label", "sid", "sic", "md", "mc", "sfd", "sfc"]


def _detect_columns(header: List) -> Optional[dict]:
    cols = {}
    for i, h in enumerate(header):
        n = _norm(h)
        if not n:
            continue
        for fld, keys in _HEADER_KEYS:
            if fld in cols:
                continue
            if any(n == k or n.startswith(k) for k in keys):
                cols[fld] = i
                break
    return cols if "num" in cols and len(cols) >= 4 else None


def rows_to_balance(rows: List[List]) -> Balance:
    """Convertit des lignes brutes (avec ou sans en-tête) en balance."""
    cols, start = None, 0
    for i, r in enumerate(rows[:15]):
        c = _detect_columns(list(r))
        if c:
            cols, start = c, i + 1
            break
    if cols is None:
        cols = {f: i for i, f in enumerate(_DEFAULT_ORDER)}
    accounts: List[Account] = []
    for r in rows[start:]:
        r = list(r) + [None] * 10
        num = _acc_num(r[cols["num"]])
        if not num:
            continue
        a = Account(num=num, label=str(r[cols["label"]] or "").strip() if "label" in cols else "")
        for f in ("sid", "sic", "md", "mc", "sfd", "sfc"):
            if f in cols:
                setattr(a, f, _num(r[cols[f]]))
        if "sfd" not in cols and "sfc" not in cols:
            a.recompute_final()
        accounts.append(a)
    # Fusion des doublons éventuels
    merged = {}
    for a in accounts:
        if a.num in merged:
            m = merged[a.num]
            for f in ("sid", "sic", "md", "mc", "sfd", "sfc"):
                setattr(m, f, getattr(m, f) + getattr(a, f))
        else:
            merged[a.num] = a
    return Balance(list(merged.values()))


def list_sheets(path: str) -> List[str]:
    import openpyxl
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    names = wb.sheetnames
    wb.close()
    return names


def read_sheet_rows(path: str, sheet: str) -> List[List]:
    if path.lower().endswith((".csv", ".txt")):
        with open(path, newline="", encoding="utf-8-sig") as f:
            sample = f.read(4096)
            f.seek(0)
            try:
                dialect = csv.Sniffer().sniff(sample, delimiters=";,\t")
            except csv.Error:
                dialect = csv.excel
                dialect.delimiter = ";"
            return [row for row in csv.reader(f, dialect)]
    import openpyxl
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    ws = wb[sheet]
    rows = [list(r[:20]) for r in ws.iter_rows(values_only=True)]
    wb.close()
    return rows


def import_balance(path: str, sheet: Optional[str] = None) -> Balance:
    return rows_to_balance(read_sheet_rows(path, sheet or ""))


def _date(v) -> str:
    if isinstance(v, (dt.datetime, dt.date)):
        return v.strftime("%Y-%m-%d")
    return str(v or "")


def _read_entity(wb) -> Entity:
    """Lit la feuille ENTITE de la liasse (libellés en colonnes A/D, valeurs en B/E)."""
    e = Entity()
    if "ENTITE" not in wb.sheetnames:
        return e
    ws = wb["ENTITE"]
    pairs = {}
    for row in ws.iter_rows(values_only=True):
        row = list(row) + [None] * 6
        for li, vi in ((0, 1), (3, 4)):
            if row[li] is not None:
                pairs[_norm(row[li])] = row[vi]
        # email placé sous le libellé
    def get(*keys):
        for k, v in pairs.items():
            if any(key in k for key in keys):
                if v not in (None, ""):
                    return v
        return None
    e.denomination = str(get("denomination") or "")
    e.sigle = str(get("sigle") or "")
    e.ncc = str(get("contribuable") or "")
    e.ntd = str(get("teledeclarant") or "")
    e.rccm = str(get("rccm") or "")
    e.cnps = str(get("cnps") or "")
    e.adresse = str(get("adresse") or "")
    e.ville = str(get("ville") or "")
    e.pays = str(get("pays") or e.pays)
    e.activite = str(get("profession", "activite") or "")
    e.telephone = str(get("telephone") or "")
    e.signataire = str(get("signataire") or "")
    e.debut_exercice = _date(get("debut d'exercice", "debut d exercice", "debut"))
    e.fin_exercice = _date(get("fin d'exercice", "fin d exercice", "exercice clos"))
    e.date_creation = _date(get("date de creation"))
    try:
        e.duree_mois = int(get("nombre de mois", "duree") or 12)
    except (TypeError, ValueError):
        e.duree_mois = 12
    # email : cellule sous "EMAIL"
    for row in ws.iter_rows(min_col=1, max_col=1):
        c = row[0]
        if _norm(c.value) == "email":
            below = ws.cell(row=c.row + 1, column=1).value
            if below:
                e.email = str(below)
    return e


def import_liasse(path: str) -> Tuple[Project, List[str]]:
    """Importe un classeur de liasse SYSCOHADA (feuilles ENTITE, BALANCE N, BALANCE N-1)."""
    import openpyxl
    wb = openpyxl.load_workbook(path, data_only=True)
    log: List[str] = []
    p = Project()
    p.entity = _read_entity(wb)
    if p.entity.denomination:
        log.append(f"Identification : {p.entity.denomination}")

    def find_sheet(*cands):
        norm = {_norm(n): n for n in wb.sheetnames}
        for c in cands:
            if _norm(c) in norm:
                return norm[_norm(c)]
        return None

    sn = find_sheet("BALANCE N", "BALANCE", "BAL N")
    sn1 = find_sheet("BALANCE N-1", "BALANCE N1", "BAL N-1")
    for sheet, attr in ((sn, "balance_n"), (sn1, "balance_n1")):
        if not sheet:
            continue
        ws = wb[sheet]
        rows = [list(r[:20]) for r in ws.iter_rows(values_only=True)]
        bal = rows_to_balance(rows)
        setattr(p, attr, bal)
        log.append(f"{sheet} : {len(bal.accounts)} comptes importés")
    if not sn:
        log.append("Aucune feuille « BALANCE N » trouvée : utilisez l'import de balance.")
    return p, log
