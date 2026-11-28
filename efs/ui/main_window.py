"""Fenêtre principale."""
from __future__ import annotations

import os

from PySide6.QtCore import QMarginsF, QSettings, QSize, Qt, QTimer
from PySide6.QtGui import QAction, QKeySequence, QPageLayout, QPageSize, QPdfWriter, QTextDocument
from PySide6.QtWidgets import (QApplication, QCheckBox, QDialog, QDialogButtonBox, QFileDialog,
                               QHBoxLayout, QInputDialog, QLabel, QListWidget, QListWidgetItem,
                               QMainWindow, QMessageBox, QStackedWidget, QStyle, QVBoxLayout, QWidget)

from .. import exporter
from ..engine import compute
from ..importer import import_balance, import_liasse, list_sheets
from ..model import APP_NAME, APP_VERSION, FILE_EXT, Project
from .balance_page import BalancePage
from .pages import ControlsPage, DashboardPage, EntityPage
from .statement_page import StatementPage
from .printing import render, write_pdf

PARTS = [("GARDE", "Page de garde / identification"), ("ACTIF", "Bilan — Actif"),
         ("PASSIF", "Bilan — Passif"), ("CR", "Compte de résultat"),
         ("TFT", "Tableau des flux de trésorerie"), ("CONTROLES", "Contrôles de cohérence")]


class PartsDialog(QDialog):
    def __init__(self, parent, title):
        super().__init__(parent)
        self.setWindowTitle(title)
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel("États à inclure :"))
        self.boxes = []
        for key, lab in PARTS:
            cb = QCheckBox(lab)
            cb.setChecked(True)
            cb.key = key
            self.boxes.append(cb)
            lay.addWidget(cb)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)

    def parts(self):
        return [b.key for b in self.boxes if b.isChecked()]


