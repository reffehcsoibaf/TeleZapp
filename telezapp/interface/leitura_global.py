# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Fábio Scheffer Moraes
"""Ler conversas e mensagens por atalhos globais, sem abrir a janela.

O cursor e a propria selecao das listas da janela: ao voltar ao TeleZapp a
pessoa esta onde parou. Passar pelas conversas so escolhe; a conversa abre (e
e marcada como lida) na primeira tecla de mensagem. Conversas trancadas ficam
sempre de fora, mesmo liberadas pelo codigo: a fala sai em qualquer programa.
"""
import logging

import wx

from telezapp.nucleo import modelos as m
from telezapp.nucleo.traducao import n_, tr

log = logging.getLogger("telezapp.leitura_global")


# (chave do atalho, nome curto para o aviso de atalho ocupado, descricao)
ATALHOS = (
    ("ler_conversa_anterior", n_("ler a conversa anterior"),
     n_("Ler a conversa anterior sem abrir a janela")),
    ("ler_conversa_seguinte", n_("ler a próxima conversa"),
     n_("Ler a próxima conversa sem abrir a janela")),
    ("ler_mensagem_anterior", n_("ler a mensagem anterior"),
     n_("Ler a mensagem anterior sem abrir a janela")),
    ("ler_mensagem_seguinte", n_("ler a próxima mensagem"),
     n_("Ler a próxima mensagem sem abrir a janela")),
    ("ler_primeira_mensagem", n_("ler a primeira mensagem"),
     n_("Ler a primeira mensagem da lista sem abrir a janela")),
    ("ler_ultima_mensagem", n_("ler a última mensagem"),
     n_("Ler a última mensagem sem abrir a janela")),
    ("reproduzir_midia_global", n_("reproduzir a mídia da mensagem"),
     n_("Reproduzir a mídia da mensagem escolhida")),
)
CHAVES = tuple(a[0] for a in ATALHOS)

# quanto esperar o servico entregar as mensagens antes de falar o que ha
ESPERA_DAS_MENSAGENS_MS = 3000


