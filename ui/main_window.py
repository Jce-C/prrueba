import re
import datetime
import sys
import io
import contextlib

from PyQt5.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QSplitter, QStackedWidget,
    QTextEdit, QFileDialog, QInputDialog, QShortcut,
)
from PyQt5.QtCore import Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QColor, QFont, QKeySequence, QPixmap

from ui.theme import (
    QSS, OUTPUT_QSS, ACENTO, ACENTO2, BORDE, PANEL, PANEL2,
    TEXTO, TEXTO2, FONT_UI, FONT_MONO
)
from ui.editor import EditorCodigo
from ui.panels import PanelFondoCompleto, MacCard
from ui.lexical_tab import TablaLexica
from ui.syntactic_tab import PanelArbol
from ui.semantic_tab import PanelSemantico
from ui.sessions import cargar_sesiones, guardar_sesiones, DialogoSesiones
from ui.info_tab import PanelInfo
from compiler.lexer import tokenizar
from compiler.parser import AnalizadorSintactico
from compiler.semantic import AnalizadorSemantico
from compiler.codegen import GeneradorTresDirecciones, GeneradorPila, GeneradorCodigoMaquina
from compiler.optimizer import optimizar
from compiler.objeto import GeneradorObjeto
from ui.codegen_tab import PanelGeneracion
from ui.optimizacion_tab import PanelOptimizacion
from ui.objeto_tab import PanelObjeto

INTEGRANTES  = ['Jose Barreto', 'Jhon Mindiola', 'Yeleinys Gomez']
_DEBOUNCE_MS = 600

_RE_LINEA = re.compile(r'[Ll]ínea\s+(\d+)', re.IGNORECASE)
_RE_COL   = re.compile(r'[Cc]ol(?:umna)?\s*[:\.]?\s*(\d+)')


class ZoomableTextEdit(QTextEdit):
    def wheelEvent(self, event):
        if event.modifiers() & Qt.ControlModifier:
            delta = event.angleDelta().y()
            if delta > 0: self.zoomIn(1)
            elif delta < 0: self.zoomOut(1)
            event.accept()
        else:
            super().wheelEvent(event)


class PillTabWidget(QWidget):
    """Tab widget con botones tipo pildora estilo la segunda imagen."""

    currentChanged = pyqtSignal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setStyleSheet('background: transparent;')
        self.setAutoFillBackground(False)
        self._btns   = []
        self._colors = {}
        self._current = 0

        vl = QVBoxLayout(self)
        vl.setContentsMargins(0, 0, 0, 0)
        vl.setSpacing(0)

        bar_wrap = QWidget()
        bar_wrap.setStyleSheet(
            'QWidget { background: rgba(255,255,255,4); }'
            'QWidget { border-bottom: 1px solid rgba(255,255,255,18); }'
        )
        bar_wrap.setFixedHeight(44)
        self._bar_l = QHBoxLayout(bar_wrap)
        self._bar_l.setContentsMargins(12, 6, 12, 6)
        self._bar_l.setSpacing(3)
        self._bar_l.addStretch()
        vl.addWidget(bar_wrap)

        self._stack = QStackedWidget()
        self._stack.setStyleSheet('background: transparent;')
        vl.addWidget(self._stack)

    def addTab(self, widget, label):
        idx = len(self._btns)
        btn = QPushButton(label)
        btn.setCheckable(True)
        btn.setFixedHeight(28)
        btn.setCursor(Qt.PointingHandCursor)
        btn.clicked.connect(lambda _, i=idx: self.setCurrentIndex(i))
        self._btns.append(btn)
        self._bar_l.insertWidget(self._bar_l.count() - 1, btn)
        self._stack.addWidget(widget)
        if idx == 0:
            btn.setChecked(True)
        self._updateStyles()
        return idx

    def setCurrentIndex(self, idx):
        if 0 <= idx < len(self._btns):
            self._current = idx
            self._stack.setCurrentIndex(idx)
            self._updateStyles()
            self.currentChanged.emit(idx)

    def currentIndex(self):
        return self._current

    def setTabText(self, idx, text):
        if 0 <= idx < len(self._btns):
            self._btns[idx].setText(text)

    def tabBar(self):
        return self

    def setTabTextColor(self, idx, color):
        self._colors[idx] = color.name() if hasattr(color, 'name') else str(color)
        self._updateStyles()

    def _updateStyles(self):
        _INACTIVE_DEFAULTS = {'#606060', '#aaaaaa', '#555555', '#888888'}
        for i, btn in enumerate(self._btns):
            is_sel = i == self._current
            stored = self._colors.get(i)
            if is_sel:
                # Tab seleccionado: usar color especial solo si es de datos/error, sino ACENTO
                fg = stored if (stored and stored not in _INACTIVE_DEFAULTS) else ACENTO
                btn.setStyleSheet(
                    f'QPushButton {{ background: rgba(245,158,11,0.18); color: {fg}; '
                    f'font-weight: 700; font-size: 10px; font-family: {FONT_UI}; '
                    f'border: 1px solid rgba(245,158,11,0.35); border-radius: 6px; '
                    f'padding: 0 10px; letter-spacing: 0.4px; }}'
                    f'QPushButton:hover {{ background: rgba(245,158,11,0.25); }}'
                )
            else:
                col = stored if stored else '#606060'
                btn.setStyleSheet(
                    f'QPushButton {{ background: transparent; color: {col}; '
                    f'font-weight: 600; font-size: 10px; font-family: {FONT_UI}; '
                    f'border: 1px solid transparent; border-radius: 6px; '
                    f'padding: 0 10px; letter-spacing: 0.4px; }}'
                    f'QPushButton:hover {{ background: rgba(255,255,255,0.06); '
                    f'color: #999999; }}'
                )


def _extraer_linea(mensaje):
    m = _RE_LINEA.search(mensaje)
    return int(m.group(1)) if m else 0


def _es_advertencia(mensaje):
    return mensaje.lstrip().lower().startswith('advertencia')


def _html_escape(txt):
    return txt.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')


def _limpiar_msg(msg):
    txt = re.sub(r'^[Ll]ínea\s+\S+\s*:\s*', '', msg)
    txt = re.sub(r'\[E[1-4]-[^\]]+\]\s*', '', txt)
    return txt.strip()


