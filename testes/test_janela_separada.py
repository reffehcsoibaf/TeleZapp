# SPDX-License-Identifier: GPL-3.0-or-later
"""Janela separada (etapas 3 e 4): abrir pelo menu, Enter traz para
frente, Esc fecha so ela, rascunho acompanha e a opcao do Enter."""
import os
import sys
import time

import pytest

from testes import wx_falso

sys.modules["wx"] = wx_falso

from telezapp import config  # noqa: E402
from telezapp.armazenamento.banco import Banco  # noqa: E402
from telezapp.interface import janela as jm  # noqa: E402
from telezapp.nucleo import eventos as ev  # noqa: E402
from telezapp.nucleo import janelas_conversa as jc  # noqa: E402
from telezapp.nucleo import modelos as m  # noqa: E402
from testes.test_janela import ContasFalsas, Tecla, conv, msg  # noqa: E402

AGORA = time.time()


@pytest.fixture
def j(tmp_path, monkeypatch):
    monkeypatch.setenv("TELEZAPP_DADOS", str(tmp_path))
    cfg = config.Config()
    cfg.salvar_conta({"id": "t1", "servico": "telegram", "nome": "Fábio"})
    banco = Banco(str(tmp_path / "t.db"))
    b = ev.Barramento()
    janela = jm.Janela(cfg, banco, b)
    janela.contas = ContasFalsas()
    janela.comecar()
    janela.lista_conv.SetFocus()
    janela.b = b
    b.publicar(ev.EstadoConta("t1", ev.CONECTADA))
    b.publicar(ev.ConversasAtualizadas("t1", [
        conv("10", "Ana", data=AGORA - 10),
        conv("20", "Bruno", data=AGORA - 100)]))
    yield janela
    banco.fechar()


def _abrir_separada(j, indice=0):
    j.lista_conv.SetSelection(indice)
    j._abrir_selecionada_em_separada()
    chave = ("t1", "10" if indice == 0 else "20")
    return j._janelas_separadas[chave]


def test_abrir_em_janela_separada(j):
    janela = _abrir_separada(j)
    assert j.atual == ("t1", "10")
    assert j.registro_abertas.onde(("t1", "10")) is janela
    assert janela.GetTitle() == "TeleZapp: Ana"
    assert j.lista_msgs is janela.painel_conversa.lista_msgs
    # a principal continua sem conversa aberta nela
    assert j.registro_abertas.na_principal() is None


def test_duas_separadas_e_enter_traz_para_frente(j):
    ana = _abrir_separada(j, 0)
    j._ativar_contexto(jc.PRINCIPAL)
    bruno = _abrir_separada(j, 1)
    assert set(j._janelas_separadas) == {("t1", "10"), ("t1", "20")}
    # Enter na Ana, ja aberta em separada: nao abre outra, traz a dela
    j._ativar_contexto(jc.PRINCIPAL)
    j.lista_conv.SetSelection(0)
    j._abrir_selecionada_na_lista()
    assert j._contexto_ativo is ana
    assert len(j._janelas_separadas) == 2
    assert bruno.chave == ("t1", "20")


def test_mover_da_principal_com_rascunho(j):
    j._abrir_conversa(j.indice[("t1", "10")])
    j.caixa.SetValue("rascunho da Ana")
    janela = _abrir_separada(j, 0)
    assert j.registro_abertas.onde(("t1", "10")) is janela
    assert j.caixa.GetValue() == "rascunho da Ana"
    assert j.registro_abertas.na_principal() is None


def test_esc_fecha_so_a_separada_e_guarda_rascunho(j):
    janela = _abrir_separada(j)
    j.caixa.SetValue("nao enviado")
    j.lista_msgs.SetFocus()
    j._char_hook(Tecla(wx_falso.WXK_ESCAPE))
    assert ("t1", "10") not in j._janelas_separadas
    assert not janela.vivo
    assert j.registro_abertas.rascunho(("t1", "10")) == "nao enviado"
    assert j._contexto_ativo == jc.PRINCIPAL
    # reabrir na principal restaura o rascunho
    j._abrir_conversa(j.indice[("t1", "10")])
    assert j.caixa.GetValue() == "nao enviado"


