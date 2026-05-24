# ui/optimizacion_tab.py
"""
Pestaña de Optimización — Peephole sobre código de pila.

Vista única: tabla de dos columnas
  · Izquierda  — Código Intermedio (instrucciones originales)
  · Derecha    — Código Optimizado
  Si N instrucciones se condensan a M, la celda derecha abarca las N filas izquierdas.
"""

import re as _re

from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QFrame, QScrollArea,
)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont

from ui.theme import ACENTO, BORDE, PANEL2, FONT_MONO, FONT_UI
from ui.codegen_tab import _KW_COLOR_MAP   # misma paleta que la pestaña de generación

_COLOR_ORIG = '#f87171'
_COLOR_OPT  = '#4ade80'
_COLOR_ELIM = '#4b5563'

_CHIP_COLORES = {
    'Constant Folding':     '#b89a52',
    'Dead GOTO':            '#8878a8',
    'Dead Code':            '#c07a50',
    'Redundant LOAD-STORE': '#4e93a8',
    'Double NEG':           '#6e9e82',
}


# ── Colorear una instrucción como HTML ───────────────────────────────────────
def _instr_html(text, force_kw_color=None):
    """Devuelve HTML con el keyword coloreado y los argumentos en gris."""
    text = text.strip()
    if not text:
        return ''
    parts = text.split(None, 1)
    keyword = parts[0]
    kw_color = force_kw_color or _KW_COLOR_MAP.get(keyword, '#d4d4d4')

    html = (
        f'<span style="font-family:\'Cascadia Code\',monospace;font-size:14px;">'
        f'<span style="color:{kw_color};font-weight:700;">{keyword}</span>'
    )
    if len(parts) > 1:
        arg = (parts[1]
               .replace('&', '&amp;')
               .replace('<', '&lt;')
               .replace('>', '&gt;'))
        html += f' <span style="color:#888888">{arg}</span>'
    html += '</span>'
    return html


# ── Construir grupos a partir de originales + cambios ────────────────────────
def _build_groups(originales, cambios):
    """
    Retorna una lista de grupos:
      {'orig': [str], 'opt': [str], 'changed': bool, 'tipo': str, 'desc': str}
    """
    if not originales:
        return []

    used = [False] * len(originales)
    group_at = {}

    for c in cambios:
        orig_seq = [s.strip() for s in c.get('original', [])]
        n = len(orig_seq)
        if n == 0:
            continue
        for i in range(len(originales) - n + 1):
            if used[i]:
                continue
            window = [originales[i + j].strip() for j in range(n)]
            if window == orig_seq and not any(used[i + j] for j in range(n)):
                group_at[i] = c
                for j in range(n):
                    used[i + j] = True
                break

    groups = []
    i = 0
    while i < len(originales):
        if i in group_at:
            c = group_at[i]
            groups.append({
                'orig': [s.strip() for s in c['original']],
                'opt':  [s.strip() for s in c.get('resultado', [])],
                'changed': True,
                'tipo': c.get('tipo', ''),
                'desc': c.get('descripcion', ''),
            })
            i += len(c['original'])
        else:
            instr = originales[i].strip()
            groups.append({
                'orig': [instr],
                'opt':  [instr],
                'changed': False,
                'tipo': '',
                'desc': '',
            })
            i += 1

    return groups


