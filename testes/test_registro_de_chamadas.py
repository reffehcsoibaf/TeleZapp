# SPDX-License-Identifier: GPL-3.0-or-later
"""chamadas.log e as linhas sobre o som do outro lado parado."""
import logging

from telezapp import config
from telezapp.nucleo import chamadas as ch, relatos


def test_medidor_avisa_uma_vez_e_diz_quando_volta():
    t = [100.0]
    m = ch.MedidorDeParada(agora=lambda: t[0])
    assert m.parou() is None                    # o som nem começou
    assert m.resumo() == "nenhum quadro do outro lado"
    assert m.quadro() is None
    t[0] = 101.5
    assert m.quadro() is None
    t[0] = 104.0
    assert m.parou() is None                    # só 2,5 s
    t[0] = 104.6
    assert m.parou() == 1.5
    t[0] = 110.0
    assert m.parou() is None                    # uma vez por parada
    assert "o último 8.5 s antes do fim" in m.resumo()
    assert m.quadro() == 8.5
    assert m.quadros == 3


def test_so_as_linhas_de_chamada_vao_para_o_chamadas_log(tmp_path,
                                                         monkeypatch):
    monkeypatch.setattr(config, "pasta", lambda *p: str(tmp_path))
    h = config._registro_de_chamadas(logging.Formatter("%(name)s %(message)s"))
    try:
        for nome in ("telezapp.janela", "telezapp.chamadas",
                     "whatsmeow.Client.Chamadas", "whatsmeow.Client"):
            h.handle(logging.LogRecord(nome, logging.INFO, "", 0, "x", None,
                                       None))
    finally:
        h.close()
    linhas = (tmp_path / "chamadas.log").read_text("utf-8").splitlines()
    assert linhas == ["telezapp.chamadas x", "whatsmeow.Client.Chamadas x"]


def test_o_relato_leva_o_chamadas_log(tmp_path):
    (tmp_path / "chamadas.log").write_bytes(b"chamada\n")
    (tmp_path / "telezapp.log").write_bytes(b"resto\n")
    assert [n for n, _ in relatos.juntar_logs(str(tmp_path))] == [
        "chamadas.log", "telezapp.log"]
