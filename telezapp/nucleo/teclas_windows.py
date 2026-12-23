# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Fábio Scheffer Moraes
"""As combinacoes com a tecla Windows que o proprio Windows usa, e para que.

Fonte: "Atalhos de teclado no Windows" (suporte da Microsoft, consultado em
22/12/2026), mais os da Barra de Jogos, da Lupa e do Narrador. A lista muda
com o Windows: o que ficar de fora e pego pelo teste de registro na hora de
escolher o atalho."""
from telezapp.nucleo.traducao import n_

_SETAS = ("Up", "Down", "Left", "Right")
_DIGITOS = "0123456789"


def _grupo(mods, teclas, uso):
    return [(mods + "+" + t, uso) for t in teclas]


# (combinacao canonica, o que o Windows faz). Alt+Windows primeiro: e onde ha
# menos teclas ocupadas.
_LISTA = (
    _grupo("Alt+Windows", ["B"], n_("liga ou desliga o HDR"))
    + _grupo("Alt+Windows", ["D"], n_("mostra a data e a hora"))
    + _grupo("Alt+Windows", ["G", "R"], n_("grava a tela (Barra de Jogos)"))
    + _grupo("Alt+Windows", ["H"], n_("digitação por voz"))
    + _grupo("Alt+Windows", ["K"], n_("silencia o microfone"))
    + _grupo("Alt+Windows", ["Up", "Down"], n_("ajusta a janela na tela"))
    + _grupo("Alt+Windows", ["Enter"], n_("configurações da barra de tarefas"))
    + _grupo("Alt+Windows", _DIGITOS, n_("programas da barra de tarefas"))

    + _grupo("Ctrl+Windows", ["C"], n_("filtros de cor"))
    + _grupo("Ctrl+Windows", ["D", "F4", "Left", "Right"],
             n_("áreas de trabalho virtuais"))
    + _grupo("Ctrl+Windows", ["F"], n_("procura computadores na rede"))
    + _grupo("Ctrl+Windows", ["M"], n_("configurações da Lupa"))
    + _grupo("Ctrl+Windows", ["N", "Enter"], n_("Narrador"))
    + _grupo("Ctrl+Windows", ["O"], n_("teclado virtual"))
    + _grupo("Ctrl+Windows", ["Q"], n_("Assistência Rápida"))
    + _grupo("Ctrl+Windows", ["V"], n_("saída de som"))
    + _grupo("Ctrl+Windows", ["Space"], n_("troca o idioma do teclado"))
    + _grupo("Ctrl+Windows", _DIGITOS, n_("programas da barra de tarefas"))
    + _grupo("Ctrl+Shift+Windows", ["B"], n_("reinicia o vídeo"))
    + _grupo("Ctrl+Shift+Windows", _DIGITOS,
             n_("programas da barra de tarefas"))

    + _grupo("Shift+Windows", ["A"], n_("dicas do Windows"))
    + _grupo("Shift+Windows", ["M"], n_("restaura as janelas"))
    + _grupo("Shift+Windows", ["R", "S", "T"], n_("captura a tela"))
    + _grupo("Shift+Windows", ["V"], n_("notificações"))
    + _grupo("Shift+Windows", ["Space"], n_("troca o idioma do teclado"))
    + _grupo("Shift+Windows", _SETAS + ("Enter",), n_("move a janela"))
    + _grupo("Shift+Windows", _DIGITOS, n_("programas da barra de tarefas"))

    + _grupo("Windows", ["A"], n_("configurações rápidas"))
    + _grupo("Windows", ["B", "T"], n_("barra de tarefas"))
    + _grupo("Windows", ["C"], "Copilot")
    + _grupo("Windows", ["D", "M", ",", "Home"], n_("mostra a área de trabalho"))
    + _grupo("Windows", ["E"], n_("Explorador de Arquivos"))
    + _grupo("Windows", ["F"], n_("Hub de Comentários"))
    + _grupo("Windows", ["G"], n_("Barra de Jogos"))
    + _grupo("Windows", ["H"], n_("digitação por voz"))
    + _grupo("Windows", ["I"], n_("Configurações do Windows"))
    + _grupo("Windows", ["J"], "Recall")
    + _grupo("Windows", ["K", "P"], n_("telas sem fio e projeção"))
    + _grupo("Windows", ["L"], n_("bloqueia o computador"))
    + _grupo("Windows", ["N"], n_("notificações"))
    + _grupo("Windows", ["O"], n_("trava a orientação da tela"))
    + _grupo("Windows", ["Q", "S"], n_("pesquisa"))
    + _grupo("Windows", ["R"], n_("janela Executar"))
    + _grupo("Windows", ["U"], n_("acessibilidade"))
    + _grupo("Windows", ["V"], n_("histórico da área de transferência"))
    + _grupo("Windows", ["W"], "Widgets")
    + _grupo("Windows", ["X"], n_("menu do botão Iniciar"))
    + _grupo("Windows", ["Y"], n_("realidade mista"))
    + _grupo("Windows", ["Z"], n_("leiautes de janela"))
    + _grupo("Windows", [".", ";"], n_("painel de emojis"))
    + _grupo("Windows", ["/"], n_("reconversão de texto"))
    + _grupo("Windows", ["-", "=", "Esc"], n_("Lupa"))
    + _grupo("Windows", ["Tab"], n_("visão de tarefas"))
    + _grupo("Windows", ["Space"], n_("troca o idioma do teclado"))
    + _grupo("Windows", _SETAS, n_("ajusta a janela na tela"))
    + _grupo("Windows", _DIGITOS, n_("programas da barra de tarefas"))
)

DO_WINDOWS = dict(_LISTA)
