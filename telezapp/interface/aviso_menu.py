# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Fábio Scheffer Moraes
"""Um comando escolhido num menu sempre informa o que fez. Falada na hora, a
resposta e cortada pelo fechamento do menu (o leitor de tela le o foco que
volta): ela e guardada e dita um instante depois, na fila do leitor, sem
caixa nenhuma (a caixa modal deixava a janela principal indisponivel, com o
som de erro do Windows a cada tecla). Atalhos de teclado continuam falando
na hora. Mesmo mecanismo da versao em Go (aviso_menu.go)."""
import time

import wx

from telezapp.nucleo import atalhos, uso
from telezapp.nucleo.traducao import tr

LOGO_APOS_O_MENU = 1.0        # o comando chega junto com o fechamento do menu
ATRASO_MS = 600               # da tempo de o leitor anunciar o foco que volta
# fecham ou escondem a janela: nao ha o que esperar
SEM_ESPERA = ("sair", "reiniciar", "esconder_janela")


class AvisoDoMenu:
    def __init__(self, janela):
        self.janela = janela
        self._fechou = None
        self._capturando = False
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

    def _dentro_de_outra_janela(self):
        obter = getattr(self.janela.FindFocus(), "GetTopLevelParent", None)
        topo = obter() if obter is not None else None
        return topo is not None and topo != self.janela

    def envolver(self, tratador, chave=None, de_menu=False, navega=False):
        """`de_menu`: menus de contexto, que so se acionam pelo menu.
        `navega` ficou sem uso: a fala guardada sai depois do anuncio do
        lugar novo, na fila, como na versao em Go."""
        def com_aviso(evt):
            if self._capturando or chave in SEM_ESPERA or \
                    not (self._veio_do_menu() or de_menu):
                return tratador(evt)
            fala = self.janela.fala
            falar, proprio = fala.falar, "falar" in vars(fala)
            ditas = []          # (janelas fechadas ate ali, texto)

            def anotar(texto, *args, **kwargs):
                aviso = kwargs.get("aviso", args[1] if len(args) > 1 else True)
                if not texto or not aviso or self._dentro_de_outra_janela():
                    # dentro de uma janela do comando, a fala sai na hora
                    return falar(texto, *args, **kwargs)
                ditas.append((uso.janelas_fechadas(), texto))
                return True
            janelas = uso.janelas_fechadas()
            fala.falar = anotar
            self._capturando = True
            try:
                tratador(evt)
            finally:
                self._capturando = False
                if proprio:
                    fala.falar = falar
                else:
                    del fala.falar
            self._informar(chave, ditas, janelas, falar)
        return com_aviso

    def _informar(self, chave, ditas, janelas, falar):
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
            # na fila do leitor, sem cortar o que ele estiver falando
            wx.CallLater(ATRASO_MS, falar, " ".join(textos))
