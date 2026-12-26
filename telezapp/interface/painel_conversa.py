# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Fábio Scheffer Moraes
"""Painel de conversa: mensagens, botoes de contexto e caixa de escrever.

Etapa 2 da janela separada: os controles do lado direito saem da Janela
principal para ca, sem mudar comportamento. A Janela embute um painel e
continua dona do estado global (contas, banco, eventos, fala); o painel
so cria os controles, na mesma ordem de criacao de antes (e a ordem de
Tab), monta o lado direito e mostra/esconde as partes. Quem liga os
eventos e trata as acoes continua sendo a Janela, pelos apelidos que ela
guarda para estes controles; na etapa 3, cada janela separada tera o seu
painel e pedira as acoes a Janela pela mesma fronteira.
"""
import wx

from telezapp.nucleo import aparencia
from telezapp.nucleo.traducao import tr

MAX_BOTOES_MIDIA = 4     # abrir, baixar/salvar, copiar, IA
MAX_BOTOES_ACAO = 30     # botoes de resposta que cabem na ordem de Tab
MAX_BOTOES_LINK = 12     # links e botoes de endereco, tambem na ordem de Tab


class PainelConversa(wx.Panel):
    """O lado da conversa: lista de mensagens, linha de botoes de
    contexto, caixa de escrever e botoes de envio."""

    def __init__(self, pai, modo_exibicao):
        super().__init__(pai)
        self.rot_msgs = wx.StaticText(self, label=tr("Mensagens"))
        if modo_exibicao == aparencia.VISUAL:
            from telezapp.interface.lista_visual import ListaVisual
            self.lista_msgs = ListaVisual(self, name=tr("Mensagens"))
        else:
            self.lista_msgs = wx.ListBox(
                self, style=wx.LB_SINGLE | wx.LB_HSCROLL,
                name=tr("Mensagens"))
        # acoes da midia da mensagem selecionada (abrir, baixar, copiar,
        # IA): os primeiros na ordem de Tab depois da lista
        self.botoes_midia, self._midia_atual = [], []
        for _i in range(MAX_BOTOES_MIDIA):
            b = wx.Button(self, label=tr("Mídia"))
            b.Show(False)
            self.botoes_midia.append(b)
        # botoes de resposta da mensagem selecionada: controles de verdade,
        # criados aqui para ficarem na ordem de Tab logo depois da lista
        # (so aparecem quando a mensagem selecionada tem botoes ou opcoes)
        self.botoes_acao, self._acoes_atuais = [], []
        self._msg_das_acoes, self._botoes_chave = None, None
        for _i in range(MAX_BOTOES_ACAO):
            b = wx.Button(self, label=tr("Botão"))
            b.Show(False)
            self.botoes_acao.append(b)
        # links do texto ou da legenda e botoes de endereco: mesma ideia,
        # logo depois dos botoes de resposta
        self.botoes_link, self._links_atuais = [], []
        for _i in range(MAX_BOTOES_LINK):
            b = wx.Button(self, label=tr("Link"))
            b.Show(False)
            self.botoes_link.append(b)
        # pessoas mencionadas: um botao cada, depois dos links; Enter abre a
        # conversa com a pessoa
        self.botoes_mencao, self._mencoes_atuais = [], []
        for _i in range(MAX_BOTOES_LINK):
            b = wx.Button(self, label=tr("Pessoa"))
            b.Show(False)
            self.botoes_mencao.append(b)
        self.rot_caixa = wx.StaticText(self, label=tr("Digite sua mensagem"))
        # TE_PROCESS_ENTER: o Enter chega ao controle (o leitor de tela o ve
        # e fecha a palavra digitada) e o envio sai do EVT_TEXT_ENTER
        self.caixa = wx.TextCtrl(
            self, style=wx.TE_MULTILINE | wx.TE_PROCESS_ENTER,
            name=tr("Digite sua mensagem"))
        self.botao_enviar = wx.Button(self, label=tr("Enviar"))
        self.botao_agendar = wx.Button(self, label=tr("Agendar envio"))
        # sem tecla de acesso: Alt abre o Menu e as letras ja estao em uso
        self.botao_anexar = wx.Button(
            self, label=tr("Anexar e enviar arquivo"))
        self.botao_chamada = wx.Button(self, label=tr("Iniciar chamada"))
        self.botao_mic = wx.Button(self, label=tr("Gravar do microfone"))
        self.botao_som = wx.Button(
            self, label=tr("Gravar som do computador"))
        self.botoes_envio = (self.botao_enviar, self.botao_agendar,
                             self.botao_anexar, self.botao_chamada,
                             self.botao_mic, self.botao_som)
        self._montar()

    def _montar(self):
        dir_ = wx.BoxSizer(wx.VERTICAL)
        dir_.Add(self.rot_msgs, 0, wx.BOTTOM, 4)
        dir_.Add(self.lista_msgs, 3, wx.EXPAND)
        # uma linha so, na ordem de Tab (midia, resposta, links, pessoas),
        # com a altura de um botao sempre reservada: quando a mensagem
        # seguinte tem outros botoes (ou nenhum), a lista de mensagens nao
        # muda de tamanho. Mudar o tamanho da lista em foco fazia o JAWS
        # falar de novo a janela e a posicao do item (ex.: da mensagem de
        # voz para a seguinte, sem botoes).
        self.linha_botoes = wx.WrapSizer(wx.HORIZONTAL)
        # espacador de altura fixa: mantem a linha com a altura de um botao
        # (medido com o wx real: a lista fica do mesmo tamanho com 0, 2 ou 6
        # botoes visiveis; SetMinSize na linha nao segurava)
        self.linha_botoes.Add(1, self.botoes_midia[0].GetBestSize().height)
        for b in self.botoes_de_contexto():
            self.linha_botoes.Add(b, 0, wx.RIGHT, 6)
        dir_.Add(self.linha_botoes, 0, wx.TOP, 4)
        dir_.Add(self.rot_caixa, 0, wx.TOP | wx.BOTTOM, 4)
        dir_.Add(self.caixa, 1, wx.EXPAND)
        linha_envio = wx.WrapSizer(wx.HORIZONTAL)
        for b in self.botoes_envio:
            linha_envio.Add(b, 0, wx.RIGHT, 6)
        dir_.Add(linha_envio, 0, wx.TOP, 6)
        self.SetSizer(dir_)

    def botoes_de_contexto(self):
        """Os botoes entre a lista de mensagens e a caixa de digitar."""
        return (self.botoes_midia + self.botoes_acao + self.botoes_link
                + self.botoes_mencao)

    def mostrar(self, mensagens, escrever, conv=None, rotulo_grupo=""):
        """Sem conversa aberta as mensagens e a caixa somem; com a
        conversa aberta aparecem. `conv` e o rotulo do botao de grupo vem
        da Janela, que e quem conhece a conversa aberta."""
        for w in (self.rot_msgs, self.lista_msgs):
            w.Show(mensagens)
        for w in (self.rot_caixa, self.caixa) + self.botoes_envio:
            w.Show(escrever)
        # chamada de voz so com uma pessoa: em grupo e canal o botao vira
        # "Entrar no chat de voz" (recurso experimental, ligado nas
        # configuracoes) ou some, para o Tab nao parar num botao inutil
        if conv is not None and conv.tipo != "privada":
            if rotulo_grupo:
                self.botao_chamada.SetLabel(rotulo_grupo)
            self.botao_chamada.Show(bool(mensagens and rotulo_grupo))
        else:
            self.botao_chamada.SetLabel(tr("Iniciar chamada"))
        if not mensagens:
            self._botoes_chave = None
            for b in self.botoes_de_contexto():
                b.Show(False)
        self.Layout()
