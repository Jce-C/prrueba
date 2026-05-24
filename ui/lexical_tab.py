from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QTableWidget,
    QTableWidgetItem, QHeaderView, QAbstractItemView,
    QLineEdit, QComboBox, QPushButton, QFileDialog, QMessageBox,
)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QColor, QFont


from ui.theme import (
    ACENTO, ACENTO2, BG, BORDE, PANEL, PANEL2, TEXTO, TEXTO2,
    COLORES_TOKEN, CATEGORIAS_TOKEN, FONT_MONO, FONT_UI,
)


def _make_cat_pill(texto, color_hex):
    """Pequeña píldora de categoría para la columna CATEGORÍA de la tabla léxica."""
    try:
        r = int(color_hex[1:3], 16)
        g = int(color_hex[3:5], 16)
        b = int(color_hex[5:7], 16)
    except Exception:
        r, g, b = 80, 80, 80
    w = QWidget()
    w.setAttribute(Qt.WA_TranslucentBackground)
    lay = QHBoxLayout(w)
    lay.setContentsMargins(4, 2, 4, 2)
    lay.setAlignment(Qt.AlignCenter)
    lbl = QLabel(texto)
    lbl.setStyleSheet(
        f'color: {color_hex}; font-size: 10px; font-weight: 700;'
        f'font-family: Consolas; letter-spacing: 0.3px;'
        f'background: rgba({r},{g},{b},0.15);'
        f'border: 1px solid rgba({r},{g},{b},0.45);'
        f'border-radius: 8px; padding: 1px 8px;'
    )
    lay.addWidget(lbl)
    return w

_C = {
    'PALABRA_CLAVE': '#00e5ff',
    'BUILTIN':       '#a78bfa',
    'CADENA':        '#4ade80',
    'NUMERO':        '#fb923c',
    'OPERADOR':      '#fbbf24',
    'SIMBOLO':       '#7dd3fc',
    'IDENTIFICADOR': '#e8e8e8',
    'COMENTARIO':    '#64748b',
}

_ORDEN_STATS = [
    ('PALABRA_CLAVE', 'Palabras clave'),
    ('IDENTIFICADOR', 'Identificadores'),
    ('OPERADOR',      'Operadores'),
    ('SIMBOLO',       'Delimitadores'),
    ('NUMERO',        'Números'),
    ('CADENA',        'Cadenas'),
    ('BUILTIN',       'Builtins'),
    ('COMENTARIO',    'Comentarios'),
]


