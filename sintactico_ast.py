import lexico


class Parser:
    def __init__(self, tokens):
        self.tokens = tokens
        self.pos = 0

    def obtener_token_actual(self):
        return self.tokens[self.pos] if self.pos < len(self.tokens) else None

    def ver_siguiente(self, desplazamiento=1):
        indice = self.pos + desplazamiento
        return self.tokens[indice] if indice < len(self.tokens) else None

    def coincidir(self, tipo_esperado, valor_esperado=None):
        token_actual = self.obtener_token_actual()
        if (
            token_actual
            and token_actual[0] == tipo_esperado
            and (valor_esperado is None or token_actual[1] == valor_esperado)
        ):
            self.pos += 1
            return token_actual

        esperado = tipo_esperado if valor_esperado is None else f"{tipo_esperado}('{valor_esperado}')"
        raise SyntaxError(f"Error sintactico: Se esperaba {esperado}, pero se encontro: {token_actual}")

    def token_es_tipo(self, token):
        return token and token[0] == "KEYWORD" and token[1] in lexico.TIPOS_VALIDOS

    def consumir_punto_coma_opcional(self):
        if self.obtener_token_actual() and self.obtener_token_actual()[1] == ";":
            self.coincidir("DELIMITER", ";")

    def parsear(self):
        funciones = []
        main = None

        while self.obtener_token_actual():
            funcion = self.funcion()
            if lexico.valor_token(funcion.nombre) == "main":
                if main is not None:
                    raise SyntaxError("Error sintactico: solo puede existir una funcion main.")
                main = funcion
            else:
                funciones.append(funcion)

            self.consumir_punto_coma_opcional()

        if main is None:
            raise SyntaxError("Error sintactico: no se encontro una funcion main.")

        return lexico.NodoPrograma(funciones, main)

    def funcion(self):
        tipo_retorno = self.coincidir("KEYWORD")
        nombre_funcion = self.coincidir("IDENTIFIER")
        self.coincidir("DELIMITER", "(")

        parametros = []
        if self.obtener_token_actual() and self.obtener_token_actual()[1] != ")":
            parametros = self.parametros()

        self.coincidir("DELIMITER", ")")
        cuerpo = self.bloque()
        return lexico.NodoFuncion(tipo_retorno, nombre_funcion, parametros, cuerpo)

    def parametros(self):
        parametros = []

        while True:
            tipo = self.coincidir("KEYWORD")
            if lexico.valor_token(tipo) not in lexico.TIPOS_VALIDOS:
                raise SyntaxError(f"Tipo de parametro no valido: {tipo}")
            nombre = self.coincidir("IDENTIFIER")
            parametros.append(lexico.NodoParametro(tipo, nombre))

            if not self.obtener_token_actual() or self.obtener_token_actual()[1] != ",":
                break
            self.coincidir("DELIMITER", ",")

        return parametros

    def bloque(self):
        self.coincidir("DELIMITER", "{")
        instrucciones = []

        while self.obtener_token_actual() and self.obtener_token_actual()[1] != "}":
            instrucciones.append(self.instruccion())

        self.coincidir("DELIMITER", "}")
        return instrucciones

    def instruccion(self):
        token = self.obtener_token_actual()
        if token is None:
            raise SyntaxError("Error sintactico: fin inesperado de la entrada.")

        if token[0] == "KEYWORD":
            valor = token[1]
            if valor == "return":
                return self.retorno()
            if valor in {"print", "println"}:
                return self.impresion()
            if valor == "if":
                return self.instruccion_if()
            if valor == "while":
                return self.instruccion_while()
            if valor == "for":
                return self.instruccion_for()
            if valor in lexico.TIPOS_VALIDOS:
                return self.asignacion_o_declaracion(con_punto_coma=True)

        if token[0] == "IDENTIFIER":
            return self.instruccion_identificador(con_punto_coma=True)

        raise SyntaxError(f"Instruccion no valida: {token}")

    def retorno(self):
        self.coincidir("KEYWORD", "return")
        expresion = self.expresion()
        self.coincidir("DELIMITER", ";")
        return lexico.NodoRetorno(expresion)

    def impresion(self):
        tipo_impresion = self.coincidir("KEYWORD")
        self.coincidir("DELIMITER", "(")

        expresion = None
        if self.obtener_token_actual() and self.obtener_token_actual()[1] != ")":
            expresion = self.expresion()

        self.coincidir("DELIMITER", ")")
        self.coincidir("DELIMITER", ";")
        return lexico.NodoPrint(expresion, salto_linea=lexico.valor_token(tipo_impresion) == "println")

    def instruccion_if(self):
        self.coincidir("KEYWORD", "if")
        self.coincidir("DELIMITER", "(")
        condicion = self.expresion()
        self.coincidir("DELIMITER", ")")
        cuerpo_then = self.bloque()

        cuerpo_else = []
        if self.obtener_token_actual() and self.obtener_token_actual()[1] == "else":
            self.coincidir("KEYWORD", "else")
            cuerpo_else = self.bloque()

        self.consumir_punto_coma_opcional()
        return lexico.NodoIf(condicion, cuerpo_then, cuerpo_else)

    def instruccion_while(self):
        self.coincidir("KEYWORD", "while")
        self.coincidir("DELIMITER", "(")
        condicion = self.expresion()
        self.coincidir("DELIMITER", ")")
        cuerpo = self.bloque()
        self.consumir_punto_coma_opcional()
        return lexico.NodoWhile(condicion, cuerpo)

    def instruccion_for(self):
        self.coincidir("KEYWORD", "for")
        self.coincidir("DELIMITER", "(")

        inicializacion = None
        if self.obtener_token_actual() and self.obtener_token_actual()[1] != ";":
            if self.token_es_tipo(self.obtener_token_actual()):
                inicializacion = self.asignacion_o_declaracion(con_punto_coma=False)
            elif self.obtener_token_actual()[0] == "IDENTIFIER":
                inicializacion = self.instruccion_identificador(con_punto_coma=False)
            else:
                raise SyntaxError(f"Inicializacion invalida en for: {self.obtener_token_actual()}")

        self.coincidir("DELIMITER", ";")

        condicion = None
        if self.obtener_token_actual() and self.obtener_token_actual()[1] != ";":
            condicion = self.expresion()

        self.coincidir("DELIMITER", ";")

        actualizacion = None
        if self.obtener_token_actual() and self.obtener_token_actual()[1] != ")":
            actualizacion = self.instruccion_identificador(con_punto_coma=False)

        self.coincidir("DELIMITER", ")")
        cuerpo = self.bloque()
        self.consumir_punto_coma_opcional()
        return lexico.NodoFor(inicializacion, condicion, actualizacion, cuerpo)

    def asignacion_o_declaracion(self, con_punto_coma=True):
        tipo = self.coincidir("KEYWORD")
        nombre = self.coincidir("IDENTIFIER")
        expresion = None

        if self.obtener_token_actual() and self.obtener_token_actual()[1] == "=":
            self.coincidir("OPERATOR", "=")
            expresion = self.expresion()

        if con_punto_coma:
            self.coincidir("DELIMITER", ";")

        return lexico.NodoAsignacion(nombre, expresion, tipo=lexico.valor_token(tipo))

    def instruccion_identificador(self, con_punto_coma=True):
        identificador = self.coincidir("IDENTIFIER")
        token_actual = self.obtener_token_actual()

        if token_actual and token_actual[1] == "(":
            llamada = self.llamada_funcion_desde_nombre(identificador)
            if con_punto_coma:
                self.coincidir("DELIMITER", ";")
            return lexico.NodoLlamadaInstruccion(llamada)

        if token_actual and token_actual[1] == "=":
            self.coincidir("OPERATOR", "=")
            expresion = self.expresion()
            if con_punto_coma:
                self.coincidir("DELIMITER", ";")
            return lexico.NodoAsignacion(identificador, expresion, tipo=None)

        raise SyntaxError(f"Instruccion con identificador no valida: {identificador}")

    def llamada_funcion_desde_nombre(self, identificador):
        self.coincidir("DELIMITER", "(")
        argumentos = self.argumentos()
        self.coincidir("DELIMITER", ")")
        return lexico.NodoLlamadaFuncion(lexico.valor_token(identificador), argumentos)

    def argumentos(self):
        argumentos = []
        if self.obtener_token_actual() and self.obtener_token_actual()[1] == ")":
            return argumentos

        while True:
            argumentos.append(self.expresion())
            if not self.obtener_token_actual() or self.obtener_token_actual()[1] != ",":
                break
            self.coincidir("DELIMITER", ",")

        return argumentos

    def expresion(self):
        return self.expresion_igualdad()

    def expresion_igualdad(self):
        izquierda = self.expresion_relacional()
        while self.obtener_token_actual() and self.obtener_token_actual()[1] in {"==", "!="}:
            operador = self.coincidir("OPERATOR")
            derecha = self.expresion_relacional()
            izquierda = lexico.NodoOperacion(izquierda, operador, derecha)
        return izquierda

    def expresion_relacional(self):
        izquierda = self.expresion_aditiva()
        while self.obtener_token_actual() and self.obtener_token_actual()[1] in {"<", ">", "<=", ">="}:
            operador = self.coincidir("OPERATOR")
            derecha = self.expresion_aditiva()
            izquierda = lexico.NodoOperacion(izquierda, operador, derecha)
        return izquierda

    def expresion_aditiva(self):
        izquierda = self.termino()
        while self.obtener_token_actual() and self.obtener_token_actual()[1] in {"+", "-"}:
            operador = self.coincidir("OPERATOR")
            derecha = self.termino()
            izquierda = lexico.NodoOperacion(izquierda, operador, derecha)
        return izquierda

    def termino(self):
        izquierda = self.factor()
        while self.obtener_token_actual() and self.obtener_token_actual()[1] in {"*", "/"}:
            operador = self.coincidir("OPERATOR")
            derecha = self.factor()
            izquierda = lexico.NodoOperacion(izquierda, operador, derecha)
        return izquierda

    def factor(self):
        token = self.obtener_token_actual()
        if token is None:
            raise SyntaxError("Error sintactico: expresion incompleta.")

        if token[0] == "NUMBER":
            return lexico.NodoNumero(self.coincidir("NUMBER"))

        if token[0] == "IDENTIFIER":
            identificador = self.coincidir("IDENTIFIER")
            if self.obtener_token_actual() and self.obtener_token_actual()[1] == "(":
                return self.llamada_funcion_desde_nombre(identificador)
            return lexico.NodoIdentificador(identificador)

        if token[0] == "OPERATOR" and token[1] == "-":
            self.coincidir("OPERATOR", "-")
            return lexico.NodoOperacion(lexico.NodoNumero(("NUMBER", "0")), "-", self.factor())

        if token[0] == "DELIMITER" and token[1] == "(":
            self.coincidir("DELIMITER", "(")
            expresion = self.expresion()
            self.coincidir("DELIMITER", ")")
            return expresion

        raise SyntaxError(f"Expresion no valida: {token}")
