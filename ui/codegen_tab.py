# ui/codegen_tab.py
"""
Pestaña de Generación de Código Intermedio.

Sub-pestañas: PILA (sidebar de leyenda + código coloreado), TAC, MÁQUINA.
Cada instrucción de pila tiene su propio color, idéntico en sidebar y en el código.
"""

import re as _re

from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QTextEdit, QScrollArea, QFrame, QSizePolicy,
)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont, QColor, QTextCharFormat, QSyntaxHighlighter

from ui.theme import ACENTO, BORDE, PANEL, PANEL2, TEXTO, FONT_MONO, FONT_UI

# ── Paleta por instrucción (sidebar ↔ código — mismos colores) ─────────────────
_C1  = '#7a9bbf'  # azul acero      — PUSH
_C2  = '#4e7fa0'  # azul marino     — POP
_C3  = '#4e93a8'  # azul agua       — LOAD / LOAD_PARAM
_C4  = '#3d7e8a'  # teal oscuro     — STORE
_C5  = '#b89a52'  # dorado          — aritmética (ADD, SUB, MUL, DIV…)
_C6  = '#c07a50'  # naranja suave   — unarias (NEG, NOT)
_C7  = '#8a9e50'  # oliva           — lógica / bits (AND, OR, IN…)
_C8  = '#6e9e82'  # verde salvia    — comparación (CMP_*)
_C9  = '#8878a8'  # lavanda         — flujo (IF_FALSE, GOTO, LABEL)
_C10 = '#9e6e8a'  # malva           — funciones / iteración / excepciones

_KW_COLOR_MAP = {
    # Pila
    'PUSH':          _C1,
    'POP':           _C2,
    # Memoria
    'LOAD':          _C3,
    'LOAD_PARAM':    _C3,
    'STORE':         _C4,
    # Aritmética
    'ADD':           _C5,
    'SUB':           _C5,
    'MUL':           _C5,
    'DIV':           _C5,
    'IDIV':          _C5,
    'MOD':           _C5,
    'POW':           _C5,
    # Unarias
    'NEG':           _C6,
    'NOT':           _C6,
    # Lógica / Bits
    'AND':           _C7,
    'OR':            _C7,
    'IN':            _C7,
    'BAND':          _C7,
    'BOR':           _C7,
    'BXOR':          _C7,
    'SHL':           _C7,
    'SHR':           _C7,
    # Comparación
    'CMP_EQ':        _C8,
    'CMP_NE':        _C8,
    'CMP_LT':        _C8,
    'CMP_GT':        _C8,
    'CMP_LE':        _C8,
    'CMP_GE':        _C8,
    # Flujo
    'IF_FALSE':      _C9,
    'GOTO':          _C9,
    'LABEL':         _C9,
    # Llamadas
    'CALL':          _C10,
    'RETURN':        _C10,
    # Funciones / Clases
    'MAKE_FUNC':     _C10,
    'END_FUNC':      _C10,
    'MAKE_CLASS':    _C10,
    'END_CLASS':     _C10,
    # Iteración
    'GET_ITER':      _C10,
    'FOR_ITER':      _C10,
    'BUILD_LIST':    _C10,
    # Excepciones
    'SETUP_EXCEPT':  _C10,
    'POP_EXCEPT':    _C10,
    'MATCH_EXCEPT':  _C10,
}

_KW_SET_PILA = set(_KW_COLOR_MAP.keys())

_COLOR_PILA = '#6e7a8a'
_COLOR_TAC  = '#00e5ff'
_COLOR_MAQ  = '#4ade80'

_C_LABEL   = '#f59e0b'
_C_NUMBER  = '#fb923c'
_C_STRING  = '#86efac'
_C_OP      = '#fbbf24'
_C_TEMP    = '#fb923c'
_C_REG     = '#a78bfa'
_C_COMMENT = '#374151'

_KW_TAC = {
    'begin_func','end_func','begin_class','end_class',
    'if_false','goto','call','param','return',
    'iter','next','has_next','try_begin','catch',
}
_KW_ASM = {
    'LOAD','LOAD_IMM','STORE','PUSH','POP',
    'ADD','SUB','MUL','DIV','IDIV','MOD','POW','NEG','NOT',
    'AND','OR','CMP_EQ','CMP_NE','CMP_LT','CMP_GT','CMP_LE','CMP_GE',
    'CMP','JMP','JNE','JEQ','JLT','JGT','JLE','JGE',
    'CALL','RET','GET_ITER','HAS_NEXT','NEXT','BUILD_LIST',
}

