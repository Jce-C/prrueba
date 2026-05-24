import os
import sys
import json

from PyQt5.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel,
    QListWidget, QListWidgetItem, QPushButton,
)
from ui.theme import ACENTO, BORDE, PANEL2

_BASE = os.path.dirname(sys.executable) if getattr(sys, 'frozen', False) \
    else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SESIONES_FILE = os.path.join(_BASE, 'sesiones.json')


def cargar_sesiones():
    try:
        if os.path.exists(SESIONES_FILE):
            with open(SESIONES_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
    except Exception:
        pass
    return []


def guardar_sesiones(sesiones):
    try:
        with open(SESIONES_FILE, 'w', encoding='utf-8') as f:
            json.dump(sesiones, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


class DialogoSesiones(QDialog):
    """Diálogo para cargar o eliminar sesiones de código guardadas."""

    def __init__(self, sesiones, parent=None):
        super().__init__(parent)
        self.setWindowTitle('Sesiones guardadas')
        self.setMinimumSize(500, 380)
        self.setStyleSheet(f"""
            QDialog {{ background:#141414; color:#e8e8e8; }}
            QListWidget {{
                background:{PANEL2}; color:#e8e8e8;
                border:1px solid {BORDE};
                font-size:12px; font-family:Consolas; padding:4px;
            }}
            QListWidget::item {{ padding:10px 8px; border-bottom:1px solid #1c1c1c; }}
            QListWidget::item:selected {{ background:#2a1f00; color:{ACENTO}; border-left:3px solid {ACENTO}; }}
            QPushButton {{
                background:#1c1c1c; color:#e8e8e8;
                border:1px solid {BORDE}; padding:6px 16px;
                font-size:11px; font-weight:600;
            }}
            QPushButton:hover {{ background:{BORDE}; color:{ACENTO}; }}
        """)
        self.sesiones  = sesiones
        self.seleccion = None
        self._build()

    def _build(self):
        lay = QVBoxLayout(self)

        lbl = QLabel(f'  {len(self.sesiones)} sesion(es) guardada(s)')
        lbl.setStyleSheet(f'color:{ACENTO};font-weight:bold;font-size:13px;padding:4px;')
        lay.addWidget(lbl)

        self.lista = QListWidget()
        for s in reversed(self.sesiones):
            item = QListWidgetItem(f"{s['nombre']}    {s.get('fecha', '')}")
            item.setData(32, s['codigo'])
            self.lista.addItem(item)
        self.lista.itemDoubleClicked.connect(self._cargar)
        lay.addWidget(self.lista)

        blay = QHBoxLayout()
        btn_car = QPushButton('Cargar')
        btn_car.setStyleSheet(
            f'background:{ACENTO};color:#000000;font-weight:700;border:none;padding:6px 16px;')
        btn_car.clicked.connect(self._cargar)
        btn_del = QPushButton('Eliminar')
        btn_del.clicked.connect(self._eliminar)
        btn_cer = QPushButton('Cerrar')
        btn_cer.clicked.connect(self.reject)
        blay.addWidget(btn_car)
        blay.addWidget(btn_del)
        blay.addStretch()
        blay.addWidget(btn_cer)
        lay.addLayout(blay)

    def _cargar(self):
        item = self.lista.currentItem()
        if item:
            self.seleccion = item.data(32)
            self.accept()

    def _eliminar(self):
        row = self.lista.currentRow()
        if row < 0:
            return
        idx = len(self.sesiones) - 1 - row
        self.sesiones.pop(idx)
        guardar_sesiones(self.sesiones)
        self.lista.takeItem(row)
