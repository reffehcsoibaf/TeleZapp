# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Fábio Scheffer Moraes
"""O que e igual na importacao de um backup de celular: a conta, o que
importar, a confirmacao, a gravacao e o "Desfazer". Como achar e abrir o backup
esta em importar_iphone.py e importar_android.py."""
import os
from dataclasses import dataclass

import wx

from telezapp import NOME, config
from telezapp.interface import importar as ui
from telezapp.nucleo import importar as nucleo
from telezapp.nucleo import importar_backup
from telezapp.nucleo.traducao import tr

APPS = {"whatsapp": "WhatsApp", "business": "WhatsApp Business"}


@dataclass(frozen=True)
class Origem:
    """O que muda entre um celular e outro. Os textos sao funcoes: o idioma so
    e conhecido na hora."""
    codigo: str                 # marca das importacoes no banco
    titulo: object
    qual_app: object
    sem_importacao: object
    perguntar_desfazer: object


def conta(janela, origem):
    """A conta do WhatsApp (pergunta, se houver mais de uma) ou None."""
    contas = [d for d in janela.cfg.contas()
              if d.get("servico") == "whatsapp"]
    if not contas:
        janela.fala.falar(tr("Não há conta do WhatsApp."), interromper=True)
        return None
    if len(contas) == 1:
        return contas[0]["id"]
    i = escolher(janela, origem, tr("Em qual conta?"),
                 [janela._nome_da_conta(d) for d in contas])
    return None if i is None else contas[i]["id"]


def escolher(janela, origem, pergunta, opcoes):
    return ui.escolher(janela, origem.titulo(), pergunta, opcoes)


def em_segundo_plano(janela, origem, trabalho, depois, etapa, andamento=None):
    ui._em_segundo_plano(janela, trabalho, depois, origem.titulo(), etapa,
                         andamento)


def ocupado(janela):
    if getattr(janela, "_importando", False):
        janela.fala.falar(tr("Ainda estou importando. Aguarde o aviso."),
                          interromper=True)
        return True
    return False


def abrindo():
    return tr("Abrindo o backup. Isso pode levar alguns minutos.")


def listar(backup):
    """As conversas, ou None se ainda falta escolher o aplicativo."""
    try:
        return None if len(backup.apps) > 1 else backup.conversas()
    except Exception:
        backup.fechar()
        raise


def aberto(janela, origem, conta_id, backup, lista):
    """O backup abriu: segue para o que importar."""
    if lista is None:
        _qual_app(janela, origem, conta_id, backup)
    else:
        _oferecer(janela, origem, conta_id, backup, lista)


def _qual_app(janela, origem, conta_id, backup):
    i = escolher(janela, origem, origem.qual_app(),
                 [APPS[a] for a in backup.apps])
    if i is None:
        backup.fechar()
        return
    app = backup.apps[i]

    def trabalho():
        try:
            backup.usar(app)
            return backup.conversas()
        except Exception:
            backup.fechar()
            raise
    em_segundo_plano(
        janela, origem, trabalho,
        lambda lista: _oferecer(janela, origem, conta_id, backup, lista),
        abrindo())


def _oferecer(janela, origem, conta_id, backup, lista):
    try:
        seguir = _o_que_importar(janela, origem, conta_id, backup, lista)
    except Exception:
        backup.fechar()
        raise
    if not seguir:
        backup.fechar()


def _o_que_importar(janela, origem, conta_id, backup, lista):
    """Pergunta o que trazer e comeca a comparar. False se desistiu."""
    if not lista:
        ui.avisar(janela, origem.titulo(),
                  tr("Este backup não tem conversas do WhatsApp."))
        return False
    pessoas = [r for r in lista if not r.grupo]
    grupos = [r for r in lista if r.grupo]
    opcoes = [(tr("Todas as conversas (%d)") % len(lista), lista),
              (tr("Só as conversas com pessoas (%d)") % len(pessoas), pessoas),
              (tr("Só os grupos (%d)") % len(grupos), grupos)]
    opcoes += [(tr("%s, %d mensagens") % (r.nome, r.quantidade), [r])
               for r in lista]
    i = escolher(janela, origem, tr("O que importar?"),
                 [o for o, _ in opcoes])
    if i is None:
        return False
    escolhidas = opcoes[i][1]
    if getattr(backup, "sem_midia", False):
        ui.avisar(janela, origem.titulo(),
                  tr("A pasta escolhida não tem a pasta Media: só as "
                     "mensagens serão importadas."))
        com_midia = False
    else:
        r = wx.MessageBox(
            tr("Copiar também as fotos, vídeos, áudios, documentos e "
               "figurinhas?"), origem.titulo(),
            wx.YES_NO | wx.CANCEL | wx.ICON_QUESTION, janela)
        if r not in (wx.YES, wx.NO):
            return False
        com_midia = r == wx.YES
    prov = janela.contas.provedores.get(conta_id)
    endereco = getattr(prov, "endereco_de_telefone", lambda jid: jid)
    comparando = tr("Comparando com as mensagens guardadas...")
    andamento = ui.Andamento()

    def trabalho():
        try:
            plano = importar_backup.planejar(
                backup, escolhidas, janela.banco, conta_id, com_midia,
                endereco, lambda i, n: andamento(comparando, i, n))
            andamento(tr("Procurando os arquivos no backup..."))
            copiar = backup.anexos([a for _, a in plano.arquivos]) \
                if plano.arquivos else None
        except Exception:
            backup.fechar()
            raise
        return plano, copiar
    em_segundo_plano(
        janela, origem, trabalho,
        lambda r: _confirmar(janela, origem, conta_id, backup, *r),
        comparando, andamento)
    return True


