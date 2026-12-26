# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Fábio Scheffer Moraes
"""Os dialogos de importar uma conversa exportada pelo WhatsApp e de desfazer
a importacao. O trabalho pesado fica em nucleo/importar.py, fora da tela."""
import logging
import os
import threading
import time

import wx

from telezapp import NOME, config
from telezapp.interface.progresso import JanelaDeProgresso
from telezapp.nucleo import importar as nucleo
from telezapp.nucleo.traducao import tr

log = logging.getLogger("telezapp.importar")


def serve(conv):
    """So conversas do WhatsApp (e dele que vem o arquivo)."""
    return conv is not None and conv.servico == "whatsapp" and \
        conv.tipo in ("privada", "grupo")


ESPERA_PARA_MOSTRAR = 0.4     # trabalho mais curto nem abre a janela
AVISO_DE_ESPERA = 15          # sem porcentagem, diz que continua vivo


def escolher(janela, titulo, pergunta, opcoes, selecionado=0):
    """Uma lista para escolher um item, ou None. A pergunta e o rotulo (criado
    antes) e o nome da lista: o leitor de tela a fala junto com o item."""
    with wx.Dialog(janela, title=titulo,
                   style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER) as dlg:
        lay = wx.BoxSizer(wx.VERTICAL)
        lay.Add(wx.StaticText(dlg, label=pergunta), 0, wx.ALL, 10)
        lista = wx.ListBox(dlg, choices=opcoes, size=(460, 260),
                           name=pergunta)
        lay.Add(lista, 1, wx.LEFT | wx.RIGHT | wx.EXPAND, 10)
        linha = wx.BoxSizer(wx.HORIZONTAL)
        ok = wx.Button(dlg, wx.ID_OK, "OK")
        ok.SetDefault()
        linha.Add(ok, 0, wx.RIGHT, 8)
        linha.Add(wx.Button(dlg, wx.ID_CANCEL, tr("&Cancelar")), 0)
        lay.Add(linha, 0, wx.ALL | wx.ALIGN_RIGHT, 10)
        lista.Bind(wx.EVT_LISTBOX_DCLICK, lambda e: dlg.EndModal(wx.ID_OK))
        dlg.SetSizerAndFit(lay)
        dlg.CentreOnParent()
        lista.SetSelection(selecionado)
        lista.SetFocus()
        if dlg.ShowModal() != wx.ID_OK:
            return None
        return lista.GetSelection()


def avisar(janela, titulo, texto):
    """O resultado numa caixa: uma fala solta se perde facil."""
    wx.MessageBox(texto, titulo, wx.OK | wx.ICON_INFORMATION, janela)


class Andamento:
    """O que o trabalho em segundo plano conta para a janela de progresso. So
    guarda; quem mostra e a thread da tela, de tempos em tempos."""

    def __init__(self):
        self.atual = ("", None, None)          # (etapa, feitos, total)

    def __call__(self, etapa, feitos=None, total=None):
        self.atual = (etapa, feitos, total)


