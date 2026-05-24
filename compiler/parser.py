# compiler/parser.py
# Segunda fase del compilador: verifica que los tokens formen oraciones válidas del lenguaje
# y construye el Árbol Sintáctico Abstracto (AST) que representa la estructura del programa.
# Usa PLY yacc, que construye un parser LALR(1) a partir de las reglas de gramática de abajo.

import re as _re
import ply.yacc as yacc

# Tipos de token que la gramática puede referenciar
# Cada nombre aquí corresponde a un símbolo que aparecerá en las reglas de producción.
tokens = (
    'NUMERO', 'CADENA', 'IDENTIFICADOR',
    'PLUS', 'MINUS', 'TIMES', 'DIVIDE', 'FLOORDIV', 'MOD', 'POW',
    'EQ', 'NEQ', 'LT', 'GT', 'LE', 'GE',
    'ASSIGN', 'PLUSEQ', 'MINUSEQ', 'TIMESEQ', 'DIVEQ',
    'FLOORDIVEQ', 'MODEQ', 'POWEQ',
    'BITAND', 'BITOR', 'BITXOR', 'BITNOT', 'LSHIFT', 'RSHIFT', 'AT',
    'ARROW', 'WALRUS',
    'LPAREN', 'RPAREN', 'LBRACKET', 'RBRACKET', 'LBRACE', 'RBRACE',
    'COLON', 'COMMA', 'DOT', 'SEMICOLON',
    'INDENT', 'DEDENT', 'NEWLINE',
    'IF', 'ELIF', 'ELSE', 'WHILE', 'FOR', 'IN',
    'DEF', 'CLASS', 'RETURN', 'IMPORT', 'FROM',
    'TRY', 'EXCEPT', 'FINALLY', 'WITH', 'AS',
    'RAISE', 'DEL', 'GLOBAL', 'NONLOCAL', 'ASSERT', 'LAMBDA',
    'BREAK', 'CONTINUE', 'PASS', 'YIELD',
    'AND', 'OR', 'NOT', 'IS', 'NOT_IN', 'IS_NOT',
    'TRUE', 'FALSE', 'NONE',
    'ASYNC', 'AWAIT',
)

# Tabla de precedencia de operadores
# Define cuál operador "gana" cuando hay ambigüedad.
# Se listan de menor a mayor prioridad; 'left'/'right' indica la asociatividad.
precedence = (
    ('left',  'OR'),
    ('left',  'AND'),
    ('right', 'NOT'),
    ('left',  'IN', 'NOT_IN', 'IS', 'IS_NOT', 'LT', 'GT', 'LE', 'GE', 'EQ', 'NEQ'),
    ('left',  'BITOR'),
    ('left',  'BITXOR'),
    ('left',  'BITAND'),
    ('left',  'LSHIFT', 'RSHIFT'),
    ('left',  'PLUS', 'MINUS'),
    ('left',  'TIMES', 'DIVIDE', 'FLOORDIV', 'MOD', 'AT'),
    ('right', 'UMINUS', 'UPLUS', 'BITNOT'),
    ('right', 'POW'),
    ('left',  'DOT', 'LBRACKET'),
    ('left',  'LPAREN'),
)


start = 'programa'

# Tablas de conversión para el adaptador de tokens
# El léxico produce PALABRA_CLAVE/OPERADOR/SIMBOLO; el parser necesita IF/PLUS/LPAREN, etc.

_KW_MAP = {
    'if': 'IF', 'elif': 'ELIF', 'else': 'ELSE',
    'while': 'WHILE', 'for': 'FOR', 'in': 'IN',
    'def': 'DEF', 'class': 'CLASS', 'return': 'RETURN',
    'import': 'IMPORT', 'from': 'FROM',
    'try': 'TRY', 'except': 'EXCEPT', 'finally': 'FINALLY',
    'with': 'WITH', 'as': 'AS',
    'raise': 'RAISE', 'del': 'DEL', 'global': 'GLOBAL',
    'nonlocal': 'NONLOCAL', 'assert': 'ASSERT', 'lambda': 'LAMBDA',
    'break': 'BREAK', 'continue': 'CONTINUE', 'pass': 'PASS', 'yield': 'YIELD',
    'and': 'AND', 'or': 'OR', 'not': 'NOT', 'is': 'IS',
    'True': 'TRUE', 'False': 'FALSE', 'None': 'NONE',
    'async': 'ASYNC', 'await': 'AWAIT',
}

_OP_MAP = {
    '+': 'PLUS', '-': 'MINUS', '*': 'TIMES', '/': 'DIVIDE',
    '//': 'FLOORDIV', '%': 'MOD', '**': 'POW',
    '==': 'EQ', '!=': 'NEQ', '<': 'LT', '>': 'GT', '<=': 'LE', '>=': 'GE',
    '=': 'ASSIGN', '+=': 'PLUSEQ', '-=': 'MINUSEQ', '*=': 'TIMESEQ',
    '/=': 'DIVEQ', '//=': 'FLOORDIVEQ', '%=': 'MODEQ', '**=': 'POWEQ',
    '->': 'ARROW', ':=': 'WALRUS',
    '&': 'BITAND', '|': 'BITOR', '^': 'BITXOR', '~': 'BITNOT',
    '<<': 'LSHIFT', '>>': 'RSHIFT', '@': 'AT',
}

_SYM_MAP = {
    '(': 'LPAREN', ')': 'RPAREN',
    '[': 'LBRACKET', ']': 'RBRACKET',
    '{': 'LBRACE',  '}': 'RBRACE',
    ':': 'COLON', ',': 'COMMA', '.': 'DOT', ';': 'SEMICOLON',
}


# Adaptador de tokens
# Convierte la lista de tuplas del léxico al formato de objetos que PLY yacc espera.

class _LexToken:
    """Objeto token mínimo compatible con PLY yacc."""
    __slots__ = ('type', 'value', 'lineno', 'lexpos', 'lexer')

    def __init__(self, tipo, valor, linea):
        self.type   = tipo
        self.value  = valor
        self.lineno = linea
        self.lexpos = 0
        self.lexer  = None


_adaptador_activo = None  # referencia global al adaptador en uso (para push-back en p_error)


