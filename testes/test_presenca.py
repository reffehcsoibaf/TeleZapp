# SPDX-License-Identifier: GPL-3.0-or-later
"""Presenca em varias janelas, tecla de anunciar, anuncio de digitando
e anuncio so do estado da mensagem em foco."""
import asyncio
import sys
import time
import types

import pytest

from testes import wx_falso

sys.modules["wx"] = wx_falso

from telezapp import config  # noqa: E402
from telezapp.armazenamento.banco import Banco  # noqa: E402
from telezapp.interface import janela as jm  # noqa: E402
from telezapp.nucleo import eventos as ev  # noqa: E402
from telezapp.nucleo import janelas_conversa as jc  # noqa: E402
from telezapp.nucleo import modelos as m  # noqa: E402
from testes.test_janela import ContasFalsas, conv, msg  # noqa: E402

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
        conv("20", "Bruno", data=AGORA - 100),
        _grupo()]))
    yield janela
    banco.fechar()


def _grupo():
    c = conv("-100", "Turma", data=AGORA - 200)
    c.tipo = "grupo"
    return c


def _separada(j, indice):
    j._ativar_contexto(jc.PRINCIPAL)
    j.lista_conv.SetSelection(indice)
    j._abrir_selecionada_em_separada()
    chave = ("t1", "10" if indice == 0 else "20")
    return j._janelas_separadas[chave]


def _ditas(j):
    ditas = []
    j.fala.falar = lambda t, interromper=False, **k: ditas.append(t)
    return ditas


def test_presenca_nas_duas_separadas_e_fechar_uma_nao_larga_a_outra(j):
    ana = _separada(j, 0)
    bruno = _separada(j, 1)
    pedidos = j.contas.p.pedidos
    assert ("observar", "10") in pedidos and ("observar", "20") in pedidos
    j.b.publicar(ev.Presenca("t1", "10", "online"))
    j.b.publicar(ev.Presenca("t1", "20", "offline", quando=AGORA - 3600))
    assert ana.GetTitle() == "TeleZapp: Ana (online)"
    assert "visto por último" in bruno.GetTitle()
    # fechar o Bruno nao para a observacao da Ana
    j._ativar_contexto(bruno)
    j._fechar_janela_separada(bruno)
    assert ("parar_presenca", "20") in j.contas.p.pedidos
    assert ("parar_presenca", "10") not in j.contas.p.pedidos
    j.b.publicar(ev.Presenca("t1", "10", "offline", quando=AGORA - 60))
    assert "visto por último" in ana.GetTitle()


def test_evento_da_principal_com_separada_ativa_atualiza_o_titulo(j):
    _separada(j, 0)                                # Ana em separada
    j._ativar_contexto(jc.PRINCIPAL)
    j._abrir_conversa(j.indice[("t1", "20")])      # Bruno na principal
    ana = j._janelas_separadas[("t1", "10")]
    j._ativar_contexto(ana)                        # separada em foco
    j.b.publicar(ev.Presenca("t1", "20", "online"))
    assert "(online)" in j.GetTitle()
    assert j._contexto_ativo is ana                # e volta ao contexto


def test_digitando_anuncia_uma_vez_e_parou_com_a_opcao(j):
    j._abrir_conversa(j.indice[("t1", "10")])
    j.lista_msgs.SetFocus()
    ditas = _ditas(j)
    j.b.publicar(ev.Presenca("t1", "10", "digitando"))
    j.b.publicar(ev.Presenca("t1", "10", "digitando"))   # renovacao
    assert ditas == ["Ana está digitando."]
    j.b.publicar(ev.Presenca("t1", "10", "parou"))
    assert ditas == ["Ana está digitando."]        # parou: opcao desligada
    j.cfg.set("falar_parou_de_digitar", True)
    j.b.publicar(ev.Presenca("t1", "10", "gravando"))
    j.b.publicar(ev.Presenca("t1", "10", "parou"))
    assert ditas[-2:] == ["Ana está gravando áudio.",
                          "Ana parou de digitar."]
    j.cfg.set("falar_digitando", "nao")
    j.b.publicar(ev.Presenca("t1", "10", "digitando"))
    assert ditas[-1] == "Ana parou de digitar."


