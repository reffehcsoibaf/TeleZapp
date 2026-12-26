# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Fábio Scheffer Moraes
"""Os dialogos para achar e abrir um backup do Android. O resto da importacao
e comum (importar_backup.py)."""
import wx

from telezapp.interface import importar as ui
from telezapp.interface import importar_backup as comum
from telezapp.nucleo import importar as nucleo
from telezapp.nucleo.traducao import tr

ORIGEM = comum.Origem(
    "android",
    lambda: tr("Backup do Android"),
    lambda: tr("Esta pasta tem mais de um WhatsApp. Importar de qual?"),
    lambda: tr("Não há importação do Android para desfazer."),
    lambda: tr("Tirar tudo o que a última importação do Android trouxe?"))


def _leitura():
    """Carregado so quando usado (a leitura traz a criptografia)."""
    from telezapp.nucleo.android import conversas, crypt15
    nucleo.ERROS.update({"android:" + k: v
                         for k, v in conversas.ERROS.items()})
    return conversas, crypt15


def importar(janela):
    if comum.ocupado(janela):
        return
    conta_id = comum.conta(janela, ORIGEM)
    if conta_id is None:
        return
    experimental = tr("Recurso experimental: ainda não foi testado com o "
                      "backup de um celular de verdade. Se algo sair errado, "
                      "use Desfazer a importação do Android. O backup só "
                      "existe no celular principal, o que tem o número.")
    if wx.MessageBox(
            experimental + "\n\n" +
            tr("Antes, no celular: no WhatsApp, em Configurações, Conversas, "
               "Backup de conversas, ative o backup criptografado de ponta a "
               "ponta com a chave de 64 dígitos e faça um backup. Depois copie "
               "a pasta WhatsApp do celular para o computador. A seguir, "
               "escolha essa pasta."), ORIGEM.titulo(),
            wx.OK | wx.CANCEL | wx.ICON_INFORMATION, janela) != wx.OK:
        return
    with wx.DirDialog(janela, tr("Pasta do WhatsApp copiada do Android"),
                      style=wx.DD_DIR_MUST_EXIST) as dlg:
        if dlg.ShowModal() != wx.ID_OK:
            return
        pasta = dlg.GetPath()
    conversas, crypt15 = _leitura()
    if not conversas.achar(pasta):
        ui.avisar(janela, ORIGEM.titulo(),
                  tr(conversas.ERROS["source_not_found"]))
        return
    chave = _pedir_chave(janela, crypt15)
    if chave is None:
        return
    _abrir(janela, conta_id, pasta, chave)


def _pedir_chave(janela, crypt15):
    """A chave de 64 digitos, ou None. O campo e visivel para dar para
    conferir; ela nao e guardada nem registrada."""
    digitada = ""
    while True:
        with wx.TextEntryDialog(
                janela, tr("Chave de 64 dígitos do backup (pode colar; os "
                           "espaços não importam). Ela não é guardada."),
                ORIGEM.titulo(), digitada) as dlg:
            if dlg.ShowModal() != wx.ID_OK:
                return None
            digitada = dlg.GetValue()
        if crypt15.chave_valida(digitada):
            return digitada
        ui.avisar(janela, ORIGEM.titulo(),
                  tr("A chave precisa ter 64 caracteres, de 0 a 9 e de a até "
                     "f. A digitada tem %d.")
                  % len(crypt15.limpar_chave(digitada)))


def nomes_conhecidos(banco, conta_id, endereco_de):
    """jid -> o nome que o TeleZapp ja conhece (agenda ou conversa)."""
    conversas = {c.id: c.nome for c in banco.conversas(conta_id)
                 if c.tipo == "privada"}

    def nome_de(jid):
        atual = endereco_de(jid)
        nome = banco.nome_de_contato(conta_id, atual, jid) or \
            conversas.get(atual) or conversas.get(jid) or ""
        # conversa sem nome leva o proprio numero: o do backup serve igual
        return "" if nome in (atual, jid) else nome
    return nome_de


def _abrir(janela, conta_id, pasta, chave):
    conversas, _ = _leitura()
    prov = janela.contas.provedores.get(conta_id)
    endereco = getattr(prov, "endereco_de_telefone", lambda jid: jid)

    def trabalho():
        backup = conversas.Backup(
            pasta, chave, nomes_conhecidos(janela.banco, conta_id, endereco))
        return backup, comum.listar(backup)

    comum.em_segundo_plano(
        janela, ORIGEM, trabalho,
        lambda r: comum.aberto(janela, ORIGEM, conta_id, *r), comum.abrindo())


def desfazer(janela):
    comum.desfazer(janela, ORIGEM)
