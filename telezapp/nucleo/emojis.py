# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Fábio Scheffer Moraes
"""Emojis para reagir e para escrever: a lista completa, com nomes no
idioma do programa, e a busca por palavras. Os dados vem do pacote `emoji`;
o resto do programa so enxerga `Emoji`.

A lista traz uma linha por emoji, sem as variantes de tom de pele; cada emoji
que tem variantes forma uma "familia" (o sem tom, depois do claro ao escuro)
pela qual as setas da janela passam (`passo_de_tom`).

A busca acha pelo nome, por apelidos, por sinonimos escritos a mao
(SINONIMOS, em portugues) e pelas palavras-chave do CLDR do Unicode no
idioma do programa (emojis_cldr_<idioma>.py, gerados por
ferramentas/gerar_emojis_cldr.py): quem digita
"gargalhada", "kkk" ou "aniversario" acha o emoji mesmo que o nome nao diga
isso. O que casa com o nome vem antes do que casa so pelas palavras-chave."""
import unicodedata
from dataclasses import dataclass

from telezapp.nucleo import traducao

# Os mais usados para reagir, na ordem do WhatsApp
RAPIDOS = ("👍", "❤️", "😂", "😮", "😢", "🙏")

def rapidos(guardados=None):
    """Os emojis das reacoes rapidas, na ordem da pessoa. `guardados` e o que
    esta na configuracao: vazio (ou estragado), os originais."""
    if not isinstance(guardados, (list, tuple)):
        return RAPIDOS
    bons = tuple(dict.fromkeys(
        e for e in guardados if isinstance(e, str) and e.strip()))
    return bons or RAPIDOS


def normalizar_rapidos(valor):
    """O que guardar: [] quando e a lista original."""
    lista = rapidos(valor)
    return [] if lista == RAPIDOS else list(lista)


# Palavras que as pessoas digitam e que nao estao nos nomes oficiais
SINONIMOS = {
    "👍": "joinha curtir curti gostei ok positivo",
    "👎": "negativo nao gostei",
    "❤️": "amor curti gostei",
    "😂": "rindo risada rir kkk haha engracado",
    "🤣": "rindo risada gargalhada kkk",
    "😢": "chorando triste",
    "😭": "chorando choro",
    "🙏": "obrigado obrigada por favor orando reza agradecer",
    "😮": "surpreso surpresa uau",
    "😡": "bravo raiva irritado",
    "🎉": "parabens festa comemorar",
    "🔥": "fogo incrivel",
    "👏": "aplausos palmas parabens",
    "😍": "apaixonado amei",
    "🥰": "apaixonado carinho",
    "😊": "feliz sorrindo sorriso",
    "👋": "tchau oi ola",
    "🤝": "acordo aperto de mao",
    "🥹": "emocionado saudade",
    "😔": "saudade desanimado",
    "🫂": "abraco saudade consolo",
    "🥺": "implorando fofo pidao",
    "🤗": "abraco carinho",
    "💪": "forca academia musculo",
    "🎂": "aniversario bolo parabens",
}


@dataclass(frozen=True)
class Emoji:
    simbolo: str
    nome: str          # no idioma do programa, para ler e para a busca
    busca: str         # tudo o que acha este emoji, sem acento
    palavras: tuple = ()           # as palavras de `busca`, sem repetir
    palavras_nome: tuple = ()      # so as do nome no idioma do programa
    palavras_base: tuple = ()      # nome, ingles, apelidos e sinonimos a mao


_lista = None
_idioma_da_lista = None
_cldr = {}          # idioma do pacote emoji -> palavras-chave do CLDR
_familias = {}      # emoji sem tom (e sem variacao) -> (o emoji, claro ... escuro)
_TONS = tuple(chr(c) for c in range(0x1F3FB, 0x1F400))


def _sem_acento(texto):
    return "".join(c for c in unicodedata.normalize("NFD", texto.lower())
                   if unicodedata.category(c) != "Mn")


def _nome(codigo):
    return (codigo or "").strip(":").replace("_", " ")


