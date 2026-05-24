from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QScrollArea,
    QFrame, QGridLayout,
)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QColor, QFont

from ui.theme import BG, PANEL, PANEL2, BORDE, ACENTO, TEXTO, TEXTO2

C_KW   = '#00e5ff'
C_BI   = '#a78bfa'
C_STR  = '#4ade80'
C_NUM  = '#fb923c'
C_OP   = '#fbbf24'
C_DEL  = '#7dd3fc'
C_COM  = '#64748b'
C_ID   = '#e8e8e8'


def _sep():
    l = QFrame()
    l.setFrameShape(QFrame.HLine)
    l.setStyleSheet(f'color:{BORDE};background:{BORDE};border:none;max-height:1px;')
    return l


def _titulo(texto, color=None):
    lbl = QLabel(texto)
    lbl.setStyleSheet(
        f'color:{color or ACENTO};font-size:13px;font-weight:800;'
        f'letter-spacing:2px;font-family:Consolas;'
        f'border-left:3px solid {color or ACENTO};padding-left:10px;margin-top:6px;'
    )
    return lbl


def _parrafo(texto):
    lbl = QLabel(texto)
    lbl.setWordWrap(True)
    lbl.setStyleSheet(f'color:{TEXTO};font-size:11px;font-family:"Segoe UI",Arial;line-height:1.6;padding:2px 0;')
    return lbl


def _hex_to_rgb(h):
    h = h.lstrip('#')
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return f'{r},{g},{b}'


def _chip(texto, color):
    w = QWidget()
    w.setFixedHeight(26)
    w.setStyleSheet(f'background:rgba({_hex_to_rgb(color)},0.12);border:1px solid {color};border-radius:4px;')
    lay = QHBoxLayout(w)
    lay.setContentsMargins(8, 0, 8, 0)
    lbl = QLabel(texto)
    lbl.setStyleSheet(f'color:{color};font-size:10px;font-weight:700;font-family:Consolas;background:transparent;border:none;')
    lay.addWidget(lbl)
    return w


def _tarjeta_token(tipo, color, categoria, ejemplos, descripcion):
    card = QWidget()
    card.setStyleSheet(f'background:{PANEL};border:1px solid {BORDE};border-radius:6px;border-left:3px solid {color};')
    lay = QVBoxLayout(card)
    lay.setContentsMargins(12, 10, 12, 10)
    lay.setSpacing(4)

    top = QHBoxLayout()
    t_lbl = QLabel(tipo)
    t_lbl.setStyleSheet(f'color:{color};font-size:12px;font-weight:800;font-family:Consolas;background:transparent;border:none;')
    cat_lbl = QLabel(categoria)
    cat_lbl.setStyleSheet(f'color:{TEXTO2};font-size:10px;font-family:"Segoe UI";background:transparent;border:none;')
    top.addWidget(t_lbl); top.addStretch(); top.addWidget(cat_lbl)
    lay.addLayout(top)

    d_lbl = QLabel(descripcion)
    d_lbl.setWordWrap(True)
    d_lbl.setStyleSheet(f'color:{TEXTO2};font-size:10px;font-family:"Segoe UI";background:transparent;border:none;')
    lay.addWidget(d_lbl)

    ej_lbl = QLabel(f'Ej: {ejemplos}')
    ej_lbl.setStyleSheet(f'color:{color};font-size:10px;font-family:Consolas;background:transparent;border:none;opacity:0.8;')
    lay.addWidget(ej_lbl)
    return card


def _tarjeta_nodo(tipo, color, bg_color, descripcion):
    card = QWidget()
    card.setStyleSheet(f'background:{PANEL};border:1px solid {BORDE};border-radius:6px;border-left:3px solid {color};')
    lay = QHBoxLayout(card)
    lay.setContentsMargins(10, 8, 10, 8)
    lay.setSpacing(10)

    nodo_lbl = QLabel(tipo)
    nodo_lbl.setFixedWidth(120)
    nodo_lbl.setAlignment(Qt.AlignCenter)
    nodo_lbl.setStyleSheet(
        f'background:{bg_color};color:{color};border:1px solid {color};border-radius:4px;'
        f'font-family:Consolas;font-size:9px;font-weight:700;padding:4px 6px;'
    )
    lay.addWidget(nodo_lbl)

    desc_lbl = QLabel(descripcion)
    desc_lbl.setWordWrap(True)
    desc_lbl.setStyleSheet(f'color:{TEXTO};font-size:10px;font-family:"Segoe UI";background:transparent;border:none;')
    lay.addWidget(desc_lbl)
    return card


