# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Fábio Scheffer Moraes
"""Importar para uma conversa o historico que o proprio WhatsApp exporta
(.txt ou .zip). Sem wx.

Nada do que ja esta guardado e alterado: entram so as mensagens que faltam,
com id comecando por `m.PREFIXO_IMPORTADA` (o TeleZapp nunca o manda ao
servico), e cada importacao pode ser desfeita inteira."""
import hashlib
import logging
import os
import re
import shutil
import time
import unicodedata
import zipfile
from dataclasses import dataclass, field

from telezapp.midia import armazem
from telezapp.nucleo import modelos as m
from telezapp.nucleo.traducao import n_

COPIA_ANTES = "antes-da-importacao.db"
MAX_TEXTO = 200 * 1024 * 1024       # o .txt dentro do .zip
FOLGA_DE_DISCO = 100 * 1024 * 1024

_INVISIVEIS = "\u200e\u200f\u202a\u202b\u202c\u2066\u2067\u2068\u2069\ufeff"
_DATA = r"(\d{1,2}[./-]\d{1,2}[./-]\d{2,4}),?\s+"
_HORA = r"(\d{1,2}:\d{2}(?::\d{2})?(?:\s*[APap]\.?\s?[Mm]\.?)?)"
_INICIO = "^[%s]*" % _INVISIVEIS
# iPhone: [12/05/2024, 14:30:05] Ana: oi      Android: 12/05/2024 14:30 - Ana: oi
_FORMATOS = (re.compile(_INICIO + r"\[" + _DATA + _HORA + r"\]\s+(.*)$"),
             re.compile(_INICIO + _DATA + _HORA + r"\s+[-\u2013]\s+(.*)$"))
_REMETENTE = re.compile(r"^([^:]+?):\s(.*)$")
_ANEXO = re.compile(
    r"<\s*(?:attached|anexado|adjunto)\s*:\s*([^>]+)>|"
    r"^[%s]*([^<>\"\n]+?\.[a-zA-Z0-9]{2,5})\s*\((?:file attached|arquivo "
    r"anexado|ficheiro anexado|archivo adjunto)\)" % _INVISIVEIS,
    re.IGNORECASE | re.MULTILINE)
# exportacao "sem midia" e o que o arquivo descreve so por palavras
_OMITIDA = re.compile(
    r"^<?\s*(?:media omitted|m[ií]dia oculta|ficheiro n[ãa]o revelado|"
    r"multimedia omitido|arquivo de m[ií]dia oculto|"
    r"(?:image|video|audio|sticker|document|gif|contact card) omitted|"
    r"(?:imagem|v[ií]deo|[áa]udio|figurinha|documento|gif|cart[ãa]o do contato)"
    r" (?:ocultad[oa]|omitid[oa]))\s*>?$", re.IGNORECASE)
_ESPECIAL = re.compile(
    r"^(?:(?:enquete|sondagem|poll|encuesta):|(?:localização|location|"
    r"ubicación)\b.*https?://|(?:mensagem apagada|você apagou esta mensagem|"
    r"essa mensagem foi apagada|this message was deleted|you deleted this "
    r"message)\.?$)", re.IGNORECASE)

_TIPOS = {".jpg": m.FOTO, ".jpeg": m.FOTO, ".png": m.FOTO, ".gif": m.VIDEO,
          ".mp4": m.VIDEO, ".mov": m.VIDEO, ".3gp": m.VIDEO, ".opus": m.VOZ,
          ".ogg": m.AUDIO, ".mp3": m.AUDIO, ".m4a": m.AUDIO, ".wav": m.AUDIO,
          ".aac": m.AUDIO, ".webp": m.FIGURINHA}
_FAMILIA = {m.FOTO: "imagem", m.VIDEO: "video", m.VOZ: "audio",
            m.AUDIO: "audio", m.FIGURINHA: "figurinha",
            m.DOCUMENTO: "documento"}