# ── Categorías de la sidebar (color desde _KW_COLOR_MAP) ─────────────────────
_CATEGORIAS = [
    ('PILA / MEMORIA', [
        ('PUSH v',     'PUSH',    'Apila el valor v en la cima de la pila'),
        ('POP',        'POP',     'Descarta el valor del tope de la pila'),
        ('LOAD x',     'LOAD',    'Carga la variable x y la apila'),
        ('STORE x',    'STORE',   'Desapila el tope y lo guarda en x'),
    ]),
    ('ARITMÉTICA', [
        ('ADD',        'ADD',     'Desapila dos valores, suma y apila'),
        ('SUB',        'SUB',     'Desapila dos valores, resta y apila'),
        ('MUL',        'MUL',     'Multiplica los dos topes'),
        ('DIV',        'DIV',     'Divide los dos topes'),
        ('MOD',        'MOD',     'Módulo (resto de la división)'),
        ('NEG',        'NEG',     'Niega el valor del tope'),
    ]),
    ('COMPARACIÓN', [
        ('CMP_EQ',     'CMP_EQ',  'Igualdad: apila 1 si tope_a == tope_b'),
        ('CMP_NE',     'CMP_NE',  'Desigualdad: apila 1 si tope_a != tope_b'),
        ('CMP_LT',     'CMP_LT',  'Menor que'),
        ('CMP_GT',     'CMP_GT',  'Mayor que'),
        ('CMP_LE',     'CMP_LE',  'Menor o igual'),
        ('CMP_GE',     'CMP_GE',  'Mayor o igual'),
    ]),
    ('FLUJO DE CONTROL', [
        ('IF_FALSE L', 'IF_FALSE','Si el tope es falso (0), salta a L'),
        ('GOTO L',     'GOTO',    'Salto incondicional a la etiqueta L'),
        ('LABEL L',    'LABEL',   'Define el destino de un salto'),
    ]),
    ('FUNCIONES', [
        ('CALL f n',   'CALL',    'Llama f pasando n argumentos de la pila'),
        ('RETURN',     'RETURN',  'Retorna el tope al llamador'),
        ('MAKE_FUNC f','MAKE_FUNC','Declara el inicio del bloque de función f'),
        ('END_FUNC',   'END_FUNC','Marca el fin del bloque de función'),
    ]),
    ('ITERACIÓN', [
        ('GET_ITER',   'GET_ITER', 'Convierte el tope en un iterador'),
        ('FOR_ITER L', 'FOR_ITER','Avanza el iterador o salta a L si agotó'),
        ('BUILD_LIST', 'BUILD_LIST','Construye una lista con los topes'),
    ]),
]


