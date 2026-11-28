"""Exports : classeur Excel mis en forme et document HTML (pour PDF / impression)."""
from __future__ import annotations

import datetime as dt
import html
from typing import List

from .engine import Results, indicators
from .model import Project, APP_NAME
from . import rules as R


def fmt(v: float, blank_zero: bool = True) -> str:
    if v is None:
        return ""
    v = round(v)
    if v == 0 and blank_zero:
        return "-"
    s = f"{abs(v):,.0f}".replace(",", " ")
    return f"({s})" if v < 0 else s


def fmt_date(iso: str) -> str:
    try:
        return dt.date.fromisoformat(iso[:10]).strftime("%d/%m/%Y")
    except (ValueError, TypeError):
        return iso or ""


# ---------------------------------------------------------------------------
# Lignes tabulaires communes (utilisées par l'UI, Excel et HTML)
# ---------------------------------------------------------------------------
def statement_rows(stmt: str, res: Results):
    """Retourne (en-têtes, lignes). Ligne = dict(ref, label, note, kind, values[], cols[])."""
    rows = []
    if stmt == "ACTIF":
        headers = ["RÉF", "ACTIF", "NOTE", "BRUT", "AMORT. ET DÉPRÉC.", "NET", "NET N-1"]
        for ref, lab, note, typ, _b, _a in R.ACTIF:
            rows.append(dict(ref=ref, label=lab, note=note, kind=typ,
                             cols=["brut_N", "amort_N", "net_N", "net_N1"],
                             values=[res.N.brut[ref], res.N.amort[ref], res.N.net[ref], res.N1.net[ref]]))
    elif stmt == "PASSIF":
        headers = ["RÉF", "PASSIF", "NOTE", "NET N", "NET N-1"]
        for ref, lab, note, typ, _r in R.PASSIF:
            rows.append(dict(ref=ref, label=lab, note=note, kind=typ, cols=["N", "N1"],
                             values=[res.N.passif[ref], res.N1.passif[ref]]))
    elif stmt == "CR":
        headers = ["RÉF", "LIBELLÉS", "NOTE", "NET N", "NET N-1"]
        for ref, lab, note, typ, _r in R.RESULTAT:
            rows.append(dict(ref=ref, label=lab, note=note, kind=typ, cols=["N", "N1"],
                             values=[res.N.cr[ref], res.N1.cr[ref]]))
    elif stmt == "TFT":
        headers = ["RÉF", "LIBELLÉS", "", "EXERCICE N", "EXERCICE N-1"]
        for ref, lab, note, typ, _r in R.TFT:
            vals = [None, None] if typ == "S" else [res.N.tft[ref], res.N1.tft[ref]]
            rows.append(dict(ref="" if typ == "S" else ("" if ref == "BF" else ref),
                             key=ref, label=lab, note=note, kind=typ, cols=["N", "N1"], values=vals))
        rows.append(dict(ref="", key="CTRL", label="Contrôle : Trésorerie actif - Trésorerie passif (bilan)",
                         note="", kind="C", cols=["N", "N1"],
                         values=[res.N.tft["CTRL"], res.N1.tft["CTRL"]]))
        rows.append(dict(ref="", key="ECART", label="Écart (à justifier)", note="", kind="C",
                         cols=["N", "N1"],
                         values=[res.N.tft["ZH"] - res.N.tft["CTRL"],
                                 res.N1.tft["ZH"] - res.N1.tft["CTRL"]]))
    else:
        raise KeyError(stmt)
    for r in rows:
        r.setdefault("key", r["ref"])
    return headers, rows


MAJOR_TOTALS = {"AZ", "BK", "BT", "BZ", "CP", "DF", "DP", "DT", "DZ", "XI", "ZB", "ZC", "ZF", "ZG", "ZH",
                "XA", "XB", "XC", "XD", "XE", "XF", "XG", "XH"}


