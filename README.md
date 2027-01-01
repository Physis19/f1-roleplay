# f1-roleplay

> **In English:** a personal tool that records F1 25 telemetry and turns my career races into prompts for
> fake articles, interviews and social posts. Local only, Python standard library + SQLite, React page.
> The interface and docs are in Portuguese.

Transforma suas corridas do F1 25 em material de roleplay. Ele grava a telemetria enquanto
você joga, junta os fatos com as suas notas e monta um prompt para você colar na LLM que
preferir e receber matérias, entrevistas ou posts de redes sociais.

Tudo roda no seu computador, só com o Python. O programa não envia nada a nenhuma LLM: quem
copia e cola o prompt é você. Se quiser, dá para [ligar uma LLM à carreira](#perguntar-e-escrever-com-uma-llm-mcp): aí ela lê
o que precisar, inclusive as notas e o perfil.

![Tela da carreira: posição no campeonato, classificação e o resultado de cada corrida da temporada](docs/imagens/carreira.png)

As imagens e os exemplos usam uma piloto fictícia. Um trecho de prompt:

```
## Fatos da corrida
Corrida em Xangai, 56 voltas.
Piloto do roleplay: Ana Prado, da equipe Williams.

### Resultado
- Largou em P8 e chegou em P3 (5 posições a mais)
- Pódio: Norris, Verstappen, Ana Prado

### Disputas na pista
- Disputa com Leclerc (voltas 41 a 43): 3 trocas de posição, terminou à frente

### Campeonato
- Depois desta corrida: P4, com 27 pontos, 23 atrás de Norris (líder)
```

E um exemplo do tipo de texto que ele busca:

> Leclerc atacou, passou e levou o troco. Três voltas depois, era Ana Prado quem abria
> distância rumo a um pódio que a oitava posição no grid não prometia.

## O que ele faz

- **Grava** resultado, posições, disputas, toques, danos, paradas, punições e clima.
- **Resume** a corrida em fatos, sem o que foi desfeito por flashback.
- **Importa do save** o resultado das corridas simuladas ou jogadas sem o gravador.
- **Lembra da carreira**: campeonato, temporadas anteriores, sequências, rivais e o duelo com
  o companheiro de equipe.
- **Gera prompts** de matéria, entrevista ou redes sociais, com regras para a LLM não inventar
  resultados.

## Instalar

1. Instale o [Python](https://www.python.org/downloads/) 3.14 ou mais novo no Windows. Do 3.10
   em diante tudo funciona, menos a importação do save.
2. Baixe este projeto para uma pasta sua, como `Documentos`.
3. No F1 25, abra as configurações de telemetria e use:

   | Opção | Valor |
   |---|---|
   | Telemetria UDP | Ligada |
   | Broadcast | Desligado |
   | Endereço IP | `127.0.0.1` |
   | Porta | `20777` |
   | Taxa de envio | `20Hz` |
   | Formato | `2025` |

4. Se quiser importar do save, crie o arquivo `dados/chave-do-save.txt` (e a pasta `dados`, se ela ainda não
   existir) com a chave do save, em 64 dígitos hexadecimais. Ela não vem com este projeto; a
   [documentação do Swofty Launcher](https://github.com/Swofty-Developments/SwoftyLauncher/blob/main/docs/reference/save-format.md#cipher)
   explica como o arquivo é cifrado. Sem a chave, só a importação não funciona.

## Usar

### 1. Grave

Dê dois cliques em `gravar.bat` **antes** de entrar na pista e deixe a janela aberta. No fim da
corrida, espere a mensagem "Resultado final salvo" antes de sair da tela de resultados. Para
encerrar, aperte Ctrl+C.

O que acontece com o gravador fechado não pode ser recuperado depois; só o resultado vem do save.

### 2. Abra a página

Dê dois cliques em `pagina.bat`. O navegador abre em `http://127.0.0.1:8025`, um endereço que só
existe no seu computador.

Quando aparece uma temporada nova, a página pergunta se é uma carreira nova ou a continuação de
outra. Corridas fora do modo carreira ficam em "Corridas avulsas".

![Tela de uma corrida: resultado, campeonato, disputas, incidentes e a lista de corridas da temporada](docs/imagens/corrida.png)

### 3. Importe do save (opcional)

"Importar do save" traz as carreiras de piloto do jogo, com largada, chegada, pontos e campeonato
de todas as corridas. As que você também gravou continuam com os detalhes da gravação. Depois de
jogar mais, é só abrir ou recarregar a página: as carreiras já importadas são atualizadas sozinhas, e
suas notas são mantidas.

O save só é lido, nunca alterado.

### 4. Preencha o perfil

Em "Editar carreira", descreva o personagem. É opcional, mas é o que mais muda o texto:

- **Tratamento** e **personalidade** definem como a LLM fala do piloto e como ele responde.
- **A história até aqui** guarda o que os números não contam, como brigas na equipe ou negociações
  de contrato. Só entra no prompt da corrida mais recente, para não contar o futuro em uma antiga.

### 5. Escreva as notas e copie o prompt

Escolha a corrida, abra a aba "Escrever" e conte como ela foi: estratégia, clima na equipe, uma briga que marcou. As notas
são salvas sozinhas e valem ainda mais em uma corrida só importada, em que o programa conhece
apenas o resultado.

Quando houver textos guardados de corridas anteriores, "O que já foi dito" traz falas antigas para o prompt.
Clique em um piloto citado nas notas ou busque um assunto, e escolha até 5 trechos. Assim, um jornalista pode
cobrar algo que o piloto disse antes.

Depois escolha o formato e as opções, copie o prompt e cole na LLM. Se gostar do resultado, cole a resposta
em "Texto que a LLM escreveu": ela fica guardada na corrida, junto com o prompt que a gerou.

![Aba "Escrever": as notas e as opções à esquerda e o prompt pronto à direita](docs/imagens/escrever.png)

### 6. Acompanhe a carreira

"Carreira", no topo, mostra a temporada inteira: classificação, resultados, pontos corrida por
corrida, o duelo com o companheiro e os rivais. A classificação e o calendário vêm do save; se eles
parecerem atrasados, confira se o jogo já salvou a corrida e recarregue a página.

## Jogar no Windows e escrever no Linux

Só o gravador precisa do Windows. Com o disco do Windows montado no Linux, a página pode usar o
banco e o save que estão nele:

```
python3 -m f1roleplay --banco "DISCO/caminho/f1-roleplay/dados/f1roleplay.db" \
  pagina --save "DISCO/Program Files (x86)/Steam/userdata/ID/3059520/remote/savegame@profile#NXDSMWW.BWW"
```

- Com um Python anterior ao 3.14, a importação do save precisa do comando `zstd` instalado.
- Desligue o Windows sem hibernar. Hibernado, o disco pode montar só para leitura.
- Feche a página antes de desmontar o disco.
- Use sempre o mesmo banco. Sem `--banco`, a página abre o de `dados/` na pasta do projeto.

## Problemas comuns

**"Nenhum pacote do jogo chegou".** Confira se a telemetria está ligada e se a porta é a mesma nos
dois lados.

**"O gravador já está aberto, ou outro programa usa essa porta?"** Procure outra janela do gravador ou
outro programa de telemetria usando a porta `20777`. Feche-o, ou mude a porta no jogo e use `py -m f1roleplay gravar --porta NÚMERO`.

**A corrida gravada não aparece na página.** Só aparecem corridas e sprints com o resultado final
salvo. `py -m f1roleplay listar` mostra tudo o que foi gravado, inclusive sessões incompletas.

**Uma sessão aparece como "sem gravação".** Ela foi simulada ou jogada com o gravador fechado.
O jogo não envia telemetria de sessões simuladas.

**A temporada foi para a carreira errada.** Em "Editar carreira", solte a temporada. A
página pergunta de novo, e nada se perde. A opção não aparece quando o save confirma que a temporada é
daquela carreira.

**O save não foi encontrado.** A busca cobre as pastas padrão da Steam e do EA app. Em outro lugar,
use `py -m f1roleplay pagina --save ARQUIVO`.

**"A chave não abre este save" ou "O formato do save não é o conhecido".** Confira o arquivo da chave. Se
ele está certo, uma atualização do jogo deve ter mudado o save. O que já foi importado continua valendo, e
o gravador não depende do save.

## Buscar nos textos

A tela "Buscar" procura nos textos guardados da carreira. Sem instalar nada, ela só acha palavras iguais. Com o
[Ollama](https://ollama.com) ligado e este modelo de cerca de 1 GB, acha também o que foi dito de outro jeito:

```
ollama pull nomic-embed-text-v2-moe
```

O modelo roda no seu computador, e os textos não saem dele. A primeira busca com ele demora mais, porque
prepara todos os textos.

Depois de buscar, **Responder à pergunta** entrega os textos a outro modelo, que escreve a resposta. Ele também
roda no seu computador, precisa de cerca de 5 GB de memória livre e de mais um download, de 2,5 GB:

```
ollama pull qwen3:4b-instruct
```

Se a pergunta cita uma pista ou "a última corrida", ele lê os fatos gravados, as entrevistas e os
melhores trechos dela. Sem placa de vídeo, a primeira pergunta sobre uma corrida pode levar um minuto.

O modelo é pequeno e pode errar. Os trechos citados aparecem abaixo da resposta, para conferir, e os outros
que ele leu ficam recolhidos.
"Copiar pergunta e trechos" copia o que ele leu, para fazer a mesma pergunta a outra LLM.
Perguntas de contar, como "quantas corridas eu venci?", não funcionam aqui: veja a tela "Carreira".

## Perguntar e escrever com uma LLM (MCP)

O [MCP](https://modelcontextprotocol.io) é um padrão que liga uma LLM a ferramentas. Com ele, aplicativos como o
Antigravity e o Gemini CLI consultam a sua carreira sozinhos, e você pergunta em uma conversa comum: "quais foram as
minhas brigas com o Leclerc?" ou "qual foi a minha melhor corrida?".
Ela também escreve sem você copiar o prompt: "faça a entrevista de Ímola".

| Ferramenta | O que a LLM consulta |
|---|---|
| `listar_corridas` | Largada, chegada e pontos de cada corrida, e o campeonato. |
| `ver_corrida` | Os fatos de uma corrida: disputas, toques, punições, volta a volta. |
| `disputas_com` | As disputas e os toques com um piloto em toda a carreira. |
| `buscar_nos_textos` | Matérias, entrevistas e posts guardados. Com o Ollama ligado, também por sentido. |
| `preparar_texto` | O prompt de uma matéria, entrevista ou posts: notas, perfil, fatos, memória e regras. |

As ferramentas só leem: o banco é aberto de um jeito que não permite escrever nele.

**Para escrever um texto:** corra, anote na página e peça à LLM. Ela monta o mesmo prompt da página e ainda pode buscar
falas antigas sozinha.

- Na entrevista, ela pergunta e você responde. No fim, ela manda a entrevista inteira em uma só mensagem, para você
  copiar de uma vez. Confira se as suas respostas não mudaram. Para ela escrever tudo, peça "a entrevista completa".
- Na matéria, dá para pedir o tom e o veículo: "uma matéria crítica sobre Ímola, para a Rádio Pista".
- Nada é guardado sozinho: se gostar do texto, cole-o na página, como antes.
- Em uma corrida antiga, a LLM é orientada a só consultar o que veio antes dela. Se algo do futuro aparecer, avise-a.

Para configurar, acrescente isto ao arquivo do seu aplicativo, com o caminho da pasta do projeto:

```json
{
  "mcpServers": {
    "f1-roleplay": {
      "command": "python3",
      "args": ["-m", "f1roleplay", "mcp"],
      "cwd": "/caminho/f1-roleplay"
    }
  }
}
```

| Aplicativo | Arquivo |
|---|---|
| [Antigravity](https://antigravity.google/docs/mcp) | `~/.gemini/config/mcp_config.json` |
| [Gemini CLI](https://geminicli.com/docs/tools/mcp-server) | `~/.gemini/settings.json` |

Testado no Antigravity 2.43, no Linux. O aplicativo abre e fecha o servidor sozinho; a página e o gravador não
precisam estar abertos.

- **No Windows**, use `"command": "py"` e dobre as barras do caminho: `"C:\\Users\\..."`.
- **Com outro banco**, ponha o caminho antes do `mcp`: `["-m", "f1roleplay", "--banco", "CAMINHO", "mcp"]`.
- **Com mais de uma carreira**, vale a mais nova que não está arquivada. Para escolher, acrescente `"--carreira", "1"`
  no fim dos `args`. `py -m f1roleplay mcp --carreira 0` mostra o número de cada uma.
- **Abra o aplicativo em uma pasta vazia**, não na do projeto. Assim ele usa as ferramentas em vez de ler o código.
- **Depois de atualizar o projeto**, reinicie o servidor no aplicativo.

**O que sai do seu computador:** se a LLM roda na nuvem, a empresa dela recebe as suas perguntas e tudo o que as
ferramentas devolverem. Isso inclui trechos dos textos e, quando você pede um texto, as notas daquela corrida e das
anteriores, o perfil do piloto e "A história até aqui". Não escreva ali o que não quer enviar.

A LLM pode errar. Os textos contam a versão de personagens, e as corridas que só vieram do save não têm disputas nem
toques.

## Seus dados

Gravações, notas, textos e perfis ficam em `dados/f1roleplay.db`, fora do git. Para fazer uma cópia de
segurança, feche o gravador e a página e copie esse arquivo.

## Pelo terminal

```
py -m f1roleplay listar      # sessões gravadas
py -m f1roleplay ver 2       # classificação da sessão 2
py -m f1roleplay resumo 16   # fatos da corrida 16
py -m f1roleplay buscar "briga com Verstappen"   # busca nos textos guardados
py -m f1roleplay chunks 16   # como os textos da corrida 16 são divididos para a busca
py -m f1roleplay mcp         # servidor MCP; quem o abre é o aplicativo da LLM
```

## Desenvolver

[docs/arquitetura.md](docs/arquitetura.md) explica como o projeto funciona por dentro, e
[CLAUDE.md](CLAUDE.md), as convenções de commits e branches. Para rodar os testes:

```
py -m unittest
```

A página é feita em React e fica em `pagina/`. O resultado compilado vai para o git, em
`f1roleplay/estatico/`, para que só quem mexe nela precise do [Node](https://nodejs.org/) 22.12 ou
mais novo:

```
cd pagina
npm install
npm run dev      # abre com atualização automática; deixe o pagina.bat rodando junto
npm run build    # gera os arquivos que o Python serve; faça antes do commit
```

Para ver o gravador funcionando sem o jogo, use um banco separado e rode cada comando em um terminal:

```
py -m f1roleplay --banco dados/teste.db gravar
py -m f1roleplay simular
```

## Créditos

- [Swofty Launcher](https://github.com/Swofty-Developments/SwoftyLauncher), que documentou o formato
  do save. É graças a esse trabalho que a importação existe.
- [Saira Semi Condensed](https://fonts.google.com/specimen/Saira+Semi+Condensed), a fonte da página, sob
  a licença SIL OFL 1.1.
- [MacManley/f1-25-udp](https://github.com/MacManley/f1-25-udp), transcrição da especificação da
  telemetria da EA feita pela comunidade.

## Licença

O código está sob a licença [MIT](LICENSE). As partes de outros autores estão em
[LICENCAS-DE-TERCEIROS.md](LICENCAS-DE-TERCEIROS.md).

## Aviso

Este é um projeto pessoal, feito por fã e sem fins comerciais. Uso para as minhas carreiras e deixo aqui
para quem quiser aproveitar, sem garantia nem suporte.

Ele não tem nenhuma associação com a FIA, a Fórmula 1, a Formula One Management (FOM), a EA ou a
Codemasters, nem é aprovado ou patrocinado por elas. F1, Fórmula 1 e as demais marcas citadas pertencem
aos seus donos.

**Disclaimer.** This is a personal, non-commercial fan project, provided as is, without warranty or support.
It is not affiliated with, endorsed by or sponsored by the FIA, Formula 1, Formula One Management (FOM), EA or
Codemasters. F1, Formula 1 and all other trademarks mentioned belong to their respective owners.
