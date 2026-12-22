# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Fábio Scheffer Moraes
"""Navegador interno simples: abre um link dentro do TeleZapp pelo WebView2
(Edge), em vez do navegador padrao do Windows. So a pagina, Voltar, Avancar,
Recarregar e Fechar - sem barra de endereco, porque a pessoa so chega aqui
por um link, nunca digita um endereco a mao.

O "import wx.html2" fica dentro das funcoes, nunca no topo do arquivo: um
wx falso (testes que poem sys.modules["wx"]) nao e um pacote de verdade e
quebraria so de importar este modulo, mesmo sem usar WebView nenhum."""
import ctypes
import json
import logging
import os
import re
import time

import wx

from telezapp import NOME, config
from telezapp.nucleo import sites_navegador as sites
from telezapp.nucleo.traducao import tr

log = logging.getLogger("telezapp.navegador")

def sequencia_da_area():
    """Numero de sequencia da area de transferencia do Windows: muda a
    cada copia, de qualquer programa. None se nao der para ler."""
    try:
        return ctypes.windll.user32.GetClipboardSequenceNumber()
    except Exception:
        return None


def copia_virtual_confirmada(seq_antes, seq_depois, mudanca_recente):
    """A copia sem selecao do DOM (selecao virtual do NVDA) aconteceu?
    Sim se a sequencia mudou desde a base ou se uma mudanca foi vista
    ha instantes (a copia pode ter acontecido antes de o aviso da
    pagina chegar ao TeleZapp)."""
    if seq_antes is not None and seq_depois is not None \
            and seq_depois != seq_antes:
        return True
    return bool(mudanca_recente)


MANIPULADOR = "telezappNavegador"
# O foco fica dentro da pagina, que e um controle do Edge: as teclas nem
# chegam ao wx (por isso o menu e o Esc da janela nao respondiam, e o Alt
# ficava com o Edge, que fazia o NVDA demorar). O script pega as duas na
# pagina e avisa o TeleZapp: Esc fecha e Alt, sozinho, abre o menu.
SCRIPT_DAS_TECLAS = """
(function () {
  var so_alt = false;
  window.addEventListener('keydown', function (e) {
    if (e.key === 'Escape' && !e.altKey && !e.ctrlKey && !e.shiftKey) {
      e.preventDefault();
      window.%(m)s.postMessage('fechar');
    } else if (e.ctrlKey && !e.altKey && !e.shiftKey &&
               (e.key.toLowerCase() === 'c' || e.key === 'Insert')) {
      // Copiar: com selecao real do DOM (campo ou pagina), pegamos o
      // texto e o TeleZapp copia e confirma falando, em vez da copia
      // nativa silenciosa do Edge. Sem selecao do DOM, a selecao pode
      // ser a virtual do NVDA (Shift+setas no modo de navegacao), que
      // nao vira selecao da pagina: ai NAO interceptamos (sem
      // preventDefault), para o NVDA copiar a selecao dele como num
      // navegador normal; so avisamos o TeleZapp, que confere depois
      // se a area de transferencia mudou e confirma falando.
      var texto = '';
      var el = document.activeElement;
      if (el && (el.tagName === 'INPUT' || el.tagName === 'TEXTAREA') &&
          typeof el.selectionStart === 'number' &&
          el.selectionEnd > el.selectionStart) {
        texto = el.value.substring(el.selectionStart, el.selectionEnd);
      }
      if (!texto) {
        var sel = window.getSelection();
        texto = sel ? sel.toString() : '';
      }
      if (texto) {
        e.preventDefault();
        window.%(m)s.postMessage(JSON.stringify({t: 'copiar', texto: texto}));
      } else {
        window.%(m)s.postMessage(JSON.stringify({t: 'copiar_virtual'}));
      }
    } else if (e.key === 'Alt') {
      so_alt = true;
      e.preventDefault();
    } else {
      so_alt = false;
      var a = %(atalhos)s;
      for (var i = 0; i < a.length; i++) {
        var t = a[i];
        if (e.ctrlKey === t.c && e.altKey === t.a && e.shiftKey === t.s &&
            (e.key.length === 1 ? e.key.toUpperCase() : e.key) === t.k) {
          e.preventDefault();
          window.%(m)s.postMessage(t.x);
          break;
        }
      }
    }
  }, true);
  window.addEventListener('keyup', function (e) {
    if (e.key === 'Alt') {
      e.preventDefault();
      if (so_alt) { window.%(m)s.postMessage('menu'); }
      so_alt = false;
    }
  }, true);
})();
"""