class _LexerAdapter:
    """
    Traduce la lista plana de tokens del léxico al flujo que el parser LALR espera.
    Fusiona secuencias especiales como 'not in' e 'is not' en un solo token.
    """

    def __init__(self, lista_tokens):
        self._tokens = self._convertir(lista_tokens)
        self._pos    = 0

    def _convertir(self, lista):
        """Recorre la lista original y produce la lista de objetos _LexToken."""
        result = []
        i = 0
        while i < len(lista):
            tipo, valor, linea = lista[i]

            # Los comentarios no participan en la gramática
            if tipo == 'COMENTARIO':
                i += 1
                continue

            if tipo == 'NUEVA_LINEA':
                result.append(_LexToken('NEWLINE', valor, linea))
                i += 1
                continue

            # INDENT y DEDENT pasan tal cual
            if tipo in ('INDENT', 'DEDENT'):
                result.append(_LexToken(tipo, valor, linea))
                i += 1
                continue

            if tipo == 'PALABRA_CLAVE':
                # Detecta y fusiona 'not in' (dos tokens) en uno solo
                if valor == 'not' and i + 1 < len(lista) and lista[i+1][1] == 'in':
                    result.append(_LexToken('NOT_IN', 'not in', linea))
                    i += 2
                    continue
                # Detecta y fusiona 'is not' en uno solo
                if valor == 'is' and i + 1 < len(lista) and lista[i+1][1] == 'not':
                    result.append(_LexToken('IS_NOT', 'is not', linea))
                    i += 2
                    continue
                nuevo = _KW_MAP.get(valor, 'IDENTIFICADOR')
                result.append(_LexToken(nuevo, valor, linea))
                i += 1
                continue

            if tipo == 'OPERADOR':
                nuevo = _OP_MAP.get(valor)
                if nuevo:
                    result.append(_LexToken(nuevo, valor, linea))
                i += 1
                continue

            if tipo == 'SIMBOLO':
                nuevo = _SYM_MAP.get(valor)
                if nuevo:
                    result.append(_LexToken(nuevo, valor, linea))
                i += 1
                continue

            # IDENTIFICADOR y BUILTIN son el mismo tipo para el parser
            if tipo in ('IDENTIFICADOR', 'BUILTIN'):
                result.append(_LexToken('IDENTIFICADOR', valor, linea))
                i += 1
                continue

            if tipo in ('NUMERO', 'CADENA'):
                result.append(_LexToken(tipo, valor, linea))
                i += 1
                continue

            # Tokens ERROR del léxico se ignoran en el análisis sintáctico
            i += 1

        return result

    def token(self):
        """Devuelve el siguiente token, o None si ya se agotaron todos."""
        if self._pos < len(self._tokens):
            t = self._tokens[self._pos]
            self._pos += 1
            # Actualizar profundidad de delimitadores abiertos
            if   t.type == 'LPAREN':   _paren_stack['('] += 1
            elif t.type == 'RPAREN':   _paren_stack['('] = max(0, _paren_stack['('] - 1)
            elif t.type == 'LBRACKET': _paren_stack['['] += 1
            elif t.type == 'RBRACKET': _paren_stack['['] = max(0, _paren_stack['['] - 1)
            elif t.type == 'LBRACE':   _paren_stack['{'] += 1
            elif t.type == 'RBRACE':   _paren_stack['{'] = max(0, _paren_stack['{'] - 1)
            return t
        return None

    def push_back(self):
        """Devuelve el último token consumido al flujo (retrocede un paso)."""
        if self._pos > 0:
            self._pos -= 1

    def input(self, data):
        # No se usa: los tokens ya están precargados desde el léxico
        pass

    @property
    def lineno(self):
        """Número de línea del token actual (PLY lo consulta durante errores)."""
        if self._pos < len(self._tokens):
            return self._tokens[self._pos].lineno
        if self._tokens:
            return self._tokens[-1].lineno
        return 0

    @property
    def lexpos(self):
        """Posición actual en el flujo de tokens."""
        return self._pos


# Función auxiliar

def _nombre(nodo):
    """Extrae el nombre o valor como texto de un nodo del árbol."""
    if isinstance(nodo, dict):
        return nodo.get('nombre', nodo.get('valor', ''))
    return str(nodo) if nodo else ''


# GRAMÁTICA LALR(1)
# Cada función p_X define una regla de producción.
# El docstring usa el formato BNF que PLY lee para construir las tablas internas.
# p[0] es el resultado (lado izquierdo), p[1]...p[n] son los símbolos del lado derecho.

# Nodo raíz del programa

def p_programa(p):
    # Un programa es una lista de sentencias.
    'programa : lista_stmts'
    p[0] = {'tipo': 'PROGRAMA', 'cuerpo': [s for s in (p[1] or []) if s], 'linea': 1}


# Lista de sentencias

def p_lista_stmts_multi(p):
    # Muchas sentencias seguidas.
    'lista_stmts : lista_stmts stmt'
    lst = p[1] or []
    if p[2]:
        lst = lst + [p[2]]
    p[0] = lst

def p_lista_stmts_newline(p):
    # Una línea en blanco dentro de una lista de sentencias.
    'lista_stmts : lista_stmts NEWLINE'
    p[0] = p[1] or []

def p_lista_stmts_single(p):
    # Una sola sentencia.
    'lista_stmts : stmt'
    p[0] = [p[1]] if p[1] else []

def p_lista_stmts_newline_solo(p):
    # Una línea completamente vacía.
    'lista_stmts : NEWLINE'
    p[0] = []

def p_lista_stmts_empty(p):
    # Archivo o bloque vacío.
    'lista_stmts : empty'
    p[0] = []


# Bloque indentado

def p_bloque(p):
    # Un bloque es todo lo que va indentado después de los dos puntos ":".
    'bloque : NEWLINE INDENT lista_stmts DEDENT'
    p[0] = [s for s in (p[3] or []) if s]


# Sentencias compuestas (con bloque)

def p_stmt_if(p):
    # Sentencia if con sus ramas elif/else opcionales.
    'stmt : IF expr COLON bloque cadena_elif'
    ramas = [{'tipo': 'RAMA_SI', 'condicion': p[2], 'cuerpo': p[4]}] + p[5]
    p[0] = {'tipo': 'SI', 'ramas': ramas, 'linea': p.lineno(1)}

