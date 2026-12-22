# SPDX-License-Identifier: GPL-3.0-or-later
"""Reacoes rapidas escolhidas pela pessoa: o que se guarda, a janela Reagir e
a janela que edita a lista."""
import sys

from testes import wx_falso

sys.modules["wx"] = wx_falso

from telezapp import config                                 # noqa: E402
from telezapp.interface import emojis as ui                 # noqa: E402
from telezapp.nucleo import backup, emojis                  # noqa: E402
from telezapp.nucleo import configuracoes as nc             # noqa: E402


class Fala:
    def __init__(self):
        self.ditas = []

    def falar(self, texto, interromper=False):
        self.ditas.append(texto)


def test_vazio_ou_estragado_vale_a_lista_original():
    for guardado in (None, [], "👍", [1, ""]):
        assert emojis.rapidos(guardado) == emojis.RAPIDOS
    assert emojis.rapidos(["🎉", "👍", "🎉"]) == ("🎉", "👍")
    assert emojis.normalizar_rapidos(list(emojis.RAPIDOS)) == []
    assert emojis.separar("🎉👍🏽❤️") == ["🎉", "👍🏽", "❤️"]


def test_a_janela_reagir_mostra_a_lista_da_pessoa_e_o_item_de_escolher():
    dlg = ui.DialogoReacao(None, "", Fala(), ["🎉", "👍🏽"])
    assert [v for v, _ in dlg.itens] == ["🎉", "👍🏽", ui.OUTRO, ui.CONFIGURAR]
    dlg.lista.SetSelection(3)
    assert not dlg.passo_de_tom(1)


def test_adicionar_mover_remover_e_restaurar():
    fala = Fala()
    dlg = ui.DialogoReacoesRapidas(None, ["👍", "❤️"], fala)
    dlg.juntar(["🎉", "👍"])
    assert dlg.emojis == ["👍", "❤️", "🎉"] and dlg.lista.GetSelection() == 2
    dlg.mover(-1)
    assert dlg.emojis == ["👍", "🎉", "❤️"] and "posição 2 de 3" in fala.ditas[-1]
    dlg.remover()
    assert dlg.emojis == ["👍", "❤️"]
    dlg.remover()
    dlg.remover()
    assert len(dlg.emojis) == 1          # nunca fica vazia
    dlg.restaurar()
    assert tuple(dlg.emojis) == emojis.RAPIDOS


def test_nas_configuracoes_so_vale_ao_aplicar(tmp_path):
    cfg = config.Config(str(tmp_path / "config.json"))
    modelo = nc.ModeloConfiguracoes(cfg)
    modelo.reacoes_definir(["🎉"])
    assert modelo.reacoes_em_uso() == ("🎉",) and cfg.get(
        "reacoes_rapidas") == []
    feitas = []
    modelo.aplicar(lambda c, v: feitas.append((c, v)))
    assert ("reacoes_rapidas", ["🎉"]) in feitas
    modelo.busca = "reações rápidas"
    assert any(d.tipo == "reacoes_rapidas" for d in modelo.destinos_da_busca())


def test_vai_no_backup():
    assert backup.opcoes_validas(
        {"reacoes_rapidas": ["🎉", 3]})["reacoes_rapidas"] == ["🎉"]
    assert "reacoes_rapidas" in backup.opcoes_do_backup({})