def test_mensagem_nova_atualiza_a_separada(j):
    janela = _abrir_separada(j)
    j._ativar_contexto(jc.PRINCIPAL)
    j.b.publicar(ev.MensagemNova(msg("9", "chegou", conversa="10")))
    # o evento foi tratado no contexto da separada e voltou a principal
    assert j._contexto_ativo == jc.PRINCIPAL
    itens = janela.painel_conversa.lista_msgs.itens
    assert any("chegou" in item for item in itens)


def test_opcao_enter_abre_em_separada_e_menu_na_principal(j):
    j.cfg.set("enter_abre_em_janela_separada", True)
    j.lista_conv.SetSelection(0)
    j._abrir_selecionada_na_lista("enter")
    assert ("t1", "10") in j._janelas_separadas
    j._fechar_todas_as_separadas()
    j.lista_conv.SetSelection(0)
    j._abrir_selecionada_na_lista("menu")
    assert j.registro_abertas.na_principal() == ("t1", "10")
    assert not j._janelas_separadas


def test_opcao_desligada_de_fabrica(j):
    assert j.cfg.get("enter_abre_em_janela_separada") is False
    j.lista_conv.SetSelection(0)
    j._abrir_selecionada_na_lista("enter")
    assert j.registro_abertas.na_principal() == ("t1", "10")


def test_fechar_todas_as_separadas_guarda_rascunhos(j):
    _abrir_separada(j, 0)
    j.caixa.SetValue("da Ana")
    j._ativar_contexto(jc.PRINCIPAL)
    _abrir_separada(j, 1)
    j.caixa.SetValue("do Bruno")
    j._fechar_todas_as_separadas()
    assert not j._janelas_separadas
    assert j.registro_abertas.rascunho(("t1", "10")) == "da Ana"
    assert j.registro_abertas.rascunho(("t1", "20")) == "do Bruno"


def _preparar_gravador(j, monkeypatch, tmp_path):
    from testes.test_janela import GravadorFalso
    ogg = tmp_path / "voz-1.ogg"
    with open(os.path.join(os.path.dirname(__file__), "amostras",
                           "voz.ogg"), "rb") as f:
        ogg.write_bytes(f.read())
    GravadorFalso.criados = []
    GravadorFalso.arquivo = str(ogg)
    monkeypatch.setattr(jm, "Gravador", GravadorFalso)

    def iniciar_na_hora(g, depois, descartar_ate=None):
        # a abertura de verdade roda em segundo plano; aqui termina na hora
        try:
            g.iniciar(descartar_ate=descartar_ate)
            erro = None
        except Exception as e:
            erro = e
        depois(erro)
    monkeypatch.setattr(jm, "iniciar_em_segundo_plano", iniciar_na_hora)
    monkeypatch.setattr(jm.wx, "CallLater",
                        lambda ms, f, *a, **k: f(*a, **k))
    return GravadorFalso


