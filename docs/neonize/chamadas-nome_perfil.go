package main

// Nome de perfil ausente. O whatsmeow so grava Store.PushName a partir do
// estado critical_block; quando esse estado falha (LTHash diferente e o celular
// nao manda a copia), a conta nunca fica "disponivel" (ErrNoPushName) e o
// WhatsApp nao informa quem esta online. O nome da propria conta tambem chega
// nas mensagens que ela envia e no historico, e fica guardado entre os contatos:
// daqui ele e copiado para o aparelho.

import (
	"context"
	"sync"

	"go.mau.fi/whatsmeow"
	"go.mau.fi/whatsmeow/types"
)

var avisouSemNome sync.Map

func garantirNomeDePerfil(cli *whatsmeow.Client) {
	if cli == nil || cli.Store == nil || cli.Store.PushName != "" || cli.Store.Contacts == nil {
		return
	}
	ctx := context.Background()
	for _, jid := range []types.JID{cli.Store.GetJID(), cli.Store.GetLID()} {
		if jid.IsEmpty() {
			continue
		}
		contato, err := cli.Store.Contacts.GetContact(ctx, jid.ToNonAD())
		if err != nil {
			cli.Log.Warnf("nome de perfil: nao consegui ler o proprio contato: %v", err)
			continue
		}
		nome := contato.PushName
		if nome == "" || nome == "-" {
			nome = contato.BusinessName
		}
		if nome == "" || nome == "-" {
			continue
		}
		cli.Store.PushName = nome
		if err = cli.Store.Save(ctx); err != nil {
			cli.Log.Warnf("nome de perfil: recuperado, mas nao consegui gravar: %v", err)
		} else {
			cli.Log.Warnf("nome de perfil: estava vazio; recuperado do proprio contato")
		}
		return
	}
	if _, ja := avisouSemNome.LoadOrStore(cli, true); !ja {
		cli.Log.Warnf("nome de perfil: vazio e nenhum nome guardado para a propria conta")
	}
}
