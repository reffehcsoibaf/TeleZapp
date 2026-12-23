# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Fábio Scheffer Moraes
"""Gera telezapp/nucleo/emojis_cldr_pt.py: as palavras-chave em portugues do
Brasil de cada emoji (sinonimos e termos equivalentes), tiradas do CLDR do
Unicode (common/annotations/pt.xml e common/annotationsDerived/pt.xml).

Uso (baixa os dois arquivos do GitHub do CLDR):
    venv/Scripts/python ferramentas/gerar_emojis_cldr.py
Ou com arquivos ja baixados:
    venv/Scripts/python ferramentas/gerar_emojis_cldr.py pt.xml derivado.xml

Com --pt-PT (depois do de cima) gera emojis_cldr_pt_PT.py, com o que muda em
Portugal: os nomes (inclusive os de tom de pele) e as palavras a mais, dos
arquivos pt_PT.xml do CLDR (baixados, ou dados na linha de comando).

Com --es ou --en gera emojis_cldr_es.py ou emojis_cldr_en.py, as
palavras-chave em espanhol ou em ingles (os nomes vem do pacote `emoji`),
dos arquivos es.xml/en.xml do CLDR.

O CLDR e distribuido sob a Unicode License v3 (SPDX Unicode-3.0); o aviso
fica no cabecalho do arquivo gerado. So entram os emojis completos que a
busca mostra (os de tom de pele usam as palavras do emoji sem tom)."""
import os
import re
import sys
import unicodedata
import urllib.request
import xml.etree.ElementTree as ET

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SAIDA = os.path.join(RAIZ, "telezapp", "nucleo", "emojis_cldr_pt.py")
BASE = "https://raw.githubusercontent.com/unicode-org/cldr/main/common/"
FONTES = (BASE + "annotations/pt.xml", BASE + "annotationsDerived/pt.xml")
TONS = tuple(chr(c) for c in range(0x1F3FB, 0x1F400))
VARIACAO = chr(0xFE0F)


def chave(simbolo):
    return simbolo.replace(VARIACAO, "")


def ler(origem):
    if origem.startswith("http"):
        with urllib.request.urlopen(origem, timeout=60) as r:
            dados = r.read()
    else:
        with open(origem, "rb") as f:
            dados = f.read()
    return ET.fromstring(dados)


def palavras(texto):
    """As palavras de uma anotacao ("chorando de rir | rosto"), minusculas, sem
    pontuacao, sem repetir."""
    achadas = []
    for pedaco in re.split(r"[|:;,/()\u2013-]", texto):
        for w in pedaco.lower().split():
            w = w.strip("?!.'\"")
            if w and w not in achadas:
                achadas.append(w)
    return achadas


CABECALHO_PT_PT = '''# SPDX-License-Identifier: GPL-3.0-or-later
"""Nomes e palavras-chave dos emojis em portugues de Portugal, so o que difere
do portugues do Brasil. GERADO por ferramentas/gerar_emojis_cldr.py --pt-PT a
partir do CLDR do Unicode; nao edite a mao.

Dados do Unicode CLDR (common/annotations/pt_PT.xml e
common/annotationsDerived/pt_PT.xml).
Copyright (c) 1991-2026 Unicode, Inc. Distribuido sob a Unicode License v3
(SPDX-License-Identifier: Unicode-3.0), em https://www.unicode.org/license.txt
"""
'''


def tabela(nome, dados):
    linhas = ["    %r: %r," % (cp, dados[cp])
              for cp in sorted(dados, key=lambda c: [ord(x) for x in c])]
    return "%s = {\n%s\n}\n" % (nome, "\n".join(linhas))