# Lembrar o que a pessoa marca e preenche, e a senha. So a pagina de cima
# (nao os quadros dentro dela). Manda ao TeleZapp so o que a PESSOA mexeu
# (evento confiavel); o que o proprio script devolve a pagina nao conta.
# O TeleZapp devolve tudo pelas duas funcoes do fim (__tzRestaurar e
# __tzPreencherSenha), depois que a pagina carrega, e elas ficam atentas
# ate 15 s a campos que a pagina monte depois.
SCRIPT_DOS_SITES = r"""
(function () {
  if (window.top !== window) { return; }
  var M = window.%(m)s;
  // so eventos da pessoa (o flag e dos testes automaticos)
  function confiavel(e) { return e.isTrusted || window.__tzTeste === true; }
  var IGNORAR = /^(password|hidden|file|submit|button|image|reset)$/i;
  var SENSIVEL = /(card|cartao|cart[aã]o|cvv|cvc|otp|token|pass|senha|cpf|iban)/i;
  function campos() {
    return Array.prototype.slice.call(
      document.querySelectorAll('input,select,textarea'));
  }
  function visivel(el) {
    return !!(el.offsetWidth || el.offsetHeight || el.getClientRects().length);
  }
  function chave(el) {
    var t = (el.type || el.tagName || '').toLowerCase();
    var id = el.name || el.id;
    if (!id) { id = '#' + campos().indexOf(el); }
    if (t === 'radio') { return 'r:' + id; }
    if (t === 'checkbox') { return 'c:' + id + ':' + (el.value || ''); }
    return 't:' + id;
  }
  function guardavel(el) {
    var t = (el.type || '').toLowerCase();
    if (IGNORAR.test(t)) { return false; }
    var ac = (el.getAttribute('autocomplete') || '').toLowerCase();
    if (ac.indexOf('cc-') === 0 || ac === 'one-time-code') { return false; }
    return !SENSIVEL.test((el.name || '') + ' ' + (el.id || '') + ' ' + ac);
  }
  function valorDe(el) {
    var t = (el.type || '').toLowerCase();
    if (t === 'checkbox') { return el.checked ? '1' : '0'; }
    if (t === 'radio') { return el.checked ? (el.value || '') : null; }
    return el.value;
  }
  var fila = {}, relogio = null;
  function enviarCampos() {
    relogio = null;
    var f = fila; fila = {};
    M.postMessage(JSON.stringify({t: 'campos', c: f}));
  }
  function mexeu(e) {
    if (!confiavel(e)) { return; }
    var el = e.target;
    if (!el || !el.tagName || !/^(INPUT|SELECT|TEXTAREA)$/.test(el.tagName)) { return; }
    if (!guardavel(el)) { return; }
    var v = valorDe(el);
    if (v === null) { return; }
    fila[chave(el)] = v;
    if (relogio) { clearTimeout(relogio); }
    relogio = setTimeout(enviarCampos, 800);
  }
  document.addEventListener('change', mexeu, true);
  document.addEventListener('input', mexeu, true);

  function definir(el, valor) {
    var proto = el.tagName === 'SELECT' ? HTMLSelectElement.prototype :
      el.tagName === 'TEXTAREA' ? HTMLTextAreaElement.prototype :
      HTMLInputElement.prototype;
    var d = Object.getOwnPropertyDescriptor(proto, 'value');
    if (d && d.set) { d.set.call(el, valor); } else { el.value = valor; }
    el.dispatchEvent(new Event('input', {bubbles: true}));
    el.dispatchEvent(new Event('change', {bubbles: true}));
  }
  function restaurar(dados) {
    campos().forEach(function (el) {
      if (el.__tzFeito || !guardavel(el)) { return; }
      var k = chave(el);
      var t = (el.type || '').toLowerCase();
      var alvo = dados[k];
      if (t === 'radio') {
        // um radio por valor: a chave e do grupo, o valor e o escolhido
        if (alvo === undefined) { return; }
        el.__tzFeito = true;
        if ((el.value || '') === alvo && !el.checked) { el.click(); }
        return;
      }
      if (alvo === undefined) { return; }
      el.__tzFeito = true;
      if (t === 'checkbox') {
        if (el.checked !== (alvo === '1')) { el.click(); }
      } else if (!el.value && alvo) {
        definir(el, alvo);
      }
    });
  }
  function atento(fazer) {
    fazer();
    var fim = Date.now() + 15000;
    var obs = new MutationObserver(function () {
      if (Date.now() > fim) { obs.disconnect(); return; }
      fazer();
    });
    obs.observe(document.documentElement, {childList: true, subtree: true});
    setTimeout(function () { obs.disconnect(); }, 15000);
  }
  window.__tzRestaurar = function (dados) { atento(function () { restaurar(dados); }); };

  // senha: depois de enviar o formulario (submit, clique em botao ou Enter)
  function campoDeSenha() {
    var s = campos().filter(function (el) {
      return (el.type || '').toLowerCase() === 'password' && visivel(el);
    });
    return s;
  }
  function campoDeUsuario(senha) {
    var todos = campos(), i = todos.indexOf(senha), achado = null;
    for (var j = 0; j < i; j++) {
      var t = (todos[j].type || 'text').toLowerCase();
      if (/^(text|email|tel|search|url)$/.test(t) && todos[j].value && visivel(todos[j])) {
        achado = todos[j];
      }
    }
    return achado;
  }
  var ultimo = '';
  function tentarSenha() {
    var s = campoDeSenha().filter(function (el) { return el.value; });
    if (s.length !== 1) { return; }   // 0: nada a guardar; 2+: troca/cadastro
    var u = campoDeUsuario(s[0]);
    var par = (u ? u.value : '') + '\u0000' + s[0].value;
    if (par === ultimo) { return; }
    ultimo = par;
    M.postMessage(JSON.stringify({t: 'senha', u: u ? u.value : '', s: s[0].value}));
  }
  document.addEventListener('submit', function (e) { if (confiavel(e)) { tentarSenha(); } }, true);
  document.addEventListener('click', function (e) {
    if (!confiavel(e)) { return; }
    var b = e.target && e.target.closest ?
      e.target.closest('button,input[type=submit],[role=button],a') : null;
    if (b) { tentarSenha(); }
  }, true);
  document.addEventListener('keydown', function (e) {
    if (confiavel(e) && e.key === 'Enter' && e.target && (e.target.type || '') === 'password') {
      tentarSenha();
    }
  }, true);

  window.__tzPreencherSenha = function (usuario, senha) {
    atento(function () {
      var s = campoDeSenha().filter(function (el) { return !el.value && !el.__tzFeito; });
      s.forEach(function (campo) {
        campo.__tzFeito = true;
        var u = null, todos = campos(), i = todos.indexOf(campo);
        for (var j = i - 1; j >= 0; j--) {
          var t = (todos[j].type || 'text').toLowerCase();
          if (/^(text|email|tel)$/.test(t) && visivel(todos[j])) { u = todos[j]; break; }
        }
        if (u && !u.value && usuario) { definir(u, usuario); }
        definir(campo, senha);
      });
    });
  };
})();
""" % {"m": MANIPULADOR}

