# SPDX-License-Identifier: GPL-3.0-or-later
"""Busca das Configuracoes: espera a digitacao parar e mostra uma lista
(com wx falso)."""
import sys

from testes import wx_falso

sys.modules["wx"] = wx_falso

from telezapp import config  # noqa: E402
from telezapp.interface import configuracoes as ic  # noqa: E402
from telezapp.nucleo.configuracoes import ModeloConfiguracoes  # noqa: E402


class _Tecla:
    def __init__(self, codigo):
        self.codigo, self.seguiu = codigo, False

    def GetKeyCode(self):
        return self.codigo

    def HasModifiers(self):
        return False

    def Skip(self):
        self.seguiu = True


def _dialogo(tmp_path, monkeypatch):
    """O necessario para buscar, sem montar a janela toda."""
    monkeypatch.setenv("TELEZAPP_DADOS", str(tmp_path))
    d = object.__new__(ic.DialogoConfiguracoes)
    d.modelo = ModeloConfiguracoes(config.Config())
    d.privacidade = d.ia = d.fala = d._espera = None
    d._busca_pendente, d._busca_timer = False, None
    d.busca = wx_falso.TextCtrl()
    d.lista = wx_falso.ListBox()
    d.lista_resultados = None
    d.lista_sons = d.lista_ia = None
    d.controles = {}
    d.preenchidas = []

    def preencher(escolher=None):
        d.preenchidas.append(escolher)
        d.lista_resultados = None
        if d.modelo.busca.strip():
            d.lista_resultados = wx_falso.ListBox()
            d._preencher_resultados()

    d._preencher_categorias = preencher
    d.focos = []
    d.busca.SetFocus = lambda: d.focos.append("busca")
    d.FindFocus = lambda: d.busca
    return d


def _digitar(d, texto):
    d.busca.SetValue(texto)
    d._ao_buscar(None)


def test_digitar_nao_busca_na_hora(tmp_path, monkeypatch):
    d = _dialogo(tmp_path, monkeypatch)
    _digitar(d, "s")
    _digitar(d, "so")
    assert d.preenchidas == [] and d.modelo.busca == ""
    d._buscar_agora()                        # a digitacao parou
    assert d.preenchidas == [None] and d.modelo.busca == "so"
    d._buscar_agora()                        # nada mais pendente
    assert len(d.preenchidas) == 1


def test_apagar_o_campo_vale_na_hora(tmp_path, monkeypatch):
    d = _dialogo(tmp_path, monkeypatch)
    _digitar(d, "som")
    d._buscar_agora()
    _digitar(d, "")
    assert d.modelo.busca == "" and len(d.preenchidas) == 2


def test_segunda_busca_so_troca_as_linhas(tmp_path, monkeypatch):
    d = _dialogo(tmp_path, monkeypatch)
    _digitar(d, "a")
    d._buscar_agora()
    lista = d.lista_resultados
    assert len(lista.itens) == len(d._resultados) > 100      # sem limite
    assert not any("&" in x for x in lista.itens)
    _digitar(d, "velocidade audio")
    d._buscar_agora()
    assert d.lista_resultados is lista and len(d.preenchidas) == 1
    assert 0 < len(lista.itens) < 30 and lista.sel == 0


def test_sem_achado(tmp_path, monkeypatch):
    d = _dialogo(tmp_path, monkeypatch)
    _digitar(d, "xyzxyz")
    d._buscar_agora()
    assert d.lista_resultados.itens == ["Nenhuma configuração encontrada."]
    assert d._resultado_escolhido() is None
    d._abrir_resultado()                                     # nada a fazer


def test_seta_e_enter_buscam_e_vao_aos_resultados(tmp_path, monkeypatch):
    for codigo in (wx_falso.WXK_DOWN, wx_falso.WXK_RETURN):
        d = _dialogo(tmp_path, monkeypatch)
        _digitar(d, "volume")
        tecla = _Tecla(codigo)
        d._ao_tecla(tecla)
        assert d.modelo.busca == "volume" and not tecla.seguiu
        assert wx_falso._foco[0] is d.lista_resultados


def test_tab_busca_antes_de_sair_do_campo(tmp_path, monkeypatch):
    d = _dialogo(tmp_path, monkeypatch)
    _digitar(d, "volume")
    tecla = _Tecla(wx_falso.WXK_TAB)
    d._ao_tecla(tecla)
    assert d.modelo.busca == "volume" and tecla.seguiu


def test_enter_sem_busca_segue_sendo_ok(tmp_path, monkeypatch):
    d = _dialogo(tmp_path, monkeypatch)
    tecla = _Tecla(wx_falso.WXK_RETURN)
    d._ao_tecla(tecla)
    assert tecla.seguiu
