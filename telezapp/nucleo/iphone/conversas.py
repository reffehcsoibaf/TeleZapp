# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Fábio Scheffer Moraes
"""As conversas e mensagens do ChatStorage.sqlite de um backup do iPhone, no
formato do TeleZapp. So le o backup; quem grava e nucleo/importar.py."""
import os
import sqlite3
import urllib.parse

from telezapp.nucleo import importar, localizacao
from telezapp.nucleo import modelos as m
from telezapp.nucleo.importar import ErroImportacao
from telezapp.nucleo.importar_backup import (Resumo, endereco, planejar,
                                             preencher_midia, telefone)
from telezapp.nucleo.iphone.backup_apple import (APPS, IosBackupExtractor,
                                                 IosBackupMediaLookup,
                                                 clear_ios_extracted_db_cache)
from telezapp.nucleo.iphone.base import ErroBackup
from telezapp.nucleo.traducao import n_

EPOCA_APPLE = 978307200
# ZMESSAGETYPE; o 7 e a mensagem de texto com link
TEXTOS = (0, 7)
TIPOS = {1: m.FOTO, 2: m.VIDEO, 3: m.VOZ, 8: m.DOCUMENTO, 11: m.VIDEO,
         15: m.FIGURINHA}
CONTATO, LOCAL = 4, 5
CONHECIDOS = TEXTOS + tuple(TIPOS) + (CONTATO, LOCAL)

ERROS = {
    "password_required": n_("Este backup é protegido por senha."),
    "wrong_password": n_("A senha do backup não confere."),
    "source_not_found": n_("Não achei o WhatsApp nesta pasta de backup."),
    "corrupt_source": n_("Não consegui ler o backup: ele parece incompleto "
                         "ou danificado."),
    "e2ee_excluded": n_("Este backup não traz as conversas do WhatsApp em um "
                        "formato que dê para ler."),
}


def _quando(valor):
    valor = float(valor or 0)
    if valor <= 0:
        return 0.0
    return valor if valor > 1_400_000_000 else valor + EPOCA_APPLE


def _abrir(caminho):
    # a janela abre o backup numa thread e le em outra (nunca ao mesmo tempo)
    return sqlite3.connect("file:%s?mode=ro" % urllib.parse.quote(
        os.path.abspath(caminho).replace("\\", "/"), safe="/:"), uri=True,
        check_same_thread=False)


def _colunas(con, tabela):
    return {linha[1] for linha in con.execute(
        'PRAGMA table_info("%s")' % tabela)}


def _pares(con, tabela, chave, valor):
    """{endereco: nome} de uma tabela de nomes, se ela existir."""
    if not {chave, valor} <= _colunas(con, tabela):
        return {}
    return {endereco(k): str(v).strip() for k, v in con.execute(
        "SELECT %s, %s FROM %s" % (chave, valor, tabela))
        if v and endereco(k)}


def _erro(e):
    return ErroImportacao("iphone:" + e.code if e.code in ERROS
                          else "iphone:corrupt_source")


