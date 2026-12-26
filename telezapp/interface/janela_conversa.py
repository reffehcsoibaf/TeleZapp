# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Fábio Scheffer Moraes
"""Janela separada de uma conversa: um Frame fino com um painel.

Etapa 3 da janela separada. A janela separada nao ouve o barramento nem
dona de contas: ela guarda o painel de conversa, a chave da conversa e o
estado dela (o dicionario que a Janela principal troca ao ativar o
contexto desta janela). Quem distribui eventos, fala, sons e acoes e a
Janela principal, que continua unica.
"""
import wx

from telezapp import NOME
from telezapp.interface.painel_conversa import PainelConversa


class JanelaConversa(wx.Frame):
    """Uma conversa numa janela propria, para alternar com Alt+Tab."""

    def __init__(self, principal, modo_exibicao):
        super().__init__(principal, title=NOME, size=(800, 700))
        self.principal = principal
        self.chave = None          # chave da conversa mostrada aqui
        self.estado = {}           # estado da conversa (ver Janela)
        self.foco_guardado = None  # controle em foco ao sair da janela
        self.painel_conversa = PainelConversa(self, modo_exibicao)
        caixa = wx.BoxSizer(wx.VERTICAL)
        caixa.Add(self.painel_conversa, 1, wx.EXPAND | wx.ALL, 8)
        self.SetSizer(caixa)
        self.CreateStatusBar()

    def eh_meu(self, controle):
        """O controle e um dos desta janela (do painel de conversa dela)?"""
        pc = self.painel_conversa
        controles = [pc.lista_msgs, pc.caixa] + pc.botoes_de_contexto() + \
            list(pc.botoes_envio)
        return any(controle is c for c in controles)

    def trazer_para_frente(self):
        """Mostra a janela e devolve o foco a onde a pessoa estava nela,
        sem repreencher listas (repreencher faz o leitor de tela repetir).

        O foco guardado so vale se for um controle desta janela e ainda
        visivel: ao alternar de janela, o foco ja esta na janela nova
        quando o contexto troca, e guardar esse foco fazia esta janela
        piscar e o foco voltar para a outra."""
        if hasattr(self, "IsIconized") and self.IsIconized():
            self.Iconize(False)
        self.Show()
        self.Raise()
        foco = self.foco_guardado
        if foco is not None and foco and self.eh_meu(foco) and \
                foco.IsShown():
            foco.SetFocus()
        elif self.painel_conversa.lista_msgs.IsShown():
            self.painel_conversa.lista_msgs.SetFocus()
        elif self.painel_conversa.caixa.IsShown():
            self.painel_conversa.caixa.SetFocus()
