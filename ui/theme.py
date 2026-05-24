BG      = '#0e0e0e'
PANEL   = '#161616'
PANEL2  = '#101010'
BORDE   = '#252525'
ACENTO  = '#f59e0b'
ACENTO2 = '#fbbf24'
ROJO    = '#ef4444'
VERDE   = '#22c55e'
AMARI   = '#eab308'
PURP    = '#a855f7'
NARAN   = '#f97316'
TEAL    = '#14b8a6'
AZUL    = '#60a5fa'
TEXTO   = '#d4d4d4'
TEXTO2  = '#ffffff'

FONT_UI   = "'Segoe UI','Inter','Helvetica Neue',Arial,sans-serif"
FONT_MONO = "'Cascadia Code','Fira Code','Consolas','Courier New',monospace"

QSS = f"""
QMainWindow, QWidget {{
    background: {BG};
    color: {TEXTO};
    font-family: {FONT_UI};
    font-size: 13px;
}}
QTabWidget::pane {{
    border: none;
    background: transparent;
}}
QTabWidget::tab-bar {{
    alignment: left;
}}
QTabBar {{
    background: transparent;
    border-bottom: 1px solid {BORDE};
}}
QTabBar::tab {{
    background: transparent;
    color: #555555;
    border: none;
    border-bottom: 2px solid transparent;
    padding: 9px 18px;
    font-size: 11px;
    font-weight: 600;
    letter-spacing: 0.4px;
    font-family: {FONT_UI};
}}
QTabBar::tab:selected {{
    color: {ACENTO};
    border-bottom: 2px solid {ACENTO};
    background: rgba(245,158,11,0.05);
}}
QTabBar::tab:hover:!selected {{
    color: #999999;
    background: rgba(255,255,255,0.03);
}}
QSplitter::handle {{
    background: {BORDE};
    width: 1px;
    height: 1px;
}}
QScrollBar:vertical {{
    background: transparent;
    width: 6px;
    border: none;
    margin: 2px 1px;
}}
QScrollBar::handle:vertical {{
    background: #333333;
    min-height: 24px;
    border-radius: 3px;
}}
QScrollBar::handle:vertical:hover {{
    background: #555555;
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar:horizontal {{
    background: transparent;
    height: 6px;
    border: none;
    margin: 1px 2px;
}}
QScrollBar::handle:horizontal {{
    background: #333333;
    min-width: 24px;
    border-radius: 3px;
}}
QScrollBar::handle:horizontal:hover {{ background: #555555; }}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width: 0; }}
QStatusBar {{
    background: {PANEL2};
    color: #555555;
    border-top: 1px solid {BORDE};
    font-size: 11px;
    padding: 2px 16px;
    font-family: {FONT_MONO};
}}
QToolTip {{
    background: {PANEL};
    color: {TEXTO};
    border: 1px solid {BORDE};
    padding: 5px 10px;
    font-size: 12px;
    border-radius: 6px;
}}
QComboBox {{
    background: {PANEL};
    color: {TEXTO};
    border: 1px solid {BORDE};
    border-radius: 6px;
    padding: 3px 10px;
    font-size: 11px;
    font-family: {FONT_UI};
}}
QComboBox::drop-down {{
    border: none;
    width: 20px;
}}
QComboBox QAbstractItemView {{
    background: {PANEL};
    color: {TEXTO};
    border: 1px solid {BORDE};
    selection-background-color: rgba(245,158,11,0.15);
    selection-color: {ACENTO};
    outline: none;
    border-radius: 6px;
}}
QLineEdit {{
    background: {PANEL};
    color: {TEXTO};
    border: 1px solid {BORDE};
    border-radius: 6px;
    padding: 4px 10px;
    font-size: 12px;
    font-family: {FONT_UI};
}}
QLineEdit:focus {{
    border: 1px solid rgba(245,158,11,0.5);
}}
QPushButton {{
    border-radius: 6px;
    font-family: {FONT_UI};
    font-size: 12px;
    font-weight: 600;
}}
"""

_KW  = '#00e5ff'
_BI  = '#a78bfa'
_STR = '#4ade80'
_NUM = '#fb923c'
_OP  = '#fbbf24'
_DEL = '#7dd3fc'
_ID  = '#d4d4d4'

def _bg(h, a='18'):
    r = int(h[1:3], 16); g = int(h[3:5], 16); b = int(h[5:7], 16)
    return f'#{r//a:02x}{g//a:02x}{b//a:02x}' if isinstance(a, int) else \
           f'#{r//int(a):02x}{g//int(a):02x}{b//int(a):02x}'