ERROS = {
    "formato": n_("O arquivo não parece uma conversa exportada pelo "
                  "WhatsApp."),
    "danificado": n_("O arquivo .zip está danificado."),
    "leitura": n_("Não consegui ler o arquivo."),
    "espaco": n_("Falta espaço no disco para importar esta conversa."),
}

log = logging.getLogger("telezapp.importar")


class ErroImportacao(Exception):
    def __init__(self, codigo):
        super().__init__(codigo)
        self.codigo = codigo


class ArquivoAusente(OSError):
    """A origem nao tem o arquivo que a mensagem cita."""


@dataclass
class Linha:
    data: float
    remetente: str
    corpo: str


@dataclass
class Exportacao:
    caminho: str
    linhas: list
    nomes: list                 # quem escreveu, pela ordem em que aparece
    anexos: dict = field(default_factory=dict)  # nome minusculo -> (membro, n)


@dataclass
class Plano:
    novas: list = field(default_factory=list)       # [Mensagem]
    arquivos: list = field(default_factory=list)    # [(Mensagem, nome)]
    repetidas: int = 0
    bytes: int = 0


# ------------------------------------------------------------------ leitura
def _limpar(texto):
    return "".join(c for c in texto if c not in _INVISIVEIS).strip()


def _dia_primeiro(datas):
    for data in datas:
        a, b, _ = (int(p) for p in re.split(r"[./-]", data))
        if a > 12:
            return True
        if b > 12:
            return False
    return True


def _momento(data, hora, dia_primeiro):
    a, b, ano = (int(p) for p in re.split(r"[./-]", data))
    if ano < 100:
        ano += 2000
    dia, mes = (a, b) if dia_primeiro else (b, a)
    hora = re.sub(r"[.\s]", "", hora).upper()
    periodo = hora[-2:] if hora.endswith(("AM", "PM")) else ""
    partes = [int(p) for p in (hora[:-2] if periodo else hora).split(":")]
    h = partes[0]
    if periodo:
        h = h % 12 + (12 if periodo == "PM" else 0)
    segundo = partes[2] if len(partes) > 2 else 0
    try:
        return time.mktime((ano, mes, dia, h, partes[1], segundo, 0, 0, -1))
    except (ValueError, OverflowError):
        return 0.0


def _ler_texto(caminho):
    """(texto, anexos) do .txt ou do .zip."""
    anexos = {}
    try:
        if not caminho.lower().endswith(".zip"):
            with open(caminho, encoding="utf-8-sig", errors="replace") as f:
                return f.read(), _anexos_na_pasta(os.path.dirname(caminho))
        with zipfile.ZipFile(caminho) as z:
            conversa = None
            for info in z.infolist():
                nome = os.path.basename(info.filename.replace("\\", "/"))
                if info.is_dir() or not nome:
                    continue
                anexos[nome.lower()] = (info.filename, info.file_size)
                if nome.lower() == "_chat.txt" or (
                        conversa is None and nome.lower().endswith(".txt")):
                    conversa = info
            if conversa is None or conversa.file_size > MAX_TEXTO:
                raise ErroImportacao("formato")
            return z.read(conversa).decode("utf-8-sig", "replace"), anexos
    except zipfile.BadZipFile:
        raise ErroImportacao("danificado")
    except OSError:
        raise ErroImportacao("leitura")


def _anexos_na_pasta(pasta):
    """Arquivos ao lado do .txt (quem descompactou antes)."""
    try:
        with os.scandir(pasta or ".") as itens:
            return {e.name.lower(): (e.path, e.stat().st_size)
                    for e in itens if e.is_file()}
    except OSError:
        return {}