# idioma do programa -> idioma dos nomes no pacote `emoji` e do arquivo
# de palavras-chave do CLDR (emojis_cldr_<este>.py)
_IDIOMA_DO_PACOTE = {"pt-BR": "pt", "pt-PT": "pt", "es": "es", "en-US": "en"}


def _palavras_do_cldr(simbolo, idioma):
    """As palavras-chave do CLDR para o emoji, no idioma (vazio se o arquivo
    gerado nao estiver ou nao o conhece)."""
    if idioma not in _cldr:
        try:
            modulo = __import__("telezapp.nucleo.emojis_cldr_" + idioma,
                                fromlist=["PALAVRAS"])
            _cldr[idioma] = modulo.PALAVRAS
        except ImportError:
            _cldr[idioma] = {}
    return _cldr[idioma].get(simbolo.replace(chr(0xFE0F), ""), "")


def _de_portugal():
    """(nomes, palavras a mais) dos emojis em portugues de Portugal; vazios
    nos outros idiomas."""
    if traducao.atual() == "pt-PT":
        try:
            from telezapp.nucleo import emojis_cldr_pt_PT as pt
            return pt.NOMES, pt.PALAVRAS
        except ImportError:
            pass
    return {}, {}


def _tom_de_pele(simbolo):
    return any(c in _TONS for c in simbolo)


def _chave_da_familia(simbolo):
    """O emoji sem os tons de pele e sem o seletor de variacao: junta o
    emoji e as suas variantes numa familia so."""
    return "".join(c for c in simbolo if c not in _TONS and c != chr(0xFE0F))


def _posto_do_tom(simbolo):
    return tuple(_TONS.index(c) for c in simbolo if c in _TONS)


def todos():
    """Todos os emojis completos, sem as variantes de tom de pele, na ordem
    do Unicode (que agrupa por assunto)."""
    global _lista, _idioma_da_lista
    if _lista is None or _idioma_da_lista != traducao.atual():
        _idioma_da_lista = traducao.atual()
        _familias.clear()
        nomes_pt, palavras_pt = _de_portugal()
        idioma = _IDIOMA_DO_PACOTE.get(traducao.atual(), "pt")
        import emoji
        emoji.demojize("😂", language=idioma)      # carrega os nomes
        lista = []
        variantes = {}
        for simbolo, dados in emoji.EMOJI_DATA.items():
            if dados.get("status") != emoji.STATUS["fully_qualified"]:
                continue
            nome = (_nome(dados.get(idioma)) or _nome(dados.get("en"))
                    or _nome(dados.get("pt")))
            sem_variacao = simbolo.replace(chr(0xFE0F), "")
            nome_br, nome = nome, nomes_pt.get(sem_variacao, nome)
            if _tom_de_pele(simbolo):
                variantes.setdefault(_chave_da_familia(simbolo), []).append(
                    (_posto_do_tom(simbolo), Emoji(simbolo, nome, "")))
                continue
            ingles = _nome(dados.get("en"))
            apelidos = " ".join(_nome(a) for a in dados.get("alias", []))
            base = _sem_acento(" ".join((
                nome, nome_br if nome_br != nome else "", ingles, apelidos,
                SINONIMOS.get(simbolo, "") if idioma == "pt" else "")))
            busca = _sem_acento(" ".join((
                base, _palavras_do_cldr(simbolo, idioma),
                palavras_pt.get(sem_variacao, ""))))
            lista.append(Emoji(
                simbolo, nome, busca,
                tuple(dict.fromkeys(busca.split())),
                tuple(dict.fromkeys(_sem_acento(nome).split())),
                tuple(dict.fromkeys(base.split()))))
        for e in lista:
            chave = _chave_da_familia(e.simbolo)
            outros = sorted(variantes.get(chave, []),
                            key=lambda par: (par[0], par[1].simbolo))
            if outros:
                _familias[chave] = (e,) + tuple(v for _, v in outros)
        _lista = lista
    return _lista


