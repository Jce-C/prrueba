# compiler/codegen.py
"""
Generación de Código Intermedio a partir del AST.

Implementa tres representaciones clásicas de compiladores:
  1. Código de Tres Direcciones  — cada instrucción: resultado = op1 operador op2
  2. Código Basado en Pila       — instrucciones push/pop tipo JVM / CPython bytecode
  3. Código de Máquina Pseudo    — pseudo-ensamblador con registros (LOAD/STORE/ADD/...)
"""


# ─────────────────────────────────────────────
# Utilidades compartidas
# ─────────────────────────────────────────────

_OP_NOMBRES = {
    '+': 'ADD', '-': 'SUB', '*': 'MUL', '/': 'DIV',
    '//': 'IDIV', '%': 'MOD', '**': 'POW',
    '==': 'CMP_EQ', '!=': 'CMP_NE',
    '<':  'CMP_LT', '>':  'CMP_GT',
    '<=': 'CMP_LE', '>=': 'CMP_GE',
    'and': 'AND', 'or': 'OR', 'in': 'IN',
    '&': 'BAND', '|': 'BOR', '^': 'BXOR',
    '<<': 'SHL',  '>>': 'SHR',
}

_OP_ARITM = {'+': 'ADD', '-': 'SUB', '*': 'MUL', '/': 'DIV',
             '//': 'IDIV', '%': 'MOD', '**': 'POW'}


def _valor_expr(nodo):
    """Devuelve una representación textual simple de un nodo hoja (sin generar código)."""
    if nodo is None:
        return 'None'
    if not isinstance(nodo, dict):
        return str(nodo)
    t = nodo.get('tipo', '')
    if t in ('NUMERO', 'CONSTANTE'):
        return str(nodo['valor'])
    if t == 'CADENA':
        return repr(nodo['valor'])
    if t == 'IDENTIFICADOR':
        return str(nodo['valor'])
    if t == 'ACCESO':
        return str(nodo.get('nombre', nodo.get('valor', '?')))
    return '?'


# ─────────────────────────────────────────────
# 1. Generador de Código de Tres Direcciones
# ─────────────────────────────────────────────

