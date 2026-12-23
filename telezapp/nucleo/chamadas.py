# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Fábio Scheffer Moraes
"""Chamadas de voz: estados, textos falados e o que a janela deve mostrar.

Sem wx e sem rede, para ser testado fora do Windows. O provedor publica
`EstadoChamada` (nucleo.eventos); a janela guarda uma `Chamada` e pede a
`apresentar` o que mostrar e o que falar, em cada estado.

Fluxo de uma chamada:
    saida:   CHAMANDO -> EM_CHAMADA -> ENCERRADA
    entrada: TOCANDO  -> CONECTANDO -> EM_CHAMADA -> ENCERRADA
"""
import time
from dataclasses import dataclass, field
from telezapp.nucleo.traducao import n_, tr

CHAMANDO = "chamando"          # eu liguei e o outro lado ainda nao atendeu
TOCANDO = "tocando"            # estao me ligando
CONECTANDO = "conectando"      # atendi, abrindo o audio
ESPERANDO = "esperando"        # sala de espera de um link: o anfitriao aprova
EM_CHAMADA = "em chamada"
ENCERRADA = "encerrada"

# Motivos de uma chamada encerrada
DESLIGADA = "desligada"        # alguem desligou depois de conectar
RECUSADA = "recusada"          # o outro lado recusou, ou eu recusei
CANCELADA = "cancelada"        # eu desisti antes de atenderem
PERDIDA = "perdida"            # tocou e a outra pessoa desistiu
OCUPADO = "ocupado"
SEM_RESPOSTA = "sem resposta"
FALHA = "falha"

# Botoes que a janela da chamada pode mostrar
ATENDER, RECUSAR, DESLIGAR, SILENCIAR, TEMPO, FECHAR, CAMERA = (
    "atender", "recusar", "desligar", "silenciar", "tempo", "fechar",
    "camera")
ADICIONAR = "adicionar"        # convidar mais gente (WhatsApp, experimental)
GRAVAR = "gravar"              # gravar a chamada (as duas vozes)
ATENDER_GRAVAR = "atender_gravar"   # atender ja gravando
PERMANECER = "permanecer"      # ficar na chamada apesar do silencio do outro lado

# Estados de quem esta numa chamada em grupo (os do WhatsApp)
CONECTADO, CONVIDADO, TOCANDO_PARA = "connected", "invited", "ringing"

# Compartilhar a tela e o som do computador
TELA, SOM_PC = "tela", "som_pc"


# Chamada recebida que fica tocando sem ninguem mexer na janela (atendida ou
# ignorada no celular e o aviso de fim nao chegou): recusa e fecha, para nao
# travar as chamadas seguintes.
SEGUNDOS_TOCANDO_SEM_INTERACAO = 90
# Depois de pedir a recusa, se o provedor nao avisar o fim, fecha a chamada na janela
ESPERA_DO_FIM_FORCADO_MS = 4000


def deve_recusar_por_inatividade(estado, entrante, parado_s,
                                 limite=SEGUNDOS_TOCANDO_SEM_INTERACAO):
    """True se a chamada recebida segue tocando e ninguem mexeu na janela
    por `limite` segundos. Chamada conectada nunca expira por isso."""
    return bool(entrante and estado == TOCANDO and parado_s >= limite)


def rotulo_participante(nome, estado):
    """A linha da lista de quem esta na chamada em grupo."""
    nome = nome or tr("Participante")
    return "%s, %s" % (nome, {
        CONECTADO: tr("na chamada"), CONVIDADO: tr("convidado, ainda não entrou"),
        TOCANDO_PARA: "chamando"}.get(estado, "convidado"))


def conectados(c):
    """Quantos participantes da chamada em grupo estao conectados."""
    return sum(1 for p in c.participantes if p[2] == CONECTADO)


def texto_dos_participantes(c):
    """"3 pessoas na chamada." (vazio fora de chamada em grupo)."""
    if not c.grupo:
        return ""
    n = conectados(c)
    return tr("%d %s na chamada.") % (n, tr("pessoa") if n == 1 else tr("pessoas"))


