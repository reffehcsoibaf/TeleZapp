# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Fábio Scheffer Moraes
"""Os dialogos para achar e abrir um backup do iPhone. O resto da importacao e
comum (importar_backup.py); a leitura do backup esta em nucleo/iphone."""
import time

import wx

from telezapp.interface import importar_backup as comum
from telezapp.nucleo import importar as nucleo
from telezapp.nucleo.traducao import tr

PREFIXO_ERRO = "iphone:"
ORIGEM = comum.Origem(
    "iphone",
    lambda: tr("Backup do iPhone"),
    lambda: tr("Este iPhone tem mais de um WhatsApp. Importar de qual?"),
    lambda: tr("Não há importação do iPhone para desfazer."),
    lambda: tr("Tirar tudo o que a última importação do iPhone trouxe?"))


def _leitura():
    """Carregado so quando usado (a leitura traz a criptografia)."""
    from telezapp.nucleo.iphone import backup_apple, conversas
    nucleo.ERROS.update({PREFIXO_ERRO + k: v
                         for k, v in conversas.ERROS.items()})
    return backup_apple, conversas


def importar(janela):
    if comum.ocupado(janela):
        return
    conta_id = comum.conta(janela, ORIGEM)
    if conta_id is None:
        return
    backup_apple, _ = _leitura()
    from telezapp.nucleo.iphone import temporarios
    temporarios.sweep_leftover_decrypted_dirs_in_background()
    comum.em_segundo_plano(
        janela, ORIGEM, backup_apple.discover_ios_backups,
        lambda achados: _qual_backup(janela, conta_id, achados),
        tr("Procurando backups do iPhone..."))


def _rotulo(b):
    data = time.strftime("%d/%m/%Y %H:%M",
                         time.localtime(b.last_backup_ts)) \
        if b.last_backup_ts else tr("sem data")
    texto = "%s, %s" % (b.device_name, data)
    return texto + ", " + tr("com senha") if b.encrypted else texto


def _qual_backup(janela, conta_id, achados):
    opcoes = [_rotulo(b) for b in achados] + [
        tr("Escolher a pasta de um backup...")]
    i = comum.escolher(janela, ORIGEM, tr("Qual backup?") if achados else
                  tr("Não achei backups neste computador."), opcoes)
    if i is None:
        return
    if i < len(achados):
        pasta, com_senha = achados[i].path, achados[i].encrypted
    else:
        with wx.DirDialog(janela, tr("Pasta do backup do iPhone"),
                          style=wx.DD_DIR_MUST_EXIST) as dlg:
            if dlg.ShowModal() != wx.ID_OK:
                return
            pasta = dlg.GetPath()
        com_senha = False
    _abrir(janela, conta_id, pasta, com_senha)


def _abrir(janela, conta_id, pasta, com_senha):
    senha = ""
    if com_senha:
        with wx.PasswordEntryDialog(
                janela, tr("Senha do backup (a mesma do iTunes ou do app "
                           "Dispositivos Apple). Ela não é guardada."),
                ORIGEM.titulo()) as dlg:
            if dlg.ShowModal() != wx.ID_OK:
                return
            senha = dlg.GetValue()
    _, conversas = _leitura()

    def trabalho():
        try:
            backup = conversas.Backup(pasta, senha)
        except nucleo.ErroImportacao as e:
            # pasta escolhida a mao: so agora se sabe que tem senha
            if e.codigo == PREFIXO_ERRO + "password_required":
                return None
            raise
        return backup, comum.listar(backup)

    def depois(resultado):
        if resultado is None:
            _abrir(janela, conta_id, pasta, True)
            return
        comum.aberto(janela, ORIGEM, conta_id, *resultado)
    comum.em_segundo_plano(janela, ORIGEM, trabalho, depois, comum.abrindo())


def desfazer(janela):
    comum.desfazer(janela, ORIGEM)
