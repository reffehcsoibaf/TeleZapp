"""Importar um backup do iPhone (montado aqui, com e sem senha).

O construtor do backup de mentira veio dos testes do WinZapp
(github.com/gabrielhhaber/WinZapp_Python, GPL-3.0)."""
import hashlib
import os
import plistlib
import sqlite3
import struct
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import pytest
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives.keywrap import aes_key_wrap

from telezapp.armazenamento.banco import Banco
from telezapp.nucleo import importar
from telezapp.nucleo import modelos as m
from telezapp.nucleo.importar_backup import planejar
from telezapp.nucleo.iphone import conversas

DOMINIO = "AppDomainGroup-group.net.whatsapp.WhatsApp.shared"
APPLE = conversas.EPOCA_APPLE
DATA = 1715535000          # 12/05/2024


def _cbc(dados, chave):
    n = 16 - len(dados) % 16
    e = Cipher(algorithms.AES(chave), modes.CBC(bytes(16))).encryptor()
    return e.update(dados + bytes([n]) * n) + e.finalize()


def _tlv(tag, valor):
    return struct.pack(">4sI", tag, len(valor)) + valor


def _backup(raiz, arquivos, senha="", business=None):
    pasta = os.path.join(raiz, "backup")
    os.makedirs(pasta)
    with open(os.path.join(pasta, "Info.plist"), "wb") as f:
        plistlib.dump({"Device Name": "iPhone de teste", "Last Backup Date":
                       datetime(2026, 6, 1, tzinfo=timezone.utc)}, f)
    plano = os.path.join(raiz, "manifest.db")
    con = sqlite3.connect(plano)
    con.execute("CREATE TABLE Files (fileID TEXT PRIMARY KEY, domain TEXT, "
                "relativePath TEXT, flags INTEGER, file BLOB)")
    classe = os.urandom(32)
    todos = [(DOMINIO, r, c) for r, c in arquivos.items()]
    todos += [(DOMINIO.replace("WhatsApp.shared", "WhatsAppSMB.shared"), r, c)
              for r, c in (business or {}).items()]
    for dominio, rel, conteudo in todos:
        fid = hashlib.sha1((dominio + "-" + rel).encode()).hexdigest()
        blob = b""
        if senha:
            chave = os.urandom(32)
            blob = plistlib.dumps({
                "$version": 100000, "$archiver": "NSKeyedArchiver",
                "$top": {"root": plistlib.UID(1)}, "$objects": [
                    "$null", {"ProtectionClass": 3, "Size": len(conteudo),
                              "EncryptionKey": plistlib.UID(2)},
                    {"NS.data": struct.pack("<I", 3)
                     + aes_key_wrap(classe, chave)}]},
                fmt=plistlib.FMT_BINARY)
            conteudo = _cbc(conteudo, chave)
        os.makedirs(os.path.join(pasta, fid[:2]), exist_ok=True)
        with open(os.path.join(pasta, fid[:2], fid), "wb") as f:
            f.write(conteudo)
        con.execute("INSERT INTO Files VALUES (?,?,?,1,?)",
                    (fid, dominio, rel, blob))
    con.commit()
    con.close()
    with open(plano, "rb") as f:
        manifesto = f.read()
    info = {"IsEncrypted": bool(senha)}
    if senha:
        dpsl, sal = b"dpsl_salt_012345", b"keybag_salt_0123"
        r1 = hashlib.pbkdf2_hmac("sha256", senha.encode(), dpsl, 200, 32)
        kek = hashlib.pbkdf2_hmac("sha1", r1, sal, 100, 32)
        info["BackupKeyBag"] = b"".join([
            _tlv(b"VERS", struct.pack(">I", 3)),
            _tlv(b"TYPE", struct.pack(">I", 1)), _tlv(b"UUID", os.urandom(16)),
            _tlv(b"HMCK", os.urandom(40)), _tlv(b"WRAP", struct.pack(">I", 1)),
            _tlv(b"SALT", sal), _tlv(b"ITER", struct.pack(">I", 100)),
            _tlv(b"DPWT", struct.pack(">I", 0)),
            _tlv(b"DPIC", struct.pack(">I", 200)), _tlv(b"DPSL", dpsl),
            _tlv(b"UUID", os.urandom(16)), _tlv(b"CLAS", struct.pack(">I", 3)),
            _tlv(b"WRAP", struct.pack(">I", 2)),
            _tlv(b"WPKY", aes_key_wrap(kek, classe))])
        mestra = os.urandom(32)
        info["ManifestKey"] = struct.pack("<I", 3) + aes_key_wrap(classe,
                                                                  mestra)
        manifesto = _cbc(manifesto, mestra)
    with open(os.path.join(pasta, "Manifest.db"), "wb") as f:
        f.write(manifesto)
    with open(os.path.join(pasta, "Manifest.plist"), "wb") as f:
        plistlib.dump(info, f)
    return pasta