# Passando disso, os avisos de quem entra e sai ficam calados
AVISOS_ATE = 15


def fala_da_lista(antes, depois):
    """O que falar quando a lista de quem esta na chamada em grupo mudou:
    quem entrou e quem saiu (so os conectados). Listas de (jid, nome,
    estado); "" se nada a dizer."""
    def conectados_de(lista):
        return {jid: nome for jid, nome, estado in lista
                if estado == CONECTADO}
    antes, depois = conectados_de(antes), conectados_de(depois)
    entraram = [depois[j] or tr("Alguém") for j in depois if j not in antes]
    sairam = [antes[j] or tr("Alguém") for j in antes if j not in depois]
    partes = []
    if entraram:
        partes.append(tr("%s entrou na chamada.") % ", ".join(entraram)
                      if len(entraram) == 1 else
                      tr("%s entraram na chamada.") % ", ".join(entraram))
    if sairam:
        partes.append(tr("%s saiu da chamada.") % ", ".join(sairam)
                      if len(sairam) == 1 else
                      tr("%s saíram da chamada.") % ", ".join(sairam))
    return " ".join(partes)


def fala_dos_convites(resultados):
    """O que falar depois de convidar. `resultados`: [(nome, estado)]."""
    ok = [n or tr("Participante") for n, e in resultados
          if e in ("invited", "rang")]
    falhou = [n or tr("Participante") for n, e in resultados if e == "failed"]
    partes = []
    if ok:
        partes.append(tr("Convidei %s.") % ", ".join(ok))
    if falhou:
        partes.append(tr("Não consegui convidar %s.") % ", ".join(falhou))
    return " ".join(partes) or tr("Não consegui convidar ninguém.")


def formatar_duracao(segundos):
    """0:07, 12:03 ou 1:02:45 (para mostrar)."""
    s = max(0, int(segundos))
    h, resto = divmod(s, 3600)
    mi, se = divmod(resto, 60)
    return "%d:%02d:%02d" % (h, mi, se) if h else "%d:%02d" % (mi, se)


def falar_duracao(segundos):
    """'3 minutos e 5 segundos' (para o leitor de tela)."""
    s = max(0, int(segundos))
    h, resto = divmod(s, 3600)
    mi, se = divmod(resto, 60)
    partes = []
    if h:
        partes.append("%d %s" % (h, tr("hora") if h == 1 else tr("horas")))
    if mi:
        partes.append("%d %s" % (mi, tr("minuto") if mi == 1 else tr("minutos")))
    if se or not partes:
        partes.append("%d %s" % (se, tr("segundo") if se == 1 else tr("segundos")))
    return tr(" e ").join(partes) if len(partes) < 3 else \
        ", ".join(partes[:-1]) + tr(" e ") + partes[-1]