# ── Fila / Grupo visual ───────────────────────────────────────────────────────
class _FilaGrupo(QWidget):
    ROW_H    = 30   # px por instrucción
    ROW_SEP  = 2    # separación entre instrucciones del mismo grupo

    def __init__(self, grupo, parent=None):
        super().__init__(parent)
        orig    = grupo['orig']
        opt     = grupo['opt']
        changed = grupo['changed']
        tipo    = grupo.get('tipo', '')

        n       = len(orig)
        total_h = n * self.ROW_H + max(0, n - 1) * self.ROW_SEP
        self.setFixedHeight(total_h)

        lo = QHBoxLayout(self)
        lo.setContentsMargins(0, 0, 0, 0)
        lo.setSpacing(0)

        # ── Columna izquierda: instrucciones originales ──────────────────────
        left_w = QWidget()
        left_w.setStyleSheet('background: transparent;')
        left_lo = QVBoxLayout(left_w)
        left_lo.setContentsMargins(14, 0, 10, 0)
        left_lo.setSpacing(self.ROW_SEP)

        for instr in orig:
            lbl = QLabel()
            lbl.setFixedHeight(self.ROW_H)
            lbl.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
            lbl.setTextFormat(Qt.RichText)
            lbl.setText(_instr_html(instr))
            left_lo.addWidget(lbl)

        lo.addWidget(left_w, stretch=1)

        # ── Divisor vertical ─────────────────────────────────────────────────
        div = QFrame()
        div.setFrameShape(QFrame.VLine)
        div.setFixedWidth(1)
        div.setStyleSheet('background: #1e1e1e; color: #1e1e1e; border: none;')
        lo.addWidget(div)

        # ── Columna derecha: instrucción optimizada ───────────────────────────
        right_w = QWidget()
        right_w.setStyleSheet('background: transparent;')
        right_lo = QVBoxLayout(right_w)
        right_lo.setContentsMargins(14, 0, 10, 0)
        right_lo.setSpacing(0)

        lbl_r = QLabel()
        lbl_r.setFixedHeight(total_h)
        lbl_r.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        lbl_r.setTextFormat(Qt.RichText)

        if changed:
            if opt:
                lbl_r.setText(_instr_html(opt[0]))
            else:
                lbl_r.setText(
                    f'<span style="font-family:\'Cascadia Code\',monospace;font-size:12px;'
                    f'color:{_COLOR_ELIM};font-style:italic;">eliminado</span>'
                )
        else:
            lbl_r.setText(_instr_html(opt[0]) if opt else '')

        right_lo.addWidget(lbl_r)
        right_lo.addStretch()
        lo.addWidget(right_w, stretch=1)

        # Si es un grupo cambiado con más de 1 fila, mostrar badge de tipo
        if changed and tipo and n > 1:
            color_tipo = _CHIP_COLORES.get(tipo, '#888888')
            badge = QLabel(tipo)
            badge.setStyleSheet(
                f'color: {color_tipo}; font-size: 8px; font-weight: 700;'
                f'font-family: {FONT_UI}; letter-spacing: 0.5px;'
                f'background: {color_tipo}18; border: 1px solid {color_tipo}33;'
                f'border-radius: 2px; padding: 0px 5px;'
            )
            badge.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
            badge.setFixedHeight(14)
            # Superponemos el badge en la esquina inferior derecha del widget derecho
            badge.setParent(right_w)
            badge.adjustSize()
            badge.move(14, total_h - 16)
            badge.show()


