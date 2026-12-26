# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Fábio Scheffer Moraes
"""As conversas e mensagens do msgstore.db de um backup do Android, no formato
do TeleZapp. So le a pasta do backup; quem grava e nucleo/importar.py.

As consultas foram adaptadas de
client/core/local_history_import/android_reader.py do WinZapp
(github.com/gabrielhhaber/WinZapp_Python, GPL-3.0); modificadas em 25/12/2026
para o TeleZapp. So o formato atual do banco (tabelas message, chat e jid)."""
import os
import shutil
import sqlite3
import tempfile
import urllib.parse

from telezapp import config
from telezapp.nucleo import importar, localizacao
from telezapp.nucleo import modelos as m
from telezapp.nucleo.android import crypt15
from telezapp.nucleo.importar import ErroImportacao
from telezapp.nucleo.importar_backup import (Resumo, endereco, preencher_midia,
                                             telefone)
from telezapp.nucleo.traducao import n_

BANCO = "msgstore.db.crypt15"
# message_type; o 16 e a localizacao em tempo real e o 13 e o GIF
TEXTO, CONTATO, LOCAIS = 0, 4, (5, 16)
TIPOS = {1: m.FOTO, 2: m.VOZ, 3: m.VIDEO, 9: m.DOCUMENTO, 13: m.VIDEO,
         20: m.FIGURINHA}
CONHECIDOS = (TEXTO, CONTATO) + LOCAIS + tuple(TIPOS)

ERROS = {
    "wrong_password": n_("A chave não confere com este backup."),
    "source_not_found": n_(
        "Não achei o arquivo msgstore.db.crypt15 nesta pasta. Se ela só tem "
        "arquivos .crypt14 ou .crypt12, ative no celular o backup com a chave "
        "de 64 dígitos e faça outro backup."),
    "corrupt_source": n_("Não consegui ler o backup: ele parece incompleto "
                         "ou danificado."),
    "unsupported_format": n_("O formato deste backup não é reconhecido."),
}


def _erro(codigo):
    return ErroImportacao("android:" + codigo)


def achar(pasta):
    """{aplicativo: caminho do .crypt15} na pasta escolhida: a propria pasta do
    WhatsApp, a Databases dela ou uma pasta acima."""
    achados = {}
    bases = [pasta, os.path.join(pasta, "com.whatsapp"),
             os.path.join(pasta, "com.whatsapp.w4b")]
    for app, nome in (("whatsapp", "WhatsApp"),
                      ("business", "WhatsApp Business")):
        proprios = [os.path.join(b, nome) for b in bases]
        for base in proprios:
            caminho = os.path.join(base, "Databases", BANCO)
            if os.path.isfile(caminho):
                achados[app] = caminho
                break
    if not achados:
        for caminho in (os.path.join(pasta, "Databases", BANCO),
                        os.path.join(pasta, BANCO)):
            if os.path.isfile(caminho):
                nome = os.path.dirname(os.path.abspath(caminho))
                app = "business" if "Business" in nome else "whatsapp"
                achados[app] = caminho
                break
    return achados


def _colunas(con, tabela):
    return {linha[1] for linha in con.execute(
        'PRAGMA table_info("%s")' % tabela)}


def _quando(valor):
    valor = float(valor or 0)
    if valor <= 0:
        return 0.0
    return valor / 1000.0 if valor > 1_000_000_000_000 else valor