def passo_de_tom(simbolo, delta):
    """O proximo (delta 1) ou o anterior (-1) tom de pele do emoji, dando a
    volta pela familia (o emoji sem tom, depois do claro ao escuro); None se
    ele nao tem variantes. Devolve um `Emoji` (com o nome)."""
    todos()
    familia = _familias.get(_chave_da_familia(simbolo))
    if not familia:
        return None
    for i, e in enumerate(familia):
        if e.simbolo == simbolo:
            return familia[(i + delta) % len(familia)]
    return None


def separar(texto):
    """Os emojis de um texto formado so por emojis, um a um."""
    import emoji
    return [a["emoji"] for a in emoji.emoji_list(texto or "")]


def nome_de(simbolo):
    """O nome no idioma do programa, para falar ("polegar para cima"); o
    proprio emoji se nao o conhecemos."""
    sem_variacao = simbolo.replace("️", "")
    for e in todos():
        if e.simbolo == simbolo or e.simbolo.replace("️", "") == \
                sem_variacao:
            return e.nome
    for e in _familias.get(_chave_da_familia(simbolo)) or ():
        if e.simbolo == simbolo:
            return e.nome      # uma variante de tom de pele
    return simbolo


def _abre(palavra, digitada):
    """A palavra do emoji comeca pelo que foi digitado (ou pelo singular dele:
    "risadas" acha "risada")."""
    return palavra.startswith(digitada) or (
        len(digitada) > 3 and digitada.endswith("s")
        and palavra.startswith(digitada[:-1]))


def _casa(palavras_do_emoji, digitadas):
    # cada palavra digitada abre alguma palavra do emoji ("bolo" nao acha
    # "simbolo")
    return all(any(_abre(w, p) for w in palavras_do_emoji)
               for p in digitadas)


_grupos = None      # chave do emoji (sem FE0F) -> (categoria, posicao)


def categorias():
    """[(chave, nome)] das categorias, na ordem do Unicode."""
    from telezapp.nucleo import emojis_grupos
    return list(emojis_grupos.GRUPOS)


def _mapa_de_grupos():
    global _grupos
    if _grupos is None:
        from telezapp.nucleo import emojis_grupos
        _grupos = {}
        for chave, simbolos in emojis_grupos.EMOJIS.items():
            for pos, s in enumerate(simbolos.split()):
                _grupos[s] = (chave, pos)
    return _grupos


def categoria_de(simbolo):
    """A chave da categoria do emoji (ou None se o Unicode ainda nao o
    classificou)."""
    achado = _mapa_de_grupos().get(simbolo.replace("️", ""))
    return achado[0] if achado else None


def da_categoria(categoria):
    """Os emojis da categoria, na ordem do Unicode."""
    mapa = _mapa_de_grupos()
    achados = [(mapa[e.simbolo.replace("️", "")][1], e)
               for e in todos()
               if mapa.get(e.simbolo.replace("️", ""),
                           (None,))[0] == categoria]
    return [e for _, e in sorted(achados, key=lambda par: par[0])]


def buscar(texto, limite=300, categoria=None):
    """Os emojis cujo nome, apelido, sinonimo ou palavra-chave tem todas as
    palavras digitadas (sem diferenca de acento ou maiusculas). Sem texto,
    todos. Primeiro vem quem tem as palavras digitadas inteiras (uma busca
    por "oi" acha antes o "oi" que o "oito"); depois, quem casa com o nome,
    com apelidos e sinonimos e, por ultimo, so com as palavras-chave do CLDR;
    dentro de cada grupo, a ordem do Unicode. `categoria`: so os emojis
    dela (sem texto, todos os dela, na ordem do Unicode)."""
    digitadas = _sem_acento(texto or "").split()
    base = da_categoria(categoria) if categoria else todos()
    if not digitadas:
        return base[:limite] if limite else base
    inteiras = set(digitadas)
    achados = [((0 if inteiras <= set(e.palavras) else 1,
                 0 if _casa(e.palavras_nome, digitadas)
                 else 1 if _casa(e.palavras_base, digitadas) else 2), e)
               for e in base if _casa(e.palavras, digitadas)]
    achados.sort(key=lambda par: par[0])        # estavel: mantem a ordem
    achados = [e for _, e in achados]
    return achados[:limite] if limite else achados
