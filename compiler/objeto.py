# compiler/objeto.py
"""
Generador de Código Objeto (Ensamblador x86 educativo).

Toma el código de pila optimizado y lo traduce a instrucciones
ensamblador x86 con secciones .data y .text, similar a NASM/MASM.

Cada instrucción de pila se mapea a una o varias instrucciones x86:
  PUSH val      →  mov eax, val  /  push eax
  LOAD var      →  mov eax, [var]  /  push eax
  STORE var     →  pop eax  /  mov [var], eax
  ADD           →  pop ebx  /  pop eax  /  add eax, ebx  /  push eax
  IF_FALSE L    →  pop eax  /  test eax, eax  /  jz L
  GOTO L        →  jmp L
  LABEL L       →  L:
  CALL f n      →  call f
  RETURN        →  pop eax  /  ret
"""

import re as _re

_RE_PUSH_NUM  = _re.compile(r'^\s*PUSH\s+(-?\d+(?:\.\d+)?)\s*$')
_RE_PUSH_STR  = _re.compile(r"^\s*PUSH\s+('[^']*'|\"[^\"]*\")\s*$")
_RE_PUSH_CONST = _re.compile(r'^\s*PUSH\s+(True|False|None)\s*$')
_RE_PUSH_VAR  = _re.compile(r'^\s*PUSH\s+(\w+)\s*$')
_RE_LOAD      = _re.compile(r'^\s*LOAD\s+(\w+)\s*$')
_RE_STORE     = _re.compile(r'^\s*STORE\s+(\w+)\s*$')
_RE_LABEL     = _re.compile(r'^\s*LABEL\s+(L\d+)\s*$')
_RE_GOTO      = _re.compile(r'^\s*GOTO\s+(L\d+)\s*$')
_RE_IF_FALSE  = _re.compile(r'^\s*IF_FALSE\s+(L\d+)\s*$')
_RE_FOR_ITER  = _re.compile(r'^\s*FOR_ITER\s+(L\d+)\s*$')
_RE_CALL      = _re.compile(r'^\s*CALL\s+(\w+)\s+(\d+)\s*$')
_RE_MAKE_FUNC = _re.compile(r'^\s*MAKE_FUNC\s+(\w+)\s*$')
_RE_LOAD_PARAM = _re.compile(r'^\s*LOAD_PARAM\s+(\w+)\s*$')
_RE_BUILD_LIST = _re.compile(r'^\s*BUILD_LIST\s+(\d+)\s*$')
_RE_CMP_OP    = _re.compile(r'^\s*(CMP_EQ|CMP_NE|CMP_LT|CMP_GT|CMP_LE|CMP_GE)\s*$')

_CMP_JUMP = {
    'CMP_EQ': 'je',
    'CMP_NE': 'jne',
    'CMP_LT': 'jl',
    'CMP_GT': 'jg',
    'CMP_LE': 'jle',
    'CMP_GE': 'jge',
}

_ARITM = {
    'ADD':  'add eax, ebx',
    'SUB':  'sub eax, ebx',
    'MUL':  'imul eax, ebx',
    'DIV':  'cdq\n    idiv ebx',
    'IDIV': 'cdq\n    idiv ebx',
    'MOD':  'cdq\n    idiv ebx\n    mov eax, edx',
    'POW':  '; pow(eax, ebx)  [llamada a librería]',
}

_LOGIC = {
    'AND':  ('and', 'eax', 'ebx'),
    'OR':   ('or',  'eax', 'ebx'),
}