def ler(caminho):
    """A conversa exportada; ErroImportacao se nao for uma."""
    texto, anexos = _ler_texto(caminho)
    brutas = []             # [data, hora, resto]
    ignorando = False
    for linha in texto.splitlines():
        achou = _FORMATOS[0].match(linha) or _FORMATOS[1].match(linha)
        if achou:
            com_nome = _REMETENTE.match(achou.group(3))
            # sem "Nome: " e um aviso do WhatsApp (entrou, saiu, cifra)
            ignorando = com_nome is None
            if com_nome:
                brutas.append([achou.group(1), achou.group(2),
                               _limpar(com_nome.group(1)),
                               com_nome.group(2)])
        elif brutas and not ignorando:
            brutas[-1][3] += "\n" + linha
    if not brutas:
        raise ErroImportacao("formato")
    dia_primeiro = _dia_primeiro(b[0] for b in brutas)
    linhas, nomes = [], {}
    for data, hora, remetente, corpo in brutas:
        quando = _momento(data, hora, dia_primeiro)
        if quando <= 0:
            continue
        linhas.append(Linha(quando, remetente, _limpar(corpo)))
        nomes[remetente] = True
    if not linhas:
        raise ErroImportacao("formato")
    return Exportacao(caminho, linhas, list(nomes), anexos)


# -------------------------------------------------------------- comparacao
def _comparavel(texto):
    """O texto sem o que muda entre o guardado e o exportado: acentuacao
    composta, espacos, marcas de formatacao e o nome ou numero das mencoes."""
    texto = unicodedata.normalize("NFC", _limpar(texto or ""))
    texto = re.sub(r"<[^<>]*(?:editada|edited)[^<>]*>", "", texto,
                   flags=re.IGNORECASE)
    texto = re.sub(r"@\S+", "@", texto)
    texto = re.sub(r"[*_~`]", "", texto)
    return " ".join(texto.split())


def _partes(linha):
    """(tipo, texto, nome do anexo, so_descricao). `so_descricao`: a linha
    conta que havia algo (midia oculta, enquete, apagada) sem traze-lo."""
    corpo = linha.corpo
    anexo = _ANEXO.search(corpo)
    if anexo:
        nome = os.path.basename(_limpar(anexo.group(1) or anexo.group(2)))
        legenda = _limpar(corpo[:anexo.start()] + corpo[anexo.end():])
        ext = os.path.splitext(nome)[1].lower()
        tipo = _TIPOS.get(ext, m.DOCUMENTO)
        # "PTT-...opus" e voz gravada; outro .opus e um arquivo de audio
        if ext == ".opus" and not re.search(r"PTT|AUDIO", nome.upper()):
            tipo = m.AUDIO
        return tipo, legenda, nome, False
    so_descricao = bool(_OMITIDA.match(corpo) or _ESPECIAL.match(corpo))
    return m.TEXTO, corpo, "", so_descricao


def _id(linha, vez):
    base = "%d|%s|%s|%d" % (linha.data, linha.remetente, linha.corpo, vez)
    return m.PREFIXO_IMPORTADA + hashlib.sha1(
        base.encode("utf-8")).hexdigest()[:24]


