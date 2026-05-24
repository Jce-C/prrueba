from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QTableWidget,
    QTableWidgetItem, QHeaderView, QTextEdit
)
from PyQt5.QtCore import Qt
from ui.theme import ACENTO, PANEL, PANEL2, BORDE, TEXTO, TEXTO2, FONT_MONO, FONT_UI, TABLE_QSS


def _sec_header(texto, color=None):
    w = QWidget()
    w.setFixedHeight(38)
    w.setStyleSheet(
        f'background:rgba(0,0,0,0.45);border-bottom:1px solid {BORDE};'
    )
    lo = QHBoxLayout(w)
    lo.setContentsMargins(16, 0, 16, 0)
    lbl = QLabel(texto)
    lbl.setStyleSheet(
        f'color:{color or ACENTO};font-size:14px;font-weight:800;'
        f'letter-spacing:1.5px;font-family:{FONT_UI};background:transparent;'
    )
    lo.addWidget(lbl)
    lo.addStretch()
    return w


class PanelSemantico(QWidget):
    """Pestaña con la tabla de símbolos y los errores del análisis semántico."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TranslucentBackground)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        layout.addWidget(_sec_header('TABLA DE SÍMBOLOS  ·  Variables y Ámbitos'))

        self.tabla = QTableWidget(0, 4)
        self.tabla.setHorizontalHeaderLabels(["Nombre", "Tipo", "Ámbito", "Línea"])
        self.tabla.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.tabla.setAlternatingRowColors(True)
        self.tabla.setShowGrid(False)
        self.tabla.setEditTriggers(QTableWidget.NoEditTriggers)
        self.tabla.setSelectionBehavior(QTableWidget.SelectRows)
        self.tabla.verticalHeader().setVisible(False)
        self.tabla.setStyleSheet(TABLE_QSS)
        layout.addWidget(self.tabla, stretch=3)

        layout.addWidget(_sec_header('ERRORES SEMÁNTICOS', '#ef4444'))

        self.area_errores = QTextEdit()
        self.area_errores.setReadOnly(True)
        self.area_errores.setStyleSheet(
            f"QTextEdit {{"
            f"    background: rgba(8,4,4,0.9);"
            f"    color: #ef4444;"
            f"    border: none;"
            f"    border-top: 1px solid rgba(239,68,68,0.15);"
            f"    font-family: {FONT_MONO};"
            f"    font-size: 12px;"
            f"    padding: 10px 14px;"
            f"}}"
        )
        self.area_errores.setMaximumHeight(130)
        layout.addWidget(self.area_errores)

    def actualizar(self, errores, tabla_simbolos):
        self.area_errores.clear()
        if errores:
            self.area_errores.setPlainText("\n".join(errores))
        else:
            self.area_errores.setStyleSheet(
                f"QTextEdit {{"
                f"    background: rgba(4,8,4,0.9);"
                f"    color: #22c55e;"
                f"    border: none;"
                f"    border-top: 1px solid rgba(34,197,94,0.15);"
                f"    font-family: {FONT_MONO};"
                f"    font-size: 12px;"
                f"    padding: 10px 14px;"
                f"}}"
            )
            self.area_errores.setPlainText("Sin errores semánticos.")

        self.tabla.setRowCount(0)
        for i, ambito in enumerate(tabla_simbolos):
            for nombre, info in ambito.items():
                row = self.tabla.rowCount()
                self.tabla.insertRow(row)
                ambito_txt = "Global" if i == 0 else f"Local (Nivel {i})"
                for col, txt in enumerate([nombre, str(info['tipo']), ambito_txt, str(info['linea'])]):
                    item = QTableWidgetItem(txt)
                    item.setTextAlignment(Qt.AlignCenter)
                    self.tabla.setItem(row, col, item)
                self.tabla.setRowHeight(row, 30)

    def limpiar(self):
        self.tabla.setRowCount(0)
        self.area_errores.clear()
        self.area_errores.setStyleSheet(
            f"QTextEdit {{"
            f"    background: rgba(8,4,4,0.9);"
            f"    color: #ef4444;"
            f"    border: none;"
            f"    border-top: 1px solid rgba(239,68,68,0.15);"
            f"    font-family: {FONT_MONO};"
            f"    font-size: 12px;"
            f"    padding: 10px 14px;"
            f"}}"
        )