def test_gravar_noutra_janela_nao_envia_a_gravacao_da_primeira(
        j, monkeypatch, tmp_path):
    # o cenario do Junior: gravando numa janela, o atalho na outra
    # enviava a gravacao da primeira; agora anuncia e traz a dona
    from telezapp.midia.gravador import MICROFONE
    falso = _preparar_gravador(j, monkeypatch, tmp_path)
    ana = _abrir_separada(j, 0)
    j._gravar_rapido(MICROFONE)                 # comeca na Ana
    assert j._gravacao_rapida["chave"] == ("t1", "10")
    j._ativar_contexto(jc.PRINCIPAL)
    bruno = _abrir_separada(j, 1)
    ditas = []
    j.fala.falar = lambda t, interromper=False: ditas.append(t)
    j._gravar_rapido(MICROFONE)                 # atalho na janela do Bruno
    # nada enviado, gravacao da Ana continua, janela dela na frente
    assert not [p for p in j.contas.p.pedidos if p[0] == "arquivo"]
    assert j._gravacao_rapida is not None
    assert not falso.criados[0].cancelado
    assert j._contexto_ativo is ana
    assert ditas == ["Já há uma gravação em andamento na conversa Ana."]
    # pausar/descartar tambem nao agem na janela errada
    j._ativar_contexto(bruno)
    j._pausar_gravacao_rapida()
    assert not falso.criados[0].pausado
    j._ativar_contexto(bruno)
    j._descartar_gravacao_rapida()
    assert j._gravacao_rapida is not None
    assert not falso.criados[0].cancelado
    # fechar a janela do Bruno nao descarta a gravacao da Ana
    j._ativar_contexto(bruno)
    j._fechar_janela_separada(bruno)
    assert j._gravacao_rapida is not None
    # na janela dona, o mesmo atalho para e envia para a Ana
    j._ativar_contexto(ana)
    j._gravar_rapido(MICROFONE)
    assert j._gravacao_rapida is None
    pedido = [p for p in j.contas.p.pedidos if p[0] == "arquivo"][-1]
    assert pedido[1] == "10" and pedido[2] == m.VOZ


def test_gravar_na_principal_com_gravacao_na_separada(j, monkeypatch,
                                                       tmp_path):
    from telezapp.midia.gravador import MICROFONE
    _preparar_gravador(j, monkeypatch, tmp_path)
    ana = _abrir_separada(j, 0)
    j._gravar_rapido(MICROFONE)
    j._ativar_contexto(jc.PRINCIPAL)
    j._abrir_conversa(j.indice[("t1", "20")])   # Bruno na principal
    ditas = []
    j.fala.falar = lambda t, interromper=False: ditas.append(t)
    j._gravar_rapido(MICROFONE)
    assert not [p for p in j.contas.p.pedidos if p[0] == "arquivo"]
    assert j._gravacao_rapida is not None
    assert j._contexto_ativo is ana
    assert ditas == ["Já há uma gravação em andamento na conversa Ana."]
    # Esc na principal nao descarta a gravacao da separada
    j._ativar_contexto(jc.PRINCIPAL)
    j.lista_msgs.SetFocus()
    j._char_hook(Tecla(wx_falso.WXK_ESCAPE))
    assert j._gravacao_rapida is not None
    j._ativar_contexto(ana)
    j._terminar_gravacao_rapida(enviar=False)


def test_sem_gravacao_fantasma_apos_comando_noutra_janela(
        j, monkeypatch, tmp_path):
    # desfecho relatado: contador preso na principal e gravacao sem
    # dono alcancavel; agora o contador so vive na janela dona e some
    # ao parar, sem restar gravacao ativa
    from telezapp.midia.gravador import MICROFONE
    _preparar_gravador(j, monkeypatch, tmp_path)
    ana = _abrir_separada(j, 0)
    j._gravar_rapido(MICROFONE)
    j._tick_titulo_gravacao()
    assert "gravando" in ana.GetTitle()
    j._ativar_contexto(jc.PRINCIPAL)
    j._atualizar_titulo()
    assert "gravando" not in j.GetTitle()       # nada na principal
    bruno = _abrir_separada(j, 1)
    j._atualizar_titulo()
    assert "gravando" not in bruno.GetTitle()   # nem na outra separada
    j._gravar_rapido(MICROFONE)                 # comando na janela errada
    assert j._contexto_ativo is ana             # dona alcancavel
    assert j._gravacao_rapida is not None
    j._gravar_rapido(MICROFONE)                 # na dona: para e envia
    assert j._gravacao_rapida is None
    assert j._tempo_gravacao_titulo is None
    assert "gravando" not in ana.GetTitle()
    j._ativar_contexto(jc.PRINCIPAL)
    j._atualizar_titulo()
    assert "gravando" not in j.GetTitle()
    # e da para gravar de novo: nenhum estado orfao travando
    j._ativar_contexto(ana)
    j._gravar_rapido(MICROFONE)
    assert j._gravacao_rapida is not None
    j._terminar_gravacao_rapida(enviar=False)
    assert j._gravacao_rapida is None
    assert "gravando" not in ana.GetTitle()


