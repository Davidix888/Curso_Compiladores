import json
import shutil
import subprocess
from pathlib import Path

import lexico
import semantico
import sintactico_ast


codigo_fuente = """
int suma(int a, int b) {
    int c = a + b;
    println(c);
    return c;
};

int main() {
    int resultado = suma(1, 2);

    if (resultado > 2) {
        print(resultado);
    } else {
        println(0);
    };

    while (resultado < 5) {
        resultado = resultado + 1;
    };

    for (int i = 0; i < 3; i = i + 1) {
        println(i);
    };

    return 0;
};
"""


def imprimir_ast(nodo):
    if isinstance(nodo, lexico.NodoPrograma):
        return {
            "programa": "Noname",
            "funciones": [imprimir_ast(funcion) for funcion in nodo.funciones],
            "main": imprimir_ast(nodo.main),
        }
    if isinstance(nodo, lexico.NodoFuncion):
        return {
            "nombre": lexico.valor_token(nodo.nombre),
            "tipo": lexico.valor_token(nodo.tipo),
            "parametros": [imprimir_ast(parametro) for parametro in nodo.parametros],
            "cuerpo": [imprimir_ast(instruccion) for instruccion in nodo.cuerpo],
        }
    if isinstance(nodo, lexico.NodoParametro):
        return {
            "nombre": lexico.valor_token(nodo.nombre),
            "tipo": lexico.valor_token(nodo.tipo),
        }
    if isinstance(nodo, lexico.NodoAsignacion):
        return {
            "tipo": "declaracion" if nodo.tipo is not None else "asignacion",
            "variable": lexico.valor_token(nodo.nombre),
            "dato": nodo.tipo,
            "expresion": imprimir_ast(nodo.expresion) if nodo.expresion is not None else None,
        }
    if isinstance(nodo, lexico.NodoOperacion):
        return {
            "tipo": "operacion",
            "operador": lexico.valor_token(nodo.operador),
            "izquierda": imprimir_ast(nodo.izquierda),
            "derecha": imprimir_ast(nodo.derecha),
        }
    if isinstance(nodo, lexico.NodoRetorno):
        return {
            "tipo": "return",
            "valor": imprimir_ast(nodo.expresion),
        }
    if isinstance(nodo, lexico.NodoIdentificador):
        return lexico.valor_token(nodo.nombre)
    if isinstance(nodo, lexico.NodoNumero):
        return {
            "numero": lexico.valor_token(nodo.valor),
        }
    if isinstance(nodo, lexico.NodoLlamadaFuncion):
        return {
            "tipo": "llamada_funcion",
            "nombre": nodo.nombre_funcion,
            "argumentos": [imprimir_ast(argumento) for argumento in nodo.argumentos],
        }
    if isinstance(nodo, lexico.NodoLlamadaInstruccion):
        return {
            "tipo": "llamada_instruccion",
            "llamada": imprimir_ast(nodo.llamada),
        }
    if isinstance(nodo, lexico.NodoPrint):
        return {
            "tipo": "println" if nodo.salto_linea else "print",
            "valor": imprimir_ast(nodo.expresion) if nodo.expresion is not None else None,
        }
    if isinstance(nodo, lexico.NodoIf):
        return {
            "tipo": "if",
            "condicion": imprimir_ast(nodo.condicion),
            "then": [imprimir_ast(instruccion) for instruccion in nodo.cuerpo_then],
            "else": [imprimir_ast(instruccion) for instruccion in nodo.cuerpo_else],
        }
    if isinstance(nodo, lexico.NodoWhile):
        return {
            "tipo": "while",
            "condicion": imprimir_ast(nodo.condicion),
            "cuerpo": [imprimir_ast(instruccion) for instruccion in nodo.cuerpo],
        }
    if isinstance(nodo, lexico.NodoFor):
        return {
            "tipo": "for",
            "inicializacion": imprimir_ast(nodo.inicializacion) if nodo.inicializacion is not None else None,
            "condicion": imprimir_ast(nodo.condicion) if nodo.condicion is not None else None,
            "actualizacion": imprimir_ast(nodo.actualizacion) if nodo.actualizacion is not None else None,
            "cuerpo": [imprimir_ast(instruccion) for instruccion in nodo.cuerpo],
        }
    return {}


def imprimir_tabla_simbolos(reporte):
    return {
        "tabla_simbolos": reporte,
    }