COLORES_NODO = {
    'PROGRAMA':       (_KW,  '#001a20'),
    'FUNCION':        (_KW,  '#001a20'),
    'CLASE':          (_KW,  '#001a20'),
    'SI':             (_KW,  '#001a20'),
    'RAMA_SI':        (_KW,  '#001520'),
    'RAMA_SINO_SI':   (_KW,  '#001520'),
    'RAMA_SINO':      (_KW,  '#001520'),
    'MIENTRAS':       (_KW,  '#001a20'),
    'PARA':           (_KW,  '#001a20'),
    'TRY':            (_KW,  '#001a20'),
    'CON':            (_KW,  '#001a20'),
    'RETORNO':        (_KW,  '#001520'),
    'IMPORTAR':       (_KW,  '#001520'),
    'IMPORTAR_DESDE': (_KW,  '#001520'),
    'GLOBAL':         (_KW,  '#001520'),
    'NONLOCAL':       (_KW,  '#001520'),
    'RAISE':          (_KW,  '#001520'),
    'ASSERT':         (_KW,  '#001520'),
    'LAMBDA':         (_KW,  '#001520'),
    'NOT':            (_KW,  '#001520'),
    'ASIGNACION':     (_OP,  '#1a1500'),
    'OPERACION':      (_OP,  '#1a1500'),
    'NEGACION':       (_OP,  '#1a1500'),
    'LLAMADA':        (_BI,  '#140d20'),
    'NUMERO':         (_NUM, '#1a0a00'),
    'CADENA':         (_STR, '#041a08'),
    'CONSTANTE':      (_BI,  '#140d20'),
    'IDENTIFICADOR':  (_ID,  '#111111'),
    'ACCESO':         (_ID,  '#111111'),
    'LISTA':          (_DEL, '#041420'),
    'DICCIONARIO':    (_DEL, '#041420'),
    'GRUPO_PARAMS':   (_DEL, '#041420'),
    'GRUPO_ARGS':     (_DEL, '#041420'),
    'GRUPO_KWARGS':   (_DEL, '#041420'),
    'GRUPO_LISTA':    (_DEL, '#041420'),
    'GRUPO_DICT':     (_DEL, '#041420'),
}

COLORES_TOKEN = {
    'PALABRA_CLAVE': '#00e5ff',
    'BUILTIN':       '#a78bfa',
    'CADENA':        '#4ade80',
    'NUMERO':        '#fb923c',
    'OPERADOR':      '#fbbf24',
    'SIMBOLO':       '#7dd3fc',
    'COMENTARIO':    '#64748b',
    'IDENTIFICADOR': '#d4d4d4',
    'INDENT':        '#444444',
    'DEDENT':        '#444444',
}

CATEGORIAS_TOKEN = {
    'NUMERO':        'Numero',
    'IDENTIFICADOR': 'Identificador',
    'PALABRA_CLAVE': 'Palabra clave',
    'BUILTIN':       'Builtin',
    'OPERADOR':      'Operador',
    'SIMBOLO':       'Delimitador',
    'CADENA':        'String',
    'COMENTARIO':    'Comentario',
    'INDENT':        'Estructura',
    'DEDENT':        'Estructura',
    'NUEVA_LINEA':   'Estructura',
}

TABLE_QSS = f"""
QTableWidget {{
    background-color: transparent;
    color: {TEXTO};
    gridline-color: transparent;
    border: none;
    selection-background-color: rgba(245,158,11,0.12);
    selection-color: {ACENTO};
    alternate-background-color: rgba(255,255,255,0.02);
    outline: none;
    font-family: {FONT_UI};
    font-size: 12px;
}}
QTableWidget::item {{
    padding: 6px 12px;
    color: {TEXTO};
    background-color: transparent;
    border: none;
    border-bottom: 1px solid rgba(255,255,255,0.03);
}}
QTableWidget::item:selected {{
    background-color: rgba(245,158,11,0.12);
    color: {ACENTO};
}}
QHeaderView::section {{
    background-color: rgba(0,0,0,0.3);
    color: #666666;
    border: none;
    border-bottom: 1px solid {BORDE};
    padding: 7px 12px;
    font-size: 10px;
    font-weight: 700;
    font-family: {FONT_UI};
    letter-spacing: 0.8px;
    text-transform: uppercase;
}}
QHeaderView::section:first {{ border-top-left-radius: 0px; }}
QHeaderView::section:last  {{ border-right: none; }}
QTableCornerButton::section {{
    background-color: rgba(0,0,0,0.3);
    border: none;
    border-right: 1px solid {BORDE};
    border-bottom: 1px solid {BORDE};
}}
"""

OUTPUT_QSS = f"""
QTextEdit {{
    background-color: #0a0a0a;
    color: #a6e22e;
    border: none;
    font-family: {FONT_MONO};
    font-size: 13px;
    padding: 12px 16px;
    selection-background-color: rgba(245,158,11,0.2);
    selection-color: {ACENTO};
}}
QScrollBar:vertical {{
    background: transparent;
    width: 6px;
    border: none;
    margin: 2px 1px;
}}
QScrollBar::handle:vertical {{
    background: #333333;
    min-height: 24px;
    border-radius: 3px;
}}
QScrollBar::handle:vertical:hover {{ background: #555555; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
"""
