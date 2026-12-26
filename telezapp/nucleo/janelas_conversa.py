# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Fábio Scheffer Moraes
"""Registro das conversas abertas: onde cada conversa esta aberta.

Etapa 1 da janela separada (ver o estudo de arquitetura): ainda nao ha
janela nova, so a fronteira. Este registro e o unico lugar que sabe em
que janela cada conversa esta aberta -- a principal ou, nas proximas
etapas, uma janela separada -- e guarda os rascunhos (texto nao enviado
de cada conversa) num lugar so, para a mesma conversa nao ter um
rascunho em cada janela.

Aqui ficam so as regras, sem wxPython: a janela principal continua sendo
a unica ouvinte do barramento de eventos e, nas proximas etapas,
distribui cada evento para a janela que o registro indicar. O painel de
conversa (etapa 2) pede a janela principal, por uma interface pequena:
o provedor da conta, o banco, a fala e os sons, abrir outra conversa e
fechar-se. Nenhuma janela separada ouve o barramento diretamente.

Regras aprovadas:

- Uma conversa aberta por vez em cada janela, e uma janela por conversa.
- Pedir para abrir uma conversa que ja esta aberta traz a janela dela
  para frente, em vez de abrir outra igual.
- Pedir a janela separada de uma conversa aberta na principal move a
  conversa para a separada. O contrario nao move: pedir na principal
  uma conversa aberta em janela separada so traz a separada para frente.
- Fechar uma janela libera a conversa, que pode ser aberta de novo.
"""

# destino da conversa aberta na janela principal; qualquer outro destino
# e o objeto da janela separada (ou um nome dela, nos testes)
PRINCIPAL = "principal"

# decisoes de pedir_abertura
ABRIR = "abrir"                        # nao estava aberta: abrir no destino
TRAZER_PARA_FRENTE = "trazer_para_frente"  # ja aberta: mostrar a janela dela
MOVER = "mover"                        # estava na principal: mover p/ separada


class RegistroConversasAbertas:
    """Chave da conversa -> onde ela esta aberta, mais os rascunhos."""

    def __init__(self):
        self._onde = {}        # chave -> destino (PRINCIPAL ou a janela)
        self.rascunhos = {}    # chave -> texto nao enviado (so em memoria)

    # ------------------------------------------------------------- consulta
    def onde(self, chave):
        """Onde a conversa esta aberta, ou None se nao esta aberta."""
        return self._onde.get(chave)

    def aberta(self, chave):
        return chave in self._onde

    def chaves(self):
        """As chaves de todas as conversas abertas, em qualquer janela."""
        return list(self._onde)

    def na_principal(self):
        """A chave da conversa aberta na janela principal, ou None."""
        for chave, destino in self._onde.items():
            if destino == PRINCIPAL:
                return chave
        return None

    def separadas(self):
        """Chave -> janela separada, so das conversas fora da principal."""
        return {chave: destino for chave, destino in self._onde.items()
                if destino != PRINCIPAL}

    # -------------------------------------------------------------- abertura
    def pedir_abertura(self, chave, destino=PRINCIPAL):
        """Registra o pedido de abrir `chave` em `destino` e diz o que
        fazer: ABRIR, TRAZER_PARA_FRENTE ou MOVER (ver o topo do modulo).

        Abrir na principal fecha a conversa que estava nela (a principal
        mostra uma por vez); abrir numa janela separada que ja mostrava
        outra conversa tambem a substitui. Quem chama cuida de guardar
        rascunho e posicao da conversa substituida, como ja faz hoje.
        """
        onde = self._onde.get(chave)
        if onde is not None:
            if onde == destino or destino == PRINCIPAL:
                return TRAZER_PARA_FRENTE
            # estava na principal e pediram a separada: a conversa muda
            # de janela, com o rascunho junto (ele mora aqui)
            self._onde[chave] = destino
            return MOVER
        # uma conversa por janela: o destino novo desocupa o anterior
        for outra, lugar in list(self._onde.items()):
            if lugar == destino:
                del self._onde[outra]
        self._onde[chave] = destino
        return ABRIR

    def fechar(self, chave):
        """Fecha a conversa onde ela estiver; devolve o destino que ela
        ocupava, ou None se nao estava aberta. O rascunho fica guardado."""
        return self._onde.pop(chave, None)

    def fechar_destino(self, destino):
        """Fecha a conversa aberta em `destino` (a janela fechou); devolve
        a chave dela, ou None se o destino estava vazio."""
        for chave, lugar in list(self._onde.items()):
            if lugar == destino:
                del self._onde[chave]
                return chave
        return None

    # ------------------------------------------------------------- rascunho
    def guardar_rascunho(self, chave, texto):
        """Guarda o texto nao enviado da conversa; texto vazio (ou so
        espacos) apaga o rascunho, como o fechamento de hoje faz."""
        if texto and texto.strip():
            self.rascunhos[chave] = texto
        else:
            self.rascunhos.pop(chave, None)

    def rascunho(self, chave):
        return self.rascunhos.get(chave, "")

    def descartar_rascunho(self, chave):
        self.rascunhos.pop(chave, None)
