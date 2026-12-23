# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Fábio Scheffer Moraes
"""Teclas de atalho: o texto de cada combinacao ("Ctrl+Shift+E"), o registro
das funcoes que aceitam atalho e a deteccao de conflitos. Sem wx, para testar
em qualquer sistema.

Uma combinacao e escrita sempre na forma canonica: modificadores na ordem
Ctrl, Alt, Shift, Windows e depois a tecla ("Ctrl+Alt+Shift+F5"). A tecla
Windows so vale nos atalhos globais."""
import re
from dataclasses import dataclass
from telezapp.nucleo.teclas_windows import DO_WINDOWS
from telezapp.nucleo.traducao import n_, tr

MODIFICADORES = ("Ctrl", "Alt", "Shift", "Windows")

# as funcoes com atalho global (vale em qualquer programa): so elas aceitam a
# tecla Windows, porque o menu do programa nao aceita
GLOBAIS = ("mostrar_janela", "atender_global", "recusar_global",
           "atender_gravar_global", "ler_conversa_anterior",
           "ler_conversa_seguinte", "ler_mensagem_anterior",
           "ler_mensagem_seguinte", "ler_primeira_mensagem",
           "ler_ultima_mensagem", "reproduzir_midia_global")

TECLAS_NOMEADAS = ("Up", "Down", "Left", "Right", "Home", "End", "PgUp",
                   "PgDn", "Insert", "Delete", "Space", "Enter", "Esc", "Tab",
                   "Backspace")
SIMBOLOS = ",.;/\\'[]-=`"
TECLAS_F = tuple("F%d" % n for n in range(1, 13))

_APELIDOS = {"control": "Ctrl", "ctrl": "Ctrl", "alt": "Alt",
             "shift": "Shift", "win": "Windows", "windows": "Windows", "pageup": "PgUp", "pgup": "PgUp",
             "pagedown": "PgDn", "pgdn": "PgDn", "del": "Delete",
             "ins": "Insert", "return": "Enter", "escape": "Esc",
             "esc": "Esc", "bksp": "Backspace", "back": "Backspace",
             "space": "Space", "tab": "Tab", "enter": "Enter"}

# o que o proprio programa ou o Windows ja usam: nao pode ser atalho
_RESERVADAS = {
    "Enter": n_("Enter envia a mensagem e abre os itens"),
    "Esc": n_("Esc volta e fecha"),
    "Tab": n_("Tab navega entre os controles"),
    "Space": n_("Espaço marca e aperta botões"),
    "Shift+Enter": n_("Shift Enter quebra a linha"),
    "Alt+Enter": n_("Alt Enter mostra os detalhes da mensagem"),
    "Alt+F4": n_("Alt F4 fecha janelas no Windows"),
    "Alt+Tab": n_("Alt Tab troca de programa no Windows"),
    "F10": n_("F10 abre o menu"),
    "Shift+F10": n_("Shift F10 abre o menu de contexto"),
    "Ctrl+A": n_("Control A seleciona tudo no texto"),
    "Ctrl+C": n_("Control C copia"),
    "Ctrl+V": n_("Control V cola"),
    "Ctrl+X": n_("Control X recorta"),
    "Ctrl+Z": n_("Control Z desfaz"),
    "Ctrl+Y": n_("Control Y refaz"),
    "Ctrl+Alt+Delete": n_("Control Alt Delete é do Windows"),
    "Ctrl+Esc": n_("Control Esc abre o menu Iniciar"),
    "Alt+Esc": n_("Alt Esc troca de programa no Windows"),
    "Alt+Space": n_("Alt Espaço abre o menu da janela"),
    "Delete": n_("Delete apaga"),
    "Backspace": n_("Backspace apaga"),
}


def normalizar(texto):
    """A combinacao na forma canonica, ou None se nao for uma combinacao."""
    if not isinstance(texto, str) or not texto.strip():
        return None
    partes = [p.strip() for p in re.split(r"\s*\+\s*", texto.strip())]
    mods, tecla = set(), None
    for p in partes:
        if not p:
            return None
        nome = _APELIDOS.get(p.lower(), p)
        if nome in MODIFICADORES:
            mods.add(nome)
            continue
        if tecla is not None:
            return None
        tecla = nome
    if tecla is None:
        return None
    if len(tecla) == 1 and tecla.isalpha():
        tecla = tecla.upper()
    elif len(tecla) == 1 and (tecla.isdigit() or tecla in SIMBOLOS):
        pass
    elif tecla.upper() in TECLAS_F:
        tecla = tecla.upper()
    else:
        achada = next((t for t in TECLAS_NOMEADAS
                       if t.lower() == tecla.lower()), None)
        if achada is None:
            return None
        tecla = achada
    return "+".join([m for m in MODIFICADORES if m in mods] + [tecla])


def partes(canon):
    """(ctrl, alt, shift, tecla) de uma combinacao canonica."""
    p = canon.split("+")
    tecla = p[-1]
    return "Ctrl" in p[:-1], "Alt" in p[:-1], "Shift" in p[:-1], tecla


