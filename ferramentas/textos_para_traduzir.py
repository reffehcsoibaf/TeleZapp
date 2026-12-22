# SPDX-License-Identifier: GPL-3.0-or-later
"""Junta os textos que já passam pela tradução.

    python ferramentas\\textos_para_traduzir.py        lista o que falta

Entram: o que está dentro de tr("...") e o menu principal, que é traduzido
num lugar só (Janela._criar_menus). O teste testes/test_traducao.py usa a
mesma lista: texto novo no menu sem tradução faz o teste falhar.
"""
import ast
import io
import os
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)

from telezapp import config                                    # noqa: E402
from telezapp.nucleo import (aviso_de_nova, encaminhar, limpeza,  # noqa: E402
                             lista_conversas, lista_mensagens, modelos,
                             pacotes_de_som, privacidade_conta, traducao)
from telezapp.nucleo import configuracoes as conf              # noqa: E402
from telezapp.nucleo.ia import catalogo                        # noqa: E402

# opções cujo rótulo (ou escolhas) vira item do menu principal
ROTULOS_NO_MENU = ("falar_novas", "falar_novas_outras_conversas",
                   "falar_novas_fora_do_telezapp", "confirmar_envio",
                   "falar_reacoes")


def _arvore(*partes):
    with io.open(os.path.join(RAIZ, *partes), encoding="utf-8-sig") as f:
        return ast.parse(f.read())


def _texto(no):
    """O valor de um texto escrito direto, ou somado a chr(9) e atalho."""
    if isinstance(no, ast.Constant) and isinstance(no.value, str):
        return no.value
    if isinstance(no, ast.BinOp) and isinstance(no.op, ast.Add):
        return _texto(no.left)
    return None


def itens_do_menu():
    """[(nome do menu no código, texto sem o atalho)], na ordem do código."""
    criar = next(n for n in ast.walk(_arvore("telezapp", "interface",
                                             "janela.py"))
                 if isinstance(n, ast.FunctionDef) and n.name == "_criar_menus")
    saida = []

    def por(menu, texto):
        if texto:
            saida.append((menu, texto.partition("\t")[0]))

    for no in ast.walk(criar):
        if isinstance(no, ast.Call):
            nome = getattr(no.func, "id", getattr(no.func, "attr", ""))
            if nome == "item" and len(no.args) >= 3:
                por(no.args[0].id, _texto(no.args[2]))
            elif nome == "AppendSubMenu" and len(no.args) == 2:
                por(getattr(no.func.value, "id", "raiz"), _texto(no.args[1]))
        elif isinstance(no, ast.Assign):
            alvo = getattr(no.targets[0], "id", "")
            if alvo == "menus_da_barra":
                for par in no.value.elts:
                    por("raiz", _texto(par.elts[1]))
            elif alvo in ("categorias", "grupos"):
                for valor in no.value.values:
                    por(alvo, _texto(valor))
    for chave, rotulo in modelos.FILTROS_TIPO:
        por("m_tipos", rotulo)
    for chave, rotulo in lista_conversas.ITENS:
        por("m_lista", rotulo)
    for chave, rotulo in lista_mensagens.ITENS:
        por("m_lista_msg", rotulo)
    opcoes = {o.chave: o for o in config.OPCOES}
    for chave in ROTULOS_NO_MENU:
        por("m_exib", opcoes[chave].rotulo)
    for _valor, rotulo in opcoes["midias_baixar"].escolhas:
        por("m_baixar", rotulo)
    return saida


def textos_com_tr():
    achados = []
    for pasta, _, arquivos in os.walk(os.path.join(RAIZ, "telezapp")):
        for nome in arquivos:
            if not nome.endswith(".py"):
                continue
            for no in ast.walk(_arvore(pasta, nome)):
                if isinstance(no, ast.Call) and no.args \
                        and getattr(no.func, "id", "") in ("tr", "n_"):
                    texto = _texto(no.args[0])
                    if texto:
                        achados.append(texto)
    return achados


def textos_de_tabelas():
    """Tabelas de dados que as janelas traduzem na hora de mostrar."""
    saida = []
    for o in list(config.OPCOES) + [config.OPCAO_MODO_EXIBICAO]:
        saida += [o.rotulo, o.categoria, o.grupo, o.descricao]
        saida += [r for _, r in o.escolhas or () if isinstance(r, str)]
    saida += [config.CATEGORIA_EXPERIMENTAL, "Sons", "Atalhos",
              "Privacidade", "Avançado", conf.CATEGORIA_BUSCA]
    for lista in (lista_conversas, lista_mensagens, aviso_de_nova):
        saida += [r for _, r in lista.ITENS]
        saida += [r for _, r in getattr(lista, "ESCOLHAS_DIGITAR", ())]
        saida.append(getattr(lista, "ROTULO_SO_QUANDO_MUDA", ""))
    saida += [r for _, r in pacotes_de_som.eventos()]
    for campo in privacidade_conta.CAMPOS:
        saida += [campo.rotulo] + [r for _, r in campo.opcoes]
    saida += list(privacidade_conta.ROTULOS_TELEGRAM.values())
    saida += list(catalogo.NOMES_DE_TAREFA.values())
    saida += [r for _, r in encaminhar.MODOS]
    saida += [r for r, _ in limpeza.GRUPOS_TIPOS]
    return [t for t in saida if t]


def plurais():
    """[(singular, plural)] de ntr(...) e de _plural(n, um, varios)."""
    achados = []
    for pasta, _, arquivos in os.walk(os.path.join(RAIZ, "telezapp")):
        for nome in arquivos:
            if not nome.endswith(".py"):
                continue
            for no in ast.walk(_arvore(pasta, nome)):
                if not isinstance(no, ast.Call):
                    continue
                chamada = getattr(no.func, "id", getattr(no.func, "attr", ""))
                inicio = {"ntr": 0, "_plural": 1}.get(chamada)
                if inicio is None or len(no.args) < inicio + 2:
                    continue
                par = tuple(_texto(a) for a in no.args[inicio:inicio + 2])
                if all(par):
                    achados.append(par)
    return list(dict.fromkeys(achados))


def todos():
    """Sem repetição, na ordem em que aparecem."""
    return list(dict.fromkeys([t for _, t in itens_do_menu()]
                              + textos_com_tr() + textos_de_tabelas()
                              + plurais()))


def faltando(idioma):
    catalogo = traducao.ler_po(os.path.join(
        traducao.PASTA, idioma.replace("-", "_") + ".po"))
    return [t for t in todos() if t not in catalogo]


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    for codigo, _nome in traducao.IDIOMAS:
        if codigo == traducao.PADRAO:
            continue
        caminho = os.path.join(traducao.PASTA,
                               codigo.replace("-", "_") + ".po")
        resto = faltando(codigo) if os.path.exists(caminho) else todos()
        print("%s: %d sem tradução" % (codigo, len(resto)))
        for texto in resto:
            print("  " + repr(texto))
