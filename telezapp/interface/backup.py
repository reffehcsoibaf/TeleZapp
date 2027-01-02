# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Fábio Scheffer Moraes
"""Janelas de backup e de restauracao: o que incluir (ou restaurar) e a
senha. Quem grava e restaura e `nucleo.backup`."""
import wx

from telezapp.nucleo import backup as bk
from telezapp.nucleo.traducao import n_, tr


def _caixas_de_contas(janela, lay, contas, titulo, acumular=None):
    """Uma caixa por conta (com um rotulo antes): so aparece quando ha mais
    de uma conta. Devolve {conta_id: caixa}; `acumular`, se dado, recebe
    tambem o rotulo e as caixas (para mostrar e esconder juntos)."""
    caixas = {}
    if len(contas) < 2:
        return caixas
    rotulo_lista = wx.StaticText(janela, label=titulo)
    lay.Add(rotulo_lista, 0, wx.LEFT | wx.RIGHT | wx.TOP, 10)
    if acumular is not None:
        acumular.append(rotulo_lista)
    for conta_id, rotulo in contas:
        c = wx.CheckBox(janela, label=rotulo)
        c.SetValue(True)
        lay.Add(c, 0, wx.LEFT | wx.RIGHT, 20)
        caixas[conta_id] = c
        if acumular is not None:
            acumular.append(c)
    return caixas


def _contas_marcadas(caixas):
    """None quando todas estao marcadas (ou ha uma so); senao, os ids."""
    marcadas = [i for i, c in caixas.items() if c.GetValue()]
    return None if len(marcadas) == len(caixas) else marcadas


COMPLETO, SELETIVO = 0, 1
TIPOS_DE_BACKUP = (n_("Backup completo"), n_("Backup seletivo"))


class DialogoBackup(wx.Dialog):
    """Escolhe o tipo do backup (completo ou seletivo) e, no seletivo, as
    partes e as contas; depois, a senha (opcional). No completo vai tudo, e
    o Tab pula direto para a senha. `contas`: [(conta_id, rotulo)] das
    contas que existem."""

    def __init__(self, pai, contas=()):
        super().__init__(pai, title=tr("Fazer backup"),
                         style=wx.DEFAULT_DIALOG_STYLE)
        lay = wx.BoxSizer(wx.VERTICAL)
        lay.Add(wx.StaticText(
            self, label=tr("O arquivo do backup é um zip que o 7-Zip também "
                        "abre. O backup completo leva tudo: configurações, "
                        "atalhos, sons, filtros, contas, conversas, "
                        "mídias e os dados do navegador interno, que, como "
                        "as contas, dão acesso a sites. No seletivo, você "
                        "escolhe o que vai.")),
            0, wx.ALL, 10)
        lay.Add(wx.StaticText(self, label=tr("&Tipo de backup")), 0,
                wx.LEFT | wx.RIGHT, 10)
        self.tipo = wx.Choice(self, choices=[tr(t) for t in TIPOS_DE_BACKUP],
                              name=tr("Tipo de backup"))
        self.tipo.SetSelection(COMPLETO)
        lay.Add(self.tipo, 0, wx.EXPAND | wx.ALL, 10)
        self._seletivos = []     # so aparecem no backup seletivo
        self.caixas = {}
        for parte, rotulo in bk.PARTES:
            c = wx.CheckBox(self, label=rotulo)
            c.SetValue(parte in ("configuracoes", "atalhos", "sons",
                                 "filtros"))
            lay.Add(c, 0, wx.LEFT | wx.RIGHT | wx.TOP, 10)
            self.caixas[parte] = c
            self._seletivos.append(c)
        self.caixas_de_contas = _caixas_de_contas(
            self, lay, contas, tr("Contas que vão no backup (valem para as "
                               "sessões, as conversas e as mídias):"),
            self._seletivos)
        lay.Add(wx.StaticText(
            self, label=tr("Com senha, o arquivo é cifrado (AES-256) e as "
                        "chaves dos provedores de IA vão junto, se a parte "
                        "de configurações estiver marcada. Sem senha, as "
                        "chaves ficam de fora.")), 0, wx.LEFT | wx.RIGHT |
            wx.TOP, 10)
        lay.Add(wx.StaticText(self, label=tr("Senha do backup (deixe em branco "
                                          "para não usar senha)")),
                0, wx.LEFT | wx.RIGHT | wx.TOP, 10)
        self.senha = wx.TextCtrl(self, style=wx.TE_PASSWORD,
                                 name=tr("Senha do backup"))
        lay.Add(self.senha, 0, wx.EXPAND | wx.LEFT | wx.RIGHT, 10)
        lay.Add(wx.StaticText(self, label=tr("Repita a senha")),
                0, wx.LEFT | wx.RIGHT | wx.TOP, 10)
        self.repita = wx.TextCtrl(self, style=wx.TE_PASSWORD,
                                  name=tr("Repita a senha"))
        lay.Add(self.repita, 0, wx.EXPAND | wx.LEFT | wx.RIGHT, 10)
        lay.Add(self.CreateStdDialogButtonSizer(wx.OK | wx.CANCEL), 0,
                wx.ALL | wx.ALIGN_RIGHT, 10)
        self.SetSizerAndFit(lay)
        self.Bind(wx.EVT_BUTTON, self._ok, id=wx.ID_OK)
        self.tipo.Bind(wx.EVT_CHOICE, self._mudou_o_tipo)
        self._mostrar_seletivos()
        self.CentreOnParent()
        self.tipo.SetFocus()

    def seletivo(self):
        return self.tipo.GetSelection() == SELETIVO

    def _mostrar_seletivos(self):
        """Partes e contas so aparecem no backup seletivo."""
        for parte in self._seletivos:
            parte.Show(self.seletivo())
        self.Layout()
        self.Fit()

    def _mudou_o_tipo(self, evt):
        self._mostrar_seletivos()

    def _ok(self, evt):
        if not self.partes():
            wx.MessageBox(tr("Marque pelo menos uma parte."), tr("Fazer backup"),
                          wx.OK | wx.ICON_WARNING, self)
            return
        if self.seletivo() and self.caixas_de_contas and \
                self.contas() == []:
            wx.MessageBox(tr("Marque pelo menos uma conta."), tr("Fazer backup"),
                          wx.OK | wx.ICON_WARNING, self)
            return
        if self.senha.GetValue() != self.repita.GetValue():
            wx.MessageBox(tr("As duas senhas não são iguais."), tr("Fazer backup"),
                          wx.OK | wx.ICON_WARNING, self)
            return
        if "contas" in self.partes() and not self.senha.GetValue():
            r = wx.MessageBox(
                tr("O backup vai levar as sessões das suas contas, que dão "
                "acesso a elas, e está sem senha. Quem tiver o arquivo "
                "poderá usar as suas contas. Continuar sem senha?"),
                tr("Fazer backup"), wx.YES_NO | wx.NO_DEFAULT | wx.ICON_WARNING,
                self)
            if r != wx.YES:
                return
        if "conversas" in self.partes() and "contas" not in self.partes():
            r = wx.MessageBox(
                tr(bk.AVISO_CONVERSAS_SEM_CONTAS) + tr(" Marque também Contas e "
                "sessões para levá-las a outra instalação. Fazer o backup "
                "sem as contas?"), tr("Fazer backup"),
                wx.YES_NO | wx.NO_DEFAULT | wx.ICON_WARNING, self)
            if r != wx.YES:
                return
        evt.Skip()

    def partes(self):
        """Todas no backup completo; no seletivo, as marcadas."""
        if not self.seletivo():
            return [p for p, _ in bk.PARTES]
        return [p for p, c in self.caixas.items() if c.GetValue()]

    def contas(self):
        """None: todas as contas; senao, os ids das marcadas (so no
        seletivo)."""
        if not self.seletivo():
            return None
        return _contas_marcadas(self.caixas_de_contas)