def test_tecla_anuncia_selecionada_na_lista_e_escondido(j):
    j.lista_conv.SetSelection(0)
    j.lista_conv.SetFocus()
    ditas = _ditas(j)
    j._anunciar_presenca()
    assert ditas == ["Ainda não sei o status de Ana; perguntando ao "
                     "Telegram."]
    assert ("observar", "10") in j.contas.p.pedidos
    j.b.publicar(ev.Presenca("t1", "10", "online"))
    assert ditas[-1] == "Ana está online."
    # de novo, com resposta recente: nao pergunta outra vez
    j._anunciar_presenca()
    assert ditas[-1] == "Ana está online."
    # quem esconde: offline sem horario
    j.online.lembrar(("t1", "20"),
                     ev.Presenca("t1", "20", "offline"), time.monotonic())
    j.lista_conv.SetSelection(1)
    j._anunciar_presenca()
    assert ditas[-1] == "Bruno não mostra o visto por último."


def test_tecla_grupo_e_conta_desconectada(j):
    ditas = _ditas(j)
    j.lista_conv.SetSelection(2)
    j.lista_conv.SetFocus()
    j._anunciar_presenca()
    assert "não há visto por último" in ditas[-1]
    j.b.publicar(ev.OnlineDoGrupo("t1", "-100", 5))
    j._anunciar_presenca()
    assert ditas[-1] == "Turma: 5 online agora."
    j.estados["t1"] = ev.DESCONECTADA
    j.lista_conv.SetSelection(0)
    j._anunciar_presenca()
    assert "desconectada" in ditas[-1] and "Ana" in ditas[-1]


def test_ligar_status_no_titulo_com_conversa_aberta_assina(j):
    j.cfg.set("status_no_titulo", False)
    j.cfg.set("falar_digitando", "nao")
    j._abrir_conversa(j.indice[("t1", "10")])
    assert ("observar", "10") not in j.contas.p.pedidos
    j._aplicar_opcao("status_no_titulo", True)
    assert ("observar", "10") in j.contas.p.pedidos


def test_reconectar_reobserva_as_abertas(j):
    ana = _separada(j, 0)
    j.b.publicar(ev.Presenca("t1", "10", "online"))
    assert "(online)" in ana.GetTitle()
    j.contas.p.pedidos.clear()
    j.b.publicar(ev.EstadoConta("t1", ev.DESCONECTADA))
    j.b.publicar(ev.EstadoConta("t1", ev.CONECTADA))
    assert ("observar", "10") in j.contas.p.pedidos
    assert "(online)" not in ana.GetTitle()   # estado de antes da queda


def test_estado_da_mensagem_focada_fala_so_o_estado(j):
    j._abrir_conversa(j.indice[("t1", "20")])
    texto = "um texto bem grande " * 20
    j.b.publicar(ev.MensagensCarregadas("t1", "20", [
        msg("3", texto, minha=True, conversa="20")]))
    j.lista_msgs.SetSelection(0)
    j.lista_msgs.SetFocus()
    linha_antes = j.lista_msgs.itens[0]
    ditas = _ditas(j)
    j.b.publicar(ev.EstadosMensagens("t1", "20", ["3"], m.ENTREGUE))
    assert ditas == ["Mensagem entregue."]
    # a linha em foco nao muda agora: o NVDA nao rele o texto gigante
    assert j.lista_msgs.itens[0] == linha_antes
    j.b.publicar(ev.EstadosMensagens("t1", "20", ["3"], m.LIDA))
    assert ditas == ["Mensagem entregue.", "Mensagem lida."]
    assert j.lista_msgs.itens[0] == linha_antes
    # ao sair da lista, a linha recebe o estado novo
    j._ao_sair_da_lista(None)
    assert j.lista_msgs.itens[0].endswith("lida")