class _ResaltadorCodigo(QSyntaxHighlighter):
    """Resaltador con un color distinto por instrucción de pila."""

    def __init__(self, document, modo='tac'):
        super().__init__(document)
        self._modo = modo

    def _fmt(self, color, bold=False):
        f = QTextCharFormat()
        f.setForeground(QColor(color))
        if bold:
            f.setFontWeight(700)
        return f

    def highlightBlock(self, text):
        modo = self._modo
        # Comentarios
        m = _re.match(r'\s*[;#].*', text)
        if m:
            self.setFormat(m.start(), len(text) - m.start(), self._fmt(_C_COMMENT))
            return
        # Etiquetas nombre: (TAC/ASM)
        lbl_m = _re.match(r'^([A-Za-z_]\w*)\s*:', text)
        if lbl_m and modo in ('tac', 'asm'):
            self.setFormat(0, lbl_m.end(), self._fmt(_C_LABEL, True))

        if modo == 'stack':
            # Detectar keyword principal y colorear toda la línea con su color
            # Saltar prefijo numérico de numeración de línea (ej: "  1  MAKE_FUNC ...")
            stripped = _re.sub(r'^\s*\d+\s+', '', text)
            kw_color = None
            kw_m = _re.match(r'([A-Za-z_][A-Za-z0-9_]*)', stripped)
            if kw_m:
                kw = kw_m.group(1)
                if kw in _KW_COLOR_MAP:
                    kw_color = _KW_COLOR_MAP[kw]
            if kw_color:
                # Colorear toda la línea con el color del keyword
                self.setFormat(0, len(text), self._fmt(kw_color))
                # Keyword en negrita
                for m in _re.finditer(r'\b[A-Za-z_][A-Za-z0-9_]*\b', text):
                    if m.group() in _KW_COLOR_MAP:
                        self.setFormat(m.start(), m.end() - m.start(),
                                       self._fmt(kw_color, True))
                        break
            else:
                for m in _re.finditer(r'\b[A-Za-z_][A-Za-z0-9_]*\b', text):
                    word = m.group()
                    if _re.match(r'^L\d+$', word):
                        self.setFormat(m.start(), m.end() - m.start(), self._fmt(_C_LABEL))
            return
        else:
            kw_set = {'tac': _KW_TAC, 'asm': _KW_ASM}.get(modo, set())
            for m in _re.finditer(r'\b[A-Za-z_][A-Za-z0-9_]*\b', text):
                word = m.group()
                if word in kw_set:
                    self.setFormat(m.start(), m.end() - m.start(),
                                   self._fmt(_COLOR_TAC, True))
                elif _re.match(r'^t\d+$', word):
                    self.setFormat(m.start(), m.end() - m.start(), self._fmt(_C_TEMP))
                elif _re.match(r'^R\d+$', word):
                    self.setFormat(m.start(), m.end() - m.start(), self._fmt(_C_REG))
                elif _re.match(r'^L\d+$', word):
                    self.setFormat(m.start(), m.end() - m.start(), self._fmt(_C_LABEL))

        for m in _re.finditer(r'\b\d+(\.\d+)?\b', text):
            self.setFormat(m.start(), m.end() - m.start(), self._fmt(_C_NUMBER))
        for m in _re.finditer(r'(\"[^\"]*\"|\'[^\']*\')', text):
            self.setFormat(m.start(), m.end() - m.start(), self._fmt(_C_STRING))
        for m in _re.finditer(r'[=<>!+\-*/|&^~%]+', text):
            self.setFormat(m.start(), m.end() - m.start(), self._fmt(_C_OP))


_PANEL_QSS = f"""
QTextEdit {{
    background-color: #090909;
    color: #d4d4d4;
    border: none;
    font-family: {FONT_MONO};
    font-size: 13px;
    padding: 14px 18px;
    selection-background-color: rgba(167,139,250,0.2);
    selection-color: #ffffff;
    line-height: 1.7;
}}
QScrollBar:vertical {{
    background: {PANEL2};
    width: 6px; border: none;
}}
QScrollBar::handle:vertical {{
    background: #333333; border-radius: 3px; min-height: 20px;
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
"""

_PLACEHOLDER = (
    '<span style="color:#252525;font-size:13px;font-family:Consolas;">'
    'Analiza código primero para ver la generación.<br>'
    'Haz clic en ANALIZAR o presiona Ctrl+S.'
    '</span>'
)


def _crear_area_codigo(modo):
    txt = QTextEdit()
    txt.setReadOnly(True)
    txt.setStyleSheet(_PANEL_QSS)
    txt.setFont(QFont('Cascadia Code', 13))
    txt.setHtml(_PLACEHOLDER)
    # Guardar referencia para evitar que Python lo destruya con GC
    txt._highlighter = _ResaltadorCodigo(txt.document(), modo=modo)
    return txt


def _cargar_instrucciones(txt, instrucciones):
    if not instrucciones:
        txt.setHtml(
            '<span style="color:#2a2a2a;font-size:13px;font-family:Consolas;">'
            'Sin instrucciones generadas.</span>'
        )
        return
    ancho = len(str(len(instrucciones)))
    lineas = [f'{i+1:{ancho}d}  {instr}' for i, instr in enumerate(instrucciones)]
    txt.setPlainText('\n'.join(lineas))
    # Forzar re-resaltado explícito
    if hasattr(txt, '_highlighter'):
        txt._highlighter.rehighlight()
    txt.verticalScrollBar().setValue(0)