def p_cadena_elif_elif(p):
    # Una o más ramas elif encadenadas.
    'cadena_elif : ELIF expr COLON bloque cadena_elif'
    p[0] = [{'tipo': 'RAMA_SINO_SI', 'condicion': p[2], 'cuerpo': p[4]}] + p[5]

def p_cadena_elif_else(p):
    # Rama else final.
    'cadena_elif : ELSE COLON bloque'
    p[0] = [{'tipo': 'RAMA_SINO', 'condicion': None, 'cuerpo': p[3]}]

def p_cadena_elif_empty(p):
    # if sin elif ni else.
    'cadena_elif : empty'
    p[0] = []


def p_stmt_while(p):
    # Bucle while: repite mientras la condición sea verdadera.
    'stmt : WHILE expr COLON bloque'
    p[0] = {'tipo': 'MIENTRAS', 'condicion': p[2], 'cuerpo': p[4], 'linea': p.lineno(1)}


def p_stmt_for(p):
    # Bucle for: itera sobre una secuencia con una variable.
    'stmt : FOR IDENTIFICADOR IN expr COLON bloque'
    p[0] = {'tipo': 'PARA', 'variable': p[2], 'iterable': p[4], 'cuerpo': p[6], 'linea': p.lineno(1)}


def p_stmt_def(p):
    # Definición de función sin tipo de retorno.
    'stmt : DEF IDENTIFICADOR LPAREN params RPAREN COLON bloque'
    p[0] = {'tipo': 'FUNCION', 'nombre': p[2], 'parametros': p[4], 'cuerpo': p[7], 'linea': p.lineno(1)}

def p_stmt_def_typed(p):
    # Definición de función con anotación de tipo de retorno (->).
    'stmt : DEF IDENTIFICADOR LPAREN params RPAREN ARROW expr COLON bloque'
    p[0] = {'tipo': 'FUNCION', 'nombre': p[2], 'parametros': p[4], 'cuerpo': p[9], 'linea': p.lineno(1)}


def p_stmt_class(p):
    # Definición de clase sin herencia.
    'stmt : CLASS IDENTIFICADOR COLON bloque'
    p[0] = {'tipo': 'CLASE', 'nombre': p[2], 'herencia': [], 'cuerpo': p[4], 'linea': p.lineno(1)}

def p_stmt_class_bases(p):
    # Definición de clase con una o más clases padre.
    'stmt : CLASS IDENTIFICADOR LPAREN lista_exprs RPAREN COLON bloque'
    herencia = [_nombre(e) for e in (p[4] or []) if isinstance(e, dict)]
    p[0] = {'tipo': 'CLASE', 'nombre': p[2], 'herencia': herencia, 'cuerpo': p[7], 'linea': p.lineno(1)}


def p_stmt_try(p):
    # Bloque try/except para captura de errores en tiempo de ejecución.
    'stmt : TRY COLON bloque lista_excepts finally_opt'
    p[0] = {'tipo': 'TRY', 'cuerpo': p[3], 'ramas': p[4], 'finally_cuerpo': p[5], 'linea': p.lineno(1)}

def p_lista_excepts_multi(p):
    # Múltiples cláusulas except encadenadas.
    'lista_excepts : lista_excepts except_clause'
    p[0] = p[1] + [p[2]]

def p_lista_excepts_single(p):
    # Una sola cláusula except.
    'lista_excepts : except_clause'
    p[0] = [p[1]]

def p_lista_excepts_empty(p):
    # try sin except (solo finally).
    'lista_excepts : empty'
    p[0] = []

def p_except_simple(p):
    # except sin filtrar el tipo de excepción.
    'except_clause : EXCEPT COLON bloque'
    p[0] = {'tipo': 'EXCEPT', 'excepcion': None, 'cuerpo': p[3]}

def p_except_tipo(p):
    # except que captura un tipo específico de excepción.
    'except_clause : EXCEPT expr COLON bloque'
    p[0] = {'tipo': 'EXCEPT', 'excepcion': _nombre(p[2]), 'cuerpo': p[4]}

def p_except_as(p):
    # except que captura el error y lo asigna a un nombre.
    'except_clause : EXCEPT expr AS IDENTIFICADOR COLON bloque'
    p[0] = {'tipo': 'EXCEPT', 'excepcion': _nombre(p[2]), 'alias': p[4], 'cuerpo': p[6]}

def p_finally_opt(p):
    # Bloque finally: se ejecuta siempre, haya error o no.
    'finally_opt : FINALLY COLON bloque'
    p[0] = p[3]

def p_finally_opt_empty(p):
    # try sin finally.
    'finally_opt : empty'
    p[0] = []


def p_stmt_with(p):
    # Sentencia with para gestionar recursos (archivos, conexiones, etc.).
    'stmt : WITH expr COLON bloque'
    p[0] = {'tipo': 'CON', 'expresion': p[2], 'alias': None, 'cuerpo': p[4], 'linea': p.lineno(1)}

def p_stmt_with_as(p):
    # Sentencia with que asigna el recurso a un nombre.
    'stmt : WITH expr AS IDENTIFICADOR COLON bloque'
    p[0] = {'tipo': 'CON', 'expresion': p[2], 'alias': p[4], 'cuerpo': p[6], 'linea': p.lineno(1)}


# Sentencias simples (una sola línea)

def p_stmt_assign(p):
    # Asignación simple: variable = valor.
    'stmt : expr ASSIGN expr NEWLINE'
    p[0] = {'tipo': 'ASIGNACION', 'nombre': _nombre(p[1]), 'operador': '=', 'valor': p[3], 'linea': p.lineno(2)}

def p_stmt_augassign(p):
    # Asignación compuesta: +=, -=, *=, /=, //=, %=, **=.
    '''stmt : expr PLUSEQ    expr NEWLINE
            | expr MINUSEQ   expr NEWLINE
            | expr TIMESEQ   expr NEWLINE
            | expr DIVEQ     expr NEWLINE
            | expr FLOORDIVEQ expr NEWLINE
            | expr MODEQ     expr NEWLINE
            | expr POWEQ     expr NEWLINE'''
    p[0] = {'tipo': 'ASIGNACION', 'nombre': _nombre(p[1]), 'operador': p[2], 'valor': p[3], 'linea': p.lineno(2)}

