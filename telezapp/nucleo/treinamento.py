# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Fábio Scheffer Moraes
"""Modo de treinamento do teclado: o que cada combinacao de teclas faz no
TeleZapp, dito em palavras. Sem wx, para testar em qualquer sistema.

`descricao` devolve (texto, chave): o texto a falar e, se a combinacao e
atalho de uma funcao de menu, a chave dela (a janela diz se esta disponivel).
"""
from telezapp.nucleo import atalhos as at
from telezapp.nucleo.traducao import n_, tr

CONVERSAS, MENSAGENS, CAIXA, OUTRO = "conversas", "mensagens", "caixa", "outro"

# vale em qualquer controle
_GERAIS = {
    "Tab": n_("Vai para o próximo controle da janela"),
    "Shift+Tab": n_("Volta ao controle anterior da janela"),
    "Shift+F10": n_("Abre o menu de contexto do item em foco"),
    "F10": n_("Abre o menu da janela"),
    "Alt+F4": n_("Fecha a janela do Windows; no treinamento nada é fechado"),
    "Alt+Tab": n_("Troca de programa no Windows"),
}

_LISTAS = {
    "Up": n_("Vai para o item anterior da lista"),
    "Down": n_("Vai para o próximo item da lista"),
    "Home": n_("Vai para o primeiro item da lista"),
    "End": n_("Vai para o último item da lista"),
    "PgUp": n_("Sobe uma página na lista"),
    "PgDn": n_("Desce uma página na lista"),
}

_POR_CONTEXTO = {
    CONVERSAS: {
        "Enter": n_("Abre a conversa selecionada"),
        "Delete": n_("Apaga a conversa selecionada, depois de perguntar"),
        "Ctrl+Space": n_("Liga o modo de seleção e marca a conversa em foco; "
                      "com o modo ligado, Espaço marca ou desmarca"),
        "Ctrl+A": n_("Com o modo de seleção ligado, marca todas as conversas"),
    },
    MENSAGENS: {
        "Enter": n_("Mostra os detalhes da mensagem ou, no marcador de "
                 "mensagens novas, vai para elas"),
        "Delete": n_("Apaga a mensagem selecionada, depois de perguntar"),
        "Ctrl+Space": n_("Liga o modo de seleção e marca a mensagem em foco; "
                      "com o modo ligado, Espaço marca ou desmarca"),
        "Ctrl+A": n_("Com o modo de seleção ligado, marca todas as mensagens"),
    },
}

_EDICAO = (n_("Tecla de edição de texto: move o cursor, seleciona, apaga, "
           "copia, cola ou desfaz, como em qualquer campo do Windows"))


def _nome_do_caractere(canon):
    """A letra, o numero ou o simbolo de uma tecla sem modificador."""
    tecla = at.partes(canon)[3]
    return tr(at.NOMES_DAS_TECLAS.get(tecla, tecla))


def descricao(canon, registro, foco=OUTRO, enter_envia=True, editavel=False):
    """(texto, chave) do que a combinacao `canon` faz com o foco em `foco`
    (CONVERSAS, MENSAGENS, CAIXA ou OUTRO). `editavel`: o foco e um campo de
    texto em que se pode escrever."""
    if not canon:
        return tr("Esta tecla não faz nada no TeleZapp."), None
    ctrl, alt, shift, tecla = at.partes(canon)
    texto, chave = None, None
    dono = registro.dono(canon) if registro is not None else None
    if editavel and at.e_de_edicao(canon):
        texto = _EDICAO
    elif canon == "Enter" and foco == CAIXA:
        texto = (tr("Envia a mensagem") if enter_envia
                 else tr("Quebra a linha; só Control Enter envia"))
    elif canon == "Enter" and foco in _POR_CONTEXTO:
        texto = _POR_CONTEXTO[foco]["Enter"]
    elif dono is not None:
        texto = "%s: %s" % (tr(dono.categoria), tr(dono.rotulo))
        chave = dono.chave
    elif canon in _POR_CONTEXTO.get(foco, {}):
        texto = _POR_CONTEXTO[foco][canon]
    elif canon in _GERAIS:
        texto = _GERAIS[canon]
    elif foco in (CONVERSAS, MENSAGENS) and canon in _LISTAS:
        texto = _LISTAS[canon]
    elif foco in (CONVERSAS, MENSAGENS) and not (ctrl or alt) and \
            len(tecla) == 1 and tecla.isalnum():
        texto = tr("Pula para o próximo item que começa com %s") % tecla
    elif foco == CAIXA and not (ctrl or alt) and len(tecla) == 1:
        texto = tr("Escreve %s na caixa de mensagem") % _nome_do_caractere(canon)
    elif canon in at._RESERVADAS:
        texto = at._RESERVADAS[canon]
    else:
        texto = tr("Esta combinação não faz nada no TeleZapp")
    return tr(texto), chave