def _confirmar(janela, origem, conta_id, backup, plano, copiar):
    if not plano.novas and not plano.arquivos:
        backup.fechar()
        wx.MessageBox(tr("Tudo o que foi escolhido já está no TeleZapp. Nada "
                         "foi importado."), NOME,
                      wx.OK | wx.ICON_INFORMATION, janela)
        return
    texto = tr("Mensagens novas: %d.\nJá estavam guardadas: %d.\nConversas "
               "novas: %d.\nArquivos no backup: %d.\n\nAs mensagens já "
               "guardadas não mudam, e a importação pode ser desfeita. "
               "Importar?") % (len(plano.novas), plano.repetidas,
                               len(plano.conversas), len(plano.arquivos))
    if wx.MessageBox(texto, origem.titulo(),
                     wx.YES_NO | wx.ICON_QUESTION, janela) != wx.YES:
        backup.fechar()
        return
    pasta = os.path.join(config.pasta_da_conta(conta_id), "importacao")
    andamento = ui.Andamento()

    def progresso(feitos, total):
        andamento(tr("Copiando os arquivos..."), feitos, total)

    ausentes = []

    def trabalho():
        try:
            return nucleo.gravar(janela.banco, plano, pasta, copiar,
                                 origem.codigo, plano.conversas, progresso,
                                 ausentes)
        finally:
            backup.fechar()

    def depois(resultado):
        prov = janela.contas.provedores.get(conta_id)
        if hasattr(prov, "incluir_conversas") and plano.conversas:
            prov.incluir_conversas(plano.conversas)
        _recarregar(janela, conta_id)
        ui.avisar(janela, origem.titulo(),
                  texto_final(resultado, len(ausentes)))
    em_segundo_plano(janela, origem, trabalho, depois,
                     tr("Gravando as mensagens..."), andamento)


def texto_final(resultado, ausentes=0):
    mensagens, arquivos, falharam = resultado
    texto = tr("Importação concluída: %d mensagens e %d arquivos.") % (
        mensagens, arquivos)
    if ausentes:
        texto += " " + tr("Arquivos que não estão no backup: %d.") % ausentes
    if falharam > ausentes:
        texto += " " + tr("Arquivos que não puderam ser copiados: %d.") % (
            falharam - ausentes)
    return texto


def _recarregar(janela, conta_id):
    conv = janela.indice.get(janela.atual) if janela.atual else None
    if conv is not None and conv.conta_id == conta_id:
        janela._abrir_conversa(conv, dar_foco=False)
    janela._carregar_previas(refazer=True)


def desfazer(janela, origem):
    if ocupado(janela):
        return
    conta_id = conta(janela, origem)
    if conta_id is None:
        return
    if janela.banco.ultima_importacao(conta_id, origem=origem.codigo) is None:
        janela.fala.falar(origem.sem_importacao(), interromper=True)
        return
    if wx.MessageBox(
            origem.perguntar_desfazer(), tr("Desfazer importação"),
            wx.YES_NO | wx.NO_DEFAULT | wx.ICON_QUESTION, janela) != wx.YES:
        return

    def depois(resultado):
        quantas, chaves, sairam = resultado
        janela._tirar_da_memoria(chaves)
        prov = janela.contas.provedores.get(conta_id)
        if hasattr(prov, "tirar_conversas") and sairam:
            prov.tirar_conversas(sairam)
        _recarregar(janela, conta_id)
        ui.avisar(janela, tr("Desfazer importação"),
                  tr("Importação desfeita: %d mensagens retiradas.") % quantas)
    em_segundo_plano(
        janela, origem,
        lambda: nucleo.desfazer(janela.banco, conta_id, origem=origem.codigo),
        depois, tr("Desfazendo. Aviso quando terminar."))