# ---------------------------------------------------------------------------
# HTML (impression / PDF)
# ---------------------------------------------------------------------------
_CSS = """
body { font-family: 'Arial'; font-size: 8.5pt; color: #111; }
h1 { font-size: 12pt; text-align: center; margin: 2px 0 6px 0; letter-spacing: 1px; }
h2 { font-size: 10pt; margin: 4px 0; }
table { border-collapse: collapse; width: 100%; }
td, th { border: 1px solid #444; padding: 2px 4px; }
th { background: #1F4E79; color: white; font-weight: bold; text-align: center; }
td.n { text-align: right; white-space: nowrap; }
td.c { text-align: center; }
tr.T td { font-weight: bold; background: #DDEBF7; }
tr.M td { font-weight: bold; background: #BDD7EE; }
tr.S td { font-weight: bold; font-style: italic; background: #F2F2F2; }
tr.C td { font-style: italic; color: #444; }
table.id td { border: none; padding: 1px 4px; }
.small { font-size: 7.5pt; color: #333; }
.ok { color: #2E7D32; font-weight: bold; } .warn { color: #E65100; font-weight: bold; }
.err { color: #C62828; font-weight: bold; }
"""


def _id_block(p: Project, title: str) -> str:
    e = p.entity
    esc = html.escape
    return f"""
<table class="id">
<tr><td><b>Dénomination sociale de l'entité :</b> {esc(e.denomination)}</td>
    <td><b>Sigle usuel :</b> {esc(e.sigle)}</td></tr>
<tr><td><b>Adresse :</b> {esc(e.adresse)}</td>
    <td><b>Exercice clos le :</b> {fmt_date(e.fin_exercice)} &nbsp; <b>Durée (en mois) :</b> {e.duree_mois}</td></tr>
<tr><td><b>N° de compte contribuable (NCC) :</b> {esc(e.ncc)}</td>
    <td><b>N° de télédéclarant (NTD) :</b> {esc(e.ntd)}</td></tr>
</table>
<h1>{esc(title)}</h1>"""


def statement_html(stmt: str, p: Project, res: Results) -> str:
    headers, rows = statement_rows(stmt, res)
    title = {"ACTIF": "BILAN — ACTIF", "PASSIF": "BILAN — PASSIF",
             "CR": "COMPTE DE RÉSULTAT", "TFT": "TABLEAU DES FLUX DE TRÉSORERIE"}[stmt]
    title += f" AU {fmt_date(p.entity.fin_exercice)}" if p.entity.fin_exercice else ""
    out = [_id_block(p, title), "<table><tr>"]
    nval = len(headers) - 3
    vw = 13 if nval == 4 else 16
    widths = {0: "5%", 1: f"{100 - 5 - 6 - vw * nval}%", 2: "6%"}
    widths.update({3 + k: f"{vw}%" for k in range(nval)})
    for i, h in enumerate(headers):
        w = f' width="{widths[i]}"'
        out.append(f"<th{w}>{html.escape(h)}</th>")
    out.append("</tr>")
    for r in rows:
        cls = r["kind"]
        if cls == "T" and r["key"] in MAJOR_TOTALS:
            cls = "M"
        if cls in ("L", "CR"):
            cls = ""
        out.append(f'<tr class="{cls}"><td class="c">{html.escape(r["ref"])}</td>'
                   f'<td>{html.escape(r["label"])}</td><td class="c">{html.escape(str(r["note"]))}</td>')
        for v in r["values"]:
            out.append(f'<td class="n">{"" if v is None else fmt(v)}</td>')
        out.append("</tr>")
    out.append("</table>")
    if stmt == "TFT":
        out.append('<p class="small">' + "<br>".join(html.escape(f) for f in R.TFT_FOOTNOTES) + "</p>")
    out.append(f'<p class="small">Montants en {html.escape(p.entity.devise)}. '
               f'Édité le {dt.date.today().strftime("%d/%m/%Y")} — {APP_NAME}</p>')
    return "".join(out)


