"""Importar um backup do Android (montado e cifrado aqui)."""
import hashlib
import hmac
import os
import sqlite3
import zlib

import pytest
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from telezapp import config
from telezapp.armazenamento.banco import Banco
from telezapp.nucleo import importar
from telezapp.nucleo import modelos as m
from telezapp.nucleo.android import conversas, crypt15
from telezapp.nucleo.importar_backup import planejar

CHAVE = "0123456789abcdef" * 4
DATA = 1715535000          # 12/05/2024
MS = DATA * 1000


def _msgstore(raiz):
    caminho = os.path.join(raiz, "msgstore.db")
    con = sqlite3.connect(caminho)
    con.executescript("""
CREATE TABLE jid (_id INTEGER PRIMARY KEY, raw_string TEXT);
CREATE TABLE jid_map (lid_row_id INTEGER, jid_row_id INTEGER);
CREATE TABLE chat (_id INTEGER PRIMARY KEY, jid_row_id INTEGER, subject TEXT);
CREATE TABLE message (_id INTEGER PRIMARY KEY, chat_row_id INTEGER,
  key_id TEXT, from_me INTEGER, message_type INTEGER, text_data TEXT,
  timestamp INTEGER, starred INTEGER, sender_jid_row_id INTEGER);
CREATE TABLE message_media (message_row_id INTEGER, file_path TEXT,
  media_name TEXT, media_caption TEXT, file_size INTEGER,
  media_duration INTEGER);
CREATE TABLE message_quoted (message_row_id INTEGER, key_id TEXT);
CREATE TABLE message_location (message_row_id INTEGER, latitude REAL,
  longitude REAL, place_name TEXT);
INSERT INTO jid VALUES (1, '5511@s.whatsapp.net');
INSERT INTO jid VALUES (2, '123-456@g.us');
INSERT INTO jid VALUES (3, 'status@broadcast');
INSERT INTO jid VALUES (4, '5522@s.whatsapp.net');
INSERT INTO jid VALUES (5, '999@lid');
INSERT INTO jid_map VALUES (5, 1);
INSERT INTO chat VALUES (1, 1, NULL);
INSERT INTO chat VALUES (2, 2, 'Família');
INSERT INTO chat VALUES (3, 3, NULL);
INSERT INTO chat VALUES (4, 5, NULL);
INSERT INTO message_media VALUES (3, 'Media/Voz/x.opus', NULL, NULL, 9, 4);
INSERT INTO message_media VALUES (7, 'Media/Docs/DOC-1.pdf', 'conta.pdf',
  'segue', 3, 0);
INSERT INTO message_media VALUES (8, '../../segredo.txt', 'fora.txt', NULL,
  3, 0);
INSERT INTO message_quoted VALUES (2, 'S1');
""")
    con.executemany("INSERT INTO message VALUES (?,?,?,?,?,?,?,?,?)", [
        (1, 1, "S1", 0, 0, "oi", MS, 0, None),
        (2, 1, "S2", 1, 0, "veja http://a.com", MS + 10000, 1, None),
        (3, 1, "S3", 0, 2, None, MS + 20000, 0, None),
        (4, 1, "S4", 0, 7, "aviso", MS + 30000, 0, None),
        (5, 2, "G1", 0, 0, "olá grupo", MS + 40000, 0, 4),
        (6, 3, "T1", 0, 0, "status", MS, 0, None),
        (7, 4, "L1", 0, 9, None, MS + 50000, 0, None),
        (8, 4, "L2", 0, 9, None, MS + 60000, 0, None)])
    con.commit()
    con.close()
    with open(caminho, "rb") as f:
        return f.read()


def _cifrar(dados, chave=CHAVE, tipo=True):
    """Um .crypt15: tamanho, byte de tipo (nem sempre), cabecalho com o IV,
    conteudo comprimido e cifrado, e os 16 bytes do fim."""
    raiz = bytes.fromhex(chave)
    prk = hmac.new(bytes(32), raiz, hashlib.sha256).digest()
    aes = hmac.new(prk, b"backup encryption\x01", hashlib.sha256).digest()
    iv = bytes(range(16))
    cabecalho = b"\x1a\x12\x0a\x10" + iv          # campo 3 { campo 1: iv }
    inicio = bytes([len(cabecalho)]) + (b"\x01" if tipo else b"")
    return inicio + cabecalho + AESGCM(aes).encrypt(
        iv, zlib.compress(dados), None) + bytes(16)


def _montar(raiz, chave=CHAVE, midia=True, app="WhatsApp"):
    pasta = os.path.join(raiz, "copia", app)
    os.makedirs(os.path.join(pasta, "Databases"))
    with open(os.path.join(pasta, "Databases", conversas.BANCO), "wb") as f:
        f.write(_cifrar(_msgstore(raiz), chave))
    os.remove(os.path.join(raiz, "msgstore.db"))
    if midia:
        for rel, conteudo in (("Voz/x.opus", b"voz-voz!!"),
                              ("Docs/DOC-1.pdf", b"pdf")):
            alvo = os.path.join(pasta, "Media", rel)
            os.makedirs(os.path.dirname(alvo), exist_ok=True)
            with open(alvo, "wb") as f:
                f.write(conteudo)
    return pasta