def test_audio_reproduzido_e_opcao_desligada(j):
    j._abrir_conversa(j.indice[("t1", "20")])
    voz = msg("4", "", minha=True, conversa="20")
    voz.tipo = m.VOZ
    j.b.publicar(ev.MensagensCarregadas("t1", "20", [voz]))
    j.lista_msgs.SetSelection(0)
    j.lista_msgs.SetFocus()
    ditas = _ditas(j)
    j.b.publicar(ev.EstadosMensagens("t1", "20", ["4"], m.REPRODUZIDA))
    assert ditas == ["Áudio reproduzido."]
    # opcao desligada: nada falado e a linha muda na hora
    j.cfg.set("falar_estado_mensagem_focada", False)
    outra = msg("5", "oi", minha=True, conversa="20")
    j.b.publicar(ev.MensagensCarregadas("t1", "20", [voz, outra]))
    j.lista_msgs.SetSelection(1)
    j.lista_msgs.SetFocus()
    j.b.publicar(ev.EstadosMensagens("t1", "20", ["5"], m.LIDA))
    assert ditas == ["Áudio reproduzido."]
    assert j.lista_msgs.itens[1].endswith("lida")


def test_telegram_observa_varias_e_offline_com_horario():
    from telezapp.provedores.telegram import ProvedorTelegram
    p = object.__new__(ProvedorTelegram)
    p.conta = types.SimpleNamespace(id="t1")
    publicados = []
    p.barramento = types.SimpleNamespace(publicar=publicados.append)
    p._observadas = {"10", "20"}
    p._varridas = {"30"}
    p.cliente = None

    def ev_usuario(**campos):
        base = dict(user_id=10, chat_id=None, typing=False, recording=False,
                    uploading=False, cancel=False, online=False,
                    last_seen=None, recently=False, within_weeks=False,
                    within_months=False)
        base.update(campos)
        return types.SimpleNamespace(**base)

    asyncio.run(p._ao_usuario(ev_usuario(typing=True)))
    asyncio.run(p._ao_usuario(ev_usuario(user_id=20, typing=True)))
    assert [e.conversa_id for e in publicados] == ["10", "20"]
    # fora das observadas, mas verificado: offline COM horario
    quando = types.SimpleNamespace(timestamp=lambda: 123.0)
    asyncio.run(p._ao_usuario(ev_usuario(user_id=30, last_seen=quando)))
    assert (publicados[-1].estado, publicados[-1].quando) == \
        ("offline", 123.0)
    p.parar_presenca("10")
    assert p._observadas == {"20"}


def test_whatsapp_observa_varias_e_grupo_mais_privada(monkeypatch):
    from telezapp.provedores import whatsapp as wm
    from telezapp.provedores.whatsapp import ProvedorWhatsApp
    monkeypatch.setattr(wm, "_jid_obj", lambda u, srv:
                        types.SimpleNamespace(User=u, Server=srv))
    p = object.__new__(ProvedorWhatsApp)
    p.conta = types.SimpleNamespace(id="w1")
    publicados = []
    p.barramento = types.SimpleNamespace(publicar=publicados.append)
    assinadas = []
    p.cliente = types.SimpleNamespace(
        subscribe_presence=lambda jid: assinadas.append(jid))
    p._conectada = True
    p._presenca_cids = set()
    p._observadas = {}
    p._membros_presenca = {}
    p._online_por_grupo = {}
    p._presenca_anotadas = {}
    p._varridas = {}
    p._presencas_recebidas = p._presencas_sem_par = 0
    p._presencas_tipos = {}
    p._lid_para_numero = {}
    p._disponivel = True
    p._varrendo = False
    p._janela_usada = False
    p._ficar_disponivel = lambda: None
    p._jid = lambda cid: types.SimpleNamespace(
        User=cid.split("@")[0], Server=cid.split("@")[1])
    p._formas_da_pessoa = lambda jid: ["%s@%s" % (jid.User, jid.Server)]
    ana = "5551988887777@s.whatsapp.net"
    bia = "5551955550002@s.whatsapp.net"
    p._assinar_presenca(ana)
    p._assinar_presenca(bia)
    assert p._presenca_cids == {ana, bia}
    assert len(assinadas) == 2
    # grupo aberto junto: membros e contagem por grupo, sem largar as duas
    grupo = "123@g.us"
    p._presenca_cids.add(grupo)
    p._membros_presenca[grupo] = {ana: ana, bia: bia}
    p._online_por_grupo[grupo] = set()
    de = types.SimpleNamespace(User="5551988887777",
                               Server="s.whatsapp.net")
    p._ao_presenca(None, types.SimpleNamespace(
        From=de, Unavailable=False, LastSeen=0))
    tipos = [(type(e).__name__, getattr(e, "conversa_id", ""),
              getattr(e, "online", getattr(e, "estado", "")))
             for e in publicados]
    assert ("OnlineDoGrupo", grupo, 1) in tipos
    assert ("Presenca", ana, "online") in tipos
    # fechar uma nao larga a outra nem o grupo
    p._largar_presenca(ana)
    assert p._presenca_cids == {bia, grupo}
    assert bia in p._observadas.values()
    # sem conexao guarda a intencao e assina ao reconectar
    p._conectada = False
    cid = "5551911112222@s.whatsapp.net"
    p._assinar_presenca(cid)
    assert cid in p._presenca_cids and len(assinadas) == 2
    p._conectada = True
    p._reassinar_presencas()
    assert len(assinadas) > 2


