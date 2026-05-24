_BUILTINS_PYTHON = {
    'print', 'input', 'len', 'range', 'int', 'float', 'str', 'list', 'dict',
    'set', 'tuple', 'bool', 'type', 'isinstance', 'issubclass', 'hasattr',
    'getattr', 'setattr', 'delattr', 'callable', 'iter', 'next', 'enumerate',
    'zip', 'map', 'filter', 'sorted', 'reversed', 'sum', 'min', 'max', 'abs',
    'round', 'pow', 'divmod', 'chr', 'ord', 'hex', 'oct', 'bin', 'repr',
    'open', 'super', 'object', 'property', 'staticmethod', 'classmethod',
    'vars', 'dir', 'id', 'hash', 'format', 'eval', 'exec', 'compile',
    'globals', 'locals', 'breakpoint', 'any', 'all', 'frozenset', 'bytes',
    'bytearray', 'memoryview', 'complex', 'slice', 'NotImplemented', 'Ellipsis',
    'Exception', 'BaseException', 'ValueError', 'TypeError', 'KeyError',
    'IndexError', 'AttributeError', 'RuntimeError', 'StopIteration',
    'NotImplementedError', 'OSError', 'IOError', 'FileNotFoundError',
    'FileExistsError', 'PermissionError', 'TimeoutError', 'IsADirectoryError',
    'ZeroDivisionError', 'NameError', 'AssertionError', 'ImportError',
    'ModuleNotFoundError', 'RecursionError', 'MemoryError', 'OverflowError',
    'ArithmeticError', 'LookupError', 'SystemExit', 'KeyboardInterrupt',
    'GeneratorExit', 'UnicodeError', 'UnicodeDecodeError', 'UnicodeEncodeError',
    'BufferError', 'EOFError', 'ConnectionError', 'BrokenPipeError',
    'SyntaxError', 'IndentationError', 'TabError', 'SystemError',
    'ReferenceError', 'Warning', 'UserWarning', 'DeprecationWarning',
    'RuntimeWarning', 'FutureWarning', 'PendingDeprecationWarning',
}


class TablaSimbolos:
    """Pila de ámbitos (dicts) para registrar variables, funciones y parámetros."""

    def __init__(self):
        self.ambitos = [{}]

    def entrar_ambito(self):
        self.ambitos.append({})

    def salir_ambito(self):
        if len(self.ambitos) > 1:
            self.ambitos.pop()

    def declarar(self, nombre, tipo_dato, linea):
        ambito = self.ambitos[-1]
        if nombre in ambito:
            return False
        ambito[nombre] = {'tipo': tipo_dato, 'linea': linea}
        return True

    def buscar(self, nombre):
        for ambito in reversed(self.ambitos):
            if nombre in ambito:
                return ambito[nombre]
        return None


