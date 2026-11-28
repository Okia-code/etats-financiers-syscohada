"""Pages : tableau de bord, identification de l'entité, contrôles."""
from __future__ import annotations

import datetime as dt

from PySide6.QtCore import QDate, Qt, Signal
from PySide6.QtGui import QBrush, QFont
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QDateEdit, QFormLayout, QGridLayout,
                               QGroupBox, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QScrollArea,
                               QSpinBox, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from ..engine import Results, indicators
from ..model import Entity
from .common import STATUS_COLORS, STATUS_LABELS, card, fmt_amount, title_block


def _ro_table(headers):
    t = QTableWidget(0, len(headers))
    t.setHorizontalHeaderLabels(headers)
    t.verticalHeader().setVisible(False)
    t.setEditTriggers(QAbstractItemView.NoEditTriggers)
    t.setAlternatingRowColors(True)
    t.verticalHeader().setDefaultSectionSize(24)
    return t


def _item(text, align=None, bold=False, color=None):
    it = QTableWidgetItem(text)
    if align:
        it.setTextAlignment(align | Qt.AlignVCenter)
    if bold:
        f = QFont()
        f.setBold(True)
        it.setFont(f)
    if color is not None:
        it.setForeground(QBrush(color))
    return it


# ---------------------------------------------------------------------------
class DashboardPage(QWidget):
    navigate = Signal(str)

    def __init__(self):
        super().__init__()
        self.setObjectName("page")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.NoFrame)
        outer.addWidget(scroll)
        body = QWidget()
        body.setObjectName("page")
        scroll.setWidget(body)
        self.lay = QVBoxLayout(body)
        self.lay.setContentsMargins(18, 14, 18, 14)
        self.header = title_block("Tableau de bord", "")
        self.lay.addWidget(self.header)
        self.cards = QGridLayout()
        self.cards.setSpacing(12)
        self.lay.addLayout(self.cards)
        row = QHBoxLayout()
        g1 = QGroupBox("Indicateurs de gestion")
        l1 = QVBoxLayout(g1)
        self.ind = _ro_table(["Indicateur", "N", "N-1", "Variation"])
        self.ind.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        for c in (1, 2, 3):
            self.ind.setColumnWidth(c, 125)
        l1.addWidget(self.ind)
        g2 = QGroupBox("Synthèse des contrôles")
        l2 = QVBoxLayout(g2)
        self.ctl = _ro_table(["Contrôle", "Statut"])
        self.ctl.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.ctl.setColumnWidth(1, 120)
        l2.addWidget(self.ctl)
        row.addWidget(g1, 3)
        row.addWidget(g2, 2)
        self.lay.addLayout(row, 1)
        g1.setMinimumHeight(520)

    def refresh(self, project, res: Results):
        e = project.entity
        title = self.header.findChild(QLabel, "title")
        sub = self.header.findChild(QLabel, "subtitle")
        title.setText(f"Tableau de bord — {e.denomination or 'Nouvelle entité'}")
        if sub is None:
            sub = QLabel()
            sub.setObjectName("subtitle")
            self.header.layout().addWidget(sub)
        sub.setText(f"Exercice clos le {_fr_date(e.fin_exercice)} · NCC {e.ncc or '—'} · "
                    f"{len(project.balance_n.accounts)} comptes en balance N · "
                    f"{len(project.overrides)} saisie(s) manuelle(s)")
        while self.cards.count():
            w = self.cards.takeAt(0).widget()
            if w:
                w.hide()
                w.setParent(None)
                w.deleteLater()
        N, N1 = res.N, res.N1

        def var(a, b):
            if abs(b) < 0.5:
                return "N-1 : —"
            return f"N-1 : {fmt_amount(b)} ({(a - b) / abs(b):+.1%})"
        tn = N.net["BT"] - N.passif["DT"]
        tn1 = N1.net["BT"] - N1.passif["DT"]
        n_err = sum(1 for c in res.controls if c["status"] == "err")
        n_warn = sum(1 for c in res.controls if c["status"] == "warn")
        items = [
            ("Chiffre d'affaires", N.cr["XB"], var(N.cr["XB"], N1.cr["XB"]), None),
            ("Excédent brut d'exploitation", N.cr["XD"], var(N.cr["XD"], N1.cr["XD"]), None),
            ("Résultat net", N.cr["XI"], var(N.cr["XI"], N1.cr["XI"]),
             "#2E7D32" if N.cr["XI"] >= 0 else "#C62828"),
            ("Total bilan", N.net["BZ"], var(N.net["BZ"], N1.net["BZ"]), None),
            ("Capitaux propres", N.passif["CP"], var(N.passif["CP"], N1.passif["CP"]), None),
            ("Trésorerie nette", tn, var(tn, tn1), "#2E7D32" if tn >= 0 else "#C62828"),
        ]
        for i, (t, v, s, c) in enumerate(items):
            self.cards.addWidget(card(t, fmt_amount(v, False), s, c), i // 3, i % 3)
        eq = abs(N.net["BZ"] - N.passif["DZ"]) < 0.5
        self.cards.addWidget(card("Équilibre du bilan N", "Équilibré" if eq else
                                  f"Écart {fmt_amount(N.net['BZ'] - N.passif['DZ'])}",
                                  f"Actif {fmt_amount(N.net['BZ'])} / Passif {fmt_amount(N.passif['DZ'])}",
                                  "#2E7D32" if eq else "#C62828"), 2, 0)
        self.cards.addWidget(card("Contrôles", f"{n_err} anomalie(s) · {n_warn} alerte(s)",
                                  "Voir la page Contrôles pour le détail",
                                  "#C62828" if n_err else ("#E65100" if n_warn else "#2E7D32")), 2, 1)
        ecart = N.tft["ZH"] - N.tft["CTRL"]
        self.cards.addWidget(card("Écart TFT N", fmt_amount(ecart, False),
                                  "Trésorerie TFT − trésorerie bilan",
                                  "#2E7D32" if abs(ecart) < 0.5 else "#E65100"), 2, 2)

        inds = indicators(res)
        self.ind.setRowCount(len(inds))
        for i, (k, vn, vn1, f) in enumerate(inds):
            if f == "%":
                a, b = f"{vn:.1%}", f"{vn1:.1%}"
            elif f == "x":
                a, b = f"{vn:.2f}", f"{vn1:.2f}"
            else:
                a, b = fmt_amount(vn), fmt_amount(vn1)
            v = f"{(vn - vn1) / abs(vn1):+.1%}" if f == "m" and abs(vn1) > 0.5 else ""
            self.ind.setItem(i, 0, _item(k))
            self.ind.setItem(i, 1, _item(a, Qt.AlignRight, True))
            self.ind.setItem(i, 2, _item(b, Qt.AlignRight))
            self.ind.setItem(i, 3, _item(v, Qt.AlignRight))
        self.ctl.setRowCount(len(res.controls))
        for i, c in enumerate(res.controls):
            self.ctl.setItem(i, 0, _item(f"{c['cat']} — {c['label']}"))
            self.ctl.setItem(i, 1, _item(STATUS_LABELS[c["status"]], None, True, STATUS_COLORS[c["status"]]))


def _fr_date(iso):
    try:
        return dt.date.fromisoformat(iso[:10]).strftime("%d/%m/%Y")
    except (TypeError, ValueError):
        return "—"


# ---------------------------------------------------------------------------
class EntityPage(QWidget):
    changed = Signal()

    TEXT_FIELDS = [
        ("denomination", "Dénomination sociale"), ("sigle", "Sigle usuel"),
        ("ncc", "N° de compte contribuable (NCC)"), ("ntd", "N° de télédéclarant (NTD)"),
        ("rccm", "N° RCCM"), ("cnps", "N° CNPS"), ("adresse", "Adresse complète"), ("ville", "Ville"),
        ("pays", "Pays"), ("activite", "Activité principale"), ("telephone", "Téléphone"),
        ("email", "E-mail"), ("signataire", "Signataire des états financiers"),
    ]
    DATE_FIELDS = [("date_creation", "Date de création"), ("debut_exercice", "Début d'exercice"),
                   ("fin_exercice", "Fin d'exercice (clôture)")]

    def __init__(self):
        super().__init__()
        self.setObjectName("page")
        self._loading = False
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 14, 18, 14)
        lay.addWidget(title_block("Identification de l'entité",
                                  "Ces informations figurent en en-tête de chaque état financier."))
        row = QHBoxLayout()
        g1 = QGroupBox("Entité")
        f1 = QFormLayout(g1)
        f1.setLabelAlignment(Qt.AlignRight)
        self.edits = {}
        for key, lab in self.TEXT_FIELDS:
            w = QLineEdit()
            w.textEdited.connect(self._emit)
            self.edits[key] = w
            f1.addRow(lab + " :", w)
        g2 = QGroupBox("Exercice")
        f2 = QFormLayout(g2)
        f2.setLabelAlignment(Qt.AlignRight)
        self.dates = {}
        for key, lab in self.DATE_FIELDS:
            w = QDateEdit()
            w.setCalendarPopup(True)
            w.setDisplayFormat("dd/MM/yyyy")
            w.dateChanged.connect(self._emit)
            self.dates[key] = w
            f2.addRow(lab + " :", w)
        self.duree = QSpinBox()
        self.duree.setRange(1, 24)
        self.duree.valueChanged.connect(self._emit)
        f2.addRow("Durée (en mois) :", self.duree)
        self.devise = QComboBox()
        self.devise.addItems(["FCFA", "XAF", "XOF", "GNF", "KMF", "CDF"])
        self.devise.setEditable(True)
        self.devise.currentTextChanged.connect(self._emit)
        f2.addRow("Devise :", self.devise)
        self.systeme = QComboBox()
        self.systeme.addItems(["Système Normal", "Système Minimal de Trésorerie"])
        self.systeme.currentTextChanged.connect(self._emit)
        f2.addRow("Système :", self.systeme)
        row.addWidget(g1, 3)
        row.addWidget(g2, 2, Qt.AlignTop)
        lay.addLayout(row)
        lay.addStretch(1)
        self.entity = Entity()

    def _emit(self, *_):
        if self._loading:
            return
        self.write_back()
        self.changed.emit()

    def load(self, e: Entity):
        self._loading = True
        self.entity = e
        for k, w in self.edits.items():
            w.setText(getattr(e, k) or "")
        for k, w in self.dates.items():
            v = getattr(e, k)
            d = QDate.fromString(v[:10], "yyyy-MM-dd") if v else QDate(QDate.currentDate().year(), 1, 1)
            w.setDate(d if d.isValid() else QDate.currentDate())
        self.duree.setValue(e.duree_mois or 12)
        self.devise.setCurrentText(e.devise or "FCFA")
        self.systeme.setCurrentText(e.systeme or "Système Normal")
        self._loading = False

    def write_back(self):
        e = self.entity
        for k, w in self.edits.items():
            setattr(e, k, w.text().strip())
        for k, w in self.dates.items():
            setattr(e, k, w.date().toString("yyyy-MM-dd"))
        e.duree_mois = self.duree.value()
        e.devise = self.devise.currentText()
        e.systeme = self.systeme.currentText()


