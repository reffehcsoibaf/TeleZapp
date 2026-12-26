"""Importar uma conversa exportada pelo WhatsApp."""
import os
import time
import zipfile

import pytest

from telezapp.armazenamento.banco import Banco
from telezapp.nucleo import importar
from telezapp.nucleo import modelos as m

CONV = m.Conversa("c", "5511@s.whatsapp.net", "Ana", "whatsapp")
ANDROID = (
    "12/05/2024 14:30 - As mensagens são protegidas com criptografia.\n"
    "12/05/2024 14:30 - Ana: oi\n"
    "12/05/2024 14:30 - Ana: oi\n"
    "12/05/2024 14:31 - Fábio: tudo *bem*?\n"
    "segunda linha\n"
    "12/05/2024 14:32 - Ana: \u200eIMG-001.jpg (arquivo anexado)\n"
    "olha só\n"
    "12/05/2024 14:33 - Fábio: PTT-002.opus (arquivo anexado)\n"
    "13/05/2024 09:00 - Ana adicionou Bia\n")


def _zip(tmp_path, texto=ANDROID):
    caminho = str(tmp_path / "Conversa do WhatsApp com Ana.zip")
    with zipfile.ZipFile(caminho, "w") as z:
        z.writestr("_chat.txt", texto)
        z.writestr("IMG-001.jpg", b"foto" * 10)
        z.writestr("PTT-002.opus", b"voz" * 10)
    return caminho


def _quando(hora, minuto, segundo=0):
    return time.mktime((2024, 5, 12, hora, minuto, segundo, 0, 0, -1))


def test_le_o_formato_do_android(tmp_path):
    exp = importar.ler(_zip(tmp_path))
    assert exp.nomes == ["Ana", "Fábio"]
    assert [x.corpo for x in exp.linhas][:3] == [
        "oi", "oi", "tudo *bem*?\nsegunda linha"]
    assert exp.linhas[0].data == _quando(14, 30)
    assert len(exp.linhas) == 5          # os avisos do WhatsApp ficam fora


def test_le_o_formato_do_iphone(tmp_path):
    arq = tmp_path / "_chat.txt"
    arq.write_text("\u200e[12/05/24, 2:30:05 PM] Ana: oi\n"
                   "[12/05/24, 14:31:00] Ana: \u200e<anexado: f.jpg>\n",
                   encoding="utf-8")
    exp = importar.ler(str(arq))
    assert exp.linhas[0].data == _quando(14, 30, 5)
    plano = importar.planejar(exp, CONV, "", [])
    assert [(x.tipo, x.nome_arquivo) for x in plano.novas] == [
        (m.TEXTO, ""), (m.FOTO, "f.jpg")]


def test_arquivo_que_nao_e_conversa(tmp_path):
    arq = tmp_path / "x.txt"
    arq.write_text("lista de compras", encoding="utf-8")
    with pytest.raises(importar.ErroImportacao) as e:
        importar.ler(str(arq))
    assert e.value.codigo == "formato"
    ruim = tmp_path / "x.zip"
    ruim.write_bytes(b"nada")
    with pytest.raises(importar.ErroImportacao) as e:
        importar.ler(str(ruim))
    assert e.value.codigo == "danificado"


def test_o_que_ja_esta_guardado_nao_entra_de_novo(tmp_path):
    exp = importar.ler(_zip(tmp_path))
    guardadas = [
        m.Mensagem("c", CONV.id, "A", "Ana", data=_quando(14, 30, 7),
                   texto="oi"),
        m.Mensagem("c", CONV.id, "B", minha=True, data=_quando(14, 31, 50),
                   texto="tudo bem?\nsegunda linha"),
        m.Mensagem("c", CONV.id, "C", "Ana", data=_quando(14, 32, 1),
                   tipo=m.FOTO, texto="olha só")]
    plano = importar.planejar(exp, CONV, "Fábio", guardadas)
    # o segundo "oi" e a voz faltavam
    assert [(x.tipo, x.minha) for x in plano.novas] == [
        (m.TEXTO, False), (m.VOZ, True)]
    assert plano.repetidas == 3
    assert [(x.id, n) for x, n in plano.arquivos][0] == ("C", "IMG-001.jpg")


def test_importar_repetir_e_desfazer(tmp_path):
    b = Banco(str(tmp_path / "b.db"))
    antiga = m.Mensagem("c", CONV.id, "A", "Ana", data=_quando(14, 30, 7),
                        texto="oi")
    b.salvar_mensagens([antiga])
    exp = importar.ler(_zip(tmp_path))
    plano = importar.planejar(exp, CONV, "Fábio", b.mensagens("c", CONV.id))
    r = importar.executar(b, exp, plano, str(tmp_path / "copia"))
    assert r == (4, 2, 0)
    assert (tmp_path / "copia" / importar.COPIA_ANTES).exists()
    todas = b.mensagens("c", CONV.id)
    assert len(todas) == 5 and b.mensagem("c", CONV.id, "A") == antiga
    caminhos = [linha[3] for linha in b.midias("c")]
    assert len(caminhos) == 2 and all(os.path.isfile(x) for x in caminhos)
    # o celular so e consultado a partir de mensagens de verdade
    assert b.mensagem_mais_antiga("c", CONV.id).id == "A"
    assert b.data_mais_antiga("c", CONV.id) == antiga.data

    outra = importar.planejar(exp, CONV, "Fábio", todas)
    assert not outra.novas and outra.repetidas == 5

    quantas, _, _ = importar.desfazer(b, "c", CONV.id)
    assert quantas == 4
    assert [x.id for x in b.mensagens("c", CONV.id)] == ["A"]
    assert not b.midias("c") and not any(os.path.exists(x) for x in caminhos)
    assert b.ultima_importacao("c", CONV.id) is None


def test_arquivo_devolvido_a_mensagem_guardada_sai_ao_desfazer(tmp_path):
    b = Banco(str(tmp_path / "b.db"))
    foto = m.Mensagem("c", CONV.id, "C", "Ana", data=_quando(14, 32, 1),
                      tipo=m.FOTO)
    b.salvar_mensagens([foto])
    exp = importar.ler(_zip(tmp_path))
    plano = importar.planejar(exp, CONV, "Fábio", b.mensagens("c", CONV.id))
    importar.executar(b, exp, plano, str(tmp_path / "copia"))
    assert os.path.isfile(b.midia("c", CONV.id, "C")[0])
    importar.desfazer(b, "c", CONV.id)
    assert b.midia("c", CONV.id, "C") is None
    assert [x.id for x in b.mensagens("c", CONV.id)] == ["C"]