def _foco():
    return wx_falso._foco[0]


def _controles_da(janela):
    pc = janela.painel_conversa
    return [pc.lista_msgs, pc.caixa] + pc.botoes_de_contexto() + \
        list(pc.botoes_envio)


def test_gravar_noutra_janela_foco_fica_na_dona_sem_alternar(
        j, monkeypatch, tmp_path):
    # refinamento relatado: o anuncio vinha, mas a janela dona piscava e
    # o foco voltava para onde ele apertou gravar. Ao alternar de janela,
    # o foco ja esta na janela nova quando o contexto troca; guardar esse
    # foco como "onde ele estava" na dona fazia o trazer-para-frente
    # devolver o foco para a outra janela.
    from telezapp.midia.gravador import MICROFONE
    _preparar_gravador(j, monkeypatch, tmp_path)
    ana = _abrir_separada(j, 0)
    j._gravar_rapido(MICROFONE)                 # gravando na Ana
    ana.painel_conversa.caixa.SetFocus()
    j._ativar_contexto(jc.PRINCIPAL)
    bruno = _abrir_separada(j, 1)
    # Alt+Tab de volta e de novo: foco chega no Bruno antes da troca de
    # contexto sair da Ana
    j._ativar_contexto(ana)
    bruno.painel_conversa.lista_msgs.SetFocus()
    j._ativar_contexto(bruno)
    j._gravar_rapido(MICROFONE)                 # atalho na janela do Bruno
    assert j._gravacao_rapida is not None       # nada enviado
    assert j._contexto_ativo is ana
    assert _foco() in _controles_da(ana)        # foco estavel na dona
    # e o Enter comum tambem traz para frente sem voltar
    j.lista_conv.SetFocus()
    j._ativar_contexto(jc.PRINCIPAL)
    j.lista_conv.SetSelection(0)
    j._abrir_selecionada_na_lista()
    assert j._contexto_ativo is ana
    assert _foco() in _controles_da(ana)
    j._terminar_gravacao_rapida(enviar=False)


def test_gravar_na_separada_com_gravacao_na_principal_foco_na_principal(
        j, monkeypatch, tmp_path):
    # dona e a principal: Raise sem por o foco nela deixava o foco no
    # controle da separada e o Windows voltava para ela
    from telezapp.midia.gravador import MICROFONE
    _preparar_gravador(j, monkeypatch, tmp_path)
    j._abrir_conversa(j.indice[("t1", "10")])   # Ana na principal
    j._gravar_rapido(MICROFONE)
    j._ativar_contexto(jc.PRINCIPAL)
    bruno = _abrir_separada(j, 1)
    bruno.painel_conversa.lista_msgs.SetFocus()
    j._gravar_rapido(MICROFONE)                 # atalho na janela do Bruno
    assert j._gravacao_rapida is not None
    assert j._contexto_ativo == jc.PRINCIPAL
    assert _foco() in (j.lista_msgs, j.caixa, j.lista_conv)
    assert _foco() not in _controles_da(bruno)
    j._terminar_gravacao_rapida(enviar=False)


def test_voltar_a_principal_ativa_o_contexto_dela(j, monkeypatch,
                                                   tmp_path):
    # Alt+Tab para a principal com gravacao numa separada: o atalho na
    # principal nao pode cair no contexto da separada e enviar
    import types
    from telezapp.midia.gravador import MICROFONE
    _preparar_gravador(j, monkeypatch, tmp_path)
    ana = _abrir_separada(j, 0)
    j._gravar_rapido(MICROFONE)
    j._ao_ativar(types.SimpleNamespace(GetActive=lambda: True,
                                       Skip=lambda: None))
    assert j._contexto_ativo == jc.PRINCIPAL
    j._gravar_rapido(MICROFONE)                 # atalho na principal
    assert j._gravacao_rapida is not None       # nao enviou
    assert j._contexto_ativo is ana             # dona na frente
    assert _foco() in _controles_da(ana)
    j._terminar_gravacao_rapida(enviar=False)
