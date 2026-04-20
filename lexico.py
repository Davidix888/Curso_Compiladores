import re


TIPOS_VALIDOS = {"int", "float", "void"}
OPERADORES_RELACIONALES = {"<", ">", "<=", ">=", "==", "!="}

token_patron = {
    "KEYWORD": r'\b(if|else|while|for|return|print|println|int|float|void)\b',
    "IDENTIFIER": r'\b[a-zA-Z_][a-zA-Z0-9_]*\b',
    "NUMBER": r'\b\d+(?:\.\d+)?\b',
    "OPERATOR": r'==|!=|<=|>=|[+\-*/=<>]',
    "DELIMITER": r'[();{},]',
    "WHITESPACE": r'\s+',
}

_contador_etiquetas = 0
_pila_salida_funcion = []


def valor_token(token):
    if isinstance(token, tuple):
        return token[1]
    return token


def indentar(texto, nivel=1, espacios=4):
    if not texto:
        return ""
    prefijo = " " * (nivel * espacios)
    return "\n".join(f"{prefijo}{linea}" if linea else "" for linea in texto.splitlines())


def identificar_tokens(texto):
    patron_general = "|".join(
        f"(?P<{token}>{patron})"
        for token, patron in token_patron.items()
    )

    patron_regex = re.compile(patron_general)
    tokens_encontrados = []
    posicion_actual = 0

    for match in patron_regex.finditer(texto):
        if match.start() != posicion_actual:
            fragmento = texto[posicion_actual:match.start()].strip()
            if fragmento:
                raise SyntaxError(f"Error lexico: secuencia no reconocida cerca de '{fragmento}'.")

        for token, valor in match.groupdict().items():
            if valor is not None and token != "WHITESPACE":
                tokens_encontrados.append((token, valor))

        posicion_actual = match.end()

    if posicion_actual != len(texto):
        fragmento = texto[posicion_actual:].strip()
        if fragmento:
            raise SyntaxError(f"Error lexico: secuencia no reconocida cerca de '{fragmento}'.")

    return tokens_encontrados


def nueva_etiqueta(prefijo):
    global _contador_etiquetas
    _contador_etiquetas += 1
    return f"{prefijo}_{_contador_etiquetas}"


def _push_salida_funcion(etiqueta):
    _pila_salida_funcion.append(etiqueta)


def _pop_salida_funcion():
    _pila_salida_funcion.pop()


def salida_funcion_actual():
    return _pila_salida_funcion[-1] if _pila_salida_funcion else None


def tipo_pascal(tipo):
    return {
        "int": "Integer",
        "float": "Real",
        "void": "Void",
    }.get(tipo, tipo)


def operador_pascal(operador):
    return {
        "==": "=",
        "!=": "<>",
    }.get(operador, operador)


def formatear_bloque_python(instrucciones, nivel=1):
    if not instrucciones:
        return indentar("pass", nivel)
    return "\n".join(indentar(instruccion.traducirPy(), nivel) for instruccion in instrucciones)


def formatear_bloque_pascal(instrucciones, nivel=1):
    if not instrucciones:
        return ""
    return "\n".join(indentar(instruccion.traducirPascal(), nivel) for instruccion in instrucciones)


def recolectar_variables_desde_instrucciones(instrucciones, variables=None):
    if variables is None:
        variables = []

    for instruccion in instrucciones:
        if isinstance(instruccion, NodoAsignacion) and instruccion.tipo is not None:
            variables.append((valor_token(instruccion.tipo), valor_token(instruccion.nombre)))
        elif isinstance(instruccion, NodoIf):
            recolectar_variables_desde_instrucciones(instruccion.cuerpo_then, variables)
            recolectar_variables_desde_instrucciones(instruccion.cuerpo_else, variables)
        elif isinstance(instruccion, NodoWhile):
            recolectar_variables_desde_instrucciones(instruccion.cuerpo, variables)
        elif isinstance(instruccion, NodoFor):
            if isinstance(instruccion.inicializacion, NodoAsignacion) and instruccion.inicializacion.tipo is not None:
                variables.append(
                    (
                        valor_token(instruccion.inicializacion.tipo),
                        valor_token(instruccion.inicializacion.nombre),
                    )
                )
            recolectar_variables_desde_instrucciones(instruccion.cuerpo, variables)

    return variables


