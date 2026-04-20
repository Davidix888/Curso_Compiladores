import lexico


def valor_token(token):
    return lexico.valor_token(token)


class TablaSimbolos:
    def __init__(self):
        self.ambitos = []
        self.funciones = {}
        self.registro = []
        self.contadores_ambito = {}
        self.entrar_ambito("global")

    def entrar_ambito(self, nombre):
        self.ambitos.append({"nombre": nombre, "variables": {}})

    def salir_ambito(self):
        if len(self.ambitos) == 1:
            raise Exception("Error semantico: no se puede salir del ambito global.")
        self.ambitos.pop()

    def ambito_actual(self):
        return self.ambitos[-1]

    def nombre_ambito_actual(self):
        return self.ambito_actual()["nombre"]

    def crear_nombre_ambito(self, prefijo):
        self.contadores_ambito[prefijo] = self.contadores_ambito.get(prefijo, 0) + 1
        return f"{prefijo}_{self.contadores_ambito[prefijo]}"

    def declarar_variable(self, nombre, tipo, categoria="variable"):
        variables = self.ambito_actual()["variables"]
        if nombre in variables:
            raise Exception(f"Error semantico: la variable {nombre} ya fue declarada en este ambito.")

        simbolo = {
            "nombre": nombre,
            "tipo": tipo,
            "categoria": categoria,
            "ambito": self.nombre_ambito_actual(),
        }
        variables[nombre] = simbolo
        self.registro.append(simbolo.copy())

    def obtener_tipo_variable(self, nombre):
        for ambito in reversed(self.ambitos):
            if nombre in ambito["variables"]:
                return ambito["variables"][nombre]["tipo"]
        raise Exception(f"Error semantico: la variable {nombre} no esta definida.")

    def declarar_funcion(self, nombre, tipo_retorno, parametros):
        if nombre in self.funciones:
            raise Exception(f"Error semantico: la funcion {nombre} ya esta definida.")

        simbolo = {
            "nombre": nombre,
            "tipo_retorno": tipo_retorno,
            "parametros": list(parametros),
            "categoria": "funcion",
            "ambito": "global",
        }
        self.funciones[nombre] = simbolo
        self.registro.append(simbolo.copy())

    def obtener_info_funcion(self, nombre):
        if nombre not in self.funciones:
            raise Exception(f"Error semantico: la funcion {nombre} no esta definida.")
        return self.funciones[nombre]

    def reporte(self):
        ambitos = {}
        for simbolo in self.registro:
            nombre_ambito = simbolo["ambito"]
            ambitos.setdefault(nombre_ambito, []).append(simbolo)

        return [
            {
                "ambito": nombre_ambito,
                "simbolos": simbolos,
            }
            for nombre_ambito, simbolos in ambitos.items()
        ]