def tem_windows(canon):
    """A combinacao usa a tecla Windows?"""
    return "Windows" in canon.split("+")[:-1]


def montar(ctrl, alt, shift, tecla, windows=False):
    """A combinacao canonica de modificadores e uma tecla ja nomeada."""
    return normalizar("+".join(
        [m for m, a in zip(MODIFICADORES, (ctrl, alt, shift, windows))
         if a] + [tecla]))


def teclas_do_windows():
    """["Alt+Windows+B: liga ou desliga o HDR", ...] para mostrar na tela."""
    return ["%s: %s" % (exibir(c), tr(uso)) for c, uso in DO_WINDOWS.items()]


def problema(canon, global_=False):
    """Por que a combinacao nao serve de atalho, ou "" se serve. `global_`: e
    para um atalho que vale em qualquer programa."""
    if canon is None:
        return tr("Essa combinação de teclas não é válida.")
    if canon in _RESERVADAS:
        return "%s." % tr(_RESERVADAS[canon])
    ctrl, alt, shift, tecla = partes(canon)
    if tem_windows(canon):
        if not global_:
            return tr("A tecla Windows só vale nos atalhos que funcionam em "
                      "qualquer programa.")
        if canon in DO_WINDOWS:
            return tr("O Windows já usa essa combinação: %s.") % tr(
                DO_WINDOWS[canon])
        return ""
    if tecla in TECLAS_F:
        return ""
    if not (ctrl or alt):
        return (tr("Use Control ou Alt junto com a tecla (ou uma tecla de F1 a "
                "F12), para não atrapalhar quem digita."))
    return ""


@dataclass
class Acao:
    chave: str
    rotulo: str
    categoria: str
    padrao: str = ""        # combinacao canonica, "" = sem atalho


def limpar_rotulo(rotulo):
    """O rotulo do menu sem a letra de acesso (&) e sem o atalho."""
    return rotulo.split("\t")[0].replace("&&", "\0").replace("&", "").replace(
        "\0", "&").strip()


class Registro:
    """As funcoes que aceitam atalho, os padroes e o que a pessoa mudou.
    `personalizados` guarda so o que difere do padrao: {chave: combinacao},
    com "" para uma funcao que ficou sem atalho."""

    def __init__(self, personalizados=None):
        self.acoes = {}
        self.personalizados = {}
        self.definir_personalizados(personalizados or {})

    def definir_personalizados(self, dados):
        self.personalizados = {}
        for chave, valor in dict(dados).items():
            canon = "" if valor == "" else normalizar(valor)
            if canon is not None:
                self.personalizados[chave] = canon

    def registrar(self, chave, rotulo, categoria, padrao=""):
        self.acoes[chave] = Acao(chave, limpar_rotulo(rotulo), categoria,
                                 normalizar(padrao) or "")

    # ------------------------------------------------------------ consulta
    def efetivo(self, chave, personalizados=None):
        """A combinacao em uso (""= sem atalho)."""
        pers = self.personalizados if personalizados is None \
            else personalizados
        if chave in pers:
            return pers[chave]
        return self.acoes[chave].padrao if chave in self.acoes else ""

    def todos(self, personalizados=None):
        """[(Acao, combinacao em uso)] na ordem do registro."""
        return [(a, self.efetivo(a.chave, personalizados))
                for a in self.acoes.values()]

    def categorias(self):
        """Categorias das funcoes registradas, na ordem do registro, sem
        repetir (para a caixa de filtro da janela de Atalhos)."""
        vistas = []
        for acao in self.acoes.values():
            if acao.categoria not in vistas:
                vistas.append(acao.categoria)
        return vistas

    def dono(self, canon, ignorar=None, personalizados=None):
        """A Acao que ja usa a combinacao, ou None."""
        if not canon:
            return None
        for a, em_uso in self.todos(personalizados):
            if a.chave != ignorar and em_uso == canon:
                return a
        return None

    # ---------------------------------------------------------- alteracoes
    def com_atalho(self, chave, canon, personalizados=None):
        """Copia dos personalizados com `chave` usando `canon` (""= sem
        atalho). Voltar ao padrao tira a entrada."""
        pers = dict(self.personalizados if personalizados is None
                    else personalizados)
        if canon == self.acoes[chave].padrao:
            pers.pop(chave, None)
        else:
            pers[chave] = canon
        return pers

    def trocando(self, chave, canon, personalizados=None):
        """Como `com_atalho`, mas tirando a combinacao de quem a usava."""
        pers = dict(self.personalizados if personalizados is None
                    else personalizados)
        outro = self.dono(canon, ignorar=chave, personalizados=pers)
        if outro is not None:
            pers = self.com_atalho(outro.chave, "", pers)
        return self.com_atalho(chave, canon, pers)

    def buscar(self, texto, personalizados=None):
        """Funcoes cujo nome, categoria ou atalho tem todas as palavras."""
        palavras = _sem_acento(texto).split()
        achadas = []
        for a, canon in self.todos(personalizados):
            alvo = _sem_acento(" ".join((a.rotulo, a.categoria, canon,
                                         canon.replace("+", " "))))
            if all(p in alvo for p in palavras):
                achadas.append((a, canon))
        return achadas


