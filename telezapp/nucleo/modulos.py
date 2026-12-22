# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Fábio Scheffer Moraes
"""Os modulos do TeleZapp: o que a pessoa pode escolher instalar.

O nucleo (janela, banco, configuracoes, som e fala) sempre vai. Cada modulo
junta o que um servico ou um recurso pesado precisa. Esta lista e a fonte
unica: o instalador monta as caixas de escolha a partir dela e o programa
pergunta `instalado("whatsapp")` antes de mostrar um menu ou ligar um
servico. So o projeto define modulos; nao ha modulo de terceiros.

Um modulo conta como instalado quando TODAS as suas pecas (`pecas`, nomes
de pacotes ou de modulos Python) podem ser encontradas, e quando os modulos
de que ele depende tambem estao instalados. A busca nao importa nada, entao
e rapida e nao carrega as bibliotecas pesadas.

Sem wx nem rede.
"""
import importlib.util
import logging
from collections import namedtuple
from telezapp.nucleo.traducao import n_, tr

log = logging.getLogger("telezapp.modulos")

Modulo = namedtuple("Modulo", "codigo nome descricao depende pecas aviso",
                    defaults=("",))

# A ordem e a das caixas do instalador. As chamadas ficam em modulos a parte
# porque ha quem nao as use. O motor das chamadas do WhatsApp vem dentro da
# DLL do neonize e nao sai dela; o que sai e o codigo Python e o livekit.
MODULOS = (
    Modulo("whatsapp", "WhatsApp",
           n_("Conversar pelo WhatsApp: mensagens, grupos, canais e status."),
           (), ("neonize", "telezapp.provedores.whatsapp")),
    Modulo("chamadas_whatsapp", n_("Chamadas do WhatsApp"),
           n_("Ligar e atender chamadas de voz e vídeo do WhatsApp, em grupo e "
           "por link, com cancelamento de eco."),
           ("whatsapp",),
           ("telezapp.provedores.chamadas_whatsapp", "livekit")),
    Modulo("telegram", "Telegram",
           n_("Conversar pelo Telegram: mensagens, grupos, canais e robôs."),
           (), ("telethon", "telezapp.provedores.telegram")),
    Modulo("chamadas_telegram", n_("Chamadas e chat de voz do Telegram"),
           n_("Ligar e atender chamadas do Telegram e entrar nos chats de voz."),
           ("telegram",),
           ("telezapp.provedores.chamadas_telegram",
            "telezapp.provedores.chat_de_voz_telegram", "pytgcalls")),
    Modulo("imagem_video", n_("Imagem e vídeo (OpenCV)"),
           n_("Ler código QR (arquivo e câmera), preparar fotos de perfil e de "
           "grupo, mostrar o vídeo das chamadas e descrever vídeos com IA."),
           (), ("cv2",),
           n_("Este módulo é compartilhado entre o WhatsApp e o Telegram: sem "
           "ele, os dois perdem a leitura de QR, a troca de foto de perfil e "
           "de grupo, o vídeo das chamadas e a descrição de vídeo por IA.")),
)

_POR_CODIGO = {m.codigo: m for m in MODULOS}

# Substitui a busca real (testes e simulacao de pacotes menores). None = busca.
_forcados = None


def codigos():
    return [m.codigo for m in MODULOS]


def modulo(codigo):
    return _POR_CODIGO[codigo]


def definir_instalados(codigos_instalados):
    """Testes e simulacao: so estes modulos contam como instalados. None
    volta a busca de verdade. As dependencias continuam valendo."""
    global _forcados
    if codigos_instalados is None:
        _forcados = None
        return
    desconhecidos = set(codigos_instalados) - set(_POR_CODIGO)
    if desconhecidos:
        raise KeyError(sorted(desconhecidos))
    _forcados = set(codigos_instalados)


def _peca_existe(nome):
    try:
        return importlib.util.find_spec(nome) is not None
    except (ImportError, ValueError, AttributeError):
        return False


def _proprio_presente(m):
    if _forcados is not None:
        return m.codigo in _forcados
    return all(_peca_existe(p) for p in m.pecas)


def instalado(codigo):
    """True se o modulo e os de que ele depende estao instalados."""
    m = _POR_CODIGO.get(codigo)
    if m is None:
        return False
    return _proprio_presente(m) and all(instalado(d) for d in m.depende)


def instalados():
    return [m.codigo for m in MODULOS if instalado(m.codigo)]


def faltando(codigo):
    """Os modulos que faltam para `codigo` funcionar (ele mesmo, se for o
    caso, e os de que depende), na ordem das caixas. Vazio se esta tudo."""
    m = _POR_CODIGO[codigo]
    falta = []
    for d in m.depende:
        for c in faltando(d):
            if c not in falta:
                falta.append(c)
    if not _proprio_presente(m) and codigo not in falta:
        falta.append(codigo)
    return falta


def aviso_de_remocao(codigo):
    """O que a pessoa precisa saber antes de remover o modulo ("" se nada)."""
    return _POR_CODIGO[codigo].aviso


def aviso_de_ausente(codigo):
    """A frase para quem tenta usar algo de um modulo que nao instalou."""
    nomes = [tr(_POR_CODIGO[c].nome) for c in faltando(codigo)]
    if not nomes:
        return ""
    if len(nomes) == 1:
        return tr("Isto precisa do módulo %s, que não está instalado. Para "
                  "instalar, execute o instalador do TeleZapp de novo e marque "
                  "o módulo.") % nomes[0]
    return tr("Isto precisa dos módulos %s, que não estão instalados. Para "
              "instalar, execute o instalador do TeleZapp de novo e marque os "
              "módulos.") % (", ".join(nomes[:-1]) + tr(" e ") + nomes[-1])