def _chat_storage(raiz):
    caminho = os.path.join(raiz, "ChatStorage.sqlite")
    con = sqlite3.connect(caminho)
    con.executescript("""
CREATE TABLE ZWACHATSESSION (Z_PK INTEGER PRIMARY KEY, ZCONTACTJID TEXT,
  ZPARTNERNAME TEXT);
CREATE TABLE ZWAMESSAGE (Z_PK INTEGER PRIMARY KEY, ZCHATSESSION INTEGER,
  ZSTANZAID TEXT, ZISFROMME INTEGER, ZMESSAGETYPE INTEGER, ZTEXT TEXT,
  ZMESSAGEDATE REAL, ZFROMJID TEXT, ZGROUPMEMBER INTEGER, ZSTARRED INTEGER,
  ZPARENTMESSAGE INTEGER, ZMEDIAITEM INTEGER);
CREATE TABLE ZWAMEDIAITEM (Z_PK INTEGER PRIMARY KEY, ZMEDIALOCALPATH TEXT,
  ZTITLE TEXT, ZFILESIZE INTEGER, ZMOVIEDURATION INTEGER, ZLATITUDE REAL,
  ZLONGITUDE REAL);
CREATE TABLE ZWAGROUPMEMBER (Z_PK INTEGER PRIMARY KEY, ZMEMBERJID TEXT,
  ZCONTACTNAME TEXT);
INSERT INTO ZWACHATSESSION VALUES (1, '5511@s.whatsapp.net', 'Ana');
INSERT INTO ZWACHATSESSION VALUES (2, '123-456@g.us', 'Família');
INSERT INTO ZWACHATSESSION VALUES (3, 'status@broadcast', 'Status');
INSERT INTO ZWAGROUPMEMBER VALUES (1, '5522@s.whatsapp.net', 'Bia');
INSERT INTO ZWAMEDIAITEM VALUES (1, 'Media/5511@s.whatsapp.net/a/x.opus',
  NULL, 9, 4, NULL, NULL);
""")
    d = DATA - APPLE
    con.executemany(
        "INSERT INTO ZWAMESSAGE VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", [
            (1, 1, "S1", 0, 0, "oi", d, None, None, 0, None, None),
            (2, 1, "S2", 1, 7, "veja http://a.com", d + 10, None, None, 1,
             1, None),
            (3, 1, "S3", 0, 3, None, d + 20, None, None, 0, None, 1),
            (4, 1, "S4", 0, 6, "aviso", d + 30, None, None, 0, None, None),
            (5, 2, "G1", 0, 0, "olá grupo", d + 40, None, 1, 0, None, None),
            (6, 3, "T1", 0, 0, "status", d, None, None, 0, None, None)])
    con.commit()
    con.close()
    with open(caminho, "rb") as f:
        return f.read()


def _montar(tmp_path, senha=""):
    return _backup(str(tmp_path), {
        "ChatStorage.sqlite": _chat_storage(str(tmp_path)),
        "Message/Media/5511@s.whatsapp.net/a/x.opus": b"voz-voz!!"}, senha)