def _tipo_error(msg, es_adv):
    if es_adv:
        return 'Advertencia'
    if '[E4-Global]'      in msg: return 'E4 · Global'
    if '[E3-Producción]'  in msg: return 'E3 · Producción'
    if '[E2-Frase]'       in msg: return 'E2 · Frase'
    if '[E1-Pánico]'      in msg: return 'E1 · Pánico'
    m = msg.lower()
    if any(k in m for k in ('token inesperado', 'inválid', 'paréntesis', 'sintác',
                             'fin de archivo', 'expresión inválida', 'lista', "sin ':'",
                             'sentencia compuesta', 'bloque indentado')):
        return 'SyntaxError'
    if any(k in m for k in ('semántic', 'tipo', 'definid', 'incompatible',
                             'no se puede', 'no es válida', 'se llama como',
                             'sobrescribe')):
        return 'SemanticError'
    if any(k in m for k in ('carácter no reconocido', 'léx')):
        return 'LexError'
    return 'Error'


def _tag_error(tipo_err, es_adv):
    if es_adv:
        return 'ADVERTENCIA     ', '#fbbf24', '#fde68a'
    if tipo_err in ('E1 · Pánico', 'E2 · Frase', 'E3 · Producción', 'SyntaxError'):
        return 'ERROR SINTÁCTICO', '#ff6b6b', '#ffcccc'
    if tipo_err == 'E4 · Global':
        return 'AVISO GLOBAL    ', '#60a5fa', '#bfdbfe'
    if tipo_err == 'SemanticError':
        return 'ERROR SEMÁNTICO ', '#ff9f43', '#ffe0c2'
    if tipo_err == 'LexError':
        return 'ERROR LÉXICO    ', '#ff6b6b', '#ffcccc'
    return 'ERROR           ', '#ff6b6b', '#ffcccc'


def _label_salida(tipo_err, es_adv):
    if es_adv:                                         return 'Advertencia'
    if tipo_err in ('E1 · Pánico', 'E2 · Frase',
                    'E3 · Producción', 'SyntaxError'): return 'SyntaxError'
    if tipo_err == 'E4 · Global':                      return 'Aviso'
    if tipo_err == 'SemanticError':                    return 'SemanticError'
    if tipo_err == 'LexError':                         return 'LexError'
    return 'Error'


_PREFIX_PROBLEMAS = ' ' * 19
_RE_IDENT_MSG = re.compile(r"'([A-Za-z_]\w*)'")


def _col_identificador(msg, linea_txt):
    m = _RE_IDENT_MSG.search(msg)
    if not m:
        return 0
    nombre = m.group(1)
    pm = re.search(r'(?<!\w)' + re.escape(nombre) + r'(?!\w)', linea_txt)
    return pm.start() + 1 if pm else 0


def _construir_html_errores(todos_los_errores, codigo=''):
    lineas_codigo = codigo.splitlines() if codigo else []
    n_err = sum(1 for _, es_adv in todos_los_errores if not es_adv)
    n_adv = sum(1 for _, es_adv in todos_los_errores if es_adv)

    bloques = []
    for msg, es_adv in todos_los_errores:
        ln_m    = _RE_LINEA.search(msg)
        ln_int  = int(ln_m.group(1)) if ln_m else 0
        col_m   = _RE_COL.search(msg)
        col_int = int(col_m.group(1)) if col_m else 0

        msg_clean = _limpiar_msg(msg)
        tipo_err  = _tipo_error(msg, es_adv)
        tag, tag_col, msg_col = _tag_error(tipo_err, es_adv)

        if ln_int > 0:
            ref = f'Línea {ln_int}: '
        elif re.search(r'[Ll]ínea\s+final', msg):
            ref = 'Línea final: '
        else:
            ref = ''

        bloques.append(
            f'<div style="margin:0;padding:1px 0;white-space:pre;">'
            f'<span style="color:{tag_col};font-weight:700;">[{tag}]</span>'
            f' <span style="color:#888888;">{_html_escape(ref)}</span>'
            f'<span style="color:{msg_col};">{_html_escape(msg_clean)}</span>'
            f'</div>'
        )

        if ln_int > 0 and 1 <= ln_int <= len(lineas_codigo):
            linea_txt = lineas_codigo[ln_int - 1]
            if col_int > 0:
                caret_col = col_int - 1
            else:
                col_inf   = _col_identificador(msg_clean, linea_txt)
                caret_col = (col_inf - 1) if col_inf > 0 else len(linea_txt.rstrip())
            caret_col = max(0, caret_col)
            caret_str = _PREFIX_PROBLEMAS + ' ' * caret_col + '^'
            bloques.append(
                f'<div style="margin:0;padding:0;white-space:pre;">'
                f'<span style="color:#5a5a6e;">{_PREFIX_PROBLEMAS}{_html_escape(linea_txt)}</span>'
                f'</div>'
                f'<div style="margin:0 0 8px 0;padding:0;white-space:pre;">'
                f'<span style="color:{tag_col};font-weight:700;">{_html_escape(caret_str)}</span>'
                f'</div>'
            )
        else:
            bloques.append('<div style="margin-bottom:6px;"></div>')

    if n_err > 0 and n_adv > 0:
        summary, sum_col = f'Total: {n_err} error(es), {n_adv} advertencia(s). Compilación fallida.', '#ff6b6b'
    elif n_err > 0:
        summary, sum_col = f'Total: {n_err} error(es). Compilación fallida.', '#ff6b6b'
    else:
        summary, sum_col = f'Total: {n_adv} advertencia(s). Compilación exitosa con advertencias.', '#fbbf24'

    return (
        '<html><body style="margin:0;padding:12px 16px;background:#111111;">'
        '<div style="font-family:Consolas,\'Courier New\',monospace;font-size:13px;line-height:1.65;">'
        + ''.join(bloques)
        + f'<div style="margin-top:10px;padding-top:8px;border-top:1px solid #2a2a2a;'
          f'color:{sum_col};font-weight:700;white-space:pre;">{_html_escape(summary)}</div>'
        + '</div></body></html>'
    )


