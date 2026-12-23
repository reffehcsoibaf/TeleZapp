# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Fábio Scheffer Moraes
"""Aparencia da janela: o modo de exibicao, o tema e o tamanho da letra.

O modo "para leitor de tela" e a janela de sempre, feita para ser ouvida. O
modo "visual" e para quem le na tela. No automatico, vale o que o Windows
diz ao abrir: com um leitor de tela ligado, o modo para leitor de tela.
"""
import ctypes
import logging
from telezapp.nucleo.traducao import tr

log = logging.getLogger("telezapp.aparencia")

AUTOMATICO = "automatico"
LEITOR = "leitor"
VISUAL = "visual"

# opcao "tema" -> aparencia do wx. O claro nao entra: nada a pedir
TEMAS = {"escuro": "Dark", "windows": "System"}

LETRA_NORMAL = 100
SPI_GETSCREENREADER = 0x0046


def leitor_de_tela_ligado():
    """O Windows avisa que ha um leitor de tela em uso? (O NVDA, o JAWS e o
    Narrador ligam esse aviso.) Fora do Windows ou com erro: False."""
    try:
        valor = ctypes.c_int(0)
        if not ctypes.windll.user32.SystemParametersInfoW(
                SPI_GETSCREENREADER, 0, ctypes.byref(valor), 0):
            return False
        return bool(valor.value)
    except Exception:
        return False


MODO_VISUAL_DISPONIVEL = True


def modo(escolha, leitor_ligado=None):
    """O modo que vale: LEITOR ou VISUAL. `escolha` e a opcao guardada; no
    automatico (ou valor desconhecido), conta se ha leitor de tela ligado."""
    if not MODO_VISUAL_DISPONIVEL:
        return LEITOR
    if escolha in (LEITOR, VISUAL):
        return escolha
    if leitor_ligado is None:
        leitor_ligado = leitor_de_tela_ligado()
    return LEITOR if leitor_ligado else VISUAL


def aplicar_tema(app, escolha):
    """Pede ao wx o tema escuro, ou o do Windows. Tem de ser antes de criar
    a primeira janela. No claro nao faz nada. Diz se o wx aceitou."""
    nome = TEMAS.get(escolha)
    if not nome:
        return False
    resposta = app.SetAppearance(getattr(app.Appearance, nome))
    aceito = resposta == app.AppearanceResult.Ok
    log.info("tema %s: %s", escolha, "aplicado" if aceito else
             "o Windows recusou (%s)" % resposta)
    return aceito


def fala_da_selecao(modo_exibicao, texto):
    """O que o TeleZapp fala ao selecionar uma mensagem, ou "" para nao
    falar. So no modo visual: a lista desenhada nao expoe itens ao leitor
    de tela, entao quem fala a mensagem selecionada e o TeleZapp. No modo
    para leitor de tela quem fala e o leitor, lendo o item nativo."""
    if modo_exibicao != VISUAL:
        return ""
    return (texto or "").strip()


def aviso_na_barra(modo_exibicao, texto, aviso=True, agora=None):
    """O texto do aviso para a barra de status, ou "" para nao mostrar.

    So no modo visual: quem le na tela sem leitor de tela nao ouve os
    avisos falados, entao eles aparecem na barra de status da janela
    principal, com a hora. No modo para leitor de tela nada muda na tela.
    `aviso=False` marca fala que nao e aviso (a leitura da mensagem
    selecionada ao navegar): nao vai para a barra, para ela nao virar
    espelho da lista nem apagar avisos importantes. Texto longo e
    cortado: a barra e uma linha so."""
    if modo_exibicao != VISUAL or not aviso:
        return ""
    texto = " ".join((texto or "").split())
    if not texto:
        return ""
    if len(texto) > 200:
        texto = texto[:199].rstrip() + "\u2026"
    import time
    hora = time.strftime("%H:%M", time.localtime(agora))
    return "%s %s" % (hora, texto)


def rotulo_do_dia(ts, agora=None):
    """"Hoje", "Ontem" ou "02/11/2026": o separador de dia da lista visual."""
    import time
    if not ts:
        return ""
    agora = time.time() if agora is None else agora
    try:
        dia = time.localtime(ts)
    except (OSError, OverflowError, ValueError):
        return ""
    hoje = time.localtime(agora)
    ontem = time.localtime(agora - 86400)
    if (dia.tm_year, dia.tm_yday) == (hoje.tm_year, hoje.tm_yday):
        return tr("Hoje")
    if (dia.tm_year, dia.tm_yday) == (ontem.tm_year, ontem.tm_yday):
        return tr("Ontem")
    return time.strftime("%d/%m/%Y", dia)


def quebrar_linhas(texto, largura, medir):
    """Divide o texto em linhas que cabem em `largura`, medida por
    `medir(trecho) -> pixels`. Quebra entre palavras; palavra maior que a
    linha (um link longo) e cortada onde couber. Sempre ao menos uma linha."""
    linhas = []
    for paragrafo in (texto or "").split("\n"):
        atual = ""
        for palavra in paragrafo.split(" "):
            tentativa = palavra if not atual else atual + " " + palavra
            if medir(tentativa) <= largura:
                atual = tentativa
                continue
            if atual:
                linhas.append(atual)
            atual = palavra
            while len(atual) > 1 and medir(atual) > largura:
                corte = len(atual) - 1
                while corte > 1 and medir(atual[:corte]) > largura:
                    corte -= 1
                linhas.append(atual[:corte])
                atual = atual[corte:]
        linhas.append(atual)
    return linhas or [""]


def tamanho_da_letra(base, porcento):
    """Tamanho em pontos da letra para `porcento` do tamanho `base`."""
    try:
        porcento = int(porcento)
    except (TypeError, ValueError):
        porcento = LETRA_NORMAL
    porcento = max(LETRA_NORMAL, min(porcento, 300))
    return round(float(base) * porcento / LETRA_NORMAL, 1)