class GeneradorTresDirecciones:
    """
    Recorre el AST y produce una lista de instrucciones de tres direcciones.

    Formato:
        t1 = a + b          ← operación binaria
        x  = t1             ← asignación simple
        if_false t1 goto L2 ← salto condicional
        goto L1             ← salto incondicional
        L1:                 ← etiqueta
        begin_func f        ← inicio de función
        end_func f          ← fin de función
        param v             ← pasar argumento
        t2 = call f, n      ← llamada con n argumentos
        return t1           ← retorno con valor
    """

    def __init__(self):
        self._instrucciones = []
        self._t = 0
        self._l = 0

    # ── helpers ───────────────────────────────

    def _tmp(self):
        self._t += 1
        return f't{self._t}'

    def _lbl(self):
        self._l += 1
        return f'L{self._l}'

    def _emit(self, s):
        self._instrucciones.append(s)

    # ── API pública ───────────────────────────

    def generar(self, ast):
        self._instrucciones = []
        self._t = 0
        self._l = 0
        if ast and isinstance(ast, dict) and ast.get('tipo') == 'PROGRAMA':
            for stmt in ast.get('cuerpo', []):
                self._stmt(stmt)
        return list(self._instrucciones)

    # ── expresiones ───────────────────────────

    def _expr(self, nodo):
        """Genera instrucciones y devuelve el nombre del operando resultado."""
        if nodo is None:
            return 'None'
        if not isinstance(nodo, dict):
            return str(nodo)

        t = nodo.get('tipo', '')

        if t in ('NUMERO', 'CADENA', 'CONSTANTE'):
            v = nodo['valor']
            return repr(v) if t == 'CADENA' else str(v)

        if t == 'IDENTIFICADOR':
            return str(nodo['valor'])

        if t == 'ACCESO':
            return str(nodo.get('nombre', nodo.get('valor', '?')))

        if t == 'NEGACION':
            src = self._expr(nodo['valor'])
            r = self._tmp()
            self._emit(f'{r} = -{src}')
            return r

        if t == 'NOT':
            src = self._expr(nodo['valor'])
            r = self._tmp()
            self._emit(f'{r} = not {src}')
            return r

        if t == 'OPERACION':
            izq = self._expr(nodo['izquierda'])
            der = self._expr(nodo['derecha'])
            op  = nodo['operador']
            r   = self._tmp()
            self._emit(f'{r} = {izq} {op} {der}')
            return r

        if t == 'LLAMADA':
            nombre = nodo['nombre']
            args   = nodo.get('argumentos', []) or []
            vals   = [self._expr(a) for a in args]
            for v in vals:
                self._emit(f'param {v}')
            r = self._tmp()
            self._emit(f'{r} = call {nombre}, {len(args)}')
            return r

        if t == 'LISTA':
            elems = [self._expr(e) for e in (nodo.get('elementos') or [])]
            r = self._tmp()
            self._emit(f'{r} = [{", ".join(elems)}]')
            return r

        # fallback
        return _valor_expr(nodo)

    # ── sentencias ────────────────────────────

    def _stmt(self, nodo):
        if nodo is None or not isinstance(nodo, dict):
            return
        t = nodo.get('tipo', '')

        if t == 'ASIGNACION':
            nombre = nodo['nombre']
            op     = nodo.get('operador', '=')
            val    = self._expr(nodo['valor'])
            if op == '=':
                self._emit(f'{nombre} = {val}')
            else:
                real = op[:-1]
                tmp  = self._tmp()
                self._emit(f'{tmp} = {nombre} {real} {val}')
                self._emit(f'{nombre} = {tmp}')

        elif t == 'SI':
            ramas  = nodo.get('ramas', []) or []
            l_fin  = self._lbl()
            l_sigs = [self._lbl() for _ in range(len(ramas))]
            l_sigs[-1] = l_fin if ramas else l_fin

            for i, rama in enumerate(ramas):
                cond = rama.get('condicion')
                if cond is not None:
                    tc = self._expr(cond)
                    dest = l_sigs[i]
                    self._emit(f'if_false {tc} goto {dest}')
                for s in (rama.get('cuerpo') or []):
                    self._stmt(s)
                if i < len(ramas) - 1:
                    self._emit(f'goto {l_fin}')
                self._emit(f'{l_sigs[i]}:')

        elif t == 'MIENTRAS':
            l_ini = self._lbl()
            l_fin = self._lbl()
            self._emit(f'{l_ini}:')
            tc = self._expr(nodo['condicion'])
            self._emit(f'if_false {tc} goto {l_fin}')
            for s in (nodo.get('cuerpo') or []):
                self._stmt(s)
            self._emit(f'goto {l_ini}')
            self._emit(f'{l_fin}:')

        elif t == 'PARA':
            var   = nodo['variable']
            it    = self._expr(nodo['iterable'])
            titer = self._tmp()
            thas  = self._tmp()
            l_ini = self._lbl()
            l_fin = self._lbl()
            self._emit(f'{titer} = iter({it})')
            self._emit(f'{l_ini}:')
            self._emit(f'{thas} = has_next {titer}')
            self._emit(f'if_false {thas} goto {l_fin}')
            self._emit(f'{var} = next {titer}')
            for s in (nodo.get('cuerpo') or []):
                self._stmt(s)
            self._emit(f'goto {l_ini}')
            self._emit(f'{l_fin}:')

        elif t == 'FUNCION':
            nombre = nodo['nombre']
            params = nodo.get('parametros') or []
            self._emit(f'begin_func {nombre}({", ".join(params)})')
            for s in (nodo.get('cuerpo') or []):
                self._stmt(s)
            self._emit(f'end_func {nombre}')

        elif t == 'CLASE':
            nombre = nodo['nombre']
            self._emit(f'begin_class {nombre}')
            for s in (nodo.get('cuerpo') or []):
                self._stmt(s)
            self._emit(f'end_class {nombre}')

        elif t == 'RETORNO':
            if nodo.get('valor'):
                val = self._expr(nodo['valor'])
                self._emit(f'return {val}')
            else:
                self._emit('return')

        elif t == 'TRY':
            l_ok  = self._lbl()
            l_err = self._lbl()
            self._emit(f'try_begin {l_err}')
            for s in (nodo.get('cuerpo') or []):
                self._stmt(s)
            self._emit(f'goto {l_ok}')
            self._emit(f'{l_err}:')
            for rama in (nodo.get('ramas') or []):
                exc = rama.get('excepcion') or 'Exception'
                self._emit(f'catch {exc}')
                for s in (rama.get('cuerpo') or []):
                    self._stmt(s)
            for s in (nodo.get('finally_cuerpo') or []):
                self._stmt(s)
            self._emit(f'{l_ok}:')

        elif isinstance(nodo, dict):
            # expression statement (llamada suelta, etc.)
            self._expr(nodo)


