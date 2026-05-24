import os
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QGraphicsScene, QGraphicsView, QGraphicsPathItem,
    QPushButton, QFileDialog, QMessageBox, QStackedWidget,
)
from PyQt5.QtCore import Qt, QRectF, QPointF, QTimer, pyqtSignal
from PyQt5.QtGui import (
    QColor, QFont, QPen, QBrush, QPainterPath, QFontMetrics, QPainter, QPixmap,
)
from ui.theme import ACENTO, BORDE, PANEL2, AMARI, COLORES_NODO
from ui.panels import RUTA_IMAGEN

NODE_H = 40
PAD_X  = 20
PAD_Y  = 90
FSZ    = 9

# Colores del árbol de derivación: no-terminales azul/violeta/verde, terminales con colores de token
COLORES_DERIV = {
    'programa':    ('#60a5fa', '#07142a'),
    'stmt':        ('#818cf8', '#0a0d26'),
    'expr':        ('#34d399', '#05200f'),
    'bloque':      ('#a78bfa', '#100d22'),
    'params':      ('#fbbf24', '#1a1300'),
    'lista_exprs': ('#fbbf24', '#1a1300'),
    'param':       ('#fcd34d', '#181200'),
    'lista_stmts': ('#60a5fa', '#07142a'),
    'rama_si':     ('#818cf8', '#0a0d26'),
    'rama_elif':   ('#7c3aed', '#0f0826'),
    'rama_else':   ('#6d28d9', '#0e0624'),
    'KW':            ('#00e5ff', '#001e24'),
    'IDENTIFICADOR': ('#e8e8e8', '#161616'),
    'NUMERO':        ('#fb923c', '#1e0e02'),
    'CADENA':        ('#4ade80', '#061e0c'),
    'OPERADOR':      ('#fbbf24', '#1e1600'),
    'SIMBOLO':       ('#7dd3fc', '#051624'),
    '_default':      ('#94a3b8', '#0e1420'),
}

_BLOQUES = {
    'PROGRAMA', 'FUNCION', 'CLASE', 'SI', 'RAMA_SI',
    'RAMA_SINO_SI', 'RAMA_SINO', 'MIENTRAS', 'PARA', 'TRY', 'CON',
}


def _vnode(tipo, hijos, linea=0):
    return {'tipo': tipo, '_hijos_virtual': hijos, 'linea': linea, 'valor': '', 'nombre': ''}


def _etiqueta(n):
    """Texto que se muestra dentro del rectángulo del nodo AST."""
    t  = n.get('tipo', '?')
    nm = n.get('nombre', '')
    v  = n.get('valor', '')
    op = n.get('operador', '')
    if t == 'PROGRAMA':      return 'PROGRAMA'
    if t == 'FUNCION':       return f"def {nm}"
    if t == 'CLASE':
        h = ', '.join(n.get('herencia', []))
        return f"class {nm}" + (f"({h})" if h else '')
    if t == 'SI':            return 'if'
    if t == 'RAMA_SI':       return 'if :'
    if t == 'RAMA_SINO_SI':  return 'elif :'
    if t == 'RAMA_SINO':     return 'else :'
    if t == 'MIENTRAS':      return 'while'
    if t == 'PARA':          return f"for {n.get('variable', '')} in"
    if t == 'TRY':           return 'try'
    if t == 'CON':
        a = n.get('alias') or ''
        return f"with{' as ' + a if a else ''}"
    if t == 'OPERACION':     return op or '?'
    if t == 'ASIGNACION':    return n.get('operador', '=')
    if t == 'RETORNO':       return 'return'
    if t == 'LLAMADA':       return nm
    if t == 'IMPORTAR':      return f"import {', '.join(n.get('modulos', []))}"
    if t == 'IMPORTAR_DESDE': return f"from {n.get('modulo', '')} import"
    if t in ('NUMERO', 'IDENTIFICADOR', 'CONSTANTE'): return str(v)
    if t == 'CADENA':
        s = str(v)
        return s[:20] + '...' if len(s) > 20 else s
    if t == 'LISTA':         return '[]' if not n.get('elementos') else '[,]'
    if t == 'DICCIONARIO':   return '{:}'
    if t == 'NEGACION':      return '-'
    if t == 'NOT':           return 'not'
    if t == 'LAMBDA':        return 'lambda'
    if t in ('RAISE', 'ASSERT', 'GLOBAL', 'NONLOCAL'): return t.lower()
    if t == 'ACCESO':        return n.get('nombre', str(v))
    if t in ('GRUPO_ARGS', 'GRUPO_PARAMS'):
        kids = n.get('_hijos_virtual', [])
        return '(,)' if len(kids) > 1 else '()'
    if t == 'GRUPO_KWARGS':  return '(=)'
    if t == 'GRUPO_DICT':    return '{:}'
    return t


