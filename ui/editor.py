import re
from PyQt5.QtWidgets import (
    QPlainTextEdit, QTextEdit, QWidget, QListWidget, QListWidgetItem,
    QFrame, QVBoxLayout, QAbstractItemView,
)
from PyQt5.QtCore import Qt, QRect, QSize, QPoint, QTimer, pyqtSignal
from PyQt5.QtGui import (
    QFont, QFontMetrics, QColor, QPainter, QSyntaxHighlighter, QTextCharFormat,
    QTextCursor, QPalette, QBrush,
)

FONT_SIZE_DEFAULT = 14
FONT_SIZE_MIN     = 8
FONT_SIZE_MAX     = 28

C_KEYWORD  = '#00e5ff'
C_BUILTIN  = '#a78bfa'
C_STRING   = '#4ade80'
C_NUMBER   = '#fb923c'
C_OPERATOR = '#fbbf24'
C_DELIM    = '#7dd3fc'
C_COMMENT  = '#64748b'
C_IDENT    = '#e8e8e8'
C_ERROR    = '#ef4444'
C_WARNING  = '#f59e0b'

KEYWORDS_PYTHON = [
    'False', 'None', 'True', 'and', 'as', 'assert', 'async', 'await',
    'break', 'class', 'continue', 'def', 'del', 'elif', 'else', 'except',
    'finally', 'for', 'from', 'global', 'if', 'import', 'in', 'is',
    'lambda', 'nonlocal', 'not', 'or', 'pass', 'raise', 'return', 'try',
    'while', 'with', 'yield',
]
BUILTINS_PYTHON = [
    'print', 'len', 'range', 'int', 'float', 'str', 'list', 'dict', 'set',
    'tuple', 'bool', 'type', 'isinstance', 'issubclass', 'hasattr', 'getattr',
    'setattr', 'delattr', 'callable', 'iter', 'next', 'enumerate', 'zip',
    'map', 'filter', 'sorted', 'reversed', 'sum', 'min', 'max', 'abs',
    'round', 'pow', 'divmod', 'chr', 'ord', 'hex', 'oct', 'bin', 'repr',
    'input', 'open', 'super', 'object', 'property', 'staticmethod',
    'classmethod', 'Exception', 'ValueError', 'TypeError', 'KeyError',
    'IndexError', 'AttributeError', 'RuntimeError', 'StopIteration',
    'NotImplementedError',
]
_TODAS_PALABRAS = sorted(set(KEYWORDS_PYTHON + BUILTINS_PYTHON))


class Resaltador(QSyntaxHighlighter):
    """Resaltado de sintaxis Python en tiempo real sobre el documento del editor."""

    def __init__(self, document):
        super().__init__(document)
        self.rules = []

        def f(color, bold=False, italic=False):
            fmt = QTextCharFormat()
            fmt.setForeground(QColor(color))
            if bold:   fmt.setFontWeight(QFont.Bold)
            if italic: fmt.setFontItalic(True)
            return fmt

        kw_fmt = f(C_KEYWORD, bold=True)
        for kw in KEYWORDS_PYTHON:
            if kw not in ('True', 'False', 'None'):
                self.rules.append((re.compile(r'\b' + kw + r'\b'), kw_fmt))

        bi_fmt = f(C_BUILTIN)
        for bi in BUILTINS_PYTHON:
            self.rules.append((re.compile(r'\b' + bi + r'\b'), bi_fmt))
        for cv in ('True', 'False', 'None'):
            self.rules.append((re.compile(r'\b' + cv + r'\b'), bi_fmt))

        self.rules.append((re.compile(
            r'[fFrRbBuU]{0,2}("""[\s\S]*?"""|\'\'\'[\s\S]*?\'\'\'|"(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\')'
        ), f(C_STRING)))

        self.rules.append((re.compile(
            r'\b(0[xX][0-9a-fA-F]+|0[oO][0-7]+|0[bB][01]+|\d+\.?\d*([eE][+-]?\d+)?[jJ]?)\b'
        ), f(C_NUMBER)))

        self.rules.append((re.compile(
            r'(\*\*=?|//=?|<<=?|>>=?|[+\-*/%&|^~]=?|==|!=|<=|>=|->|:=|@=?)'
        ), f(C_OPERATOR)))

        self.rules.append((re.compile(r'[(){}\[\]:,.]'), f(C_DELIM)))
        self.rules.append((re.compile(r'#[^\n]*'), f(C_COMMENT, italic=True)))

    def highlightBlock(self, text):
        for pattern, fmt in self.rules:
            for m in pattern.finditer(text):
                self.setFormat(m.start(), m.end() - m.start(), fmt)