class NodoAST:
    def traducirPy(self):
        raise NotImplementedError("Metodo traducirPy() no implementado en este Nodo.")

    def traducirPascal(self):
        raise NotImplementedError("Metodo traducirPascal() no implementado en este Nodo.")

    def generarCodigo(self):
        raise NotImplementedError("Metodo generarCodigo() no implementado en este Nodo.")


class NodoPrograma(NodoAST):
    def __init__(self, funciones, main):
        self.funciones = funciones
        self.main = main

    def traducirPy(self):
        bloques = [funcion.traducirPy() for funcion in self.funciones]
        bloques.append(self.main.traducirPy())
        bloques.append("if __name__ == '__main__':\n    main()")
        return "\n\n".join(bloques)

    def traducirPascal(self):
        partes = ["program Noname;", ""]

        for funcion in self.funciones:
            partes.append(funcion.traducirPascal())
            partes.append("")

        variables_main = self.main.obtenerVariables(incluir_parametros=False)
        if variables_main:
            partes.append("var")
            for tipo, nombre in variables_main:
                partes.append(f"    {nombre}: {tipo_pascal(tipo)};")
            partes.append("")

        partes.append("begin")
        bloque_main = formatear_bloque_pascal(self.main.cuerpo, 1)
        if bloque_main:
            partes.append(bloque_main)
        partes.append("end.")

        return "\n".join(partes)

    def recolectarVariables(self):
        variables = []
        declaradas = set()

        for funcion in self.funciones + [self.main]:
            for tipo, nombre in funcion.obtenerVariables(incluir_parametros=True):
                if nombre not in declaradas:
                    variables.append((tipo, nombre))
                    declaradas.add(nombre)

        return variables

    def generarCodigo(self):
        data = [
            "section .data",
            '   fmt_print db "%d", 0',
            '   fmt_println db "%d", 10, 0',
            '   fmt_newline db 10, 0',
            '   fmt_empty db "", 0',
            "",
        ]
        bss = ["section .bss"]
        for tipo, nombre in self.recolectarVariables():
            reserva = "resq 1" if tipo == "float" else "resd 1"
            bss.append(f"   {nombre} {reserva}")

        text = ["", "section .text", "global main", "extern printf", ""]

        for funcion in self.funciones + [self.main]:
            text.append(funcion.generarCodigo())

        return "\n".join(data + bss + text)


class NodoFuncion(NodoAST):
    def __init__(self, tipo, nombre, parametros, cuerpo):
        self.tipo = tipo
        self.nombre = nombre
        self.parametros = parametros
        self.cuerpo = cuerpo

    def obtenerVariables(self, incluir_parametros=False):
        variables = []
        vistos = set()

        if incluir_parametros:
            for parametro in self.parametros:
                registro = (valor_token(parametro.tipo), valor_token(parametro.nombre))
                if registro[1] not in vistos:
                    variables.append(registro)
                    vistos.add(registro[1])

        for tipo, nombre in recolectar_variables_desde_instrucciones(self.cuerpo):
            if nombre not in vistos:
                variables.append((tipo, nombre))
                vistos.add(nombre)

        return variables

    def traducirPy(self):
        parametros = ", ".join(parametro.traducirPy() for parametro in self.parametros)
        cuerpo = formatear_bloque_python(self.cuerpo, 1)
        return f"def {valor_token(self.nombre)}({parametros}):\n{cuerpo}"

    def traducirPascal(self):
        nombre = valor_token(self.nombre)
        parametros = "; ".join(parametro.traducirPascal() for parametro in self.parametros)
        variables = self.obtenerVariables(incluir_parametros=False)

        if valor_token(self.tipo) == "void":
            cabecera = f"procedure {nombre}({parametros});" if parametros else f"procedure {nombre};"
        else:
            cabecera = (
                f"function {nombre}({parametros}): {tipo_pascal(valor_token(self.tipo))};"
                if parametros
                else f"function {nombre}: {tipo_pascal(valor_token(self.tipo))};"
            )

        partes = [cabecera]
        if variables:
            partes.append("var")
            for tipo, variable in variables:
                partes.append(f"    {variable}: {tipo_pascal(tipo)};")
        partes.append("begin")
        bloque = formatear_bloque_pascal(self.cuerpo, 1)
        if bloque:
            partes.append(bloque)
        partes.append("end;")
        return "\n".join(partes)

    def generarCodigo(self):
        etiqueta_salida = nueva_etiqueta(f"{valor_token(self.nombre)}_exit")
        _push_salida_funcion(etiqueta_salida)

        codigo = [
            f"{valor_token(self.nombre)}:",
            "   push ebp",
            "   mov ebp, esp",
        ]

        for indice, parametro in enumerate(self.parametros):
            desplazamiento = 8 + (indice * 4)
            codigo.append(f"   mov eax, [ebp+{desplazamiento}]")
            codigo.append(f"   mov [{valor_token(parametro.nombre)}], eax")

        for instruccion in self.cuerpo:
            codigo.append(instruccion.generarCodigo())

        codigo.extend(
            [
                f"{etiqueta_salida}:",
                "   mov esp, ebp",
                "   pop ebp",
                "   ret",
                "",
            ]
        )

        _pop_salida_funcion()
        return "\n".join(codigo)