def _hijos(n):
    """Retorna los nodos hijo de un nodo del AST según su tipo."""
    if not n: return []
    t     = n.get('tipo')
    linea = n.get('linea', 0)

    if '_hijos_virtual' in n:
        return [x for x in n['_hijos_virtual'] if x]

    def cuerpo_expandido(cuerpo):
        resultado = []
        for s in cuerpo or []:
            if s and s.get('tipo') == 'SI':
                resultado += [r for r in s.get('ramas', []) if r]
            elif s:
                resultado.append(s)
        return resultado

    if t == 'PROGRAMA':
        return cuerpo_expandido(n.get('cuerpo', []))

    if t == 'FUNCION':
        params  = n.get('parametros', [])
        nodos_p = [{'tipo': 'IDENTIFICADOR', 'valor': p, 'linea': linea} for p in params]
        return [_vnode('GRUPO_PARAMS', nodos_p, linea)] + cuerpo_expandido(n.get('cuerpo', []))

    if t == 'CLASE':
        bases = [{'tipo': 'IDENTIFICADOR', 'valor': b, 'linea': linea} for b in n.get('herencia', [])]
        grupo = [_vnode('GRUPO_PARAMS', bases, linea)] if len(bases) > 1 else bases
        return grupo + cuerpo_expandido(n.get('cuerpo', []))

    if t == 'SI':
        return [r for r in n.get('ramas', []) if r]

    if t in ('RAMA_SI', 'RAMA_SINO_SI'):
        h = []
        if n.get('condicion'): h.append(n['condicion'])
        return h + cuerpo_expandido(n.get('cuerpo', []))

    if t == 'RAMA_SINO':
        return cuerpo_expandido(n.get('cuerpo', []))

    if t in ('MIENTRAS', 'CON', 'TRY'):
        h = []
        if t == 'MIENTRAS' and n.get('condicion'): h.append(n['condicion'])
        if t == 'CON' and n.get('expresion'):      h.append(n['expresion'])
        return h + cuerpo_expandido(n.get('cuerpo', []))

    if t == 'PARA':
        h = []
        if n.get('iterable'): h.append(n['iterable'])
        return h + cuerpo_expandido(n.get('cuerpo', []))

    if t == 'ASIGNACION':
        h = []
        if n.get('nombre'): h.append({'tipo': 'IDENTIFICADOR', 'valor': n['nombre'], 'linea': linea})
        if n.get('valor'):  h.append(n['valor'])
        return h

    if t == 'RETORNO':
        return [n['valor']] if n.get('valor') else []

    if t == 'LLAMADA':
        args = [a for a in n.get('argumentos', []) if a]
        if len(args) > 1:  return [_vnode('GRUPO_ARGS', args, linea)]
        if len(args) == 1: return [args[0]]
        return []

    if t == 'OPERACION':
        return [n['izquierda'], n['derecha']] if n.get('izquierda') and n.get('derecha') else []

    if t == 'LISTA':
        return [e for e in n.get('elementos', []) if e]

    if t in ('NEGACION', 'NOT', 'RAISE'):
        return [n['valor']] if n.get('valor') else []

    if t == 'LAMBDA':
        return [n['cuerpo']] if n.get('cuerpo') else []

    if t == 'ASSERT':
        return [n['condicion']] if n.get('condicion') else []

    return []


def _ancho(nd):
    fm = QFontMetrics(QFont('Consolas', FSZ))
    return max(140, fm.horizontalAdvance(_etiqueta(nd)) + 40)


class NodoGrafico:
    """Nodo del árbol gráfico con posición, estado de colapso y referencia al AST."""

    def __init__(self, nd, ar=''):
        self.nodo  = nd
        self.ar    = ar
        self.hijos = []
        self.x = self.y = self.sw = 0.0
        self.col = False

    def vis(self):
        return [] if self.col else self.hijos


def _build_ng(nd, depth=0):
    if depth > 14 or not nd:
        return None
    ng = NodoGrafico(nd)
    for h in _hijos(nd):
        hg = _build_ng(h, depth + 1)
        if hg:
            ng.hijos.append(hg)
    return ng


def _layout(raiz):
    """Calcula posiciones (x, y) de cada nodo en dos pasadas: bottom-up y top-down."""
    def post(ng):
        w   = _ancho(ng.nodo)
        vis = ng.vis()
        for h in vis: post(h)
        if not vis:
            ng.sw = w
        else:
            tot = sum(h.sw for h in vis) + PAD_X * (len(vis) - 1)
            ng.sw = max(w, tot)
            pos = 0
            hijos_ord = list(reversed(vis)) if ng.nodo.get('tipo') in _BLOQUES else vis
            for h in hijos_ord:
                h.x = pos + h.sw / 2
                pos += h.sw + PAD_X
            ng.x = ng.sw / 2

    def pre(ng, ox, d):
        ng.x += ox
        ng.y  = d * (NODE_H + PAD_Y)
        for h in ng.vis():
            pre(h, ng.x - ng.sw / 2, d + 1)

    post(raiz)
    pre(raiz, 0, 0)


class NodoItem(QGraphicsPathItem):
    """Rectángulo interactivo: clic resalta línea en el editor y colapsa/expande el subárbol."""

    def __init__(self, ng, vista):
        super().__init__()
        self.ng    = ng
        self.vista = vista
        self.setAcceptHoverEvents(True)
        self.setCursor(Qt.PointingHandCursor)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            linea = self.ng.nodo.get('linea', 0)
            if linea and self.vista.editor_ref:
                self.vista.editor_ref.resaltar_linea(linea)
            if self.ng.hijos:
                self.ng.col = not self.ng.col
                QTimer.singleShot(0, self.vista.redibujar)
        super().mousePressEvent(e)

    def hoverEnterEvent(self, e):
        p = self.pen(); p.setWidth(3); self.setPen(p)
        super().hoverEnterEvent(e)

    def hoverLeaveEvent(self, e):
        p = self.pen(); p.setWidth(2); self.setPen(p)
        super().hoverLeaveEvent(e)