# nome da tecla no navegador, para as que nao se escrevem como estao
TECLAS_DA_PAGINA = {"Up": "ArrowUp", "Down": "ArrowDown", "Left": "ArrowLeft",
                    "Right": "ArrowRight", "PgUp": "PageUp", "PgDn": "PageDown",
                    "Space": " ", "Esc": "Escape"}
# acao da janela -> chave do atalho (janela principal, Atalhos)
ATALHOS_DO_NAVEGADOR = (("copiar_link", "navegador_copiar_link"),
                        ("endereco", "navegador_endereco"),
                        ("leitura", "navegador_leitura"),
                        ("texto_pagina", "navegador_texto_pagina"))


def normalizar_endereco(texto):
    """O que a pessoa digitou como endereco: sem esquema ganha https://;
    sem ponto nem esquema (ou com espacos) vira uma busca. "" se vazio."""
    from urllib.parse import quote_plus
    t = (texto or "").strip()
    if not t:
        return ""
    if re.match(r"^[a-z][a-z0-9+.-]*://", t, re.I) or             t.lower().startswith(("about:", "file:", "data:")):
        return t
    if " " not in t and t.lower().startswith("localhost"):
        return "http://" + t
    if " " not in t and "." in t:
        return "https://" + t
    return "https://www.google.com/search?q=" + quote_plus(t)


def atalhos_do_navegador():
    """{acao: combinacao} dos atalhos que a pessoa escolheu (so os com tecla)."""
    from telezapp.nucleo import atalhos as nucleo_atalhos
    try:
        reg = nucleo_atalhos.Registro(config.Config().get("atalhos") or {})
    except Exception:
        return {}
    r = {}
    for acao, chave in ATALHOS_DO_NAVEGADOR:
        canon = reg.efetivo(chave)
        if canon:
            r[acao] = canon
    return r


def script_das_teclas(atalhos):
    from telezapp.nucleo import atalhos as nucleo_atalhos
    lista = []
    for acao, canon in atalhos.items():
        c, a, sh, tecla = nucleo_atalhos.partes(canon)
        tecla = TECLAS_DA_PAGINA.get(tecla, tecla)
        if len(tecla) == 1:
            tecla = tecla.upper()
        lista.append({"c": c, "a": a, "s": sh, "k": tecla, "x": acao})
    return SCRIPT_DAS_TECLAS % {"m": MANIPULADOR,
                                "atalhos": json.dumps(lista)}


LARGURA_CELULAR = 430
ALTURA_CELULAR = 880


def disponivel():
    """True se o Windows tem o WebView2."""
    try:
        import wx.html2 as webview
        return webview.WebView.IsBackendAvailable(webview.WebViewBackendEdge)
    except Exception:
        log.exception("não consegui consultar o WebView2")
        return False


def formatar_texto_da_pagina(titulo, texto):
    """O que a janela de texto mostra: título, linha em branco e o texto,
    com as quebras de parágrafo preservadas e sem excesso de linhas vazias
    nem espaços no fim das linhas. Título repetido no começo do texto não
    aparece duas vezes."""
    linhas = [l.rstrip() for l in (texto or "").replace("\r\n", "\n")
              .replace("\r", "\n").split("\n")]
    limpas, vazias = [], 0
    for l in linhas:
        if l.strip():
            vazias = 0
            limpas.append(l)
        elif limpas and vazias < 1:
            vazias += 1
            limpas.append("")
    corpo = "\n".join(limpas).strip()
    titulo = " ".join((titulo or "").split())
    if titulo and not corpo.lower().startswith(titulo.lower()):
        return titulo + "\n\n" + corpo if corpo else titulo
    return corpo