def p_stmt_expr(p):
    # Expresión usada como sentencia (ej: llamada a función sin asignar resultado).
    'stmt : expr NEWLINE'
    p[0] = p[1]

def p_stmt_return(p):
    # Sentencia return con valor.
    'stmt : RETURN expr NEWLINE'
    p[0] = {'tipo': 'RETORNO', 'valor': p[2], 'linea': p.lineno(1)}

def p_stmt_return_empty(p):
    # Sentencia return sin valor (retorna None implícitamente).
    'stmt : RETURN NEWLINE'
    p[0] = {'tipo': 'RETORNO', 'valor': None, 'linea': p.lineno(1)}

def p_stmt_import(p):
    # Importación de uno o más módulos.
    'stmt : IMPORT lista_modulos NEWLINE'
    p[0] = {'tipo': 'IMPORTAR', 'modulos': p[2], 'linea': p.lineno(1)}

def p_lista_modulos_multi(p):
    # Varios módulos separados por coma.
    'lista_modulos : lista_modulos COMMA IDENTIFICADOR'
    p[0] = p[1] + [p[3]]

def p_lista_modulos_single(p):
    # Un solo módulo.
    'lista_modulos : IDENTIFICADOR'
    p[0] = [p[1]]

def p_stmt_from(p):
    # Importación selectiva desde un módulo (from X import Y, Z).
    'stmt : FROM IDENTIFICADOR IMPORT lista_nombres NEWLINE'
    p[0] = {'tipo': 'IMPORTAR_DESDE', 'modulo': p[2], 'elementos': p[4], 'linea': p.lineno(1)}

def p_lista_nombres_multi(p):
    # Varios nombres importados separados por coma.
    'lista_nombres : lista_nombres COMMA IDENTIFICADOR'
    p[0] = p[1] + [p[3]]

def p_lista_nombres_single(p):
    # Un solo nombre importado.
    'lista_nombres : IDENTIFICADOR'
    p[0] = [p[1]]

def p_stmt_raise(p):
    # Lanzar una excepción con un valor.
    'stmt : RAISE expr NEWLINE'
    p[0] = {'tipo': 'RAISE', 'valor': p[2], 'linea': p.lineno(1)}

def p_stmt_raise_empty(p):
    # Re-lanzar la excepción actual sin especificar valor.
    'stmt : RAISE NEWLINE'
    p[0] = {'tipo': 'RAISE', 'valor': None, 'linea': p.lineno(1)}

def p_stmt_del(p):
    # Eliminar una variable o elemento.
    'stmt : DEL expr NEWLINE'
    p[0] = {'tipo': 'DEL', 'objetivo': _nombre(p[2]), 'linea': p.lineno(1)}

def p_stmt_global(p):
    # Declarar que una variable pertenece al ámbito global.
    'stmt : GLOBAL lista_nombres NEWLINE'
    p[0] = {'tipo': 'GLOBAL', 'variables': p[2], 'linea': p.lineno(1)}

def p_stmt_nonlocal(p):
    # Declarar que una variable pertenece al ámbito de la función contenedora.
    'stmt : NONLOCAL lista_nombres NEWLINE'
    p[0] = {'tipo': 'NONLOCAL', 'variables': p[2], 'linea': p.lineno(1)}

def p_stmt_assert(p):
    # Verificar que una condición sea verdadera; lanza AssertionError si no lo es.
    'stmt : ASSERT expr NEWLINE'
    p[0] = {'tipo': 'ASSERT', 'condicion': p[2], 'linea': p.lineno(1)}

def p_stmt_break(p):
    # Salir del bucle más cercano.
    'stmt : BREAK NEWLINE'
    p[0] = {'tipo': 'BREAK', 'linea': p.lineno(1)}

def p_stmt_continue(p):
    # Saltar a la siguiente iteración del bucle.
    'stmt : CONTINUE NEWLINE'
    p[0] = {'tipo': 'CONTINUE', 'linea': p.lineno(1)}

def p_stmt_pass(p):
    # Sentencia vacía; no hace nada (marcador de posición).
    'stmt : PASS NEWLINE'
    p[0] = {'tipo': 'PASS', 'linea': p.lineno(1)}

def p_stmt_yield(p):
    # Produce un valor desde un generador.
    'stmt : YIELD expr NEWLINE'
    p[0] = {'tipo': 'YIELD', 'valor': p[2], 'linea': p.lineno(1)}

# Recuperación de errores
def p_stmt_error(p):
    # Modo pánico: descarta tokens hasta encontrar un fin de línea y sigue analizando.
    'stmt : error NEWLINE'
    p[0] = None


# Parámetros de función

def p_params_multi(p):
    # Lista de parámetros separados por coma.
    'params : params COMMA param'
    p[0] = p[1] + [p[3]]

def p_params_single(p):
    # Un solo parámetro.
    'params : param'
    p[0] = [p[1]]

def p_params_empty(p):
    # Función sin parámetros.
    'params : empty'
    p[0] = []

def p_param_simple(p):
    # Parámetro con solo nombre.
    'param : IDENTIFICADOR'
    p[0] = p[1]

def p_param_default(p):
    # Parámetro con valor por defecto (def f(x=0)).
    'param : IDENTIFICADOR ASSIGN expr'
    p[0] = p[1]

def p_param_typed(p):
    # Parámetro con anotación de tipo (def f(x: int)).
    'param : IDENTIFICADOR COLON expr'
    p[0] = p[1]

def p_param_typed_default(p):
    # Parámetro con tipo y valor por defecto (def f(x: int = 0)).
    'param : IDENTIFICADOR COLON expr ASSIGN expr'
    p[0] = p[1]

def p_param_star(p):
    # Parámetro *args: captura argumentos posicionales extra.
    'param : TIMES IDENTIFICADOR'
    p[0] = '*' + p[2]

def p_param_starstar(p):
    # Parámetro **kwargs: captura argumentos nombrados extra.
    'param : POW IDENTIFICADOR'
    p[0] = '**' + p[2]


# Expresiones

