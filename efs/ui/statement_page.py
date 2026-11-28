"""Affichage d'un état financier avec saisie manuelle et détail des comptes."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QBrush, QFont, QAction
from PySide6.QtWidgets import (QAbstractItemView, QDialog, QDialogButtonBox, QHBoxLayout, QHeaderView,
                               QInputDialog, QLabel, QMenu, QMessageBox, QPushButton, QTableWidget,
                               QTableWidgetItem, QVBoxLayout, QWidget)

from ..engine import Results, line_detail
from ..exporter import statement_rows, MAJOR_TOTALS
from .common import (MAJOR_BG, OVERRIDE_FG, SECTION_BG, TOTAL_BG, fmt_amount, parse_amount,
                     title_block)

TITLES = {
    "ACTIF": ("Bilan — Actif", "Montants bruts, amortissements/dépréciations et nets. Clic droit sur un "
                                "montant : détail des comptes ou saisie manuelle."),
    "PASSIF": ("Bilan — Passif", "Le résultat net (CJ) est repris du compte de résultat."),
    "CR": ("Compte de résultat", "Produits en positif, charges en négatif — soldes intermédiaires de gestion "
                                 "SYSCOHADA."),
    "TFT": ("Tableau des flux de trésorerie", "Méthode indirecte à partir de la CAFG. Les flux peuvent être "
                                              "ajustés manuellement (clic droit) pour justifier l'écart."),
}


class DetailDialog(QDialog):
    def __init__(self, parent, title, rows):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(820, 420)
        lay = QVBoxLayout(self)
        t = QTableWidget(len(rows) + 1, 6)
        t.setHorizontalHeaderLabels(["Partie", "Compte", "Intitulé", "Règle", "Solde", "Contribution"])
        t.verticalHeader().setVisible(False)
        t.setEditTriggers(QAbstractItemView.NoEditTriggers)
        total = 0.0
        for i, r in enumerate(rows):
            vals = [r["part"], r["num"], r["label"], r["rule"], fmt_amount(r["amount"]), fmt_amount(r["contrib"])]
            total += r["contrib"]
            for j, v in enumerate(vals):
                it = QTableWidgetItem(v)
                if j >= 4:
                    it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                t.setItem(i, j, it)
        it = QTableWidgetItem("TOTAL")
        f = QFont()
        f.setBold(True)
        it.setFont(f)
        t.setItem(len(rows), 2, it)
        it = QTableWidgetItem(fmt_amount(total))
        it.setFont(f)
        it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
        t.setItem(len(rows), 5, it)
        t.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        t.resizeColumnsToContents()
        t.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        lay.addWidget(t)
        if not rows:
            lay.addWidget(QLabel("Aucun compte de la balance n'alimente cette ligne."))
        bb = QDialogButtonBox(QDialogButtonBox.Close)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)


class StatementPage(QWidget):
    override_changed = Signal()

    def __init__(self, stmt: str, project_getter):
        super().__init__()
        self.setObjectName("page")
        self.stmt = stmt
        self.get_project = project_getter
        self.res: Results | None = None
        self.rows = []
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 14, 18, 12)
        top = QHBoxLayout()
        top.addWidget(title_block(*TITLES[stmt]), 1)
        self.reset_btn = QPushButton("Rétablir tous les calculs")
        self.reset_btn.clicked.connect(self.reset_all)
        top.addWidget(self.reset_btn, 0, Qt.AlignBottom)
        lay.addLayout(top)
        self.table = QTableWidget()
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.verticalHeader().setVisible(False)
        self.table.setContextMenuPolicy(Qt.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self.context_menu)
        self.table.cellDoubleClicked.connect(self.on_double_click)
        lay.addWidget(self.table, 1)
        self.legend = QLabel("<span style='color:#C55A11'><i>Montant en italique orange</i></span> = saisie "
                             "manuelle. Double-clic : détail des comptes · Clic droit : saisir / rétablir.")
        lay.addWidget(self.legend)

    # ------------------------------------------------------------------
    def refresh(self, res: Results):
        self.res = res
        headers, rows = statement_rows(self.stmt, res)
        self.rows = rows
        t = self.table
        t.clear()
        t.setColumnCount(len(headers))
        t.setRowCount(len(rows))
        t.setHorizontalHeaderLabels(headers)
        bold = QFont()
        bold.setBold(True)
        ital = QFont()
        ital.setItalic(True)
        n_over = 0
        for i, r in enumerate(rows):
            kind = r["kind"]
            bg = None
            if kind == "T":
                bg = MAJOR_BG if r["key"] in MAJOR_TOTALS else TOTAL_BG
            elif kind == "S":
                bg = SECTION_BG
            cells = [r["ref"], r["label"], str(r["note"])] + \
                    ["" if v is None else fmt_amount(v) for v in r["values"]]
            for j, v in enumerate(cells):
                it = QTableWidgetItem(v)
                if j >= 3 or j in (0, 2):
                    it.setTextAlignment((Qt.AlignRight if j >= 3 else Qt.AlignCenter) | Qt.AlignVCenter)
                if kind in ("T", "S"):
                    it.setFont(bold)
                if kind == "C":
                    it.setFont(ital)
                if bg is not None:
                    it.setBackground(QBrush(bg))
                if j >= 3 and kind in ("L", "CR") and res.is_overridden(self.stmt, r["key"], r["cols"][j - 3]):
                    f = QFont(ital)
                    f.setBold(True)
                    it.setFont(f)
                    it.setForeground(QBrush(OVERRIDE_FG))
                    it.setToolTip("Montant saisi manuellement")
                    n_over += 1
                if j >= 3 and r["values"][j - 3] is not None and r["values"][j - 3] < 0:
                    if kind != "S":
                        it.setForeground(QBrush(OVERRIDE_FG if it.toolTip() else Qt.darkRed))
                t.setItem(i, j, it)
        h = t.horizontalHeader()
        h.setSectionResizeMode(1, QHeaderView.Stretch)
        t.setColumnWidth(0, 50)
        t.setColumnWidth(2, 55)
        for j in range(3, len(headers)):
            h.setSectionResizeMode(j, QHeaderView.Fixed)
            t.setColumnWidth(j, 135)
        t.verticalHeader().setDefaultSectionSize(25)
        self.reset_btn.setEnabled(n_over > 0)

    # ------------------------------------------------------------------
    def _cell_target(self, row, col):
        if row < 0 or col < 3 or row >= len(self.rows):
            return None
        r = self.rows[row]
        if r["kind"] not in ("L",) or r["values"][col - 3] is None:
            return None
        key_col = r["cols"][col - 3]
        if self.stmt == "ACTIF" and key_col == "net_N":
            return None  # net N = brut - amort
        return r, key_col

    def on_double_click(self, row, col):
        if row < 0 or row >= len(self.rows) or col < 3:
            return
        r = self.rows[row]
        if self.stmt == "TFT" or r["kind"] not in ("L", "CR"):
            return
        self.show_detail(r, r["cols"][col - 3])

    def show_detail(self, r, key_col):
        rows = line_detail(self.get_project(), self.stmt, r["key"], key_col)
        per = "N-1" if key_col.endswith("N1") else "N"
        DetailDialog(self, f"{r['ref']} — {r['label']} ({per})", rows).exec()

    def context_menu(self, pos):
        item = self.table.itemAt(pos)
        if not item:
            return
        row, col = item.row(), item.column()
        r = self.rows[row] if row < len(self.rows) else None
        if not r:
            return
        menu = QMenu(self)
        if col >= 3 and self.stmt != "TFT" and r["kind"] == "L":
            a = QAction("Détail des comptes…", self)
            a.triggered.connect(lambda: self.show_detail(r, r["cols"][col - 3]))
            menu.addAction(a)
        tgt = self._cell_target(row, col)
        if tgt:
            r, key_col = tgt
            key = f"{self.stmt}|{r['key']}|{key_col}"
            a = QAction("Saisir un montant manuel…", self)
            a.triggered.connect(lambda: self.edit_override(r, key_col))
            menu.addAction(a)
            if key in self.get_project().overrides:
                b = QAction("Rétablir le montant calculé", self)
                b.triggered.connect(lambda: self.clear_override(key))
                menu.addAction(b)
        if not menu.isEmpty():
            menu.exec(self.table.viewport().mapToGlobal(pos))

    def edit_override(self, r, key_col):
        p = self.get_project()
        key = f"{self.stmt}|{r['key']}|{key_col}"
        current = self.res.value(self.stmt, r["key"], key_col)
        text, ok = QInputDialog.getText(self, "Saisie manuelle",
                                        f"{r['ref']} — {r['label']}\nMontant ({key_col.replace('_', ' ')}) :",
                                        text=f"{round(current):.0f}")
        if not ok:
            return
        try:
            p.overrides[key] = parse_amount(text)
        except ValueError:
            QMessageBox.warning(self, "Montant invalide", "Veuillez saisir un nombre.")
            return
        self.override_changed.emit()

    def clear_override(self, key):
        self.get_project().overrides.pop(key, None)
        self.override_changed.emit()

    def reset_all(self):
        p = self.get_project()
        keys = [k for k in p.overrides if k.startswith(self.stmt + "|")]
        if keys and QMessageBox.question(self, "Rétablir",
                                         f"Supprimer les {len(keys)} saisie(s) manuelle(s) de cet état ?") \
                == QMessageBox.Yes:
            for k in keys:
                p.overrides.pop(k)
            self.override_changed.emit()