class Backup:
    """Um backup aberto; `fechar` no fim apaga as copias decifradas."""

    def __init__(self, pasta, senha=""):
        """Com os dois WhatsApp no iPhone, nada e lido ate `usar`."""
        self.apps = []
        self._extrator = None
        self._con = None
        try:
            self._extrator = IosBackupExtractor(pasta, password=senha)
            self.apps = self._extrator.apps_with_chats()
        except ErroBackup as e:
            self.fechar()
            raise _erro(e)
        except sqlite3.Error:
            self.fechar()
            raise ErroImportacao("iphone:corrupt_source")
        if len(self.apps) < 2:
            self.usar(self.apps[0] if self.apps else "")

    def usar(self, app):
        """Le o banco de um dos aplicativos ("whatsapp" ou "business")."""
        try:
            if app:
                self._extrator.domains = APPS[app]
            chat, contatos, _ = self._extrator.extract_whatsapp_databases(
                include_media_index=False, include_contacts=True)
            self._con = _abrir(chat)
            self.nomes = _pares(self._con, "ZWAPROFILEPUSHNAME", "ZJID",
                                "ZPUSHNAME")
            self.agenda = {}
            if contatos and os.path.isfile(contatos):
                agenda = _abrir(contatos)
                try:
                    self.agenda = _pares(agenda, "ZWAADDRESSBOOKCONTACT",
                                         "ZWHATSAPPID", "ZFULLNAME")
                finally:
                    agenda.close()
        except ErroBackup as e:
            self.fechar()
            raise _erro(e)
        except sqlite3.Error:
            self.fechar()
            raise ErroImportacao("iphone:corrupt_source")

    def fechar(self):
        if self._con is not None:
            self._con.close()
            self._con = None
        if self._extrator is not None:
            self._extrator.close()
            self._extrator = None
        clear_ios_extracted_db_cache()

    def conversas(self):
        """[Resumo], da mais recente para a mais antiga."""
        tipos = ",".join(str(t) for t in CONHECIDOS)
        linhas = self._con.execute(
            "SELECT s.Z_PK, s.ZCONTACTJID, s.ZPARTNERNAME, COUNT(*), "
            "MAX(x.ZMESSAGEDATE) FROM ZWACHATSESSION s JOIN ZWAMESSAGE x "
            "ON x.ZCHATSESSION = s.Z_PK WHERE x.ZMESSAGETYPE IN (%s) "
            "GROUP BY s.Z_PK" % tipos).fetchall()
        saida = []
        for pk, jid, parceiro, quantidade, ultima in linhas:
            jid = endereco(jid)
            if jid:
                nome = self.agenda.get(jid) or (parceiro or "").strip() \
                    or self.nomes.get(jid) or telefone(jid) or jid
                saida.append(Resumo(pk, jid, nome, quantidade,
                                    _quando(ultima)))
        return sorted(saida, key=lambda r: -r.ultima)

    def mensagens(self, resumo, conta_id, conversa_id):
        """(mensagem, caminho do anexo no backup) da mais antiga para a mais
        nova."""
        con = self._con
        membros = {}
        if {"ZMEMBERJID"} <= _colunas(con, "ZWAGROUPMEMBER"):
            nome = "ZCONTACTNAME" if "ZCONTACTNAME" in _colunas(
                con, "ZWAGROUPMEMBER") else "''"
            membros = {pk: (endereco(j), (n or "").strip()) for pk, j, n in
                       con.execute("SELECT Z_PK, ZMEMBERJID, %s FROM "
                                   "ZWAGROUPMEMBER" % nome)}
        cols = _colunas(con, "ZWAMESSAGE")
        midia = _colunas(con, "ZWAMEDIAITEM")

        def c(nome, existentes=cols, prefixo="x"):
            return "%s.%s" % (prefixo, nome) if nome in existentes else "NULL"

        campos = [c("Z_PK"), c("ZSTANZAID"), c("ZISFROMME"),
                  c("ZMESSAGETYPE"), c("ZTEXT"), c("ZMESSAGEDATE"),
                  c("ZFROMJID"), c("ZGROUPMEMBER"), c("ZSTARRED"),
                  c("ZSTANZAID", cols, "p")]
        campos += [c(n, midia, "a") for n in (
            "ZMEDIALOCALPATH", "ZTITLE", "ZFILESIZE", "ZMOVIEDURATION",
            "ZLATITUDE", "ZLONGITUDE")]
        juntar = ""
        if midia and "ZMEDIAITEM" in cols:
            juntar += " LEFT JOIN ZWAMEDIAITEM a ON x.ZMEDIAITEM = a.Z_PK"
        else:
            campos[10:] = ["NULL"] * 6
        if "ZPARENTMESSAGE" in cols:
            juntar += " LEFT JOIN ZWAMESSAGE p ON x.ZPARENTMESSAGE = p.Z_PK"
        else:
            campos[9] = "NULL"
        linhas = con.execute(
            "SELECT %s FROM ZWAMESSAGE x%s WHERE x.ZCHATSESSION=? ORDER BY "
            "x.ZMESSAGEDATE, x.Z_PK" % (", ".join(campos), juntar),
            (resumo.pk,))
        for (pk, stanza, minha, tipo, texto, data, de, membro, estrela,
             resposta, caminho, titulo, tamanho, segundos, lat, lng) in linhas:
            if tipo not in CONHECIDOS:
                continue
            minha, data = bool(minha), _quando(data)
            texto, titulo = texto or "", (titulo or "").strip()
            caminho = (caminho or "").replace("\\", "/").lstrip("/")
            autor = remetente = ""
            if not minha:
                if resumo.grupo:
                    remetente, nome = membros.get(membro) or \
                        (endereco(de), "")
                    autor = self.agenda.get(remetente) or nome or \
                        self.nomes.get(remetente) or telefone(remetente)
                else:
                    remetente, autor = resumo.jid, resumo.nome
            x = m.Mensagem(
                conta_id, conversa_id,
                (stanza or "").strip() or
                "%siphone-%d-%d" % (m.PREFIXO_IMPORTADA, resumo.pk, pk),
                autor, minha=minha, data=data, remetente=remetente,
                resposta_a=resposta or "")
            anexo = ""
            if tipo in TEXTOS:
                x.texto = texto
                if not texto:
                    continue
            elif tipo == CONTATO:
                x.tipo, x.texto = m.OUTRO, "contato: " + (titulo or texto
                                                         or "sem nome")
            elif tipo == LOCAL:
                x.tipo, x.texto = m.OUTRO, localizacao.descrever(
                    lat or 0.0, lng or 0.0, titulo)
            else:
                anexo = caminho
                preencher_midia(x, TIPOS[tipo], caminho, titulo, texto,
                                segundos, tamanho)
            if estrela:
                m.atualizar_extras(x, favorita=True)
            yield x, anexo

    def anexos(self, caminhos):
        """Localiza no backup os arquivos pedidos; devolve
        copiar(caminho, destino)."""
        try:
            procura = IosBackupMediaLookup(
                self._extrator, self._extrator.load_media_index(
                    needed_rel_paths=set(caminhos), include_blobs=True))
        except ErroBackup as e:
            raise _erro(e)

        def copiar(caminho, destino):
            ler, _ = procura.resolve(caminho)
            if ler is None:
                raise importar.ArquivoAusente("o backup não tem o arquivo")
            dados = ler()
            if not dados:
                raise OSError("o arquivo veio vazio ou não abriu")
            importar.gravar_arquivo(destino, lambda saida: saida.write(dados))
        return copiar