def lista_dos_atalhos(registro):
    """[(chave, "Categoria: Funcao: Tecla")] dos atalhos em uso agora (os de
    fabrica e os mudados pela pessoa), so de quem tem tecla."""
    return [(acao.chave, "%s: %s: %s" % (acao.categoria, acao.rotulo,
                                          exibir(canon)))
            for acao, canon in registro.todos() if canon]


def texto_dos_atalhos(registro):
    """Os atalhos em uso agora (os de fabrica e os mudados pela pessoa),
    por categoria, so de quem tem tecla: "Categoria" e, abaixo, "Funcao:
    Tecla"."""
    por_categoria = {}
    for acao, canon in registro.todos():
        if canon:
            por_categoria.setdefault(acao.categoria, []).append(
                "%s: %s" % (acao.rotulo, exibir(canon)))
    blocos = ["%s\n%s\n" % (cat.upper(), "\n".join(linhas))
              for cat, linhas in por_categoria.items()]
    return "\n".join(blocos)


def _sem_acento(texto):
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", texto.lower())
                   if unicodedata.category(c) != "Mn")


# como cada tecla aparece e e falada em portugues (a combinacao guardada e a
# forma canonica, em ingles, que o wx entende)
NOMES_DAS_TECLAS = {
    "Up": n_("Seta para cima"), "Down": n_("Seta para baixo"),
    "Left": n_("Seta para a esquerda"), "Right": n_("Seta para a direita"),
    "PgUp": "Page Up", "PgDn": "Page Down", "Space": n_("Espaço"),
    "Esc": "Esc", "Backspace": "Backspace", "Delete": "Delete",
    "Insert": "Insert", ",": n_("vírgula"), ".": n_("ponto"), ";": n_("ponto e vírgula"),
    "/": n_("barra"), "\\": n_("barra invertida"), "-": n_("menos"), "=": n_("igual"),
    "`": n_("crase"), "'": n_("apóstrofo"), "[": n_("abre colchete"),
    "]": n_("fecha colchete")}
SIMBOLOS_NA_TELA = {",": ",", ".": ".", ";": ";", "/": "/", "\\": "\\",
                    "-": "-", "=": "=", "`": "`", "'": "'", "[": "[",
                    "]": "]"}


def exibir(canon):
    """A combinacao como aparece na tela: "Ctrl+Shift+Seta para a esquerda".
    Simbolos ficam como sao ("Ctrl+,")."""
    if not canon:
        return ""
    partes_ = canon.split("+")
    return "+".join(
        SIMBOLOS_NA_TELA.get(p, tr(NOMES_DAS_TECLAS.get(p, p)))
        for p in partes_)


# teclas cujo nome em portugues o wx nao entende depois do Tab do menu: o
# nome vai entre parenteses, no fim do texto do item
NOMES_FORA_DO_ACELERADOR = ("Up", "Down", "Left", "Right", "Space")


# As teclas de edicao do Windows num campo de texto: mover e selecionar por
# letra, palavra, linha e texto, apagar palavra, copiar, colar. Num campo
# editavel elas valem como no Windows, mesmo que um atalho do TeleZapp use a
# mesma combinacao (pedido do responsavel: Control Shift setas tocavam o
# controle do audio em vez de selecionar palavras).
TECLAS_DE_EDICAO = frozenset(
    [normalizar("+".join(m + [t]))
     for t in ("Left", "Right", "Up", "Down", "Home", "End")
     for m in ([], ["Shift"], ["Ctrl"], ["Ctrl", "Shift"])] +
    [normalizar(c) for c in (
        "PgUp", "PgDn", "Shift+PgUp", "Shift+PgDn", "Ctrl+Backspace",
        "Ctrl+Delete", "Shift+Delete", "Shift+Insert", "Ctrl+Insert",
        "Ctrl+A", "Ctrl+C", "Ctrl+V", "Ctrl+X", "Ctrl+Z", "Ctrl+Y")])


def e_de_edicao(canon):
    """True se a combinacao e uma tecla de edicao do Windows."""
    return normalizar(canon or "") in TECLAS_DE_EDICAO


def no_fim_do_texto(canon):
    """True se o nome da combinacao nao pode ir depois do Tab do menu."""
    return bool(canon) and canon.split("+")[-1] in NOMES_FORA_DO_ACELERADOR


def texto_falado(canon):
    """Como o leitor de tela deve dizer a combinacao."""
    if not canon:
        return "sem atalho"
    nomes = dict(NOMES_DAS_TECLAS, Ctrl="Control")
    return " ".join(nomes.get(p, p) for p in canon.split("+"))
