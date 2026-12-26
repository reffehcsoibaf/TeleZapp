# SPDX-License-Identifier: GPL-3.0-or-later
"""Titulo da janelinha de gravacao com o tempo decorrido (wx simulado)."""
import sys
import time

from testes import wx_falso

sys.modules["wx"] = wx_falso

from telezapp.interface import dialogos  # noqa: E402


class GravadorFalso:
    def __init__(self, segundos=0.0, origem="microfone"):
        self._segundos = segundos
        self.origem = origem
        self.iniciado = False
        self.parado = False
        self.cancelado = False
        self.pausado = False
        self.microfone_disponivel = True
        self.estourou_limite = False
        self.descartar_ate = "nao chamado"

    @property
    def decorrido(self):
        return self._segundos

    @property
    def gravando(self):
        return self.iniciado and not self.parado

    def iniciar(self, descartar_ate=None):
        self.iniciado = True
        self.descartar_ate = descartar_ate

    def pausar(self):
        self.pausado = True

    def continuar(self, descartar_ate=None):
        self.pausado = False

    def parar(self):
        self.parado = True
        return type("Gravacao", (), {"segundos": self._segundos,
                                      "silenciosa": False,
                                      "caminho": "voz.ogg"})()

    def cancelar(self):
        self.cancelado = True


class FalaFalsa:
    def __init__(self):
        self.ditos = []

    def falar(self, texto, interromper=False):
        self.ditos.append(texto)


def _abrir(monkeypatch, gravadores, ao_tempo=None, abertura=None,
           resultados=None):
    # a abertura em segundo plano, por padrao, conclui na hora; `abertura`
    # pode segurar o retorno para testar parar/pausar/descartar abrindo
    def iniciar_na_hora(g, depois, descartar_ate=None):
        g.iniciar(descartar_ate=descartar_ate)
        depois(None)
    monkeypatch.setattr(dialogos, "iniciar_em_segundo_plano",
                        abertura or iniciar_na_hora)
    fala = FalaFalsa()
    antes = len(wx_falso.criados)
    dlg = dialogos.gravar_voz(
        None, lambda: gravadores.pop(0), "Gravar voz", "Instrução", fala,
        ao_terminar=(resultados.append if resultados is not None
                     else lambda _r: None),
        ocultar=lambda _d: None, ao_tempo=ao_tempo)
    novos = wx_falso.criados[antes:]
    botoes = {b.GetLabel(): b for b in novos
              if isinstance(b, wx_falso.Button)}
    return dlg, botoes


def _apertar(botoes, rotulo):
    botoes[rotulo].ligacoes[wx_falso.EVT_BUTTON]()


def _tick(dlg):
    dlg.ligacoes[wx_falso.EVT_TIMER]()


def test_titulo_com_segundos_e_pausa(monkeypatch):
    g = GravadorFalso()
    dlg, botoes = _abrir(monkeypatch, [g])
    assert dlg.GetTitle() == "Gravar voz"

    _apertar(botoes, "&Gravar")
    assert dlg.GetTitle() == "Gravando - 0 segundos"

    g._segundos = 12.7
    _tick(dlg)
    assert dlg.GetTitle() == "Gravando - 12 segundos"

    _apertar(botoes, "Pausa&r")
    assert dlg.GetTitle() == "Pausado - 12 segundos"
    _tick(dlg)
    assert dlg.GetTitle() == "Pausado - 12 segundos"

    _apertar(botoes, "Pausa&r")
    assert dlg.GetTitle() == "Gravando - 12 segundos"
    g._segundos = 13.9
    _tick(dlg)
    assert dlg.GetTitle() == "Gravando - 13 segundos"


def test_titulo_volta_ao_original_ao_parar(monkeypatch):
    g = GravadorFalso()
    dlg, botoes = _abrir(monkeypatch, [g])
    _apertar(botoes, "&Gravar")
    g._segundos = 5.9
    _tick(dlg)
    assert dlg.GetTitle() == "Gravando - 5 segundos"

    _apertar(botoes, "&Parar de gravar")
    assert dlg.GetTitle() == "Gravar voz"


def test_titulo_volta_ao_original_ao_descartar(monkeypatch):
    g = GravadorFalso()
    dlg, botoes = _abrir(monkeypatch, [g])
    _apertar(botoes, "&Gravar")
    g._segundos = 3.0
    _tick(dlg)
    assert dlg.GetTitle() == "Gravando - 3 segundos"

    _apertar(botoes, "&Descartar")
    assert dlg.GetTitle() == "Gravar voz"
    assert g.cancelado


def test_titulo_volta_ao_original_com_conversao_em_segundo_plano(monkeypatch):
    convertidas = []
    monkeypatch.setattr(dialogos, "parar_em_segundo_plano",
                        lambda g, depois: convertidas.append(g))
    g = GravadorFalso()
    dlg, botoes = _abrir(monkeypatch, [g])
    _apertar(botoes, "&Gravar")
    g._segundos = 25.0

    _apertar(botoes, "&Parar de gravar")
    assert dlg.GetTitle() == "Gravar voz"
    assert convertidas == [g]


