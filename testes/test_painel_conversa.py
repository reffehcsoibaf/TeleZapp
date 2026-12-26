# SPDX-License-Identifier: GPL-3.0-or-later
"""O painel de conversa (etapa 2 da janela separada): controles do lado
direito fora da Janela, na mesma ordem, mostrando/escondendo igual."""
import sys
from types import SimpleNamespace

from testes import wx_falso

sys.modules["wx"] = wx_falso

from telezapp.interface.painel_conversa import (  # noqa: E402
    MAX_BOTOES_ACAO, MAX_BOTOES_LINK, MAX_BOTOES_MIDIA, PainelConversa)
from telezapp.nucleo import aparencia  # noqa: E402


def _painel():
    return PainelConversa(wx_falso.Panel(), aparencia.LEITOR)


def test_controles_e_quantidades():
    p = _painel()
    assert len(p.botoes_midia) == MAX_BOTOES_MIDIA
    assert len(p.botoes_acao) == MAX_BOTOES_ACAO
    assert len(p.botoes_link) == MAX_BOTOES_LINK
    assert len(p.botoes_mencao) == MAX_BOTOES_LINK
    assert p.botoes_de_contexto() == (
        p.botoes_midia + p.botoes_acao + p.botoes_link + p.botoes_mencao)
    assert p.botoes_envio == (p.botao_enviar, p.botao_agendar,
                              p.botao_anexar, p.botao_chamada,
                              p.botao_mic, p.botao_som)
    # botoes de contexto nascem escondidos, fora da ordem de Tab
    assert all(not b.visivel for b in p.botoes_de_contexto())


def test_mostrar_e_esconder_conversa():
    p = _painel()
    p.mostrar(False, False)
    assert not p.lista_msgs.visivel and not p.caixa.visivel
    assert all(not b.visivel for b in p.botoes_envio)
    p.mostrar(True, True, SimpleNamespace(tipo="privada"))
    assert p.lista_msgs.visivel and p.caixa.visivel
    assert p.botao_chamada.visivel
    assert p.botao_chamada.label == "Iniciar chamada"


def test_grupo_sem_rotulo_esconde_botao_de_chamada():
    p = _painel()
    p.mostrar(True, True, SimpleNamespace(tipo="grupo"), "")
    assert not p.botao_chamada.visivel
    p.mostrar(True, True, SimpleNamespace(tipo="grupo"),
              "Entrar no chat de voz")
    assert p.botao_chamada.visivel
    assert p.botao_chamada.label == "Entrar no chat de voz"


def test_esconder_limpa_botoes_de_contexto():
    p = _painel()
    p._botoes_chave = ("x",)
    p.botoes_acao[0].Show(True)
    p.mostrar(False, False)
    assert p._botoes_chave is None
    assert not p.botoes_acao[0].visivel