def planejar(exportacao, conv, meu_nome, existentes):
    """O que falta na conversa. Cada mensagem guardada cobre no maximo uma
    linha do arquivo: primeiro pelo conteudo igual, depois, para o que o
    arquivo so descreve ou traz como anexo, por qualquer midia da mesma
    hora e do mesmo lado."""
    existentes = [x for x in existentes
                  if x.tipo not in (m.AGUARDANDO, m.AVISO_MEMBROS)]
    por_minuto = {}
    for x in existentes:
        por_minuto.setdefault((bool(x.minha), int(x.data // 60)), []).append(x)
    ids = {x.id for x in existentes}
    usadas = set()

    def procurar(minha, data, serve, folga):
        minuto = int(data // 60)
        for d in (0,) + ((-1, 1) if folga else ()):
            for x in por_minuto.get((minha, minuto + d), ()):
                if x.id not in usadas and serve(x):
                    usadas.add(x.id)
                    return x
        return None

    entradas, vezes = [], {}
    for linha in exportacao.linhas:
        chave = (linha.data, linha.remetente, linha.corpo)
        vezes[chave] = vezes.get(chave, 0) + 1
        ident = _id(linha, vezes[chave])
        minha = bool(meu_nome) and linha.remetente == meu_nome
        entradas.append((linha, ident, minha, _partes(linha)))

    achadas = {}
    for n, (linha, ident, minha, partes) in enumerate(entradas):
        tipo, texto, _, so_descricao = partes
        if ident in ids:
            usadas.add(ident)
            achadas[n] = next(x for x in existentes if x.id == ident)
        elif tipo == m.TEXTO and not so_descricao:
            alvo = _comparavel(texto)
            x = procurar(minha, linha.data, lambda x: x.tipo == m.TEXTO and
                         _comparavel(x.texto) == alvo, True)
            if x is not None:
                achadas[n] = x
    for n, (linha, ident, minha, partes) in enumerate(entradas):
        tipo, _, nome, so_descricao = partes
        if n in achadas:
            continue
        if nome:
            familia = _FAMILIA.get(tipo)
            x = procurar(minha, linha.data,
                         lambda x: _FAMILIA.get(x.tipo) == familia, False)
        elif so_descricao:
            x = procurar(minha, linha.data, lambda x: x.tipo != m.TEXTO
                         or bool(m.extras_de(x)["apagada"]), False)
        else:
            continue
        if x is not None:
            achadas[n] = x

    plano = Plano()
    no_minuto = {}
    for n, (linha, ident, minha, partes) in enumerate(entradas):
        tipo, texto, nome, _ = partes
        anexo = exportacao.anexos.get(nome.lower()) if nome else None
        if n in achadas:
            plano.repetidas += 1
            if anexo:
                plano.arquivos.append((achadas[n], nome))
                plano.bytes += anexo[1]
            continue
        # o .txt do Android nao traz os segundos: a ordem do arquivo vale
        ordem = no_minuto[linha.data] = no_minuto.get(linha.data, -1) + 1
        x = m.Mensagem(
            conv.conta_id, conv.id, ident, "" if minha else linha.remetente,
            minha=minha, data=linha.data + min(ordem, 999) / 1000.0,
            tipo=tipo, texto=texto, nome_arquivo=nome,
            tamanho=anexo[1] if anexo else 0)
        plano.novas.append(x)
        if anexo:
            plano.arquivos.append((x, nome))
            plano.bytes += anexo[1]
    return plano


# --------------------------------------------------------------- gravacao
def gravar_arquivo(destino, escrever):
    """`escrever(saida)` num arquivo parcial, que so vira `destino` inteiro."""
    parcial = destino + ".parte"
    try:
        with open(parcial, "wb") as saida:
            escrever(saida)
        os.replace(parcial, destino)
    finally:
        if os.path.exists(parcial):
            os.remove(parcial)


class _Anexos:
    """Copia os anexos da exportacao (do .zip ou da pasta do .txt)."""

    def __init__(self, exportacao):
        self.anexos = exportacao.anexos
        self.zip = zipfile.ZipFile(exportacao.caminho) \
            if exportacao.caminho.lower().endswith(".zip") else None

    def copiar(self, nome, destino):
        origem = self.anexos[nome.lower()][0]

        def escrever(saida):
            with (self.zip.open(origem) if self.zip else
                  open(origem, "rb")) as entrada:
                shutil.copyfileobj(entrada, saida, 1 << 20)
        gravar_arquivo(destino, escrever)

    def fechar(self):
        if self.zip is not None:
            self.zip.close()


def executar(banco, exportacao, plano, pasta_da_copia, progresso=None):
    """Importa o plano de uma conversa exportada. Devolve (mensagens,
    arquivos, falharam)."""
    anexos = _Anexos(exportacao)
    try:
        return gravar(banco, plano, pasta_da_copia, anexos.copiar,
                      progresso=progresso)
    finally:
        anexos.fechar()


def gravar(banco, plano, pasta_da_copia, copiar, origem="txt",
           conversas=(), progresso=None, ausentes=None):
    """Grava o plano: antes, uma copia do banco da conta; em erro, o que esta
    importacao gravou sai. `plano.arquivos`: [(mensagem, chave do arquivo)];
    `copiar(chave, destino)` traz o arquivo; `conversas`: as que precisam ser
    criadas. Devolve (mensagens, arquivos, falharam); os que a origem nao
    tem (ArquivoAusente) contam em `falharam` e entram em `ausentes`."""
    exemplo = plano.novas or [x for x, _ in plano.arquivos]
    if not exemplo:
        return 0, 0, 0
    conta_id = exemplo[0].conta_id
    os.makedirs(pasta_da_copia, exist_ok=True)
    if shutil.disk_usage(pasta_da_copia).free < plano.bytes + FOLGA_DE_DISCO:
        raise ErroImportacao("espaco")
    banco.copiar_conta(conta_id, os.path.join(pasta_da_copia, COPIA_ANTES))
    lote = time.time_ns()
    arquivos = falharam = gravadas = 0
    try:
        for conv in conversas:
            banco.criar_conversa_importada(conv, lote, origem)
        for i in range(0, len(plano.novas), 2000):
            gravadas += len(banco.importar_mensagens(
                conta_id, plano.novas[i:i + 2000], lote, origem))
        total = len(plano.arquivos)
        for i, (x, nome) in enumerate(plano.arquivos, 1):
            chave = (x.conta_id, x.conversa_id, x.id)
            atual = banco.midia(*chave)
            if progresso:
                progresso(i, total)
            if x.tipo not in armazem.BAIXAVEIS or \
                    (atual and os.path.isfile(atual[0])):
                continue
            destino = armazem.caminho_base(x)
            ext = os.path.splitext(x.nome_arquivo or nome)[1] or \
                os.path.splitext(nome)[1]
            if not destino.lower().endswith(ext.lower()):
                destino += ext.lower()
            if os.path.exists(destino):
                continue
            try:
                copiar(nome, destino)
            except ErroImportacao:
                raise
            except Exception as e:
                # sem nome nem caminho no registro: so o tipo e o motivo
                motivo = type(e).__name__ if getattr(e, "filename", None) \
                    else "%s: %s" % (type(e).__name__, e)
                log.warning("anexo não copiado (%s): %s", x.tipo, motivo)
                falharam += 1
                if ausentes is not None and isinstance(e, ArquivoAusente):
                    ausentes.append(x.id)
                continue
            banco.registrar_midia(*chave, x.tipo, destino,
                                  os.path.getsize(destino), time.time())
            banco.anotar_arquivo_importado(*chave, lote, destino, origem)
            arquivos += 1
    except Exception:
        desfazer(banco, conta_id, lote=lote)
        raise
    return gravadas, arquivos, falharam


def desfazer(banco, conta_id, conversa_id=None, lote=None, origem=None):
    """Tira o que uma importacao pos: as mensagens, os arquivos e as
    conversas que ela criou, e mais nada. Sem `lote`, vale a ultima (da
    conversa, ou da `origem`). Devolve (mensagens, chaves tiradas,
    conversas que saíram)."""
    if lote is None:
        lote = banco.ultima_importacao(conta_id, conversa_id, origem)
        if lote is None:
            return 0, set(), []
    chaves, arquivos, conversas = set(), [], []
    for cid, mensagem_id, arquivo, nova in banco.itens_da_importacao(
            conta_id, lote, conversa_id):
        chave = (conta_id, cid, mensagem_id)
        if not mensagem_id:
            conversas.append(cid)
            continue
        if arquivo:
            reg = banco.midia(*chave)
            if reg and reg[0] == arquivo and \
                    not banco.e_copia_salva(conta_id, arquivo):
                arquivos.append(arquivo)
                banco.esquecer_midia(*chave)
        if nova:
            chaves.add(chave)
    banco.apagar_mensagens(list(chaves))
    banco.esquecer_importacao(conta_id, lote, conversa_id)
    sairam = [c for c in conversas if banco.tirar_conversa_vazia(conta_id, c)]
    for arquivo in arquivos:
        try:
            os.remove(arquivo)
        except OSError:
            pass
    return len(chaves), chaves, sairam
