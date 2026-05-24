# ui/objeto_tab.py
"""
Pestaña de Código Objeto — Ensamblador x86 educativo (NASM).
"""

import re as _re

from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QTextEdit, QFrame,
)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont, QColor, QTextCharFormat, QSyntaxHighlighter

from ui.theme import ACENTO, BORDE, PANEL, PANEL2, TEXTO, FONT_MONO, FONT_UI

_COLOR_SECCION = '#f59e0b'
_COLOR_INSTR   = '#00e5ff'
_COLOR_REG     = '#a78bfa'
_COLOR_NUM     = '#fb923c'
_COLOR_LABEL   = '#fbbf24'
_COLOR_COMMENT = '#2d3748'
_COLOR_STRING  = '#86efac'
_COLOR_DIR     = '#f87171'

_INSTRS_X86 = {
    'mov','push','pop','add','sub','imul','idiv','div',
    'neg','xor','and','or','not','shl','shr',
    'cmp','test','je','jne','jz','jnz','jl','jg','jle','jge',
    'jmp','call','ret','int','cdq','sete','setne','movzx',
    'lea','nop',
}
_REGISTERS = {
    'eax','ebx','ecx','edx','esi','edi','esp','ebp',
    'ax','bx','cx','dx','al','bl','cl','dl',
    'rax','rbx','rcx','rdx','rsi','rdi','rsp','rbp',
}
_DIRECTIVAS = {'global','extern','section','dd','db','dw','equ','resb','resd'}


class _ResaltadorAsm(QSyntaxHighlighter):
    def __init__(self, document):
        super().__init__(document)

    def _fmt(self, color, bold=False, italic=False):
        f = QTextCharFormat()
        f.setForeground(QColor(color))
        if bold:
            f.setFontWeight(700)
        if italic:
            f.setFontItalic(True)
        return f

    def highlightBlock(self, text):
        sem = text.find(';')
        if sem >= 0:
            self.setFormat(sem, len(text) - sem, self._fmt(_COLOR_COMMENT))

        if _re.match(r'\s*section\s', text, _re.IGNORECASE):
            self.setFormat(0, len(text.rstrip()), self._fmt(_COLOR_SECCION, bold=True))
            return

        lbl = _re.match(r'^([A-Za-z_.][A-Za-z0-9_.]*)\s*:', text)
        if lbl:
            self.setFormat(0, lbl.end(), self._fmt(_COLOR_LABEL, bold=True))

        for m in _re.finditer(r'\b[A-Za-z_][A-Za-z0-9_]*\b', text):
            word = m.group().lower()
            s, e = m.start(), m.end()
            if sem >= 0 and s >= sem:
                break
            if word in _INSTRS_X86:
                self.setFormat(s, e - s, self._fmt(_COLOR_INSTR, bold=True))
            elif word in _REGISTERS:
                self.setFormat(s, e - s, self._fmt(_COLOR_REG))
            elif word in _DIRECTIVAS:
                self.setFormat(s, e - s, self._fmt(_COLOR_DIR, bold=True))

        for m in _re.finditer(r'\b(0x[0-9a-fA-F]+|\d+)\b', text):
            if sem >= 0 and m.start() >= sem:
                break
            self.setFormat(m.start(), m.end() - m.start(), self._fmt(_COLOR_NUM))

        for m in _re.finditer(r'(\"[^\"]*\"|\'[^\']*\')', text):
            if sem >= 0 and m.start() >= sem:
                break
            self.setFormat(m.start(), m.end() - m.start(), self._fmt(_COLOR_STRING))

        for m in _re.finditer(r'\[([^\]]+)\]', text):
            if sem >= 0 and m.start() >= sem:
                break
            self.setFormat(m.start(), m.end() - m.start(), self._fmt('#7dd3fc'))


_AREA_QSS = f"""
QTextEdit {{
    background-color: #060606;
    color: #d4d4d4;
    border: none;
    font-family: {FONT_MONO};
    font-size: 13px;
    padding: 16px 20px;
    line-height: 1.75;
    selection-background-color: rgba(245,158,11,0.18);
}}
QScrollBar:vertical {{
    background: #0d0d0d;
    width: 6px;
    border: none;
}}
QScrollBar::handle:vertical {{
    background: #2a2a2a;
    border-radius: 3px;
    min-height: 24px;
}}
QScrollBar::handle:vertical:hover {{
    background: #3a3a3a;
}}
QScrollBar::add-line:vertical,
QScrollBar::sub-line:vertical {{ height: 0; }}
"""

_PLACEHOLDER = (
    '<span style="color:#1e1e1e;font-size:13px;font-family:Consolas;">'
    'Analiza código primero para generar el ensamblador.'
    '</span>'
)