def _formatear_salida_errores(todos_los_errores, codigo):
    lineas_codigo = codigo.splitlines() if codigo else []
    partes = [
        '<div style="color:#569cd6;font-weight:700;margin-bottom:12px;">'
        'Análisis completado con errores:</div>'
    ]

    for msg, es_adv in todos_los_errores:
        ln_m      = _RE_LINEA.search(msg)
        ln_int    = int(ln_m.group(1)) if ln_m else 0
        msg_clean = _limpiar_msg(msg)
        tipo_err  = _tipo_error(msg, es_adv)
        label     = _label_salida(tipo_err, es_adv)

        if es_adv:
            borde_col = tipo_col = '#fbbf24'; msg_col = '#fef3c7'
        elif tipo_err == 'E4 · Global':
            borde_col = tipo_col = '#60a5fa'; msg_col = '#bfdbfe'
        else:
            borde_col = tipo_col = '#ff5f57'; msg_col = '#ffb3b3'

        bloque = (
            f'<div style="margin:0 0 14px 0;border-left:2px solid {borde_col};padding-left:12px;">'
        )

        if ln_int > 0:
            bloque += (
                f'<div style="color:#666666;margin-bottom:3px;white-space:pre;">'
                f'  Archivo &quot;compilador&quot;, línea {ln_int}</div>'
            )

        if ln_int > 0 and 1 <= ln_int <= len(lineas_codigo):
            linea_txt = lineas_codigo[ln_int - 1]
            col_m_s   = _RE_COL.search(msg)
            col_int_s = int(col_m_s.group(1)) if col_m_s else 0
            if col_int_s > 0:
                caret_off = 4 + col_int_s - 1
            else:
                col_inf_s = _col_identificador(msg_clean, linea_txt)
                caret_off = 4 + col_inf_s - 1 if col_inf_s > 0 else 4 + len(linea_txt.rstrip())
            caret_str = ' ' * caret_off + '^'
            bloque += (
                f'<div style="color:#c9d1d9;margin:1px 0;white-space:pre;">'
                f'    {_html_escape(linea_txt)}</div>'
                f'<div style="color:{tipo_col};margin:0 0 5px 0;white-space:pre;">'
                f'{_html_escape(caret_str)}</div>'
            )

        bloque += (
            f'<div style="margin-top:1px;">'
            f'<span style="color:{tipo_col};font-weight:700;">{label}:</span>'
            f' <span style="color:{msg_col};">{_html_escape(msg_clean)}</span>'
            f'</div>'
            f'</div>'
        )
        partes.append(bloque)

    return (
        '<html><body style="margin:0;padding:10px 14px;background:#0d0d0d;">'
        '<div style="font-family:Consolas,\'Courier New\',monospace;font-size:13px;line-height:1.65;">'
        + ''.join(partes)
        + '</div></body></html>'
    )


def _aplicar_titlebar(hwnd):
    try:
        import ctypes
        color_fondo = 0x00111111
        dwmapi = ctypes.windll.dwmapi
        dwmapi.DwmSetWindowAttribute(
            hwnd, 35, ctypes.byref(ctypes.c_int(color_fondo)), ctypes.sizeof(ctypes.c_int))
        color_texto = 0x000BE5F5
        dwmapi.DwmSetWindowAttribute(
            hwnd, 36, ctypes.byref(ctypes.c_int(color_texto)), ctypes.sizeof(ctypes.c_int))
    except Exception:
        pass