# ─────────────────────────────────────────────
# 2. Generador de Código Basado en Pila
# ─────────────────────────────────────────────

class GeneradorPila:
    """
    Genera código basado en pila (similar a JVM / CPython bytecode).

    Instrucciones principales:
        PUSH v      — apila el valor v
        LOAD x      — apila el valor de la variable x
        STORE x     — desapila y guarda en x
        ADD/SUB/… — desapila dos valores, opera y apila resultado
        CALL f n    — llama f con n argumentos de la pila
        RETURN      — retorna el tope de la pila
        IF_FALSE L  — desapila; salta a L si el valor es falso
        GOTO L      — salto incondicional
        LABEL L     — define la etiqueta L
        GET_ITER    — convierte tope en iterador
        FOR_ITER L  — avanza el iterador o salta a L
    """

    def __init__(self):
        self._instrucciones = []
        self._l = 0

    def _lbl(self):
        self._l += 1
        return f'L{self._l}'

    def _emit(self, s, ind=0):
        self._instrucciones.append('  ' * ind + s)

    def generar(self, ast):
        self._instrucciones = []
        self._l = 0
        if ast and isinstance(ast, dict) and ast.get('tipo') == 'PROGRAMA':
            for stmt in ast.get('cuerpo', []):
                self._stmt(stmt)
        return list(self._instrucciones)

    # ── expresiones ───────────────────────────

    def _expr(self, nodo, ind=0):
        if nodo is None:
            self._emit('PUSH None', ind); return
        if not isinstance(nodo, dict):
            self._emit(f'PUSH {nodo}', ind); return

        t = nodo.get('tipo', '')

        if t == 'NUMERO':
            self._emit(f'PUSH {nodo["valor"]}', ind)
        elif t == 'CADENA':
            self._emit(f'PUSH {repr(nodo["valor"])}', ind)
        elif t == 'CONSTANTE':
            self._emit(f'PUSH {nodo["valor"]}', ind)
        elif t == 'IDENTIFICADOR':
            self._emit(f'LOAD {nodo["valor"]}', ind)
        elif t == 'ACCESO':
            self._emit(f'LOAD {nodo.get("nombre", nodo.get("valor", "?"))}', ind)
        elif t == 'NEGACION':
            self._expr(nodo['valor'], ind)
            self._emit('NEG', ind)
        elif t == 'NOT':
            self._expr(nodo['valor'], ind)
            self._emit('NOT', ind)
        elif t == 'OPERACION':
            self._expr(nodo['izquierda'], ind)
            self._expr(nodo['derecha'], ind)
            op_instr = _OP_NOMBRES.get(nodo['operador'], f'OP_{nodo["operador"].upper()}')
            self._emit(op_instr, ind)
        elif t == 'LLAMADA':
            nombre = nodo['nombre']
            args   = nodo.get('argumentos') or []
            for a in args:
                self._expr(a, ind)
            self._emit(f'CALL {nombre} {len(args)}', ind)
        elif t == 'LISTA':
            elems = nodo.get('elementos') or []
            for e in elems:
                self._expr(e, ind)
            self._emit(f'BUILD_LIST {len(elems)}', ind)
        else:
            self._emit(f'PUSH {_valor_expr(nodo)}', ind)

    # ── sentencias ────────────────────────────

    def _stmt(self, nodo, ind=0):
        if nodo is None or not isinstance(nodo, dict):
            return
        t = nodo.get('tipo', '')

        if t == 'ASIGNACION':
            nombre = nodo['nombre']
            op     = nodo.get('operador', '=')
            if op == '=':
                self._expr(nodo['valor'], ind)
                self._emit(f'STORE {nombre}', ind)
            else:
                self._emit(f'LOAD {nombre}', ind)
                self._expr(nodo['valor'], ind)
                op_instr = _OP_NOMBRES.get(op[:-1], f'OP_{op[:-1].upper()}')
                self._emit(op_instr, ind)
                self._emit(f'STORE {nombre}', ind)

        elif t == 'SI':
            ramas = nodo.get('ramas') or []
            l_fin = self._lbl()
            for i, rama in enumerate(ramas):
                l_sig = self._lbl() if i < len(ramas) - 1 else l_fin
                cond  = rama.get('condicion')
                if cond is not None:
                    self._expr(cond, ind)
                    self._emit(f'IF_FALSE {l_sig}', ind)
                for s in (rama.get('cuerpo') or []):
                    self._stmt(s, ind + 1)
                if i < len(ramas) - 1:
                    self._emit(f'GOTO {l_fin}', ind)
                self._emit(f'LABEL {l_sig}', ind)

        elif t == 'MIENTRAS':
            l_ini = self._lbl()
            l_fin = self._lbl()
            self._emit(f'LABEL {l_ini}', ind)
            self._expr(nodo['condicion'], ind)
            self._emit(f'IF_FALSE {l_fin}', ind)
            for s in (nodo.get('cuerpo') or []):
                self._stmt(s, ind + 1)
            self._emit(f'GOTO {l_ini}', ind)
            self._emit(f'LABEL {l_fin}', ind)

        elif t == 'PARA':
            var   = nodo['variable']
            l_ini = self._lbl()
            l_fin = self._lbl()
            self._expr(nodo['iterable'], ind)
            self._emit('GET_ITER', ind)
            self._emit(f'LABEL {l_ini}', ind)
            self._emit(f'FOR_ITER {l_fin}', ind)
            self._emit(f'STORE {var}', ind)
            for s in (nodo.get('cuerpo') or []):
                self._stmt(s, ind + 1)
            self._emit(f'GOTO {l_ini}', ind)
            self._emit(f'LABEL {l_fin}', ind)

        elif t == 'FUNCION':
            nombre = nodo['nombre']
            params = nodo.get('parametros') or []
            self._emit(f'MAKE_FUNC {nombre}', ind)
            for p in params:
                self._emit(f'LOAD_PARAM {p}', ind + 1)
            for s in (nodo.get('cuerpo') or []):
                self._stmt(s, ind + 1)
            self._emit('END_FUNC', ind)

        elif t == 'CLASE':
            nombre = nodo['nombre']
            self._emit(f'MAKE_CLASS {nombre}', ind)
            for s in (nodo.get('cuerpo') or []):
                self._stmt(s, ind + 1)
            self._emit('END_CLASS', ind)

        elif t == 'RETORNO':
            if nodo.get('valor'):
                self._expr(nodo['valor'], ind)
            else:
                self._emit('PUSH None', ind)
            self._emit('RETURN', ind)

        elif t == 'TRY':
            l_err = self._lbl()
            l_ok  = self._lbl()
            self._emit(f'SETUP_EXCEPT {l_err}', ind)
            for s in (nodo.get('cuerpo') or []):
                self._stmt(s, ind + 1)
            self._emit('POP_EXCEPT', ind)
            self._emit(f'GOTO {l_ok}', ind)
            self._emit(f'LABEL {l_err}', ind)
            for rama in (nodo.get('ramas') or []):
                exc = rama.get('excepcion') or 'Exception'
                self._emit(f'MATCH_EXCEPT {exc}', ind)
                for s in (rama.get('cuerpo') or []):
                    self._stmt(s, ind + 1)
            for s in (nodo.get('finally_cuerpo') or []):
                self._stmt(s, ind)
            self._emit(f'LABEL {l_ok}', ind)

        elif isinstance(nodo, dict):
            self._expr(nodo, ind)
            self._emit('POP', ind)