class NodoParametro(NodoAST):
    def __init__(self, tipo, nombre):
        self.tipo = tipo
        self.nombre = nombre

    def traducirPy(self):
        return valor_token(self.nombre)

    def traducirPascal(self):
        return f"{valor_token(self.nombre)}: {tipo_pascal(valor_token(self.tipo))}"

    def generarCodigo(self):
        return ""


class NodoAsignacion(NodoAST):
    def __init__(self, nombre, expresion=None, tipo=None):
        self.nombre = nombre
        self.expresion = expresion
        self.tipo = tipo

    def traducirPy(self):
        expresion = self.expresion.traducirPy() if self.expresion is not None else "0"
        return f"{valor_token(self.nombre)} = {expresion}"

    def traducirPascal(self):
        expresion = self.expresion.traducirPascal() if self.expresion is not None else "0"
        return f"{valor_token(self.nombre)} := {expresion};"

    def generarCodigo(self):
        if self.expresion is None:
            return f"   mov dword [{valor_token(self.nombre)}], 0"

        codigo = self.expresion.generarCodigo()
        codigo += f"\n   mov [{valor_token(self.nombre)}], eax"
        return codigo


class NodoOperacion(NodoAST):
    def __init__(self, izquierda, operador, derecha):
        self.izquierda = izquierda
        self.operador = operador
        self.derecha = derecha

    def traducirPy(self):
        return f"{self.izquierda.traducirPy()} {valor_token(self.operador)} {self.derecha.traducirPy()}"

    def traducirPascal(self):
        operador = operador_pascal(valor_token(self.operador))
        return f"{self.izquierda.traducirPascal()} {operador} {self.derecha.traducirPascal()}"

    def generarCodigo(self):
        codigo = [
            self.izquierda.generarCodigo(),
            "   push eax",
            self.derecha.generarCodigo(),
            "   mov ebx, eax",
            "   pop eax",
        ]

        operador = valor_token(self.operador)
        if operador == "+":
            codigo.append("   add eax, ebx")
        elif operador == "-":
            codigo.append("   sub eax, ebx")
        elif operador == "*":
            codigo.append("   imul eax, ebx")
        elif operador == "/":
            codigo.append("   cdq")
            codigo.append("   idiv ebx")
        elif operador in OPERADORES_RELACIONALES:
            instruccion = {
                "<": "setl",
                ">": "setg",
                "<=": "setle",
                ">=": "setge",
                "==": "sete",
                "!=": "setne",
            }[operador]
            codigo.append("   cmp eax, ebx")
            codigo.append(f"   {instruccion} al")
            codigo.append("   movzx eax, al")
        else:
            raise ValueError(f"Operador no soportado en ensamblador: {operador}")

        return "\n".join(codigo)

    def optimizar(self):
        izquierda = self.izquierda.optimizar() if isinstance(self.izquierda, NodoOperacion) else self.izquierda
        derecha = self.derecha.optimizar() if isinstance(self.derecha, NodoOperacion) else self.derecha
        operador = valor_token(self.operador)

        if isinstance(izquierda, NodoNumero) and isinstance(derecha, NodoNumero) and operador not in OPERADORES_RELACIONALES:
            izq = float(valor_token(izquierda.valor))
            der = float(valor_token(derecha.valor))

            if operador == "+":
                valor = izq + der
            elif operador == "-":
                valor = izq - der
            elif operador == "*":
                valor = izq * der
            elif operador == "/":
                valor = izq / der
            else:
                return NodoOperacion(izquierda, self.operador, derecha)

            if valor.is_integer():
                valor = int(valor)
            return NodoNumero(("NUMBER", str(valor)))

        return NodoOperacion(izquierda, self.operador, derecha)