class VistaArbol(QGraphicsView):
    """Vista del árbol AST con zoom por rueda, arrastre y fondo desenfocado."""

    zoom_changed = pyqtSignal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.scene        = QGraphicsScene()
        self.setScene(self.scene)
        self._raiz        = None
        self.editor_ref   = None
        self._fondo       = self._cargar_fondo()
        self._user_zoomed = False
        self.setRenderHint(QPainter.Antialiasing)
        self.setDragMode(QGraphicsView.ScrollHandDrag)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.AnchorViewCenter)
        self.setBackgroundBrush(QBrush(Qt.black))
        self.setStyleSheet('border:none;')

    def _cargar_fondo(self):
        px = QPixmap(RUTA_IMAGEN)
        if px.isNull():
            return None
        w, h = px.width(), px.height()
        tmp  = px
        for _ in range(3):
            tmp = tmp.scaled(max(1, w // 10), max(1, h // 10), Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
            tmp = tmp.scaled(w, h, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
        return tmp

    def drawBackground(self, painter, rect):
        if self._fondo:
            vr     = self.viewport().rect()
            scaled = self._fondo.scaled(vr.size(), Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
            x = (vr.width()  - scaled.width())  // 2
            y = (vr.height() - scaled.height()) // 2
            painter.save()
            painter.resetTransform()
            painter.drawPixmap(x, y, scaled)
            painter.fillRect(vr, QColor(0, 0, 0, 160))
            painter.restore()
        else:
            painter.fillRect(rect, QColor('#0e0e0e'))

    def wheelEvent(self, e):
        f = 1.15 if e.angleDelta().y() > 0 else 1 / 1.15
        self.scale(f, f)
        self._user_zoomed = True
        self.zoom_changed.emit(int(self.transform().m11() * 100))
        e.accept()

    def mouseDoubleClickEvent(self, e):
        if e.button() == Qt.LeftButton and self.scene.items():
            sr = self.scene.sceneRect()
            vw = self.viewport().width()
            vh = self.viewport().height()
            if sr.width() > 0 and sr.height() > 0:
                escala = min(vw / sr.width(), vh / sr.height()) * 0.92
                self.resetTransform()
                self.scale(escala, escala)
                self.centerOn(sr.center())
                self._user_zoomed = False
                self.zoom_changed.emit(int(escala * 100))
        super().mouseDoubleClickEvent(e)

    def dibujar(self, raiz):
        self._raiz = raiz
        self._render()

    def redibujar(self):
        if self._raiz:
            self._render(keep=True)

    def _render(self, keep=False):
        pt = self.transform()
        pc = self.mapToScene(self.viewport().rect().center())
        self.scene.clear()
        if not self._raiz:
            return
        _layout(self._raiz)
        self._rec(self._raiz)
        self.scene.setSceneRect(self.scene.itemsBoundingRect().adjusted(-60, -60, 60, 60))
        if keep:
            self.setTransform(pt)
            self.centerOn(pc)

    def _rec(self, ng):
        for h in ng.vis():
            self._rec(h)
            self._arista(ng.x, ng.y, h.x, h.y)
        self._nodo(ng)

    def _arista(self, px, py, cx, cy):
        p1   = QPointF(px, py + NODE_H / 2)
        p2   = QPointF(cx, cy - NODE_H / 2)
        path = QPainterPath()
        path.moveTo(p1)
        my = (p1.y() + p2.y()) / 2
        path.cubicTo(QPointF(p1.x(), my), QPointF(p2.x(), my), p2)
        it = QGraphicsPathItem(path)
        it.setPen(QPen(QColor('#FFFFFF'), 1.5, Qt.SolidLine))
        self.scene.addItem(it)

    def _nodo(self, ng):
        nd   = ng.nodo
        txt  = _etiqueta(nd)
        t    = nd.get('tipo', '')
        cols = COLORES_NODO.get(t, ('#94a3b8', '#0d1520'))
        fg   = QColor(cols[0])
        bg   = QColor(cols[1])
        bold = t in ('PROGRAMA', 'FUNCION', 'CLASE')
        w    = _ancho(nd)
        cx, cy = ng.x, ng.y

        path = QPainterPath()
        path.addRoundedRect(QRectF(cx - w / 2, cy - NODE_H / 2, w, NODE_H), 8, 8)
        item = NodoItem(ng, self)
        item.setPath(path)
        item.setBrush(QBrush(bg))
        item.setPen(QPen(fg, 2))
        self.scene.addItem(item)

        if ng.col and ng.hijos:
            b = self.scene.addText(f'+{len(ng.hijos)}')
            b.setDefaultTextColor(QColor(AMARI))
            b.setFont(QFont('Consolas', 7, QFont.Bold))
            b.setPos(cx + w / 2 - b.boundingRect().width() - 2,
                     cy - NODE_H / 2 - b.boundingRect().height() + 4)

        tx = self.scene.addText(txt)
        tx.setDefaultTextColor(fg)
        font = QFont('Consolas', FSZ)
        font.setBold(bold)
        tx.setFont(font)
        tx.setPos(cx - tx.boundingRect().width() / 2, cy - tx.boundingRect().height() / 2)

        if ng.hijos:
            arr = '▲' if ng.col else '▼'
            tri = self.scene.addText(arr)
            tri.setDefaultTextColor(QColor(fg.red(), fg.green(), fg.blue(), 100))
            tri.setFont(QFont('Segoe UI', 6))
            tri.setPos(cx - tri.boundingRect().width() / 2,
                       cy + NODE_H / 2 - tri.boundingRect().height())


class MiniMapa(QWidget):
    """Miniatura del árbol con rectángulo ámbar indicando la región visible, se actualiza cada 300ms."""

    def __init__(self, vista, parent=None):
        super().__init__(parent)
        self.vista = vista
        self.setFixedSize(160, 100)
        self.setStyleSheet(f'background:#0a0a0a;border:1px solid {BORDE};border-radius:2px;')
        QTimer(self, timeout=self.update, interval=300).start()

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor(PANEL2))

        sc = self.vista.scene
        if not sc.items():
            return
        sr = sc.sceneRect()
        if sr.width() == 0 or sr.height() == 0:
            return

        mg = 6
        aw = self.width()  - mg * 2
        ah = self.height() - mg * 2
        s  = min(aw / sr.width(), ah / sr.height())
        ox = mg + (aw - sr.width()  * s) / 2
        oy = mg + (ah - sr.height() * s) / 2

        def mm(pt):
            return QPointF(ox + (pt.x() - sr.x()) * s, oy + (pt.y() - sr.y()) * s)

        for item in sc.items():
            if isinstance(item, NodoItem):
                r  = item.boundingRect()
                c  = mm(item.mapToScene(r.center()))
                ww = r.width()  * s
                hh = r.height() * s
                p.setPen(QPen(item.pen().color(), 0.8))
                p.setBrush(QBrush(item.brush().color()))
                p.drawRoundedRect(QRectF(c.x() - ww / 2, c.y() - hh / 2, ww, hh), 2, 2)

        vr = self.vista.mapToScene(self.vista.viewport().rect()).boundingRect()
        p.setPen(QPen(QColor(ACENTO), 1))
        p.setBrush(QBrush(QColor(0, 229, 255, 20)))
        p.drawRect(QRectF(mm(vr.topLeft()), mm(vr.bottomRight())))
        p.end()


def _T(valor, tok_tipo='SIMBOLO', linea=0):
    return {'tipo': '_TERM', '_tok_tipo': tok_tipo, 'valor': str(valor), 'linea': linea}


def _P(nt, regla, linea, *hijos):
    return {'tipo': '_PROD', '_nt': nt, '_regla': regla,
            'linea': linea, '_hijos_v': [h for h in hijos if h is not None]}


def construir_derivacion(n, prof=0):
    """Convierte un nodo del AST en un subárbol de derivación con terminales y no-terminales."""
    if not isinstance(n, dict) or prof > 18 or not n:
        return None
    tipo  = n.get('tipo', '?')
    linea = n.get('linea', 0)

    def T(val, cat='SIMBOLO'): return _T(val, cat, linea)
    def P(nt, regla, *hijos):  return _P(nt, regla, linea, *hijos)
    def C(nodo):               return construir_derivacion(nodo, prof + 1)

    def bloque(cuerpo):
        hijos = [C(s) for s in (cuerpo or []) if s]
        return _P('bloque', 'bloque → ↵ INDENT lista_stmts DEDENT', linea, *[h for h in hijos if h])

    if tipo == 'PROGRAMA':
        return P('programa', 'programa → lista_stmts',
                 *[C(s) for s in n.get('cuerpo', []) if s])

    if tipo == 'ASIGNACION':
        op    = n.get('operador', '=')
        der   = C(n.get('valor'))
        hijos = [T(n.get('nombre', '?'), 'IDENTIFICADOR'), T(op, 'OPERADOR')]
        if der: hijos.append(der)
        return P('stmt', f'stmt → expr {op} expr ↵', *hijos)

    if tipo == 'FUNCION':
        nombre  = n.get('nombre', '?')
        params  = n.get('parametros', [])
        p_hijos = [P('param', 'param → IDENTIFICADOR',
                     T(p if isinstance(p, str) else str(p), 'IDENTIFICADOR')) for p in params]
        params_n = P('params', f'params → {len(params)} parámetro(s)', *p_hijos)
        return P('stmt', f'stmt → def {nombre}(params) : bloque',
                 T('def', 'KW'), T(nombre, 'IDENTIFICADOR'),
                 T('(', 'SIMBOLO'), params_n, T(')', 'SIMBOLO'),
                 T(':', 'SIMBOLO'), bloque(n.get('cuerpo', [])))

    if tipo == 'CLASE':
        nombre = n.get('nombre', '?')
        bases  = n.get('herencia', [])
        b_str  = f'({", ".join(bases)})' if bases else ''
        return P('stmt', f'stmt → class {nombre}{b_str} : bloque',
                 T('class', 'KW'), T(nombre, 'IDENTIFICADOR'),
                 T(':', 'SIMBOLO'), bloque(n.get('cuerpo', [])))

    if tipo == 'SI':
        ramas = [C(r) for r in n.get('ramas', []) if r]
        return P('stmt', 'stmt → if expr : bloque elif_chain', *[h for h in ramas if h])

    if tipo == 'RAMA_SI':
        return P('rama_si', 'if expr : bloque',
                 T('if', 'KW'), C(n.get('condicion')), T(':', 'SIMBOLO'), bloque(n.get('cuerpo', [])))

    if tipo == 'RAMA_SINO_SI':
        return P('rama_elif', 'elif expr : bloque',
                 T('elif', 'KW'), C(n.get('condicion')), T(':', 'SIMBOLO'), bloque(n.get('cuerpo', [])))

    if tipo == 'RAMA_SINO':
        return P('rama_else', 'else : bloque',
                 T('else', 'KW'), T(':', 'SIMBOLO'), bloque(n.get('cuerpo', [])))

    if tipo == 'MIENTRAS':
        return P('stmt', 'stmt → while expr : bloque',
                 T('while', 'KW'), C(n.get('condicion')), T(':', 'SIMBOLO'), bloque(n.get('cuerpo', [])))

    if tipo == 'PARA':
        return P('stmt', 'stmt → for id in expr : bloque',
                 T('for', 'KW'), T(n.get('variable', '?'), 'IDENTIFICADOR'),
                 T('in', 'KW'), C(n.get('iterable')), T(':', 'SIMBOLO'), bloque(n.get('cuerpo', [])))

    if tipo == 'RETORNO':
        hijos = [T('return', 'KW')]
        if n.get('valor'): hijos.append(C(n.get('valor')))
        return P('stmt', 'stmt → return expr ↵', *hijos)

    if tipo == 'LLAMADA':
        nombre  = n.get('nombre', '?')
        args    = [a for a in n.get('argumentos', []) if a]
        a_nodo  = P('lista_exprs', f'lista_exprs ({len(args)} arg(s))',
                    *[h for h in [C(a) for a in args] if h])
        return P('expr', 'expr → expr ( lista_exprs )',
                 T(nombre, 'IDENTIFICADOR'), T('(', 'SIMBOLO'), a_nodo, T(')', 'SIMBOLO'))

    if tipo == 'OPERACION':
        op = n.get('operador', '?')
        return P('expr', f'expr → expr {op} expr',
                 C(n.get('izquierda')), T(op, 'OPERADOR'), C(n.get('derecha')))

    if tipo == 'NUMERO':
        return P('expr', 'expr → NUMERO', T(n.get('valor', '?'), 'NUMERO'))

    if tipo == 'CADENA':
        v = str(n.get('valor', '?'))
        s = (v[:14] + '…') if len(v) > 14 else v
        return P('expr', 'expr → CADENA', T(s, 'CADENA'))

    if tipo == 'IDENTIFICADOR':
        return P('expr', 'expr → IDENTIFICADOR', T(n.get('valor', '?'), 'IDENTIFICADOR'))

    if tipo == 'CONSTANTE':
        v = n.get('valor', '?')
        return P('expr', f'expr → {v}', T(v, 'KW'))

    if tipo == 'LISTA':
        elems = [C(e) for e in n.get('elementos', []) if e]
        return P('expr', 'expr → [ lista_exprs ]',
                 T('[', 'SIMBOLO'), *[h for h in elems if h], T(']', 'SIMBOLO'))

    if tipo == 'DICCIONARIO':
        return P('expr', 'expr → { pares_dict }', T('{:}', 'SIMBOLO'))

    if tipo == 'NEGACION':
        return P('expr', 'expr → - expr', T('-', 'OPERADOR'), C(n.get('valor')))

    if tipo == 'NOT':
        return P('expr', 'expr → not expr', T('not', 'KW'), C(n.get('valor')))

    if tipo == 'ACCESO':
        return P('expr', 'expr → IDENTIFICADOR', T(n.get('nombre', '?'), 'IDENTIFICADOR'))

    if tipo == 'IMPORTAR':
        mods = ', '.join(n.get('modulos', []))
        return P('stmt', f'stmt → import {mods} ↵',
                 T('import', 'KW'), T(mods or '…', 'IDENTIFICADOR'))

    if tipo == 'IMPORTAR_DESDE':
        return P('stmt', f'stmt → from {n.get("modulo", "")} import … ↵',
                 T('from', 'KW'), T(n.get('modulo', '?'), 'IDENTIFICADOR'), T('import', 'KW'))

    if tipo == 'LAMBDA':
        params = ', '.join(str(p) for p in n.get('parametros', []))
        return P('expr', f'expr → lambda {params or "…"} : expr',
                 T('lambda', 'KW'), T(params or '…', 'IDENTIFICADOR'),
                 T(':', 'SIMBOLO'), C(n.get('cuerpo')))

    if tipo in ('RAISE', 'ASSERT', 'DEL', 'GLOBAL', 'NONLOCAL'):
        k = tipo.lower()
        return P('stmt', f'stmt → {k} expr ↵', T(k, 'KW'))

    if tipo in ('BREAK', 'CONTINUE', 'PASS', 'YIELD'):
        k = tipo.lower()
        return P('stmt', f'stmt → {k} ↵', T(k, 'KW'))

    if tipo == 'TRY':
        return P('stmt', 'stmt → try : bloque lista_excepts',
                 T('try', 'KW'), T(':', 'SIMBOLO'), bloque(n.get('cuerpo', [])))

    if tipo == 'CON':
        a     = n.get('alias') or ''
        hijos = [T('with', 'KW'), C(n.get('expresion'))]
        if a: hijos += [T('as', 'KW'), T(a, 'IDENTIFICADOR')]
        hijos += [T(':', 'SIMBOLO'), bloque(n.get('cuerpo', []))]
        return P('stmt', f'stmt → with expr{"  as id" if a else ""} : bloque', *hijos)

    return P(tipo.lower(), f'{tipo.lower()} → …', T(tipo, 'IDENTIFICADOR'))


def _etiqueta_deriv(n):
    if not isinstance(n, dict): return str(n)
    tipo = n.get('tipo', '?')
    if tipo == '_TERM': return str(n.get('valor', '?'))
    if tipo == '_PROD': return n.get('_nt', '?')
    return _etiqueta(n)


def _ancho_deriv(n):
    fm = QFontMetrics(QFont('Consolas', FSZ))
    return max(72, fm.horizontalAdvance(_etiqueta_deriv(n)) + 34)


def _build_ng_deriv(nd, depth=0):
    if depth > 18 or not isinstance(nd, dict) or not nd:
        return None
    ng = NodoGrafico(nd)
    for h in nd.get('_hijos_v', []):
        if h:
            hg = _build_ng_deriv(h, depth + 1)
            if hg: ng.hijos.append(hg)
    return ng


def _layout_deriv(raiz):
    def post(ng):
        w   = _ancho_deriv(ng.nodo)
        vis = ng.vis()
        for h in vis: post(h)
        if not vis:
            ng.sw = w
        else:
            tot = sum(h.sw for h in vis) + PAD_X * (len(vis) - 1)
            ng.sw = max(w, tot)
            pos = 0
            for h in vis:
                h.x = pos + h.sw / 2
                pos += h.sw + PAD_X
            ng.x = ng.sw / 2

    def pre(ng, ox, d):
        ng.x += ox
        ng.y  = d * (NODE_H + PAD_Y)
        for h in ng.vis(): pre(h, ng.x - ng.sw / 2, d + 1)

    post(raiz)
    pre(raiz, 0, 0)


class VistaDerivacion(VistaArbol):
    """
    Vista del árbol de derivación.
    Terminales → píldoras. No-terminales → rectángulos moderados.
    """

    def _render(self, keep=False):
        pt = self.transform()
        pc = self.mapToScene(self.viewport().rect().center())
        self.scene.clear()
        if not self._raiz:
            return
        _layout_deriv(self._raiz)
        self._rec(self._raiz)
        self.scene.setSceneRect(self.scene.itemsBoundingRect().adjusted(-60, -60, 60, 60))
        if keep:
            self.setTransform(pt)
            self.centerOn(pc)

    def _nodo(self, ng):
        nd   = ng.nodo
        txt  = _etiqueta_deriv(nd)
        tipo = nd.get('tipo', '')

        if tipo == '_TERM':
            cols = COLORES_DERIV.get(nd.get('_tok_tipo', 'SIMBOLO'), COLORES_DERIV['_default'])
        elif tipo == '_PROD':
            cols = COLORES_DERIV.get(nd.get('_nt', ''), COLORES_DERIV['_default'])
        else:
            cols = COLORES_DERIV['_default']

        fg   = QColor(cols[0])
        bg   = QColor(cols[1])
        bold = tipo == '_PROD' and nd.get('_nt', '') in ('programa', 'bloque', 'stmt')
        w    = _ancho_deriv(nd)
        cx, cy = ng.x, ng.y

        path = QPainterPath()
        if tipo == '_TERM':
            r = (NODE_H - 10) / 2
            path.addRoundedRect(QRectF(cx - w / 2, cy - r, w, r * 2), r, r)
        else:
            path.addRoundedRect(QRectF(cx - w / 2, cy - NODE_H / 2, w, NODE_H), 6, 6)

        item = NodoItem(ng, self)
        item.setPath(path)
        item.setBrush(QBrush(bg))
        item.setPen(QPen(fg, 2))
        self.scene.addItem(item)

        if ng.col and ng.hijos:
            b = self.scene.addText(f'+{len(ng.hijos)}')
            b.setDefaultTextColor(QColor(AMARI))
            b.setFont(QFont('Consolas', 7, QFont.Bold))
            b.setPos(cx + w / 2 - b.boundingRect().width() - 2,
                     cy - NODE_H / 2 - b.boundingRect().height() + 4)

        tx = self.scene.addText(txt)
        tx.setDefaultTextColor(fg)
        font = QFont('Consolas', FSZ - 1 if tipo == '_TERM' else FSZ)
        font.setBold(bold)
        tx.setFont(font)
        tx.setPos(cx - tx.boundingRect().width()  / 2, cy - tx.boundingRect().height() / 2)

        if ng.hijos:
            arr = '▲' if ng.col else '▼'
            tri = self.scene.addText(arr)
            tri.setDefaultTextColor(QColor(fg.red(), fg.green(), fg.blue(), 100))
            tri.setFont(QFont('Segoe UI', 6))
            tri.setPos(cx - tri.boundingRect().width() / 2,
                       cy + NODE_H / 2 - tri.boundingRect().height())


class PanelArbol(QWidget):
    """Pestaña Sintáctico: barra de controles + stack AST/Derivación + minimapa flotante."""

    _TOGGLE_ACTIVO = (
        'QPushButton{background:#0e2a42;color:#60a5fa;'
        'border:1px solid #60a5fa;border-radius:3px;'
        'font-size:11px;font-weight:700;padding:0 10px;}'
    )
    _TOGGLE_INACT = (
        'QPushButton{background:#1c1c1c;color:#666;'
        'border:1px solid #2e2e2e;border-radius:3px;'
        'font-size:11px;padding:0 10px;}'
        'QPushButton:hover{color:#aaa;border-color:#555;}'
    )

    def __init__(self, parent=None):
        super().__init__(parent)
        self._build()

    def _build(self):
        self.setAttribute(Qt.WA_TranslucentBackground)
        lo = QVBoxLayout(self)
        lo.setContentsMargins(0, 0, 0, 0)
        lo.setSpacing(0)

        bar = QWidget()
        bar.setStyleSheet(f'background:rgba(28,28,28,200);border-bottom:1px solid {BORDE};')
        bl = QHBoxLayout(bar)
        bl.setContentsMargins(10, 5, 10, 5)
        bl.setSpacing(8)

        self.lbl = QLabel('0 nodos')
        self.lbl.setStyleSheet(f'color:{ACENTO};font-weight:bold;font-size:13px;')
        bl.addWidget(self.lbl)

        sep = QLabel('│')
        sep.setStyleSheet('color:#444;font-size:14px;')
        bl.addWidget(sep)

        self._btn_ast = QPushButton('AST')
        self._btn_ast.setFixedSize(62, 26)
        self._btn_ast.setCursor(Qt.PointingHandCursor)
        self._btn_ast.setToolTip('Árbol Sintáctico Abstracto — nodos semánticos limpios')
        self._btn_ast.clicked.connect(lambda: self._cambiar_modo(0))
        bl.addWidget(self._btn_ast)

        self._btn_deriv = QPushButton('Derivación')
        self._btn_deriv.setFixedSize(90, 26)
        self._btn_deriv.setCursor(Qt.PointingHandCursor)
        self._btn_deriv.setToolTip(
            'Árbol de Derivación — muestra las reglas gramaticales aplicadas\n'
            '  Rectángulos: no-terminales    Píldoras: terminales')
        self._btn_deriv.clicked.connect(lambda: self._cambiar_modo(1))
        bl.addWidget(self._btn_deriv)

        hint = QLabel('Rueda: zoom  |  Doble clic: restablecer  |  Arrastrar: mover  |  Clic: colapsar')
        hint.setStyleSheet('color:#555;font-size:10px;')
        bl.addWidget(hint)
        bl.addStretch()

        self.lbl_zoom = QLabel('100%')
        self.lbl_zoom.setFixedWidth(52)
        self.lbl_zoom.setAlignment(Qt.AlignCenter)
        self.lbl_zoom.setStyleSheet(
            f'color:#ffffff;font-size:11px;font-family:Consolas;'
            f'background:{PANEL2};border:1px solid {BORDE};border-radius:3px;padding:1px 4px;'
        )
        bl.addWidget(self.lbl_zoom)

        btn_fit = QPushButton('Ajustar')
        btn_fit.setFixedSize(90, 26)
        btn_fit.setCursor(Qt.PointingHandCursor)
        btn_fit.setStyleSheet(
            f'QPushButton{{background:{BORDE};color:{ACENTO};border:1px solid {BORDE};'
            f'font-size:11px;padding:0 8px;}}'
            f'QPushButton:hover{{background:#1e3a5a;}}'
        )
        btn_fit.clicked.connect(self.ajustar)
        bl.addWidget(btn_fit)

        btn_exp = QPushButton('PNG')
        btn_exp.setFixedSize(80, 26)
        btn_exp.setCursor(Qt.PointingHandCursor)
        btn_exp.setToolTip('Exportar árbol activo como imagen PNG de alta calidad')
        btn_exp.setStyleSheet(
            f'QPushButton{{background:{BORDE};color:#58a6ff;border:1px solid #58a6ff;'
            f'font-size:11px;padding:0 8px;font-weight:600;}}'
            f'QPushButton:hover{{background:rgba(88,166,255,0.12);}}'
        )
        btn_exp.clicked.connect(self._exportar_png)
        bl.addWidget(btn_exp)
        lo.addWidget(bar)

        self._stack = QStackedWidget()
        lo.addWidget(self._stack)

        self.vista = VistaArbol()
        self.vista.zoom_changed.connect(lambda p: self.lbl_zoom.setText(f'{p}%'))
        self._stack.addWidget(self.vista)

        self.vista_deriv = VistaDerivacion()
        self.vista_deriv.zoom_changed.connect(lambda p: self.lbl_zoom.setText(f'{p}%'))
        self._stack.addWidget(self.vista_deriv)

        self.mm = MiniMapa(self.vista, self.vista)
        self.mm.show()
        self.mm.raise_()
        QTimer.singleShot(0, self._posicionar_minimapa)
        self._cambiar_modo(0)

    def _posicionar_minimapa(self):
        va = self._vista_activa()
        if va and hasattr(self, 'mm'):
            x = max(8, va.width()  - 170)
            y = max(8, va.height() - 110)
            self.mm.move(x, y)
            self.mm.show()
            self.mm.raise_()

    def _cambiar_modo(self, idx):
        self._stack.setCurrentIndex(idx)
        vista_activa = self.vista if idx == 0 else self.vista_deriv
        # setParent oculta el widget en Qt, por eso se llama show/raise_ después
        self.mm.vista = vista_activa
        self.mm.setParent(vista_activa)
        self.mm.show()
        self.mm.raise_()
        QTimer.singleShot(0, self._posicionar_minimapa)
        self._btn_ast.setStyleSheet(self._TOGGLE_ACTIVO if idx == 0 else self._TOGGLE_INACT)
        self._btn_deriv.setStyleSheet(self._TOGGLE_ACTIVO if idx == 1 else self._TOGGLE_INACT)

    def _vista_activa(self):
        return self.vista if self._stack.currentIndex() == 0 else self.vista_deriv

    def resizeEvent(self, e):
        super().resizeEvent(e)
        QTimer.singleShot(0, self._posicionar_minimapa)

    def _ajustar_vista(self, vista):
        if not vista.scene.items(): return
        sr = vista.scene.sceneRect()
        vw = vista.viewport().width()
        vh = vista.viewport().height()
        if sr.width() == 0 or sr.height() == 0: return
        escala = min(vw / sr.width(), vh / sr.height()) * 0.92
        vista.resetTransform()
        vista.scale(escala, escala)
        vista.centerOn(sr.center())
        self.lbl_zoom.setText(f'{int(escala * 100)}%')

    def _auto_centrar_ast(self):
        self._ajustar_vista(self.vista)
        self.vista._user_zoomed = True

    def ajustar(self):
        va = self._vista_activa()
        va._user_zoomed = False
        self._ajustar_vista(va)

    def limpiar(self):
        self.vista.scene.clear();       self.vista._raiz = None;       self.vista._user_zoomed = False
        self.vista_deriv.scene.clear(); self.vista_deriv._raiz = None; self.vista_deriv._user_zoomed = False
        self.lbl.setText('0 nodos')

    def actualizar(self, arbol):
        """Dibuja el AST y el árbol de derivación preservando el zoom si el usuario ya lo ajustó."""
        ast_zoomed   = self.vista._user_zoomed
        deriv_zoomed = self.vista_deriv._user_zoomed
        saved_ast    = (self.vista.transform(),
                        self.vista.mapToScene(self.vista.viewport().rect().center())) if ast_zoomed else None
        saved_deriv  = (self.vista_deriv.transform(),
                        self.vista_deriv.mapToScene(self.vista_deriv.viewport().rect().center())) if deriv_zoomed else None

        self.vista.scene.clear();       self.vista._raiz = None
        self.vista_deriv.scene.clear(); self.vista_deriv._raiz = None

        if not arbol:
            self.lbl.setText('0 nodos')
            return

        rng = _build_ng(arbol)
        if rng:
            self.vista.dibujar(rng)
            self.lbl.setText(f'{self._cnt(arbol)} nodos')
            if saved_ast:
                self.vista.setTransform(saved_ast[0])
                self.vista.centerOn(saved_ast[1])
                self.vista._user_zoomed = True
            else:
                QTimer.singleShot(80, self._auto_centrar_ast)

        deriv = construir_derivacion(arbol)
        if deriv:
            rng_d = _build_ng_deriv(deriv)
            if rng_d:
                self.vista_deriv.dibujar(rng_d)
                if saved_deriv:
                    self.vista_deriv.setTransform(saved_deriv[0])
                    self.vista_deriv.centerOn(saved_deriv[1])
                    self.vista_deriv._user_zoomed = True

    def _cnt(self, n):
        if not n: return 0
        return 1 + sum(self._cnt(h) for h in _hijos(n))

    def _cnt_deriv(self, n):
        if not isinstance(n, dict): return 0
        return 1 + sum(self._cnt_deriv(h) for h in n.get('_hijos_v', []))

    def _exportar_png(self):
        """Exporta el árbol activo a PNG a 3× resolución."""
        vista = self._vista_activa()
        modo  = 'ast' if self._stack.currentIndex() == 0 else 'derivacion'
        if not vista.scene.items():
            QMessageBox.information(self, 'Sin árbol', 'No hay árbol para exportar.')
            return
        ruta, _ = QFileDialog.getSaveFileName(
            self, f'Exportar árbol ({modo.upper()})', f'arbol_{modo}.png', 'Imagen PNG (*.png)')
        if not ruta:
            return

        ESCALA = 3
        sc = vista.scene
        sr = sc.itemsBoundingRect().adjusted(-80, -80, 80, 80)
        w  = int(sr.width()  * ESCALA)
        h  = int(sr.height() * ESCALA)
        img = QPixmap(w, h)
        img.fill(QColor('#0d1117'))

        painter = QPainter(img)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setRenderHint(QPainter.TextAntialiasing)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        painter.scale(ESCALA, ESCALA)

        from PyQt5.QtGui import QLinearGradient
        grad = QLinearGradient(0, 0, 0, sr.height())
        grad.setColorAt(0, QColor('#0d1117'))
        grad.setColorAt(1, QColor('#161b22'))
        painter.fillRect(QRectF(0, 0, sr.width(), sr.height()), grad)
        sc.render(painter, QRectF(0, 0, sr.width(), sr.height()), sr)
        painter.end()

        if img.save(ruta, 'PNG', 100):
            QMessageBox.information(self, 'Exportado',
                f'Árbol exportado:\n{ruta}\n\nResolución: {w} × {h} px (calidad 3×)')
        else:
            QMessageBox.critical(self, 'Error', f'No se pudo guardar la imagen en:\n{ruta}')