class GeneradorObjeto:
    """
    Convierte instrucciones de pila en ensamblador x86 educativo (estilo NASM).
    """

    def __init__(self):
        self._vars   = []   # variables para sección .data
        self._funcs  = []   # funciones declaradas
        self._salida = []   # líneas de código
        self._str_cnt = 0
        self._str_map = {}  # cadena → etiqueta

    def _emit(self, line, indent=1):
        prefix = '    ' * indent
        self._salida.append(prefix + line)

    def _emit_raw(self, line):
        self._salida.append(line)

    def _emit_comment(self, comment):
        self._salida.append(f'    ; {comment}')

    def _reg_var(self, name):
        if name not in self._vars:
            self._vars.append(name)

    def _reg_str(self, s):
        if s not in self._str_map:
            self._str_cnt += 1
            lbl = f'str_{self._str_cnt}'
            self._str_map[s] = lbl
        return self._str_map[s]

    def generar(self, instrucciones_pila):
        """
        Devuelve la lista de líneas del ensamblador generado.
        """
        self._vars   = []
        self._funcs  = []
        self._salida = []
        self._str_cnt = 0
        self._str_map = {}

        # Primera pasada: recoger variables y funciones
        for raw in instrucciones_pila:
            instr = raw.strip()
            ms = _RE_STORE.match(instr)
            if ms:
                self._reg_var(ms.group(1))
            ml = _RE_LOAD.match(instr)
            if ml:
                self._reg_var(ml.group(1))
            mf = _RE_MAKE_FUNC.match(instr)
            if mf:
                self._funcs.append(mf.group(1))
            mp = _RE_PUSH_STR.match(instr)
            if mp:
                self._reg_str(mp.group(1))

        # Construir la salida
        self._emit_seccion_data()
        self._emit_raw('')
        self._emit_seccion_text(instrucciones_pila)

        return list(self._salida)

    def _emit_seccion_data(self):
        self._emit_raw('; ─────────────────────────────────────────')
        self._emit_raw('; Sección de datos (variables y constantes)')
        self._emit_raw('; ─────────────────────────────────────────')
        self._emit_raw('section .data')

        for v in self._vars:
            self._emit(f'{v:<16} dd 0          ; variable entera (4 bytes)', 1)

        for s, lbl in self._str_map.items():
            self._emit(f'{lbl:<16} db {s}, 0   ; cadena de texto', 1)

        if not self._vars and not self._str_map:
            self._emit('; (sin variables globales)', 1)

    def _emit_seccion_text(self, instrucciones):
        self._emit_raw('')
        self._emit_raw('; ─────────────────────────────────────────')
        self._emit_raw('; Sección de código')
        self._emit_raw('; ─────────────────────────────────────────')
        self._emit_raw('section .text')
        self._emit('global _start', 1)
        self._emit_raw('')
        self._emit_raw('_start:')
        self._emit('; ── inicio del programa ──────────────────', 1)

        in_func_stack = []

        for raw in instrucciones:
            instr = raw.strip()
            if not instr:
                continue

            indent = 1

            # ── MAKE_FUNC ────────────────────────────────
            mf = _RE_MAKE_FUNC.match(instr)
            if mf:
                fname = mf.group(1)
                in_func_stack.append(fname)
                self._emit_raw('')
                self._emit_raw(f'{fname}:')
                self._emit('; ── prólogo ──', 1)
                self._emit('push ebp', 1)
                self._emit('mov ebp, esp', 1)
                continue

            if instr == 'END_FUNC':
                self._emit('; ── epílogo ──', 1)
                self._emit('mov esp, ebp', 1)
                self._emit('pop ebp', 1)
                self._emit('ret', 1)
                if in_func_stack:
                    in_func_stack.pop()
                continue

            # ── LOAD_PARAM ───────────────────────────────
            mlp = _RE_LOAD_PARAM.match(instr)
            if mlp:
                pname = mlp.group(1)
                self._emit(f'; parámetro: {pname} disponible en [ebp+8]', 1)
                self._emit(f'mov eax, [ebp+8]   ; cargar parámetro {pname}', 1)
                self._emit(f'push eax', 1)
                continue

            # ── LABEL ────────────────────────────────────
            ml = _RE_LABEL.match(instr)
            if ml:
                self._emit_raw(f'  {ml.group(1)}:')
                continue

            # ── GOTO ─────────────────────────────────────
            mg = _RE_GOTO.match(instr)
            if mg:
                self._emit(f'jmp {mg.group(1)}', indent)
                continue

            # ── IF_FALSE ─────────────────────────────────
            mif = _RE_IF_FALSE.match(instr)
            if mif:
                self._emit('; evaluar condición', indent)
                self._emit('pop eax', indent)
                self._emit('test eax, eax', indent)
                self._emit(f'jz {mif.group(1)}', indent)
                continue

            # ── FOR_ITER ─────────────────────────────────
            mfi = _RE_FOR_ITER.match(instr)
            if mfi:
                self._emit('; avanzar iterador', indent)
                self._emit('pop eax', indent)
                self._emit('test eax, eax', indent)
                self._emit(f'jz {mfi.group(1)}', indent)
                continue

            # ── PUSH número ──────────────────────────────
            mpn = _RE_PUSH_NUM.match(instr)
            if mpn:
                val = mpn.group(1)
                self._emit(f'mov eax, {val}', indent)
                self._emit('push eax', indent)
                continue

            # ── PUSH constante (True/False/None) ─────────
            mpc = _RE_PUSH_CONST.match(instr)
            if mpc:
                val = mpc.group(1)
                num = '1' if val == 'True' else '0'
                self._emit(f'mov eax, {num}          ; {val}', indent)
                self._emit('push eax', indent)
                continue

            # ── PUSH cadena ──────────────────────────────
            mps = _RE_PUSH_STR.match(instr)
            if mps:
                lbl = self._reg_str(mps.group(1))
                self._emit(f'mov eax, {lbl}', indent)
                self._emit('push eax', indent)
                continue

            # ── PUSH variable/identificador ───────────────
            mpv = _RE_PUSH_VAR.match(instr)
            if mpv:
                val = mpv.group(1)
                self._emit(f'mov eax, {val}', indent)
                self._emit('push eax', indent)
                continue

            # ── LOAD ─────────────────────────────────────
            mld = _RE_LOAD.match(instr)
            if mld:
                var = mld.group(1)
                self._emit(f'mov eax, [{var}]', indent)
                self._emit('push eax', indent)
                continue

            # ── STORE ────────────────────────────────────
            mst = _RE_STORE.match(instr)
            if mst:
                var = mst.group(1)
                self._emit('pop eax', indent)
                self._emit(f'mov [{var}], eax', indent)
                continue

            # ── Operaciones aritméticas ───────────────────
            if instr in _ARITM:
                self._emit('pop ebx', indent)
                self._emit('pop eax', indent)
                for line in _ARITM[instr].split('\n'):
                    self._emit(line.strip(), indent)
                self._emit('push eax', indent)
                continue

            # ── NEG ──────────────────────────────────────
            if instr == 'NEG':
                self._emit('pop eax', indent)
                self._emit('neg eax', indent)
                self._emit('push eax', indent)
                continue

            # ── NOT ──────────────────────────────────────
            if instr == 'NOT':
                self._emit('pop eax', indent)
                self._emit('xor eax, 1', indent)
                self._emit('push eax', indent)
                continue

            # ── Comparaciones ────────────────────────────
            mcmp = _RE_CMP_OP.match(instr)
            if mcmp:
                op = mcmp.group(1)
                jmp = _CMP_JUMP.get(op, 'je')
                self._emit('pop ebx', indent)
                self._emit('pop eax', indent)
                self._emit('cmp eax, ebx', indent)
                self._emit(f'{jmp} .cmp_true', indent)
                self._emit('mov eax, 0', indent)
                self._emit('jmp .cmp_end', indent)
                self._emit('.cmp_true:', indent)
                self._emit('mov eax, 1', indent)
                self._emit('.cmp_end:', indent)
                self._emit('push eax', indent)
                continue

            # ── AND / OR ─────────────────────────────────
            if instr in _LOGIC:
                op, r1, r2 = _LOGIC[instr]
                self._emit('pop ebx', indent)
                self._emit('pop eax', indent)
                self._emit(f'{op} {r1}, {r2}', indent)
                self._emit('push eax', indent)
                continue

            # ── CALL ─────────────────────────────────────
            mc = _RE_CALL.match(instr)
            if mc:
                fname, nargs = mc.group(1), mc.group(2)
                self._emit(f'call {fname}', indent)
                if int(nargs) > 0:
                    self._emit(f'add esp, {int(nargs) * 4}    ; limpiar {nargs} arg(s)', indent)
                self._emit('push eax                ; guardar valor de retorno', indent)
                continue

            # ── RETURN ───────────────────────────────────
            if instr == 'RETURN':
                self._emit('pop eax', indent)
                self._emit('ret', indent)
                continue

            # ── POP ──────────────────────────────────────
            if instr == 'POP':
                self._emit('pop eax                 ; descartar valor', indent)
                continue

            # ── GET_ITER ─────────────────────────────────
            if instr == 'GET_ITER':
                self._emit('; obtener iterador del tope de pila', indent)
                self._emit('pop eax', indent)
                self._emit('push eax                ; iterador listo', indent)
                continue

            # ── BUILD_LIST ───────────────────────────────
            mbl = _RE_BUILD_LIST.match(instr)
            if mbl:
                n = int(mbl.group(1))
                self._emit(f'; construir lista de {n} elemento(s)', indent)
                self._emit(f'mov ecx, {n}', indent)
                self._emit('call __build_list', indent)
                self._emit('push eax', indent)
                continue

            # ── SETUP_EXCEPT / POP_EXCEPT / MATCH_EXCEPT ─
            if instr == 'SETUP_EXCEPT':
                self._emit('; configurar manejador de excepción', indent)
                continue
            if instr == 'POP_EXCEPT':
                self._emit('; limpiar manejador de excepción', indent)
                continue
            if instr.startswith('MATCH_EXCEPT'):
                exc = instr.replace('MATCH_EXCEPT', '').strip() or 'Exception'
                self._emit(f'; verificar si la excepción es {exc}', indent)
                continue

            if instr.startswith('MAKE_CLASS'):
                cname = instr.replace('MAKE_CLASS', '').strip()
                self._emit_raw(f'')
                self._emit_raw(f'; ── clase: {cname} ──')
                continue

            if instr == 'END_CLASS':
                self._emit_raw(f'; ── fin clase ──')
                continue

            # ── fallback: comentario ─────────────────────
            if instr:
                self._emit(f'; [{instr}]', indent)

        # Fin del programa
        self._emit_raw('')
        self._emit_raw('_exit:')
        self._emit('; ── llamada al sistema para terminar ──', 1)
        self._emit('mov eax, 1       ; syscall: exit', 1)
        self._emit('xor ebx, ebx     ; código de salida 0', 1)
        self._emit('int 0x80         ; interrupción al SO', 1)
