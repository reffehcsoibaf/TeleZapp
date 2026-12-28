# TeleZapp: instruções do projeto

## Credenciais do Telegram na compilação

Antes de publicar uma versão, a compilação precisa levar o api id e o api hash
do Telegram do projeto. Sem eles, quem instala teria de informar os próprios.

- `ferramentas/empacotar.py` só AVISA quando não as acha ("sem api id e api
  hash do Telegram") e termina com sucesso. Conferir o registro da compilação
  todas as vezes. Se o aviso aparecer, NÃO publicar.
- Conferir também que o programa gerado tem o arquivo
  `build-pyinstaller/programa/TeleZapp/_internal/telezapp/_credenciais.pyc`.
- O empacotador as procura, nesta ordem: nas variáveis de ambiente
  `TELEZAPP_API_ID` e `TELEZAPP_API_HASH`; em `telezapp/_credenciais.py`, se
  existir; na configuração do computador; no arquivo dos testes.
- Se nenhuma dessas fontes existir, há uma cópia compilada em
  `telezapp/__pycache__/_credenciais.cpython-313.pyc` (e na versão instalada,
  em `_internal/telezapp/_credenciais.pyc`). Ler dela só para as variáveis de
  ambiente, durante a compilação. Não apagar esse `__pycache__` enquanto não
  houver outra fonte.
- Nunca mostrar os valores na tela nem em registros, e nunca gravá-los em
  arquivo que vá para o git (o repositório é público).
