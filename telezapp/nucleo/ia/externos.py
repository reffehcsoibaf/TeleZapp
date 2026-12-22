"""Os bots de descricao, transcricao e traducao (Telegram e WhatsApp), que
aparecem nas listas de provedores: os de descrever e transcrever (e a Meta AI,
pela conta do WhatsApp) nas listas de audio, imagem e video; o tradutor na de
traducao; e o Muse, pela conversa dele no WhatsApp da pessoa, nas listas de
audio, imagem, video, texto (resumir, redigir e corrigir) e traducao. Ficam
na ordem que a pessoa escolher junto com os provedores de IA. Sem wx.

Na lista (`ia_ordem[tarefa]`) cada um tem uma chave com prefixo "bot:";
estar marcado na lista e o que o liga. O @nome e o numero dos bots ficam nas
opcoes (config.py), em OPCAO_DO_BOT; a Meta AI e o Muse nao tem o que
configurar (a conversa de cada um e achada na conta). OPCAO_LIGA guarda as
antigas opcoes "Tentar primeiro por...", so lidas na migracao."""
from telezapp.nucleo.ia import catalogo
from telezapp.nucleo.traducao import n_, tr

TELEGRAM, WHATSAPP = "bot:telegram", "bot:whatsapp"
TRADUCAO = "bot:traducao"
META = "bot:meta"           # a Meta AI: sem @nome nem numero, usa a conta
MUSE = "bot:muse"           # o Muse: sem numero, a conversa e achada pelo nome
CHAVES = (TELEGRAM, WHATSAPP, META, MUSE, TRADUCAO)
NOMES = {TELEGRAM: "Bot do Telegram", WHATSAPP: "Bot do WhatsApp",
         META: n_("Meta AI (pela conta do WhatsApp)"),
         MUSE: n_("Muse (pela conversa do WhatsApp)"),
         TRADUCAO: n_("Bot tradutor do Telegram (só traduz)")}
OPCAO_LIGA = {TELEGRAM: "ia_bot_primeiro", WHATSAPP: "ia_bot_whatsapp_primeiro",
              META: "ia_meta_primeiro", TRADUCAO: "ia_bot_traduzir"}
# a opcao que guarda o @nome (ou o numero) de cada bot
OPCAO_DO_BOT = {TELEGRAM: "ia_bot_nome", WHATSAPP: "ia_bot_whatsapp_numero",
                TRADUCAO: "ia_bot_traducao_nome"}
TAREFAS = (catalogo.AUDIO, catalogo.IMAGEM, catalogo.VIDEO)
TAREFAS_DE = {TELEGRAM: TAREFAS, WHATSAPP: TAREFAS, META: TAREFAS,
              MUSE: TAREFAS + (catalogo.PDF, catalogo.TEXTO, catalogo.TRADUCAO),
              TRADUCAO: (catalogo.TRADUCAO,)}


def e_externo(chave):
    return chave in NOMES


def da_tarefa(tarefa):
    """[(chave, nome)] dos que fazem a tarefa."""
    return [(c, tr(NOMES[c])) for c in CHAVES if tarefa in TAREFAS_DE[c]]


def migrar(ordens, ligado, chaves=(TELEGRAM, WHATSAPP, META)):
    """Quem ja estava ligado nas opcoes (antes de os bots irem para as
    listas) entra na frente da lista de cada tarefa, como era. `ligado(chave)`
    diz se a opcao esta marcada; `chaves` e quais bots olhar. Devolve o
    dicionario novo, ou None se nada muda."""
    novo = {t: list(v) for t, v in (ordens or {}).items()}
    mudou = False
    for tarefa in catalogo.TAREFAS:
        lista = novo.get(tarefa, [])
        entrar = [c for c, _ in da_tarefa(tarefa)
                  if c in chaves and ligado(c) and c not in lista]
        if entrar:
            novo[tarefa] = entrar + lista
            mudou = True
    return novo if mudou else None