class TablaLexica(QWidget):
    """Pestaña léxica: chips de conteo por categoría, tabla de tokens con filtros y exportación Excel."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._toks   = []
        self._codigo = ''
        self._build()

    def _build(self):
        self.setAttribute(Qt.WA_TranslucentBackground)
        lo = QVBoxLayout(self)
        lo.setContentsMargins(0, 0, 0, 0)
        lo.setSpacing(0)

        bar = QWidget()
        bar.setFixedHeight(46)
        bar.setStyleSheet(
            f'background:rgba(14,14,14,0.95);'
            f'border-bottom:1px solid {BORDE};'
        )
        bl = QHBoxLayout(bar)
        bl.setContentsMargins(14, 0, 14, 0)
        bl.setSpacing(8)

        self.lbl = QLabel('0 tokens')
        self.lbl.setStyleSheet(
            f'color:#555555;font-weight:500;font-size:11px;'
            f'font-family:{FONT_UI};background:transparent;'
        )
        bl.addWidget(self.lbl)
        bl.addStretch()

        self.combo = QComboBox()
        self.combo.addItems([
            'Tokens', 'Palabra clave', 'Identificador', 'Numero',
            'String', 'Operador', 'Delimitador', 'Builtin',
            'Comentario', 'Estructura',
        ])
        self.combo.setFixedWidth(120)
        self.combo.setFixedHeight(28)
        self.combo.setStyleSheet(
            f'QComboBox{{background:rgba(255,255,255,0.04);color:{TEXTO};'
            f'border:1px solid {BORDE};border-radius:7px;padding:0 10px;'
            f'font-size:11px;font-family:{FONT_UI};}}'
            f'QComboBox::drop-down{{border:none;width:18px;}}'
            f'QComboBox QAbstractItemView{{background:#1a1a1a;color:{TEXTO};'
            f'border:1px solid {BORDE};selection-background-color:rgba(245,158,11,0.15);'
            f'selection-color:{ACENTO};outline:none;}}'
        )
        self.combo.currentIndexChanged.connect(self._filtrar)
        bl.addWidget(self.combo)

        self.search = QLineEdit()
        self.search.setPlaceholderText('Buscar...')
        self.search.setFixedWidth(200)
        self.search.setFixedHeight(28)
        self.search.setStyleSheet(
            f'QLineEdit{{background:rgba(255,255,255,0.04);color:{TEXTO};'
            f'border:1px solid {BORDE};border-radius:7px;'
            f'padding:0 12px;font-size:11px;font-family:{FONT_UI};}}'
            f'QLineEdit:focus{{border:1px solid rgba(245,158,11,0.4);}}'
            f'QLineEdit::placeholder{{color:#3a3a3a;}}'
        )
        self.search.textChanged.connect(self._filtrar)
        bl.addWidget(self.search)

        bx = QPushButton('✕')
        bx.setFixedSize(28, 28)
        bx.setCursor(Qt.PointingHandCursor)
        bx.setStyleSheet(
            f'QPushButton{{background:rgba(255,255,255,0.04);color:#555555;'
            f'border:1px solid {BORDE};border-radius:7px;font-size:11px;}}'
            f'QPushButton:hover{{color:{ACENTO};border-color:rgba(245,158,11,0.3);}}'
        )
        bx.clicked.connect(self._clear_filters)
        bl.addWidget(bx)

        btn_xls = QPushButton('Excel')
        btn_xls.setFixedHeight(28)
        btn_xls.setFixedWidth(70)
        btn_xls.setCursor(Qt.PointingHandCursor)
        btn_xls.setStyleSheet(
            f'QPushButton{{background:{ACENTO};color:#111111;'
            f'border:none;border-radius:7px;'
            f'font-size:11px;font-weight:700;padding:0 10px;}}'
            f'QPushButton:hover{{background:{ACENTO2};}}'
        )
        btn_xls.clicked.connect(self._exportar_excel)
        bl.addWidget(btn_xls)
        lo.addWidget(bar)

        self.stats_bar = QWidget()
        self.stats_bar.setFixedHeight(30)
        self.stats_bar.setStyleSheet(
            f'background:rgba(10,10,10,0.95);border-bottom:1px solid {BORDE};'
        )
        self.stats_lay = QHBoxLayout(self.stats_bar)
        self.stats_lay.setContentsMargins(14, 0, 14, 0)
        self.stats_lay.setSpacing(5)
        self.stats_lay.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)

        lbl_cat = QLabel('Tipos:')
        lbl_cat.setStyleSheet(
            f'color:#363636;font-size:9px;font-family:{FONT_UI};'
            f'font-weight:600;letter-spacing:0.5px;background:transparent;'
        )
        self.stats_lay.addWidget(lbl_cat)

        self._chips = {}
        for tipo, nombre_corto in _ORDEN_STATS:
            color = _C.get(tipo, TEXTO)
            chip = QWidget()
            chip.setFixedHeight(20)
            chip.setStyleSheet(
                f'background:rgba(255,255,255,0.02);'
                f'border:1px solid rgba(255,255,255,0.06);'
                f'border-radius:4px;'
            )
            chip_l = QHBoxLayout(chip)
            chip_l.setContentsMargins(6, 0, 6, 0)
            chip_l.setSpacing(3)

            dot = QLabel('●')
            dot.setStyleSheet(f'color:{color};font-size:7px;background:transparent;border:none;')
            cnt = QLabel('0')
            cnt.setStyleSheet(
                f'color:{color};font-size:10px;font-family:{FONT_MONO};'
                f'font-weight:700;background:transparent;border:none;'
            )
            nm = QLabel(nombre_corto)
            nm.setStyleSheet(
                f'color:#3a3a3a;font-size:9px;font-family:{FONT_UI};'
                f'background:transparent;border:none;'
            )
            chip_l.addWidget(dot)
            chip_l.addWidget(cnt)
            chip_l.addWidget(nm)
            self._chips[tipo] = cnt
            self.stats_lay.addWidget(chip)

        self.stats_lay.addStretch()
        lo.addWidget(self.stats_bar)

        self.tabla = QTableWidget()
        self.tabla.setColumnCount(4)
        self.tabla.setHorizontalHeaderLabels(['TIPO', 'VALOR', 'LÍNEA', 'CATEGORÍA'])

        hdr = self.tabla.horizontalHeader()
        hdr.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        hdr.setSectionResizeMode(1, QHeaderView.Stretch)
        hdr.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        hdr.setSectionResizeMode(3, QHeaderView.Interactive)
        self.tabla.setColumnWidth(3, 170)

        self.tabla.verticalHeader().setVisible(False)
        self.tabla.verticalHeader().setDefaultSectionSize(26)
        self.tabla.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.tabla.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.tabla.setAlternatingRowColors(True)
        self.tabla.setShowGrid(False)
        self.tabla.setContentsMargins(0, 0, 0, 0)
        self.tabla.setStyleSheet(
            f'QTableWidget{{background:transparent;'
            f'alternate-background-color:rgba(255,255,255,0.015);'
            f'color:{TEXTO};border:none;gridline-color:transparent;'
            f'font-size:12px;font-family:{FONT_MONO};margin:0;padding:0;}}'
            f'QHeaderView::section{{background:rgba(0,0,0,0.4);color:#484848;'
            f'border:none;border-bottom:1px solid {BORDE};'
            f'padding:5px 10px;font-weight:700;font-size:10px;'
            f'font-family:{FONT_UI};letter-spacing:0.8px;}}'
            f'QTableWidget::item{{padding:0 10px;border:none;'
            f'border-bottom:1px solid rgba(255,255,255,0.02);}}'
            f'QTableWidget::item:selected{{'
            f'background-color:rgba(245,158,11,0.1);color:{ACENTO};}}'
        )
        lo.addWidget(self.tabla)

    def _clear_filters(self):
        self.search.blockSignals(True)
        self.combo.blockSignals(True)
        self.search.clear()
        self.combo.setCurrentIndex(0)
        self.search.blockSignals(False)
        self.combo.blockSignals(False)
        self._filtrar()

    def _filtrar(self):
        texto = self.search.text().lower()
        cat   = self.combo.currentText()
        fnt   = QFont('Consolas', 10)

        vis = [
            t for t in self._toks
            if t[0] not in ('NUEVA_LINEA', 'INDENT', 'DEDENT')
            and (not texto or texto in t[1].lower() or texto in t[0].lower())
            and (cat in ('Todas', 'Tokens') or CATEGORIAS_TOKEN.get(t[0], 'Identificador') == cat)
        ]

        self.tabla.setRowCount(0)
        self.tabla.setRowCount(len(vis))

        for i, (tipo, valor, linea) in enumerate(vis):
            clr     = QColor(_C.get(tipo, TEXTO))
            clr_hex = _C.get(tipo, TEXTO)
            vd      = valor[:80] + '...' if len(valor) > 80 else valor
            cat     = CATEGORIAS_TOKEN.get(tipo, 'Identificador')

            plain_items = [
                (0, QTableWidgetItem(tipo)),
                (1, QTableWidgetItem(vd)),
                (2, QTableWidgetItem(str(linea))),
            ]
            for ci, item in plain_items:
                item.setForeground(clr)
                item.setFont(fnt)
                item.setTextAlignment(Qt.AlignVCenter | Qt.AlignCenter)
                self.tabla.setItem(i, ci, item)

            self.tabla.setCellWidget(i, 3, _make_cat_pill(cat, clr_hex))
            self.tabla.setRowHeight(i, 26)

        total = sum(1 for t in self._toks if t[0] not in ('NUEVA_LINEA', 'INDENT', 'DEDENT'))
        shown = len(vis)
        self.lbl.setText(f'{shown} / {total} tokens' if shown != total else f'{total} tokens')

        conteos = {}
        for tipo, _, _ in [t for t in self._toks if t[0] not in ('NUEVA_LINEA', 'INDENT', 'DEDENT')]:
            conteos[tipo] = conteos.get(tipo, 0) + 1
        for tipo, lbl_cnt in self._chips.items():
            lbl_cnt.setText(str(conteos.get(tipo, 0)))

    def limpiar(self):
        self._toks = []
        self.tabla.setRowCount(0)
        self.lbl.setText('0 tokens')
        for lbl in self._chips.values():
            lbl.setText('0')
        self.tabla.scrollToTop()

    def actualizar(self, tokens, codigo=''):
        self._toks   = tokens
        self._codigo = codigo
        self._clear_filters()

    def _exportar_excel(self):
        """Exporta tokens a Excel (.xlsx) con dos hojas: tabla de tokens y código fuente."""
        if not self._toks:
            QMessageBox.information(self, 'Sin datos', 'No hay tokens para exportar.')
            return
        ruta, _ = QFileDialog.getSaveFileName(
            self, 'Exportar tabla lexica', 'tokens_lexicos.xlsx', 'Excel (*.xlsx)')
        if not ruta:
            return
        try:
            import openpyxl
            from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = 'Tokens Lexicos'

            encabezados = ['TIPO', 'VALOR', 'LÍNEA', 'CATEGORÍA']
            for ci, enc in enumerate(encabezados, 1):
                c = ws.cell(row=1, column=ci, value=enc)
                c.font = Font(bold=True, color='f59e0b', name='Consolas', size=11)
                c.fill = PatternFill('solid', fgColor='1c1c1c')
                c.alignment = Alignment(horizontal='center', vertical='center')
                c.border = Border(bottom=Side(style='thin', color='2e2e2e'))
            ws.row_dimensions[1].height = 22
            ws.column_dimensions['A'].width = 22
            ws.column_dimensions['B'].width = 32
            ws.column_dimensions['C'].width = 10
            ws.column_dimensions['D'].width = 18

            toks_vis = [t for t in self._toks if t[0] not in ('NUEVA_LINEA', 'INDENT', 'DEDENT')]
            MAPA_COLOR = {
                'NUMERO': 'fb923c', 'IDENTIFICADOR': 'e8e8e8', 'PALABRA_CLAVE': '00e5ff',
                'BUILTIN': 'a78bfa', 'OPERADOR': 'fbbf24', 'SIMBOLO': '7dd3fc',
                'CADENA': '4ade80', 'COMENTARIO': '64748b',
            }

            for ri, (tipo, valor, linea) in enumerate(toks_vis, 2):
                hex_col = MAPA_COLOR.get(tipo, 'e8e8e8')
                fnt  = Font(color=hex_col, name='Consolas', size=10)
                fnt2 = Font(color='8b949e', name='Consolas', size=10)
                fill = PatternFill('solid', fgColor='111111' if ri % 2 == 0 else '1c1c1c')
                aln_c = Alignment(horizontal='center', vertical='center')
                aln_l = Alignment(horizontal='left',   vertical='center')

                def cel(col, val, f=fnt, al=aln_c):
                    c = ws.cell(row=ri, column=col, value=val)
                    c.font = f; c.fill = fill; c.alignment = al; return c

                cel(1, tipo); cel(2, valor[:120], f=fnt, al=aln_l)
                cel(3, linea, f=fnt2); cel(4, CATEGORIAS_TOKEN.get(tipo, 'Identificador'), f=fnt2)
                ws.row_dimensions[ri].height = 18

            ws2 = wb.create_sheet('Codigo Fuente')
            ws2.column_dimensions['A'].width = 8
            ws2.column_dimensions['B'].width = 70
            ws2.column_dimensions['C'].width = 55
            for ci, enc in enumerate(['LÍNEA', 'CÓDIGO FUENTE', 'TOKENS EN ESTA LÍNEA'], 1):
                c = ws2.cell(row=1, column=ci, value=enc)
                c.font = Font(bold=True, color='00e5ff', name='Consolas', size=11)
                c.fill = PatternFill('solid', fgColor='1c1c1c')
                c.alignment = Alignment(horizontal='center', vertical='center')
            ws2.row_dimensions[1].height = 22

            from collections import defaultdict
            toks_por_linea = defaultdict(list)
            for tipo, valor, linea in toks_vis:
                toks_por_linea[linea].append(f'{tipo}({valor})')

            lineas_codigo = self._codigo.split('\n') if self._codigo else []
            for i, linea_txt in enumerate(lineas_codigo, 1):
                ri2   = i + 1
                fill2 = PatternFill('solid', fgColor='111111' if i % 2 == 0 else '1c1c1c')
                c = ws2.cell(row=ri2, column=1, value=i)
                c.font = Font(color='484f58', name='Consolas', size=10); c.fill = fill2
                c.alignment = Alignment(horizontal='center', vertical='top')
                c = ws2.cell(row=ri2, column=2, value=linea_txt)
                c.font = Font(color='e8e8e8', name='Consolas', size=10); c.fill = fill2
                c.alignment = Alignment(horizontal='left', vertical='top', wrap_text=False)
                resumen = '  ·  '.join(toks_por_linea.get(i, []))
                c = ws2.cell(row=ri2, column=3, value=resumen)
                c.font = Font(color='8b949e', name='Consolas', size=9); c.fill = fill2
                c.alignment = Alignment(horizontal='left', vertical='top', wrap_text=True)
                ws2.row_dimensions[ri2].height = 16

            wb.save(ruta)
            QMessageBox.information(self, 'Exportado',
                f'Excel exportado:\n{ruta}\n\n• {len(toks_vis)} tokens\n• {len(lineas_codigo)} líneas de código')

        except ImportError:
            QMessageBox.critical(self, 'Dependencia faltante',
                'Se necesita openpyxl.\n\nInstálalo con:\n  pip install openpyxl')
