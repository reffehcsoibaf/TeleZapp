# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Fábio Scheffer Moraes
"""Um comando escolhido num menu sempre informa o que fez. Quando a resposta e
so falada, o fechamento do menu (o leitor de tela le o foco que volta) a
corta: ela aparece numa caixa com OK. Atalhos de teclado continuam so
falando."""
import time

import wx

from telezapp import NOME
from telezapp.nucleo import atalhos, uso
from telezapp.nucleo.traducao import tr

LOGO_APOS_O_MENU = 1.0        # o comando chega junto com o fechamento do menu
# fecham ou escondem a janela: uma caixa impediria
SEM_CAIXA = ("sair", "reiniciar", "esconder_janela")


class AvisoDoMenu:
    def __init__(self, janela):
        self.janela = janela
        self._fechou = None
        evento = getattr(wx, "EVT_MENU_CLOSE", None)
        if evento is not None:
            janela.Bind(evento, self._menu_fechou)

    def _menu_fechou(self, evt):
        self._fechou = time.monotonic()
        evt.Skip()

    def _veio_do_menu(self):
        fechou, self._fechou = self._fechou, None
        return fechou is not None and \
            time.monotonic() - fechou < LOGO_APOS_O_MENU

    def _posicao(self):
        """Onde a pessoa esta. Num comando de ir para, mudar isto ja e a
        resposta (o leitor de tela le o lugar novo)."""
        sel = self.janela._mensagem_selecionada()
        return (self.janela.FindFocus(), self.janela.atual,
                self.janela.lista_conv.GetSelection(),
                getattr(sel, "id", None))

    def _abriu_outra_janela(self):
        obter = getattr(self.janela.FindFocus(), "GetTopLevelParent", None)
        topo = obter() if obter is not None else None
        return topo is not None and topo != self.janela

    def envolver(self, tratador, chave=None, de_menu=False, navega=False):
        """`de_menu`: menus de contexto, que so se acionam pelo menu."""
        def com_aviso(evt):
            if not (self._veio_do_menu() or de_menu):
                return tratador(evt)
            fala = self.janela.fala
            falar, proprio = fala.falar, "falar" in vars(fala)
            ditas = []          # (janelas fechadas ate ali, texto)

            def anotar(texto, *args, **kwargs):
                aviso = kwargs.get("aviso", args[1] if len(args) > 1 else True)
                if texto and aviso:
                    ditas.append((uso.janelas_fechadas(), texto))
                return falar(texto, *args, **kwargs)
            antes, janelas = self._posicao(), uso.janelas_fechadas()
            fala.falar = anotar
            try:
                tratador(evt)
            finally:
                if proprio:
                    fala.falar = falar
                else:
                    del fala.falar
            self._informar(chave, ditas, janelas, antes, navega)
        return com_aviso

    def _informar(self, chave, ditas, janelas, antes, navega):
        if chave in SEM_CAIXA or self._abriu_outra_janela():
            return
        if navega and self._posicao() != antes:
            return
        agora = uso.janelas_fechadas()
        # o que foi dito antes de uma janela fechar era parte dela
        textos = list(dict.fromkeys(t for n, t in ditas if n == agora))
        item = self.janela.itens.get(chave)
        if not textos and agora == janelas and item is not None \
                and item.IsCheckable():
            nome = atalhos.limpar_rotulo(self.janela._base_menu[chave])
            textos = ["%s: %s." % (nome, tr("ligado") if item.IsChecked()
                                   else tr("desligado"))]
        if textos:
            wx.CallAfter(wx.MessageBox, "\n".join(textos), NOME,
                         wx.OK | wx.ICON_INFORMATION, self.janela)
