# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Fábio Scheffer Moraes
"""Pular entre as mensagens de um tipo na conversa (Alt F5 a Alt F9)."""
from telezapp.nucleo import modelos as m
from telezapp.nucleo.traducao import n_

# chave: (nome falado, nao ha depois, nao ha antes)
TIPOS = {
    "voz": (n_("Voz não ouvida"),
            n_("Nenhuma voz não ouvida depois desta mensagem."),
            n_("Nenhuma voz não ouvida antes desta mensagem.")),
    "midia": (n_("Foto, vídeo ou figurinha"),
              n_("Nenhuma foto, vídeo ou figurinha depois desta mensagem."),
              n_("Nenhuma foto, vídeo ou figurinha antes desta mensagem.")),
    "documento": (n_("Documento"),
                  n_("Nenhum documento depois desta mensagem."),
                  n_("Nenhum documento antes desta mensagem.")),
    "enquete": (n_("Enquete"),
                n_("Nenhuma enquete depois desta mensagem."),
                n_("Nenhuma enquete antes desta mensagem.")),
    "link": (n_("Link"),
             n_("Nenhum link depois desta mensagem."),
             n_("Nenhum link antes desta mensagem.")),
}


def confere(tipo, x):
    """A mensagem `x` e do tipo de salto `tipo`?"""
    if tipo == "voz":
        return (x.tipo in (m.VOZ, m.AUDIO) and not x.minha
                and not m.extras_de(x)["ouvida"])
    if tipo == "midia":
        return x.tipo in (m.FOTO, m.VIDEO, m.FIGURINHA)
    if tipo == "documento":
        return x.tipo == m.DOCUMENTO
    if tipo == "enquete":
        return bool(m.extras_de(x)["enquete"])
    if tipo == "link":
        extras = m.extras_de(x)
        return bool(extras["links"]
                    or any(len(b) > 1 and b[1] for b in extras["botoes"])
                    or m.extrair_links(x.texto))
    return False