class NodoLlamadaFuncion(NodoAST):
    def __init__(self, nombre_funcion, argumentos):
        self.nombre_funcion = nombre_funcion
        self.argumentos = argumentos

    def traducirPy(self):
        argumentos = ", ".join(argumento.traducirPy() for argumento in self.argumentos)
        return f"{self.nombre_funcion}({argumentos})"

    def traducirPascal(self):
        argumentos = ", ".join(argumento.traducirPascal() for argumento in self.argumentos)
        return f"{self.nombre_funcion}({argumentos})"

    def generarCodigo(self):
        codigo = []
        for argumento in reversed(self.argumentos):
            codigo.append(argumento.generarCodigo())
            codigo.append("   push eax")
        codigo.append(f"   call {self.nombre_funcion}")
        if self.argumentos:
            codigo.append(f"   add esp, {len(self.argumentos) * 4}")
        return "\n".join(codigo)


class NodoLlamadaInstruccion(NodoAST):
    def __init__(self, llamada):
        self.llamada = llamada

    def traducirPy(self):
        return self.llamada.traducirPy()

    def traducirPascal(self):
        return f"{self.llamada.traducirPascal()};"

    def generarCodigo(self):
        return self.llamada.generarCodigo()


class NodoPrint(NodoAST):
    def __init__(self, expresion, salto_linea=False):
        self.expresion = expresion
        self.salto_linea = salto_linea

    def traducirPy(self):
        if self.expresion is None:
            return "print()" if self.salto_linea else "print(end='')"

        expresion = self.expresion.traducirPy()
        if self.salto_linea:
            return f"print({expresion})"
        return f"print({expresion}, end='')"

    def traducirPascal(self):
        nombre = "writeln" if self.salto_linea else "write"
        if self.expresion is None:
            return f"{nombre};"
        return f"{nombre}({self.expresion.traducirPascal()});"

    def generarCodigo(self):
        if self.expresion is None:
            etiqueta_formato = "fmt_newline" if self.salto_linea else "fmt_empty"
            return "\n".join(
                [
                    f"   push dword {etiqueta_formato}",
                    "   call printf",
                    "   add esp, 4",
                ]
            )

        etiqueta_formato = "fmt_println" if self.salto_linea else "fmt_print"
        codigo = [
            self.expresion.generarCodigo(),
            "   push eax",
            f"   push dword {etiqueta_formato}",
            "   call printf",
            "   add esp, 8",
        ]
        return "\n".join(codigo)


class NodoIf(NodoAST):
    def __init__(self, condicion, cuerpo_then, cuerpo_else=None):
        self.condicion = condicion
        self.cuerpo_then = cuerpo_then
        self.cuerpo_else = cuerpo_else or []

    def traducirPy(self):
        partes = [f"if {self.condicion.traducirPy()}:", formatear_bloque_python(self.cuerpo_then, 1)]
        if self.cuerpo_else:
            partes.append("else:")
            partes.append(formatear_bloque_python(self.cuerpo_else, 1))
        return "\n".join(partes)

    def traducirPascal(self):
        partes = [f"if {self.condicion.traducirPascal()} then", "begin"]
        bloque_then = formatear_bloque_pascal(self.cuerpo_then, 1)
        if bloque_then:
            partes.append(bloque_then)
        partes.append("end")
        if self.cuerpo_else:
            partes.append("else")
            partes.append("begin")
            bloque_else = formatear_bloque_pascal(self.cuerpo_else, 1)
            if bloque_else:
                partes.append(bloque_else)
            partes.append("end;")
        else:
            partes[-1] = "end;"
        return "\n".join(partes)

    def generarCodigo(self):
        etiqueta_else = nueva_etiqueta("else")
        etiqueta_fin = nueva_etiqueta("endif")

        codigo = [
            self.condicion.generarCodigo(),
            "   cmp eax, 0",
            f"   je {etiqueta_else if self.cuerpo_else else etiqueta_fin}",
        ]

        for instruccion in self.cuerpo_then:
            codigo.append(instruccion.generarCodigo())

        if self.cuerpo_else:
            codigo.extend(
                [
                    f"   jmp {etiqueta_fin}",
                    f"{etiqueta_else}:",
                ]
            )
            for instruccion in self.cuerpo_else:
                codigo.append(instruccion.generarCodigo())

        codigo.append(f"{etiqueta_fin}:")
        return "\n".join(codigo)


