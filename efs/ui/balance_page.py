"""Page de saisie / consultation d'une balance."""
from __future__ import annotations

from PySide6.QtCore import (QAbstractTableModel, QModelIndex, QSortFilterProxyModel, Qt, Signal)
from PySide6.QtGui import QBrush, QColor, QFont
from PySide6.QtWidgets import (QHBoxLayout, QHeaderView, QInputDialog, QLabel, QLineEdit,
                               QMessageBox, QPushButton, QTableView, QVBoxLayout, QWidget,
                               QAbstractItemView)

from ..model import Account, Balance
from .common import fmt_amount, parse_amount, title_block

HEADERS = ["Compte", "Intitulé", "SI Débit", "SI Crédit", "Mvt Débit", "Mvt Crédit", "SF Débit", "SF Crédit"]
FIELDS = ["num", "label", "sid", "sic", "md", "mc", "sfd", "sfc"]


class BalanceModel(QAbstractTableModel):
    changed = Signal()

    def __init__(self, balance: Balance):
        super().__init__()
        self.balance = balance

    def set_balance(self, balance: Balance):
        self.beginResetModel()
        self.balance = balance
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.balance.accounts)

    def columnCount(self, parent=QModelIndex()):
        return len(HEADERS)

    def headerData(self, section, orientation, role=Qt.DisplayRole):
        if orientation == Qt.Horizontal and role == Qt.DisplayRole:
            return HEADERS[section]
        return None

    def data(self, index, role=Qt.DisplayRole):
        a = self.balance.accounts[index.row()]
        f = FIELDS[index.column()]
        v = getattr(a, f)
        if role == Qt.DisplayRole:
            if f in ("num", "label"):
                return v
            return "" if round(v) == 0 else fmt_amount(v)
        if role == Qt.EditRole:
            return v if f in ("num", "label") else f"{v:.0f}" if v == int(v) else str(v)
        if role == Qt.UserRole:  # tri
            return v
        if role == Qt.TextAlignmentRole and index.column() >= 2:
            return int(Qt.AlignRight | Qt.AlignVCenter)
        if role == Qt.ForegroundRole and f not in ("num", "label") and v < 0:
            return QBrush(QColor("#C62828"))
        if role == Qt.FontRole and f == "num":
            fnt = QFont()
            fnt.setBold(True)
            return fnt
        if role == Qt.BackgroundRole and index.column() in (6, 7):
            return QBrush(QColor("#F3F8FD"))
        return None

    def flags(self, index):
        return Qt.ItemIsEnabled | Qt.ItemIsSelectable | Qt.ItemIsEditable

    def setData(self, index, value, role=Qt.EditRole):
        if role != Qt.EditRole:
            return False
        a = self.balance.accounts[index.row()]
        f = FIELDS[index.column()]
        try:
            if f == "num":
                value = str(value).strip()
                if not value.isdigit():
                    return False
            elif f != "label":
                value = parse_amount(str(value))
        except ValueError:
            return False
        setattr(a, f, value)
        self.dataChanged.emit(index, index)
        self.changed.emit()
        return True

    def add(self, acc: Account):
        n = len(self.balance.accounts)
        self.beginInsertRows(QModelIndex(), n, n)
        self.balance.accounts.append(acc)
        self.endInsertRows()
        self.changed.emit()

    def remove_rows(self, rows):
        for r in sorted(rows, reverse=True):
            self.beginRemoveRows(QModelIndex(), r, r)
            del self.balance.accounts[r]
            self.endRemoveRows()
        self.changed.emit()


class BalanceProxy(QSortFilterProxyModel):
    def __init__(self):
        super().__init__()
        self.text = ""
        self.setSortRole(Qt.UserRole)

    def set_text(self, t):
        self.text = t.lower().strip()
        self.invalidateFilter()

    def filterAcceptsRow(self, row, parent):
        if not self.text:
            return True
        a = self.sourceModel().balance.accounts[row]
        return a.num.startswith(self.text) or self.text in a.label.lower()