class AnalizadorSemantico:
    def __init__(self):
        self.tabla_simbolos = TablaSimbolos()
        self.tipo_retorno_actual = None

    def analizar(self, nodo):
        metodo = f"visitar_{type(nodo).__name__}"
        visitante = getattr(self, metodo, None)
        if visitante is None:
            raise Exception(f"No se ha implementado el analisis semantico para {type(nodo).__name__}")
        return visitante(nodo)

    def es_tipo_numerico(self, tipo):
        return tipo in {"int", "float"}

    def puede_convertirse(self, tipo_origen, tipo_destino):
        if tipo_origen == tipo_destino:
            return True
        return tipo_origen == "int" and tipo_destino == "float"

    def tipo_resultante_numerico(self, tipo_izquierda, tipo_derecha):
        if "float" in {tipo_izquierda, tipo_derecha}:
            return "float"
        return "int"

    def registrar_funcion(self, funcion):
        self.tabla_simbolos.declarar_funcion(
            valor_token(funcion.nombre),
            valor_token(funcion.tipo),
            [valor_token(parametro.tipo) for parametro in funcion.parametros],
        )

    def reporte_tabla_simbolos(self):
        return self.tabla_simbolos.reporte()

    def visitar_NodoPrograma(self, nodo):
        for funcion in nodo.funciones:
            self.registrar_funcion(funcion)
        self.registrar_funcion(nodo.main)

        for funcion in nodo.funciones:
            self.analizar(funcion)
        self.analizar(nodo.main)

    def visitar_NodoFuncion(self, nodo):
        tipo_anterior = self.tipo_retorno_actual
        self.tipo_retorno_actual = valor_token(nodo.tipo)

        self.tabla_simbolos.entrar_ambito(valor_token(nodo.nombre))
        for parametro in nodo.parametros:
            self.tabla_simbolos.declarar_variable(
                valor_token(parametro.nombre),
                valor_token(parametro.tipo),
                categoria="parametro",
            )

        for instruccion in nodo.cuerpo:
            self.analizar(instruccion)

        self.tabla_simbolos.salir_ambito()
        self.tipo_retorno_actual = tipo_anterior

    def visitar_NodoAsignacion(self, nodo):
        nombre = valor_token(nodo.nombre)

        if nodo.tipo is not None:
            tipo_declarado = valor_token(nodo.tipo)
            tipo_expresion = tipo_declarado if nodo.expresion is None else self.analizar(nodo.expresion)
            if not self.puede_convertirse(tipo_expresion, tipo_declarado):
                raise Exception(
                    f"Error semantico: la variable {nombre} esperaba {tipo_declarado} "
                    f"pero recibio {tipo_expresion}."
                )
            self.tabla_simbolos.declarar_variable(nombre, tipo_declarado)
            return tipo_declarado

        tipo_variable = self.tabla_simbolos.obtener_tipo_variable(nombre)
        tipo_expresion = self.analizar(nodo.expresion)
        if not self.puede_convertirse(tipo_expresion, tipo_variable):
            raise Exception(
                f"Error semantico: no se puede asignar {tipo_expresion} a {nombre} "
                f"porque fue declarado como {tipo_variable}."
            )
        return tipo_variable

    def visitar_NodoOperacion(self, nodo):
        tipo_izquierda = self.analizar(nodo.izquierda)
        tipo_derecha = self.analizar(nodo.derecha)
        operador = valor_token(nodo.operador)

        if not self.es_tipo_numerico(tipo_izquierda) or not self.es_tipo_numerico(tipo_derecha):
            raise Exception(f"Error semantico: el operador {operador} requiere tipos numericos.")

        if operador in lexico.OPERADORES_RELACIONALES:
            return "int"

        return self.tipo_resultante_numerico(tipo_izquierda, tipo_derecha)

    def visitar_NodoNumero(self, nodo):
        return "float" if "." in str(valor_token(nodo.valor)) else "int"

    def visitar_NodoIdentificador(self, nodo):
        return self.tabla_simbolos.obtener_tipo_variable(valor_token(nodo.nombre))

    def visitar_NodoRetorno(self, nodo):
        tipo_retorno = self.analizar(nodo.expresion)
        if self.tipo_retorno_actual == "void":
            raise Exception("Error semantico: una funcion void no puede retornar un valor.")
        if not self.puede_convertirse(tipo_retorno, self.tipo_retorno_actual):
            raise Exception(
                f"Error semantico: la funcion debe retornar {self.tipo_retorno_actual} "
                f"pero retorna {tipo_retorno}."
            )
        return tipo_retorno

    def visitar_NodoLlamadaFuncion(self, nodo):
        info_funcion = self.tabla_simbolos.obtener_info_funcion(nodo.nombre_funcion)
        tipos_parametros = info_funcion["parametros"]

        if len(nodo.argumentos) != len(tipos_parametros):
            raise Exception(
                f"Error semantico: la funcion {nodo.nombre_funcion} esperaba "
                f"{len(tipos_parametros)} argumentos pero recibio {len(nodo.argumentos)}."
            )

        for indice, (argumento, tipo_esperado) in enumerate(zip(nodo.argumentos, tipos_parametros), start=1):
            tipo_argumento = self.analizar(argumento)
            if not self.puede_convertirse(tipo_argumento, tipo_esperado):
                raise Exception(
                    f"Error semantico: el argumento {indice} de {nodo.nombre_funcion} "
                    f"debe ser {tipo_esperado} pero es {tipo_argumento}."
                )

        return info_funcion["tipo_retorno"]

    def visitar_NodoLlamadaInstruccion(self, nodo):
        return self.analizar(nodo.llamada)

    def visitar_NodoPrint(self, nodo):
        if nodo.expresion is None:
            return "void"

        tipo_expresion = self.analizar(nodo.expresion)
        if tipo_expresion != "int":
            raise Exception("Error semantico: print y println solo soportan expresiones enteras.")
        return "void"

    def visitar_NodoIf(self, nodo):
        tipo_condicion = self.analizar(nodo.condicion)
        if not self.es_tipo_numerico(tipo_condicion):
            raise Exception("Error semantico: la condicion de if debe ser numerica.")

        self.tabla_simbolos.entrar_ambito(self.tabla_simbolos.crear_nombre_ambito("if"))
        for instruccion in nodo.cuerpo_then:
            self.analizar(instruccion)
        self.tabla_simbolos.salir_ambito()

        self.tabla_simbolos.entrar_ambito(self.tabla_simbolos.crear_nombre_ambito("else"))
        for instruccion in nodo.cuerpo_else:
            self.analizar(instruccion)
        self.tabla_simbolos.salir_ambito()

    def visitar_NodoWhile(self, nodo):
        tipo_condicion = self.analizar(nodo.condicion)
        if not self.es_tipo_numerico(tipo_condicion):
            raise Exception("Error semantico: la condicion de while debe ser numerica.")

        self.tabla_simbolos.entrar_ambito(self.tabla_simbolos.crear_nombre_ambito("while"))
        for instruccion in nodo.cuerpo:
            self.analizar(instruccion)
        self.tabla_simbolos.salir_ambito()

    def visitar_NodoFor(self, nodo):
        self.tabla_simbolos.entrar_ambito(self.tabla_simbolos.crear_nombre_ambito("for"))

        if nodo.inicializacion is not None:
            self.analizar(nodo.inicializacion)

        if nodo.condicion is not None:
            tipo_condicion = self.analizar(nodo.condicion)
            if not self.es_tipo_numerico(tipo_condicion):
                raise Exception("Error semantico: la condicion de for debe ser numerica.")

        for instruccion in nodo.cuerpo:
            self.analizar(instruccion)

        if nodo.actualizacion is not None:
            self.analizar(nodo.actualizacion)

        self.tabla_simbolos.salir_ambito()
