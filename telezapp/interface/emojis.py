# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Fábio Scheffer Moraes
"""Janelas de emoji: a busca completa (para escrever e para reagir) e a
lista curta de reacoes.

Nas duas, o foco vai direto para a lista ou para a busca, Enter escolhe e
Esc fecha. Cada item e "emoji nome", que o leitor de tela le por inteiro. Num
emoji que tem tons de pele, as setas para a esquerda e para a direita trocam o
item pelo tom anterior ou pelo proximo (o sem tom, depois do claro ao escuro),
e a fala diz qual ficou.

Na busca completa para escrever, Control Espaco marca varios emojis (Espaco
marca e desmarca, Control A marca todos, Esc desfaz) e Enter insere todos os
marcados, na ordem em que foram marcados."""
import wx

from telezapp.interface.marcas import Marcas

from telezapp.nucleo import emojis
from telezapp.nucleo.traducao import n_, tr

OUTRO = "outro"
TIRAR = "tirar"
CONFIGURAR = "configurar"


class DialogoEmoji(wx.Dialog):
    """Digite parte do nome (joinha, coração, bolo...) e use as setas; Enter
    escolhe."""

    def __init__(self, pai, titulo=n_("Inserir emoji"), fala=None, varios=False):
        super().__init__(pai, title=tr(titulo),
                         style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        self.escolhido = ""
        self.marcas = None
        self._achados = []
        self.fala = fala
        lay = wx.BoxSizer(wx.VERTICAL)
        lay.Add(wx.StaticText(self, label=tr("&Buscar emoji pelo nome")), 0,
                wx.LEFT | wx.RIGHT | wx.TOP, 10)
        self.busca = wx.TextCtrl(self, name=tr("Buscar emoji pelo nome"),
                                 size=(380, -1))
        lay.Add(self.busca, 0, wx.EXPAND | wx.LEFT | wx.RIGHT, 10)
        lay.Add(wx.StaticText(self, label=tr("&Categoria")), 0,
                wx.LEFT | wx.RIGHT | wx.TOP, 10)
        self._categorias = [(None, tr("Todas"))] + [
            (chave, tr(nome)) for chave, nome in emojis.categorias()]
        self.categoria = wx.Choice(self, name=tr("Categoria"),
                                   choices=[n for _, n in self._categorias])
        self.categoria.SetSelection(0)
        lay.Add(self.categoria, 0, wx.EXPAND | wx.LEFT | wx.RIGHT, 10)
        lay.Add(wx.StaticText(self, label=tr("&Emojis")), 0,
                wx.LEFT | wx.RIGHT | wx.TOP, 10)
        self.lista = wx.ListBox(self, name=tr("Emojis") + (
            tr(" (Control Espaço marca vários)") if varios else ""),
            size=(380, 260))
        lay.Add(self.lista, 1, wx.EXPAND | wx.LEFT | wx.RIGHT, 10)
        if varios:
            self.marcas = Marcas(
                self.lista,
                (lambda t: fala.falar(t, interromper=True)) if fala
                else None, chave=lambda e: e.simbolo, dono=self)
            self.Bind(wx.EVT_CHAR_HOOK, self._hook)
        botoes = wx.BoxSizer(wx.HORIZONTAL)
        ok = wx.Button(self, wx.ID_OK, "OK")
        cancelar = wx.Button(self, wx.ID_CANCEL, tr("Cancelar"))
        ok.SetDefault()
        for b in (ok, cancelar):
            botoes.Add(b, 0, wx.LEFT, 8)
        lay.Add(botoes, 0, wx.ALL | wx.ALIGN_RIGHT, 10)
        self.SetSizerAndFit(lay)
        self.SetEscapeId(wx.ID_CANCEL)
        self.busca.Bind(wx.EVT_TEXT, lambda e: self._preencher())
        self.categoria.Bind(wx.EVT_CHOICE, self._ao_trocar_categoria)
        self.busca.Bind(wx.EVT_KEY_DOWN, self._tecla_busca)
        self.lista.Bind(wx.EVT_LISTBOX_DCLICK, lambda e: self._escolher())
        self.lista.Bind(wx.EVT_KEY_DOWN, self._tecla_lista)
        ok.Bind(wx.EVT_BUTTON, lambda e: self._escolher())
        self.CentreOnParent()
        self._preencher()
        self.busca.SetFocus()

    def _chave_da_categoria(self):
        i = self.categoria.GetSelection()
        return self._categorias[i][0] if 0 <= i < len(
            self._categorias) else None

    def _ao_trocar_categoria(self, _evento=None):
        self._preencher()
        if self.fala is not None:
            n = len(self._achados)
            self.fala.falar("%s, %s." % (
                self._categorias[self.categoria.GetSelection()][1],
                tr("nenhum emoji") if not n else tr("1 emoji") if n == 1
                else tr("%d emojis") % n), interromper=True)

    def _preencher(self):
        # sem texto numa categoria, todos os dela (sem o corte da busca)
        categoria = self._chave_da_categoria()
        self._achados = emojis.buscar(
            self.busca.GetValue(), 0 if categoria else 400, categoria)
        textos = ["%s %s" % (e.simbolo, e.nome) for e in self._achados]
        if self.marcas is not None:
            textos = self.marcas.rotulos(textos, self._achados)
        self.lista.Set(textos or [tr("Nenhum emoji achado.")])
        if self._achados:
            self.lista.SetSelection(0)

    def _hook(self, evento):
        """As teclas da selecao multipla, antes de o dialogo tratar o Esc."""
        if self.marcas is not None and self.marcas.tecla(evento):
            return
        evento.Skip()

    def _tecla_busca(self, evento):
        """Seta para baixo na busca leva ao primeiro emoji achado."""
        if evento.GetKeyCode() == wx.WXK_DOWN and self._achados:
            self.lista.SetFocus()
            return
        evento.Skip()

    def _tecla_lista(self, evento):
        """Esquerda e direita passam pelos tons de pele do emoji em foco."""
        if evento.GetKeyCode() in (wx.WXK_LEFT, wx.WXK_RIGHT) and not (
                evento.ControlDown() or evento.AltDown()
                or evento.ShiftDown()):
            delta = 1 if evento.GetKeyCode() == wx.WXK_RIGHT else -1
            if self.passo_de_tom(delta):
                return
        evento.Skip()

    def passo_de_tom(self, delta):
        """Troca o emoji selecionado pelo tom seguinte (delta 1) ou anterior
        (-1) e fala qual ficou; False se ele nao tem tons."""
        i = self.lista.GetSelection()
        if not (0 <= i < len(self._achados)):
            return False
        novo = emojis.passo_de_tom(self._achados[i].simbolo, delta)
        if novo is None:
            return False
        self._achados[i] = novo
        texto = "%s %s" % (novo.simbolo, novo.nome)
        if self.marcas is not None:
            self.marcas.substituir(i, novo, texto)
        else:
            self.lista.SetString(i, texto)
        self.lista.SetSelection(i)
        if self.fala is not None:
            self.fala.falar(texto, interromper=True)
        return True

    def _escolher(self):
        if self.marcas is not None and self.marcas.marcados:
            # todos os marcados, na ordem em que foram marcados
            self.escolhido = "".join(
                e.simbolo for e in self.marcas.marcados.values())
            self.EndModal(wx.ID_OK)
            return
        i = self.lista.GetSelection()
        if not (0 <= i < len(self._achados)):
            return
        self.escolhido = self._achados[i].simbolo
        self.EndModal(wx.ID_OK)


def escolher_emoji(pai, titulo=n_("Inserir emoji"), fala=None, varios=False):
    """O emoji escolhido na busca completa, ou "" se a pessoa desistiu.
    `fala`, se houver, diz o tom de pele escolhido com as setas. `varios`:
    deixa marcar varios (Control Espaco); o resultado e a juncao deles."""
    dlg = DialogoEmoji(pai, titulo, fala, varios)
    try:
        return dlg.escolhido if dlg.ShowModal() == wx.ID_OK else ""
    finally:
        dlg.Destroy()


class DialogoReacao(wx.Dialog):
    """A lista curta de reacoes: os emojis rapidos, "Outro emoji...", se ja
    ha uma reacao sua, "Tirar a minha reacao" e, no fim, "Escolher as reacoes
    rapidas...". Enter escolhe; esquerda e direita passam pelos tons de pele
    do emoji rapido em foco."""

    def __init__(self, pai, atual="", fala=None, rapidos=None):
        super().__init__(pai, title=tr("Reagir"), style=wx.DEFAULT_DIALOG_STYLE)
        self.fala = fala
        self.escolhido = ""
        # (valor, texto): o valor e o emoji, OUTRO, TIRAR ou CONFIGURAR
        self.itens = [(e, "%s %s" % (e, emojis.nome_de(e)))
                      for e in emojis.rapidos(rapidos)]
        self.itens.append((OUTRO, tr("Outro emoji...")))
        if atual:
            self.itens.append((TIRAR, tr("Tirar a minha reação (%s)") % atual))
        self.itens.append((CONFIGURAR, tr("Escolher as reações rápidas...")))
        lay = wx.BoxSizer(wx.VERTICAL)
        lay.Add(wx.StaticText(self, label=tr("Escolha a &reação à mensagem.")),
                0, wx.ALL, 10)
        self.lista = wx.ListBox(self, name=tr("Reações"), size=(340, 190))
        self.lista.Set([t for _, t in self.itens])
        lay.Add(self.lista, 1, wx.EXPAND | wx.LEFT | wx.RIGHT, 10)
        botoes = wx.BoxSizer(wx.HORIZONTAL)
        ok = wx.Button(self, wx.ID_OK, "OK")
        cancelar = wx.Button(self, wx.ID_CANCEL, tr("Cancelar"))
        ok.SetDefault()
        for b in (ok, cancelar):
            botoes.Add(b, 0, wx.LEFT, 8)
        lay.Add(botoes, 0, wx.ALL | wx.ALIGN_RIGHT, 10)
        self.SetSizerAndFit(lay)
        self.SetEscapeId(wx.ID_CANCEL)
        self.lista.SetSelection(0)
        self.lista.Bind(wx.EVT_KEY_DOWN, self._tecla)
        self.lista.Bind(wx.EVT_LISTBOX_DCLICK, lambda e: self._escolher())
        ok.Bind(wx.EVT_BUTTON, lambda e: self._escolher())
        self.CentreOnParent()
        self.lista.SetFocus()

    def _tecla(self, evento):
        if evento.GetKeyCode() in (wx.WXK_LEFT, wx.WXK_RIGHT) and not (
                evento.ControlDown() or evento.AltDown()
                or evento.ShiftDown()):
            delta = 1 if evento.GetKeyCode() == wx.WXK_RIGHT else -1
            if self.passo_de_tom(delta):
                return
        evento.Skip()

    def passo_de_tom(self, delta):
        """Troca o emoji em foco pelo tom seguinte ou anterior e fala qual
        ficou; False se a linha nao e um emoji ou ele nao tem tons."""
        i = self.lista.GetSelection()
        if not (0 <= i < len(self.itens)) or self.itens[i][0] in (
                OUTRO, TIRAR, CONFIGURAR):
            return False
        novo = emojis.passo_de_tom(self.itens[i][0], delta)
        if novo is None:
            return False
        texto = "%s %s" % (novo.simbolo, novo.nome)
        self.itens[i] = (novo.simbolo, texto)
        self.lista.SetString(i, texto)
        self.lista.SetSelection(i)
        if self.fala is not None:
            self.fala.falar(texto, interromper=True)
        return True

    def _escolher(self):
        i = self.lista.GetSelection()
        if not (0 <= i < len(self.itens)):
            return
        self.escolhido = self.itens[i][0]
        self.EndModal(wx.ID_OK)


def escolher_reacao(pai, atual="", fala=None, rapidos=None):
    """A reacao a uma mensagem: um dos emojis rapidos (com o tom de pele que
    as setas escolherem), OUTRO (abrir a busca completa), TIRAR (so aparece
    se ja ha uma reacao sua) ou CONFIGURAR (mudar os rapidos). "" se
    desistiu."""
    dlg = DialogoReacao(pai, atual, fala, rapidos)
    try:
        return dlg.escolhido if dlg.ShowModal() == wx.ID_OK else ""
    finally:
        dlg.Destroy()


class DialogoReacoesRapidas(wx.Dialog):
    """Quais emojis a janela Reagir mostra, e em que ordem. Adicionar abre a
    busca completa (da para marcar varios); Delete remove; Alt com as setas
    para cima e para baixo move; esquerda e direita trocam o tom de pele."""

    def __init__(self, pai, atuais=None, fala=None):
        super().__init__(pai, title=tr("Reações rápidas"),
                         style=wx.DEFAULT_DIALOG_STYLE)
        self.fala = fala
        self.emojis = list(emojis.rapidos(atuais))
        lay = wx.BoxSizer(wx.VERTICAL)
        lay.Add(wx.StaticText(self, label=tr(
            "&Emojis da janela Reagir, na ordem em que aparecem.")),
            0, wx.ALL, 10)
        self.lista = wx.ListBox(self, name=tr("Reações rápidas"),
                                size=(340, 220))
        lay.Add(self.lista, 1, wx.EXPAND | wx.LEFT | wx.RIGHT, 10)
        acoes = wx.BoxSizer(wx.HORIZONTAL)
        self.botoes = {}
        for nome, texto, fazer in (
                ("adicionar", tr("A&dicionar..."), self.adicionar),
                ("remover", tr("&Remover"), self.remover),
                ("subir", tr("Mover para &cima"), lambda: self.mover(-1)),
                ("descer", tr("Mover para &baixo"), lambda: self.mover(1)),
                ("originais", tr("Restaurar as &originais"),
                 self.restaurar)):
            b = wx.Button(self, label=texto)
            b.Bind(wx.EVT_BUTTON, lambda e, f=fazer: f())
            acoes.Add(b, 0, wx.RIGHT, 8)
            self.botoes[nome] = b
        lay.Add(acoes, 0, wx.ALL, 10)
        botoes = wx.BoxSizer(wx.HORIZONTAL)
        ok = wx.Button(self, wx.ID_OK, "OK")
        cancelar = wx.Button(self, wx.ID_CANCEL, tr("Cancelar"))
        ok.SetDefault()
        for b in (ok, cancelar):
            botoes.Add(b, 0, wx.LEFT, 8)
        lay.Add(botoes, 0, wx.ALL | wx.ALIGN_RIGHT, 10)
        self.SetSizerAndFit(lay)
        self.SetEscapeId(wx.ID_CANCEL)
        self.lista.Bind(wx.EVT_KEY_DOWN, self._tecla)
        self.CentreOnParent()
        self._preencher(0)
        self.lista.SetFocus()

    def _texto(self, simbolo):
        return "%s %s" % (simbolo, emojis.nome_de(simbolo))

    def _preencher(self, selecionar):
        self.lista.Set([self._texto(e) for e in self.emojis])
        if self.emojis:
            self.lista.SetSelection(
                max(0, min(selecionar, len(self.emojis) - 1)))

    def _falar(self, texto):
        if self.fala is not None:
            self.fala.falar(texto, interromper=True)

    def _indice(self):
        i = self.lista.GetSelection()
        return i if 0 <= i < len(self.emojis) else None

    def adicionar(self):
        escolhidos = escolher_emoji(self, n_("Adicionar reação rápida"),
                                    self.fala, varios=True)
        if escolhidos:
            self.juntar(emojis.separar(escolhidos))
        self.lista.SetFocus()

    def juntar(self, novos):
        """Poe no fim os que ainda nao estao e seleciona o primeiro deles."""
        novos = [e for e in dict.fromkeys(novos) if e not in self.emojis]
        if not novos:
            self._falar(tr("Já está na lista."))
            return
        primeiro = len(self.emojis)
        self.emojis += novos
        self._preencher(primeiro)

    def remover(self):
        i = self._indice()
        if i is None:
            return
        if len(self.emojis) == 1:
            self._falar(tr("A lista precisa de pelo menos um emoji."))
            return
        fora = self.emojis.pop(i)
        self._preencher(i)
        self._falar(tr("%s removido.") % self._texto(fora))

    def mover(self, delta):
        i = self._indice()
        if i is None:
            return
        j = i + delta
        if not 0 <= j < len(self.emojis):
            self._falar(tr("Já é o primeiro.") if delta < 0
                        else tr("Já é o último."))
            return
        self.emojis[i], self.emojis[j] = self.emojis[j], self.emojis[i]
        self._preencher(j)
        self._falar(tr("%s: posição %d de %d.") % (
            self._texto(self.emojis[j]), j + 1, len(self.emojis)))

    def restaurar(self):
        self.emojis = list(emojis.RAPIDOS)
        self._preencher(0)
        self._falar(tr("Reações originais restauradas."))

    def passo_de_tom(self, delta):
        i = self._indice()
        if i is None:
            return False
        novo = emojis.passo_de_tom(self.emojis[i], delta)
        if novo is None:
            return False
        if novo.simbolo in self.emojis:      # esse tom ja esta em outra linha
            self._falar(tr("Já está na lista."))
            return True
        self.emojis[i] = novo.simbolo
        self.lista.SetString(i, self._texto(novo.simbolo))
        self.lista.SetSelection(i)
        self._falar(self._texto(novo.simbolo))
        return True

    def _tecla(self, evento):
        tecla = evento.GetKeyCode()
        if evento.ControlDown() or evento.ShiftDown():
            evento.Skip()
        elif evento.AltDown():
            if tecla in (wx.WXK_UP, wx.WXK_DOWN):
                self.mover(-1 if tecla == wx.WXK_UP else 1)
            else:
                evento.Skip()
        elif tecla == wx.WXK_DELETE:
            self.remover()
        elif not (tecla in (wx.WXK_LEFT, wx.WXK_RIGHT) and self.passo_de_tom(
                1 if tecla == wx.WXK_RIGHT else -1)):
            evento.Skip()


def escolher_reacoes_rapidas(pai, atuais=None, fala=None):
    """A lista nova de reacoes rapidas, ou None se a pessoa desistiu."""
    dlg = DialogoReacoesRapidas(pai, atuais, fala)
    try:
        return list(dlg.emojis) if dlg.ShowModal() == wx.ID_OK else None
    finally:
        dlg.Destroy()