def _sobras():
    return os.listdir(config.pasta_temporaria())


@pytest.mark.parametrize("acima", [False, True])
def test_importa_repete_e_desfaz(tmp_path, acima):
    pasta = _montar(str(tmp_path))
    with open(os.path.join(str(tmp_path), "segredo.txt"), "wb") as f:
        f.write(b"nao")
    b = Banco(str(tmp_path / "b.db"))
    ja_tinha = m.Mensagem("c", "5511@s.whatsapp.net", "S1", "Ana",
                          data=DATA, texto="oi")
    b.salvar_mensagens([ja_tinha])
    b.salvar_conversas([m.Conversa("c", ja_tinha.conversa_id, "Ana",
                                   "whatsapp", data=DATA)])
    nomes = {"5511@s.whatsapp.net": "Ana", "5522@s.whatsapp.net": "Bia"}
    if acima:                       # a pasta que contem a do WhatsApp
        pasta = os.path.dirname(pasta)
    backup = conversas.Backup(pasta, CHAVE, lambda j: nomes.get(j, ""))
    try:
        lista = backup.conversas()
        # o @lid e o telefone sao a mesma conversa; status fica de fora
        assert [(r.nome, r.quantidade) for r in lista] == [
            ("Ana", 5), ("Família", 1)]
        plano = planejar(backup, lista, b, "c")
        assert plano.repetidas == 1
        assert [c.id for c in plano.conversas] == ["123-456@g.us"]
        copiar = backup.anexos([a for _, a in plano.arquivos])
        ausentes = []
        r = importar.gravar(b, plano, str(tmp_path / "copia-antes"), copiar,
                            "android", plano.conversas, ausentes=ausentes)
    finally:
        backup.fechar()
    assert not _sobras()
    assert r == (5, 2, 1) and ausentes == ["L2"]    # nada de fora da pasta
    ana = b.mensagens("c", "5511@s.whatsapp.net")
    assert [x.id for x in ana] == ["S1", "S2", "S3", "L1", "L2"]
    assert ana[1].minha and ana[1].resposta_a == "S1"
    assert m.extras_de(ana[1])["favorita"]
    assert (ana[2].tipo, ana[2].segundos, ana[2].autor) == (m.VOZ, 4, "Ana")
    assert (ana[3].tipo, ana[3].nome_arquivo, ana[3].texto) == (
        m.DOCUMENTO, "conta.pdf", "segue")
    with open(b.midia("c", ana[2].conversa_id, "S3")[0], "rb") as f:
        assert f.read() == b"voz-voz!!"
    assert b.mensagens("c", "123-456@g.us")[0].autor == "Bia"

    quantas, _, sairam = importar.desfazer(b, "c", origem="android")
    assert quantas == 5 and sairam == ["123-456@g.us"]
    assert b.mensagens("c", "5511@s.whatsapp.net") == [ja_tinha]
    assert not b.midias("c")


def test_chave_errada_nao_deixa_banco_aberto(tmp_path):
    pasta = _montar(str(tmp_path))
    with pytest.raises(importar.ErroImportacao) as e:
        conversas.Backup(pasta, "f" * 64)
    assert e.value.codigo == "android:wrong_password"
    assert not _sobras()


def test_chave_e_copiada_em_grupos():
    agrupada = " ".join(CHAVE[i:i + 4] for i in range(0, 64, 4))
    assert crypt15.chave_valida(agrupada)
    assert crypt15.limpar_chave(agrupada) == CHAVE
    assert not crypt15.chave_valida(CHAVE[:-1])
    assert not crypt15.chave_valida("g" * 64)


@pytest.mark.parametrize("tipo", [True, False])
def test_os_dois_formatos_de_cabecalho(tmp_path, tipo):
    origem, destino = str(tmp_path / "a.crypt15"), str(tmp_path / "a.db")
    with open(origem, "wb") as f:
        f.write(_cifrar(crypt15.SQLITE + b"x" * 3_000_000, tipo=tipo))
    crypt15.decifrar(origem, destino, CHAVE)
    assert os.path.getsize(destino) == 3_000_000 + len(crypt15.SQLITE)


def test_acha_os_dois_aplicativos_ou_nenhum(tmp_path):
    _montar(str(tmp_path))
    _montar(str(tmp_path), app="WhatsApp Business", midia=False)
    pasta = str(tmp_path / "copia")
    assert set(conversas.achar(pasta)) == {"whatsapp", "business"}
    backup = conversas.Backup(pasta, CHAVE)
    assert backup.apps == ["whatsapp", "business"]
    backup.usar("business")
    assert backup.sem_midia and backup.conversas()
    backup.fechar()
    with pytest.raises(importar.ErroImportacao) as e:
        conversas.Backup(str(tmp_path / "nada"), CHAVE)
    assert e.value.codigo == "android:source_not_found"
    assert not _sobras()
