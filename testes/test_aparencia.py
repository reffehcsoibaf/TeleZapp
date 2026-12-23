# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Fábio Scheffer Moraes
"""Modo de exibicao e tamanho da letra."""
from telezapp import config
from telezapp.nucleo import aparencia as ap


def test_modo_visual_disponivel_e_opcao_aparece():
    # decisao do responsavel (21/12/2026): o visual saiu do esconderijo
    assert ap.MODO_VISUAL_DISPONIVEL is True
    assert ap.modo("visual", leitor_ligado=True) == ap.VISUAL
    assert ap.modo("leitor", leitor_ligado=False) == ap.LEITOR
    chaves = [o.chave for o in config.OPCOES]
    assert "modo_exibicao" in chaves and "tamanho_letra" in chaves
    # o aviso de que a lista visual nao e lida por leitor de tela
    assert "não é lida por leitor de tela" in \
        config.OPCAO_MODO_EXIBICAO.descricao


def test_fala_da_selecao_so_no_visual():
    assert ap.fala_da_selecao(ap.VISUAL, "oi") == "oi"
    assert ap.fala_da_selecao(ap.VISUAL, "  oi  ") == "oi"
    assert ap.fala_da_selecao(ap.VISUAL, "") == ""
    assert ap.fala_da_selecao(ap.VISUAL, None) == ""
    # no modo leitor quem fala e o leitor de tela: nada de fala propria
    assert ap.fala_da_selecao(ap.LEITOR, "oi") == ""


def test_modo_automatico_segue_o_leitor_de_tela(monkeypatch):
    monkeypatch.setattr(ap, "MODO_VISUAL_DISPONIVEL", True)
    assert ap.modo("automatico", leitor_ligado=True) == ap.LEITOR
    assert ap.modo("automatico", leitor_ligado=False) == ap.VISUAL
    assert ap.modo("qualquer", leitor_ligado=True) == ap.LEITOR


def test_modo_escolhido_vale_com_ou_sem_leitor(monkeypatch):
    monkeypatch.setattr(ap, "MODO_VISUAL_DISPONIVEL", True)
    assert ap.modo("leitor", leitor_ligado=False) == ap.LEITOR
    assert ap.modo("visual", leitor_ligado=True) == ap.VISUAL


def test_tamanho_da_letra_e_limitado():
    assert ap.tamanho_da_letra(9, 100) == 9
    assert ap.tamanho_da_letra(9, 150) == 13.5
    assert ap.tamanho_da_letra(9, 50) == 9          # nunca menor que o normal
    assert ap.tamanho_da_letra(9, "x") == 9
    assert ap.tamanho_da_letra(10, 900) == 30


def test_quebra_entre_palavras_e_corta_palavra_longa():
    medir = len                       # 1 pixel por letra
    assert ap.quebrar_linhas("um dois tres", 7, medir) == ["um dois", "tres"]
    assert ap.quebrar_linhas("abcdefghij", 4, medir) == ["abcd", "efgh", "ij"]
    assert ap.quebrar_linhas("a\nb", 10, medir) == ["a", "b"]
    assert ap.quebrar_linhas("", 10, medir) == [""]


def test_rotulo_do_dia():
    import time
    agora = time.mktime((2026, 11, 3, 15, 0, 0, 0, 0, -1))
    assert ap.rotulo_do_dia(agora - 3600, agora) == "Hoje"
    assert ap.rotulo_do_dia(agora - 86400, agora) == "Ontem"
    assert ap.rotulo_do_dia(agora - 3 * 86400, agora) == "31/10/2026"
    assert ap.rotulo_do_dia(0, agora) == ""


def test_opcoes_na_aparencia():
    chaves = {o.chave: o for o in config.OPCOES}
    assert config.OPCAO_MODO_EXIBICAO.categoria == "Interface"
    assert config.OPCAO_MODO_EXIBICAO.padrao == "automatico"
    assert chaves["tamanho_letra"].categoria == "Interface"
    assert chaves["tamanho_letra"].padrao == 100
    assert [v for v, _ in chaves["tamanho_letra"].escolhas][0] == 100


def test_aviso_na_barra_so_no_visual():
    import time
    agora = time.mktime((2026, 12, 21, 17, 30, 0, 0, 0, -1))
    # no visual, o aviso falado aparece na barra, com a hora
    assert ap.aviso_na_barra(ap.VISUAL, "Fulano ficou online.",
                             agora=agora) == "17:30 Fulano ficou online."
    # espacos e quebras viram uma linha so
    assert ap.aviso_na_barra(ap.VISUAL, "a\n  b", agora=agora) == "17:30 a b"
    # no modo leitor nada muda na tela
    assert ap.aviso_na_barra(ap.LEITOR, "Fulano ficou online.",
                             agora=agora) == ""
    # fala de selecao (aviso=False) nao vai para a barra nem no visual
    assert ap.aviso_na_barra(ap.VISUAL, "mensagem selecionada",
                             aviso=False, agora=agora) == ""
    assert ap.aviso_na_barra(ap.VISUAL, "", agora=agora) == ""
    assert ap.aviso_na_barra(ap.VISUAL, None, agora=agora) == ""
    # texto longo e cortado: a barra e uma linha so
    longo = ap.aviso_na_barra(ap.VISUAL, "x" * 500, agora=agora)
    assert len(longo) <= 210 and longo.endswith("\u2026")


def test_tema_claro_e_o_padrao_e_nao_pede_nada_ao_wx():
    opcao = next(o for o in config.OPCOES if o.chave == "tema")
    assert opcao.padrao == "claro" and opcao.reabrir
    assert [v for v, _ in opcao.escolhas] == ["claro", "escuro", "windows"]
    assert ap.aplicar_tema(None, "claro") is False
    assert ap.aplicar_tema(None, "outro") is False


def test_tema_escuro_e_do_windows_pedem_a_aparencia_certa():
    class App:
        class Appearance:
            Dark, System = "Dark", "System"

        class AppearanceResult:
            Ok, Failure = 1, 0

        def __init__(self, resposta=1):
            self.pedidos, self.resposta = [], resposta

        def SetAppearance(self, qual):
            self.pedidos.append(qual)
            return self.resposta

    app = App()
    assert ap.aplicar_tema(app, "escuro") and ap.aplicar_tema(app, "windows")
    assert app.pedidos == ["Dark", "System"]
    assert ap.aplicar_tema(App(resposta=0), "escuro") is False
