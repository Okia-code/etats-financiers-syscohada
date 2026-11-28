"""Rendu paginé des états (PDF et impression) : un état par page A4, ajusté à la page."""
from __future__ import annotations

from PySide6.QtCore import QMarginsF, QRectF
from PySide6.QtGui import (QPageLayout, QPageSize, QPainter, QPdfWriter, QTextDocument)

from .. import exporter
from ..model import APP_NAME


def _sections(project, res, parts):
    css = f"<style>{exporter._CSS}</style>"
    out = []
    for part in parts:
        if part == "GARDE":
            body = exporter.cover_html(project)
        elif part == "CONTROLES":
            body = exporter.controls_html(project, res)
        else:
            body = exporter.statement_html(part, project, res)
        out.append(f"<html><head><meta charset='utf-8'>{css}</head><body>{body}</body></html>")
    return out


def render(device, project, res, parts) -> None:
    """Dessine les sections sur un QPdfWriter ou un QPrinter."""
    layout = device.pageLayout()
    dpi = device.resolution()
    page = layout.paintRectPixels(dpi)
    painter = QPainter(device)
    try:
        first = True
        for html in _sections(project, res, parts):
            doc = QTextDocument()
            doc.setDocumentMargin(0)
            doc.setHtml(html)
            base = dpi / 96.0
            width_css = page.width() / base
            doc.setTextWidth(width_css)
            h_css = doc.size().height()
            page_h_css = page.height() / base
            # Ajuste à une page si le dépassement est raisonnable (états de la liasse = 1 page)
            if h_css > page_h_css and h_css <= page_h_css * 1.8:
                shrink = page_h_css / h_css
                width_css = page.width() / (base * shrink)
                doc.setTextWidth(width_css)
                # ré-évaluation après élargissement
                h_css = doc.size().height()
                shrink = min(shrink, page_h_css / h_css) if h_css > page_h_css else shrink
                scale = base * shrink
            else:
                scale = base
            ph = page.height() / scale
            y = 0.0
            while y < h_css - 1:
                if not first:
                    device.newPage()
                first = False
                painter.save()
                painter.scale(scale, scale)
                painter.translate(0, -y)
                doc.drawContents(painter, QRectF(0, y, width_css, ph))
                painter.restore()
                y += ph
    finally:
        painter.end()


def write_pdf(path, project, res, parts) -> None:
    w = QPdfWriter(path)
    w.setPageSize(QPageSize(QPageSize.A4))
    w.setPageOrientation(QPageLayout.Portrait)
    w.setPageMargins(QMarginsF(12, 12, 12, 12), QPageLayout.Millimeter)
    w.setResolution(300)
    w.setTitle(f"États financiers {project.entity.denomination} {project.year}")
    w.setCreator(APP_NAME)
    render(w, project, res, parts)