def p_expr_binop(p):
    # Operación binaria: suma, resta, comparación, lógica, bits, etc.
    '''expr : expr PLUS     expr
            | expr MINUS    expr
            | expr TIMES    expr
            | expr DIVIDE   expr
            | expr FLOORDIV expr
            | expr MOD      expr
            | expr POW      expr
            | expr EQ       expr
            | expr NEQ      expr
            | expr LT       expr
            | expr GT       expr
            | expr LE       expr
            | expr GE       expr
            | expr AND      expr
            | expr OR       expr
            | expr BITOR    expr
            | expr BITXOR   expr
            | expr BITAND   expr
            | expr LSHIFT   expr
            | expr RSHIFT   expr
            | expr AT       expr'''
    p[0] = {'tipo': 'OPERACION', 'izquierda': p[1], 'operador': p[2],
            'derecha': p[3], 'linea': p.lineno(2)}

def p_expr_in(p):
    # Comprobación de membresía: x in lista.
    'expr : expr IN expr'
    p[0] = {'tipo': 'OPERACION', 'izquierda': p[1], 'operador': 'in',
            'derecha': p[3], 'linea': p.lineno(2)}

def p_expr_not_in(p):
    # Comprobación de no membresía: x not in lista.
    'expr : expr NOT_IN expr'
    p[0] = {'tipo': 'OPERACION', 'izquierda': p[1], 'operador': 'not in',
            'derecha': p[3], 'linea': p.lineno(2)}

def p_expr_is(p):
    # Comparación de identidad: a is b.
    'expr : expr IS expr'
    p[0] = {'tipo': 'OPERACION', 'izquierda': p[1], 'operador': 'is',
            'derecha': p[3], 'linea': p.lineno(2)}

def p_expr_is_not(p):
    # Comparación de no identidad: a is not b.
    'expr : expr IS_NOT expr'
    p[0] = {'tipo': 'OPERACION', 'izquierda': p[1], 'operador': 'is not',
            'derecha': p[3], 'linea': p.lineno(2)}

def p_expr_not(p):
    # Negación lógica: not condicion.
    'expr : NOT expr'
    p[0] = {'tipo': 'NOT', 'valor': p[2], 'linea': p.lineno(1)}

def p_expr_uminus(p):
    # Negación aritmética unaria: -x.
    'expr : MINUS expr %prec UMINUS'
    p[0] = {'tipo': 'NEGACION', 'valor': p[2], 'linea': p.lineno(1)}

def p_expr_uplus(p):
    # Más unario: +x (equivale a x).
    'expr : PLUS expr %prec UPLUS'
    p[0] = p[2]

def p_expr_bitnot(p):
    # Inversión de bits: ~x.
    'expr : BITNOT expr'
    p[0] = {'tipo': 'NEGACION', 'valor': p[2], 'linea': p.lineno(1)}

def p_expr_paren(p):
    # Expresión entre paréntesis para forzar orden de evaluación.
    'expr : LPAREN expr RPAREN'
    p[0] = p[2]

def p_expr_call(p):
    # Llamada a función o método.
    'expr : expr LPAREN lista_exprs RPAREN'
    p[0] = {'tipo': 'LLAMADA', 'nombre': _nombre(p[1]),
            'argumentos': p[3] or [], 'linea': p.lineno(2)}

def p_expr_attr(p):
    # Acceso a atributo: objeto.propiedad.
    'expr : expr DOT IDENTIFICADOR'
    p[0] = {'tipo': 'ACCESO', 'nombre': _nombre(p[1]) + '.' + p[3],
            'valor': _nombre(p[1]) + '.' + p[3], 'linea': p.lineno(2)}

def p_expr_attr_call(p):
    # Llamada a método de un objeto: objeto.metodo().
    'expr : expr DOT IDENTIFICADOR LPAREN lista_exprs RPAREN'
    nombre = _nombre(p[1]) + '.' + p[3]
    p[0] = {'tipo': 'LLAMADA', 'nombre': nombre,
            'argumentos': p[5] or [], 'linea': p.lineno(2)}

def p_expr_subscr(p):
    # Acceso por índice: lista[i] o diccionario[clave].
    'expr : expr LBRACKET expr RBRACKET'
    p[0] = {'tipo': 'ACCESO', 'nombre': _nombre(p[1]) + '[]',
            'valor': _nombre(p[1]), 'linea': p.lineno(2)}

def p_expr_numero(p):
    # Literal numérico: 42, 3.14.
    'expr : NUMERO'
    p[0] = {'tipo': 'NUMERO', 'valor': p[1], 'linea': p.lineno(1)}

def p_expr_cadena(p):
    # Literal de cadena: "hola".
    'expr : CADENA'
    p[0] = {'tipo': 'CADENA', 'valor': p[1], 'linea': p.lineno(1)}

def p_expr_true(p):
    # Constante booleana verdadera.
    'expr : TRUE'
    p[0] = {'tipo': 'CONSTANTE', 'valor': 'True', 'linea': p.lineno(1)}

def p_expr_false(p):
    # Constante booleana falsa.
    'expr : FALSE'
    p[0] = {'tipo': 'CONSTANTE', 'valor': 'False', 'linea': p.lineno(1)}

def p_expr_none(p):
    # Constante nula de Python.
    'expr : NONE'
    p[0] = {'tipo': 'CONSTANTE', 'valor': 'None', 'linea': p.lineno(1)}

def p_expr_ident(p):
    # Uso de un nombre (variable, función, clase).
    'expr : IDENTIFICADOR'
    p[0] = {'tipo': 'IDENTIFICADOR', 'valor': p[1], 'linea': p.lineno(1)}

def p_expr_lista(p):
    # Literal de lista: [1, 2, 3].
    'expr : LBRACKET lista_exprs RBRACKET'
    p[0] = {'tipo': 'LISTA', 'elementos': p[2] or [], 'linea': p.lineno(1)}

def p_expr_dict(p):
    # Literal de diccionario: {clave: valor}.
    'expr : LBRACE pares_dict RBRACE'
    p[0] = {'tipo': 'DICCIONARIO', 'pares': len(p[2] or []), 'linea': p.lineno(1)}

def p_expr_lambda(p):
    # Función anónima de una expresión: lambda x: x + 1.
    'expr : LAMBDA lparams COLON expr'
    p[0] = {'tipo': 'LAMBDA', 'parametros': p[2], 'cuerpo': p[4], 'linea': p.lineno(1)}