def _acompanhar(janela, titulo, etapa, andamento):
    """Janela com barra de progresso enquanto o trabalho roda. Devolve a funcao
    que a fecha."""
    inicio = time.monotonic()
    barra, chamada, falou = [None], [None], [inicio]

    def falar(texto):
        janela.fala.falar(texto, interromper=True)

    def tique():
        agora = time.monotonic()
        nova, feitos, total = andamento.atual
        nova = nova or etapa
        if barra[0] is None and agora - inicio >= ESPERA_PARA_MOSTRAR:
            # ao abrir, o leitor de tela le o titulo e a etapa sozinho
            barra[0] = JanelaDeProgresso(janela, titulo, nova, falar=falar)
            barra[0].mostrar()
        if barra[0] is not None and barra[0].aberta:
            barra[0].atualizar(feitos * 100 // total if total else None, nova)
            if total:
                # na tela, para quem quiser ler; nao e falado a cada avanco
                barra[0].rotulo.SetLabel(tr("%s %d de %d.") %
                                         (nova, feitos, total))
                falou[0] = agora
            elif agora - falou[0] >= AVISO_DE_ESPERA:
                falou[0] = agora
                falar(tr("Ainda trabalhando. %s") % nova)
        chamada[0] = wx.CallLater(200, tique)
    chamada[0] = wx.CallLater(200, tique)

    def fechar():
        chamada[0].Stop()
        if barra[0] is not None:
            barra[0].fechar()
    return fechar


def _conferir(janela, conv, titulo):
    """O que impede o comando vira caixa: uma fala logo depois de o menu
    fechar e cortada, e o comando parecia nao fazer nada."""
    if conv is None:
        motivo, texto = "sem conversa", tr(
            "Abra uma conversa ou um grupo do WhatsApp e acione de novo.")
    elif not serve(conv):
        motivo, texto = "conversa de outro tipo", tr(
            "Só conversas e grupos do WhatsApp podem receber uma conversa "
            "exportada. A conversa atual é %s. Abra uma do WhatsApp e acione "
            "de novo.") % conv.nome
    elif getattr(janela, "_importando", False):
        motivo, texto = "outra em andamento", tr(
            "Ainda estou importando. Aguarde o aviso.")
    else:
        return True
    log.info("importação de conversa não começou: %s", motivo)
    avisar(janela, titulo, texto)
    return False


def _em_segundo_plano(janela, trabalho, depois, titulo, etapa,
                      andamento=None):
    """Roda `trabalho` fora da tela, com a janela de progresso, e chama
    `depois(resultado)` nela; um erro vira aviso."""
    janela._importando = True
    fechar = _acompanhar(janela, titulo, etapa, andamento or Andamento())

    def rodar():
        try:
            resultado, erro = trabalho(), ""
        except nucleo.ErroImportacao as e:
            resultado, erro = None, tr(nucleo.ERROS[e.codigo])
        except Exception as e:
            log.exception("erro ao importar a conversa")
            resultado, erro = None, tr("Não consegui importar: %s") % e
        wx.CallAfter(chegou, resultado, erro)

    def chegou(resultado, erro):
        janela._importando = False
        fechar()
        if erro:
            wx.MessageBox(erro, NOME, wx.OK | wx.ICON_WARNING, janela)
            return
        depois(resultado)
    threading.Thread(target=rodar, daemon=True, name="importar").start()


def importar(janela, conv):
    titulo = tr("Importar conversa")
    if not _conferir(janela, conv, titulo):
        return
    if wx.MessageBox(
            tr("A importação vai para a conversa com %s. Para usar outra, "
               "cancele, abra a outra conversa e acione de novo.") % conv.nome,
            titulo, wx.OK | wx.CANCEL | wx.ICON_INFORMATION, janela) != wx.OK:
        return
    with wx.FileDialog(
            janela, tr("Conversa exportada de %s") % conv.nome,
            wildcard=tr("Conversa exportada (*.zip;*.txt)|*.zip;*.txt"),
            style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST) as dlg:
        if dlg.ShowModal() != wx.ID_OK:
            return
        caminho = dlg.GetPath()
    _em_segundo_plano(janela, lambda: nucleo.ler(caminho),
                      lambda exp: _quem_sou(janela, conv, exp),
                      tr("Importar conversa"), tr("Lendo o arquivo..."))


def _quem_sou(janela, conv, exportacao):
    nomes = exportacao.nomes
    escolhas = nomes + [tr("Nenhum: não escrevi nesta conversa")]
    meu = next((i for i, nome in enumerate(nomes) if nome != conv.nome), 0)
    i = escolher(janela, tr("Importar conversa"),
                 tr("Qual destes nomes é o seu no arquivo?"), escolhas, meu)
    if i is None:
        return
    meu_nome = nomes[i] if i < len(nomes) else ""

    def planejar():
        existentes = janela.banco.mensagens(conv.conta_id, conv.id, 10 ** 9)
        return nucleo.planejar(exportacao, conv, meu_nome, existentes)
    _em_segundo_plano(janela, planejar, lambda plano:
                      _confirmar(janela, conv, exportacao, plano),
                      tr("Importar conversa"),
                      tr("Comparando com as mensagens guardadas..."))


def _confirmar(janela, conv, exportacao, plano):
    if not plano.novas and not plano.arquivos:
        wx.MessageBox(tr("Todas as mensagens do arquivo já estão nesta "
                         "conversa. Nada foi importado."), NOME,
                      wx.OK | wx.ICON_INFORMATION, janela)
        return
    texto = tr("Conversa de destino: %s.\nMensagens novas: %d.\nJá estavam "
               "guardadas: %d.\nArquivos no pacote: %d.\n\nAs mensagens já "
               "guardadas não mudam, e a importação pode ser desfeita. "
               "Importar?") % (conv.nome, len(plano.novas), plano.repetidas,
                               len(plano.arquivos))
    if wx.MessageBox(texto, tr("Importar conversa"),
                     wx.YES_NO | wx.ICON_QUESTION, janela) != wx.YES:
        return
    pasta = os.path.join(config.pasta_da_conta(conv.conta_id), "importacao")
    andamento = Andamento()
    _em_segundo_plano(
        janela,
        lambda: nucleo.executar(
            janela.banco, exportacao, plano, pasta,
            lambda i, n: andamento(tr("Copiando os arquivos..."), i, n)),
        lambda r: _fim(janela, conv, r), tr("Importar conversa"),
        tr("Gravando as mensagens..."), andamento)


def _fim(janela, conv, resultado):
    mensagens, arquivos, falharam = resultado
    if janela.atual == conv.chave:
        janela._abrir_conversa(conv, dar_foco=False)
    texto = tr("Importação concluída: %d mensagens e %d arquivos.") % (
        mensagens, arquivos)
    if falharam:
        texto += " " + tr("Arquivos que não consegui copiar: %d.") % falharam
    avisar(janela, tr("Importar conversa"), texto)


def desfazer(janela, conv):
    if not _conferir(janela, conv, tr("Desfazer importação")):
        return
    if janela.banco.ultima_importacao(conv.conta_id, conv.id) is None:
        avisar(janela, tr("Desfazer importação"),
               tr("Esta conversa não tem importação para desfazer."))
        return
    if wx.MessageBox(
            tr("Tirar o que a última importação pôs na conversa com %s?") %
            conv.nome, tr("Desfazer importação"),
            wx.YES_NO | wx.NO_DEFAULT | wx.ICON_QUESTION, janela) != wx.YES:
        return

    def depois(resultado):
        quantas, chaves, _ = resultado
        janela._tirar_da_memoria(chaves)
        avisar(janela, tr("Desfazer importação"),
               tr("Importação desfeita: %d mensagens retiradas.") % quantas)
    _em_segundo_plano(
        janela,
        lambda: nucleo.desfazer(janela.banco, conv.conta_id, conv.id), depois,
        tr("Desfazer importação"), tr("Desfazendo. Aviso quando terminar."))
