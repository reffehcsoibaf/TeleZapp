# SPDX-License-Identifier: GPL-3.0-or-later
"""Ler conversas e mensagens por atalhos globais, sem abrir a janela."""
import pytest

from testes import wx_falso
# antes de importar a janela: o test_janela poe o wx simulado no lugar
from testes.test_janela import AGORA, conv, j, msg  # noqa: F401  (j e fixture)
from telezapp.interface import leitura_global
from telezapp.nucleo import eventos as ev


@pytest.fixture
def fora(j):  # noqa: F811
    """A janela em segundo plano; `ditas` guarda o que foi falado."""
    j.IsActive = lambda: False
    j.ditas = []
    j.fala.falar = lambda t, **k: j.ditas.append(t)
    return j


def tecla(j, chave):  # noqa: F811
    class Evt:
        def GetId(self):
            return j._ids_globais[chave]
    j._ao_atalho_global(Evt())


def chegam(j):  # noqa: F811
    j.b.publicar(ev.MensagensCarregadas("t1", "10", [
        msg("1", "antiga"), msg("2", "minha", minha=True),
        msg("3", "nova 1"), msg("4", "nova 2")]))


def lidas(j):  # noqa: F811
    return [p for p in j.contas.p.pedidos if p[0] == "lida"]


def test_nascem_sem_tecla_e_registram_quando_escolhidas(j):  # noqa: F811
    registros = {}
    j.RegisterHotKey = lambda id_, mods, t: registros.update(
        {id_: (mods, t)}) or True
    j.UnregisterHotKey = lambda id_: None
    j._registrar_atalho_global()
    assert registros == {}
    assert [j.atalhos.efetivo(c) for c in leitura_global.CHAVES] == [""] * len(leitura_global.CHAVES)
    j._aplicar_opcao("atalhos", {"ler_conversa_seguinte": "Ctrl+Alt+G"})
    assert list(registros) == [j._ids_globais["ler_conversa_seguinte"]]


def test_passar_pelas_conversas_nao_abre_nem_marca(fora):
    fora.lista_conv.SetSelection(0)
    tecla(fora, "ler_conversa_seguinte")
    tecla(fora, "ler_conversa_seguinte")
    tecla(fora, "ler_conversa_anterior")
    tecla(fora, "ler_conversa_anterior")
    assert fora.ditas == ["Bruno, Telegram", "Fim. Bruno, Telegram",
                          "Ana, Telegram, 2 não lidas",
                          "Início. Ana, Telegram, 2 não lidas"]
    assert fora.atual is None and lidas(fora) == []


def test_primeira_tecla_de_mensagem_abre_no_marcador_sem_mover_o_foco(fora):
    fora.lista_conv.SetSelection(0)
    foco = wx_falso._foco[0]
    tecla(fora, "ler_mensagem_seguinte")
    assert fora.atual == ("t1", "10") and lidas(fora) == [("lida", "10")]
    assert fora.ditas == []                  # espera o servico entregar
    chegam(fora)
    assert fora.ditas[-1] == \
        "Ana. Início das mensagens não lidas: 2 mensagens"
    assert wx_falso._foco[0] is foco
    tecla(fora, "ler_mensagem_seguinte")
    assert "nova 1" in fora.ditas[-1]
    tecla(fora, "ler_ultima_mensagem")
    assert "nova 2" in fora.ditas[-1]
    tecla(fora, "ler_mensagem_seguinte")
    assert fora.ditas[-1].startswith("Fim. ")
    tecla(fora, "ler_primeira_mensagem")
    assert "antiga" in fora.ditas[-1]
    assert lidas(fora) == [("lida", "10")]
    assert wx_falso._foco[0] is foco


def test_anterior_na_primeira_traz_as_mais_antigas(fora):
    fora.lista_conv.SetSelection(0)
    tecla(fora, "ler_mensagem_seguinte")
    chegam(fora)
    tecla(fora, "ler_primeira_mensagem")
    tecla(fora, "ler_mensagem_anterior")
    assert any(p[0] == "antigas" for p in fora.contas.p.pedidos)


def test_trocar_de_conversa_guarda_o_rascunho(fora):
    fora.lista_conv.SetSelection(1)
    fora._abrir_selecionada_na_lista()
    fora.caixa.SetValue("texto pela metade")
    fora.lista_conv.SetSelection(1)
    tecla(fora, "ler_conversa_anterior")
    tecla(fora, "ler_mensagem_seguinte")
    assert fora.atual == ("t1", "10")
    assert fora.rascunhos[("t1", "20")] == "texto pela metade"
    assert fora.caixa.GetValue() == ""


def test_com_resposta_em_andamento_nao_troca(fora):
    fora.lista_conv.SetSelection(1)
    fora._abrir_selecionada_na_lista()
    fora.resposta_a = "qualquer"
    tecla(fora, "ler_conversa_anterior")
    tecla(fora, "ler_mensagem_seguinte")
    assert fora.atual == ("t1", "20") and "andamento" in fora.ditas[-1]


def test_trancada_fica_de_fora_mesmo_liberada(fora):
    trancada = conv("30", "Carla", data=AGORA - 5)
    trancada.trancada = True
    fora.trancadas_liberadas = True
    fora.b.publicar(ev.ConversasAtualizadas("t1", [
        trancada, conv("10", "Ana", data=AGORA - 10)]))
    fora.filtro_tipo = "trancadas"
    fora._aplicar_filtros(falar=False)
    assert ("t1", "30") in fora._chaves_conv
    fora.ditas.clear()
    tecla(fora, "ler_conversa_seguinte")
    assert fora.ditas == ["Nenhuma conversa na lista."]
    fora.atual = ("t1", "30")
    tecla(fora, "ler_ultima_mensagem")
    assert fora.ditas[-1] == "Nenhuma conversa escolhida."


def test_com_a_janela_na_frente_o_leitor_ja_le_a_lista(fora):
    fora.IsActive = lambda: True
    fora.lista_conv.SetFocus()
    fora.lista_conv.SetSelection(0)
    tecla(fora, "ler_conversa_seguinte")
    assert fora.ditas == [] and fora.lista_conv.GetSelection() == 1
    tecla(fora, "ler_conversa_seguinte")             # na borda nada muda
    assert fora.ditas == ["Fim. Bruno, Telegram"]


def test_reproduzir_toca_o_audio_escolhido_sem_janela(fora):
    abertas = []
    fora._abrir_midia = lambda abrir=True, x=None: abertas.append(x.id)
    fora.lista_conv.SetSelection(0)
    tecla(fora, "reproduzir_midia_global")       # primeiro so abre a conversa
    chegam(fora)
    assert fora.atual == ("t1", "10") and abertas == []
    tecla(fora, "ler_ultima_mensagem")
    tecla(fora, "reproduzir_midia_global")
    assert abertas == [] and "não tem áudio nem vídeo" in fora.ditas[-1]
    audio = msg("5", "")
    audio.tipo = leitura_global.m.VOZ
    fora._mensagem_selecionada = lambda: audio
    tecla(fora, "reproduzir_midia_global")
    assert abertas == ["5"] and fora._tocar_ao_fundo == audio.chave