# Parámetros de lambda: solo identificadores simples (sin anotaciones de tipo).
def p_lparams_multi(p):
    # Varios parámetros de lambda.
    'lparams : lparams COMMA IDENTIFICADOR'
    p[0] = p[1] + [p[3]]

def p_lparams_single(p):
    # Un solo parámetro de lambda.
    'lparams : IDENTIFICADOR'
    p[0] = [p[1]]

def p_lparams_star(p):
    # Parámetro variádico de lambda.
    'lparams : TIMES IDENTIFICADOR'
    p[0] = ['*' + p[2]]

def p_lparams_empty(p):
    # Lambda sin parámetros.
    'lparams : empty'
    p[0] = []

def p_expr_await(p):
    # Expresión await para código asíncrono.
    'expr : AWAIT expr'
    p[0] = {'tipo': 'AWAIT', 'valor': p[2], 'linea': p.lineno(1)}


# Lista de expresiones

def p_lista_exprs_multi(p):
    # Varios argumentos o elementos separados por coma.
    'lista_exprs : lista_exprs COMMA expr'
    p[0] = (p[1] or []) + [p[3]]

def p_lista_exprs_single(p):
    # Un solo argumento o elemento.
    'lista_exprs : expr'
    p[0] = [p[1]]

def p_lista_exprs_empty(p):
    # Lista vacía: f() o [].
    'lista_exprs : empty'
    p[0] = []


# Pares de diccionario

def p_pares_dict_multi(p):
    # Múltiples pares clave:valor en un diccionario.
    'pares_dict : pares_dict COMMA expr COLON expr'
    p[0] = (p[1] or []) + [(p[3], p[5])]

def p_pares_dict_single(p):
    # Un solo par clave:valor.
    'pares_dict : expr COLON expr'
    p[0] = [(p[1], p[3])]

def p_pares_dict_empty(p):
    # Diccionario vacío {}.
    'pares_dict : empty'
    p[0] = []


# Producción vacía

def p_empty(p):
    # Permite que ciertos elementos de la gramática sean opcionales.
    'empty :'
    p[0] = None


# ESTRATEGIAS DE RECUPERACIÓN DE ERRORES
# Se implementan las 4 estrategias clásicas de la teoría de compiladores:
#
#  E1 — MODO PÁNICO
#       La más simple. Al encontrar un token inesperado, se descartan tokens
#       de uno en uno hasta alcanzar un punto de sincronización (NEWLINE/DEDENT).
#       Puede perderse construcciones válidas pero siempre recupera el flujo.
#
#  E2 — CORRECCIÓN A NIVEL DE FRASE
#       Examina el token problemático y el contexto local. Si reconoce un patrón
#       conocido (ej: '=' donde debería ir '==', ')' sin abrir) realiza la
#       corrección mínima y continúa sin perder el resto de la entrada.
#
#  E3 — PRODUCCIÓN DE ERROR
#       Reglas gramaticales especiales que reconocen explícitamente estructuras
#       erróneas frecuentes (if/while/for/def sin ':').  Permiten al parser
#       continuar construyendo el AST incluso cuando falta un token clave.
#
#  E4 — CORRECCIÓN GLOBAL
#       Análisis post-parse: una vez recolectados todos los errores se buscan
#       patrones globales (cascadas de errores, repetición del mismo fallo) y
#       se genera una sugerencia de corrección de costo mínimo.

# Tokens que actúan como puntos de sincronización para el Modo Pánico (E1)
_SYNC_TOKENS = frozenset({'NEWLINE', 'DEDENT'})

# E3: Producciones de error — errores gramaticales frecuentes
# Cada regla reconoce una construcción incorrecta habitual y permite que el
# parser genere un nodo AST válido (aunque incompleto) para continuar.

# --- Reglas que ya existían (sub-expresiones con error) ---

def p_lista_exprs_error_trail(p):
    # E3: argumento inválido tras coma en llamada: f(a, <error>)
    'lista_exprs : lista_exprs COMMA error'
    _errores_parser.append(
        f"Línea {p.lineno(3)}: [E3-Producción] argumento inválido en llamada a función — se omite."
    )
    p[0] = p[1]

def p_params_error_trail(p):
    # E3: parámetro inválido tras coma en def: def f(a, <error>)
    'params : params COMMA error'
    _errores_parser.append(
        f"Línea {p.lineno(3)}: [E3-Producción] parámetro inválido en definición de función — se omite."
    )
    p[0] = p[1]

def p_expr_paren_error(p):
    # E3: expresión inválida dentro de paréntesis: (<error>)
    'expr : LPAREN error RPAREN'
    _errores_parser.append(
        f"Línea {p.lineno(2)}: [E3-Producción] expresión inválida entre paréntesis — se reemplaza por '?'."
    )
    p[0] = {'tipo': 'IDENTIFICADOR', 'valor': '?', 'linea': p.lineno(1)}

def p_lista_exprs_error_single(p):
    # E3: único argumento inválido en llamada: f(<error>)
    'lista_exprs : error'
    _errores_parser.append(
        f"Línea {p.lineno(1)}: [E3-Producción] expresión inválida en lista de argumentos — lista vacía."
    )
    p[0] = []

def p_expr_lista_error(p):
    # E3: contenido inválido en literal de lista: [<error>]
    'expr : LBRACKET error RBRACKET'
    _errores_parser.append(
        f"Línea {p.lineno(2)}: [E3-Producción] contenido inválido en literal de lista — lista vacía."
    )
    p[0] = {'tipo': 'LISTA', 'elementos': [], 'linea': p.lineno(1)}

# --- Nuevas reglas E3: sentencias compuestas sin ':' (error muy frecuente en Python) ---

def p_stmt_if_sin_colon(p):
    # E3: 'if condicion\n    bloque' — falta el ':' obligatorio
    'stmt : IF expr NEWLINE INDENT lista_stmts DEDENT cadena_elif'
    _errores_parser.append(
        f"Línea {p.lineno(1)}: [E3-Producción] 'if' sin ':' — "
        f"se inserta ':' implícitamente y el análisis continúa."
    )
    ramas = [{'tipo': 'RAMA_SI', 'condicion': p[2], 'cuerpo': p[5]}] + p[7]
    p[0] = {'tipo': 'SI', 'ramas': ramas, 'linea': p.lineno(1)}