class NodoWhile(NodoAST):
    def __init__(self, condicion, cuerpo):
        self.condicion = condicion
        self.cuerpo = cuerpo

    def traducirPy(self):
        return f"while {self.condicion.traducirPy()}:\n{formatear_bloque_python(self.cuerpo, 1)}"

    def traducirPascal(self):
        partes = [f"while {self.condicion.traducirPascal()} do", "begin"]
        bloque = formatear_bloque_pascal(self.cuerpo, 1)
        if bloque:
            partes.append(bloque)
        partes.append("end;")
        return "\n".join(partes)

    def generarCodigo(self):
        etiqueta_inicio = nueva_etiqueta("while_inicio")
        etiqueta_fin = nueva_etiqueta("while_fin")
        codigo = [f"{etiqueta_inicio}:", self.condicion.generarCodigo(), "   cmp eax, 0", f"   je {etiqueta_fin}"]
        for instruccion in self.cuerpo:
            codigo.append(instruccion.generarCodigo())
        codigo.extend([f"   jmp {etiqueta_inicio}", f"{etiqueta_fin}:"])
        return "\n".join(codigo)


class NodoFor(NodoAST):
    def __init__(self, inicializacion, condicion, actualizacion, cuerpo):
        self.inicializacion = inicializacion
        self.condicion = condicion
        self.actualizacion = actualizacion
        self.cuerpo = cuerpo

    def traducirPy(self):
        partes = []
        if self.inicializacion is not None:
            partes.append(self.inicializacion.traducirPy())
        condicion = self.condicion.traducirPy() if self.condicion is not None else "True"
        cuerpo = list(self.cuerpo)
        if self.actualizacion is not None:
            cuerpo = cuerpo + [self.actualizacion]
        partes.append(f"while {condicion}:")
        partes.append(formatear_bloque_python(cuerpo, 1))
        return "\n".join(partes)

    def traducirPascal(self):
        partes = ["begin"]
        if self.inicializacion is not None:
            partes.append(indentar(self.inicializacion.traducirPascal(), 1))
        condicion = self.condicion.traducirPascal() if self.condicion is not None else "1 = 1"
        partes.append(indentar(f"while {condicion} do", 1))
        partes.append(indentar("begin", 1))
        bloque = list(self.cuerpo)
        if self.actualizacion is not None:
            bloque = bloque + [self.actualizacion]
        bloque_pascal = formatear_bloque_pascal(bloque, 2)
        if bloque_pascal:
            partes.append(bloque_pascal)
        partes.append(indentar("end;", 1))
        partes.append("end;")
        return "\n".join(partes)

    def generarCodigo(self):
        etiqueta_inicio = nueva_etiqueta("for_inicio")
        etiqueta_fin = nueva_etiqueta("for_fin")
        codigo = []

        if self.inicializacion is not None:
            codigo.append(self.inicializacion.generarCodigo())

        codigo.append(f"{etiqueta_inicio}:")
        if self.condicion is not None:
            codigo.extend([self.condicion.generarCodigo(), "   cmp eax, 0", f"   je {etiqueta_fin}"])

        for instruccion in self.cuerpo:
            codigo.append(instruccion.generarCodigo())

        if self.actualizacion is not None:
            codigo.append(self.actualizacion.generarCodigo())

        codigo.extend([f"   jmp {etiqueta_inicio}", f"{etiqueta_fin}:"])
        return "\n".join(codigo)


class NodoRetorno(NodoAST):
    def __init__(self, expresion):
        self.expresion = expresion

    def traducirPy(self):
        return f"return {self.expresion.traducirPy()}"

    def traducirPascal(self):
        return f"exit({self.expresion.traducirPascal()});"

    def generarCodigo(self):
        codigo = self.expresion.generarCodigo()
        etiqueta_salida = salida_funcion_actual()
        if etiqueta_salida:
            codigo += f"\n   jmp {etiqueta_salida}"
        return codigo


class NodoIdentificador(NodoAST):
    def __init__(self, nombre):
        self.nombre = nombre

    def traducirPy(self):
        return valor_token(self.nombre)

    def traducirPascal(self):
        return valor_token(self.nombre)

    def generarCodigo(self):
        return f"   mov eax, [{valor_token(self.nombre)}]"


class NodoNumero(NodoAST):
    def __init__(self, valor):
        self.valor = valor

    def traducirPy(self):
        return str(valor_token(self.valor))

    def traducirPascal(self):
        return str(valor_token(self.valor))

    def generarCodigo(self):
        literal = str(valor_token(self.valor))
        if "." in literal:
            raise ValueError("La generacion de ensamblador solo soporta numeros enteros.")
        return f"   mov eax, {literal}"