class Backup:
    """Um backup aberto; `fechar` no fim apaga o banco decifrado."""

    def __init__(self, pasta, chave, nome_de=lambda jid: ""):
        """`nome_de(jid)`: o nome que o TeleZapp ja conhece (o backup nao traz
        a agenda). Com os dois WhatsApp na pasta, nada e lido ate `usar`."""
        self._chave = chave
        self._nome_de = nome_de
        self._con = None
        self._temp = None
        self._midia = ""
        self.sem_midia = False
        self._bancos = achar(pasta)
        self.apps = list(self._bancos)
        if not self.apps:
            raise _erro("source_not_found")
        if len(self.apps) < 2:
            self.usar(self.apps[0])

    def usar(self, app):
        """Decifra e abre o banco de um dos aplicativos."""
        origem = self._bancos[app]
        try:
            self._temp = tempfile.mkdtemp(prefix="android-",
                                          dir=config.pasta_temporaria())
            destino = os.path.join(self._temp, "msgstore.db")
            crypt15.decifrar(origem, destino, self._chave)
            self._chave = ""
            pasta = os.path.dirname(os.path.abspath(origem))
            if os.path.basename(pasta).lower() == "databases":
                pasta = os.path.dirname(pasta)
            self._midia = pasta
            self.sem_midia = not os.path.isdir(os.path.join(pasta, "Media"))
            # aberto numa thread e lido em outra (nunca ao mesmo tempo)
            self._con = sqlite3.connect("file:%s?mode=ro" % urllib.parse.quote(
                destino.replace("\\", "/"), safe="/:"), uri=True,
                check_same_thread=False)
            if not ({"_id", "chat_row_id", "message_type", "key_id"}
                    <= _colunas(self._con, "message")
                    and "jid_row_id" in _colunas(self._con, "chat")
                    and "raw_string" in _colunas(self._con, "jid")):
                raise _erro("unsupported_format")
            self._ler_enderecos()
        except ErroImportacao:
            self.fechar()
            raise
        except (sqlite3.Error, OSError):
            self.fechar()
            raise _erro("corrupt_source")

    def _ler_enderecos(self):
        """{_id do jid: endereco}, trocando o @lid pelo telefone quando o banco
        sabe qual e."""
        self._jids = {pk: endereco(j) for pk, j in self._con.execute(
            "SELECT _id, raw_string FROM jid")}
        if {"lid_row_id", "jid_row_id"} <= _colunas(self._con, "jid_map"):
            for lid, fone in self._con.execute(
                    "SELECT lid_row_id, jid_row_id FROM jid_map").fetchall():
                if self._jids.get(fone, "").endswith("@s.whatsapp.net"):
                    self._jids[lid] = self._jids[fone]

    def fechar(self):
        if self._con is not None:
            self._con.close()
            self._con = None
        if self._temp is not None:
            shutil.rmtree(self._temp, ignore_errors=True)
            self._temp = None

    def conversas(self):
        """[Resumo], da mais recente para a mais antiga. A mesma pessoa pelo
        @lid e pelo telefone vira uma so."""
        tipos = ",".join(str(t) for t in CONHECIDOS)
        assunto = "c.subject" if "subject" in _colunas(self._con, "chat") \
            else "NULL"
        linhas = self._con.execute(
            "SELECT c._id, c.jid_row_id, %s, COUNT(*), MAX(x.timestamp) "
            "FROM chat c JOIN message x ON x.chat_row_id = c._id "
            "WHERE x.message_type IN (%s) GROUP BY c._id"
            % (assunto, tipos)).fetchall()
        juntas = {}
        for pk, jid_pk, assunto, quantidade, ultima in linhas:
            jid = self._jids.get(jid_pk)
            if not jid:
                continue
            r = juntas.get(jid)
            if r is None:
                nome = (assunto or "").strip() if jid.endswith("@g.us") \
                    else self._nome_de(jid)
                r = juntas[jid] = Resumo((), jid, nome or telefone(jid) or jid,
                                         0, 0.0)
            r.pk += (pk,)
            r.quantidade += quantidade
            r.ultima = max(r.ultima, _quando(ultima))
        return sorted(juntas.values(), key=lambda r: -r.ultima)

    def mensagens(self, resumo, conta_id, conversa_id):
        """(mensagem, caminho do anexo no backup) da mais antiga para a mais
        nova."""
        con = self._con
        juntar, campos = "", ["x._id", "x.key_id", "x.message_type"]
        cols = _colunas(con, "message")
        for nome in ("from_me", "text_data", "timestamp", "starred",
                     "sender_jid_row_id"):
            campos.append("x." + nome if nome in cols else "NULL")
        for tabela, apelido, nomes in (
                ("message_media", "a", ("file_path", "media_name",
                                        "media_caption", "file_size",
                                        "media_duration")),
                ("message_location", "l", ("latitude", "longitude",
                                           "place_name")),
                ("message_quoted", "q", ("key_id",))):
            tem = _colunas(con, tabela)
            if "message_row_id" in tem:
                juntar += " LEFT JOIN %s %s ON %s.message_row_id = x._id" % (
                    tabela, apelido, apelido)
            else:
                tem = set()
            campos += ["%s.%s" % (apelido, n) if n in tem else "NULL"
                       for n in nomes]
        linhas = con.execute(
            "SELECT %s FROM message x%s WHERE x.chat_row_id IN (%s) ORDER BY "
            "x.timestamp, x._id" % (", ".join(campos), juntar,
                                    ",".join("?" * len(resumo.pk))),
            resumo.pk)
        nomes, anterior = {}, None
        for (pk, chave, tipo, minha, texto, data, estrela, remetente_pk,
             caminho, titulo, legenda, tamanho, segundos, lat, lng, lugar,
             resposta) in linhas:
            if tipo not in CONHECIDOS or pk == anterior:
                continue
            anterior = pk
            minha, texto = bool(minha), texto or ""
            caminho = (caminho or "").replace("\\", "/").lstrip("/")
            autor = remetente = ""
            if not minha:
                if resumo.grupo:
                    remetente = self._jids.get(remetente_pk, "")
                    if remetente not in nomes:
                        nomes[remetente] = self._nome_de(remetente) \
                            if remetente else ""
                    autor = nomes[remetente] or telefone(remetente)
                else:
                    remetente, autor = resumo.jid, resumo.nome
            x = m.Mensagem(
                conta_id, conversa_id,
                (chave or "").strip() or
                "%sandroid-%d" % (m.PREFIXO_IMPORTADA, pk),
                autor, minha=minha, data=_quando(data), remetente=remetente,
                resposta_a=resposta or "")
            anexo = ""
            if tipo == TEXTO:
                if not texto:
                    continue
                x.texto = texto
            elif tipo == CONTATO:
                x.tipo, x.texto = m.OUTRO, "contato: " + (texto or "sem nome")
            elif tipo in LOCAIS:
                x.tipo, x.texto = m.OUTRO, localizacao.descrever(
                    lat or 0.0, lng or 0.0, lugar or "")
            else:
                anexo = caminho
                segundos = int(segundos or 0)
                if segundos > 10_000:           # versoes que guardam em ms
                    segundos //= 1000
                preencher_midia(x, TIPOS[tipo], caminho,
                                (titulo or "").strip(), legenda or texto,
                                segundos, tamanho)
            if estrela:
                m.atualizar_extras(x, favorita=True)
            yield x, anexo

    def _no_disco(self, caminho):
        """O arquivo dentro da pasta do backup; "" se nao esta la (ou se o
        caminho tenta sair dela)."""
        raiz = os.path.realpath(self._midia)
        alvo = os.path.realpath(os.path.join(raiz, caminho))
        try:
            dentro = os.path.commonpath([raiz, alvo]) == raiz
        except ValueError:          # outra unidade
            return ""
        return alvo if dentro and os.path.isfile(alvo) else ""

    def anexos(self, caminhos):
        """Devolve copiar(caminho, destino)."""
        def copiar(caminho, destino):
            origem = self._no_disco(caminho)
            if not origem:
                raise importar.ArquivoAusente("o backup não tem o arquivo")
            if not os.path.getsize(origem):
                raise OSError("o arquivo veio vazio ou não abriu")

            def escrever(saida):
                with open(origem, "rb") as entrada:
                    shutil.copyfileobj(entrada, saida, 1 << 20)
            importar.gravar_arquivo(destino, escrever)
        return copiar