@dataclass
class Chamada:
    conta_id: str
    conversa_id: str
    nome: str
    entrante: bool = False
    estado: str = CHAMANDO
    motivo: str = ""
    mudo: bool = False
    inicio_conexao: float = 0.0     # quando entrou em EM_CHAMADA (monotonic)
    erro: str = ""                  # explicacao da falha, ja em portugues
    video: bool = False             # a chamada e (ou virou) de video
    camera: bool = False            # a nossa camera esta ligada
    video_remoto: bool = False      # o outro lado esta mandando video
    suporta_video: bool = False     # a conta sabe fazer video
    tela: bool = False              # estamos compartilhando a tela
    som_pc: bool = False            # estamos compartilhando o som do computador
    suporta_tela: bool = False      # a conta sabe compartilhar a tela
    suporta_som_pc: bool = False    # a conta sabe mandar o som do computador
    grupo: bool = False             # chamada em grupo (WhatsApp)
    participantes: list = field(default_factory=list)  # (jid, nome, estado)
    suporta_adicionar: bool = False  # da para convidar mais gente
    por_link: bool = False          # entrou por um link (grupo com video)
    suporta_gravar: bool = False    # a conta sabe gravar a chamada
    gravando: bool = False          # a chamada esta sendo gravada
    silencio: bool = False          # o outro lado esta mudo ha tempo demais
    _agora: object = field(default=time.monotonic, repr=False)

    @property
    def ativa(self):
        return self.estado != ENCERRADA

    @property
    def tocando_ou_chamando(self):
        return self.estado in (CHAMANDO, TOCANDO)

    def segundos(self):
        if self.estado == EM_CHAMADA and self.inicio_conexao:
            return self._agora() - self.inicio_conexao
        return 0.0

    def aplicar_video(self, video, camera, video_remoto, suporta=None):
        """Atualiza o que e do video; devolve True se algo mudou."""
        novo = (bool(video), bool(camera), bool(video_remoto))
        if suporta is not None:
            self.suporta_video = bool(suporta)
        antigo = (self.video, self.camera, self.video_remoto)
        self.video, self.camera, self.video_remoto = novo
        return novo != antigo

    def aplicar_compartilhamento(self, tela, som_pc, suporta_tela=None,
                                 suporta_som_pc=None):
        """Atualiza o que estamos compartilhando; True se algo mudou."""
        if suporta_tela is not None:
            self.suporta_tela = bool(suporta_tela)
        if suporta_som_pc is not None:
            self.suporta_som_pc = bool(suporta_som_pc)
        novo = (bool(tela), bool(som_pc))
        antigo = (self.tela, self.som_pc)
        self.tela, self.som_pc = novo
        return novo != antigo

    def aplicar(self, estado, motivo="", erro=""):
        """Muda o estado; devolve True se algo mudou."""
        if estado == self.estado and motivo == self.motivo:
            return False
        if estado == EM_CHAMADA and self.estado != EM_CHAMADA:
            self.inicio_conexao = self._agora()
        self.estado, self.motivo = estado, motivo
        if erro:
            self.erro = erro
        return True


@dataclass
class Apresentacao:
    titulo: str            # titulo da janela (o leitor de tela le ao abrir)
    situacao: str          # texto da janela, atualizado a cada mudanca
    fala: str              # o que o leitor de tela fala na mudanca
    botoes: tuple          # botoes visiveis, na ordem de Tab
    foco: str              # botao que recebe o foco
    som: str = ""          # som curto (acessibilidade.fala.bipe), se houver


def _quem(nome):
    return nome or tr("contato")


def rotulo_camera(c):
    """O botao da camera: liga/desliga a nossa; numa chamada so de voz,
    ligar pede ao outro lado para passar a video."""
    if c.camera:
        return tr("Desligar a &câmera")
    return tr("Ligar a &câmera") if c.video else         tr("Passar para &vídeo (ligar a câmera)")


def rotulo_tela(c):
    return tr("Parar de compartilhar a &tela") if c.tela \
        else tr("Compartilhar a &tela")


def rotulo_som_pc(c):
    return tr("Parar de compartilhar o so&m do computador") if c.som_pc \
        else tr("Compartilhar o so&m do computador")


def rotulo_gravar(c):
    return tr("Parar de &gravar a chamada") if c.gravando \
        else tr("&Gravar a chamada")


def fala_gravacao(gravando):
    return tr("Gravando a chamada.") if gravando else tr("Gravação da chamada parada.")


def fala_gravacao_salva(caminho):
    return tr("Gravação salva em %s.") % caminho if caminho \
        else tr("A chamada não tinha som para gravar.")


def fala_compartilhamento(antes, depois):
    """O que falar quando o compartilhamento mudou. `antes` e `depois` sao
    (tela, som_pc); "" se nada a dizer."""
    tela0, som0 = antes
    tela1, som1 = depois
    if (tela0, som0) == (tela1, som1):
        return ""
    if tela1 and som1 and not tela0 and not som0:
        return tr("Compartilhando a tela e o som do computador.")
    partes = []
    if tela1 != tela0:
        partes.append(tr("Compartilhando a tela.") if tela1
                      else tr("Você parou de compartilhar a tela."))
    if som1 != som0:
        partes.append(tr("Compartilhando o som do computador.") if som1
                      else tr("Você parou de compartilhar o som do "
                           "computador."))
    return " ".join(partes)