class PanelObjeto(QWidget):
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
        hdr.setStyleSheet(
            'background: #0d0d0d;'
            'border-bottom: 1px solid #1e1e1e;'
        )
        hl = QHBoxLayout(hdr)
        hl.setContentsMargins(18, 0, 18, 0)
        hl.setSpacing(10)

        blk = QWidget()
        blk.setAttribute(Qt.WA_TranslucentBackground)
        bl = QVBoxLayout(blk)
        bl.setContentsMargins(0, 0, 0, 0)
        bl.setSpacing(1)

        t1 = QLabel('Código Objeto  —  Ensamblador x86  (NASM/educativo)')
        t1.setStyleSheet(
            f'color: {_COLOR_INSTR}; font-size: 16px; font-weight: 700; font-family: {FONT_UI};'
        )
        t2 = QLabel(
            'Generado desde el código de pila optimizado  ·  '
            'Secciones .data (variables) y .text (instrucciones CPU)'
        )
        t2.setStyleSheet(f'color: #909090; font-size: 12px; font-family: {FONT_UI};')
        bl.addWidget(t1)
        bl.addWidget(t2)
        hl.addWidget(blk)
        hl.addStretch()
        lo.addWidget(hdr)

        # ── Barra de estadísticas ─────────────────────
        self._barra_stats = QWidget()
        self._barra_stats.setFixedHeight(40)
        self._barra_stats.setStyleSheet(
            f'background: rgba(0,229,255,0.03);'
            f'border-bottom: 1px solid rgba(0,229,255,0.08);'
        )
        sl = QHBoxLayout(self._barra_stats)
        sl.setContentsMargins(20, 0, 20, 0)
        sl.setSpacing(0)

        self._lbl_lineas    = self._stat('—', 'Líneas totales')
        self._lbl_data_vars = self._stat('—', 'Variables .data')
        self._lbl_jumps     = self._stat('—', 'Saltos')
        self._lbl_calls     = self._stat('—', 'Llamadas')

        for i, w in enumerate((self._lbl_lineas, self._lbl_data_vars,
                                self._lbl_jumps, self._lbl_calls)):
            sl.addWidget(w)
            if i < 3:
                sep = QFrame()
                sep.setFrameShape(QFrame.VLine)
                sep.setFixedWidth(1)
                sep.setStyleSheet('background: #1a1a1a; border: none; color: #1a1a1a;')
                sep.setFixedHeight(20)
                sl.addWidget(sep, alignment=Qt.AlignVCenter)
                sl.addSpacing(0)

        sl.addStretch()
        lo.addWidget(self._barra_stats)

        # ── Área de código ────────────────────────────
        self._txt = QTextEdit()
        self._txt.setReadOnly(True)
        self._txt.setStyleSheet(_AREA_QSS)
        self._txt.setFont(QFont('Cascadia Code', 13))
        self._txt.setHtml(_PLACEHOLDER)
        _ResaltadorAsm(self._txt.document())
        lo.addWidget(self._txt, stretch=1)

        # ── Pie explicativo ───────────────────────────
        pie = QWidget()
        pie.setFixedHeight(30)
        pie.setStyleSheet(
            'background: #080808;'
            'border-top: 1px solid #161616;'
        )
        pl = QHBoxLayout(pie)
        pl.setContentsMargins(18, 0, 18, 0)
        pl.setSpacing(24)

        for txt in [
            'mov eax, val  →  cargar en registro',
            'push eax  →  apilar en pila CPU',
            'pop ebx  →  desapilar',
            'call f  →  llamar subrutina',
            'int 0x80  →  syscall al SO',
        ]:
            l = QLabel(txt)
            l.setStyleSheet(
                f'color: #777777; font-size: 12px; font-family: {FONT_MONO};'
            )
            pl.addWidget(l)
        pl.addStretch()
        lo.addWidget(pie)

    def _stat(self, valor, desc):
        w = QWidget()
        w.setAttribute(Qt.WA_TranslucentBackground)
        wl = QVBoxLayout(w)
        wl.setContentsMargins(20, 4, 20, 4)
        wl.setSpacing(1)

        lv = QLabel(valor)
        lv.setStyleSheet(
            f'color: {_COLOR_INSTR}; font-size: 20px; font-weight: 700;'
            f'font-family: {FONT_MONO}; border: none; background: transparent;'
        )
        ld = QLabel(desc)
        ld.setStyleSheet(
            f'color: #aaaaaa; font-size: 12px; font-family: {FONT_UI};'
            f'letter-spacing: 0.3px; border: none; background: transparent;'
        )
        wl.addWidget(lv)
        wl.addWidget(ld)
        w._lbl_val = lv
        return w

    def _upd(self, w, v):
        w._lbl_val.setText(str(v))

    def actualizar(self, lineas_asm):
        if not lineas_asm:
            self._txt.setHtml(_PLACEHOLDER)
            return
        self._txt.setPlainText('\n'.join(lineas_asm))
        self._txt.verticalScrollBar().setValue(0)

        n_lineas = len([l for l in lineas_asm if l.strip()])
        n_data   = len([l for l in lineas_asm if _re.match(r'\s+\w+\s+(dd|db|dw)\s+', l)])
        n_jumps  = len([l for l in lineas_asm
                        if _re.match(r'\s+(jmp|je|jne|jz|jnz|jl|jg|jle|jge)\s', l)])
        n_calls  = len([l for l in lineas_asm if _re.match(r'\s+call\s', l)])

        self._upd(self._lbl_lineas,    n_lineas)
        self._upd(self._lbl_data_vars, n_data)
        self._upd(self._lbl_jumps,     n_jumps)
        self._upd(self._lbl_calls,     n_calls)

    def limpiar(self):
        self._txt.setHtml(_PLACEHOLDER)
        for w in (self._lbl_lineas, self._lbl_data_vars, self._lbl_jumps, self._lbl_calls):
            self._upd(w, '—')
