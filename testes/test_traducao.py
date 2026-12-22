# SPDX-License-Identifier: GPL-3.0-or-later
"""Traducao: o carregador, o catalogo do menu principal e as teclas de acesso."""
import collections
import os

import pytest

from ferramentas import textos_para_traduzir as textos
from telezapp.nucleo import traducao

IDIOMAS = [c for c, _ in traducao.IDIOMAS if c != traducao.PADRAO]


@pytest.fixture(autouse=True)
def _volta_ao_padrao():
    yield
    traducao.definir(traducao.PADRAO)


def test_padrao_nao_muda_o_texto():
    assert traducao.definir("pt-BR") == "pt-BR"
    assert traducao.tr("&Sair") == "&Sair"


def test_pt_pt_traduz_e_o_que_falta_fica_como_esta():
    assert traducao.definir("pt-PT") == "pt-PT"
    assert traducao.tr("Contatos") == "Contactos"
    assert traducao.tr("texto que nao existe") == "texto que nao existe"


def test_idioma_desconhecido_vira_o_padrao():
    assert traducao.definir("xx-XX") == "pt-BR"


def test_automatico_segue_o_windows(monkeypatch):
    monkeypatch.setattr(traducao, "idioma_do_windows", lambda: "pt-PT")
    assert traducao.definir("automatico") == "pt-PT"


def test_plural(tmp_path, monkeypatch):
    (tmp_path / "pt_PT.po").write_text(
        'msgid "%d conversa"\nmsgid_plural "%d conversas"\n'
        'msgstr[0] "%d conversation"\nmsgstr[1] "%d "\n"conversations"\n',
        encoding="utf-8")
    monkeypatch.setattr(traducao, "PASTA", str(tmp_path))
    traducao.definir("pt-PT")
    assert traducao.ntr("%d conversa", "%d conversas", 1) % 1 \
        == "1 conversation"
    assert traducao.ntr("%d conversa", "%d conversas", 2) % 2 \
        == "2 conversations"


@pytest.mark.parametrize("idioma", IDIOMAS)
def test_nada_sem_traducao(idioma):
    assert textos.faltando(idioma) == []


@pytest.mark.parametrize("idioma", IDIOMAS)
def test_marcadores_de_valor_iguais(idioma):
    catalogo = traducao.ler_po(os.path.join(
        traducao.PASTA, idioma.replace("-", "_") + ".po"))
    for original, traduzido in catalogo.items():
        if isinstance(original, str):
            assert original.count("%s") == traduzido.count("%s"), original


def _tecla(texto):
    i = texto.find("&")
    return texto[i + 1].lower() if i >= 0 else ""


@pytest.mark.parametrize("idioma", IDIOMAS)
def test_tecla_de_acesso_sem_repeticao_nova(idioma):
    """Em cada menu, a traducao nao repete mais teclas do que o original."""
    menus = collections.defaultdict(list)
    for menu, texto in textos.itens_do_menu():
        menus[menu].append(texto)
    traducao.definir(idioma)
    for menu, itens in menus.items():
        antes = collections.Counter(filter(None, map(_tecla, itens)))
        depois = collections.Counter(filter(None, (
            _tecla(traducao.tr(t)) for t in itens)))
        novas = {t: n for t, n in depois.items()
                 if n > 1 and n > antes.get(t, 0)}
        assert not novas, (menu, novas,
                           [traducao.tr(t) for t in itens])