class DialogoRestaurar(wx.Dialog):
    """Escolhe o que restaurar, entre as partes que o backup tem.
    `contas`: [(conta_id, nome)] das contas que o backup tem."""

    def __init__(self, pai, manifesto, contas=()):
        super().__init__(pai, title=tr("Restaurar backup"),
                         style=wx.DEFAULT_DIALOG_STYLE)
        lay = wx.BoxSizer(wx.VERTICAL)
        lay.Add(wx.StaticText(
            self, label=tr("Este backup foi feito pelo TeleZapp %s. Marque o "
                        "que restaurar. As configurações valem na hora; o "
                        "resto troca o que há agora na próxima vez que o "
                        "TeleZapp abrir, e o que havia fica guardado na "
                        "pasta antes-da-restauracao.") % (
                            manifesto.versao or tr("(versão desconhecida)"))),
            0, wx.ALL, 10)
        self.caixas = {}
        for parte in manifesto.partes:
            rotulo = tr(bk.NOMES_PARTES[parte])
            if parte == "configuracoes" and manifesto.formato < 2:
                rotulo = (tr("Configurações do TeleZapp, com os atalhos e os "
                          "sons (as opções da janela de Configurações)"))
            c = wx.CheckBox(self, label=rotulo)
            c.SetValue(True)
            lay.Add(c, 0, wx.LEFT | wx.RIGHT | wx.TOP, 10)
            self.caixas[parte] = c
        self.caixas_de_contas = _caixas_de_contas(
            self, lay, contas if set(manifesto.partes) & {
                "contas", "conversas", "midias"} else (),
            tr("Contas a restaurar (só os dados delas são trocados; as outras "
            "contas ficam como estão):"))
        lay.Add(self.CreateStdDialogButtonSizer(wx.OK | wx.CANCEL), 0,
                wx.ALL | wx.ALIGN_RIGHT, 10)
        self.SetSizerAndFit(lay)
        self.CentreOnParent()

    def partes(self):
        return [p for p, c in self.caixas.items() if c.GetValue()]

    def contas(self):
        """None: todas as contas do backup; senao, os ids das marcadas."""
        return _contas_marcadas(self.caixas_de_contas)