class LeituraGlobal:
    """Parte da Janela: so usa as listas e os metodos dela."""

    _leitura_escolhida = None     # conversa escolhida pelas teclas de conversa
    _leitura_a_falar = None       # conversa aberta esperando o servico
    _tocar_ao_fundo = None        # audio pedido pelo atalho: sem janela

    def _leitura_global(self, chave):
        if chave in ("ler_conversa_anterior", "ler_conversa_seguinte"):
            self._ler_conversa(-1 if chave == "ler_conversa_anterior" else 1)
        else:
            self._ler_mensagem(chave)

    def _dizer(self, texto):
        self.fala.falar(texto, interromper=True, aviso=False)

    def _trancada_na_lista(self, chave):
        conv = self.indice.get(chave) or self._online_extras.get(chave)
        return bool(getattr(conv, "trancada", False))

    # ------------------------------------------------------------ conversas
    def _ler_conversa(self, passo):
        indices = [i for i, k in enumerate(self._chaves_conv)
                   if not self._trancada_na_lista(k)]
        if not indices:
            self._dizer(tr("Nenhuma conversa na lista."))
            return
        atual = self.lista_conv.GetSelection()
        if atual < 0:
            seguintes = indices
        elif passo > 0:
            seguintes = [i for i in indices if i > atual]
        else:
            seguintes = [i for i in reversed(indices) if i < atual]
        if seguintes:
            i, borda = seguintes[0], ""
        else:
            i = indices[-1] if passo > 0 else indices[0]
            borda = tr("Fim") if passo > 0 else tr("Início")
        mudou = i != atual
        if mudou:
            self.lista_conv.SetSelection(i)
        self._leitura_escolhida = self._chaves_conv[i]
        # com a lista em foco o leitor de tela ja le a linha que mudou
        if mudou and self.IsActive() and self.FindFocus() is self.lista_conv:
            return
        texto = self._rotulos_conv[i]
        self._dizer("%s. %s" % (borda, texto) if borda else texto)

    # ------------------------------------------------------------ mensagens
    def _conversa_para_ler(self):
        """A conversa das teclas de mensagem: depois das teclas de conversa,
        a selecionada na lista; senao a aberta; sem nenhuma, a selecionada."""
        chave = self.atual
        if chave is None or self._leitura_escolhida is not None:
            i = self.lista_conv.GetSelection()
            if 0 <= i < len(self._chaves_conv):
                chave = self._chaves_conv[i]
        if chave in self._irma_de:
            chave = self._irma_de[chave]
        return chave

    def _abrir_para_ler(self, chave):
        """Abre a conversa sem mexer no foco. False (ja avisado) se nao da
        para abrir por fora da janela."""
        conv = self.indice.get(chave)
        if conv is None or self._topicos_de(conv):
            self._dizer(tr("Este item só abre na janela do TeleZapp."))
            return False
        if self._modais_abertos():
            self._dizer(tr("O TeleZapp está com uma janela aberta. Volte a "
                           "ele para fechá-la."))
            return False
        if self.atual is not None:
            if (self._gravacao_rapida is not None or self.anexos
                    or self.editando is not None or self.resposta_a is not None
                    or self.modo_msg):
                self._dizer(tr("A conversa aberta tem algo em andamento "
                               "(resposta, edição, anexo, gravação ou "
                               "seleção). Volte ao TeleZapp para concluir ou "
                               "cancelar."))
                return False
            # o que a pessoa deixou na conversa que estava aberta
            self._guardar_posicao()
            texto = self.caixa.GetValue()
            if texto.strip():
                self.rascunhos[self.atual] = texto
            else:
                self.rascunhos.pop(self.atual, None)
        self._abrir_conversa(conv, dar_foco=False)
        return self.atual == chave

    def _ler_mensagem(self, acao):
        chave = self._conversa_para_ler()
        conv = self.indice.get(chave) if chave is not None else None
        if chave is None or (conv is None and chave not in self._comunidades):
            self._dizer(tr("Nenhuma conversa escolhida."))
            return
        if conv is not None and any(map(self._trancada_na_lista, [chave] + [
                c.chave for c in self._irmas.get(chave, [])])):
            self._dizer(tr("Nenhuma conversa escolhida."))
            return
        abriu = chave != self.atual
        if abriu:
            if not self._abrir_para_ler(chave):
                return
        else:
            self._avisar_leitura_pendente()     # quem le aqui, leu
        self._leitura_escolhida = None
        if acao == "reproduzir_midia_global" and not abriu:
            self._leitura_a_falar = None
            self._reproduzir_da_leitura()
            return
        total = self.lista_msgs.GetCount()
        if acao in ("ler_primeira_mensagem", "ler_ultima_mensagem"):
            self._leitura_a_falar = None
            self.selecao_automatica = False
            i = 0 if acao == "ler_primeira_mensagem" else total - 1
            self._ir_para_mensagem(i, abriu)
            return
        if abriu:
            # a primeira tecla diz onde a conversa abriu, sem andar
            if self.esperando_servidor:
                self._leitura_a_falar = chave
                wx.CallLater(ESPERA_DAS_MENSAGENS_MS,
                             self._falar_a_aberta, chave)
                return
            self._ir_para_mensagem(self.lista_msgs.GetSelection(), True)
            return
        self._leitura_a_falar = None
        self.selecao_automatica = False
        atual = self.lista_msgs.GetSelection()
        i = atual + (-1 if acao == "ler_mensagem_anterior" else 1)
        if i < 0:
            if self.mapa == [None]:
                self._ir_para_mensagem(0, False)
            else:
                self._mais_antigas()        # como Home na primeira da lista
            return
        if i >= total:
            self._ir_para_mensagem(total - 1, False, tr("Fim"))
            return
        self._ir_para_mensagem(i, False)

    def _ir_para_mensagem(self, i, abriu, borda=""):
        if not 0 <= i < self.lista_msgs.GetCount():
            return
        mudou = i != self.lista_msgs.GetSelection()
        if mudou:
            self.lista_msgs.SetSelection(i)
            self._atualizar_botoes()
        if (mudou and not abriu and self.IsActive()
                and self.FindFocus() is self.lista_msgs):
            return
        partes = []
        if abriu:
            conv = self.indice.get(self.atual)
            partes.append(conv.nome if conv is not None else "")
        partes.append(borda)
        partes.append(self.lista_msgs.GetString(i))
        self._dizer(". ".join(p for p in partes if p))

    def _reproduzir_da_leitura(self):
        """Audio e voz tocam ao fundo (de novo: pausa e continua). Video so
        toca no player, entao a janela vem para a frente."""
        x = self._mensagem_selecionada()
        if x is not None and x.tipo == m.FIGURINHA and x.segundos:
            self._tocar_audio_da_figurinha(x)
            return
        if x is None or x.tipo not in (m.VOZ, m.AUDIO, m.VIDEO):
            self._dizer(tr("Esta mensagem não tem áudio nem vídeo para "
                           "reproduzir."))
            return
        if x.tipo == m.VIDEO:
            self._mostrar_da_bandeja()
        else:
            # a pergunta de arquivo grande ficaria escondida atras do programa
            limite = int(self.cfg.get("midias_confirmar_mb") or 0) * 1048576
            if (x.tamanho and x.tamanho > limite and self.midias is not None
                    and not self.midias.caminho(x) and not self.IsActive()):
                self._dizer(tr("Esta mídia é grande. Volte ao TeleZapp para "
                               "baixar."))
                return
            self._tocar_ao_fundo = x.chave
        self._abrir_midia(x=x)

    def _falar_a_aberta(self, chave):
        """O servico entregou as mensagens (ou o prazo passou): diz onde a
        conversa recem-aberta ficou."""
        if self._leitura_a_falar != chave or self.atual != chave:
            return
        self._leitura_a_falar = None
        self._ir_para_mensagem(self.lista_msgs.GetSelection(), True)
