"""A escolha do idioma na primeira tela do executável."""
import json
import os

from telezapp import config
from telezapp.nucleo import instalacao as ins

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))


def test_grava_em_pasta_nova_e_o_programa_le(tmp_path):
    pasta = tmp_path / "dados"
    assert ins.idioma_salvo(str(pasta)) is None
    ins.gravar_idioma(str(pasta), "pt-PT")
    assert ins.idioma_salvo(str(pasta)) == "pt-PT"
    cfg = config.Config(str(pasta / "config.json"))
    assert cfg.get("idioma_programa") == "pt-PT"
    assert cfg.get("idioma") == "programa"


def test_gravar_nao_mexe_no_resto_nem_em_arquivo_estragado(tmp_path):
    arq = tmp_path / "config.json"
    arq.write_text(json.dumps({"tamanho_letra": 150, "idioma": "pt-BR"}),
                   encoding="utf-8")
    ins.gravar_idioma(str(tmp_path), "pt-PT")
    assert json.loads(arq.read_text(encoding="utf-8")) == {
        "tamanho_letra": 150, "idioma": "pt-BR", "idioma_programa": "pt-PT"}
    arq.write_text("{quebrado", encoding="utf-8")
    ins.gravar_idioma(str(tmp_path), "pt-BR")
    assert arq.read_text(encoding="utf-8") == "{quebrado"


def test_instalador_leva_os_idiomas():
    with open(os.path.join(RAIZ, "ferramentas", "empacotar",
                           "Instalador.spec"), encoding="utf-8") as f:
        assert '"telezapp/idiomas"' in f.read()