def test_linha_adiada_atualiza_sem_sair_da_lista(j, monkeypatch):
    # a linha em foco anuncia so o estado e mantem o texto velho; ao
    # mover a selecao, o texto novo entra apos o atraso curto, mesmo
    # com a lista em foco (antes ficava preso em "enviada")
    j._abrir_conversa(j.indice[("t1", "20")])
    minha = msg("3", "texto grande " * 10, minha=True, conversa="20")
    outra = msg("4", "oi", conversa="20")
    j.b.publicar(ev.MensagensCarregadas("t1", "20", [minha, outra]))
    j.lista_msgs.SetSelection(0)
    j.lista_msgs.SetFocus()
    ditas = _ditas(j)
    j.b.publicar(ev.EstadosMensagens("t1", "20", ["3"], m.LIDA))
    assert ditas == ["Mensagem lida."]
    assert "lida" not in j.lista_msgs.itens[0]
    agendado = []
    monkeypatch.setattr(jm.wx, "CallLater",
                        lambda ms, f, *a, **k: agendado.append(f))
    j.lista_msgs.SetSelection(1)
    j._ao_selecionar(None)
    assert "lida" not in j.lista_msgs.itens[0]   # ainda no atraso
    assert agendado
    agendado[0]()                                # o atraso venceu
    assert j.lista_msgs.itens[0].endswith("lida")
    assert not j._texto_adiado


def test_whatsapp_assina_presenca_nas_duas_formas(monkeypatch):
    from telezapp.provedores import whatsapp as wm
    monkeypatch.setattr(wm, "_jid_obj", lambda u, srv:
                        types.SimpleNamespace(User=u, Server=srv))
    # _jid converte telefone em LID; assinar so o LID pode nao trazer
    # resposta do servidor (log sem nenhuma linha de presenca)
    from telezapp.provedores.whatsapp import ProvedorWhatsApp
    p = object.__new__(ProvedorWhatsApp)
    p.conta = types.SimpleNamespace(id="w1")
    assinadas = []
    p.cliente = types.SimpleNamespace(
        subscribe_presence=lambda jid: assinadas.append(
            "%s@%s" % (jid.User, jid.Server)))
    p._conectada = True
    p._presenca_cids = set()
    p._observadas = {}
    p._membros_presenca = {}
    p._disponivel = True
    p._ficar_disponivel = lambda: None
    p._jid = lambda cid: types.SimpleNamespace(User="999888",
                                               Server="lid")
    p._formas_da_pessoa = lambda jid: ["999888@lid",
                                       "5551988887777@s.whatsapp.net"]
    cid = "5551988887777@s.whatsapp.net"
    p._assinar_presenca(cid)
    # telefone primeiro, LID depois: as duas assinadas
    assert assinadas == ["5551988887777@s.whatsapp.net", "999888@lid"]
    assert p._observadas == {"999888@lid": cid,
                             "5551988887777@s.whatsapp.net": cid}