# ── Botón de sub-pestaña ──────────────────────────────────────────────────────
class _TabBtn(QLabel):
    def __init__(self, texto, color, principal=False, parent=None):
        super().__init__(texto, parent)
        self._color     = color
        self._principal = principal
        self._activo    = False
        self.setCursor(Qt.PointingHandCursor)
        self._aplicar()

    def _aplicar(self):
        size = '13' if self._principal else '11'
        if self._activo:
            self.setStyleSheet(
                f'color: {self._color}; font-size: {size}px; font-weight: 700;'
                f'font-family: {FONT_UI}; padding: 0 18px;'
                f'border-bottom: 2px solid {self._color}; background: transparent;'
            )
        else:
            self.setStyleSheet(
                f'color: #3d3d3d; font-size: {size}px; font-weight: 500;'
                f'font-family: {FONT_UI}; padding: 0 18px;'
                f'border-bottom: 2px solid transparent; background: transparent;'
            )

    def set_activo(self, v):
        self._activo = v
        self._aplicar()


# ── Sidebar de leyenda con colores por instrucción ────────────────────────────
class _SidebarLeyenda(QScrollArea):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedWidth(205)
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.setStyleSheet(
            'QScrollArea { border: none; background: #070707; }'
            'QScrollBar:vertical { background: #0d0d0d; width: 4px; border: none; }'
            'QScrollBar::handle:vertical { background: #2a2a2a; border-radius: 2px; }'
            'QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }'
        )

        contenedor = QWidget()
        contenedor.setStyleSheet('background: #070707;')
        lo = QVBoxLayout(contenedor)
        lo.setContentsMargins(0, 8, 0, 16)
        lo.setSpacing(0)

        for cat_nombre, items in _CATEGORIAS:
            cat_lbl = QLabel(cat_nombre)
            cat_lbl.setAlignment(Qt.AlignCenter)
            cat_lbl.setStyleSheet(
                f'color: #888888; font-size: 11px; font-weight: 700;'
                f'font-family: {FONT_UI}; letter-spacing: 1px;'
                f'padding: 10px 12px 4px 12px; background: #070707;'
            )
            lo.addWidget(cat_lbl)

            for display, kw_key, desc in items:
                color = _KW_COLOR_MAP.get(kw_key, '#888888')

                item = QWidget()
                item.setStyleSheet('background: transparent;')
                item_lo = QVBoxLayout(item)
                item_lo.setContentsMargins(12, 4, 10, 4)
                item_lo.setSpacing(2)

                lbl_i = QLabel(display)
                lbl_i.setAlignment(Qt.AlignCenter)
                lbl_i.setStyleSheet(
                    f'color: {color}; font-size: 12px; font-weight: 700;'
                    f'font-family: {FONT_MONO};'
                    f'background: transparent; border: none; padding: 0px;'
                )
                lbl_d = QLabel(desc)
                lbl_d.setWordWrap(True)
                lbl_d.setAlignment(Qt.AlignCenter)
                lbl_d.setStyleSheet(
                    f'color: #909090; font-size: 11px; font-family: {FONT_UI};'
                    f'padding: 0 2px; border: none; background: transparent;'
                )
                item_lo.addWidget(lbl_i)
                item_lo.addWidget(lbl_d)
                lo.addWidget(item)

            sep = QFrame()
            sep.setFrameShape(QFrame.HLine)
            sep.setStyleSheet('color: #141414; background: #141414; border: none; max-height: 1px;')
            sep.setFixedHeight(1)
            lo.addWidget(sep)

        lo.addStretch()
        self.setWidget(contenedor)


