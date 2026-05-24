import ply.lex as lex

PALABRAS_CLAVE = {
    'False', 'None', 'True', 'and', 'as', 'assert', 'async', 'await',
    'break', 'class', 'continue', 'def', 'del', 'elif', 'else', 'except',
    'finally', 'for', 'from', 'global', 'if', 'import', 'in', 'is',
    'lambda', 'nonlocal', 'not', 'or', 'pass', 'raise', 'return', 'try',
    'while', 'with', 'yield',
}

TIPOS_BUILTIN = {
    'int', 'float', 'str', 'bool', 'list', 'dict', 'tuple', 'set',
    'bytes', 'bytearray', 'memoryview', 'complex', 'frozenset',
    'print', 'input', 'len', 'range', 'type', 'isinstance', 'enumerate',
    'zip', 'map', 'filter', 'sorted', 'reversed', 'open', 'super',
    'abs', 'all', 'any', 'bin', 'callable', 'chr', 'compile', 'delattr',
    'dir', 'divmod', 'eval', 'exec', 'format', 'getattr', 'globals',
    'hasattr', 'hash', 'help', 'hex', 'id', 'issubclass', 'iter',
    'locals', 'max', 'min', 'next', 'object', 'oct', 'ord', 'pow',
    'property', 'repr', 'round', 'setattr', 'slice', 'staticmethod',
    'sum', 'vars', 'classmethod',
    'Exception', 'ValueError', 'TypeError', 'KeyError', 'IndexError',
    'AttributeError', 'RuntimeError', 'StopIteration', 'OSError',
    'FileNotFoundError', 'PermissionError', 'ImportError', 'NameError',
    'ZeroDivisionError', 'NotImplementedError', 'AssertionError',
    'append', 'extend', 'insert', 'remove', 'pop', 'clear', 'copy',
    'count', 'index', 'sort', 'reverse', 'update', 'get', 'keys',
    'values', 'items', 'upper', 'lower', 'strip', 'split', 'join',
    'replace', 'find', 'startswith', 'endswith',
}

tokens = (
    'NUMERO', 'CADENA', 'IDENTIFICADOR', 'PALABRA_CLAVE',
    'BUILTIN', 'OPERADOR', 'SIMBOLO', 'COMENTARIO', 'ESPACIO', 'ERROR',
)


def t_CADENA(t):
    r'"""[\s\S]*?"""|\'\'\'[\s\S]*?\'\'\'|"(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\''
    return t

def t_COMENTARIO(t):
    r'\#[^\n]*'
    return t

def t_NUMERO(t):
    r'\d+\.\d*|\.\d+|\d+'
    return t

def t_OPERADOR(t):
    r'==|!=|<=|>=|//=|<<=|>>=|\*\*=|//|<<|>>|\*\*|\+=|-=|\*=|/=|%=|->|:=|[+\-*/%=<>&|^~@]'
    return t

def t_SIMBOLO(t):
    r'[(){}\[\]:;,.]'
    return t

def t_ESPACIO(t):
    r'[ \t]+'
    pass

def t_IDENTIFICADOR(t):
    r'[a-zA-Z_]\w*'
    if t.value in PALABRAS_CLAVE:
        t.type = 'PALABRA_CLAVE'
    elif t.value in TIPOS_BUILTIN:
        t.type = 'BUILTIN'
    return t

def t_error(t):
    t.type  = 'ERROR'
    t.value = t.value[0]
    t.lexer.skip(1)
    return t


_ply_lexer = lex.lex(debug=False, errorlog=lex.NullLogger())


def tokenizar(codigo_fuente):
    """Convierte el código fuente en tokens (tipo, valor, línea), incluyendo INDENT/DEDENT."""
    lineas = codigo_fuente.split('\n')
    tokens_por_linea  = []
    comentarios_sueltos = []

    for num_linea, linea in enumerate(lineas, 1):
        stripped = linea.lstrip()
        if not stripped:
            continue
        if stripped.startswith('#'):
            _ply_lexer.input(stripped)
            toks = _escanear(num_linea)
            if toks:
                comentarios_sueltos.append((num_linea, toks))
            continue
        espacios = len(linea) - len(stripped)
        _ply_lexer.input(stripped)
        toks = _escanear(num_linea)
        if toks:
            tokens_por_linea.append((espacios, num_linea, toks))

    resultado   = []
    pila_indent = [0]

    for nivel_espacios, num_linea, toks_linea in tokens_por_linea:
        while comentarios_sueltos and comentarios_sueltos[0][0] <= num_linea:
            _, ctoks = comentarios_sueltos.pop(0)
            resultado.extend(ctoks)

        nivel_actual = pila_indent[-1]
        if nivel_espacios > nivel_actual:
            pila_indent.append(nivel_espacios)
            resultado.append(('INDENT', '{', num_linea))
        elif nivel_espacios < nivel_actual:
            while pila_indent[-1] > nivel_espacios:
                pila_indent.pop()
                resultado.append(('DEDENT', '}', num_linea))

        resultado.extend(toks_linea)
        resultado.append(('NUEVA_LINEA', '\n', num_linea))

    for _, ctoks in comentarios_sueltos:
        resultado.extend(ctoks)

    while len(pila_indent) > 1:
        pila_indent.pop()
        resultado.append(('DEDENT', '}', 0))

    return resultado


def _escanear(num_linea):
    return [(tok.type, tok.value, num_linea) for tok in _ply_lexer]


def obtener_descripcion(tipo):
    return {
        'NUMERO':        'Numero',
        'IDENTIFICADOR': 'Identificador',
        'PALABRA_CLAVE': 'Palabra clave',
        'BUILTIN':       'Funcion built-in',
        'OPERADOR':      'Operador',
        'SIMBOLO':       'Simbolo',
        'CADENA':        'Cadena de texto',
        'COMENTARIO':    'Comentario',
        'INDENT':        'Inicio bloque',
        'DEDENT':        'Fin bloque',
        'NUEVA_LINEA':   'Nueva linea',
        'ERROR':         'Error lexico',
    }.get(tipo, tipo)