def p_stmt_while_sin_colon(p):
    # E3: 'while condicion\n    bloque' — falta el ':'
    'stmt : WHILE expr NEWLINE INDENT lista_stmts DEDENT'
    _errores_parser.append(
        f"Línea {p.lineno(1)}: [E3-Producción] 'while' sin ':' — "
        f"se inserta ':' implícitamente."
    )
    p[0] = {'tipo': 'MIENTRAS', 'condicion': p[2], 'cuerpo': p[5], 'linea': p.lineno(1)}

def p_stmt_for_sin_colon(p):
    # E3: 'for x in iterable\n    bloque' — falta el ':'
    'stmt : FOR IDENTIFICADOR IN expr NEWLINE INDENT lista_stmts DEDENT'
    _errores_parser.append(
        f"Línea {p.lineno(1)}: [E3-Producción] 'for' sin ':' — "
        f"se inserta ':' implícitamente."
    )
    p[0] = {'tipo': 'PARA', 'variable': p[2], 'iterable': p[4], 'cuerpo': p[7], 'linea': p.lineno(1)}

def p_stmt_def_sin_colon(p):
    # E3: 'def nombre(params)\n    bloque' — falta el ':'
    'stmt : DEF IDENTIFICADOR LPAREN params RPAREN NEWLINE INDENT lista_stmts DEDENT'
    _errores_parser.append(
        f"Línea {p.lineno(1)}: [E3-Producción] función '{p[2]}' sin ':' — "
        f"se inserta ':' implícitamente."
    )
    p[0] = {'tipo': 'FUNCION', 'nombre': p[2], 'parametros': p[4], 'cuerpo': p[8], 'linea': p.lineno(1)}

def p_stmt_else_sin_colon(p):
    # E3: 'else\n    bloque' — falta el ':'
    'cadena_elif : ELSE NEWLINE INDENT lista_stmts DEDENT'
    _errores_parser.append(
        f"Línea {p.lineno(1)}: [E3-Producción] 'else' sin ':' — "
        f"se inserta ':' implícitamente."
    )
    p[0] = [{'tipo': 'RAMA_SINO', 'condicion': None, 'cuerpo': p[4]}]

def p_stmt_assign_error(p):
    # E3: asignación con valor inválido: nombre = <error>
    'stmt : expr ASSIGN error NEWLINE'
    _errores_parser.append(
        f"Línea {p.lineno(2)}: [E3-Producción] valor inválido en asignación a '{_nombre(p[1])}' — sentencia omitida."
    )
    p[0] = None

def p_stmt_return_error(p):
    # E3: return con expresión inválida
    'stmt : RETURN error NEWLINE'
    _errores_parser.append(
        f"Línea {p.lineno(1)}: [E3-Producción] expresión inválida después de 'return' — se retorna None."
    )
    p[0] = {'tipo': 'RETORNO', 'valor': None, 'linea': p.lineno(1)}


# E2: Corrección a nivel de frase — tabla de patrones conocidos
# Cada entrada mapea el tipo del token problemático a (descripción, sugerencia).
_CORRECCIONES_FRASE = {
    'NEWLINE':   ("falta ':' al final de la sentencia compuesta",
                  "inserta ':' antes del salto de línea"),
    'INDENT':    ("bloque indentado inesperado",
                  "verifica que la línea anterior termine con ':'"),
    'DEDENT':    ("fin de bloque inesperado",
                  "revisa la indentación del bloque"),
    'RPAREN':    ("')' sin paréntesis de apertura correspondiente",
                  "verifica que los paréntesis estén balanceados"),
    'RBRACKET':  ("']' sin corchete de apertura correspondiente",
                  "verifica que los corchetes estén balanceados"),
    'RBRACE':    ("'}' sin llave de apertura correspondiente",
                  "verifica que las llaves estén balanceadas"),
    'COLON':     ("':' en posición inesperada",
                  "posiblemente falta ')' antes de ':'"),
    'ASSIGN':    ("'=' inesperado — ¿quisiste usar '==' para comparar?",
                  "usa '==' para comparar valores, '=' solo para asignar"),
    'COMMA':     ("coma en posición inesperada",
                  "elimina la coma sobrante o completa la expresión anterior"),
    'SEMICOLON': ("';' inesperado — Python no usa ';' como delimitador obligatorio",
                  "elimina el punto y coma o escribe cada sentencia en su propia línea"),
}

def _aplicar_correccion_frase(p):
    """
    E2: Intenta aplicar corrección a nivel de frase.
    Retorna el mensaje de error si se reconoció el patrón, None si no.
    """
    info = _CORRECCIONES_FRASE.get(p.type)
    if info:
        desc, sugerencia = info
        return (f"[E2-Frase] {desc} — "
                f"Sugerencia: {sugerencia}.")
    return None


# E1 + E2: Función principal de error

_errores_parser = []

# Profundidad de delimitadores abiertos (actualizada por _LexerAdapter)
_paren_stack = {'(': 0, '[': 0, '{': 0}