class MainWindow(QMainWindow):
    NAV = [("dash", "Tableau de bord", QStyle.SP_DesktopIcon),
           ("entity", "Identification", QStyle.SP_FileDialogInfoView),
           ("balN", "Balance N", QStyle.SP_FileDialogDetailedView),
           ("balN1", "Balance N-1", QStyle.SP_FileDialogDetailedView),
           ("ACTIF", "Bilan — Actif", QStyle.SP_FileIcon),
           ("PASSIF", "Bilan — Passif", QStyle.SP_FileIcon),
           ("CR", "Compte de résultat", QStyle.SP_FileIcon),
           ("TFT", "Flux de trésorerie", QStyle.SP_FileIcon),
           ("ctl", "Contrôles", QStyle.SP_MessageBoxWarning)]

    def __init__(self):
        super().__init__()
        self.settings = QSettings("EFS", "EtatsFinanciersSYSCOHADA")
        self.project = Project()
        self.res = None
        self.dirty = False
        self.resize(1360, 860)
        self.setMinimumSize(QSize(1000, 650))

        central = QWidget()
        h = QHBoxLayout(central)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(0)
        self.nav = QListWidget()
        self.nav.setObjectName("nav")
        self.nav.setFixedWidth(215)
        self.nav.setIconSize(QSize(18, 18))
        self.stack = QStackedWidget()
        h.addWidget(self.nav)
        h.addWidget(self.stack, 1)
        self.setCentralWidget(central)

        self.dash = DashboardPage()
        self.entity_page = EntityPage()
        self.bal_n = BalancePage("N")
        self.bal_n1 = BalancePage("N1")
        self.statements = {s: StatementPage(s, lambda: self.project) for s in ("ACTIF", "PASSIF", "CR", "TFT")}
        self.ctl = ControlsPage()
        pages = {"dash": self.dash, "entity": self.entity_page, "balN": self.bal_n, "balN1": self.bal_n1,
                 "ctl": self.ctl, **self.statements}
        self.page_keys = []
        for key, label, icon in self.NAV:
            it = QListWidgetItem(self.style().standardIcon(icon), label)
            self.nav.addItem(it)
            self.stack.addWidget(pages[key])
            self.page_keys.append(key)
        self.nav.currentRowChanged.connect(self.stack.setCurrentIndex)
        self.nav.setCurrentRow(0)

        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(300)
        self._timer.timeout.connect(self.recompute)

        self.entity_page.changed.connect(self.mark_dirty)
        for b in (self.bal_n, self.bal_n1):
            b.changed.connect(self.mark_dirty)
            b.import_requested.connect(self.import_single_balance)
        for s in self.statements.values():
            s.override_changed.connect(self.mark_dirty_now)

        self._build_actions()
        self.statusBar().showMessage("Prêt")
        self.status_eq = QLabel()
        self.statusBar().addPermanentWidget(self.status_eq)
        self.load_project(Project())

    # ------------------------------------------------------------------
    def _act(self, text, slot, shortcut=None, icon=None, tip=None):
        a = QAction(text, self)
        if icon is not None:
            a.setIcon(self.style().standardIcon(icon))
        if shortcut:
            a.setShortcut(QKeySequence(shortcut))
        if tip:
            a.setStatusTip(tip)
        a.triggered.connect(slot)
        return a

    def _build_actions(self):
        S = QStyle
        self.a_new = self._act("Nouveau", self.new_project, QKeySequence.New, S.SP_FileIcon)
        self.a_open = self._act("Ouvrir…", self.open_project, QKeySequence.Open, S.SP_DialogOpenButton)
        self.a_save = self._act("Enregistrer", self.save_project, QKeySequence.Save, S.SP_DialogSaveButton)
        self.a_saveas = self._act("Enregistrer sous…", self.save_project_as, QKeySequence.SaveAs)
        self.a_import = self._act("Importer une liasse Excel…", self.import_workbook, "Ctrl+I",
                                  S.SP_ArrowDown, "Importe identification, balance N et N-1 d'un classeur")
        self.a_imp_n = self._act("Importer la balance N…", lambda: self.import_single_balance("N"))
        self.a_imp_n1 = self._act("Importer la balance N-1…", lambda: self.import_single_balance("N1"))
        self.a_xlsx = self._act("Exporter en Excel…", self.export_excel, "Ctrl+E", S.SP_DriveHDIcon)
        self.a_pdf = self._act("Exporter en PDF…", self.export_pdf, "Ctrl+Shift+P", S.SP_FileDialogContentsView)
        self.a_print = self._act("Aperçu et impression…", self.print_preview, QKeySequence.Print,
                                 S.SP_ComputerIcon)
        self.a_quit = self._act("Quitter", self.close, QKeySequence.Quit)
        self.a_about = self._act("À propos", self.about)

        m = self.menuBar().addMenu("&Fichier")
        for a in (self.a_new, self.a_open, self.a_save, self.a_saveas):
            m.addAction(a)
        m.addSeparator()
        self.recent_menu = m.addMenu("Fichiers récents")
        m.addSeparator()
        m.addAction(self.a_quit)
        m = self.menuBar().addMenu("&Données")
        for a in (self.a_import, self.a_imp_n, self.a_imp_n1):
            m.addAction(a)
        m.addSeparator()
        m.addAction(self._act("Supprimer toutes les saisies manuelles", self.clear_overrides))
        m = self.menuBar().addMenu("É&dition des états")
        for a in (self.a_xlsx, self.a_pdf, self.a_print):
            m.addAction(a)
        m = self.menuBar().addMenu("&Aide")
        m.addAction(self.a_about)

        tb = self.addToolBar("Principal")
        tb.setMovable(False)
        tb.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        tb.setIconSize(QSize(18, 18))
        for a in (self.a_new, self.a_open, self.a_save, None, self.a_import, None,
                  self.a_xlsx, self.a_pdf, self.a_print):
            if a is None:
                tb.addSeparator()
            else:
                tb.addAction(a)
        self._refresh_recent()

    # ------------------------------------------------------------------
    def load_project(self, p: Project):
        self.project = p
        self.entity_page.load(p.entity)
        self.bal_n.set_balance(p.balance_n)
        self.bal_n1.set_balance(p.balance_n1)
        self.dirty = False
        self.recompute()

    def mark_dirty(self):
        self.dirty = True
        self._update_title()
        self._timer.start()

    def mark_dirty_now(self):
        self.dirty = True
        self.recompute()

    def recompute(self):
        self.res = compute(self.project)
        self.dash.refresh(self.project, self.res)
        for s in self.statements.values():
            s.refresh(self.res)
        self.ctl.refresh(self.res)
        n = self.res.N
        diff = n.net["BZ"] - n.passif["DZ"]
        n_err = sum(1 for c in self.res.controls if c["status"] == "err")
        col = "#2E7D32" if abs(diff) < 0.5 else "#C62828"
        self.status_eq.setText(
            f"<span style='color:{col}'><b>Actif {exporter.fmt(n.net['BZ'])} · Passif "
            f"{exporter.fmt(n.passif['DZ'])}</b></span> · Résultat N : <b>{exporter.fmt(n.cr['XI'])}</b> · "
            f"{n_err} anomalie(s)  ")
        # pastille sur l'entrée Contrôles
        it = self.nav.item(self.page_keys.index("ctl"))
        it.setText(f"Contrôles ({n_err})" if n_err else "Contrôles")
        self._update_title()

    def _update_title(self):
        name = os.path.basename(self.project.path) if self.project.path else "Sans titre"
        ent = self.project.entity.denomination
        self.setWindowTitle(f"{'*' if self.dirty else ''}{name} — {ent + ' — ' if ent else ''}{APP_NAME}")

    # ------------------------------------------------------------------
    def maybe_save(self) -> bool:
        if not self.dirty:
            return True
        r = QMessageBox.question(self, APP_NAME, "Le dossier a été modifié. Enregistrer les modifications ?",
                                 QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel)
        if r == QMessageBox.Save:
            return self.save_project()
        return r == QMessageBox.Discard

    def closeEvent(self, ev):
        if self.maybe_save():
            ev.accept()
        else:
            ev.ignore()

    def new_project(self):
        if self.maybe_save():
            self.load_project(Project())
            self.nav.setCurrentRow(1)

    def open_project(self, path=None):
        if not self.maybe_save():
            return
        if not path:
            path, _ = QFileDialog.getOpenFileName(self, "Ouvrir un dossier", self._last_dir(),
                                                  f"Dossiers états financiers (*{FILE_EXT});;"
                                                  "Classeurs Excel (*.xlsx *.xlsm)")
        if not path:
            return
        if path.lower().endswith((".xlsx", ".xlsm")):
            self.import_workbook(path)
            return
        try:
            p = Project.load(path)
        except Exception as ex:  # noqa: BLE001
            QMessageBox.critical(self, "Erreur", f"Impossible d'ouvrir le fichier :\n{ex}")
            return
        self.load_project(p)
        self._add_recent(path)
        self.statusBar().showMessage(f"Dossier ouvert : {path}", 5000)

    def save_project(self) -> bool:
        if not self.project.path:
            return self.save_project_as()
        self.entity_page.write_back()
        self.project.save(self.project.path)
        self.dirty = False
        self._update_title()
        self._add_recent(self.project.path)
        self.statusBar().showMessage("Dossier enregistré", 4000)
        return True

    def save_project_as(self) -> bool:
        e = self.project.entity
        default = os.path.join(self._last_dir(),
                               f"{(e.sigle or e.denomination or 'dossier').replace(' ', '_')}_{self.project.year}"
                               f"{FILE_EXT}")
        path, _ = QFileDialog.getSaveFileName(self, "Enregistrer le dossier", default,
                                              f"Dossiers états financiers (*{FILE_EXT})")
        if not path:
            return False
        if not path.endswith(FILE_EXT):
            path += FILE_EXT
        self.project.path = path
        return self.save_project()

    # ------------------------------------------------------------------
    def import_workbook(self, path=None):
        if not path:
            if not self.maybe_save():
                return
            path, _ = QFileDialog.getOpenFileName(self, "Importer une liasse Excel", self._last_dir(),
                                                  "Classeurs Excel (*.xlsx *.xlsm)")
        if not path:
            return
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            p, log = import_liasse(path)
        except Exception as ex:  # noqa: BLE001
            QApplication.restoreOverrideCursor()
            QMessageBox.critical(self, "Erreur d'import", str(ex))
            return
        QApplication.restoreOverrideCursor()
        self.load_project(p)
        self.dirty = True
        self._update_title()
        self.settings.setValue("last_dir", os.path.dirname(path))
        n_err = sum(1 for c in self.res.controls if c["status"] == "err")
        QMessageBox.information(self, "Import terminé", "\n".join(log) +
                                f"\n\n{n_err} anomalie(s) détectée(s) — voir la page Contrôles.")
        self.nav.setCurrentRow(0)

    def import_single_balance(self, which):
        path, _ = QFileDialog.getOpenFileName(self, "Importer une balance", self._last_dir(),
                                              "Balances (*.xlsx *.xlsm *.csv *.txt)")
        if not path:
            return
        sheet = None
        if not path.lower().endswith((".csv", ".txt")):
            sheets = list_sheets(path)
            guess = next((i for i, s in enumerate(sheets) if "BALANCE" in s.upper()
                          and (("N-1" in s.upper()) == (which == "N1"))), 0)
            sheet, ok = QInputDialog.getItem(self, "Feuille", "Feuille contenant la balance :", sheets, guess, False)
            if not ok:
                return
        try:
            bal = import_balance(path, sheet)
        except Exception as ex:  # noqa: BLE001
            QMessageBox.critical(self, "Erreur d'import", str(ex))
            return
        if not bal.accounts:
            QMessageBox.warning(self, "Import", "Aucun compte reconnu. Colonnes attendues : Compte, Intitulé, "
                                               "SI Débit, SI Crédit, Mvt Débit, Mvt Crédit, SF Débit, SF Crédit.")
            return
        if which == "N":
            self.project.balance_n = bal
            self.bal_n.set_balance(bal)
        else:
            self.project.balance_n1 = bal
            self.bal_n1.set_balance(bal)
        self.settings.setValue("last_dir", os.path.dirname(path))
        self.mark_dirty_now()
        self.statusBar().showMessage(f"{len(bal.accounts)} comptes importés", 5000)

    def clear_overrides(self):
        if self.project.overrides and QMessageBox.question(
                self, "Saisies manuelles", f"Supprimer les {len(self.project.overrides)} saisie(s) manuelle(s) ?") \
                == QMessageBox.Yes:
            self.project.overrides.clear()
            self.mark_dirty_now()

    # ------------------------------------------------------------------
    def _default_name(self, ext):
        e = self.project.entity
        base = f"ETATS_FINANCIERS_{(e.sigle or e.denomination or 'ENTITE').replace(' ', '_')}_{self.project.year}"
        return os.path.join(self._last_dir(), base + ext)

    def export_excel(self):
        path, _ = QFileDialog.getSaveFileName(self, "Exporter en Excel", self._default_name(".xlsx"),
                                              "Classeur Excel (*.xlsx)")
        if not path:
            return
        try:
            exporter.export_excel(path, self.project, self.res)
        except Exception as ex:  # noqa: BLE001
            QMessageBox.critical(self, "Erreur", f"Export impossible :\n{ex}")
            return
        self.statusBar().showMessage(f"Exporté : {path}", 6000)
        QMessageBox.information(self, "Export Excel", f"États financiers exportés :\n{path}")

    def _document(self, parts) -> QTextDocument:
        doc = QTextDocument()
        doc.setHtml(exporter.full_html(self.project, self.res, parts))
        return doc

    def export_pdf(self):
        dlg = PartsDialog(self, "Exporter en PDF")
        if not dlg.exec():
            return
        path, _ = QFileDialog.getSaveFileName(self, "Exporter en PDF", self._default_name(".pdf"),
                                              "Document PDF (*.pdf)")
        if not path:
            return
        write_pdf(path, self.project, self.res, dlg.parts())
        self.statusBar().showMessage(f"PDF généré : {path}", 6000)
        QMessageBox.information(self, "Export PDF", f"Document généré :\n{path}")

    def print_preview(self):
        from PySide6.QtPrintSupport import QPrinter, QPrintPreviewDialog
        dlg = PartsDialog(self, "Aperçu avant impression")
        if not dlg.exec():
            return
        parts = dlg.parts()
        printer = QPrinter(QPrinter.HighResolution)
        printer.setPageSize(QPageSize(QPageSize.A4))
        printer.setPageMargins(QMarginsF(12, 12, 12, 12), QPageLayout.Millimeter)
        prev = QPrintPreviewDialog(printer, self)
        prev.setWindowTitle("Aperçu des états financiers")
        prev.resize(1000, 800)
        prev.paintRequested.connect(lambda pr: render(pr, self.project, self.res, parts))
        prev.exec()

    def about(self):
        QMessageBox.about(self, APP_NAME,
                          f"<h3>{APP_NAME} {APP_VERSION}</h3>"
                          "<p>Édition des états financiers annuels selon le SYSCOHADA révisé "
                          "(Système Normal) : Bilan, Compte de résultat, Tableau des flux de trésorerie, "
                          "contrôles de cohérence et indicateurs de gestion.</p>"
                          "<p>Données : balances N et N-1 importées d'Excel/CSV ou saisies.</p>")

    # ------------------------------------------------------------------
    def _last_dir(self):
        return self.settings.value("last_dir", os.path.expanduser("~"))

    def _add_recent(self, path):
        rec = [p for p in (self.settings.value("recent", []) or []) if p != path]
        rec.insert(0, path)
        self.settings.setValue("recent", rec[:8])
        self.settings.setValue("last_dir", os.path.dirname(path))
        self._refresh_recent()

    def _refresh_recent(self):
        self.recent_menu.clear()
        rec = self.settings.value("recent", []) or []
        if isinstance(rec, str):
            rec = [rec]
        for p in rec:
            a = QAction(p, self)
            a.triggered.connect(lambda _=False, x=p: self.open_project(x))
            self.recent_menu.addAction(a)
        self.recent_menu.setEnabled(bool(rec))


