# compiler/optimizer.py
"""
Optimizador Peephole para código basado en pila.

Aplica una ventana deslizante sobre las instrucciones generadas y elimina o
condensa patrones inútiles. Es la técnica estándar usada en JVM y CPython.

Optimizaciones implementadas:
  1. Constant Folding   — PUSH n + PUSH m + ADD/SUB/MUL/DIV  →  PUSH resultado
  2. Dead GOTO          — GOTO Lx seguido inmediatamente de LABEL Lx  →  solo LABEL Lx
  3. Redundant LOAD-STORE — LOAD x + STORE x (sin uso intermedio)  →  eliminado
  4. Dead Code          — instrucciones entre GOTO incondicional y siguiente LABEL
  5. Double NEG         — NEG + NEG  →  eliminado
  6. Push-Pop cancel    — PUSH v + POP (sin usar el valor)  →  eliminado
"""

import re as _re

_RE_PUSH_NUM  = _re.compile(r'^\s*PUSH\s+(-?\d+(?:\.\d+)?)\s*$')
_RE_PUSH_ANY  = _re.compile(r'^\s*PUSH\s+(.+)\s*$')
_RE_LOAD      = _re.compile(r'^\s*LOAD\s+(\w+)\s*$')
_RE_STORE     = _re.compile(r'^\s*STORE\s+(\w+)\s*$')
_RE_LABEL     = _re.compile(r'^\s*LABEL\s+(L\d+)\s*$')
_RE_GOTO      = _re.compile(r'^\s*GOTO\s+(L\d+)\s*$')

_ARITM_OPS = {'ADD', 'SUB', 'MUL', 'DIV', 'IDIV', 'MOD'}

_OP_FN = {
    'ADD':  lambda a, b: a + b,
    'SUB':  lambda a, b: a - b,
    'MUL':  lambda a, b: a * b,
    'DIV':  lambda a, b: a / b if b != 0 else None,
    'IDIV': lambda a, b: int(a // b) if b != 0 else None,
    'MOD':  lambda a, b: a % b if b != 0 else None,
}


def _core(s):
    """Devuelve la instrucción sin sangría."""
    return s.strip()


# ─────────────────────────────────────────────
# Pase 1: Constant Folding
# ─────────────────────────────────────────────
def _pass_constant_folding(instrs):
    result = []
    changes = []
    i = 0
    while i < len(instrs):
        if i + 2 < len(instrs):
            m1 = _RE_PUSH_NUM.match(instrs[i])
            m2 = _RE_PUSH_NUM.match(instrs[i + 1])
            op = _core(instrs[i + 2])
            if m1 and m2 and op in _OP_FN:
                a, b = float(m1.group(1)), float(m2.group(1))
                fn = _OP_FN[op]
                val = fn(a, b)
                if val is not None:
                    val = int(val) if float(val) == int(val) else val
                    nuevo = f'PUSH {val}'
                    changes.append({
                        'tipo': 'Constant Folding',
                        'original': [instrs[i], instrs[i+1], instrs[i+2]],
                        'resultado': [nuevo],
                        'descripcion': f'{m1.group(1)} {op} {m2.group(1)} = {val}'
                    })
                    result.append(nuevo)
                    i += 3
                    continue
        result.append(instrs[i])
        i += 1
    return result, changes


# ─────────────────────────────────────────────
# Pase 2: Dead GOTO (goto L seguido de label L)
# ─────────────────────────────────────────────
def _pass_dead_goto(instrs):
    result = []
    changes = []
    i = 0
    while i < len(instrs):
        mg = _RE_GOTO.match(instrs[i])
        if mg and i + 1 < len(instrs):
            ml = _RE_LABEL.match(instrs[i + 1])
            if ml and mg.group(1) == ml.group(1):
                changes.append({
                    'tipo': 'Dead GOTO',
                    'original': [instrs[i], instrs[i+1]],
                    'resultado': [instrs[i+1]],
                    'descripcion': f'GOTO a etiqueta inmediata eliminado'
                })
                result.append(instrs[i + 1])
                i += 2
                continue
        result.append(instrs[i])
        i += 1
    return result, changes


# ─────────────────────────────────────────────
# Pase 3: Dead Code (instrucciones después de GOTO hasta siguiente LABEL)
# ─────────────────────────────────────────────
def _pass_dead_code(instrs):
    result = []
    changes = []
    i = 0
    while i < len(instrs):
        result.append(instrs[i])
        if _RE_GOTO.match(instrs[i]):
            dead = []
            j = i + 1
            while j < len(instrs) and not _RE_LABEL.match(instrs[j]):
                dead.append(instrs[j])
                j += 1
            if dead:
                changes.append({
                    'tipo': 'Dead Code',
                    'original': dead,
                    'resultado': [],
                    'descripcion': f'{len(dead)} instrucción(es) inalcanzable(s) eliminada(s)'
                })
                i = j
                continue
        i += 1
    return result, changes


# ─────────────────────────────────────────────
# Pase 4: Redundant LOAD-STORE (load x; store x)
# ─────────────────────────────────────────────
def _pass_load_store(instrs):
    result = []
    changes = []
    i = 0
    while i < len(instrs):
        if i + 1 < len(instrs):
            ml = _RE_LOAD.match(instrs[i])
            ms = _RE_STORE.match(instrs[i + 1])
            if ml and ms and ml.group(1) == ms.group(1):
                changes.append({
                    'tipo': 'Redundant LOAD-STORE',
                    'original': [instrs[i], instrs[i+1]],
                    'resultado': [],
                    'descripcion': f'LOAD y STORE de misma variable "{ml.group(1)}" eliminados'
                })
                i += 2
                continue
        result.append(instrs[i])
        i += 1
    return result, changes


# ─────────────────────────────────────────────
# Pase 5: Double NEG cancellation
# ─────────────────────────────────────────────
def _pass_double_neg(instrs):
    result = []
    changes = []
    i = 0
    while i < len(instrs):
        if (i + 1 < len(instrs) and
                _core(instrs[i]) == 'NEG' and _core(instrs[i+1]) == 'NEG'):
            changes.append({
                'tipo': 'Double NEG',
                'original': [instrs[i], instrs[i+1]],
                'resultado': [],
                'descripcion': 'Doble negación cancelada'
            })
            i += 2
            continue
        result.append(instrs[i])
        i += 1
    return result, changes


# ─────────────────────────────────────────────
# API pública
# ─────────────────────────────────────────────

def optimizar(instrucciones_pila):
    """
    Recibe la lista de instrucciones de pila y devuelve:
      (instrucciones_originales, instrucciones_optimizadas, lista_de_cambios)
    """
    originales = list(instrucciones_pila)
    todos_cambios = []

    actual = list(originales)

    for pase in [
        _pass_constant_folding,
        _pass_dead_goto,
        _pass_dead_code,
        _pass_load_store,
        _pass_double_neg,
        # segunda pasada de constant folding por si se crearon nuevas oportunidades
        _pass_constant_folding,
        _pass_dead_goto,
    ]:
        actual, cambios = pase(actual)
        todos_cambios.extend(cambios)

    return originales, actual, todos_cambios
