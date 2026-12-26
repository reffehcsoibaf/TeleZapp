# SPDX-License-Identifier: GPL-3.0-or-later
"""Lembrancas: destino do status e filtros da Nova mensagem (wx simulado)."""
import sys

from testes import wx_falso

sys.modules["wx"] = wx_falso

from telezapp.interface import contatos  # noqa: E402
from telezapp.interface.publicar_status import DialogoPublicarStatus  # noqa: E402

CONTAS_STATUS = [("w1", "Zap, WhatsApp", "whatsapp"),
                 ("t1", "Tele, Telegram", "telegram")]


def _status(**k):
    return DialogoPublicarStatus(None, CONTAS_STATUS, lambda pai: "", **k)


def test_status_abre_na_conta_e_no_publico_lembrados():
    dlg = _status(conta_inicial="t1", publico_inicial="todos")
    assert dlg.cx_conta.GetSelection() == 1
    assert dlg.cx_publico.GetSelection() == 1


def test_status_conta_ou_publico_que_sumiu_cai_no_padrao():
    dlg = _status(conta_inicial="sumiu", publico_inicial="ninguem")
    assert dlg.cx_conta.GetSelection() == 0
    assert dlg.cx_publico.GetSelection() == 0


def _nova(inicial=None):
    contas = [("w1", "Zap, WhatsApp"), ("t1", "Tele, Telegram")]
    return contatos.DialogoEscolherPessoa(
        None, contas, lambda conta, texto, modo, ordem: [],
        com_modo=True, inicial=inicial)


def test_nova_mensagem_abre_com_os_filtros_lembrados():
    dlg = _nova({"conta": "t1", "mostrar": "grupos", "ordem": "recentes"})
    assert dlg.conta.GetSelection() == 1
    assert dlg.filtros() == {"conta": "t1", "mostrar": "grupos",
                             "ordem": "recentes"}


def test_nova_mensagem_filtro_que_sumiu_cai_no_padrao():
    dlg = _nova({"conta": "sumiu", "mostrar": "nada", "ordem": "nada"})
    assert dlg.filtros() == {"conta": "w1", "mostrar": "tudo",
                             "ordem": "alfabetica"}


def test_nova_mensagem_guarda_os_filtros_ao_escolher(monkeypatch):
    guardados = []
    contas = [("w1", "Zap, WhatsApp"), ("t1", "Tele, Telegram")]

    def buscar(conta, texto, modo, ordem):
        return [("20", "Bruno", "+5511999998888")]

    class Dialogo(contatos.DialogoEscolherPessoa):
        def ShowModal(self):
            self.conta.SetSelection(1)
            self.modo.SetSelection(2)       # so conversas
            self.ordem.SetSelection(1)      # mais recentes
            self.lista.SetSelection(0)
            return wx_falso.ID_OK
    monkeypatch.setattr(contatos, "DialogoEscolherPessoa", Dialogo)
    escolha = contatos.dialogo_nova_mensagem(
        None, contas, buscar, com_modo=True, ao_escolher=guardados.append)
    assert escolha == ("t1", "Bruno", ("20", "Bruno"))
    assert guardados == [{"conta": "t1", "mostrar": "conversas",
                          "ordem": "recentes"}]