def texto_do_compartilhamento(c):
    """O que a chamada esta compartilhando, para a janela e o leitor."""
    if c.tela and c.som_pc:
        return tr("Você está compartilhando a tela e o som do computador.")
    if c.tela:
        return tr("Você está compartilhando a tela.")
    if c.som_pc:
        return tr("Você está compartilhando o som do computador.")
    return ""


def fala_camera(camera, video):
    if camera:
        return tr("Câmera ligada.")
    return tr("Câmera desligada.") if video else tr("Câmera desligada.")


def fala_do_video(antes, depois, nome):
    """O que falar quando so o video mudou. `antes` e `depois` sao
    (video, camera, video_remoto); "" se nada a dizer."""
    quem = _quem(nome)
    video0, camera0, remoto0 = antes
    video1, camera1, remoto1 = depois
    partes = []
    if video1 and not video0:
        partes.append(tr("A chamada passou para vídeo."))
    if camera1 != camera0:
        partes.append(tr("Sua câmera foi ligada.") if camera1
                      else tr("Sua câmera foi desligada."))
    if remoto1 != remoto0:
        partes.append(tr("%s ligou a câmera.") % quem if remoto1
                      else tr("%s desligou a câmera.") % quem)
    return " ".join(partes)


def texto_do_video(c):
    """O que o video da chamada esta fazendo, para a janela e o leitor."""
    if not c.video:
        return ""
    partes = [tr("Chamada de vídeo.")]
    partes.append(tr("Sua câmera está %s.") % (tr("ligada") if c.camera
                                          else tr("desligada")))
    partes.append(tr("%s %s vídeo.") % (
        _quem(c.nome), tr("está mandando") if c.video_remoto
        else tr("não está mandando")))
    return " ".join(partes)


def texto_encerramento(c):
    """O que aconteceu, em uma frase, para falar e mostrar."""
    quem = _quem(c.nome)
    if c.motivo == RECUSADA:
        return (tr("Chamada recusada.") if c.entrante
                else tr("%s recusou a chamada.") % quem)
    if c.motivo == CANCELADA:
        return tr("Chamada cancelada.")
    if c.motivo == PERDIDA:
        return tr("Chamada perdida de %s.") % quem
    if c.motivo == OCUPADO:
        return tr("%s está ocupado em outra chamada.") % quem
    if c.motivo == SEM_RESPOSTA:
        return tr("%s não atendeu.") % quem
    if c.motivo == FALHA:
        return c.erro or tr("A chamada falhou.")
    return tr("Chamada encerrada.")


