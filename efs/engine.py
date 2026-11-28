"""Moteur de calcul : balance -> Bilan, Compte de résultat, TFT, contrôles."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Dict, List, Tuple

from .model import Balance, Project
from . import rules as R

TOL = 0.5
_TERM = re.compile(r"([+-]?)(\d+)(MD|MC|D|C)")


@lru_cache(maxsize=None)
def parse_rule(rule: str) -> Tuple[Tuple[int, str, str], ...]:
    if not rule:
        return ()
    terms = []
    pos = 0
    for m in _TERM.finditer(rule.replace(" ", "")):
        sign = -1 if m.group(1) == "-" else 1
        terms.append((sign, m.group(2), m.group(3)))
        pos = m.end()
    return tuple(terms)


class View:
    """Lecture d'une balance : soldes finaux (défaut) ou soldes d'ouverture."""

    _MAP_CLOSE = {"D": "sfd", "C": "sfc", "MD": "md", "MC": "mc"}
    _MAP_OPEN = {"D": "sid", "C": "sic", "MD": None, "MC": None}

    def __init__(self, balance: Balance | None, opening: bool = False):
        self.accounts = balance.accounts if balance else []
        self.map = self._MAP_OPEN if opening else self._MAP_CLOSE
        self._cache: Dict[Tuple[str, str], float] = {}

    def get(self, prefix: str, fld: str) -> float:
        key = (prefix, fld)
        if key not in self._cache:
            attr = self.map[fld]
            self._cache[key] = 0.0 if attr is None else sum(
                getattr(a, attr) for a in self.accounts if a.num.startswith(prefix))
        return self._cache[key]

    def eval(self, rule: str) -> float:
        return sum(s * self.get(p, f) for s, p, f in parse_rule(rule))


class EmptyView(View):
    def __init__(self):
        super().__init__(None)


def _sum_refs(values: Dict[str, float], refs) -> float:
    total = 0.0
    for r in refs:
        if r.startswith("-"):
            total -= values.get(r[1:], 0.0)
        else:
            total += values.get(r, 0.0)
    return total


# ---------------------------------------------------------------------------
@dataclass
class PeriodResult:
    cr: Dict[str, float] = field(default_factory=dict)
    brut: Dict[str, float] = field(default_factory=dict)
    amort: Dict[str, float] = field(default_factory=dict)
    net: Dict[str, float] = field(default_factory=dict)      # actif net
    passif: Dict[str, float] = field(default_factory=dict)
    tft: Dict[str, float] = field(default_factory=dict)
    computed: Dict[str, float] = field(default_factory=dict)  # valeurs avant saisie manuelle


@dataclass
class Results:
    N: PeriodResult
    N1: PeriodResult
    N2: PeriodResult            # bilan d'ouverture N-1 (pour le TFT N-1)
    has_n1: bool
    has_n1_cr: bool
    overrides: Dict[str, float]
    controls: List[dict] = field(default_factory=list)
    unmapped: List[dict] = field(default_factory=list)

    def period(self, p: str) -> PeriodResult:
        return self.N if p == "N" else self.N1

    def value(self, stmt: str, ref: str, col: str) -> float:
        """col: N | N1 | brut_N | amort_N | net_N | net_N1"""
        if stmt == "ACTIF":
            kind, per = col.split("_")
            pr = self.period(per)
            return getattr(pr, kind).get(ref, 0.0)
        pr = self.period(col)
        return {"PASSIF": pr.passif, "CR": pr.cr, "TFT": pr.tft}[stmt].get(ref, 0.0)

    def is_overridden(self, stmt: str, ref: str, col: str) -> bool:
        return f"{stmt}|{ref}|{col}" in self.overrides


# ---------------------------------------------------------------------------
def _ov(overrides, key, computed_store, value):
    computed_store[key] = value
    return overrides.get(key, value)


def compute_cr(view: View, per: str, ov: dict, out: PeriodResult) -> None:
    v: Dict[str, float] = {}
    for ref, _lab, _note, typ, rule in R.RESULTAT:
        if typ == "L":
            v[ref] = _ov(ov, f"CR|{ref}|{per}", out.computed, view.eval(rule))
        else:
            v[ref] = _sum_refs(v, rule)
    out.cr = v


def compute_bilan(view: View, per: str, ov: dict, out: PeriodResult, show_n1: bool) -> None:
    brut, amort, net = {}, {}, {}
    for ref, _lab, _note, typ, rb, ra in R.ACTIF:
        if typ != "L":
            continue
        b, a = view.eval(rb), view.eval(ra or "")
        if per == "N":
            b = _ov(ov, f"ACTIF|{ref}|brut_N", out.computed, b)
            a = _ov(ov, f"ACTIF|{ref}|amort_N", out.computed, a)
            n = b - a
        else:
            n = b - a
            if show_n1:
                n = _ov(ov, f"ACTIF|{ref}|net_N1", out.computed, n)
                a = b - n
        brut[ref], amort[ref], net[ref] = b, a, n
    for ref, _lab, _note, typ, refs, _ in R.ACTIF:
        if typ == "T":
            brut[ref] = _sum_refs(brut, refs)
            amort[ref] = _sum_refs(amort, refs)
            net[ref] = _sum_refs(net, refs)
    out.brut, out.amort, out.net = brut, amort, net

    p: Dict[str, float] = {}
    for ref, _lab, _note, typ, rule in R.PASSIF:
        if typ == "L":
            val = view.eval(rule)
        elif typ == "CR":
            val = out.cr.get(rule, 0.0)
        else:
            continue
        p[ref] = _ov(ov, f"PASSIF|{ref}|{per}", out.computed, val) if show_n1 or per == "N" else val
    for ref, _lab, _note, typ, refs in R.PASSIF:
        if typ == "T":
            p[ref] = _sum_refs(p, refs)
    out.passif = p


def _actif_rule(ref: str, idx: int) -> str:
    for row in R.ACTIF:
        if row[0] == ref:
            return row[idx] or ""
    raise KeyError(ref)


def _passif_rule(ref: str) -> str:
    for row in R.PASSIF:
        if row[0] == ref:
            return row[4]
    raise KeyError(ref)


def compute_tft(cur: View, prev: View, cb: PeriodResult, pb: PeriodResult,
                per: str, ov: dict, enabled: bool) -> None:
    """cur/prev : vues balance fin / début de période ; cb/pb : bilans correspondants."""
    def d(rule: str) -> float:
        return cur.eval(rule) - prev.eval(rule)

    def dnet(*refs):
        return sum(cb.net.get(r, 0.0) - pb.net.get(r, 0.0) for r in refs)

    def dbrut(*refs):
        return sum(cb.brut.get(r, 0.0) - pb.brut.get(r, 0.0) for r in refs)

    def dpas(*refs):
        return sum(cb.passif.get(r, 0.0) - pb.passif.get(r, 0.0) for r in refs)

    cr = cb.cr
    t: Dict[str, float] = {}
    t["ZA"] = (pb.net.get("BT", 0.0)) - (pb.passif.get("DT", 0.0))
    # CAFG = EBE + produits/charges financiers encaissables + HAO encaissables
    #        - participation - impôts, retraitée des cessions courantes (654/754)
    t["FA"] = (cr.get("XD", 0) + cr.get("TK", 0) + cr.get("TM", 0) + cr.get("RM", 0)
               + cur.eval("84C-84D+88C-88D") + cur.eval("-83D+83C")
               + cr.get("RQ", 0) + cr.get("RS", 0)
               + cur.eval("654D-654C") - cur.eval("754C-754D"))
    t["FB"] = -(dbrut("BA") - d("485D"))
    t["FC"] = -dbrut("BB")
    t["FD"] = -(dbrut("BG") - d("414D+458D+467D+4494D+4751D"))
    t["FE"] = (dpas("DI", "DJ", "DK", "DM") + d("484C+488C")
               - d("404C+4752C+467C"))
    t["FF"] = -(dnet("AD") + cur.eval("6812D+6913D+811D+6541D")) + d("4811C+4821C+4041C")
    t["FG"] = -(dnet("AI", "AP") + cur.eval("6813D+6914D+812D+6542D") - d("106C")) \
        + d("4812C+4822C+4042C")
    t["FH"] = -(d("26D+27D") + cur.eval("816D")) + d("4813C")
    t["FI"] = cur.eval("821C+822C+7541C+7542C") - d("4851D+4852D+4141D+4142D")
    t["FJ"] = cur.eval("826C") - d("4856D+4143D")
    cap = d("101C+102C+103C+104C+105C") + d("109C-109D")
    t["FK"] = max(cap, 0.0)
    t["FM"] = min(cap, 0.0)
    t["FL"] = d("14C") + cur.eval("799C") - d("4582D+4494D")
    prev_result = prev.eval("13C-13D")
    t["FN"] = -max(0.0, prev_result - dpas("CF", "CG", "CH"))
    d1 = d("161C+162C+1661C+1662C")
    d2 = dpas("DA", "DB") - d1
    t["FO"] = max(d1, 0.0)
    t["FP"] = max(d2, 0.0)
    t["FQ"] = min(d1, 0.0) + min(d2, 0.0)

    for ref, _lab, _note, typ, refs in R.TFT:
        if typ == "L":
            val = t.get(ref, 0.0) if enabled else 0.0
            t[ref] = _ov(ov, f"TFT|{ref}|{per}", cb.computed, val)
    for ref, _lab, _note, typ, refs in R.TFT:
        if typ == "T":
            t[ref] = _sum_refs(t, refs)
    t["CTRL"] = cb.net.get("BT", 0.0) - cb.passif.get("DT", 0.0)
    cb.tft = t


# ---------------------------------------------------------------------------
def compute(project: Project) -> Results:
    ov = project.overrides
    has_n1 = not project.balance_n1.is_empty()
    vN = View(project.balance_n)
    # Sans balance N-1 : bilan N-1 reconstitué à partir des soldes d'ouverture de N
    vN1 = View(project.balance_n1) if has_n1 else View(project.balance_n, opening=True)
    vN2 = View(project.balance_n1, opening=True) if has_n1 else EmptyView()

    N, N1, N2 = PeriodResult(), PeriodResult(), PeriodResult()
    compute_cr(vN, "N", ov, N)
    compute_cr(vN1 if has_n1 else EmptyView(), "N1", ov, N1)
    N2.cr = {}
    compute_bilan(vN, "N", ov, N, True)
    if not has_n1:
        # Résultat N-1 : solde du compte 13 dans les soldes d'ouverture
        N1.cr["XI"] = vN1.eval("13C-13D")
    compute_bilan(vN1, "N1", ov, N1, True)
    compute_bilan(vN2, "N2", {}, N2, False)
    compute_tft(vN, vN1, N, N1, "N", ov, True)
    compute_tft(vN1, vN2, N1, N2, "N1", ov, has_n1)

    res = Results(N=N, N1=N1, N2=N2, has_n1=has_n1, has_n1_cr=has_n1, overrides=ov)
    res.unmapped = unmapped_accounts(project.balance_n, "N") + (
        unmapped_accounts(project.balance_n1, "N-1") if has_n1 else [])
    res.controls = run_controls(project, res)
    return res


# ---------------------------------------------------------------------------
def _coverage(num: str, rules_list, fld: str, signed: bool) -> int:
    cov = 0
    for rule in rules_list:
        for s, p, f in parse_rule(rule):
            if f == fld and num.startswith(p):
                cov += s if signed else 1
    return cov


def unmapped_accounts(balance: Balance, label: str) -> List[dict]:
    bilan_rules = [r[4] for r in R.ACTIF if r[3] == "L"] + \
                  [r[5] for r in R.ACTIF if r[3] == "L" and r[5]] + \
                  [r[4] for r in R.PASSIF if r[3] == "L"]
    cr_rules = [r[4] for r in R.RESULTAT if r[3] == "L"]
    out = []
    for a in balance.accounts:
        if not a.num or a.num[0] not in "12345678":
            continue
        is_bilan = a.num[0] in "12345"
        for fld, amount in (("D", a.sfd), ("C", a.sfc)):
            if abs(amount) < TOL:
                continue
            if is_bilan:
                cov = abs(_coverage(a.num, bilan_rules, fld, True))
            else:
                cov = _coverage(a.num, cr_rules, fld, False)
            if cov != 1:
                if is_bilan and a.num.startswith("13"):
                    why = "Compte 13 : le résultat du bilan est repris du compte de résultat"
                elif cov == 0:
                    why = "Solde non repris dans les états financiers"
                else:
                    why = f"Solde repris {cov} fois"
                out.append({"balance": label, "num": a.num, "label": a.label,
                            "side": "Débit" if fld == "D" else "Crédit",
                            "amount": amount, "why": why})
    return out


def _status(diff: float, level="err") -> str:
    return "ok" if abs(diff) < TOL else level


def run_controls(project: Project, res: Results) -> List[dict]:
    C: List[dict] = []

    def add(cat, label, a, b, status=None, detail="", level="err"):
        diff = a - b
        C.append({"cat": cat, "label": label, "a": a, "b": b, "diff": diff,
                  "status": status or _status(diff, level), "detail": detail})

    for name, bal in (("Balance N", project.balance_n), ("Balance N-1", project.balance_n1)):
        if bal.is_empty():
            C.append({"cat": name, "label": "Balance non renseignée", "a": 0, "b": 0, "diff": 0,
                      "status": "warn" if name == "Balance N-1" else "err",
                      "detail": "Importez ou saisissez la balance."})
            continue
        t = bal.totals()
        add(name, "Équilibre des soldes initiaux (Débit = Crédit)", t["sid"], t["sic"])
        add(name, "Équilibre des mouvements (Débit = Crédit)", t["md"], t["mc"])
        add(name, "Équilibre des soldes finaux (Débit = Crédit)", t["sfd"], t["sfc"])
        bad = [a for a in bal.accounts
               if abs((a.sid - a.sic + a.md - a.mc) - (a.sfd - a.sfc)) >= TOL]
        C.append({"cat": name, "label": "Cohérence SI + mouvements = SF par compte",
                  "a": len(bad), "b": 0, "diff": len(bad),
                  "status": "ok" if not bad else "warn",
                  "detail": ", ".join(a.num for a in bad[:12]) + (" …" if len(bad) > 12 else "")})
        neg = [a for a in bal.accounts if min(a.sid, a.sic, a.md, a.mc, a.sfd, a.sfc) < -TOL]
        C.append({"cat": name, "label": "Montants négatifs dans la balance",
                  "a": len(neg), "b": 0, "diff": len(neg),
                  "status": "ok" if not neg else "warn",
                  "detail": ", ".join(a.num for a in neg[:12])})

    if not project.balance_n1.is_empty() and not project.balance_n.is_empty():
        idx = {a.num: a for a in project.balance_n1.accounts}
        gaps = []
        for a in project.balance_n.accounts:
            if a.num[:1] in "6789":
                continue
            p = idx.get(a.num)
            prev = (p.sfd - p.sfc) if p else 0.0
            if abs((a.sid - a.sic) - prev) >= TOL:
                gaps.append(a.num)
        C.append({"cat": "Continuité", "label": "Soldes initiaux N = soldes finaux N-1 (classes 1 à 5)",
                  "a": len(gaps), "b": 0, "diff": len(gaps),
                  "status": "ok" if not gaps else "warn",
                  "detail": ", ".join(gaps[:12])})

    add("Bilan", "Total Actif net N = Total Passif N", res.N.net["BZ"], res.N.passif["DZ"])
    add("Bilan", "Total Actif net N-1 = Total Passif N-1", res.N1.net["BZ"], res.N1.passif["DZ"])
    bal_result = View(project.balance_n).eval("13C-13D")
    if abs(bal_result) >= TOL:
        add("Résultat", "Résultat du compte de résultat N = solde du compte 13 (balance N)",
            res.N.cr["XI"], bal_result, level="warn",
            detail="Le compte 13 ne doit être soldé qu'après affectation ; vérifier l'écriture.")
    add("TFT", "Trésorerie nette au 31/12 N (TFT) = Trésorerie actif - passif (bilan)",
        res.N.tft["ZH"], res.N.tft["CTRL"], level="warn",
        detail="Un écart indique une incohérence balance/états ou un flux à saisir manuellement.")
    if res.has_n1:
        add("TFT", "Trésorerie nette au 31/12 N-1 (TFT) = Trésorerie bilan N-1",
            res.N1.tft["ZH"], res.N1.tft["CTRL"], level="warn")
    add("TFT", "Trésorerie au 1er janvier N = trésorerie au 31/12 N-1",
        res.N.tft["ZA"], res.N1.tft["CTRL"])
    n_un = len(res.unmapped)
    C.append({"cat": "Affectation", "label": "Comptes de la balance non (ou doublement) repris",
              "a": n_un, "b": 0, "diff": n_un, "status": "ok" if not n_un else "warn",
              "detail": ", ".join(f"{u['num']} ({u['balance']})" for u in res.unmapped[:10])})
    return C


def indicators(res: Results) -> List[Tuple[str, float, float, str]]:
    """Indicateurs de gestion : (libellé, N, N-1, format) ; format 'm' montant, '%' ratio."""
    def ind(pr: PeriodResult):
        cr, a, p = pr.cr, pr.net, pr.passif
        ca = cr.get("XB", 0.0)
        fr = p.get("DF", 0) - a.get("AZ", 0)
        bfr = a.get("BK", 0) - p.get("DP", 0)
        tn = a.get("BT", 0) - p.get("DT", 0)

        def pct(x, y):
            return x / y if abs(y) > TOL else 0.0
        return {
            "Chiffre d'affaires": (ca, "m"),
            "Marge commerciale": (cr.get("XA", 0), "m"),
            "Valeur ajoutée": (cr.get("XC", 0), "m"),
            "Excédent brut d'exploitation": (cr.get("XD", 0), "m"),
            "Résultat d'exploitation": (cr.get("XE", 0), "m"),
            "Résultat net": (cr.get("XI", 0), "m"),
            "Capacité d'autofinancement (CAFG)": (pr.tft.get("FA", 0), "m"),
            "Total bilan": (a.get("BZ", 0), "m"),
            "Capitaux propres": (p.get("CP", 0), "m"),
            "Fonds de roulement": (fr, "m"),
            "Besoin en fonds de roulement": (bfr, "m"),
            "Trésorerie nette": (tn, "m"),
            "Taux de marge commerciale (XA / TA)": (pct(cr.get("XA", 0), cr.get("TA", 0)), "%"),
            "Taux d'EBE (XD / CA)": (pct(cr.get("XD", 0), ca), "%"),
            "Rentabilité nette (RN / CA)": (pct(cr.get("XI", 0), ca), "%"),
            "Rentabilité financière (RN / CP)": (pct(cr.get("XI", 0), p.get("CP", 0)), "%"),
            "Autonomie financière (CP / Total passif)": (pct(p.get("CP", 0), p.get("DZ", 0)), "%"),
            "Liquidité générale (AC + TA) / (PC + TP)":
                (pct(a.get("BK", 0) + a.get("BT", 0), p.get("DP", 0) + p.get("DT", 0)), "x"),
        }
    iN, iN1 = ind(res.N), ind(res.N1)
    return [(k, iN[k][0], iN1[k][0], iN[k][1]) for k in iN]


def line_detail(project: Project, stmt: str, ref: str, col: str) -> List[dict]:
    """Détail des comptes composant une ligne (pour l'audit / drill-down)."""
    per = col.split("_")[-1]
    if per == "N":
        bal, opening = project.balance_n, False
    elif not project.balance_n1.is_empty():
        bal, opening = project.balance_n1, False
    else:
        bal, opening = project.balance_n, True
    rules_: List[Tuple[str, str]] = []
    if stmt == "ACTIF":
        row = next(r for r in R.ACTIF if r[0] == ref)
        if row[3] != "L":
            return []
        kind = col.split("_")[0]
        if kind in ("brut", "net"):
            rules_.append(("Brut", row[4]))
        if kind in ("amort", "net"):
            rules_.append(("Amort./Dépréc.", row[5] or ""))
    elif stmt == "PASSIF":
        row = next(r for r in R.PASSIF if r[0] == ref)
        if row[3] == "L":
            rules_.append(("", row[4]))
    elif stmt == "CR":
        row = next(r for r in R.RESULTAT if r[0] == ref)
        if row[3] == "L":
            rules_.append(("", row[4]))
    out = []
    names = {"D": "Solde débiteur", "C": "Solde créditeur", "MD": "Mouvement débit", "MC": "Mouvement crédit"}
    attr_close = {"D": "sfd", "C": "sfc", "MD": "md", "MC": "mc"}
    attr_open = {"D": "sid", "C": "sic"}
    for part, rule in rules_:
        sign_part = -1 if (stmt == "ACTIF" and part.startswith("Amort") and col.startswith("net")) else 1
        for s, p, f in parse_rule(rule):
            attr = (attr_open if opening else attr_close).get(f)
            if not attr:
                continue
            for a in bal.accounts:
                if a.num.startswith(p):
                    amt = getattr(a, attr)
                    if abs(amt) >= TOL:
                        out.append({"part": part, "num": a.num, "label": a.label, "rule": f"{'-' if s < 0 else '+'}{p}{f}",
                                    "field": names[f], "amount": amt, "contrib": s * sign_part * amt})
    return out