def p_error(p):
    """
    Punto de entrada del manejo de errores del parser.
    Aplica las estrategias en orden de prioridad:
      1. Si ya lo capturó una producción de error (E3), este función no se llama.
      2. Intenta E2 (corrección de frase) si el token encaja en un patrón conocido.
         Para NEWLINE, si hay un delimitador sin cerrar, informa el delimitador faltante.
      3. Si no, aplica E1 (modo pánico): descarta tokens hasta NEWLINE o DEDENT.
    """
    global _errores_parser
    if p is None:
        _errores_parser.append(
            "Línea final: [E1-Pánico] fin de archivo inesperado — "
            "el programa puede estar incompleto (¿falta cerrar un bloque?)."
        )
        return

    # E2: Para NEWLINE, verificar si hay delimitadores abiertos antes de usar la tabla genérica
    if p.type == 'NEWLINE':
        if _paren_stack['('] > 0:
            msg_frase = ("[E2-Frase] falta ')' — paréntesis sin cerrar — "
                         "Sugerencia: añade ')' antes del salto de línea.")
        elif _paren_stack['['] > 0:
            msg_frase = ("[E2-Frase] falta ']' — corchete sin cerrar — "
                         "Sugerencia: añade ']' antes del salto de línea.")
        elif _paren_stack['{'] > 0:
            msg_frase = ("[E2-Frase] falta '}' — llave sin cerrar — "
                         "Sugerencia: añade '}' antes del salto de línea.")
        else:
            msg_frase = _aplicar_correccion_frase(p)
        if msg_frase:
            _errores_parser.append(f"Línea {p.lineno}: {msg_frase}")
            _parser_lalr.errok()
            return
    else:
        # Intentar E2 para los demás tokens
        msg_frase = _aplicar_correccion_frase(p)
        if msg_frase:
            _errores_parser.append(f"Línea {p.lineno}: {msg_frase}")
            _parser_lalr.errok()
            return

    # E1: Modo Pánico — saltar tokens hasta el siguiente punto de sincronización
    # El token 'p' ya fue consumido por PLY antes de llamar aquí.
    # Consumimos los tokens siguientes hasta encontrar un punto de sincronización,
    # y luego devolvemos el token de sincronización al flujo para que la regla
    # 'stmt : error NEWLINE' pueda dispararse correctamente.
    tokens_saltados = []
    tok = _parser_lalr.token()
    while tok is not None and tok.type not in _SYNC_TOKENS:
        tokens_saltados.append(f"'{tok.value}'")
        tok = _parser_lalr.token()

    # Si el primer token que encontramos ya era un SYNC (p.ej. NEWLINE justo después
    # del token erróneo), lo devolvemos al flujo para que la gramática lo consuma.
    if tok is not None and tok.type in _SYNC_TOKENS and _adaptador_activo is not None:
        _adaptador_activo.push_back()

    n = len(tokens_saltados)
    resumen = (', '.join(tokens_saltados[:3]) + (f' …(+{n-3} más)' if n > 3 else '')) if tokens_saltados else '(ninguno)'
    _errores_parser.append(
        f"Línea {p.lineno}: [E1-Pánico] token inesperado '{p.value}' — "
        f"se descartaron {n} token(s) hasta fin de línea: {resumen}."
    )
    _parser_lalr.errok()


# E4: Corrección global — análisis post-parse

def _correccion_global(errores):
    """
    E4: Analiza el conjunto completo de errores ya recolectados y añade
    sugerencias de corrección de costo mínimo cuando detecta patrones globales:
      - Muchos errores 'sin :' → recordar que Python los requiere siempre.
      - Errores en líneas consecutivas → posible cascada por un solo fallo raíz.
      - Un solo tipo de error repetido → sugerencia puntual de revisión.
    """
    if not errores:
        return errores

    resultado = list(errores)

    # Extraer números de línea de todos los errores
    lineas = []
    for e in errores:
        m = _re.search(r'Línea\s+(\d+)', e)
        if m:
            lineas.append(int(m.group(1)))

    # Patrón A: múltiples 'sin :' → sugerencia global sobre dos puntos
    sin_colon = [e for e in errores if "sin ':'" in e]
    if len(sin_colon) >= 2:
        nums = []
        for e in sin_colon:
            m = _re.search(r'Línea\s+(\d+)', e)
            if m: nums.append(m.group(1))
        resultado.append(
            f"[E4-Global] Se encontraron {len(sin_colon)} sentencias compuestas "
            f"sin ':' (líneas {', '.join(nums)}). "
            f"Python requiere ':' al final de if/while/for/def/class/else/elif/try/except. "
            f"Corrección de costo mínimo: añade ':' en cada una de esas líneas."
        )

    # Patrón B: errores en líneas muy cercanas (cascada)
    if len(lineas) >= 3:
        lineas_s = sorted(set(lineas))
        for i in range(len(lineas_s) - 2):
            if lineas_s[i+2] - lineas_s[i] <= 4:
                bloque = lineas_s[i:i+3]
                resultado.append(
                    f"[E4-Global] Errores concentrados en líneas {bloque[0]}–{bloque[-1]}: "
                    f"posible cascada originada por un único fallo estructural. "
                    f"Corrección de costo mínimo: corrige el primer error (línea {bloque[0]}) "
                    f"y vuelve a analizar antes de resolver los demás."
                )
                break

    # Patrón C: un único tipo de error repetido ≥ 3 veces
    from collections import Counter
    etiquetas = _re.findall(r'\[E\d-\w+\]', ' '.join(errores))
    conteo = Counter(etiquetas)
    for etiqueta, cnt in conteo.items():
        if cnt >= 3:
            resultado.append(
                f"[E4-Global] La estrategia '{etiqueta}' se activó {cnt} veces. "
                f"Esto sugiere un problema sistemático — revisa la estructura general del archivo."
            )
            break

    return resultado


# Construcción de las tablas LALR
# PLY lee todas las funciones p_X y genera las tablas ACTION y GOTO del parser.
_parser_lalr = yacc.yacc(
    debug=False,
    write_tables=False,
    errorlog=yacc.NullLogger(),
)


# Clase pública

class AnalizadorSintactico:
    """
    Punto de entrada de la fase sintáctica.
    Recibe los tokens del léxico y devuelve el AST del programa.
    Los errores encontrados se acumulan en self.errores sin interrumpir el análisis.
    """

    def __init__(self, lista_tokens):
        self.tokens  = lista_tokens
        self.errores = []

    def analizar(self):
        """Ejecuta el parser LALR y retorna el árbol sintáctico (AST)."""
        global _errores_parser, _paren_stack, _adaptador_activo
        _errores_parser = []
        _paren_stack = {'(': 0, '[': 0, '{': 0}

        adaptador = _LexerAdapter(self.tokens)
        _adaptador_activo = adaptador

        try:
            resultado = _parser_lalr.parse(
                input=None,
                lexer=adaptador,
                tracking=True,
            )
        except Exception as e:
            _errores_parser.append(f"Error crítico del parser: {e}")
            resultado = None
        finally:
            _adaptador_activo = None

        self.errores = list(_errores_parser)

        # E4: Corrección global — analiza todos los errores y añade sugerencias
        self.errores = _correccion_global(self.errores)

        # Si el parser no pudo construir nada, devuelve un programa vacío
        if not resultado:
            resultado = {'tipo': 'PROGRAMA', 'cuerpo': [], 'linea': 1}

        return resultado