def apresentar(c):
    """O que mostrar e falar para o estado atual da chamada `c`."""
    quem = _quem(c.nome)
    if c.estado == TOCANDO:
        de = (tr("Chamada de vídeo em grupo: %s") if c.grupo else
              tr("Chamada de vídeo de %s")) if c.video else (
            tr("Chamada em grupo: %s") if c.grupo else tr("Chamada de %s"))
        return Apresentacao(
            de % quem,
            (tr("%s está ligando para você por vídeo.") if c.video
             else tr("%s está ligando para você.")) % quem,
            de % quem + tr(". Enter atende, Escape recusa."),
            (ATENDER, ATENDER_GRAVAR, RECUSAR) if c.suporta_gravar
            else (ATENDER, RECUSAR), ATENDER, "toque")
    if c.estado == CHAMANDO:
        por_video = tr(" por vídeo") if c.video else ""
        if c.grupo:
            return Apresentacao(
                tr("Chamando o grupo %s") % quem,
                tr("Chamando o grupo %s. Esperando entrarem.") % quem,
                tr("Chamando o grupo %s.") % quem,
                (DESLIGAR,), DESLIGAR, "chamando")
        return Apresentacao(
            tr("Chamando %s%s") % (quem, por_video),
            tr("Chamando %s%s. Esperando atender.") % (quem, por_video),
            tr("Chamando %s%s.") % (quem, por_video),
            (DESLIGAR,), DESLIGAR, "chamando")
    if c.estado == ESPERANDO:
        return Apresentacao(
            tr("Aguardando aprovação em %s") % quem,
            tr("Aguardando o anfitrião deixar você entrar em %s.") % quem,
            tr("Você está na sala de espera de %s. Aguardando o anfitrião "
            "deixar você entrar.") % quem,
            (DESLIGAR,), DESLIGAR)
    if c.estado == CONECTANDO:
        return Apresentacao(
            tr("Conectando com %s") % quem,
            tr("Conectando o áudio com %s.") % quem,
            tr("Atendida. Estabelecendo a comunicação com %s.") % quem,
            (DESLIGAR,), DESLIGAR)
    if c.estado == EM_CHAMADA:
        mudo = tr(" Seu microfone está silenciado.") if c.mudo else ""
        video = (" " + texto_do_video(c)) if c.video else ""
        partilha = texto_do_compartilhamento(c)
        if partilha:
            video += " " + partilha
        grava = tr(" Gravando a chamada.") if c.gravando else ""
        if grava:
            mudo += grava
        botoes = [SILENCIAR]
        if c.suporta_gravar:
            botoes.append(GRAVAR)
        if c.suporta_adicionar:
            botoes.append(ADICIONAR)
        if c.suporta_som_pc:
            botoes.append(SOM_PC)
        if c.suporta_tela and c.suporta_video:
            botoes.append(TELA)
        if c.suporta_video:
            botoes.append(CAMERA)
        botoes = tuple(botoes + [TEMPO, DESLIGAR])
        if c.silencio and not c.grupo:
            return Apresentacao(
                tr("Sem áudio de %s") % quem,
                texto_do_silencio(c.nome) + mudo,
                texto_do_silencio(c.nome),
                (PERMANECER,) + botoes, PERMANECER, "conectado")
        if c.grupo:
            quantos = " " + texto_dos_participantes(c)
            return Apresentacao(
                tr("Em chamada em grupo: %s") % quem,
                tr("Em chamada em grupo com %s.%s%s") % (quem, quantos, mudo),
                tr("Conectado ao grupo %s.%s%s") % (quem, quantos, mudo),
                botoes, DESLIGAR, "conectado")
        return Apresentacao(
            tr("Em chamada com %s") % quem,
            tr("Em chamada com %s.%s%s") % (quem, mudo, video),
            tr("Conectado com %s.%s%s") % (quem, mudo, video),
            botoes, DESLIGAR, "conectado")
    texto = texto_encerramento(c)
    return Apresentacao(
        tr("Chamada encerrada"), texto, texto, (FECHAR,), FECHAR, "desligada")


# Depois de atender, a comunicacao leva alguns segundos: a fala lembra a
# pessoa de que ainda esta conectando, algumas vezes, em vez de ficar calada
ATRASO_DA_FALA_AO_ATENDER_MS = 400
INTERVALO_DO_LEMBRETE_MS = 4000
LEMBRETES_AO_CONECTAR = 2
FALA_AINDA_CONECTANDO = n_("Ainda estabelecendo a comunicação.")


# Silencio do outro lado: depois de AVISO s sem nenhum quadro de som, avisa;
# se a pessoa nao tocar em "Permanecer na chamada" em ESPERA s, encerra.
SILENCIO_AVISO_S = 20
SILENCIO_ESPERA_S = 60
SILENCIO_AVISAR, SILENCIO_VOLTOU, SILENCIO_ENCERRAR = (
    "avisar", "voltou", "encerrar")


def texto_do_silencio(nome):
    return (tr("Sem áudio de %s há %d segundos. Se nada for feito, a chamada "
            "será encerrada em %d segundos. Toque em Permanecer na "
            "chamada para continuar.") % (_quem(nome), SILENCIO_AVISO_S,
                                         SILENCIO_ESPERA_S))


FALA_AUDIO_VOLTOU = n_("O áudio voltou.")
FALA_PERMANECENDO = n_("Permanecendo na chamada.")
SILENCIO_ENCERROU = (n_("A chamada foi encerrada porque o áudio do outro lado "
                     "ficou em silêncio e você não escolheu permanecer."))