def test_avisa_a_janela_principal_do_tempo(monkeypatch):
    tempos = []
    g = GravadorFalso()
    dlg, botoes = _abrir(monkeypatch, [g], ao_tempo=tempos.append)
    assert tempos == []

    _apertar(botoes, "&Gravar")
    assert tempos[-1] == (0, False)
    g._segundos = 8.9
    _tick(dlg)
    assert tempos[-1] == (8, False)
    _apertar(botoes, "Pausa&r")
    assert tempos[-1] == (8, True)
    _apertar(botoes, "Pausa&r")
    assert tempos[-1] == (8, False)
    _apertar(botoes, "&Parar de gravar")
    assert tempos[-1] is None


def _abertura_segurada():
    """Segura o retorno da abertura: devolve (funcao, lista de retornos)."""
    retornos = []

    def abertura(g, depois, descartar_ate=None):
        g.iniciar(descartar_ate=descartar_ate)
        retornos.append(depois)
    return abertura, retornos


def test_gravar_microfone_sem_espera_nem_descarte(monkeypatch):
    dormidas = []
    monkeypatch.setattr(dialogos.time, "sleep", dormidas.append)
    g = GravadorFalso()
    _dlg, botoes = _abrir(monkeypatch, [g])
    _apertar(botoes, "&Gravar")
    assert dormidas == []               # nada de sleep na thread da janela
    assert g.iniciado
    assert g.descartar_ate is None      # microfone puro: desde o 1o quadro


def test_gravar_som_do_computador_descarta_so_o_bipe(monkeypatch):
    monkeypatch.setattr(dialogos, "duracao_do_som", lambda _t: 0.27)
    g = GravadorFalso(origem="som_e_microfone")
    _dlg, botoes = _abrir(monkeypatch, [g])
    antes = time.monotonic()
    _apertar(botoes, "&Gravar")
    assert g.iniciado
    # descarte ancorado no aperto, ate o fim real do bipe + margem
    assert antes + 0.30 < g.descartar_ate < antes + 0.40


def test_descartar_durante_a_abertura_sem_fantasma(monkeypatch):
    abertura, retornos = _abertura_segurada()
    resultados = []
    g = GravadorFalso()
    dlg, botoes = _abrir(monkeypatch, [g], abertura=abertura,
                         resultados=resultados)
    _apertar(botoes, "&Gravar")
    _apertar(botoes, "&Descartar")
    assert resultados == [None]
    assert not g.cancelado              # ainda abrindo: nao trava esperando
    retornos[0](None)                   # a abertura termina depois
    for _ in range(100):                # o fechamento roda em segundo plano
        if g.cancelado:
            break
        time.sleep(0.01)
    assert g.cancelado                  # captura fechada em silencio


def test_parar_durante_a_abertura_para_ao_abrir(monkeypatch):
    abertura, retornos = _abertura_segurada()
    g = GravadorFalso(segundos=2.0)
    dlg, botoes = _abrir(monkeypatch, [g], abertura=abertura)
    _apertar(botoes, "&Gravar")
    _apertar(botoes, "&Parar de gravar")
    assert not g.parado
    retornos[0](None)
    assert g.parado
    assert dlg.GetTitle() == "Gravar voz"


def test_pausar_durante_a_abertura_pausa_ao_abrir(monkeypatch):
    abertura, retornos = _abertura_segurada()
    g = GravadorFalso(segundos=1.0)
    dlg, botoes = _abrir(monkeypatch, [g], abertura=abertura)
    _apertar(botoes, "&Gravar")
    _apertar(botoes, "Pausa&r")
    retornos[0](None)
    assert g.pausado
    assert dlg.GetTitle() == "Pausado - 1 segundos"
    _apertar(botoes, "Pausa&r")         # continuar segue como antes
    assert not g.pausado
    assert dlg.GetTitle() == "Gravando - 1 segundos"


def test_erro_na_abertura_volta_ao_inicio(monkeypatch):
    abertura, retornos = _abertura_segurada()
    g, outro = GravadorFalso(), GravadorFalso()
    dlg, botoes = _abrir(monkeypatch, [g, outro], abertura=abertura)
    _apertar(botoes, "&Gravar")
    antes = len(wx_falso.mensagens)
    retornos[0](dialogos.ErroGravacao("sem microfone"))
    assert wx_falso.mensagens[antes:] == ["sem microfone"]
    assert dlg.GetTitle() == "Gravar voz"
    _apertar(botoes, "&Gravar")         # da para tentar de novo
    retornos[1](None)
    assert outro.iniciado
    assert dlg.GetTitle() == "Gravando - 0 segundos"