# ── Panel Pila ────────────────────────────────────────────────────────────────
class _PanelPila(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TranslucentBackground)
        lo = QVBoxLayout(self)
        lo.setContentsMargins(0, 0, 0, 0)
        lo.setSpacing(0)

        hdr = QWidget()
        hdr.setFixedHeight(48)
        hdr.setStyleSheet(
            'background: rgba(255,255,255,0.02);'
            'border-bottom: 1px solid rgba(255,255,255,0.06);'
        )
        hl = QHBoxLayout(hdr)
        hl.setContentsMargins(16, 0, 16, 0)
        hl.setSpacing(10)

        blk = QWidget()
        blk.setAttribute(Qt.WA_TranslucentBackground)
        dl = QVBoxLayout(blk)
        dl.setContentsMargins(0, 0, 0, 0)
        dl.setSpacing(1)
        t1 = QLabel('Código Basado en Pila  —  Stack-Based Code')
        t1.setStyleSheet(
            f'color: {_COLOR_PILA}; font-size: 16px; font-weight: 700; font-family: {FONT_UI};'
        )
        t2 = QLabel(
            'Cada valor se apila (PUSH/LOAD) y cada operación consume los valores del tope  '
            '·  Estilo JVM / CPython bytecode'
        )
        t2.setStyleSheet(f'color: #909090; font-size: 12px; font-family: {FONT_UI};')
        dl.addWidget(t1)
        dl.addWidget(t2)
        hl.addWidget(blk)
        hl.addStretch()

        self._lbl_count = QLabel('')
        self._lbl_count.setStyleSheet(
            f'color: #6e7a8a; font-size: 11px; font-weight: 700;'
            f'font-family: {FONT_MONO}; background: rgba(255,255,255,0.04);'
            f'border: 1px solid rgba(255,255,255,0.09); border-radius: 3px; padding: 2px 10px;'
        )
        hl.addWidget(self._lbl_count)
        lo.addWidget(hdr)

        body = QWidget()
        body.setAttribute(Qt.WA_TranslucentBackground)
        bl = QHBoxLayout(body)
        bl.setContentsMargins(0, 0, 0, 0)
        bl.setSpacing(0)

        self.txt = _crear_area_codigo('stack')
        bl.addWidget(self.txt, stretch=1)

        vsep = QFrame()
        vsep.setFrameShape(QFrame.VLine)
        vsep.setFixedWidth(1)
        vsep.setStyleSheet('background: #1a1a1a; border: none; color: #1a1a1a;')
        bl.addWidget(vsep)

        self._sidebar = _SidebarLeyenda()
        bl.addWidget(self._sidebar)
        lo.addWidget(body, stretch=1)

    def actualizar(self, instrucciones):
        _cargar_instrucciones(self.txt, instrucciones)
        n = len(instrucciones) if instrucciones else 0
        self._lbl_count.setText(f'{n} instrucciones' if n else '')

    def limpiar(self):
        self.txt.setHtml(_PLACEHOLDER)
        self._lbl_count.setText('')


# ── Panel genérico (TAC y Máquina) ───────────────────────────────────────────
class _PanelGenerico(QWidget):
    def __init__(self, titulo, subtitulo, color, modo, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TranslucentBackground)
        lo = QVBoxLayout(self)
        lo.setContentsMargins(0, 0, 0, 0)
        lo.setSpacing(0)

        hdr = QWidget()
        hdr.setFixedHeight(44)
        hdr.setStyleSheet(
            'background: rgba(22,22,22,200);'
            'border-bottom: 1px solid rgba(255,255,255,0.06);'
        )
        hl = QHBoxLayout(hdr)
        hl.setContentsMargins(18, 0, 18, 0)
        hl.setSpacing(10)

        blk = QWidget()
        blk.setAttribute(Qt.WA_TranslucentBackground)
        dl = QVBoxLayout(blk)
        dl.setContentsMargins(0, 0, 0, 0)
        dl.setSpacing(1)
        t1 = QLabel(titulo)
        t1.setStyleSheet(
            f'color: {color}; font-size: 16px; font-weight: 700; font-family: {FONT_UI};'
        )
        t2 = QLabel(subtitulo)
        t2.setStyleSheet(f'color: #909090; font-size: 12px; font-family: {FONT_UI};')
        dl.addWidget(t1)
        dl.addWidget(t2)
        hl.addWidget(blk)
        hl.addStretch()

        self._lbl_count = QLabel('')
        self._lbl_count.setStyleSheet(
            f'color: {color}; font-size: 11px; font-weight: 600;'
            f'font-family: {FONT_MONO}; background: rgba(255,255,255,0.03);'
            f'border: 1px solid rgba(255,255,255,0.07); border-radius: 3px; padding: 1px 8px;'
        )
        hl.addWidget(self._lbl_count)
        lo.addWidget(hdr)

        self.txt = _crear_area_codigo(modo)
        lo.addWidget(self.txt, stretch=1)

    def actualizar(self, instrucciones):
        _cargar_instrucciones(self.txt, instrucciones)
        n = len(instrucciones) if instrucciones else 0
        self._lbl_count.setText(f'{n} instrucciones' if n else '')

    def limpiar(self):
        self.txt.setHtml(_PLACEHOLDER)
        self._lbl_count.setText('')


