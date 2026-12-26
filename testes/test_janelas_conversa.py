# SPDX-License-Identifier: GPL-3.0-or-later
"""O registro das conversas abertas (etapa 1 da janela separada): uma
janela por conversa, pedir de novo traz para frente, fechar libera a
chave e o rascunho mora num lugar so."""
from telezapp.nucleo import janelas_conversa as jc

ANA = ("t1", "ana")
BETO = ("t1", "beto")
CAIO = ("w1", "caio")


def test_abrir_na_principal_e_consultar():
    r = jc.RegistroConversasAbertas()
    assert r.pedir_abertura(ANA) == jc.ABRIR
    assert r.aberta(ANA)
    assert r.onde(ANA) == jc.PRINCIPAL
    assert r.na_principal() == ANA
    assert r.separadas() == {}
    assert not r.aberta(BETO)
    assert r.onde(BETO) is None


def test_principal_mostra_uma_conversa_por_vez():
    r = jc.RegistroConversasAbertas()
    r.pedir_abertura(ANA)
    assert r.pedir_abertura(BETO) == jc.ABRIR
    assert not r.aberta(ANA)
    assert r.na_principal() == BETO
    assert r.chaves() == [BETO]


def test_pedir_a_mesma_conversa_traz_para_frente():
    r = jc.RegistroConversasAbertas()
    janela = object()
    assert r.pedir_abertura(ANA, janela) == jc.ABRIR
    assert r.pedir_abertura(ANA, janela) == jc.TRAZER_PARA_FRENTE
    # Enter na lista (destino principal) tambem so traz a separada
    assert r.pedir_abertura(ANA) == jc.TRAZER_PARA_FRENTE
    assert r.onde(ANA) is janela
    assert r.na_principal() is None


def test_pedir_separada_da_conversa_da_principal_move():
    r = jc.RegistroConversasAbertas()
    janela = object()
    r.pedir_abertura(ANA)
    r.guardar_rascunho(ANA, "texto pela metade")
    assert r.pedir_abertura(ANA, janela) == jc.MOVER
    assert r.onde(ANA) is janela
    assert r.na_principal() is None
    # o rascunho acompanha a conversa, num lugar so
    assert r.rascunho(ANA) == "texto pela metade"


def test_varias_separadas_ao_mesmo_tempo():
    r = jc.RegistroConversasAbertas()
    uma, outra = object(), object()
    r.pedir_abertura(ANA, uma)
    r.pedir_abertura(BETO, outra)
    r.pedir_abertura(CAIO)
    assert r.separadas() == {ANA: uma, BETO: outra}
    assert r.na_principal() == CAIO
    assert sorted(r.chaves()) == sorted([ANA, BETO, CAIO])


def test_janela_separada_mostra_uma_conversa_por_vez():
    r = jc.RegistroConversasAbertas()
    janela = object()
    r.pedir_abertura(ANA, janela)
    assert r.pedir_abertura(BETO, janela) == jc.ABRIR
    assert not r.aberta(ANA)
    assert r.onde(BETO) is janela


def test_fechar_libera_a_chave_e_mantem_o_rascunho():
    r = jc.RegistroConversasAbertas()
    janela = object()
    r.pedir_abertura(ANA, janela)
    r.guardar_rascunho(ANA, "oi")
    assert r.fechar(ANA) is janela
    assert not r.aberta(ANA)
    assert r.fechar(ANA) is None
    assert r.rascunho(ANA) == "oi"
    # liberada, pode abrir de novo em qualquer janela
    assert r.pedir_abertura(ANA) == jc.ABRIR


def test_fechar_destino_fecha_so_aquela_janela():
    r = jc.RegistroConversasAbertas()
    uma, outra = object(), object()
    r.pedir_abertura(ANA, uma)
    r.pedir_abertura(BETO, outra)
    r.pedir_abertura(CAIO)
    assert r.fechar_destino(uma) == ANA
    assert r.fechar_destino(uma) is None
    assert r.aberta(BETO) and r.aberta(CAIO)
    assert r.fechar_destino(jc.PRINCIPAL) == CAIO
    assert r.na_principal() is None


def test_rascunho_vazio_apaga_e_descartar_limpa():
    r = jc.RegistroConversasAbertas()
    assert r.rascunho(ANA) == ""
    r.guardar_rascunho(ANA, "rascunho")
    r.guardar_rascunho(ANA, "   ")
    assert r.rascunho(ANA) == ""
    r.guardar_rascunho(ANA, "outro")
    r.descartar_rascunho(ANA)
    assert r.rascunho(ANA) == ""
    assert r.rascunhos == {}
