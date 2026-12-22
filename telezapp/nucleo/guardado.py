# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Fábio Scheffer Moraes
"""Tradução, na hora de mostrar, das frases que o próprio TeleZapp grava no
banco quando a mensagem chega (chamada, contato, enquete, aviso de entrada ou
saída do grupo). O banco continua em português do Brasil: as mensagens antigas
também mudam, e trocar de idioma não estraga o histórico.

Só vale para os tipos OUTRO e AVISO_MEMBROS, cujo texto é montado por nós, e
só para frases reconhecidas por inteiro (ou pelo começo): o que uma pessoa
escreveu não é alterado. Em pt-BR nada é feito."""
import re

from telezapp.nucleo import traducao
from telezapp.nucleo.traducao import n_, tr

# os mesmos valores de modelos.OUTRO e modelos.AVISO_MEMBROS
TIPOS = ("outro", "aviso_membros")

FRASES_INTEIRAS = frozenset((
    n_("mensagem agendada do WhatsApp: o conteúdo ainda está cifrado e o "
       "TeleZapp não consegue abri-lo. Veja no celular"),
    n_("mensagem que o WhatsApp não entrega aos aparelhos conectados, só ao "
       "celular, como um código de verificação. Veja no celular"),
    n_("Você entrou no grupo."), n_("Você saiu do grupo."),
    n_("Você entrou no grupo por um convite."),
    n_("Você entrou no grupo com o pedido aprovado."),
    n_("contato")))

# avisos de grupo: a frase com os nomes no lugar de %s. As que começam por
# "Você" vêm antes, para não caírem nas genéricas.
AVISOS = (
    n_("Você adicionou %s ao grupo."), n_("Você removeu %s do grupo."),
    n_("%s entrou no grupo."), n_("%s saiu do grupo."),
    n_("%s entrou no grupo por um convite."),
    n_("%s entrou no grupo com o pedido aprovado."),
    n_("%s adicionou %s ao grupo."), n_("%s removeu %s do grupo."))
_AVISOS = [(modelo, re.compile(
    "(.+?)".join(re.escape(p) for p in modelo.split("%s")) + r"\Z"))
    for modelo in AVISOS]

_RESULTADOS = tuple(n_(t) for t in (
    " recebida, tocando", " atendida em outro aparelho, em andamento",
    " atendida, em andamento", " atendida em outro aparelho", " atendida",
    " perdida", " recusada", " encerrada", " não completada",
    " em andamento", " silenciada pelo modo não perturbe",
    " de desconhecido silenciada"))
_CHAMADA = re.compile(
    r"(Chamada agendada de|Chamada de|Conversa de voz)(?: (voz|vídeo))?"
    "(%s)?" % "|".join(map(re.escape, _RESULTADOS)) +
    r"(?:, durou (.+))?\Z")
_TIPOS_DE_CHAMADA = (n_("Chamada de %s"), n_("Chamada agendada de %s"),
                     n_("Conversa de voz"), n_("voz"), n_("vídeo"),
                     n_(", durou %s"))

_COMECOS = (n_("contato: "), n_("enquete: "), n_("Resultado da enquete: "),
            n_("Resultado da quiz: "), n_("convite para o grupo: "),
            n_("tipo do WhatsApp: "))
# o que entra no lugar de um nome nos avisos, quando o nome não veio
_SEM_NOME = (n_("um participante"), n_("Alguém"))
_VARIOS_CONTATOS = re.compile(r"(\d+) contatos(?=:|\Z)")


def _chamada(texto):
    achado = _CHAMADA.match(texto)
    if not achado:
        return None
    base, tipo, resultado, duracao = achado.groups()
    if base == "Conversa de voz":
        if tipo:
            return None
        saida = tr(base)
    elif tipo:
        saida = tr(base + " %s") % tr(tipo)
    else:
        return None
    if resultado:
        saida += tr(resultado)
    if duracao:
        saida += tr(", durou %s") % duracao
    return saida


def traduzir(tipo, texto):
    """O `texto` guardado de uma mensagem do `tipo`, no idioma do programa;
    o que não for reconhecido volta como está."""
    if traducao.atual() == traducao.PADRAO or tipo not in TIPOS or not texto:
        return texto
    if texto in FRASES_INTEIRAS:
        return tr(texto)
    if tipo == "aviso_membros":
        for modelo, forma in _AVISOS:
            achado = forma.match(texto)
            if achado:
                return tr(modelo) % tuple(tr(g) if g in _SEM_NOME else g
                                          for g in achado.groups())
        return texto
    chamada = _chamada(texto)
    if chamada is not None:
        return chamada
    for comeco in _COMECOS:
        if texto.startswith(comeco):
            return tr(comeco) + texto[len(comeco):]
    achado = _VARIOS_CONTATOS.match(texto)
    if achado:
        return tr("%s contatos") % achado.group(1) + texto[achado.end():]
    return texto
