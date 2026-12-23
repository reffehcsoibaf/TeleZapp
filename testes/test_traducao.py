# SPDX-License-Identifier: GPL-3.0-or-later
"""Traducao: o carregador, o catalogo do menu principal e as teclas de acesso."""
import ast
import collections
import os
import re

import pytest

from ferramentas import textos_para_traduzir as textos
from telezapp import config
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


def test_espanhol_e_ingles_traduzem():
    assert traducao.definir("es") == "es"
    assert traducao.tr("Configurações") == "Configuración"
    assert traducao.tr("Conversas") == "Chats"
    assert traducao.definir("en-US") == "en-US"
    assert traducao.tr("Configurações") == "Settings"
    assert traducao.tr("Conversas") == "Chats"


def test_idioma_do_windows_por_codigo():
    do_codigo = traducao._do_codigo_do_windows
    assert do_codigo(0x0816) == "pt-PT"    # português de Portugal
    assert do_codigo(0x0416) == "pt-BR"    # português do Brasil
    assert do_codigo(0x0C0A) == "es"       # espanhol (Espanha)
    assert do_codigo(0x080A) == "es"       # espanhol (México)
    assert do_codigo(0x0409) == "en-US"    # inglês (Estados Unidos)
    assert do_codigo(0x0809) == "en-US"    # inglês (Reino Unido)
    assert do_codigo(0x040C) == "pt-BR"    # francês: cai no padrão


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


def test_nenhuma_palavra_solta_dentro_de_frase_traduzida():
    """tr("Você %s administrador.") % ("é" if ...) sai em português em qualquer
    idioma e prende a ordem das palavras: a frase inteira é que se traduz."""
    liberadas = {"tr", "ntr", "n_", "_plural", "_quantas", "strftime", "get",
                 "getattr", "join", "strip"}
    nomes = {"WhatsApp", "Telegram", "whatsapp"}

    def nome(f):
        return getattr(f, "id", getattr(f, "attr", ""))

    def soltas(no):
        if isinstance(no, ast.Call) and nome(no.func) in liberadas:
            return []
        if isinstance(no, ast.Constant):
            texto = no.value
            return [texto] if isinstance(texto, str) and texto not in nomes \
                and re.search(r"[^\W\d_]{2}", texto) else []
        if isinstance(no, ast.Compare):
            return []
        if isinstance(no, ast.IfExp):
            return soltas(no.body) + soltas(no.orelse)
        if isinstance(no, ast.Subscript):
            return soltas(no.value)
        return [x for f in ast.iter_child_nodes(no) for x in soltas(f)]

    achadas = []
    raiz = os.path.dirname(traducao.PASTA)
    for pasta, _, arquivos in os.walk(raiz):
        for arquivo in arquivos:
            # saude_dados monta com %(nome)s; uso tem unidades e o codec
            if not arquivo.endswith(".py") or arquivo in ("saude_dados.py",
                                                          "uso.py"):
                continue
            with open(os.path.join(pasta, arquivo), encoding="utf-8-sig") as f:
                arvore = ast.parse(f.read())
            for no in ast.walk(arvore):
                if isinstance(no, ast.BinOp) and isinstance(no.op, ast.Mod) \
                        and isinstance(no.left, ast.Call) \
                        and nome(no.left.func) in ("tr", "ntr"):
                    achadas += [(arquivo, no.lineno, x)
                                for x in soltas(no.right) if x != " (%d)"]
    assert not achadas


def test_ia_e_corretor_seguem_o_idioma_do_programa(tmp_path, monkeypatch):
    caminho = tmp_path / "config.json"
    cfg = config.Config(str(caminho))
    assert cfg.get("idioma") == cfg.get("ortografia_idioma") == "programa"
    monkeypatch.setattr(traducao, "_idioma", "pt-PT")
    assert traducao.do_programa(cfg.get("idioma")) == "pt-PT"
    assert traducao.do_programa("en-US") == "en-US"
    # o pt-BR que era padrão de fábrica passa a seguir o programa
    caminho.write_text('{"idioma": "pt-BR", "ortografia_idioma": "es-ES"}',
                       encoding="utf-8")
    cfg = config.Config(str(caminho))
    assert cfg.get("idioma") == "programa"
    assert cfg.get("ortografia_idioma") == "es-ES"
    # e quem escolhe pt-BR depois fica com ele
    cfg.set("idioma", "pt-BR")
    assert config.Config(str(caminho)).get("idioma") == "pt-BR"