# ─────────────────────────────────────────────
# 3. Generador de Código de Máquina (pseudo-ensamblador)
# ─────────────────────────────────────────────

class GeneradorCodigoMaquina:
    """
    Genera pseudo-ensamblador con registros de CPU virtuales.

    Instrucciones:
        LOAD  Rx, var     — carga variable en registro
        LOAD_IMM Rx, val  — carga inmediato en registro
        STORE var, Rx     — guarda registro en variable
        ADD/SUB/MUL/DIV Rx, Ry, Rz
        CMP   Rx, Ry      — comparación (actualiza flags)
        JMP   L           — salto incondicional
        JNE   L           — salta si no igual
        JEQ   L           — salta si igual
        JLT/JGT/JLE/JGE  — saltos condicionales
        PUSH  Rx          — apila registro
        POP   Rx          — desapila en registro
        CALL  f           — llama función
        RET               — retorna
    """

    def __init__(self):
        self._instrucciones = []
        self._rc = 0
        self._lc = 0

    def _reg(self):
        self._rc += 1
        return f'R{self._rc}'

    def _lbl(self):
        self._lc += 1
        return f'L{self._lc}'

    def _emit(self, s):
        self._instrucciones.append(s)

    def generar(self, ast):
        self._instrucciones = []
        self._rc = 0
        self._lc = 0
        if ast and isinstance(ast, dict) and ast.get('tipo') == 'PROGRAMA':
            for stmt in ast.get('cuerpo', []):
                self._stmt(stmt)
        return list(self._instrucciones)

    # ── expresiones ───────────────────────────

    def _expr(self, nodo):
        if nodo is None:
            r = self._reg()
            self._emit(f'LOAD_IMM {r}, None')
            return r
        if not isinstance(nodo, dict):
            r = self._reg()
            self._emit(f'LOAD_IMM {r}, {nodo}')
            return r

        t = nodo.get('tipo', '')

        if t in ('NUMERO', 'CONSTANTE'):
            r = self._reg()
            self._emit(f'LOAD_IMM {r}, {nodo["valor"]}')
            return r

        if t == 'CADENA':
            r = self._reg()
            self._emit(f'LOAD_IMM {r}, {repr(nodo["valor"])}')
            return r

        if t == 'IDENTIFICADOR':
            r = self._reg()
            self._emit(f'LOAD {r}, {nodo["valor"]}')
            return r

        if t == 'ACCESO':
            r = self._reg()
            self._emit(f'LOAD {r}, {nodo.get("nombre", nodo.get("valor", "?"))}')
            return r

        if t == 'NEGACION':
            rs  = self._expr(nodo['valor'])
            r   = self._reg()
            self._emit(f'NEG {r}, {rs}')
            return r

        if t == 'NOT':
            rs = self._expr(nodo['valor'])
            r  = self._reg()
            self._emit(f'NOT {r}, {rs}')
            return r

        if t == 'OPERACION':
            r1   = self._expr(nodo['izquierda'])
            r2   = self._expr(nodo['derecha'])
            r    = self._reg()
            op   = nodo['operador']
            instr = _OP_NOMBRES.get(op, 'OP')
            self._emit(f'{instr} {r}, {r1}, {r2}')
            return r

        if t == 'LLAMADA':
            nombre  = nodo['nombre']
            args    = nodo.get('argumentos') or []
            arg_regs = [self._expr(a) for a in args]
            for ar in arg_regs:
                self._emit(f'PUSH {ar}')
            r = self._reg()
            self._emit(f'CALL {nombre}')
            self._emit(f'POP {r}')
            return r

        if t == 'LISTA':
            elems = nodo.get('elementos') or []
            regs  = [self._expr(e) for e in elems]
            for er in regs:
                self._emit(f'PUSH {er}')
            r = self._reg()
            self._emit(f'BUILD_LIST {r}, {len(elems)}')
            return r

        r = self._reg()
        self._emit(f'LOAD_IMM {r}, {_valor_expr(nodo)}')
        return r

    # ── sentencias ────────────────────────────

    def _stmt(self, nodo):
        if nodo is None or not isinstance(nodo, dict):
            return
        t = nodo.get('tipo', '')

        if t == 'ASIGNACION':
            nombre = nodo['nombre']
            op     = nodo.get('operador', '=')
            r      = self._expr(nodo['valor'])
            if op != '=':
                r_var  = self._reg()
                r_res  = self._reg()
                self._emit(f'LOAD {r_var}, {nombre}')
                instr = _OP_ARITM.get(op[:-1], 'OP')
                self._emit(f'{instr} {r_res}, {r_var}, {r}')
                r = r_res
            self._emit(f'STORE {nombre}, {r}')

        elif t == 'SI':
            ramas = nodo.get('ramas') or []
            l_fin = self._lbl()
            for i, rama in enumerate(ramas):
                cond = rama.get('condicion')
                l_sig = self._lbl()
                if cond is not None:
                    rc = self._expr(cond)
                    self._emit(f'CMP {rc}, #true')
                    self._emit(f'JNE {l_sig}')
                for s in (rama.get('cuerpo') or []):
                    self._stmt(s)
                if i < len(ramas) - 1:
                    self._emit(f'JMP {l_fin}')
                self._emit(f'{l_sig}:')
            self._emit(f'{l_fin}:')

        elif t == 'MIENTRAS':
            l_ini = self._lbl()
            l_fin = self._lbl()
            self._emit(f'{l_ini}:')
            rc = self._expr(nodo['condicion'])
            self._emit(f'CMP {rc}, #false')
            self._emit(f'JEQ {l_fin}')
            for s in (nodo.get('cuerpo') or []):
                self._stmt(s)
            self._emit(f'JMP {l_ini}')
            self._emit(f'{l_fin}:')

        elif t == 'PARA':
            var   = nodo['variable']
            l_ini = self._lbl()
            l_fin = self._lbl()
            r_it  = self._expr(nodo['iterable'])
            r_iter = self._reg()
            r_has  = self._reg()
            r_val  = self._reg()
            self._emit(f'GET_ITER {r_iter}, {r_it}')
            self._emit(f'{l_ini}:')
            self._emit(f'HAS_NEXT {r_has}, {r_iter}')
            self._emit(f'CMP {r_has}, #false')
            self._emit(f'JEQ {l_fin}')
            self._emit(f'NEXT {r_val}, {r_iter}')
            self._emit(f'STORE {var}, {r_val}')
            for s in (nodo.get('cuerpo') or []):
                self._stmt(s)
            self._emit(f'JMP {l_ini}')
            self._emit(f'{l_fin}:')

        elif t == 'FUNCION':
            nombre = nodo['nombre']
            params = nodo.get('parametros') or []
            self._emit(f'; ── función {nombre} ──────────────────────────')
            self._emit(f'{nombre}:')
            for p in params:
                rp = self._reg()
                self._emit(f'POP {rp}')
                self._emit(f'STORE {p}, {rp}')
            for s in (nodo.get('cuerpo') or []):
                self._stmt(s)
            self._emit('RET')

        elif t == 'CLASE':
            nombre = nodo['nombre']
            self._emit(f'; ── clase {nombre} ──────────────────────────')
            for s in (nodo.get('cuerpo') or []):
                self._stmt(s)

        elif t == 'RETORNO':
            if nodo.get('valor'):
                r = self._expr(nodo['valor'])
                self._emit(f'PUSH {r}')
            else:
                self._emit('PUSH #none')
            self._emit('RET')

        elif t == 'TRY':
            l_err = self._lbl()
            l_ok  = self._lbl()
            self._emit(f'SETUP_HANDLER {l_err}')
            for s in (nodo.get('cuerpo') or []):
                self._stmt(s)
            self._emit('CLEAR_HANDLER')
            self._emit(f'JMP {l_ok}')
            self._emit(f'{l_err}:')
            for rama in (nodo.get('ramas') or []):
                exc = rama.get('excepcion') or 'Exception'
                re  = self._reg()
                self._emit(f'MATCH_EXCEPT {re}, {exc}')
                for s in (rama.get('cuerpo') or []):
                    self._stmt(s)
            for s in (nodo.get('finally_cuerpo') or []):
                self._stmt(s)
            self._emit(f'{l_ok}:')

        elif isinstance(nodo, dict):
            self._expr(nodo)