class JanelaTextoDaPagina(wx.Frame):
    """O texto da página num campo multilinha somente leitura, para
    selecionar e copiar como em qualquer editor do Windows: Shift+setas
    seleciona, Ctrl+C copia, Ctrl+A seleciona tudo. Esc fecha e devolve
    o foco ao navegador."""

    def __init__(self, pai, titulo, texto, ao_fechar=None):
        super().__init__(pai, title=tr("Texto da página") +
                         (" - " + titulo if titulo else ""), size=(900, 650))
        self._ao_fechar = ao_fechar
        painel = wx.Panel(self)
        caixa = wx.BoxSizer(wx.VERTICAL)
        self.campo = wx.TextCtrl(
            painel, value=texto, name=tr("Texto da página"),
            style=wx.TE_MULTILINE | wx.TE_READONLY | wx.TE_RICH2)
        caixa.Add(self.campo, 1, wx.EXPAND | wx.ALL, 4)
        botoes = wx.BoxSizer(wx.HORIZONTAL)
        copiar = wx.Button(painel, label=tr("Copiar &tudo"))
        fechar = wx.Button(painel, label=tr("&Fechar (Esc)"))
        botoes.Add(copiar, 0, wx.ALL, 4)
        botoes.Add(fechar, 0, wx.ALL, 4)
        caixa.Add(botoes, 0, wx.ALIGN_RIGHT)
        painel.SetSizer(caixa)
        copiar.Bind(wx.EVT_BUTTON, lambda e: self._copiar_tudo())
        fechar.Bind(wx.EVT_BUTTON, lambda e: self.Close())
        self.campo.Bind(wx.EVT_KEY_DOWN, self._ao_tecla_do_campo)
        self.Bind(wx.EVT_CHAR_HOOK, self._ao_tecla)
        self.Bind(wx.EVT_CLOSE, self._ao_fechar_janela)
        self.Show()
        self.campo.SetFocus()
        self.campo.SetInsertionPoint(0)

    def _ao_tecla(self, evt):
        if evt.GetKeyCode() == wx.WXK_ESCAPE and not evt.HasModifiers():
            self.Close()
            return
        evt.Skip()

    def _ao_tecla_do_campo(self, evt):
        # Ctrl+A num campo somente leitura nem sempre seleciona: garante
        if evt.ControlDown() and not evt.AltDown() and \
                evt.GetKeyCode() in (ord("A"), ord("a")):
            self.campo.SelectAll()
            return
        evt.Skip()

    def _copiar_tudo(self):
        texto = self.campo.GetValue()
        if wx.TheClipboard.Open():
            try:
                wx.TheClipboard.SetData(wx.TextDataObject(texto))
                wx.TheClipboard.Flush()
            finally:
                wx.TheClipboard.Close()
            try:
                from telezapp.acessibilidade.fala import Fala
                Fala().falar(tr("Copiado, %d caracteres.") % len(texto),
                             interromper=True)
            except Exception:
                log.exception("não consegui falar que copiou tudo")
        else:
            wx.MessageBox(tr("Não consegui copiar. A área de transferência "
                          "está ocupada."), NOME,
                          wx.OK | wx.ICON_WARNING, self)

    def _ao_fechar_janela(self, evt):
        evt.Skip()
        if self._ao_fechar:
            wx.CallAfter(self._ao_fechar)