def gerar_pt_pt(argv):
    import emoji
    sys.path.insert(0, RAIZ)
    from telezapp.nucleo.emojis_cldr_pt import PALAVRAS as do_brasil
    nomes_br = {}
    for simbolo, d in emoji.EMOJI_DATA.items():
        if d["status"] == emoji.STATUS["fully_qualified"]:
            nome = (emoji.demojize(simbolo, language="pt")
                    .strip(":").replace("_", " "))
            nomes_br.setdefault(chave(simbolo), nome)
    nomes, extras = {}, {}
    for origem in argv or [f.replace("/pt.xml", "/pt_PT.xml") for f in FONTES]:
        for no in ler(origem).iter("annotation"):
            cp = chave(no.get("cp") or "")
            texto = (no.text or "").strip()
            if cp not in nomes_br or not texto or "↑" in texto:
                continue        # "↑↑↑": herda o do Brasil
            if no.get("type") == "tts":
                if texto.lower() != nomes_br[cp].lower():
                    nomes[cp] = texto
            elif not any(c in TONS for c in cp):
                ja = set(do_brasil.get(cp, "").split())
                junto = extras.setdefault(cp, [])
                junto += [w for w in palavras(texto)
                          if w not in ja and w not in junto]
    extras = {cp: " ".join(w) for cp, w in extras.items() if w}
    saida = SAIDA.replace(".py", "_PT.py")
    with open(saida, "w", encoding="utf-8", newline="\n") as f:
        f.write(CABECALHO_PT_PT + tabela("NOMES", nomes)
                + tabela("PALAVRAS", extras))
    print("nomes:", len(nomes), "| emojis com palavras a mais:", len(extras),
          "| arquivo:", round(os.path.getsize(saida) / 1024), "KB")


# --es/--en: codigo -> nome do idioma no cabecalho do arquivo gerado
IDIOMAS = {"es": "espanhol", "en": "ingles"}


def main(argv):
    import emoji
    if argv[:1] == ["--pt-PT"]:
        return gerar_pt_pt(argv[1:])
    idioma = "pt"
    if argv[:1] and argv[0].lstrip("-") in IDIOMAS:
        idioma = argv[0].lstrip("-")
        argv = argv[1:]
    validos = {chave(k) for k, v in emoji.EMOJI_DATA.items()
               if v["status"] == emoji.STATUS["fully_qualified"]
               and not any(c in TONS for c in k)}
    fontes = argv or [f.replace("/pt.xml", "/%s.xml" % idioma)
                      for f in FONTES]
    dados = {}
    for origem in fontes:
        for nó in ler(origem).iter("annotation"):
            cp = chave(nó.get("cp") or "")
            if cp not in validos:
                continue
            junto = dados.setdefault(cp, [])
            for w in palavras(nó.text or ""):
                if w not in junto:
                    junto.append(w)
    linhas = []
    for cp in sorted(dados, key=lambda c: [ord(x) for x in c]):
        linhas.append("    %r: %r," % (cp, " ".join(dados[cp])))
    nome = IDIOMAS.get(idioma, "portugues (Brasil)")
    comando = ("ferramentas/gerar_emojis_cldr.py"
               + ("" if idioma == "pt" else " --" + idioma))
    cabecalho = '''# SPDX-License-Identifier: GPL-3.0-or-later
"""Palavras-chave em %s de cada emoji, para a busca: sinonimos
e termos equivalentes. GERADO por %s a partir
do CLDR do Unicode; nao edite a mao.

Dados do Unicode CLDR (common/annotations/%s.xml e
common/annotationsDerived/%s.xml).''' % (nome, comando, idioma, idioma)
    cabecalho += '''
Copyright (c) 1991-2026 Unicode, Inc. Distribuido sob a Unicode License v3
(SPDX-License-Identifier: Unicode-3.0), em https://www.unicode.org/license.txt
"""
# emoji (sem o seletor de variacao U+FE0F) -> palavras-chave
PALAVRAS = {
'''
    saida = SAIDA.replace("_pt.py", "_%s.py" % idioma)
    with open(saida, "w", encoding="utf-8", newline="\n") as f:
        f.write(cabecalho + "\n".join(linhas) + "\n}\n")
    print("emojis com palavras:", len(dados), "de", len(validos),
          "| arquivo:", round(os.path.getsize(saida) / 1024), "KB")


if __name__ == "__main__":
    main(sys.argv[1:])