class VigiaDeSilencio:
    """Decide, a partir do instante do ultimo quadro de som do outro lado, se
    e hora de avisar, de dizer que o som voltou ou de encerrar. Sem threads
    nem wx: quem chama avisa cada quadro (`quadro`) e pergunta de tempos em
    tempos (`verificar`)."""

    def __init__(self, aviso_s=SILENCIO_AVISO_S, espera_s=SILENCIO_ESPERA_S,
                 agora=time.monotonic):
        self.aviso_s, self.espera_s, self._agora = aviso_s, espera_s, agora
        self._ultimo = agora()
        self._avisado_em = None
        self._ciente = False        # a pessoa escolheu permanecer
        self._voltou = False
        self._encerrando = False

    def quadro(self):
        self._ultimo = self._agora()
        self._ciente = False
        if self._avisado_em is not None:
            self._voltou = True

    def permanecer(self):
        """Escolheu ficar: so avisa de novo depois que o som voltar e sumir."""
        self._ciente = True
        self._avisado_em = None
        self._voltou = False

    def verificar(self, ativa, ligado=True):
        """None, ou SILENCIO_AVISAR / SILENCIO_VOLTOU / SILENCIO_ENCERRAR.
        `ativa`: so conta em chamada conectada; `ligado`: a opcao."""
        agora = self._agora()
        if not ativa or not ligado:
            self._ultimo = agora
            self._avisado_em = None
            self._ciente = self._voltou = False
            return None
        if self._voltou:
            self._voltou = False
            self._avisado_em = None
            return SILENCIO_VOLTOU
        if self._ciente or self._encerrando:
            return None
        if self._avisado_em is None:
            if agora - self._ultimo >= self.aviso_s:
                self._avisado_em = agora
                return SILENCIO_AVISAR
            return None
        if agora - self._avisado_em >= self.espera_s:
            self._encerrando = True
            return SILENCIO_ENCERRAR
        return None


# Quanto tempo sem quadro do outro lado, depois de o som ter comecado, ja vale
# uma linha no registro (o aviso na tela e outro, bem depois).
PARADA_DO_SOM_S = 3


class MedidorDeParada:
    """So para o registro: quando o som do outro lado para no meio da chamada,
    quando volta e quanto chegou ao todo."""

    def __init__(self, agora=time.monotonic):
        self._agora = agora
        self.quadros = 0
        self._primeiro = self._ultimo = None
        self._parado = False

    def quadro(self):
        """Segundos que ficou parado, se o som acabou de voltar; senao None."""
        agora = self._agora()
        voltou = agora - self._ultimo if self._parado else None
        if self._primeiro is None:
            self._primeiro = agora
        self._ultimo, self._parado = agora, False
        self.quadros += 1
        return voltou

    def parou(self):
        """Uma vez por parada: segundos de som que houve antes dela."""
        if (self._ultimo is None or self._parado
                or self._agora() - self._ultimo < PARADA_DO_SOM_S):
            return None
        self._parado = True
        return self._ultimo - self._primeiro

    def resumo(self):
        if not self.quadros:
            return "nenhum quadro do outro lado"
        return ("%d quadros do outro lado em %.1f s; o último %.1f s antes do "
                "fim" % (self.quadros, self._ultimo - self._primeiro,
                         self._agora() - self._ultimo))


def rotulo_silenciar(mudo):
    return tr("&Ativar o microfone") if mudo else tr("&Silenciar o microfone")


def fala_mudo(mudo):
    return tr("Microfone silenciado.") if mudo else tr("Microfone ativado.")


def motivo_da_excecao(erro):
    """(motivo, explicacao) para uma excecao da biblioteca de chamadas ou do
    Telegram. O nome da classe basta: nao dependemos de importar nada."""
    nome = type(erro).__name__
    if nome in ("CallDeclined", "PhoneCallDeclined"):
        return RECUSADA, ""
    if nome in ("CallBusy",):
        return OCUPADO, ""
    if nome in ("TimedOutAnswer", "TimeoutError"):
        return SEM_RESPOSTA, ""
    if nome in ("CallDiscarded",):
        return CANCELADA, ""
    if nome in ("UserPrivacyRestrictedError", "PrivacyRestricted"):
        return FALHA, (tr("Esta pessoa não permite receber chamadas suas, "
                       "pelas configurações de privacidade dela."))
    if nome in ("UserIsBlockedError", "UserBlocked"):
        return FALHA, tr("Você bloqueou esta pessoa, ou ela bloqueou você.")
    if "Flood" in nome:
        return FALHA, (tr("O Telegram pediu para esperar antes de ligar de "
                       "novo."))
    return FALHA, tr("Não foi possível completar a chamada (%s).") % nome