def compilar(programa, nombre_salida="ejasmcompiladores"):
    if usa_coma_flotante(programa):
        raise NotImplementedError(
            "La compilacion a ensamblador aun no soporta operaciones aritmeticas con coma flotante."
        )

    nasm = shutil.which("nasm")
    gcc = shutil.which("gcc")
    if nasm is None or gcc is None:
        raise FileNotFoundError("No se encontraron 'nasm' y/o 'gcc' en el PATH del sistema.")

    codigo_asm = programa.generarCodigo()
    archivo_asm = Path(f"{nombre_salida}.asm")
    archivo_obj = Path(f"{nombre_salida}.o")
    archivo_binario = Path(nombre_salida)

    archivo_asm.write_text(codigo_asm, encoding="utf-8")

    subprocess.run([nasm, "-f", "elf32", str(archivo_asm), "-o", str(archivo_obj)], check=True)
    subprocess.run([gcc, "-m32", str(archivo_obj), "-o", str(archivo_binario)], check=True)
    return archivo_binario


def usa_coma_flotante(nodo):
    if isinstance(nodo, lexico.NodoNumero):
        return "." in str(lexico.valor_token(nodo.valor))
    if isinstance(nodo, lexico.NodoAsignacion):
        return nodo.tipo == "float" or (nodo.expresion is not None and usa_coma_flotante(nodo.expresion))
    if isinstance(nodo, lexico.NodoOperacion):
        return usa_coma_flotante(nodo.izquierda) or usa_coma_flotante(nodo.derecha)
    if isinstance(nodo, lexico.NodoRetorno):
        return usa_coma_flotante(nodo.expresion)
    if isinstance(nodo, lexico.NodoPrint):
        return nodo.expresion is not None and usa_coma_flotante(nodo.expresion)
    if isinstance(nodo, lexico.NodoLlamadaFuncion):
        return any(usa_coma_flotante(argumento) for argumento in nodo.argumentos)
    if isinstance(nodo, lexico.NodoLlamadaInstruccion):
        return usa_coma_flotante(nodo.llamada)
    if isinstance(nodo, lexico.NodoIf):
        return (
            usa_coma_flotante(nodo.condicion)
            or any(usa_coma_flotante(instruccion) for instruccion in nodo.cuerpo_then)
            or any(usa_coma_flotante(instruccion) for instruccion in nodo.cuerpo_else)
        )
    if isinstance(nodo, lexico.NodoWhile):
        return usa_coma_flotante(nodo.condicion) or any(usa_coma_flotante(instruccion) for instruccion in nodo.cuerpo)
    if isinstance(nodo, lexico.NodoFor):
        return any(
            parte is not None and usa_coma_flotante(parte)
            for parte in (nodo.inicializacion, nodo.condicion, nodo.actualizacion)
        ) or any(usa_coma_flotante(instruccion) for instruccion in nodo.cuerpo)
    if isinstance(nodo, lexico.NodoFuncion):
        return (
            lexico.valor_token(nodo.tipo) == "float"
            or any(lexico.valor_token(parametro.tipo) == "float" for parametro in nodo.parametros)
            or any(usa_coma_flotante(instruccion) for instruccion in nodo.cuerpo)
        )
    if isinstance(nodo, lexico.NodoPrograma):
        return any(usa_coma_flotante(funcion) for funcion in nodo.funciones + [nodo.main])
    return False


def ejecutar_demo():
    arbol_ast = None

    try:
        tokens = lexico.identificar_tokens(codigo_fuente)
        print("Tokens encontrados:")
        for tipo, valor in tokens:
            print(f"{tipo}: {valor}")

        print("\nIniciando analisis sintactico...")
        parser = sintactico_ast.Parser(tokens)
        arbol_ast = parser.parsear()
        print("Analisis sintactico completo sin errores.")

        analizador_semantico = semantico.AnalizadorSemantico()
        analizador_semantico.analizar(arbol_ast)
        print("Analisis semantico completo sin errores.")
    except Exception as error:
        print(error)
        return None

    print("\nAST generado:")
    print(json.dumps(imprimir_ast(arbol_ast), indent=4))

    print("\nTabla de simbolos:")
    print(json.dumps(imprimir_tabla_simbolos(analizador_semantico.reporte_tabla_simbolos()), indent=4))

    print("\nTraduccion a Python:")
    print(arbol_ast.traducirPy())

    print("\nTraduccion a Pascal:")
    print(arbol_ast.traducirPascal())

    print("\nFragmento de ensamblador:")
    codigo_asm = arbol_ast.generarCodigo()
    print("\n".join(codigo_asm.splitlines()[:60]))

    return arbol_ast


if __name__ == "__main__":
    ejecutar_demo()