# ── PanelGeneracion ───────────────────────────────────────────────────────────
class PanelGeneracion(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self._idx_activo = 0
        self._build()

    def _build(self):
        lo = QVBoxLayout(self)
        lo.setContentsMargins(0, 0, 0, 0)
        lo.setSpacing(0)

        barra = QWidget()
        barra.setFixedHeight(40)
        barra.setStyleSheet('background: #0d0d0d; border-bottom: 1px solid #1e1e1e;')
        bl = QHBoxLayout(barra)
        bl.setContentsMargins(16, 0, 16, 0)
        bl.setSpacing(0)

        lbl_sec = QLabel('Representación')
        lbl_sec.setStyleSheet(
            f'color: #a0a0a0; font-size: 13px; font-weight: 700;'
            f'font-family: {FONT_UI}; padding-right: 14px; letter-spacing: 1px;'
        )
        bl.addWidget(lbl_sec)

        sep = QWidget()
        sep.setFixedSize(1, 22)
        sep.setStyleSheet('background: #1e1e1e;')
        bl.addWidget(sep)

        self._btn_pila = _TabBtn('BASADO EN PILA', _COLOR_PILA, principal=True)
        self._btn_pila.setFixedHeight(40)
        self._btn_pila.setAlignment(Qt.AlignCenter)

        self._btn_tac = _TabBtn('TRES DIRECCIONES', _COLOR_TAC)
        self._btn_tac.setFixedHeight(40)
        self._btn_tac.setAlignment(Qt.AlignCenter)

        self._btn_maq = _TabBtn('CÓDIGO DE MÁQUINA', _COLOR_MAQ)
        self._btn_maq.setFixedHeight(40)
        self._btn_maq.setAlignment(Qt.AlignCenter)

        self._btn_pila.mousePressEvent = lambda e: self._cambiar(0)
        self._btn_tac.mousePressEvent  = lambda e: self._cambiar(1)
        self._btn_maq.mousePressEvent  = lambda e: self._cambiar(2)

        bl.addWidget(self._btn_pila)
        bl.addWidget(self._btn_tac)
        bl.addWidget(self._btn_maq)
        bl.addStretch()
        lo.addWidget(barra)

        self._panel_pila = _PanelPila()
        self._panel_tac  = _PanelGenerico(
            'Código de Tres Direcciones',
            'Cada instrucción tiene como máximo tres operandos  ·  Estilo TAC / Quádruplas',
            _COLOR_TAC, 'tac'
        )
        self._panel_maq = _PanelGenerico(
            'Código de Máquina  —  Pseudo-ensamblador',
            'Registros virtuales R1..Rn con instrucciones LOAD / STORE / ADD / JMP  ·  RISC',
            _COLOR_MAQ, 'asm'
        )
        for p in (self._panel_pila, self._panel_tac, self._panel_maq):
            lo.addWidget(p)
        self._paneles = [self._panel_pila, self._panel_tac, self._panel_maq]
        self._cambiar(0)

    def _cambiar(self, idx):
        self._idx_activo = idx
        for i, (btn, panel) in enumerate(
            zip([self._btn_pila, self._btn_tac, self._btn_maq], self._paneles)
        ):
            btn.set_activo(i == idx)
            panel.setVisible(i == idx)

    def actualizar(self, instrucciones_tac, instrucciones_pila, instrucciones_maq):
        self._panel_pila.actualizar(instrucciones_pila)
        self._panel_tac.actualizar(instrucciones_tac)
        self._panel_maq.actualizar(instrucciones_maq)

    def limpiar(self):
        self._panel_pila.limpiar()
        self._panel_tac.limpiar()
        self._panel_maq.limpiar()

    def get_pila(self):
        txt = self._panel_pila.txt.toPlainText()
        if not txt or 'primero' in txt.lower():
            return []
        return [l for l in txt.splitlines() if l.strip()]