class PanelInfo(QWidget):
    """Pestaña de referencia teórica estática del compilador."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self._build()

    def _build(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet(
            f'QScrollArea{{background:transparent;border:none;}}'
            f'QScrollBar:vertical{{background:{PANEL2};width:6px;border:none;}}'
            f'QScrollBar::handle:vertical{{background:{BORDE};border-radius:3px;min-height:20px;}}'
            f'QScrollBar::handle:vertical:hover{{background:{ACENTO};}}'
            f'QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical{{height:0;}}'
        )

        contenido = QWidget()
        contenido.setStyleSheet('background:transparent;')
        lay = QVBoxLayout(contenido)
        lay.setContentsMargins(24, 20, 24, 30)
        lay.setSpacing(14)

        hdr = QWidget()
        hdr.setStyleSheet(f'background:{PANEL};border:1px solid {BORDE};border-bottom:3px solid {ACENTO};border-radius:6px;')
        hdr_l = QVBoxLayout(hdr)
        hdr_l.setContentsMargins(20, 14, 20, 14)
        hdr_l.setSpacing(4)
        t = QLabel('REFERENCIA DEL COMPILADOR')
        t.setStyleSheet(f'color:{ACENTO};font-size:14px;font-weight:800;letter-spacing:3px;font-family:Consolas;')
        s = QLabel('Análisis Léxico y Sintáctico de código Python  ·  Universidad de La Guajira')
        s.setStyleSheet(f'color:{TEXTO2};font-size:11px;font-family:"Segoe UI";')
        hdr_l.addWidget(t); hdr_l.addWidget(s)
        lay.addWidget(hdr)

        lay.addWidget(_titulo('FASES DEL COMPILADOR'))
        fases_w = QWidget()
        fases_lay = QHBoxLayout(fases_w)
        fases_lay.setContentsMargins(0, 0, 0, 0)
        fases_lay.setSpacing(10)

        for num, nombre, color, desc in [
            ('01', 'ANÁLISIS LÉXICO', '#00e5ff',
             'Convierte el código fuente (texto) en una secuencia de tokens. '
             'Cada token es la unidad mínima del lenguaje: una palabra clave, '
             'un número, un operador, etc. Se ignoran espacios y comentarios estructurales.'),
            ('02', 'ANÁLISIS SINTÁCTICO', '#4ade80',
             'Toma la lista de tokens y verifica que su estructura sea gramaticalmente '
             'correcta según las reglas del lenguaje Python. Produce el Árbol Sintáctico '
             'Abstracto (AST) que representa la jerarquía del programa.'),
            ('03', 'ANÁLISIS SEMÁNTICO', '#fbbf24',
             'Verifica que el programa tenga sentido lógico: que las variables estén '
             'declaradas antes de usarse, que los tipos sean compatibles en las operaciones '
             'y que las funciones existan antes de llamarse.'),
            ('04', 'GENERACIÓN DE CÓDIGO', '#a78bfa',
             'Recorre el AST y produce código intermedio (basado en pila, TAC o de máquina). '
             'Esta representación es independiente de la arquitectura y facilita la optimización '
             'y la posterior traducción a código objeto.'),
            ('05', 'OPTIMIZACIÓN', '#f59e0b',
             'Aplica la técnica Peephole sobre el código intermedio: constant folding, '
             'dead code elimination, dead GOTO, redundant load-store y double negation. '
             'Reduce el número de instrucciones sin cambiar el resultado del programa.'),
            ('06', 'CÓDIGO OBJETO', '#fb923c',
             'Traduce el código de pila optimizado a ensamblador x86 (estilo NASM educativo). '
             'Genera secciones .data (variables globales) y .text (instrucciones de la CPU) '
             'listas para ser procesadas por un ensamblador real.'),
        ]:
            card = QWidget()
            card.setStyleSheet(f'background:{PANEL};border:1px solid {BORDE};border-top:3px solid {color};border-radius:6px;')
            cl = QVBoxLayout(card)
            cl.setContentsMargins(14, 12, 14, 12)
            cl.setSpacing(6)
            n_lbl = QLabel(num)
            n_lbl.setStyleSheet(f'color:{color};font-size:22px;font-weight:800;font-family:Consolas;background:transparent;border:none;')
            nm_lbl = QLabel(nombre)
            nm_lbl.setStyleSheet(f'color:{color};font-size:11px;font-weight:700;letter-spacing:1px;font-family:Consolas;background:transparent;border:none;')
            d_lbl = QLabel(desc)
            d_lbl.setWordWrap(True)
            d_lbl.setStyleSheet(f'color:{TEXTO2};font-size:10px;font-family:"Segoe UI";background:transparent;border:none;')
            cl.addWidget(n_lbl); cl.addWidget(nm_lbl); cl.addWidget(d_lbl)
            fases_lay.addWidget(card)

        lay.addWidget(fases_w)
        lay.addWidget(_sep())

        lay.addWidget(_titulo('CATEGORÍAS DE TOKENS'))
        lay.addWidget(_parrafo('El analizador léxico clasifica cada fragmento del código en una de estas categorías. Los colores en el editor y en la tabla siempre coinciden.'))

        grid = QWidget()
        g_lay = QGridLayout(grid)
        g_lay.setContentsMargins(0, 0, 0, 0)
        g_lay.setSpacing(8)

        tokens_info = [
            ('PALABRA_CLAVE', C_KW, 'Estructura',
             'if · else · def · for · while · return · class · import · try · with',
             'Palabras reservadas del lenguaje Python. No pueden usarse como nombres de variables.'),
            ('BUILTIN', C_BI, 'Función/Tipo',
             'print · len · range · int · str · list · Exception · type',
             'Identificadores predefinidos por Python. Funciones y tipos disponibles sin importar.'),
            ('CADENA', C_STR, 'Literal',
             '"hola" · \'mundo\' · """texto\nmultilinea"""',
             'Secuencias de caracteres delimitadas por comillas simples o dobles.'),
            ('NUMERO', C_NUM, 'Literal',
             '42 · 3.14 · 0xFF · 0b1010 · 1.5e-3',
             'Literales numéricos: enteros, decimales, hexadecimales, binarios, científicos.'),
            ('OPERADOR', C_OP, 'Operación',
             '+ · - · * · / · == · != · <= · >= · and · or · not',
             'Símbolos que representan operaciones aritméticas, relacionales o lógicas.'),
            ('SIMBOLO', C_DEL, 'Delimitador',
             '( ) [ ] { } : , . ;',
             'Caracteres que delimitan estructuras: paréntesis, corchetes, llaves, dos puntos.'),
            ('IDENTIFICADOR', C_ID, 'Nombre',
             'nombre · saldo · calcular · MiClase · _privado',
             'Nombres definidos por el programador: variables, funciones, clases, parámetros.'),
            ('COMENTARIO', C_COM, 'Documentación',
             '# Este es un comentario  · # TODO: implementar',
             'Texto ignorado por el compilador. Sirve para documentar el código fuente.'),
        ]

        for i, (tipo, color, cat, ej, desc) in enumerate(tokens_info):
            g_lay.addWidget(_tarjeta_token(tipo, color, cat, ej, desc), i // 2, i % 2)

        lay.addWidget(grid)
        lay.addWidget(_sep())

        lay.addWidget(_titulo('NODOS DEL ÁRBOL SINTÁCTICO (AST)'))
        lay.addWidget(_parrafo(
            'El árbol sintáctico abstracto representa la estructura jerárquica del programa. '
            'Haz clic sobre cualquier nodo del árbol para resaltar su línea en el editor.'
        ))

        CK = '#00e5ff'; CO = '#fbbf24'; CB = '#a78bfa'
        CS = '#4ade80'; CN = '#fb923c'; CD = '#7dd3fc'; CI = '#e8e8e8'

        nodos_info = [
            ('PROGRAMA',      CK, '#001a20', 'Nodo raíz. Contiene todas las sentencias del nivel superior del archivo.'),
            ('FUNCION',       CK, '#001a20', 'Definición de función con def. Incluye nombre, parámetros y cuerpo.'),
            ('CLASE',         CK, '#001a20', 'Definición de clase con class. Puede tener herencia y métodos.'),
            ('RAMA_SI',       CK, '#001520', 'Rama if de un condicional. Contiene la condición y el bloque verdadero.'),
            ('RAMA_SINO_SI',  CK, '#001520', 'Rama elif. Condición alternativa si la anterior fue falsa.'),
            ('RAMA_SINO',     CK, '#001520', 'Rama else. Bloque que se ejecuta si todas las condiciones anteriores fueron falsas.'),
            ('PARA',          CK, '#001a20', 'Bucle for. Itera sobre una secuencia con una variable de control.'),
            ('MIENTRAS',      CK, '#001a20', 'Bucle while. Repite mientras una condición sea verdadera.'),
            ('ASIGNACION',    CO, '#1a1500', 'Asignación de valor. Puede ser =, +=, -=, *=, /= u otro operador compuesto.'),
            ('LLAMADA',       CB, '#140d20', 'Llamada a función o método. Incluye el nombre y la lista de argumentos.'),
            ('OPERACION',     CO, '#1a1500', 'Expresión binaria: suma, resta, comparación, operación lógica, etc.'),
            ('RETORNO',       CK, '#001520', 'Sentencia return. Devuelve un valor desde una función.'),
            ('IMPORTAR',      CK, '#001520', 'Sentencia import. Carga un módulo completo al espacio de nombres.'),
            ('IMPORTAR_DESDE', CK, '#001520', 'Sentencia from ... import. Importa nombres específicos de un módulo.'),
            ('TRY',           CK, '#001a20', 'Bloque try/except. Captura y maneja excepciones en tiempo de ejecución.'),
            ('GRUPO_PARAMS',  CD, '#041420', 'Nodo virtual que agrupa los parámetros de una función definida.'),
            ('GRUPO_ARGS',    CD, '#041420', 'Nodo virtual que agrupa los argumentos de una llamada a función.'),
            ('ACCESO',        CI, '#111111', 'Acceso a atributo: self.nombre, objeto.método, módulo.función.'),
        ]

        nodos_grid = QWidget()
        ng_lay = QGridLayout(nodos_grid)
        ng_lay.setContentsMargins(0, 0, 0, 0)
        ng_lay.setSpacing(6)
        for i, (tipo, color, bg, desc) in enumerate(nodos_info):
            ng_lay.addWidget(_tarjeta_nodo(tipo, color, bg, desc), i // 2, i % 2)
        lay.addWidget(nodos_grid)
        lay.addWidget(_sep())

        lay.addWidget(_titulo('PALABRAS CLAVE DE PYTHON', C_KW))
        lay.addWidget(_parrafo('Python 3 tiene 35 palabras clave reservadas. No pueden usarse como identificadores. El compilador las clasifica como PALABRA_CLAVE.'))

        grupos = {
            'Control de flujo': ['if', 'elif', 'else', 'for', 'while', 'break', 'continue', 'pass'],
            'Funciones/Clases': ['def', 'class', 'return', 'yield', 'lambda'],
            'Excepciones':      ['try', 'except', 'finally', 'raise', 'assert'],
            'Módulos':          ['import', 'from', 'as'],
            'Operadores':       ['and', 'or', 'not', 'in', 'is'],
            'Otros':            ['True', 'False', 'None', 'global', 'nonlocal', 'del', 'with', 'async', 'await'],
        }
        colores_grupos = ['#00e5ff', '#4ade80', '#f87171', '#c084fc', '#fbbf24', '#94a3b8']

        kw_outer = QWidget()
        kw_outer_lay = QVBoxLayout(kw_outer)
        kw_outer_lay.setContentsMargins(0, 0, 0, 0)
        kw_outer_lay.setSpacing(8)

        for (grupo, palabras), color in zip(grupos.items(), colores_grupos):
            fila_w = QWidget()
            fila_l = QHBoxLayout(fila_w)
            fila_l.setContentsMargins(0, 0, 0, 0)
            fila_l.setSpacing(6)
            fila_l.setAlignment(Qt.AlignLeft)
            g_lbl = QLabel(f'{grupo}:')
            g_lbl.setFixedWidth(130)
            g_lbl.setStyleSheet(f'color:{TEXTO2};font-size:10px;font-family:"Segoe UI";font-weight:600;background:transparent;border:none;')
            fila_l.addWidget(g_lbl)
            for kw in palabras:
                fila_l.addWidget(_chip(kw, color))
            fila_l.addStretch()
            kw_outer_lay.addWidget(fila_w)

        lay.addWidget(kw_outer)
        lay.addWidget(_sep())

        lay.addWidget(_titulo('INDENTACIÓN Y BLOQUES', '#fbbf24'))
        lay.addWidget(_parrafo(
            'Python usa indentación (espacios) para delimitar bloques de código en lugar de llaves { }. '
            'El analizador léxico genera tokens sintéticos INDENT y DEDENT al detectar cambios de nivel.'
        ))

        ind_w = QWidget()
        ind_w.setStyleSheet(f'background:{PANEL};border:1px solid {BORDE};border-radius:6px;border-left:3px solid #fbbf24;')
        ind_l = QVBoxLayout(ind_w)
        ind_l.setContentsMargins(16, 12, 16, 12)
        ind_l.setSpacing(2)
        for linea, color in [
            ('def calcular(x):',     C_KW),
            ('    INDENT →',         '#fbbf24'),
            ('    resultado = x * 2', C_ID),
            ('    return resultado',  C_KW),
            ('    DEDENT ←',         '#fbbf24'),
            ('z = calcular(5)',      C_ID),
        ]:
            l = QLabel(linea)
            l.setStyleSheet(f'color:{color};font-family:Consolas;font-size:11px;background:transparent;border:none;')
            ind_l.addWidget(l)
        lay.addWidget(ind_w)
        lay.addWidget(_sep())

        lay.addWidget(_titulo('RECUPERACIÓN DE ERRORES', '#f87171'))
        lay.addWidget(_parrafo(
            'El compilador implementa recuperación de errores en modo pánico (panic mode). '
            'Cuando se detecta un error sintáctico, el analizador descarta tokens hasta encontrar '
            'un símbolo de sincronización (nueva línea, dos puntos o fin de bloque) y continúa '
            'el análisis. Esto permite reportar múltiples errores en una sola pasada.'
        ))
        rec_w = QWidget()
        rec_w.setStyleSheet(f'background:{PANEL};border:1px solid {BORDE};border-radius:6px;border-left:3px solid #f87171;')
        rec_l = QVBoxLayout(rec_w)
        rec_l.setContentsMargins(16, 12, 16, 12)
        rec_l.setSpacing(6)
        for label, desc, color in [
            ('Léxico',     'Omite caracteres ilegales y continúa tokenizando',       '#00e5ff'),
            ('Sintáctico', 'Modo pánico: descarta tokens hasta símbolo de sincronía','#4ade80'),
            ('Semántico',  'Registra el error y continúa verificando el resto',       '#fbbf24'),
        ]:
            row_w = QWidget()
            row_w.setStyleSheet('background:transparent;border:none;')
            row_l = QHBoxLayout(row_w)
            row_l.setContentsMargins(0, 0, 0, 0)
            row_l.setSpacing(10)
            lbl_fase = QLabel(label)
            lbl_fase.setFixedWidth(88)
            lbl_fase.setStyleSheet(f'color:{color};font-size:11px;font-weight:700;font-family:Consolas;background:transparent;border:none;')
            lbl_desc = QLabel(desc)
            lbl_desc.setStyleSheet(f'color:{TEXTO};font-size:10px;font-family:"Segoe UI";background:transparent;border:none;')
            row_l.addWidget(lbl_fase)
            row_l.addWidget(lbl_desc)
            row_l.addStretch()
            rec_l.addWidget(row_w)
        lay.addWidget(rec_w)
        lay.addWidget(_sep())

        lay.addWidget(_titulo('TECNOLOGÍAS UTILIZADAS', '#a78bfa'))
        lay.addWidget(_parrafo(
            'El compilador está construido íntegramente en Python 3. No usa generadores '
            'automáticos como PLY o ANTLR: el lexer y el parser son implementaciones propias '
            '(hand-written) para fines educativos.'
        ))
        tec_w = QWidget()
        tec_lay = QHBoxLayout(tec_w)
        tec_lay.setContentsMargins(0, 0, 0, 0)
        tec_lay.setSpacing(10)
        for nombre, color, desc in [
            ('Python 3',   '#fbbf24', 'Lenguaje base de toda la implementación'),
            ('PyQt5',      '#00e5ff', 'Interfaz gráfica de escritorio multiplataforma'),
            ('Lexer propio','#4ade80','Tokenizador manual sin generadores externos'),
            ('Parser LL(1)','#a78bfa','Analizador sintáctico descendente recursivo'),
            ('openpyxl',   '#fb923c', 'Exportación de la tabla léxica a Excel .xlsx'),
        ]:
            c = QWidget()
            c.setStyleSheet(f'background:{PANEL};border:1px solid {BORDE};border-top:2px solid {color};border-radius:6px;')
            cl = QVBoxLayout(c)
            cl.setContentsMargins(12, 10, 12, 10)
            cl.setSpacing(4)
            n = QLabel(nombre)
            n.setStyleSheet(f'color:{color};font-size:11px;font-weight:700;font-family:Consolas;background:transparent;border:none;')
            d = QLabel(desc)
            d.setWordWrap(True)
            d.setStyleSheet(f'color:{TEXTO2};font-size:10px;font-family:"Segoe UI";background:transparent;border:none;')
            cl.addWidget(n); cl.addWidget(d)
            tec_lay.addWidget(c)
        lay.addWidget(tec_w)
        lay.addWidget(_sep())

        lay.addWidget(_titulo('PIPELINE DE COMPILACIÓN', '#4ade80'))
        lay.addWidget(_parrafo(
            'El código fuente Python atraviesa las siguientes etapas en orden. '
            'Cada etapa alimenta a la siguiente; si una fase falla, las posteriores no se ejecutan.'
        ))
        pipe_w = QWidget()
        pipe_l = QHBoxLayout(pipe_w)
        pipe_l.setContentsMargins(0, 0, 0, 0)
        pipe_l.setSpacing(0)
        etapas = [
            ('01\nLéxico',      '#00e5ff', 'Texto → Tokens'),
            ('02\nSintáctico',  '#4ade80', 'Tokens → AST'),
            ('03\nSemántico',   '#fbbf24', 'AST → Tabla símbolos'),
            ('04\nCod. Interm.','#a78bfa', 'AST → Código pila/TAC'),
            ('05\nOptimización','#f59e0b', 'Peephole sobre pila'),
            ('06\nCod. Objeto', '#00e5ff', 'Pila → NASM x86'),
        ]
        for idx, (label, color, desc) in enumerate(etapas):
            et_w = QWidget()
            et_w.setStyleSheet(f'background:{PANEL};border:1px solid {BORDE};border-radius:6px;')
            et_l = QVBoxLayout(et_w)
            et_l.setContentsMargins(10, 8, 10, 8)
            et_l.setSpacing(3)
            et_l.setAlignment(Qt.AlignCenter)
            ln = QLabel(label)
            ln.setAlignment(Qt.AlignCenter)
            ln.setStyleSheet(f'color:{color};font-size:10px;font-weight:700;font-family:Consolas;background:transparent;border:none;')
            ld = QLabel(desc)
            ld.setAlignment(Qt.AlignCenter)
            ld.setStyleSheet(f'color:{TEXTO2};font-size:9px;font-family:"Segoe UI";background:transparent;border:none;')
            et_l.addWidget(ln); et_l.addWidget(ld)
            pipe_l.addWidget(et_w)
            if idx < len(etapas) - 1:
                arr = QLabel('→')
                arr.setStyleSheet(f'color:{BORDE};font-size:16px;padding:0 2px;background:transparent;border:none;')
                arr.setAlignment(Qt.AlignCenter)
                pipe_l.addWidget(arr)
        lay.addWidget(pipe_w)

        lay.addWidget(_sep())
        lay.addWidget(_titulo('EQUIPO DE DESARROLLO', TEXTO2))

        eq_w = QWidget()
        eq_lay = QHBoxLayout(eq_w)
        eq_lay.setContentsMargins(0, 4, 0, 4)
        eq_lay.setSpacing(12)

        for nombre, rol in [
            ('Jhon Mindiola',  'Desarrollador'),
            ('Jose Barreto',   'Desarrollador'),
            ('Yeleinys Gomez', 'Desarrolladora'),
        ]:
            card = QWidget()
            card.setStyleSheet(f'background:{PANEL};border:1px solid {BORDE};border-top:3px solid {ACENTO};border-radius:6px;')
            cl = QVBoxLayout(card)
            cl.setContentsMargins(16, 12, 16, 12)
            cl.setSpacing(2)
            n_lbl = QLabel(nombre)
            n_lbl.setStyleSheet(f'color:{ACENTO};font-size:12px;font-weight:700;font-family:Consolas;background:transparent;border:none;')
            r_lbl = QLabel(rol)
            r_lbl.setStyleSheet(f'color:{TEXTO2};font-size:10px;font-family:"Segoe UI";background:transparent;border:none;')
            u_lbl = QLabel('Universidad de La Guajira')
            u_lbl.setStyleSheet(f'color:{TEXTO2};font-size:9px;font-family:"Segoe UI";background:transparent;border:none;')
            cl.addWidget(n_lbl); cl.addWidget(r_lbl); cl.addWidget(u_lbl)
            eq_lay.addWidget(card)

        lay.addWidget(eq_w)
        lay.addStretch()

        scroll.setWidget(contenido)
        outer.addWidget(scroll)