# ---------------------------------------------------------------------------
class ControlsPage(QWidget):
    def __init__(self):
        super().__init__()
        self.setObjectName("page")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 14, 18, 14)
        lay.addWidget(title_block("Contrôles de cohérence",
                                  "Vérifications automatiques de la balance et des états financiers."))
        self.t = _ro_table(["Catégorie", "Contrôle", "Valeur A", "Valeur B", "Écart", "Statut", "Détail"])
        h = self.t.horizontalHeader()
        h.setSectionResizeMode(6, QHeaderView.Stretch)
        self.t.setColumnWidth(0, 100)
        self.t.setColumnWidth(1, 420)
        for c in (2, 3, 4):
            self.t.setColumnWidth(c, 115)
        self.t.setColumnWidth(5, 110)
        self.t.setWordWrap(False)
        lay.addWidget(self.t, 3)
        g = QGroupBox("Comptes non affectés ou repris plusieurs fois")
        gl = QVBoxLayout(g)
        self.u = _ro_table(["Balance", "Compte", "Intitulé", "Sens", "Montant", "Observation"])
        self.u.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.u.horizontalHeader().setSectionResizeMode(5, QHeaderView.Stretch)
        gl.addWidget(self.u)
        lay.addWidget(g, 2)

    def refresh(self, res: Results):
        self.t.setRowCount(len(res.controls))
        for i, c in enumerate(res.controls):
            count_like = isinstance(c["a"], int)
            self.t.setItem(i, 0, _item(c["cat"], None, True))
            it = _item(c["label"])
            it.setToolTip(c["label"] + (f"\n{c['detail']}" if c["detail"] else ""))
            self.t.setItem(i, 1, it)
            d = _item(c["detail"])
            d.setToolTip(c["detail"])
            self.t.setItem(i, 6, d)
            self.t.setItem(i, 2, _item(str(c["a"]) if count_like else fmt_amount(c["a"], False), Qt.AlignRight))
            self.t.setItem(i, 3, _item("" if count_like else fmt_amount(c["b"], False), Qt.AlignRight))
            self.t.setItem(i, 4, _item("" if count_like else fmt_amount(c["diff"], False), Qt.AlignRight,
                                       c["status"] != "ok"))
            self.t.setItem(i, 5, _item(STATUS_LABELS[c["status"]], None, True, STATUS_COLORS[c["status"]]))
        self.u.setRowCount(len(res.unmapped))
        for i, u in enumerate(res.unmapped):
            for j, v in enumerate([u["balance"], u["num"], u["label"], u["side"], fmt_amount(u["amount"]),
                                   u["why"]]):
                self.u.setItem(i, j, _item(v, Qt.AlignRight if j == 4 else None))
