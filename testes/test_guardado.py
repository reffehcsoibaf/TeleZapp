# SPDX-License-Identifier: GPL-3.0-or-later
"""Frases gravadas no banco, traduzidas na hora de mostrar, e emojis em
português de Portugal."""
import pytest

from telezapp.nucleo import chamadas, emojis, guardado, traducao
from telezapp.nucleo import modelos as m


@pytest.fixture
def portugal():
    traducao.definir("pt-PT")
    try:
        yield
    finally:
        traducao.definir("pt-BR")


def _msg(tipo, texto):
    return m.Mensagem("c", "1", "i", autor="Ana", data=0, tipo=tipo,
                      texto=texto)


def test_em_pt_br_nada_muda():
    texto = "contato: Ana"
    assert guardado.traduzir(m.OUTRO, texto) is texto


@pytest.mark.parametrize("antes, depois", [
    ("contato: Ana, +55 1", "contacto: Ana, +55 1"),
    ("contato", "contacto"),
    ("2 contatos: Ana, Bia", "2 contactos: Ana, Bia"),
    ("enquete: Vamos?", "sondagem: Vamos?"),
    ("Chamada de voz recebida, tocando", "Chamada de voz recebida, a tocar"),
    ("Chamada de vídeo atendida em outro aparelho, durou 2 minutos",
     "Chamada de vídeo atendida noutro aparelho, durou 2 minutos"),
    ("Chamada de voz perdida", "Chamada de voz perdida"),
    ("texto qualquer sobre contato: e celular",
     "texto qualquer sobre contato: e celular"),
])
def test_frases_de_outro(portugal, antes, depois):
    assert m.conteudo(_msg(m.OUTRO, antes)) == depois


def test_toda_linha_de_chamada_e_reconhecida(portugal):
    fases = ("tocando", "em_andamento_fora", "em_andamento", "perdida",
             "recusada", "atendida_aqui", "atendida", "outra")
    traducao.definir("pt-BR")
    textos = [chamadas.texto_na_conversa(v, f, 70)
              for v in (True, False) for f in fases]
    textos += [chamadas.texto_do_registro(False, r, 5, t)
               for r in list(chamadas._RESULTADOS_DO_REGISTRO) + ["CONNECTED"]
               for t in ("REGULAR", "SCHEDULED_CALL", "VOICE_CHAT")]
    for texto in textos:
        assert guardado._chamada(texto) is not None, texto


@pytest.mark.parametrize("antes, depois", [
    ("Você saiu do grupo.", "Saiu do grupo."),
    ("Você entrou no grupo por um convite.",
     "Entrou no grupo por um convite."),
    ("Você adicionou Bia ao grupo.", "Adicionou Bia ao grupo."),
    ("Ana removeu Bia do grupo.", "Ana removeu Bia do grupo."),
])
def test_avisos_do_grupo(portugal, antes, depois):
    assert m.conteudo(_msg(m.AVISO_MEMBROS, antes)) == depois


def test_o_que_a_pessoa_escreveu_nao_muda(portugal):
    for tipo in (m.TEXTO, m.FOTO):
        assert guardado.traduzir(tipo, "contato: Ana") == "contato: Ana"
    assert m.texto_para_ler(_msg(m.TEXTO, "enquete: oi")) == "enquete: oi"


def test_emojis_trocam_com_o_idioma(portugal):
    assert emojis.nome_de("🚌") == "autocarro"
    assert "🚌" in [e.simbolo for e in emojis.buscar("autocarro")]
    assert "🚌" in [e.simbolo for e in emojis.buscar("onibus")]
    traducao.definir("pt-BR")
    assert emojis.nome_de("🚌") == "ônibus"