class BalancePage(QWidget):
    changed = Signal()
    import_requested = Signal(str)   # "N" ou "N1"

    def __init__(self, which: str):
        super().__init__()
        self.setObjectName("page")
        self.which = which
        lab = "Balance de l'exercice N" if which == "N" else "Balance de l'exercice N-1"
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 14, 18, 12)
        lay.addWidget(title_block(lab, "Double-cliquez sur une cellule pour la modifier. Les soldes "
                                       "finaux (SF) alimentent les états financiers ; les soldes initiaux "
                                       "servent au contrôle et au TFT."))
        bar = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("Rechercher un compte (numéro ou intitulé)…")
        self.search.setClearButtonEnabled(True)
        bar.addWidget(self.search, 2)
        for text, slot, name in (("Importer…", lambda: self.import_requested.emit(self.which), "primary"),
                                 ("+ Ajouter un compte", self.add_account, ""),
                                 ("Supprimer", self.delete_selected, ""),
                                 ("Recalculer les SF", self.recompute_final, ""),
                                 ("Trier", self.sort_accounts, "")):
            b = QPushButton(text)
            if name:
                b.setObjectName(name)
            b.clicked.connect(slot)
            bar.addWidget(b)
        lay.addLayout(bar)

        self.model = BalanceModel(Balance())
        self.proxy = BalanceProxy()
        self.proxy.setSourceModel(self.model)
        self.view = QTableView()
        self.view.setModel(self.proxy)
        self.view.setAlternatingRowColors(True)
        self.view.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.view.setSortingEnabled(True)
        self.view.verticalHeader().setDefaultSectionSize(24)
        self.view.verticalHeader().setVisible(False)
        h = self.view.horizontalHeader()
        h.setSectionResizeMode(1, QHeaderView.Stretch)
        for c in range(2, 8):
            h.setSectionResizeMode(c, QHeaderView.Interactive)
            self.view.setColumnWidth(c, 120)
        self.view.setColumnWidth(0, 90)
        lay.addWidget(self.view, 1)
        self.totals = QLabel()
        self.totals.setTextFormat(Qt.RichText)
        lay.addWidget(self.totals)
        self.search.textChanged.connect(self.proxy.set_text)
        self.model.changed.connect(self._on_changed)

    def set_balance(self, balance: Balance):
        self.model.set_balance(balance)
        self.update_totals()

    def _on_changed(self):
        self.update_totals()
        self.changed.emit()

    def update_totals(self):
        t = self.model.balance.totals()

        def eq(a, b):
            ok = abs(a - b) < 0.5
            col = "#2E7D32" if ok else "#C62828"
            txt = "équilibré" if ok else f"écart {fmt_amount(a - b)}"
            return f"<span style='color:{col}; font-weight:bold'>{txt}</span>"
        self.totals.setText(
            f"<b>{len(self.model.balance.accounts)} comptes</b> &nbsp;|&nbsp; "
            f"SI : {fmt_amount(t['sid'])} / {fmt_amount(t['sic'])} ({eq(t['sid'], t['sic'])}) &nbsp;|&nbsp; "
            f"Mouvements : {fmt_amount(t['md'])} / {fmt_amount(t['mc'])} ({eq(t['md'], t['mc'])}) &nbsp;|&nbsp; "
            f"SF : {fmt_amount(t['sfd'])} / {fmt_amount(t['sfc'])} ({eq(t['sfd'], t['sfc'])})")

    def add_account(self):
        num, ok = QInputDialog.getText(self, "Nouveau compte", "Numéro de compte :")
        if not ok or not num.strip().isdigit():
            return
        if self.model.balance.find(num.strip()):
            QMessageBox.warning(self, "Compte existant", f"Le compte {num} existe déjà.")
            return
        label, _ = QInputDialog.getText(self, "Nouveau compte", "Intitulé :")
        self.model.add(Account(num=num.strip(), label=label))
        self.view.scrollToBottom()

    def delete_selected(self):
        rows = {self.proxy.mapToSource(i).row() for i in self.view.selectionModel().selectedRows()}
        if not rows:
            return
        if QMessageBox.question(self, "Supprimer", f"Supprimer {len(rows)} compte(s) ?") == QMessageBox.Yes:
            self.model.remove_rows(rows)

    def recompute_final(self):
        if QMessageBox.question(
                self, "Recalculer les soldes finaux",
                "Recalculer SF = SI + mouvements pour tous les comptes ?\n"
                "Les soldes finaux saisis seront remplacés.") != QMessageBox.Yes:
            return
        self.model.beginResetModel()
        for a in self.model.balance.accounts:
            a.recompute_final()
        self.model.endResetModel()
        self._on_changed()

    def sort_accounts(self):
        self.model.beginResetModel()
        self.model.balance.sorted()
        self.model.endResetModel()
        self.view.sortByColumn(-1, Qt.AscendingOrder)
        self.changed.emit()