class PopupAutoComplete(QFrame):
    """Popup flotante de sugerencias de palabras clave y builtins."""

    palabra_elegida = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowFlags(Qt.ToolTip | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setStyleSheet(
            'QFrame { background:#1e1e1e; border:1px solid #f59e0b; border-radius:4px; }'
        )
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self._lista = QListWidget()
        self._lista.setFocusPolicy(Qt.NoFocus)
        self._lista.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self._lista.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self._lista.setSelectionMode(QAbstractItemView.SingleSelection)
        self._lista.setStyleSheet(
            'QListWidget {'
            '  background:#1e1e1e; border:none;'
            '  font-family:Consolas; font-size:12px; color:#e8e8e8; outline:none;'
            '}'
            'QListWidget::item { padding:3px 12px; }'
            'QListWidget::item:selected { background:#f59e0b; color:#000000; border:none; }'
            'QListWidget::item:hover { background:#2a2a2a; }'
            'QScrollBar:vertical { background:#111; width:6px; border:none; }'
            'QScrollBar::handle:vertical { background:#2e2e2e; border-radius:3px; }'
        )
        self._lista.itemClicked.connect(lambda item: self.palabra_elegida.emit(item.text()))
        layout.addWidget(self._lista)
        self.hide()

    def mostrar(self, pos_global, sugerencias):
        self._lista.clear()
        for s in sugerencias[:10]:
            item = QListWidgetItem(s)
            item.setForeground(QColor(C_KEYWORD if s in KEYWORDS_PYTHON else C_BUILTIN))
            self._lista.addItem(item)
        if self._lista.count() == 0:
            self.hide()
            return
        self._lista.setCurrentRow(0)
        alto = min(self._lista.count(), 8) * 22 + 4
        self._lista.setFixedHeight(alto)
        self.setFixedHeight(alto)
        self.setFixedWidth(180)
        self.move(pos_global)
        self.show()
        self.raise_()

    def ocultar(self):            self.hide()
    def mover_abajo(self):
        r = self._lista.currentRow()
        if r < self._lista.count() - 1: self._lista.setCurrentRow(r + 1)
    def mover_arriba(self):
        r = self._lista.currentRow()
        if r > 0: self._lista.setCurrentRow(r - 1)
    def seleccion_actual(self):
        item = self._lista.currentItem()
        return item.text() if item else None
    def esta_visible(self):       return self.isVisible()


class MargenLineas(QWidget):
    """Franja izquierda con números de línea e indicadores de error/advertencia."""

    def __init__(self, editor):
        super().__init__(editor)
        self.editor = editor

    def sizeHint(self):
        return QSize(self.editor._ancho_margen(), 0)

    def paintEvent(self, ev):
        self.editor._pintar_margen(ev)


class EditorCodigo(QPlainTextEdit):
    """
    Editor de código Python con numeración de líneas, resaltado de sintaxis,
    marcadores de error/advertencia, popup de autocompletado y zoom.
    """
    cursor_movido  = pyqtSignal(int, int)   # (linea, columna)
    zoom_cambiado  = pyqtSignal(int)         # (tamaño en px)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._font_size          = FONT_SIZE_DEFAULT
        self._lineas_error       = set()
        self._lineas_advertencia = set()
        self._aplicar_fuente()
        self.setStyleSheet(
            'QPlainTextEdit{'
            'background:rgba(10,10,10,180);'
            'border:none;'
            'selection-background-color:#1a1a1a;'
            '}'
        )
        self._margen      = MargenLineas(self)
        self._highlighter = Resaltador(self.document())
        self._popup       = PopupAutoComplete()

        self._popup.palabra_elegida.connect(self._aplicar_completado)
        self.blockCountChanged.connect(lambda _: self._upd_ancho())
        self.updateRequest.connect(self._upd_margen)
        self.cursorPositionChanged.connect(self._upd_linea_activa)
        self._upd_ancho()

        self.setPlainText(
            'def saludar(nombre):\n    mensaje = "Hola " + nombre\n    return mensaje\n\n'
            'edad = 20\nif edad >= 18:\n    print("Mayor de edad")\nelse:\n    print("Menor de edad")\n\n'
            'numeros = [1, 2, 3, 4, 5]\nfor n in numeros:\n    resultado = n * 2\n    print(resultado)\n'
        )

    def _aplicar_fuente(self):
        f = QFont('Consolas', self._font_size)
        if not f.exactMatch():
            f = QFont('Courier New', self._font_size)
        self.setFont(f)
        self.document().setDefaultFont(f)
        pal = self.palette()
        pal.setColor(QPalette.Text, QColor(C_IDENT))
        pal.setColor(QPalette.Base, QColor(10, 10, 10, 180))
        self.setPalette(pal)
        if hasattr(self, '_highlighter'):
            self._highlighter.rehighlight()

    def zoom_in(self):
        if self._font_size < FONT_SIZE_MAX:
            self._font_size += 1
            self._aplicar_fuente(); self._upd_ancho()
            self.zoom_cambiado.emit(self._font_size)

    def zoom_out(self):
        if self._font_size > FONT_SIZE_MIN:
            self._font_size -= 1
            self._aplicar_fuente(); self._upd_ancho()
            self.zoom_cambiado.emit(self._font_size)

    def zoom_reset(self):
        self._font_size = FONT_SIZE_DEFAULT
        self._aplicar_fuente(); self._upd_ancho()
        self.zoom_cambiado.emit(self._font_size)

    def _upd_linea_activa(self):
        sel = QTextEdit.ExtraSelection()
        sel.format.setBackground(QColor(255, 255, 255, 10))
        sel.format.setProperty(QTextCharFormat.FullWidthSelection, True)
        sel.cursor = self.textCursor()
        sel.cursor.clearSelection()
        self.setExtraSelections([sel])
        cur = self.textCursor()
        self.cursor_movido.emit(cur.blockNumber() + 1, cur.columnNumber() + 1)

    def _fuente_gutter(self):
        return QFont(self.font().family(), max(self._font_size - 2, 7))

    def _ancho_margen(self):
        from PyQt5.QtGui import QFontMetrics as _FM
        digitos = len(str(max(1, self.blockCount())))
        return 16 + _FM(self._fuente_gutter()).horizontalAdvance('9') * (digitos + 1)

    def _sync_gutter_geom(self):
        ancho = self._ancho_margen()
        cr    = self.contentsRect()
        self._margen.setGeometry(QRect(cr.left(), cr.top(), ancho, cr.height()))

    def _upd_ancho(self):
        self.setViewportMargins(self._ancho_margen(), 0, 0, 0)
        QTimer.singleShot(0, self._sync_gutter_geom)

    def _upd_margen(self, rect, dy):
        if dy:
            self._margen.scroll(0, dy)
        else:
            self._margen.update(0, rect.y(), self._margen.width(), rect.height())

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._sync_gutter_geom()

    def _pintar_margen(self, ev):
        p = QPainter(self._margen)
        p.fillRect(ev.rect(), QColor('#1a1a1a'))
        # Separador derecho gutter/código
        p.setPen(QColor('#2a2a2a'))
        p.drawLine(self._margen.width() - 1, ev.rect().top(),
                   self._margen.width() - 1, ev.rect().bottom())

        bloque = self.firstVisibleBlock()
        num    = bloque.blockNumber()
        top    = self.blockBoundingGeometry(bloque).translated(self.contentOffset()).top()
        bot    = top + self.blockBoundingRect(bloque).height()
        gutter_font = self._fuente_gutter()
        p.setFont(gutter_font)

        while bloque.isValid() and top <= ev.rect().bottom():
            if bloque.isVisible() and bot >= ev.rect().top():
                linea  = num + 1
                blk_h  = max(int(bot - top), 1)
                cy     = int(top + blk_h / 2)

                if linea in self._lineas_error:
                    p.setRenderHint(QPainter.Antialiasing, True)
                    p.setPen(Qt.NoPen)
                    p.setBrush(QBrush(QColor(C_ERROR)))
                    p.drawEllipse(4, cy - 5, 10, 10)
                    p.setRenderHint(QPainter.Antialiasing, False)
                    p.setPen(QColor('#ff9090'))
                elif linea in self._lineas_advertencia:
                    p.setRenderHint(QPainter.Antialiasing, True)
                    p.setPen(Qt.NoPen)
                    p.setBrush(QBrush(QColor(C_WARNING)))
                    p.drawEllipse(4, cy - 5, 10, 10)
                    p.setRenderHint(QPainter.Antialiasing, False)
                    p.setPen(QColor('#fde68a'))
                else:
                    linea_activa = self.textCursor().blockNumber() + 1
                    p.setPen(QColor('#555555') if linea != linea_activa else QColor('#F1E1B0'))

                p.drawText(0, int(top), self._margen.width() - 4, blk_h,
                           Qt.AlignRight | Qt.AlignVCenter, str(linea))

            bloque = bloque.next()
            top = bot
            bot = top + self.blockBoundingRect(bloque).height()
            num += 1

        p.end()

    def _palabra_actual(self):
        cursor = self.textCursor()
        cursor.select(QTextCursor.WordUnderCursor)
        return cursor.selectedText()

    def _pos_popup(self):
        cursor = self.textCursor()
        rect   = self.cursorRect(cursor)
        punto  = self.viewport().mapToGlobal(rect.bottomLeft())
        return punto + QPoint(self._ancho_margen(), 4)

    def _actualizar_popup(self):
        palabra = self._palabra_actual()
        if len(palabra) < 2 or not palabra.isalpha():
            self._popup.ocultar()
            return
        sugerencias = [p for p in _TODAS_PALABRAS if p.startswith(palabra) and p != palabra]
        if sugerencias:
            self._popup.mostrar(self._pos_popup(), sugerencias)
        else:
            self._popup.ocultar()

    def _aplicar_completado(self, palabra):
        cursor = self.textCursor()
        cursor.select(QTextCursor.WordUnderCursor)
        cursor.insertText(palabra)
        self.setTextCursor(cursor)
        self._popup.ocultar()

    def wheelEvent(self, e):
        if e.modifiers() & Qt.ControlModifier:
            if e.angleDelta().y() > 0: self.zoom_in()
            else:                       self.zoom_out()
        else:
            super().wheelEvent(e)

    def keyPressEvent(self, e):
        if e.modifiers() & Qt.ControlModifier:
            if e.key() in (Qt.Key_Plus, Qt.Key_Equal): self.zoom_in();    return
            if e.key() == Qt.Key_Minus:                self.zoom_out();   return
            if e.key() == Qt.Key_0:                    self.zoom_reset(); return

        if self._popup.esta_visible():
            if e.key() == Qt.Key_Escape:
                self._popup.ocultar(); return
            if e.key() in (Qt.Key_Tab, Qt.Key_Return):
                sel = self._popup.seleccion_actual()
                if sel: self._aplicar_completado(sel); return
            if e.key() == Qt.Key_Down:  self._popup.mover_abajo();  return
            if e.key() == Qt.Key_Up:    self._popup.mover_arriba(); return

        if e.key() == Qt.Key_Tab and not self._popup.esta_visible():
            self.insertPlainText('    '); return

        super().keyPressEvent(e)

        if e.key() not in (Qt.Key_Escape, Qt.Key_Return, Qt.Key_Enter,
                            Qt.Key_Up, Qt.Key_Down, Qt.Key_Left, Qt.Key_Right,
                            Qt.Key_Space, Qt.Key_Backspace, Qt.Key_Delete):
            self._actualizar_popup()
        elif e.key() in (Qt.Key_Space, Qt.Key_Backspace, Qt.Key_Delete):
            self._popup.ocultar()

    def focusOutEvent(self, e):
        self._popup.ocultar()
        super().focusOutEvent(e)

    def limpiar_resaltado(self):
        self._lineas_error.clear()
        self._lineas_advertencia.clear()
        self._margen.update()
        cursor = self.textCursor()
        cursor.select(QTextCursor.Document)
        fmt = QTextCharFormat()
        fmt.setUnderlineStyle(QTextCharFormat.NoUnderline)
        fmt.setBackground(QColor('transparent'))
        cursor.setCharFormat(fmt)

    def resaltar_error(self, linea):
        if linea <= 0: return
        self._lineas_error.add(linea)
        self._margen.update()
        self._aplicar_subrayado(linea, QColor(C_ERROR), QTextCharFormat.SpellCheckUnderline)

    def resaltar_advertencia(self, linea):
        if linea <= 0 or linea in self._lineas_error: return
        self._lineas_advertencia.add(linea)
        self._margen.update()
        self._aplicar_subrayado(linea, QColor(C_WARNING), QTextCharFormat.SpellCheckUnderline)

    def _aplicar_subrayado(self, linea, color, estilo):
        cursor = self.textCursor()
        cursor.movePosition(QTextCursor.Start)
        cursor.movePosition(QTextCursor.Down, QTextCursor.MoveAnchor, linea - 1)
        cursor.select(QTextCursor.LineUnderCursor)
        fmt = QTextCharFormat()
        fmt.setUnderlineColor(color)
        fmt.setUnderlineStyle(estilo)
        cursor.mergeCharFormat(fmt)

    def resaltar_linea(self, linea):
        if linea <= 0: return
        cursor = self.textCursor()
        cursor.movePosition(QTextCursor.Start)
        cursor.movePosition(QTextCursor.Down, QTextCursor.MoveAnchor, linea - 1)
        cursor.select(QTextCursor.LineUnderCursor)
        self.setTextCursor(cursor)
        self.ensureCursorVisible()