@pytest.mark.parametrize("senha", ["", "segredo"])
def test_importa_repete_e_desfaz(tmp_path, senha):
    pasta = _montar(tmp_path, senha)
    b = Banco(str(tmp_path / "b.db"))
    ja_tinha = m.Mensagem("c", "5511@s.whatsapp.net", "S1", "Ana",
                          data=DATA, texto="oi")
    b.salvar_mensagens([ja_tinha])
    b.salvar_conversas([m.Conversa("c", ja_tinha.conversa_id, "Ana",
                                   "whatsapp", data=DATA)])
    backup = conversas.Backup(pasta, senha)
    try:
        lista = backup.conversas()
        assert [(r.nome, r.quantidade) for r in lista] == [
            ("Família", 1), ("Ana", 3)]
        plano = planejar(backup, lista, b, "c")
        assert plano.repetidas == 1
        assert [c.id for c in plano.conversas] == ["123-456@g.us"]
        copiar = backup.anexos([a for _, a in plano.arquivos])
        r = importar.gravar(b, plano, str(tmp_path / "copia"), copiar,
                            "iphone", plano.conversas)
    finally:
        backup.fechar()
    assert r == (3, 1, 0)
    ana = b.mensagens("c", "5511@s.whatsapp.net")
    assert [x.id for x in ana] == ["S1", "S2", "S3"]
    assert ana[1].minha and ana[1].resposta_a == "S1"
    assert m.extras_de(ana[1])["favorita"]
    assert (ana[2].tipo, ana[2].segundos) == (m.VOZ, 4)
    with open(b.midia("c", ana[2].conversa_id, "S3")[0], "rb") as f:
        assert f.read() == b"voz-voz!!"
    assert b.mensagens("c", "123-456@g.us")[0].autor == "Bia"
    assert {c.id for c in b.conversas("c")} == {
        "5511@s.whatsapp.net", "123-456@g.us"}

    quantas, _, sairam = importar.desfazer(b, "c", origem="iphone")
    assert quantas == 3 and sairam == ["123-456@g.us"]
    assert b.mensagens("c", "5511@s.whatsapp.net") == [ja_tinha]
    assert not b.midias("c")
    assert [c.id for c in b.conversas("c")] == ["5511@s.whatsapp.net"]


def test_senha_errada_ou_faltando(tmp_path):
    pasta = _montar(tmp_path, "segredo")
    for senha, codigo in (("", "password_required"), ("x", "wrong_password")):
        with pytest.raises(importar.ErroImportacao) as e:
            conversas.Backup(pasta, senha)
        assert e.value.codigo == "iphone:" + codigo


def test_conversa_apagada_volta_ao_importar(tmp_path):
    b = Banco(str(tmp_path / "b.db"))
    conv = m.Conversa("c", "5511@s.whatsapp.net", "Ana", "whatsapp",
                      data=DATA)
    b.apagar_conversa("c", conv.id, time.time())
    assert b.criar_conversa_importada(conv, 1, "iphone")
    assert not b.conversa_apagada(conv) and len(b.conversas("c")) == 1


@pytest.mark.parametrize("senha", ["", "segredo"])
def test_abrir_ler_e_fechar_em_threads_diferentes(tmp_path, senha):
    """A janela usa uma thread para cada etapa."""
    pasta = _montar(tmp_path, senha)
    b = Banco(str(tmp_path / "t.db"))

    def noutra(f):
        with ThreadPoolExecutor(1) as t:
            return t.submit(f).result()

    backup = noutra(lambda: conversas.Backup(pasta, senha))
    lista = noutra(backup.conversas)
    plano = noutra(lambda: planejar(backup, lista, b, "c", True))
    copiar = noutra(lambda: backup.anexos([a for _, a in plano.arquivos]))
    noutra(lambda: importar.gravar(b, plano, str(tmp_path / "copia"), copiar,
                                   "iphone", plano.conversas))
    backup.fechar()


@pytest.mark.parametrize("senha", ["", "segredo"])
def test_com_os_dois_whatsapp_le_so_o_escolhido(tmp_path, senha):
    comum = _chat_storage(str(tmp_path))
    outra = tmp_path / "outro"
    outra.mkdir()
    pequeno = _chat_storage(str(outra))
    pequeno_db = str(tmp_path / "pequeno.sqlite")
    with open(pequeno_db, "wb") as f:
        f.write(pequeno)
    con = sqlite3.connect(pequeno_db)
    con.execute("DELETE FROM ZWAMESSAGE")
    con.commit()
    con.close()
    with open(pequeno_db, "rb") as f:
        pequeno = f.read()
    pasta = _backup(str(tmp_path), {"ChatStorage.sqlite": comum}, senha,
                    business={"ChatStorage.sqlite": pequeno})
    for app, tem in (("whatsapp", True), ("business", False)):
        backup = conversas.Backup(pasta, senha)
        try:
            assert backup.apps == ["whatsapp", "business"]
            backup.usar(app)
            assert bool(backup.conversas()) is tem
        finally:
            backup.fechar()


def test_aviso_final_separa_o_que_nao_esta_no_backup():
    from telezapp.interface.importar_backup import texto_final
    assert texto_final((5, 3, 0)) == (
        "Importação concluída: 5 mensagens e 3 arquivos.")
    assert texto_final((0, 0, 41), 39) == (
        "Importação concluída: 0 mensagens e 0 arquivos. Arquivos que não "
        "estão no backup: 39. Arquivos que não puderam ser copiados: 2.")
    assert texto_final((0, 0, 3), 3).endswith("não estão no backup: 3.")
