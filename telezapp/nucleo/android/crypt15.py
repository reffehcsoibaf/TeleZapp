# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Fábio Scheffer Moraes
"""Abrir o `msgstore.db.crypt15` com a chave de 64 digitos do backup com
criptografia de ponta a ponta.

Adaptado de client/core/local_history_import/android_crypt15.py do WinZapp
(github.com/gabrielhhaber/WinZapp_Python, GPL-3.0); modificado em 25/12/2026
para o TeleZapp: o banco e descomprimido aos pedacos direto para o disco."""
import hashlib
import hmac
import os
import zlib

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from telezapp.nucleo import importar
from telezapp.nucleo.importar import ErroImportacao

SQLITE = b"SQLite format 3\x00"
PEDACO = 1 << 20


def _erro(codigo):
    return ErroImportacao("android:" + codigo)


def limpar_chave(texto):
    """So os caracteres da chave (ela costuma ser copiada em grupos)."""
    return "".join(c for c in texto or "" if c not in " \t\r\n-")


def chave_valida(texto):
    limpa = limpar_chave(texto)
    return len(limpa) == 64 and all(c in "0123456789abcdefABCDEF"
                                    for c in limpa)


def _derivar(semente, mensagem=b"backup encryption"):
    return hmac.new(semente, mensagem + b"\x01", hashlib.sha256).digest()


def chaves(chave):
    """As chaves AES que o WhatsApp ja derivou da chave de 64 digitos."""
    raiz = bytes.fromhex(limpar_chave(chave))
    return (_derivar(hmac.new(bytes(32), raiz, hashlib.sha256).digest()),
            _derivar(raiz))


def _numero(dados, pos):
    valor = 0
    for deslocar in range(0, 64, 7):
        if pos >= len(dados):
            break
        byte = dados[pos]
        pos += 1
        valor |= (byte & 0x7F) << deslocar
        if not byte & 0x80:
            return valor, pos
    raise ValueError("numero cortado")


def _campos(dados):
    """{campo: [blocos de bytes]} de uma mensagem protobuf."""
    campos, pos = {}, 0
    while pos < len(dados):
        marca, pos = _numero(dados, pos)
        tipo = marca & 7
        if tipo == 0:
            _, pos = _numero(dados, pos)
        elif tipo == 2:
            n, pos = _numero(dados, pos)
            campos.setdefault(marca >> 3, []).append(dados[pos:pos + n])
            pos += n
        elif tipo in (1, 5):
            pos += 8 if tipo == 1 else 4
        else:
            raise ValueError("campo desconhecido")
        if pos > len(dados):
            raise ValueError("campo cortado")
    return campos


def _iv(cabecalho):
    topo = _campos(cabecalho)
    for externo, interno in ((3, 1), (2, 5)):
        for bloco in topo.get(externo, ()):
            for iv in _campos(bloco).get(interno, ()):
                if len(iv) in (12, 16):
                    return iv
    return b""


def cabecalhos(dados):
    """[(iv, inicio do conteudo cifrado)] possiveis: ha versoes com um byte de
    tipo depois do tamanho do cabecalho e versoes sem."""
    if len(dados) < 32 or not dados[0] or dados[0] + 2 >= len(dados):
        raise _erro("corrupt_source")
    achados = []
    for inicio in (2, 1):
        fim = inicio + dados[0]
        try:
            iv = _iv(bytes(dados[inicio:fim]))
        except ValueError:
            continue
        if iv:
            achados.append((iv, fim))
    if not achados:
        raise _erro("unsupported_format")
    return achados


def _abrir_cifrado(dados, chave):
    for iv, inicio in cabecalhos(dados):
        corpo = memoryview(dados)[inicio:]
        # no fim vem a marca do GCM e, em geral, mais 16 bytes de conferencia
        for aes in chaves(chave):
            for trecho in (corpo[:-16], corpo):
                if len(trecho) <= 16:
                    continue
                try:
                    return AESGCM(aes).decrypt(iv, trecho, None)
                except InvalidTag:
                    pass
    raise _erro("wrong_password")


def _descomprimir(dados, destino):
    """Grava em `destino` o SQLite comprimido em `dados`."""
    def escrever(saida):
        d = zlib.decompressobj()
        resto = memoryview(dados)
        primeiro = True
        try:
            while resto and not d.eof:
                parte = d.decompress(resto[:PEDACO])
                resto = resto[PEDACO:]
                if primeiro and parte:
                    if not parte.startswith(SQLITE):
                        raise _erro("corrupt_source")
                    primeiro = False
                saida.write(parte)
        except zlib.error:
            raise _erro("corrupt_source")
        if primeiro or not d.eof:
            raise _erro("corrupt_source")

    if dados.startswith(SQLITE):
        importar.gravar_arquivo(destino, lambda saida: saida.write(dados))
    else:
        importar.gravar_arquivo(destino, escrever)


def decifrar(origem, destino, chave):
    """Grava em `destino` o banco do arquivo .crypt15 `origem`."""
    if not chave_valida(chave):
        raise _erro("wrong_password")
    if not os.path.isfile(origem):
        raise _erro("source_not_found")
    try:
        with open(origem, "rb") as f:
            dados = f.read()
    except OSError:
        raise _erro("corrupt_source")
    _descomprimir(_abrir_cifrado(dados, chave), destino)