# ── Separador entre grupos ────────────────────────────────────────────────────
class _SepGrupo(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(1)
        self.setStyleSheet('background: #141414; border: none;')


# ── Área de tabla principal ───────────────────────────────────────────────────
class _TablaOpt(QScrollArea):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setStyleSheet(
            'QScrollArea { border: none; background: #080808; }'
            'QScrollBar:vertical { background: #0d0d0d; width: 6px; border: none; }'
            'QScrollBar::handle:vertical { background: #222222; border-radius: 3px; }'
            'QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }'
        )

        self._outer = QWidget()
        self._outer.setStyleSheet('background: #080808;')
        outer_lo = QVBoxLayout(self._outer)
        outer_lo.setContentsMargins(0, 0, 0, 0)
        outer_lo.setSpacing(0)

        # Encabezados de columna
        col_hdr = QWidget()
        col_hdr.setFixedHeight(34)
        col_hdr.setStyleSheet(
            'background: #0c0c0c; border-bottom: 1px solid #1a1a1a;'
        )
        ch_lo = QHBoxLayout(col_hdr)
        ch_lo.setContentsMargins(14, 0, 14, 0)
        ch_lo.setSpacing(0)

        def _col_title(txt, color):
            l = QLabel(txt)
            l.setStyleSheet(
                f'color: {color}; font-size: 13px; font-weight: 700;'
                f'font-family: {FONT_UI}; letter-spacing: 0.5px;'
            )
            l.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
            return l

        ch_lo.addWidget(_col_title('Código Intermedio', '#a0a0a0'), stretch=1)
        div_hdr = QFrame()
        div_hdr.setFrameShape(QFrame.VLine)
        div_hdr.setFixedWidth(1)
        div_hdr.setStyleSheet('background: #1e1e1e; border: none; color: #1e1e1e;')
        ch_lo.addWidget(div_hdr)
        ch_lo.addWidget(_col_title('  Código Optimizado', '#a0a0a0'), stretch=1)

        outer_lo.addWidget(col_hdr)

        # Contenedor de filas (se reconstruye en cada actualización)
        self._filas_w = QWidget()
        self._filas_w.setStyleSheet('background: #080808;')
        self._filas_lo = QVBoxLayout(self._filas_w)
        self._filas_lo.setContentsMargins(0, 0, 0, 0)
        self._filas_lo.setSpacing(0)
        self._filas_lo.addStretch()

        outer_lo.addWidget(self._filas_w)
        outer_lo.addStretch()

        self.setWidget(self._outer)
        self._mostrar_placeholder()

    def _limpiar_filas(self):
        while self._filas_lo.count():
            item = self._filas_lo.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

    def _mostrar_placeholder(self):
        self._limpiar_filas()
        lbl = QLabel('Analiza código primero para ver la comparación.')
        lbl.setAlignment(Qt.AlignCenter)
        lbl.setStyleSheet(
            f'color: #252525; font-size: 13px; font-family: {FONT_UI}; padding: 40px;'
        )
        self._filas_lo.addWidget(lbl)

    def actualizar(self, grupos):
        self._limpiar_filas()

        if not grupos:
            self._mostrar_placeholder()
            return

        hay_cambios = any(g['changed'] for g in grupos)

        if not hay_cambios:
            # Sin optimizaciones: mostrar las instrucciones en ambos lados
            for g in grupos:
                fila = _FilaGrupo(g)
                self._filas_lo.addWidget(fila)
                self._filas_lo.addWidget(_SepGrupo())
        else:
            prev_changed = None
            for g in grupos:
                fila = _FilaGrupo(g)
                self._filas_lo.addWidget(fila)
                # Separador más visible entre grupos cambiados y normales
                sep = _SepGrupo()
                if g['changed'] or prev_changed:
                    sep.setStyleSheet('background: #222222; border: none;')
                self._filas_lo.addWidget(sep)
                prev_changed = g['changed']

        self._filas_lo.addStretch()

    def limpiar(self):
        self._mostrar_placeholder()


# ── PanelOptimizacion ─────────────────────────────────────────────────────────
class PanelOptimizacion(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self._build()

    def _build(self):
        lo = QVBoxLayout(self)
        lo.setContentsMargins(0, 0, 0, 0)
        lo.setSpacing(0)

        # ── Cabecera ──────────────────────────────────
        hdr = QWidget()
        hdr.setFixedHeight(48)
        hdr.setStyleSheet('background: #0d0d0d; border-bottom: 1px solid #1e1e1e;')
        hl = QHBoxLayout(hdr)
        hl.setContentsMargins(18, 0, 18, 0)
        hl.setSpacing(10)

        t_blk = QWidget()
        t_blk.setAttribute(Qt.WA_TranslucentBackground)
        tl = QVBoxLayout(t_blk)
        tl.setContentsMargins(0, 0, 0, 0)
        tl.setSpacing(1)
        t1 = QLabel('Optimización  —  Peephole')
        t1.setStyleSheet(
            f'color: {ACENTO}; font-size: 16px; font-weight: 700; font-family: {FONT_UI};'
        )
        t2 = QLabel(
            'Constant folding · Dead goto · Dead code · Redundant load-store · Double neg'
        )
        t2.setStyleSheet(f'color: #909090; font-size: 12px; font-family: {FONT_UI};')
        tl.addWidget(t1)
        tl.addWidget(t2)
        hl.addWidget(t_blk)
        hl.addStretch()

        self._lbl_stats = QLabel('')
        self._lbl_stats.setStyleSheet(
            f'color: #606060; font-size: 11px; font-weight: 600; font-family: {FONT_MONO};'
        )
        hl.addWidget(self._lbl_stats)
        lo.addWidget(hdr)

        # ── Fila de chips ─────────────────────────────
        self._chips_bar = QWidget()
        self._chips_bar.setFixedHeight(30)
        self._chips_bar.setStyleSheet('background: #0a0a0a; border-bottom: 1px solid #141414;')
        self._chips_lo = QHBoxLayout(self._chips_bar)
        self._chips_lo.setContentsMargins(16, 0, 16, 0)
        self._chips_lo.setSpacing(6)
        self._chips_lo.addStretch()
        lo.addWidget(self._chips_bar)

        # ── Tabla ─────────────────────────────────────
        self._tabla = _TablaOpt()
        lo.addWidget(self._tabla, stretch=1)

    def _actualizar_chips(self, cambios):
        while self._chips_lo.count():
            item = self._chips_lo.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        tipos = {}
        for c in cambios:
            t = c.get('tipo', '')
            tipos[t] = tipos.get(t, 0) + 1

        if not tipos:
            lbl = QLabel('Sin optimizaciones aplicadas')
            lbl.setStyleSheet(
                f'color: #2e2e2e; font-size: 9px; font-family: {FONT_UI};'
            )
            self._chips_lo.addWidget(lbl)
        else:
            for tipo, cnt in tipos.items():
                color = _CHIP_COLORES.get(tipo, '#888888')
                chip = QLabel(f'{tipo}  ×{cnt}')
                chip.setStyleSheet(
                    f'color: {color}; font-size: 9px; font-weight: 700;'
                    f'font-family: {FONT_UI};'
                    f'background: {color}15; border: 1px solid {color}33;'
                    f'border-radius: 8px; padding: 1px 8px;'
                )
                self._chips_lo.addWidget(chip)

        self._chips_lo.addStretch()

    def actualizar(self, originales, optimizadas, cambios):
        n_orig    = len(originales)
        n_opt     = len(optimizadas)
        reduccion = n_orig - n_opt

        if n_orig > 0:
            if reduccion > 0:
                pct = int(reduccion / n_orig * 100)
                self._lbl_stats.setText(
                    f'{n_orig}  →  {n_opt} instr.   -{reduccion}  ({pct}%)'
                )
            else:
                self._lbl_stats.setText(f'{n_orig} instrucciones  —  sin cambios')
        else:
            self._lbl_stats.setText('')

        self._actualizar_chips(cambios)

        grupos = _build_groups(originales, cambios)
        self._tabla.actualizar(grupos)

    def limpiar(self):
        self._lbl_stats.setText('')
        self._actualizar_chips([])
        self._tabla.limpiar()
