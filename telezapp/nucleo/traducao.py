# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Fábio Scheffer Moraes
"""Tradução dos textos do programa.

O texto em português do Brasil, escrito no código, é a chave. Cada outro
idioma é um arquivo .po em telezapp/idiomas; o que não estiver nele aparece
em português do Brasil. O .po é lido direto, sem passo de compilação.

A função se chama tr (e não _) porque o código usa _ para descartar valores.
Textos definidos no nível do módulo (config.OPCOES, por exemplo) são
traduzidos na hora de mostrar, não na hora de definir: o idioma só é
escolhido depois que as configurações são lidas.
"""
import ast
import logging
import os

log = logging.getLogger("telezapp")

PADRAO = "pt-BR"
AUTOMATICO = "automatico"
# O nome de cada idioma nele mesmo: é o que a primeira tela do instalador
# mostra, para quem ainda não lê o idioma da tela se achar.
IDIOMAS = (("pt-BR", "Português (Brasil)"),
           ("pt-PT", "Português (Portugal)"),
           ("es", "Español"),
           ("en-US", "English (United States)"))
PASTA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(
    __file__))), "idiomas")

_catalogo = {}
_idioma = PADRAO


def ler_po(caminho):
    """{msgid: msgstr} de um .po (sem msgctxt). Nos textos com plural, a
    chave é (singular, plural) e o valor, a lista de formas. Entradas sem
    tradução ficam de fora."""
    catalogo = {}
    partes = {}
    atual = None

    def guardar():
        texto = {nome: "".join(p) for nome, p in partes.items()}
        chave = texto.get("msgid")
        if chave and "msgid_plural" in texto:
            formas = [texto.get("msgstr[0]"), texto.get("msgstr[1]")]
            if all(formas):
                catalogo[(chave, texto["msgid_plural"])] = formas
        elif chave and texto.get("msgstr"):
            catalogo[chave] = texto["msgstr"]
        partes.clear()

    with open(caminho, encoding="utf-8-sig") as f:
        for linha in f:
            linha = linha.strip()
            if not linha or linha.startswith("#"):
                continue
            if not linha.startswith('"'):
                nome, _, linha = linha.partition(" ")
                if nome == "msgid":
                    guardar()
                atual = nome
            if atual is None or not linha.startswith('"'):
                raise ValueError("linha inválida no .po: %r" % linha)
            partes.setdefault(atual, []).append(ast.literal_eval(linha))
    guardar()
    return catalogo


def idioma_do_windows():
    """O idioma do programa conforme o do Windows: português de Portugal,
    espanhol (qualquer variante) ou inglês (qualquer variante, na tradução
    dos Estados Unidos); nos demais, o padrão."""
    try:
        import ctypes
        codigo = ctypes.windll.kernel32.GetUserDefaultUILanguage()
    except Exception:
        return PADRAO
    return _do_codigo_do_windows(codigo)


def _do_codigo_do_windows(codigo):
    """O idioma do programa para um código de idioma do Windows
    (GetUserDefaultUILanguage)."""
    if codigo == 0x0816:            # português de Portugal
        return "pt-PT"
    primario = codigo & 0x3FF       # a língua, sem a variante do país
    if primario == 0x0A:            # espanhol
        return "es"
    if primario == 0x09:            # inglês
        return "en-US"
    return PADRAO


def definir(escolha):
    """Carrega o idioma escolhido nas configurações e devolve o que passou a
    valer. Um arquivo com defeito não impede o programa de abrir."""
    global _catalogo, _idioma
    idioma = idioma_do_windows() if escolha == AUTOMATICO else escolha
    _catalogo, _idioma = {}, PADRAO
    if idioma == PADRAO or idioma not in dict(IDIOMAS):
        return _idioma
    try:
        _catalogo = ler_po(os.path.join(PASTA, idioma.replace("-", "_")
                                        + ".po"))
        _idioma = idioma
    except (OSError, ValueError, SyntaxError):
        log.exception("não consegui ler o idioma %s", idioma)
    return _idioma


def atual():
    return _idioma


def do_programa(escolha):
    """O código de uma opção de idioma que pode valer "programa": o idioma
    em que o programa está; qualquer outra escolha vale ela mesma."""
    return _idioma if escolha in (None, "", "programa") else escolha


def tr(texto):
    montar = getattr(texto, "traduzir", None)
    if montar is not None:
        return montar()
    return _catalogo.get(texto, texto)


class composto(str):
    """Texto de constante montado em pedaços (modelo %% valores, ou soma):
    vale como o texto em pt-BR, e tr() o traduz pedaço a pedaço."""

    def __new__(cls, modelo, *valores, fim=()):
        def montar(traduzir):
            texto = traduzir(modelo)
            if valores:
                texto %= tuple(traduzir(v) for v in valores)
            return texto + "".join(traduzir(p) for p in fim)

        eu = super().__new__(cls, montar(lambda t: t))
        eu.traduzir = lambda: montar(tr)
        return eu


def n_(texto):
    """Só marca um texto de constante para tradução; quem mostra
    chama tr() na hora."""
    return texto


def ntr(singular, plural, n):
    """O texto certo para a quantidade n, já traduzido (ainda sem o número).
    Os quatro idiomas previstos usam o singular só para 1."""
    formas = _catalogo.get((singular, plural), (singular, plural))
    return formas[0] if n == 1 else formas[1]