def cover_html(p: Project) -> str:
    e = p.entity
    esc = html.escape
    rows = [("Dénomination sociale", e.denomination), ("Sigle usuel", e.sigle),
            ("N° de compte contribuable (NCC)", e.ncc), ("N° de télédéclarant (NTD)", e.ntd),
            ("N° RCCM", e.rccm), ("N° CNPS", e.cnps), ("Adresse", e.adresse),
            ("Ville / Pays", f"{e.ville} — {e.pays}"), ("Activité principale", e.activite),
            ("Téléphone", e.telephone), ("E-mail", e.email),
            ("Date de création", fmt_date(e.date_creation)),
            ("Exercice", f"du {fmt_date(e.debut_exercice)} au {fmt_date(e.fin_exercice)}"),
            ("Durée (en mois)", str(e.duree_mois)), ("Système comptable", f"SYSCOHADA révisé — {e.systeme}"),
            ("Signataire des états financiers", e.signataire)]
    t = "".join(f"<tr><td width='40%'><b>{esc(a)}</b></td><td>{esc(str(b))}</td></tr>" for a, b in rows)
    return (f"<br><br><h1>ÉTATS FINANCIERS ANNUELS</h1><h1>{esc(e.denomination)}</h1>"
            f"<h2 style='text-align:center'>Exercice clos le {fmt_date(e.fin_exercice)}</h2><br>"
            f"<table>{t}</table><br><br>"
            "<p>Contenu : Bilan (Actif, Passif), Compte de résultat, Tableau des flux de trésorerie, "
            "Contrôles de cohérence.</p>")


def controls_html(p: Project, res: Results) -> str:
    out = [_id_block(p, "CONTRÔLES DE COHÉRENCE"),
           "<table><tr><th>Catégorie</th><th>Contrôle</th><th>Valeur A</th><th>Valeur B</th>"
           "<th>Écart</th><th>Statut</th></tr>"]
    lab = {"ok": "Conforme", "warn": "À vérifier", "err": "Anomalie"}
    for c in res.controls:
        out.append(f"<tr><td>{html.escape(c['cat'])}</td><td>{html.escape(c['label'])}"
                   f"<br><span class='small'>{html.escape(c['detail'])}</span></td>"
                   f"<td class='n'>{fmt(c['a'], False)}</td><td class='n'>{fmt(c['b'], False)}</td>"
                   f"<td class='n'>{fmt(c['diff'], False)}</td>"
                   f"<td class='{c['status']}'>{lab[c['status']]}</td></tr>")
    out.append("</table>")
    return "".join(out)


def full_html(p: Project, res: Results, parts: List[str]) -> str:
    sections = []
    for part in parts:
        if part == "GARDE":
            sections.append(cover_html(p))
        elif part == "CONTROLES":
            sections.append(controls_html(p, res))
        else:
            sections.append(statement_html(part, p, res))
    brk = '<div style="page-break-after: always;"></div>'
    return f"<html><head><meta charset='utf-8'><style>{_CSS}</style></head><body>" + \
        brk.join(sections) + "</body></html>"