class JanelaNavegador(wx.Frame):
    def __init__(self, pai, url, pedir_endereco=False):
        import wx.html2 as webview
        super().__init__(pai, title=NOME, size=(1000, 720))
        self._url = url
        self._atalhos = atalhos_do_navegador()
        self._sites = sites.SitesDoNavegador(
            os.path.join(config.pasta_dados(), "navegador_sites.json"))
        self._modo = sites.COMPUTADOR
        self._em_leitura = False
        self._tamanho_antes = None
        self._perguntando = False
        self._frase_recusada = False
        # Vigia da area de transferencia: a copia da selecao virtual do
        # NVDA pode acontecer antes de o aviso da pagina chegar; guardar
        # a sequencia e quando ela mudou por ultimo permite confirmar.
        self._seq_area = sequencia_da_area()
        self._seq_area_quando = 0.0
        self._relogio_area = wx.Timer(self)
        self.Bind(wx.EVT_TIMER, self._vigiar_area, self._relogio_area)
        self._relogio_area.Start(250)
        os.environ["WEBVIEW2_USER_DATA_FOLDER"] = config.pasta("webview")
        sites.definir_pasta_de_downloads(
            os.environ["WEBVIEW2_USER_DATA_FOLDER"],
            str(config.Config().get("navegador_pasta_downloads") or "").strip())
        painel = wx.Panel(self)
        self.web = webview.WebView.New(painel, backend=webview.WebViewBackendEdge)
        self.web.AddScriptMessageHandler(MANIPULADOR)
        self.web.AddUserScript(script_das_teclas(self._atalhos))
        self.web.AddUserScript(SCRIPT_DOS_SITES)
        self.web.Bind(webview.EVT_WEBVIEW_SCRIPT_MESSAGE_RECEIVED,
                      self._ao_mensagem_da_pagina)
        self.web.Bind(webview.EVT_WEBVIEW_TITLE_CHANGED, self._ao_titulo)
        self.web.Bind(webview.EVT_WEBVIEW_NAVIGATED, self._ao_navegado)
        self.web.Bind(webview.EVT_WEBVIEW_NAVIGATING, self._ao_navegar)
        self.web.Bind(webview.EVT_WEBVIEW_LOADED, self._ao_carregar)
        self.web.Bind(webview.EVT_WEBVIEW_ERROR, self._ao_erro)
        self.web.Bind(webview.EVT_WEBVIEW_NEWWINDOW, self._ao_nova_janela)

        # Os comandos ficam no menu que o Alt abre (botoes na tela atrasavam
        # o NVDA). Dois menus iguais: o da barra (foco na janela) e o que o
        # Alt, dentro da pagina, abre solto; um mesmo menu nao serve aos dois.
        self._montar_barra()
        # o foco fica dentro da pagina (um controle do Edge): o Esc tambem
        # e tratado aqui, antes de chegar a ela
        self.Bind(wx.EVT_CHAR_HOOK, self._ao_tecla)
        caixa = wx.BoxSizer(wx.VERTICAL)
        caixa.Add(self.web, 1, wx.EXPAND)
        painel.SetSizer(caixa)
        self._atualizar_botoes()
        # o site ja tem uma exibicao escolhida antes: vale desde o inicio
        if self._lembra() and self._sites.exibicao(url) == sites.CELULAR:
            self._aplicar_modo(sites.CELULAR)
        self.web.LoadURL(url)
        self.Show()
        if pedir_endereco:
            wx.CallAfter(self._pedir_endereco)

    def _montar_barra(self):
        menu, self._voltar, self._avancar = self._montar_menu()
        barra = wx.MenuBar()
        barra.Append(menu, tr("&Navegador"))
        self.SetMenuBar(barra)

    def _montar_menu(self):
        menu = wx.Menu()
        voltar = menu.Append(wx.ID_ANY, tr("&Voltar	Alt+Left"))
        avancar = menu.Append(wx.ID_ANY, tr("Ava&nçar	Alt+Right"))
        recarregar = menu.Append(wx.ID_ANY, tr("&Recarregar	F5"))
        endereco = menu.Append(wx.ID_ANY, self._rotulo(
            tr("&Ir para o endereço..."), "endereco"))
        copiar = menu.Append(wx.ID_ANY, self._rotulo(
            tr("Copiar o &link da página atual"), "copiar_link"))
        leitura = menu.Append(wx.ID_ANY, self._rotulo(
            tr("Exibir &página completa") if self._em_leitura
            else tr("Modo de &leitura (só o artigo)"), "leitura"))
        texto_pagina = menu.Append(wx.ID_ANY, self._rotulo(
            tr("&Texto da página (selecionar e copiar)"), "texto_pagina"))
        externo = menu.Append(wx.ID_ANY, tr("Abrir no &navegador externo"))
        celular = menu.AppendCheckItem(wx.ID_ANY, tr("&Exibição de celular"))
        celular.Check(self._modo == sites.CELULAR)
        esquecer = menu.Append(wx.ID_ANY,
                               tr("Esquecer os dados salvos &deste site"))
        menu.AppendSeparator()
        fechar = menu.Append(wx.ID_ANY, tr("&Fechar	Esc"))
        voltar.Enable(self.web.CanGoBack())
        avancar.Enable(self.web.CanGoForward())
        self.Bind(wx.EVT_MENU, lambda e: self.web.GoBack(), voltar)
        self.Bind(wx.EVT_MENU, lambda e: self.web.GoForward(), avancar)
        self.Bind(wx.EVT_MENU, lambda e: self.web.Reload(), recarregar)
        self.Bind(wx.EVT_MENU, lambda e: self._pedir_endereco(), endereco)
        self.Bind(wx.EVT_MENU, lambda e: self._copiar_link(), copiar)
        self.Bind(wx.EVT_MENU, lambda e: self._alternar_leitura(), leitura)
        self.Bind(wx.EVT_MENU, lambda e: self._pedir_texto_da_pagina(),
                  texto_pagina)
        self.Bind(wx.EVT_MENU, self._abrir_externo, externo)
        self.Bind(wx.EVT_MENU, self._mudar_exibicao, celular)
        self.Bind(wx.EVT_MENU, self._esquecer_site, esquecer)
        self.Bind(wx.EVT_MENU, lambda e: self.Close(), fechar)
        return menu, voltar, avancar

    def _rotulo(self, texto, acao):
        """O rotulo do item com o atalho escolhido, se houver."""
        from telezapp.nucleo import atalhos as nucleo_atalhos
        canon = self._atalhos.get(acao)
        if not canon:
            return texto
        nome = nucleo_atalhos.exibir(canon)
        if nucleo_atalhos.no_fim_do_texto(canon):
            return "%s (%s)" % (texto, nome)
        return "%s	%s" % (texto, nome)

    def _falar(self, frase):
        try:
            from telezapp.acessibilidade.fala import Fala
            Fala().falar(frase, interromper=True)
        except Exception:
            log.exception("não consegui falar: %s", frase)

    def _vigiar_area(self, _evt=None):
        seq = sequencia_da_area()
        if seq is not None and seq != self._seq_area:
            self._seq_area = seq
            self._seq_area_quando = time.monotonic()

    def _copiar_virtual(self):
        """Ctrl+C sem seleção do DOM: a tecla seguiu para o NVDA copiar a
        seleção virtual dele. Confere, após uma curta espera, se a área
        de transferência mudou e confirma falando. A base é a sequência
        conhecida antes da tecla; uma mudança vista há instantes também
        conta, porque a cópia pode ter acontecido antes de este aviso
        chegar (corrida). Limitação: uma cópia feita em outro programa
        no mesmo instante seria confundida com esta."""
        base = self._seq_area
        recente = (self._seq_area_quando
                   and time.monotonic() - self._seq_area_quando < 1.5)
        wx.CallLater(400, self._confirmar_copia_virtual, base, recente)

    def _confirmar_copia_virtual(self, base, recente):
        if not copia_virtual_confirmada(base, sequencia_da_area(), recente):
            self._falar(tr("Nada selecionado para copiar."))
            return
        self._vigiar_area()
        texto = ""
        if wx.TheClipboard.Open():
            try:
                dados = wx.TextDataObject()
                if wx.TheClipboard.GetData(dados):
                    texto = dados.GetText()
            finally:
                wx.TheClipboard.Close()
        if texto:
            self._falar(tr("Copiado, %d caracteres.") % len(texto)
                        if len(texto) != 1 else tr("Copiado, 1 caractere."))
        else:
            self._falar(tr("Copiado."))

    def _copiar_texto_da_pagina(self, texto):
        """Ctrl+C com seleção do DOM: copia e confirma falando."""
        if not texto:
            self._falar(tr("Nada selecionado para copiar."))
            return
        if wx.TheClipboard.Open():
            try:
                wx.TheClipboard.SetData(wx.TextDataObject(texto))
                wx.TheClipboard.Flush()
            finally:
                wx.TheClipboard.Close()
            self._seq_area = sequencia_da_area()
            self._seq_area_quando = 0.0
            self._falar(tr("Copiado, %d caracteres.") % len(texto)
                        if len(texto) != 1 else tr("Copiado, 1 caractere."))
        else:
            log.warning("não consegui abrir a área de transferência "
                        "para copiar a seleção da página")
            self._falar(tr("Não consegui copiar. A área de transferência "
                        "está ocupada."))

    def _copiar_link(self):
        """O endereco da pagina que esta na tela, na area de transferencia."""
        url = self.web.GetCurrentURL() or self._url
        if not url or url == "about:blank":
            wx.MessageBox(tr("Não há nenhuma página aberta."), NOME,
                          wx.OK | wx.ICON_INFORMATION, self)
            return
        if wx.TheClipboard.Open():
            try:
                wx.TheClipboard.SetData(wx.TextDataObject(url))
                wx.TheClipboard.Flush()
            finally:
                wx.TheClipboard.Close()
            try:
                from telezapp.acessibilidade.fala import Fala
                Fala().falar(tr("Link copiado."), interromper=True)
            except Exception:
                log.exception("não consegui falar que o link foi copiado")
        else:
            wx.MessageBox(tr("Não consegui copiar o link. O endereço é:\n%s")
                          % url, NOME, wx.OK | wx.ICON_WARNING, self)

    def _pedir_endereco(self):
        """Caixa para digitar o endereco e abrir nesta janela."""
        atual = self.web.GetCurrentURL() or ""
        if atual == "about:blank":
            atual = ""
        dlg = wx.TextEntryDialog(self, tr("Endereço da página (ou o que buscar):"),
                                 tr("Ir para o endereço"), atual)
        r = dlg.ShowModal()
        texto = dlg.GetValue()
        dlg.Destroy()
        if r != wx.ID_OK:
            self.web.SetFocus()
            return
        destino = normalizar_endereco(texto)
        if destino:
            self.web.LoadURL(destino)
        else:
            self.web.SetFocus()

    def _alternar_leitura(self):
        """Liga ou desliga o modo de leitura: mostra só o artigo da página
        (ou volta a página inteira). O script avisa o resultado."""
        from telezapp.interface import modo_leitura
        self.web.RunScriptAsync(modo_leitura.script_da_leitura(MANIPULADOR))

    def _pedir_texto_da_pagina(self):
        """Extrai o texto visível da página (script assíncrono, como o
        modo de leitura) para abrir na janela de selecionar e copiar."""
        from telezapp.interface import modo_leitura
        self.web.RunScriptAsync(modo_leitura.script_do_texto(MANIPULADOR))

    def _abrir_texto_da_pagina(self, titulo, texto):
        formatado = formatar_texto_da_pagina(titulo, texto)
        if not formatado:
            self._falar(tr("Não encontrei texto nesta página."))
            self.web.SetFocus()
            return
        JanelaTextoDaPagina(self, " ".join((titulo or "").split()),
                            formatado,
                            ao_fechar=lambda: self.web.SetFocus())

    def _avisar_leitura(self, resultado):
        frases = {"ligada": tr("Modo de leitura. Só o artigo."),
                  "desligada": tr("Página inteira."),
                  "nada": tr("Não encontrei um artigo nesta página.")}
        frase = frases.get(resultado)
        if not frase:
            return
        try:
            from telezapp.acessibilidade.fala import Fala
            Fala().falar(frase, interromper=True)
        except Exception:
            log.exception("não consegui falar o modo de leitura")
        if resultado == "nada":
            return
        self._em_leitura = resultado == "ligada"
        self._montar_barra()
        self.web.SetFocus()

    def _atualizar_botoes(self):
        self._voltar.Enable(self.web.CanGoBack())
        self._avancar.Enable(self.web.CanGoForward())

    def _ao_mensagem_da_pagina(self, evt):
        acao = evt.GetString()
        if acao == "fechar":
            wx.CallAfter(self.Close)
        elif acao == "menu":
            wx.CallAfter(self._abrir_menu)
        elif acao == "copiar_link":
            wx.CallAfter(self._copiar_link)
        elif acao == "endereco":
            wx.CallAfter(self._pedir_endereco)
        elif acao == "leitura":
            wx.CallAfter(self._alternar_leitura)
        elif acao == "texto_pagina":
            wx.CallAfter(self._pedir_texto_da_pagina)
        elif acao.startswith("leitura:"):
            wx.CallAfter(self._avisar_leitura, acao.split(":", 1)[1])
        elif acao.startswith("{"):
            try:
                dado = json.loads(acao)
            except ValueError:
                return
            if isinstance(dado, dict):
                if dado.get("t") == "copiar":
                    wx.CallAfter(self._copiar_texto_da_pagina,
                                 dado.get("texto") or "")
                elif dado.get("t") == "copiar_virtual":
                    wx.CallAfter(self._copiar_virtual)
                elif dado.get("t") == "texto_pagina":
                    wx.CallAfter(self._abrir_texto_da_pagina,
                                 dado.get("titulo") or "",
                                 dado.get("texto") or "")
                else:
                    wx.CallAfter(self._ao_dado_do_site, dado)

    # -- exibicao de celular ou de computador, lembrada por site
    def _versao_do_chrome(self):
        try:
            achou = re.search(r"Chrome/(\d+)", self.web.GetUserAgent() or "")
        except Exception:
            achou = None
        return achou.group(1) if achou else "131"

    def _aplicar_modo(self, modo):
        """Troca o agente de usuario e o tamanho da janela (a pagina olha os
        dois para decidir se e celular). Nao recarrega."""
        v = self._versao_do_chrome()
        if modo == sites.CELULAR:
            self.web.SetUserAgent(
                "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/%s.0.0.0 Mobile Safari/537.36" % v)
            if self._tamanho_antes is None:
                if self.IsMaximized():
                    self.Maximize(False)
                self._tamanho_antes = self.GetSize()
            self.SetSize((LARGURA_CELULAR, ALTURA_CELULAR))
        else:
            self.web.SetUserAgent(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/%s.0.0.0 Safari/537.36 Edg/%s.0.0.0"
                % (v, v))
            if self._tamanho_antes is not None:
                self.SetSize(self._tamanho_antes)
                self._tamanho_antes = None
        self._modo = modo

    def _mudar_exibicao(self, evt):
        novo = sites.COMPUTADOR if self._modo == sites.CELULAR \
            else sites.CELULAR
        self._aplicar_modo(novo)
        if self._lembra():
            self._sites.definir_exibicao(
                self.web.GetCurrentURL() or self._url, novo)
        self.web.Reload()

    def _lembra(self):
        """A caixa "lembrar o que foi feito em cada site" das configuracoes."""
        try:
            return bool(config.Config().get("navegador_lembrar_sites"))
        except Exception:
            return True

    # -- o que a pagina manda guardar (campos marcados e senha)
    def _ao_dado_do_site(self, dado):
        if not self._lembra():
            return
        url = self.web.GetCurrentURL() or self._url
        if dado.get("t") == "campos" and isinstance(dado.get("c"), dict):
            self._sites.guardar_campos(url, dado["c"])
        elif dado.get("t") == "senha":
            self._perguntar_senha(url, str(dado.get("u") or ""),
                                  str(dado.get("s") or ""))

    def _perguntar_senha(self, url, usuario, senha):
        if not senha or self._perguntando or self._sites.nunca_guarda(url) \
                or self._sites.mesma_senha(url, usuario, senha):
            return
        self._perguntando = True
        try:
            host = sites.host_do_site(url)
            quem = tr(" de %s") % usuario if usuario else ""
            dlg = wx.MessageDialog(
                self, tr("Guardar a senha%s para %s? Ela fica cifrada neste "
                "computador e é preenchida na próxima vez.") % (quem, host),
                NOME, wx.YES_NO | wx.CANCEL | wx.ICON_QUESTION)
            dlg.SetYesNoCancelLabels(tr("&Guardar"), tr("&Agora não"),
                                     tr("&Nunca neste site"))
            r = dlg.ShowModal()
            dlg.Destroy()
        finally:
            self._perguntando = False
        if r == wx.ID_YES:
            self._sites.guardar_senha(url, usuario, senha)
        elif r == wx.ID_CANCEL:
            self._sites.nunca_guardar(url)

    def _abrir_frase(self):
        """True se os dados guardados podem ser lidos. Com a frase ligada e
        sem a chave deste computador, pede a frase (uma vez por execucao)."""
        if not self._sites.bloqueado():
            return True
        if self._frase_recusada or self._perguntando:
            return False
        self._perguntando = True
        try:
            while True:
                dlg = wx.PasswordEntryDialog(
                    self, tr("Digite a frase das senhas e dos campos guardados "
                    "do navegador para preenchê-los neste computador. "
                    "Cancelar abre os sites sem preencher."), NOME)
                r = dlg.ShowModal()
                frase = dlg.GetValue()
                dlg.Destroy()
                if r != wx.ID_OK:
                    self._frase_recusada = True
                    return False
                if self._sites.desbloquear(frase):
                    return True
                wx.MessageBox(tr("A frase não confere."), NOME,
                              wx.OK | wx.ICON_WARNING, self)
        finally:
            self._perguntando = False

    def _devolver_dados_salvos(self):
        """Depois que a pagina carrega: o que a pessoa marcou e a senha."""
        if not self._lembra() or not self._abrir_frase():
            return
        url = self.web.GetCurrentURL() or self._url
        try:
            campos = self._sites.campos(url)
            if campos:
                self.web.RunScriptAsync("window.__tzRestaurar && "
                                   "window.__tzRestaurar(%s);"
                                   % json.dumps(campos))
            conta = self._sites.senha_guardada(url)
            if conta:
                self.web.RunScriptAsync(
                    "window.__tzPreencherSenha && "
                    "window.__tzPreencherSenha(%s, %s);"
                    % (json.dumps(conta[0]), json.dumps(conta[1])))
        except Exception:
            log.exception("não consegui devolver os dados salvos do site")

    def _esquecer_site(self, evt):
        url = self.web.GetCurrentURL() or self._url
        if wx.MessageBox(
                tr("Esquecer o que foi guardado de %s (campos, senha e exibição)?")
                % sites.host_do_site(url), NOME,
                wx.YES_NO | wx.ICON_QUESTION, self) != wx.YES:
            return
        self._sites.esquecer_site(url)
        if self._modo == sites.CELULAR:
            self._aplicar_modo(sites.COMPUTADOR)
            self.web.Reload()

    def _abrir_menu(self):
        """O Alt dentro da pagina: o menu abre no canto da janela, no lugar
        em que o Alt o abriria."""
        menu, _, _ = self._montar_menu()
        self.PopupMenu(menu, (0, 0))
        menu.Destroy()

    def _ao_tecla(self, evt):
        if evt.GetKeyCode() == wx.WXK_ESCAPE and not evt.HasModifiers():
            self.Close()
            return
        evt.Skip()

    def _abrir_externo(self, evt):
        """A pagina que esta na tela, no navegador padrao do Windows."""
        url = self.web.GetCurrentURL() or self._url
        if url.lower().startswith(("http://", "https://")):
            wx.LaunchDefaultBrowser(url)

    def _ao_titulo(self, evt):
        titulo = evt.GetString()
        self.SetTitle("%s - %s" % (titulo, NOME) if titulo else NOME)

    def _ao_navegado(self, evt):
        if self._em_leitura:    # pagina nova: o modo de leitura acabou
            self._em_leitura = False
            self._montar_barra()
        self._atualizar_botoes()

    def _ao_navegar(self, evt):
        """Link do WhatsApp ou do Telegram (wa.me, tg:, whatsapp:...): usa a
        mesma abertura por dentro do TeleZapp, em vez de carregar a pagina."""
        from telezapp.nucleo import links_externos as links
        url = evt.GetURL()
        esquema = url.lower().split(":", 1)[0]
        if esquema in ("tg", "whatsapp") or links.interpretar(url):
            evt.Veto()
            from telezapp.interface import dialogos
            dialogos.abrir_link(url)

    def _ao_carregar(self, evt):
        self._atualizar_botoes()
        self._devolver_dados_salvos()
        self.web.SetFocus()

    def _ao_erro(self, evt):
        log.warning("navegador interno: erro ao carregar (%s)",
                   evt.GetString())

    def _ao_nova_janela(self, evt):
        # link que abriria aba/janela nova: continua na mesma janela
        self.web.LoadURL(evt.GetURL())