# ------------------------------------------- chamadas do WhatsApp (so aviso)
def _tipo(video):
    return tr("vídeo") if video else tr("voz")


def texto_na_conversa(video, fase, segundos=0):
    """A linha que a chamada deixa na lista de mensagens da conversa."""
    base = "Chamada de %s" % _tipo(video)
    if fase == "tocando":
        return base + " recebida, tocando"
    if fase == "em_andamento_fora":
        return base + " atendida em outro aparelho, em andamento"
    if fase == "em_andamento":
        return base + " atendida, em andamento"
    if fase == "perdida":
        return base + " perdida"
    if fase == "recusada":
        return base + " recusada"
    if fase == "atendida_aqui":
        return base + " atendida" + (
            ", durou " + falar_duracao(segundos) if segundos > 0 else "")
    if fase == "atendida":
        return base + " atendida em outro aparelho" + (
            ", durou " + falar_duracao(segundos) if segundos > 0 else "")
    return base + " encerrada"


_RESULTADOS_DO_REGISTRO = {
    "MISSED": " perdida", "FAILED": " não completada",
    "REJECTED": " recusada", "ACCEPTED_ELSEWHERE": " atendida em outro aparelho",
    "ONGOING": " em andamento",
    "SILENCED_BY_DND": " silenciada pelo modo não perturbe",
    "SILENCED_UNKNOWN_CALLER": " de desconhecido silenciada",
}


def texto_do_registro(video, resultado, segundos=0, tipo="REGULAR"):
    """A linha de uma chamada que o WhatsApp guardou no historico: `resultado`
    e `tipo` sao os nomes que vem no CallLogMessage."""
    if tipo == "VOICE_CHAT":
        base = "Conversa de voz"
    elif tipo == "SCHEDULED_CALL":
        base = "Chamada agendada de %s" % _tipo(video)
    else:
        base = "Chamada de %s" % _tipo(video)
    texto = base + _RESULTADOS_DO_REGISTRO.get(
        resultado, " atendida" if resultado == "CONNECTED" else "")
    return texto + (", durou " + falar_duracao(segundos)
                    if segundos > 0 else "")


def texto_do_aviso(nome, video):
    """O que a janela de aviso diz quando alguem liga."""
    return (tr("%s está te chamando por %s. O TeleZapp ainda não dá suporte "
            "para chamadas do WhatsApp: atenda em outro dispositivo ou abra "
            "uma conversa.") % (nome or tr("Alguém"), _tipo(video)))


def texto_da_espera(nome, video):
    """O aviso de uma segunda chamada, com outra em andamento."""
    return (tr("%s está ligando por %s enquanto você está em outra chamada. "
            "Encerrar e aceitar desliga a chamada atual e atende esta; "
            "Recusar mantém a atual.") % (nome or tr("Alguém"), _tipo(video)))


def texto_do_fim_da_espera(nome, video, fase):
    """O aviso atualizado quando a segunda chamada acaba antes da escolha."""
    coisa = tr("A chamada de %s de %s") % (_tipo(video), nome or tr("Alguém"))
    if fase == "recusada":
        return coisa + tr(" foi recusada.")
    return coisa + tr(" terminou sem ser atendida.")


def texto_do_fim(nome, video, fase, segundos=0):
    """O aviso atualizado quando a chamada acaba antes de a pessoa fechar a
    janela."""
    quem = nome or tr("Alguém")
    coisa = tr("A chamada de %s de %s") % (_tipo(video), quem)
    if fase == "perdida":
        return coisa + tr(" terminou sem ser atendida.")
    if fase == "recusada":
        return coisa + tr(" foi recusada.")
    if fase == "atendida":
        return coisa + tr(" foi atendida em outro aparelho.")
    return coisa + tr(" terminou.")
