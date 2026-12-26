# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Fábio Scheffer Moraes
"""O que vale para qualquer backup de celular (iPhone em nucleo/iphone, Android
em nucleo/android): enderecos, o anexo de uma mensagem e o que falta no
TeleZapp. Quem grava e nucleo/importar.py.

Um backup aberto oferece `apps`, `usar(app)`, `conversas()`,
`mensagens(resumo, conta_id, conversa_id)`, `anexos(caminhos)` e `fechar()`."""
import os
from dataclasses import dataclass

from telezapp.nucleo import importar
from telezapp.nucleo import modelos as m


@dataclass
class Resumo:
    pk: object          # o que o backup usa para achar as mensagens
    jid: str
    nome: str
    quantidade: int
    ultima: float

    @property
    def grupo(self):
        return self.jid.endswith("@g.us")


@dataclass
class PlanoDoBackup(importar.Plano):
    conversas: list = None      # as que o TeleZapp ainda nao tem


def endereco(texto):
    """Pessoa ou grupo (status, canais e transmissoes ficam de fora)."""
    usuario, _, servidor = (texto or "").strip().partition("@")
    usuario = usuario.split(":")[0]
    if not usuario or servidor not in ("s.whatsapp.net", "g.us", "lid",
                                       "c.us"):
        return ""
    return usuario + "@" + ("s.whatsapp.net" if servidor == "c.us"
                            else servidor)


def telefone(jid):
    return "+" + jid.split("@")[0] if jid.endswith("@s.whatsapp.net") else ""


def preencher_midia(x, tipo, caminho, titulo, legenda, segundos, tamanho):
    """Os campos de uma mensagem com arquivo. `caminho` e o do anexo dentro do
    backup; `titulo`, o nome original de um documento."""
    ext = os.path.splitext(caminho)[1]
    x.tipo = tipo
    if x.tipo == m.VOZ and ext.lower() not in ("", ".opus", ".ogg"):
        x.tipo = m.AUDIO
    if x.tipo == m.DOCUMENTO:
        x.nome_arquivo = titulo or os.path.basename(caminho)
        if x.nome_arquivo and not os.path.splitext(x.nome_arquivo)[1]:
            x.nome_arquivo += ext
    x.texto = "" if legenda == x.nome_arquivo else legenda
    x.segundos = int(segundos or 0)
    x.tamanho = int(tamanho or 0)


def _ja_veio_do_texto(x, por_minuto):
    """A mesma mensagem ja importada de um .txt (que nao traz o id)?"""
    lista = por_minuto.get((x.minha, int(x.data // 60)), [])
    for i, y in enumerate(lista):
        if (x.tipo == m.TEXTO and y.tipo == m.TEXTO and
                importar._comparavel(x.texto) == importar._comparavel(y.texto)) \
                or (x.tipo != m.TEXTO and importar._FAMILIA.get(x.tipo) and
                    importar._FAMILIA.get(x.tipo) ==
                    importar._FAMILIA.get(y.tipo)):
            del lista[i]
            return y
    return None


def planejar(backup, resumos, banco, conta_id, com_midia=True,
             endereco_de=lambda jid: jid, progresso=None):
    """O que falta no TeleZapp das conversas escolhidas."""
    plano = PlanoDoBackup(conversas=[])
    atuais = {c.id: c for c in banco.conversas(conta_id)}
    vistos = {}
    for feitas, resumo in enumerate(resumos):
        if progresso:
            progresso(feitas, len(resumos))
        cid = endereco_de(resumo.jid)
        existentes = banco.mensagens(conta_id, cid, 10 ** 9)
        ids = vistos.setdefault(cid, {x.id for x in existentes})
        por_minuto = {}
        for y in existentes:
            if m.importada(y.id):
                por_minuto.setdefault((bool(y.minha), int(y.data // 60)),
                                      []).append(y)
        novas = 0
        for x, anexo in backup.mensagens(resumo, conta_id, cid):
            velha = x if x.id in ids else _ja_veio_do_texto(x, por_minuto)
            if velha is not None:
                plano.repetidas += 1
            else:
                ids.add(x.id)
                plano.novas.append(x)
                novas += 1
                velha = x
            if anexo and com_midia:
                alvo = x if velha is x else velha
                plano.arquivos.append((alvo, anexo))
                plano.bytes += x.tamanho
        if novas and cid not in atuais:
            atuais[cid] = m.Conversa(
                conta_id, cid, banco.nome_de_contato(conta_id, cid)
                or resumo.nome, "whatsapp",
                "grupo" if resumo.grupo else "privada", data=resumo.ultima)
            plano.conversas.append(atuais[cid])
    return plano
