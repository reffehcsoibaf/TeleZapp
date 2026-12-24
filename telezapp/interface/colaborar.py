# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Fábio Scheffer Moraes
"""Janela "Colaborar financeiramente": mostra a chave Pix do projeto, com um
botao para copiar, e o GitHub Sponsors, com um botao que abre a pagina no
navegador do sistema. So texto e botoes nativos, para o leitor de tela ler
tudo em ordem."""
import webbrowser

import wx

from telezapp import NOME
from telezapp.nucleo.traducao import n_, tr

# A chave e publica por natureza (quem paga precisa dela).
PIX_CHAVE = "51989404175"
PIX_TIPO = "celular"
PIX_NOME = "Fabio Scheffer Moraes"
PIX_BANCO = "Caixa Econômica Federal"
SPONSORS = "https://github.com/sponsors/reffehcsoibaf"

ROTULO_BOTAO = n_("&Colaborar financeiramente...")


def texto_do_pix():
    """O que a janela mostra. Pura, para poder ser testada."""
    return "\n".join([
        tr("O %s é gratuito, sem anúncios, e é feito por uma pessoa só. Se ele "
        "te ajuda e você quiser colaborar financeiramente, qualquer valor é "
        "bem-vindo, por Pix. Colaborar é totalmente opcional e não muda nada "
        "no programa.") % NOME,
        "",
        tr("Chave Pix (%s): %s") % (PIX_TIPO, PIX_CHAVE),
        tr("Nome: %s") % PIX_NOME,
        tr("Banco: %s") % PIX_BANCO,
        "",
        tr("Para pagar: no aplicativo do seu banco, escolha Pix, pagar com "
        "chave, e cole a chave com o botão Copiar a chave Pix. Confira que "
        "o nome que o banco mostra é o acima antes de confirmar."),
        "",
        tr("Também dá para colaborar pelo GitHub Sponsors, com cartão, uma vez "
        "só ou todo mês, inclusive de fora do Brasil. É preciso ter uma conta "
        "no GitHub."),
        tr("Endereço: %s") % SPONSORS,
    ])


def copiar_para_a_area(texto):
    """Copia para a area de transferencia. True se deu certo."""
    if not wx.TheClipboard.Open():
        return False
    try:
        wx.TheClipboard.SetData(wx.TextDataObject(texto))
        wx.TheClipboard.Flush()
        return True
    finally:
        wx.TheClipboard.Close()


class DialogoColaborar(wx.Dialog):
    def __init__(self, pai, fala=None):
        super().__init__(pai, title=tr("Colaborar financeiramente"),
                         size=(560, 420),
                         style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        self.fala = fala
        rotulo = tr("Como colaborar com o %s") % NOME
        lay = wx.BoxSizer(wx.VERTICAL)
        lay.Add(wx.StaticText(self, label=rotulo), 0, wx.ALL, 8)
        self.texto = wx.TextCtrl(self, value=texto_do_pix(), name=rotulo,
                                 style=wx.TE_MULTILINE | wx.TE_READONLY)
        lay.Add(self.texto, 1, wx.EXPAND | wx.LEFT | wx.RIGHT, 8)
        linha = wx.BoxSizer(wx.HORIZONTAL)
        self.copiar = wx.Button(self, label=tr("Copiar a chave &Pix"))
        self.sponsors = wx.Button(self, label=tr("Abrir o &GitHub Sponsors"))
        self.fechar = wx.Button(self, wx.ID_CANCEL, tr("&Fechar"))
        self.copiar.Bind(wx.EVT_BUTTON, self._copiar)
        linha.Add(self.copiar, 0, wx.RIGHT, 8)
        self.sponsors.Bind(wx.EVT_BUTTON, self._abrir_sponsors)
        linha.Add(self.sponsors, 0, wx.RIGHT, 8)
        linha.Add(self.fechar)
        lay.Add(linha, 0, wx.ALL | wx.ALIGN_RIGHT, 8)
        self.SetSizer(lay)
        self.SetEscapeId(wx.ID_CANCEL)
        self.texto.SetInsertionPoint(0)
        self.texto.SetFocus()
        self.CentreOnParent()

    def _copiar(self, evt):
        ok = copiar_para_a_area(PIX_CHAVE)
        aviso = (tr("Chave Pix copiada: %s") % PIX_CHAVE if ok
                 else tr("Não foi possível copiar. A chave é %s") % PIX_CHAVE)
        if self.fala is not None:
            self.fala.falar(aviso, interromper=True)

    def _abrir_sponsors(self, evt):
        try:
            aberto = webbrowser.open(SPONSORS)
        except webbrowser.Error:
            aberto = False
        if not aberto and self.fala is not None:
            self.fala.falar(tr("Não consegui abrir o navegador. O endereço "
                               "é %s") % SPONSORS, interromper=True)


def mostrar(pai, fala=None):
    dlg = DialogoColaborar(pai, fala)
    try:
        dlg.ShowModal()
    finally:
        dlg.Destroy()