# ---------------------------------------------------------------------------
# Excel
# ---------------------------------------------------------------------------
def export_excel(path: str, p: Project, res: Results) -> None:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter

    wb = Workbook()
    thin = Side(style="thin", color="7F7F7F")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    head_fill = PatternFill("solid", fgColor="1F4E79")
    tot_fill = PatternFill("solid", fgColor="DDEBF7")
    maj_fill = PatternFill("solid", fgColor="BDD7EE")
    sec_fill = PatternFill("solid", fgColor="F2F2F2")
    numfmt = '#,##0;(#,##0);"-"'
    e = p.entity

    def header_block(ws, title, ncols):
        ws["A1"] = f"Dénomination sociale : {e.denomination}"
        ws["A2"] = f"Sigle : {e.sigle}    NCC : {e.ncc}    NTD : {e.ntd}"
        ws["A3"] = f"Adresse : {e.adresse}    Exercice clos le : {fmt_date(e.fin_exercice)}    " \
                   f"Durée : {e.duree_mois} mois"
        ws["A5"] = title
        ws["A5"].font = Font(bold=True, size=14, color="1F4E79")
        ws.merge_cells(start_row=5, start_column=1, end_row=5, end_column=ncols)
        ws["A5"].alignment = Alignment(horizontal="center")
        for c in ("A1", "A2", "A3"):
            ws[c].font = Font(size=9)

    # Page de garde
    ws = wb.active
    ws.title = "Identification"
    ws["A1"] = "ÉTATS FINANCIERS ANNUELS — SYSCOHADA RÉVISÉ"
    ws["A1"].font = Font(bold=True, size=14, color="1F4E79")
    info = [("Dénomination sociale", e.denomination), ("Sigle", e.sigle), ("NCC", e.ncc),
            ("NTD", e.ntd), ("RCCM", e.rccm), ("CNPS", e.cnps), ("Adresse", e.adresse),
            ("Ville", e.ville), ("Pays", e.pays), ("Activité", e.activite), ("Téléphone", e.telephone),
            ("E-mail", e.email), ("Date de création", fmt_date(e.date_creation)),
            ("Début d'exercice", fmt_date(e.debut_exercice)), ("Fin d'exercice", fmt_date(e.fin_exercice)),
            ("Durée (mois)", e.duree_mois), ("Système", e.systeme), ("Signataire", e.signataire)]
    for i, (k, v) in enumerate(info, start=3):
        ws.cell(row=i, column=1, value=k).font = Font(bold=True)
        ws.cell(row=i, column=2, value=v)
    ws.column_dimensions["A"].width = 28
    ws.column_dimensions["B"].width = 60

    sheet_titles = {"ACTIF": ("Bilan Actif", "BILAN — ACTIF"), "PASSIF": ("Bilan Passif", "BILAN — PASSIF"),
                    "CR": ("Compte de résultat", "COMPTE DE RÉSULTAT"),
                    "TFT": ("TFT", "TABLEAU DES FLUX DE TRÉSORERIE")}
    for stmt, (sname, title) in sheet_titles.items():
        headers, rows = statement_rows(stmt, res)
        ws = wb.create_sheet(sname)
        header_block(ws, title, len(headers))
        r0 = 7
        for j, h in enumerate(headers, start=1):
            c = ws.cell(row=r0, column=j, value=h)
            c.font = Font(bold=True, color="FFFFFF")
            c.fill = head_fill
            c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            c.border = border
        for i, r in enumerate(rows, start=r0 + 1):
            vals = [r["ref"], r["label"], r["note"]] + [None if v is None else round(v) for v in r["values"]]
            for j, v in enumerate(vals, start=1):
                c = ws.cell(row=i, column=j, value=v)
                c.border = border
                if j > 3:
                    c.number_format = numfmt
                elif j != 2:
                    c.alignment = Alignment(horizontal="center")
                if r["kind"] == "T":
                    c.font = Font(bold=True)
                    c.fill = maj_fill if r["key"] in MAJOR_TOTALS else tot_fill
                elif r["kind"] == "S":
                    c.font = Font(bold=True, italic=True)
                    c.fill = sec_fill
                elif r["kind"] == "C":
                    c.font = Font(italic=True, color="595959")
                if p.overrides and r["kind"] == "L" and j > 3 and \
                        res.is_overridden(stmt, r["key"], r["cols"][j - 4]):
                    c.font = Font(italic=True, color="C55A11")
        ws.column_dimensions["A"].width = 6
        ws.column_dimensions["B"].width = 62
        ws.column_dimensions["C"].width = 7
        for j in range(4, len(headers) + 1):
            ws.column_dimensions[get_column_letter(j)].width = 18
        ws.freeze_panes = ws.cell(row=r0 + 1, column=1)
        ws.page_setup.orientation = "portrait"
        ws.page_setup.fitToWidth = 1
        ws.sheet_properties.pageSetUpPr.fitToPage = True
        ws.page_setup.fitToHeight = 0

    # Indicateurs
    ws = wb.create_sheet("Indicateurs")
    header_block(ws, "INDICATEURS DE GESTION", 4)
    for j, h in enumerate(["Indicateur", "N", "N-1", "Variation"], start=1):
        c = ws.cell(row=7, column=j, value=h)
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = head_fill
    for i, (k, vn, vn1, f) in enumerate(indicators(res), start=8):
        ws.cell(row=i, column=1, value=k)
        for j, v in ((2, vn), (3, vn1)):
            c = ws.cell(row=i, column=j, value=v)
            c.number_format = "0.0%" if f == "%" else ("0.00" if f == "x" else numfmt)
        if f == "m" and abs(vn1) > 0.5:
            c = ws.cell(row=i, column=4, value=(vn - vn1) / abs(vn1))
            c.number_format = "0.0%"
    ws.column_dimensions["A"].width = 45
    for col in "BCD":
        ws.column_dimensions[col].width = 18

    # Contrôles
    ws = wb.create_sheet("Contrôles")
    header_block(ws, "CONTRÔLES DE COHÉRENCE", 7)
    lab = {"ok": "Conforme", "warn": "À vérifier", "err": "Anomalie"}
    colr = {"ok": "2E7D32", "warn": "E65100", "err": "C62828"}
    for j, h in enumerate(["Catégorie", "Contrôle", "Valeur A", "Valeur B", "Écart", "Statut", "Détail"], 1):
        c = ws.cell(row=7, column=j, value=h)
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = head_fill
    for i, ctl in enumerate(res.controls, start=8):
        for j, v in enumerate([ctl["cat"], ctl["label"], ctl["a"], ctl["b"], ctl["diff"],
                               lab[ctl["status"]], ctl["detail"]], start=1):
            c = ws.cell(row=i, column=j, value=v)
            if j in (3, 4, 5):
                c.number_format = "#,##0;-#,##0;0"
            if j == 6:
                c.font = Font(bold=True, color=colr[ctl["status"]])
    for col, w in zip("ABCDEFG", (14, 62, 17, 17, 15, 12, 50)):
        ws.column_dimensions[col].width = w

    # Balances
    for name, bal in (("Balance N", p.balance_n), ("Balance N-1", p.balance_n1)):
        ws = wb.create_sheet(name)
        hdr = ["Compte", "Intitulé", "SI Débit", "SI Crédit", "Mvt Débit", "Mvt Crédit", "SF Débit", "SF Crédit"]
        for j, h in enumerate(hdr, start=1):
            c = ws.cell(row=1, column=j, value=h)
            c.font = Font(bold=True, color="FFFFFF")
            c.fill = head_fill
        for i, a in enumerate(sorted(bal.accounts, key=lambda x: x.num), start=2):
            for j, v in enumerate([a.num, a.label, a.sid, a.sic, a.md, a.mc, a.sfd, a.sfc], start=1):
                c = ws.cell(row=i, column=j, value=v)
                if j > 2:
                    c.number_format = "#,##0;-#,##0;"
        n = len(bal.accounts) + 2
        ws.cell(row=n, column=2, value="TOTAUX").font = Font(bold=True)
        for j in range(3, 9):
            col = get_column_letter(j)
            c = ws.cell(row=n, column=j, value=f"=SUM({col}2:{col}{n - 1})")
            c.font = Font(bold=True)
            c.number_format = "#,##0"
        ws.column_dimensions["A"].width = 11
        ws.column_dimensions["B"].width = 50
        for col in "CDEFGH":
            ws.column_dimensions[col].width = 16
        ws.freeze_panes = "A2"
    wb.save(path)