class AnalizadorSemantico:
    """
    Recorre el AST aplicando reglas semánticas (patrón Visitor).
    Verifica variables declaradas, tipos compatibles y funciones definidas.
    Los errores se acumulan sin detener el análisis.
    """

    def __init__(self, ast):
        self.ast     = ast
        self.tabla   = TablaSimbolos()
        self.errores = []

    def analizar(self):
        self.errores = []
        if self.ast:
            self.visitar(self.ast)
        return self.errores

    def visitar(self, nodo):
        if not isinstance(nodo, dict) or 'tipo' not in nodo:
            return 'desconocido'
        metodo = getattr(self, f"visitar_{nodo['tipo']}", self.visitar_generico)
        return metodo(nodo)

    def visitar_generico(self, nodo):
        for valor in nodo.values():
            if isinstance(valor, dict):
                self.visitar(valor)
            elif isinstance(valor, list):
                for item in valor:
                    if isinstance(item, dict):
                        self.visitar(item)
        return 'desconocido'

    def visitar_PROGRAMA(self, nodo):
        for sentencia in nodo.get('cuerpo', []):
            self.visitar(sentencia)

    def visitar_FUNCION(self, nodo):
        nombre_fn = nodo.get('nombre', '')
        linea     = nodo.get('linea', 0)
        if nombre_fn:
            self.tabla.declarar(nombre_fn, 'funcion', linea)
        self.tabla.entrar_ambito()
        for param in nodo.get('parametros', []):
            nombre_p = param if isinstance(param, str) else param.get('valor', '')
            if nombre_p and not nombre_p.startswith('*'):
                self.tabla.declarar(nombre_p, 'parametro', linea)
        for sentencia in nodo.get('cuerpo', []):
            self.visitar(sentencia)
        self.tabla.salir_ambito()

    def visitar_CLASE(self, nodo):
        self.tabla.entrar_ambito()
        for sentencia in nodo.get('cuerpo', []):
            self.visitar(sentencia)
        self.tabla.salir_ambito()

    def visitar_SI(self, nodo):
        for rama in nodo.get('ramas', []):
            self.visitar(rama)

    def visitar_RAMA_SI(self, nodo):
        if nodo.get('condicion'):
            self.visitar(nodo['condicion'])
        self.tabla.entrar_ambito()
        for s in nodo.get('cuerpo', []):
            self.visitar(s)
        self.tabla.salir_ambito()

    def visitar_RAMA_SINO_SI(self, nodo):
        self.visitar_RAMA_SI(nodo)

    def visitar_RAMA_SINO(self, nodo):
        self.tabla.entrar_ambito()
        for s in nodo.get('cuerpo', []):
            self.visitar(s)
        self.tabla.salir_ambito()

    def visitar_MIENTRAS(self, nodo):
        if nodo.get('condicion'):
            self.visitar(nodo['condicion'])
        self.tabla.entrar_ambito()
        for s in nodo.get('cuerpo', []):
            self.visitar(s)
        self.tabla.salir_ambito()

    def visitar_PARA(self, nodo):
        self.tabla.entrar_ambito()
        linea    = nodo.get('linea', 0)
        variable = nodo.get('variable', '')
        if isinstance(variable, str) and variable:
            self.tabla.declarar(variable, 'iterador_for', linea)
        if 'iterable' in nodo:
            self.visitar(nodo['iterable'])
        for s in nodo.get('cuerpo', []):
            self.visitar(s)
        self.tabla.salir_ambito()

    def visitar_TRY(self, nodo):
        self.tabla.entrar_ambito()
        for s in nodo.get('cuerpo', []):
            self.visitar(s)
        self.tabla.salir_ambito()
        for rama in nodo.get('ramas', []):
            self.visitar(rama)
        for s in nodo.get('finally_cuerpo', []):
            self.visitar(s)

    def visitar_EXCEPT(self, nodo):
        self.tabla.entrar_ambito()
        for s in nodo.get('cuerpo', []):
            self.visitar(s)
        self.tabla.salir_ambito()

    def visitar_CON(self, nodo):
        if nodo.get('expresion'):
            self.visitar(nodo['expresion'])
        self.tabla.entrar_ambito()
        if nodo.get('alias'):
            self.tabla.declarar(nodo['alias'], 'alias_with', nodo.get('linea', 0))
        for s in nodo.get('cuerpo', []):
            self.visitar(s)
        self.tabla.salir_ambito()

    def visitar_ASIGNACION(self, nodo):
        nombre     = nodo['nombre']
        valor_nodo = nodo['valor']
        linea      = nodo.get('linea', 0)
        operador   = nodo.get('operador', '=')

        tipo_valor = self.visitar(valor_nodo) if valor_nodo else 'desconocido'
        info       = self.tabla.buscar(nombre)

        if not info:
            self.tabla.declarar(nombre, tipo_valor, linea)
        else:
            tipo_anterior = info.get('tipo', 'desconocido')
            if tipo_anterior == 'funcion' and operador == '=':
                self.errores.append((
                    f"Advertencia: '{nombre}' sobrescribe la función definida anteriormente.",
                    linea
                ))
            elif (nombre in self.tabla.ambitos[-1]
                  and operador == '='
                  and tipo_anterior not in ('desconocido', 'parametro', 'iterador_for', 'alias_with', 'funcion')
                  and tipo_valor not in ('desconocido',)
                  and tipo_anterior != tipo_valor):
                linea_orig = self.tabla.ambitos[-1][nombre].get('linea', 0)
                self.errores.append((
                    f"Advertencia: '{nombre}' cambia de tipo '{tipo_anterior}' a '{tipo_valor}'"
                    f" (declarado originalmente en línea {linea_orig}).",
                    linea
                ))
            info['tipo'] = tipo_valor

        return tipo_valor

    def visitar_RETORNO(self, nodo):
        if nodo.get('valor'):
            return self.visitar(nodo['valor'])
        return 'nulo'

    def visitar_LLAMADA(self, nodo):
        nombre = nodo.get('nombre', '')
        linea  = nodo.get('linea', 0)
        if nombre and '.' not in nombre and nombre not in _BUILTINS_PYTHON:
            info = self.tabla.buscar(nombre)
            if info is None:
                self.errores.append((f"Error: la función '{nombre}' no está definida.", linea))
            elif info.get('tipo') not in ('funcion', 'clase', 'desconocido'):
                self.errores.append((
                    f"Advertencia: '{nombre}' se llama como función pero fue declarada"
                    f" como '{info.get('tipo', '?')}'.",
                    linea
                ))
        for arg in nodo.get('argumentos', []):
            if isinstance(arg, dict):
                self.visitar(arg)
        return 'desconocido'

    def visitar_IMPORTAR(self, nodo):        return 'modulo'
    def visitar_IMPORTAR_DESDE(self, nodo): return 'modulo'
    def visitar_GLOBAL(self, nodo):         pass
    def visitar_NONLOCAL(self, nodo):       pass

    def visitar_RAISE(self, nodo):
        if nodo.get('valor'):
            self.visitar(nodo['valor'])

    def visitar_ASSERT(self, nodo):
        if nodo.get('condicion'):
            self.visitar(nodo['condicion'])

    def visitar_LAMBDA(self, nodo):
        self.tabla.entrar_ambito()
        linea = nodo.get('linea', 0)
        for param in nodo.get('parametros', []):
            nombre = param if isinstance(param, str) else ''
            if nombre:
                self.tabla.declarar(nombre, 'parametro', linea)
        if nodo.get('cuerpo'):
            self.visitar(nodo['cuerpo'])
        self.tabla.salir_ambito()
        return 'funcion'

    def visitar_NUMERO(self, nodo):      return 'numero'
    def visitar_CADENA(self, nodo):      return 'cadena'
    def visitar_DICCIONARIO(self, nodo): return 'diccionario'
    def visitar_ACCESO(self, nodo):      return 'desconocido'

    def visitar_CONSTANTE(self, nodo):
        return 'booleano' if nodo['valor'] in ('True', 'False') else 'nulo'

    def visitar_LISTA(self, nodo):
        for elem in nodo.get('elementos', []):
            if isinstance(elem, dict):
                self.visitar(elem)
        return 'lista'

    def visitar_IDENTIFICADOR(self, nodo):
        nombre = nodo['valor']
        linea  = nodo.get('linea', 0)
        info   = self.tabla.buscar(nombre)
        if not info:
            self.errores.append((f"La variable '{nombre}' no está definida.", linea))
            return 'desconocido'
        return info['tipo']

    def visitar_OPERACION(self, nodo):
        tipo_izq = self.visitar(nodo['izquierda'])
        tipo_der = self.visitar(nodo['derecha'])
        operador = nodo['operador']

        linea = nodo.get('linea', 0)
        if linea == 0 and isinstance(nodo.get('izquierda'), dict):
            linea = nodo['izquierda'].get('linea', 0)
        if linea == 0 and isinstance(nodo.get('derecha'), dict):
            linea = nodo['derecha'].get('linea', 0)

        tipos_flexibles = ('parametro', 'iterador_for', 'desconocido', 'alias_with')

        if operador == '+':
            if (tipo_izq == 'numero' and tipo_der == 'cadena') or \
               (tipo_izq == 'cadena' and tipo_der == 'numero'):
                self.errores.append(("No se puede sumar un número con una cadena.", linea))
                return 'error'
        elif operador in ('-', '/', '//'):
            if tipo_izq == 'cadena' or tipo_der == 'cadena':
                self.errores.append((f"La operación '{operador}' no es válida para cadenas.", linea))
                return 'error'

        if tipo_izq not in tipos_flexibles and tipo_der not in tipos_flexibles:
            if tipo_izq != tipo_der and tipo_izq != 'error' and tipo_der != 'error':
                if operador not in ('==', '!=', '<', '>', '<=', '>=', 'and', 'or',
                                    'in', 'not in', 'is', 'is not'):
                    self.errores.append((f"Tipos incompatibles: '{tipo_izq}' y '{tipo_der}'.", linea))
                    return 'error'

        if tipo_izq in tipos_flexibles and tipo_der not in tipos_flexibles:
            return tipo_der
        if tipo_der in tipos_flexibles and tipo_izq not in tipos_flexibles:
            return tipo_izq
        if operador in ('==', '!=', '<', '>', '<=', '>=', 'and', 'or',
                        'in', 'not in', 'is', 'is not'):
            return 'booleano'
        return tipo_izq

    def visitar_NOT(self, nodo):
        self.visitar(nodo.get('valor', {}))
        return 'booleano'

    def visitar_NEGACION(self, nodo):
        return self.visitar(nodo.get('valor', {}))

    def visitar_YIELD(self, nodo):
        if nodo.get('valor'):
            self.visitar(nodo['valor'])
        return 'desconocido'

    def visitar_AWAIT(self, nodo):
        if nodo.get('valor'):
            self.visitar(nodo['valor'])
        return 'desconocido'