class VentanaPrincipal(QMainWindow):

    def __init__(self):
        super().__init__()
        self.setWindowTitle('Proyecto Compilador Python')
        self.setMinimumSize(1200, 750)
        self.resize(1440, 860)
        self.setStyleSheet(QSS)
        self._build()
        self._shortcut_analizar = QShortcut(QKeySequence("Ctrl+S"), self)
        self._shortcut_analizar.activated.connect(self._analizar)

        self._sc_zoom_in  = QShortcut(QKeySequence("Ctrl+="), self)
        self._sc_zoom_in.activated.connect(self._zoom_salida_in)
        self._sc_zoom_in2 = QShortcut(QKeySequence("Ctrl++"), self)
        self._sc_zoom_in2.activated.connect(self._zoom_salida_in)
        self._sc_zoom_out = QShortcut(QKeySequence("Ctrl+-"), self)
        self._sc_zoom_out.activated.connect(self._zoom_salida_out)
        self.statusBar().showMessage('Listo  —  escribe código Python y pulsa Analizar')
        QTimer.singleShot(100, self._colorear_titlebar)

    def _colorear_titlebar(self):
        _aplicar_titlebar(int(self.winId()))

    def _build(self):
        fondo = PanelFondoCompleto()
        self.setCentralWidget(fondo)

        root = QVBoxLayout(fondo)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(8)
        root.addWidget(self._barra_superior())

        self._vsp = QSplitter(Qt.Vertical)
        self._vsp.setHandleWidth(8)
        self._vsp.setStyleSheet(
            'QSplitter { background: transparent; }'
            'QSplitter::handle { background: transparent; }'
        )
        self._vsp.addWidget(self._splitter_principal())
        self._vsp.addWidget(self._panel_salida())
        self._vsp.setSizes([860, 0])
        self._vsp.setCollapsible(0, False)
        self._vsp.setCollapsible(1, True)
        root.addWidget(self._vsp)

        self._debounce = QTimer(self)
        self._debounce.setSingleShot(True)
        self._debounce.setInterval(_DEBOUNCE_MS)
        self._debounce.timeout.connect(self._analizar)

        self._token_debounce = QTimer(self)
        self._token_debounce.setSingleShot(True)
        self._token_debounce.setInterval(450)
        self._token_debounce.timeout.connect(self._upd_token_count)

    def _barra_superior(self):
        bar = MacCard()
        bar.setFixedHeight(60)
        bl = QHBoxLayout(bar)
        bl.setContentsMargins(18, 0, 18, 0)
        bl.setSpacing(0)

        # Icono Python
        import os as _os
        _ico_path = _os.path.join(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))), 'assets', 'ico.ico')
        ico_lbl = QLabel()
        ico_lbl.setStyleSheet('background: transparent;')
        _px = QPixmap(_ico_path)
        if not _px.isNull():
            ico_lbl.setPixmap(_px.scaled(32, 32, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        else:
            ico_lbl.setText('🐍')
            ico_lbl.setStyleSheet(f'font-size: 22px; background: transparent;')
        bl.addWidget(ico_lbl)
        bl.addSpacing(14)

        sep0 = QWidget(); sep0.setFixedSize(1, 30)
        sep0.setStyleSheet(f'background: {BORDE};')
        bl.addWidget(sep0)
        bl.addSpacing(16)

        info_blk = QWidget()
        info_blk.setStyleSheet('background: transparent;')
        info_l = QVBoxLayout(info_blk)
        info_l.setContentsMargins(0, 8, 0, 8)
        info_l.setSpacing(1)
        for nombre in INTEGRANTES:
            lbl = QLabel(nombre)
            lbl.setStyleSheet(
                f'color: {TEXTO2}; font-size: 10px; font-weight: 600;'
                f'font-family: {FONT_UI}; background: transparent;'
            )
            info_l.addWidget(lbl)
        bl.addWidget(info_blk)
        bl.addSpacing(18)

        sep1 = QWidget(); sep1.setFixedSize(1, 30)
        sep1.setStyleSheet(f'background: {BORDE};')
        bl.addWidget(sep1)
        bl.addSpacing(14)

        for txt, fn in [
            ('Abrir',    self._abrir),
            ('Limpiar',  self._limpiar),
            ('Guardar',  self._guardar_sesion),
            ('Sesiones', self._ver_sesiones),
        ]:
            b = self._mkbtn(txt, 'transparent', '#888888', fn)
            bl.addWidget(b)
            bl.addSpacing(2)

        bl.addSpacing(14)
        sep2 = QWidget(); sep2.setFixedSize(1, 30)
        sep2.setStyleSheet(f'background: {BORDE};')
        bl.addWidget(sep2)
        bl.addStretch()

        self.btn = self._mkbtn('▶  ANALIZAR', ACENTO, '#111111', self._analizar, 136)
        bl.addWidget(self.btn)
        return bar

    def _mkbtn(self, txt, bg, fg, fn, w=None):
        b = QPushButton(txt)
        b.setCursor(Qt.PointingHandCursor)
        b.setFixedHeight(32)
        if w: b.setFixedWidth(w)
        is_accent = bg == ACENTO
        if is_accent:
            b.setStyleSheet(
                f'QPushButton{{background:{ACENTO};color:#111111;font-weight:700;font-size:12px;'
                f'font-family:{FONT_UI};border:none;padding:0 18px;border-radius:7px;letter-spacing:0.2px;}}'
                f'QPushButton:hover{{background:{ACENTO2};}}'
                f'QPushButton:disabled{{background:#3a2e00;color:#666600;}}'
            )
        else:
            b.setStyleSheet(
                f'QPushButton{{background:transparent;color:{fg};font-weight:500;font-size:12px;'
                f'font-family:{FONT_UI};border:1px solid {BORDE};padding:0 14px;border-radius:7px;}}'
                f'QPushButton:hover{{background:rgba(255,255,255,0.05);color:{ACENTO};border-color:rgba(245,158,11,0.3);}}'
                f'QPushButton:disabled{{color:#444444;}}'
            )
        b.clicked.connect(fn)
        return b

    def _splitter_principal(self):
        sp = QSplitter(Qt.Horizontal)
        sp.setHandleWidth(8)
        sp.setStyleSheet(
            'QSplitter { background: transparent; }'
            'QSplitter::handle { background: transparent; }'
        )

        izq = MacCard()
        il  = QVBoxLayout(izq)
        il.setContentsMargins(0, 0, 0, 0)
        il.setSpacing(0)

        hdr = QWidget()
        hdr.setFixedHeight(36)
        hdr.setStyleSheet(
            'background: rgba(255,255,255,0.03);'
            'border-bottom: 1px solid rgba(255,255,255,0.07);'
        )
        hdr_l = QHBoxLayout(hdr)
        hdr_l.setContentsMargins(14, 0, 12, 0)
        hdr_l.setSpacing(6)

        lbl_ed = QLabel('editor.py')
        lbl_ed.setStyleSheet(
            f'color: #555555; font-size: 11px; font-family: {FONT_MONO};'
            f'font-weight: 400; background: transparent;'
        )
        hdr_l.addWidget(lbl_ed)
        hdr_l.addStretch()

        self.lbl_zoom_editor = QLabel('14px')
        self.lbl_zoom_editor.setStyleSheet(
            f'color: #909090; font-size: 12px; font-family: {FONT_MONO};'
            f'background: transparent; border: none; padding: 0 4px;'
        )
        hdr_l.addWidget(self.lbl_zoom_editor)

        sep_hdr = QWidget(); sep_hdr.setFixedSize(1, 16)
        sep_hdr.setStyleSheet(f'background: {BORDE};')
        hdr_l.addWidget(sep_hdr)

        self.lbl_cursor_pos = QLabel('Ln 1  Col 1')
        self.lbl_cursor_pos.setStyleSheet(
            f'color: #909090; font-size: 12px; font-family: {FONT_MONO};'
            f'background: transparent; border: none; padding: 0 4px;'
        )
        hdr_l.addWidget(self.lbl_cursor_pos)

        lbl_py = QLabel('Python')
        lbl_py.setStyleSheet(
            f'color: #909090; font-size: 12px; font-family: {FONT_UI};'
            f'background: transparent; border: none; padding: 0 4px;'
        )
        hdr_l.addWidget(lbl_py)
        il.addWidget(hdr)

        self.editor = EditorCodigo()
        self.editor.blockCountChanged.connect(lambda _: self._upd_zoom_label())
        self.editor.zoom_cambiado.connect(self._upd_zoom_label)
        self.editor.document().modificationChanged.connect(lambda _: self._upd_zoom_label())
        self.editor.document().modificationChanged.connect(self._upd_titulo)
        self.editor.textChanged.connect(self._reiniciar_debounce)
        self.editor.textChanged.connect(self._reiniciar_token_debounce)
        self.editor.blockCountChanged.connect(self._upd_lineas_footer)
        self.editor.cursor_movido.connect(self._upd_cursor_label)
        il.addWidget(self.editor)

        # Footer de estado en tiempo real
        ftr = QWidget()
        ftr.setFixedHeight(28)
        ftr.setStyleSheet(
            'background: rgba(255,255,255,0.02);'
            'border-top: 1px solid rgba(255,255,255,0.06);'
        )
        ftr_l = QHBoxLayout(ftr)
        ftr_l.setContentsMargins(14, 0, 14, 0)
        ftr_l.setSpacing(0)

        _lbl_s = f'color: #909090; font-size: 12px; font-family: {FONT_MONO}; background: transparent;'

        self._lbl_footer_lineas = QLabel('1 Línea')
        self._lbl_footer_lineas.setStyleSheet(_lbl_s)
        ftr_l.addWidget(self._lbl_footer_lineas)

        ftr_l.addWidget(self._sep_footer())

        self._lbl_footer_tokens = QLabel('—')
        self._lbl_footer_tokens.setStyleSheet(_lbl_s)
        ftr_l.addWidget(self._lbl_footer_tokens)

        ftr_l.addWidget(self._sep_footer())

        self._lbl_footer_estado = QLabel('Sin errores')
        self._lbl_footer_estado.setStyleSheet(
            f'color: #22c55e; font-size: 12px; font-family: {FONT_MONO}; background: transparent;')
        ftr_l.addWidget(self._lbl_footer_estado)

        ftr_l.addStretch()

        self._lbl_footer_col = QLabel('Col 1')
        self._lbl_footer_col.setStyleSheet(_lbl_s)
        ftr_l.addWidget(self._lbl_footer_col)

        ftr_l.addWidget(self._sep_footer())

        lbl_lang = QLabel('Python')
        lbl_lang.setStyleSheet(_lbl_s)
        ftr_l.addWidget(lbl_lang)

        il.addWidget(ftr)

        der = MacCard()
        dl  = QVBoxLayout(der)
        dl.setContentsMargins(0, 0, 0, 0)
        dl.setSpacing(0)

        self.tabs = PillTabWidget()

        self.tlex  = TablaLexica()
        self.tarb  = PanelArbol()
        self.tsem  = PanelSemantico()
        self.tgen  = PanelGeneracion()
        self.topt  = PanelOptimizacion()
        self.tobj  = PanelObjeto()
        self.tinfo = PanelInfo()

        self.tarb.vista.editor_ref = self.editor

        self.tabs.addTab(self.tlex,  'LÉXICO')
        self.tabs.addTab(self.tarb,  'SINTÁCTICO')
        self.tabs.addTab(self.tsem,  'SEMÁNTICO')
        self.tabs.addTab(self.tgen,  'GENERACIÓN')
        self.tabs.addTab(self.topt,  'OPTIMIZACIÓN')
        self.tabs.addTab(self.tobj,  'CÓDIGO OBJETO')
        self.tabs.addTab(self.tinfo, 'REF')

        self.tabs.currentChanged.connect(
            lambda i: QTimer.singleShot(50, self.tarb._posicionar_minimapa) if i == 1 else None)
        self._tab_nombres = [
            'LÉXICO', 'SINTÁCTICO', 'SEMÁNTICO',
            'GENERACIÓN', 'OPTIMIZACIÓN', 'CÓDIGO OBJETO', 'REF'
        ]
        dl.addWidget(self.tabs)

        sp.addWidget(izq)
        sp.addWidget(der)
        sp.setSizes([480, 720])
        return sp

    def _panel_salida(self):
        card = MacCard()
        layout = QVBoxLayout(card)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        hdr = QWidget()
        hdr.setFixedHeight(36)
        hdr.setStyleSheet(
            'background: rgba(255,255,255,0.03);'
            'border-bottom: 1px solid rgba(255,255,255,0.07);'
        )
        hdr_l = QHBoxLayout(hdr)
        hdr_l.setContentsMargins(16, 0, 10, 0)
        hdr_l.setSpacing(0)

        self._tab_salida_lbl  = self._tab_pill('SALIDA',    activo=True)
        self._tab_errores_lbl = self._tab_pill('PROBLEMAS', activo=False)
        self._modo_panel = 'salida'

        self._tab_salida_lbl.mousePressEvent  = lambda e: self._cambiar_modo_panel('salida')
        self._tab_errores_lbl.mousePressEvent = lambda e: self._cambiar_modo_panel('errores')

        hdr_l.addWidget(self._tab_salida_lbl)
        hdr_l.addSpacing(4)
        hdr_l.addWidget(self._tab_errores_lbl)
        hdr_l.addStretch()

        self._lbl_badge_err = QLabel('')
        self._lbl_badge_err.setStyleSheet(
            f'color:#ff5f57;font-size:10px;font-weight:700;font-family:{FONT_MONO};'
            f'background:#2a0000;border:1px solid #ff5f57;border-radius:3px;padding:0 6px;'
        )
        self._lbl_badge_err.setVisible(False)
        hdr_l.addWidget(self._lbl_badge_err)
        hdr_l.addSpacing(8)

        _zoom_btn_style = (
            f'QPushButton{{background:transparent;color:{TEXTO2};font-size:15px;font-weight:700;'
            f'border:1px solid {BORDE};border-radius:4px;padding:0 6px;}}'
            f'QPushButton:hover{{color:{ACENTO};border-color:rgba(245,158,11,0.4);}}'
        )
        btn_zoom_in = QPushButton('+')
        btn_zoom_in.setFixedSize(26, 26)
        btn_zoom_in.setCursor(Qt.PointingHandCursor)
        btn_zoom_in.setStyleSheet(_zoom_btn_style)
        btn_zoom_in.setToolTip('Ampliar salida  (Ctrl + Rueda)')
        btn_zoom_in.clicked.connect(lambda: self.tout.zoomIn(1) or self.perr.zoomIn(1))
        hdr_l.addWidget(btn_zoom_in)
        hdr_l.addSpacing(3)

        btn_zoom_out = QPushButton('−')
        btn_zoom_out.setFixedSize(26, 26)
        btn_zoom_out.setCursor(Qt.PointingHandCursor)
        btn_zoom_out.setStyleSheet(_zoom_btn_style)
        btn_zoom_out.setToolTip('Reducir salida  (Ctrl + Rueda)')
        btn_zoom_out.clicked.connect(lambda: self.tout.zoomOut(1) or self.perr.zoomOut(1))
        hdr_l.addWidget(btn_zoom_out)
        hdr_l.addSpacing(6)

        btn_cerrar = QPushButton('✕')
        btn_cerrar.setFixedSize(26, 26)
        btn_cerrar.setCursor(Qt.PointingHandCursor)
        btn_cerrar.setStyleSheet(
            f'QPushButton{{background:transparent;color:{TEXTO2};font-size:13px;border:none;font-weight:700;}}'
            f'QPushButton:hover{{color:#ff5f57;}}'
        )
        btn_cerrar.clicked.connect(self._cerrar_panel_salida)
        hdr_l.addWidget(btn_cerrar)
        layout.addWidget(hdr)

        self.tout = ZoomableTextEdit()
        self.tout.setReadOnly(True)
        self.tout.setStyleSheet(OUTPUT_QSS)

        self.perr = ZoomableTextEdit()
        self.perr.setReadOnly(True)
        self.perr.setStyleSheet(
            'QTextEdit {'
            'background:#111111;border:none;'
            f'font-family:{FONT_MONO};font-size:13px;padding:0;}}'
        )
        self.perr.setVisible(False)

        layout.addWidget(self.tout)
        layout.addWidget(self.perr)
        self._contenedor_panel = card
        return card

    def _tab_pill(self, texto, activo=False):
        lbl = QLabel(texto)
        lbl.setCursor(Qt.PointingHandCursor)
        lbl.setContentsMargins(14, 0, 14, 0)
        lbl.setFixedHeight(36)
        self._estilo_pill(lbl, activo)
        return lbl

    def _estilo_pill(self, lbl, activo):
        if activo:
            lbl.setStyleSheet(
                f'color:{ACENTO};font-size:11px;font-weight:600;letter-spacing:0.3px;'
                f'font-family:{FONT_UI};border-bottom:2px solid {ACENTO};'
                f'padding-bottom:1px;background:transparent;'
            )
        else:
            lbl.setStyleSheet(
                f'color:#444444;font-size:11px;font-weight:500;letter-spacing:0.3px;'
                f'font-family:{FONT_UI};border-bottom:2px solid transparent;'
                f'padding-bottom:1px;background:transparent;'
            )

    def _cambiar_modo_panel(self, modo):
        self._modo_panel = modo
        self._estilo_pill(self._tab_salida_lbl,  modo == 'salida')
        self._estilo_pill(self._tab_errores_lbl, modo == 'errores')
        self.tout.setVisible(modo == 'salida')
        self.perr.setVisible(modo == 'errores')

    def _mostrar_panel_salida(self, altura=220):
        sizes = self._vsp.sizes()
        total = sizes[0] + sizes[1]
        if sizes[1] < 80:
            self._vsp.setSizes([total - altura, altura])

    def _cerrar_panel_salida(self):
        sizes = self._vsp.sizes()
        self._vsp.setSizes([sizes[0] + sizes[1], 0])

    def _zoom_salida_in(self):
        if hasattr(self, 'tout'):
            self.tout.zoomIn(1)
        if hasattr(self, 'perr'):
            self.perr.zoomIn(1)

    def _zoom_salida_out(self):
        if hasattr(self, 'tout'):
            self.tout.zoomOut(1)
        if hasattr(self, 'perr'):
            self.perr.zoomOut(1)

    def _upd_zoom_label(self, _=None):
        if hasattr(self, 'lbl_zoom_editor') and hasattr(self, 'editor'):
            self.lbl_zoom_editor.setText(f'{self.editor._font_size}px')

    def _upd_cursor_label(self, linea, col):
        if hasattr(self, 'lbl_cursor_pos'):
            self.lbl_cursor_pos.setText(f'Ln {linea}  Col {col}')
        if hasattr(self, '_lbl_footer_col'):
            self._lbl_footer_col.setText(f'Col {col}')

    def _upd_titulo(self, modificado=None):
        base = 'Proyecto Compilador Python'
        if modificado is None:
            modificado = self.editor.document().isModified() if hasattr(self, 'editor') else False
        marca = ' ●' if modificado else ''
        self.setWindowTitle(f'{base}{marca}')

    def _upd_tab_indicadores(self, lex_ok=False, arb_ok=False, sem_ok=False,
                              sem_err=False, gen_ok=False, opt_ok=False, obj_ok=False):
        estados = [
            ('LÉXICO',        lex_ok, False),
            ('SINTÁCTICO',    arb_ok, False),
            ('SEMÁNTICO',     sem_ok, sem_err),
            ('GENERACIÓN',    gen_ok, False),
            ('OPTIMIZACIÓN',  opt_ok, False),
            ('CÓDIGO OBJETO', obj_ok, False),
            ('REF',           False,  False),
        ]
        for i, (nombre, tiene_datos, tiene_error) in enumerate(estados):
            if tiene_error:
                self.tabs.setTabText(i, nombre + ' ●')
                self.tabs.tabBar().setTabTextColor(i, QColor('#ef4444'))
            elif tiene_datos:
                self.tabs.setTabText(i, nombre + ' ●')
                self.tabs.tabBar().setTabTextColor(i, QColor(ACENTO))
            else:
                self.tabs.setTabText(i, nombre)
                self.tabs.tabBar().setTabTextColor(i, QColor('#606060'))

    def _sep_footer(self):
        sep = QLabel('  ·  ')
        sep.setStyleSheet(
            f'color: #333333; font-size: 10px; font-family: {FONT_MONO}; background: transparent;')
        return sep

    def _upd_lineas_footer(self, n=None):
        if not hasattr(self, '_lbl_footer_lineas'):
            return
        cnt = self.editor.document().blockCount() if hasattr(self, 'editor') else 1
        self._lbl_footer_lineas.setText(f'{cnt} {"Línea" if cnt == 1 else "Líneas"}')

    def _reiniciar_token_debounce(self):
        if hasattr(self, '_token_debounce'):
            self._token_debounce.start()

    def _upd_token_count(self):
        if not hasattr(self, 'editor') or not hasattr(self, '_lbl_footer_tokens'):
            return
        codigo = self.editor.toPlainText()
        if not codigo.strip():
            self._lbl_footer_tokens.setText('—')
            return
        try:
            tokens = tokenizar(codigo)
            n = sum(1 for t in tokens if t[0] not in ('INDENT', 'DEDENT', 'NUEVA_LINEA'))
            self._lbl_footer_tokens.setText(f'{n} tokens')
        except Exception:
            self._lbl_footer_tokens.setText('—')

    def _upd_footer_estado(self, n_err=0, n_adv=0, analizando=False):
        if not hasattr(self, '_lbl_footer_estado'):
            return
        _s_base = f'font-size: 10px; font-family: {FONT_MONO}; background: transparent;'
        if analizando:
            self._lbl_footer_estado.setText('Analizando…')
            self._lbl_footer_estado.setStyleSheet(_s_base + 'color: #888888;')
        elif n_err > 0:
            self._lbl_footer_estado.setText(
                f'{n_err} error{"es" if n_err > 1 else ""}' +
                (f'  {n_adv} adv.' if n_adv else ''))
            self._lbl_footer_estado.setStyleSheet(_s_base + 'color: #ef4444;')
        elif n_adv > 0:
            self._lbl_footer_estado.setText(f'{n_adv} advertencia{"s" if n_adv > 1 else ""}')
            self._lbl_footer_estado.setStyleSheet(_s_base + 'color: #fbbf24;')
        else:
            self._lbl_footer_estado.setText('Sin errores')
            self._lbl_footer_estado.setStyleSheet(_s_base + 'color: #22c55e;')

    def _reiniciar_debounce(self):
        if hasattr(self, '_debounce'):
            self._debounce.start()

    def _analizar(self):
        codigo = self.editor.toPlainText()
        if not codigo.strip():
            self.statusBar().showMessage('Sin código.')
            return

        if codigo == getattr(self, '_ultimo_codigo', None):
            return
        self._ultimo_codigo = codigo

        self.btn.setEnabled(False)
        self.btn.setText('Analizando...')
        self._upd_footer_estado(analizando=True)

        self.tlex.limpiar()
        self.tarb.limpiar()
        self.tsem.limpiar()
        self.tgen.limpiar()
        self.topt.limpiar()
        self.tobj.limpiar()
        self.tout.setPlainText('')
        self.perr.setPlainText('')
        self._lbl_badge_err.setVisible(False)
        self._upd_tab_indicadores()
        self.editor.limpiar_resaltado()

        todos_los_errores = []
        arbol             = None
        errores_sem       = []

        try:
            tokens = tokenizar(codigo)
            self.tlex.actualizar(tokens, codigo)
            for tipo, val, lin in tokens:
                if tipo == 'ERROR':
                    msg = f"Línea {lin}: carácter no reconocido '{val}'"
                    todos_los_errores.append((msg, False))
                    self.editor.resaltar_error(lin)
        except Exception as e:
            self._mostrar_error_critico(f'Error léxico interno: {e}', 1)
            return

        try:
            parser = AnalizadorSintactico(tokens)
            arbol  = parser.analizar()
            self.tarb.actualizar(arbol)
            for msg in parser.errores:
                todos_los_errores.append((msg, False))
                lin = _extraer_linea(msg)
                if lin > 0:
                    self.editor.resaltar_error(lin)
        except Exception as e:
            self._mostrar_error_critico(f'Error sintáctico interno: {e}', 1)
            return

        gen_ok = False
        opt_ok = False
        obj_ok = False
        pila   = []
        opt    = []
        if arbol:
            try:
                semantico   = AnalizadorSemantico(arbol)
                errores_sem = semantico.analizar()
                errores_formateados = []
                for err in errores_sem:
                    if isinstance(err, tuple):
                        msg, lin = err
                        texto_fmt = f'Línea {lin}: {msg}'
                    else:
                        msg       = str(err)
                        texto_fmt = msg
                        lin       = _extraer_linea(msg)
                    es_adv = _es_advertencia(msg)
                    errores_formateados.append(texto_fmt)
                    todos_los_errores.append((texto_fmt, es_adv))
                    if lin > 0:
                        if es_adv: self.editor.resaltar_advertencia(lin)
                        else:      self.editor.resaltar_error(lin)
                self.tsem.actualizar(errores_formateados, semantico.tabla.ambitos)
            except Exception as e:
                todos_los_errores.append((f'Falla interna semántica: {e}', False))

            try:
                tac  = GeneradorTresDirecciones().generar(arbol)
                pila = GeneradorPila().generar(arbol)
                maq  = GeneradorCodigoMaquina().generar(arbol)
                self.tgen.actualizar(tac, pila, maq)
                gen_ok = bool(tac or pila or maq)
            except Exception:
                self.tgen.limpiar()

            try:
                if pila:
                    _orig, opt, cambios = optimizar(pila)
                    self.topt.actualizar(_orig, opt, cambios)
                    opt_ok = True
                else:
                    self.topt.limpiar()
            except Exception:
                self.topt.limpiar()

            try:
                pila_para_obj = opt if opt_ok else pila
                if pila_para_obj:
                    asm = GeneradorObjeto().generar(pila_para_obj)
                    self.tobj.actualizar(asm)
                    obj_ok = True
                else:
                    self.tobj.limpiar()
            except Exception:
                self.tobj.limpiar()

        hay_errores_reales = any(not es_adv for _, es_adv in todos_los_errores)

        if not hay_errores_reales:
            salida = io.StringIO()
            try:
                with contextlib.redirect_stdout(salida):
                    exec(codigo, {})
                resultado = salida.getvalue()
                self.tout.setPlainText(
                    resultado if resultado.strip() else '(el programa no generó salida)')
            except Exception as e:
                self.tout.setPlainText(f'Error de ejecución:\n{e}')
        else:
            self.tout.setHtml(_formatear_salida_errores(todos_los_errores, codigo))

        self._upd_tab_indicadores(
            lex_ok=bool(tokens),
            arb_ok=arbol is not None,
            sem_ok=True,
            sem_err=bool(errores_sem),
            gen_ok=gen_ok,
            opt_ok=opt_ok,
            obj_ok=obj_ok,
        )

        if todos_los_errores:
            self.perr.setHtml(_construir_html_errores(todos_los_errores, codigo))
            n_err  = sum(1 for _, es_adv in todos_los_errores if not es_adv)
            n_adv  = sum(1 for _, es_adv in todos_los_errores if es_adv)
            partes = []
            if n_err: partes.append(f'{n_err} error{"es" if n_err > 1 else ""}')
            if n_adv: partes.append(f'{n_adv} advertencia{"s" if n_adv > 1 else ""}')
            self._lbl_badge_err.setText(f'  {" · ".join(partes)}  ')
            self._lbl_badge_err.setVisible(True)
            if self._modo_panel != 'errores':
                self._cambiar_modo_panel('salida')
        else:
            self._cambiar_modo_panel('salida')

        self._mostrar_panel_salida()

        self.btn.setEnabled(True)
        self.btn.setText('▶  ANALIZAR')
        n  = sum(1 for t in tokens if t[0] not in ('INDENT', 'DEDENT', 'NUEVA_LINEA'))
        nd = self.tarb._cnt(arbol) if hasattr(self.tarb, '_cnt') and arbol else 0
        ne = sum(1 for _, es_adv in todos_los_errores if not es_adv)
        na = sum(1 for _, es_adv in todos_los_errores if es_adv)
        # Actualizar footer con resultados reales
        if hasattr(self, '_lbl_footer_tokens'):
            self._lbl_footer_tokens.setText(f'{n} tokens')
        self._upd_footer_estado(n_err=ne, n_adv=na)
        resumen = f'{n} tokens  ·  {nd} nodos AST'
        if ne or na:
            partes = []
            if ne: partes.append(f'{ne} error(es)')
            if na: partes.append(f'{na} advertencia(s)')
            resumen += '  ·  ' + '  ·  '.join(partes)
        else:
            resumen += '  ·  Sin errores'
        sb = self.statusBar()
        sb.showMessage(resumen)
        sb.setStyleSheet(
            f'QStatusBar {{ color: #b0b0b0; font-size: 13px; font-family: {FONT_MONO};'
            f'background: rgba(0,0,0,0.55); border-top: 1px solid rgba(255,255,255,0.07); }}'
        )

    def _mostrar_error_critico(self, mensaje, linea, columna=1):
        try:
            lineas_texto = self.editor.toPlainText().splitlines()
            linea_txt    = lineas_texto[linea - 1] if 1 <= linea <= len(lineas_texto) else ''
            prefix       = ' ' * 19
            caret_str    = prefix + ' ' * max(0, columna - 1) + '^'

            ctx_html = ''
            if linea_txt:
                ctx_html = (
                    f'<div style="margin:0;padding:0;white-space:pre;">'
                    f'<span style="color:#5a5a6e;">{prefix}{_html_escape(linea_txt)}</span>'
                    f'</div>'
                    f'<div style="margin:0 0 8px 0;padding:0;white-space:pre;">'
                    f'<span style="color:#ff6b6b;font-weight:700;">{_html_escape(caret_str)}</span>'
                    f'</div>'
                )

            msg_linea = f'Línea {linea}: {_html_escape(str(mensaje))}'
            html = (
                '<html><body style="margin:0;padding:12px 16px;background:#111111;">'
                '<div style="font-family:Consolas,\'Courier New\',monospace;'
                'font-size:13px;line-height:1.65;">'
                '<div style="margin:0;padding:1px 0;white-space:pre;">'
                '<span style="color:#ff6b6b;font-weight:700;">[ERROR SINTÁCTICO]</span>'
                f' <span style="color:#ffcccc;">{msg_linea}</span>'
                '</div>'
                f'{ctx_html}'
                '<div style="margin-top:10px;padding-top:8px;border-top:1px solid #2a2a2a;'
                'color:#ff6b6b;font-weight:700;white-space:pre;">'
                'Total: 1 error(es). Compilación fallida.'
                '</div>'
                '</div></body></html>'
            )
            self.perr.setHtml(html)
        except Exception:
            self.perr.setHtml(
                f'<html><body style="margin:0;padding:12px 16px;background:#111111;">'
                f'<span style="color:#ff6b6b;font-family:Consolas;font-size:13px;">'
                f'[ERROR SINTÁCTICO] Línea {linea}: {_html_escape(str(mensaje))}</span>'
                f'</body></html>'
            )

        self._lbl_badge_err.setText(' 1 error ')
        self._lbl_badge_err.setVisible(True)
        self._cambiar_modo_panel('errores')
        self._mostrar_panel_salida()
        self.btn.setEnabled(True)
        self.btn.setText('▶ ANALIZAR')

    def _abrir(self):
        ruta, _ = QFileDialog.getOpenFileName(
            self, 'Abrir archivo Python', '', 'Python (*.py);;Todos (*)')
        if ruta:
            with open(ruta, 'r', encoding='utf-8', errors='replace') as f:
                self.editor.setPlainText(f.read())

    def _limpiar(self):
        self.editor.setPlainText('')
        self._ultimo_codigo = None
        self.tlex.limpiar()
        self.tarb.limpiar()
        self.tsem.limpiar()
        self.tgen.limpiar()
        self.tout.setPlainText('')
        self.perr.setPlainText('')
        self._lbl_badge_err.setVisible(False)
        self._upd_tab_indicadores()
        # Resetear footer
        if hasattr(self, '_lbl_footer_lineas'):
            self._lbl_footer_lineas.setText('1 Línea')
        if hasattr(self, '_lbl_footer_tokens'):
            self._lbl_footer_tokens.setText('—')
        self._upd_footer_estado()
        self.statusBar().showMessage('Editor limpiado.')

    def _guardar_sesion(self):
        codigo = self.editor.toPlainText()
        if not codigo.strip():
            return
        nombre, ok = QInputDialog.getText(self, 'Guardar sesión', 'Nombre de la sesión:')
        if ok and nombre.strip():
            sesiones = cargar_sesiones()
            sesiones.append({
                'nombre': nombre.strip(),
                'codigo': codigo,
                'fecha':  datetime.datetime.now().strftime('%Y-%m-%d %H:%M'),
            })
            guardar_sesiones(sesiones)
            self.statusBar().showMessage(f'Sesión "{nombre}" guardada.')

    def _ver_sesiones(self):
        sesiones = cargar_sesiones()
        if not sesiones:
            self.statusBar().showMessage('No hay sesiones guardadas.')
            return
        dlg = DialogoSesiones(sesiones, self)
        if dlg.exec_() and dlg.seleccion is not None:
            self.editor.setPlainText(dlg.seleccion)
