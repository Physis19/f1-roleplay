# Arquitetura

Como o projeto funciona por dentro e o que foi descoberto sobre o F1 25 no caminho. Para instalar
e usar, veja o [README](../README.md).

## Visão geral

```
F1 25 ── UDP ──> gravador ──┐
                            ├──> dados/f1roleplay.db ──> fatos + memória ──> prompt
F1 25 ── save ─> importação ┘                                  ^
                                  notas e perfil (página) ─────┘
```

Três decisões explicam o resto:

- **Só a biblioteca padrão do Python**, com SQLite. Não há nada para instalar além do Python: a página
  é feita em React, mas vai compilada no git.
- **O banco guarda o que o jogo mandou, não conclusões.** Disputas, incidentes e balanços são
  calculados na leitura. Assim, uma regra melhor vale também para corridas antigas.
- **O prompt só leva fatos.** O que o programa não sabe vira uma regra que proíbe a LLM de inventar.

## Módulos

| Arquivo | Papel |
|---|---|
| `__main__.py` | Comandos do terminal. |
| `pacotes.py` | Lê os pacotes UDP. Só conhece os que interessam. |
| `gravador.py` | Escuta a rede e grava no banco. |
| `banco.py` | Esquema e abertura do SQLite. |
| `ids.py` | Nomes para os códigos do jogo: pistas, equipes, pilotos, nacionalidades. |
| `consulta.py` | Junta trechos da mesma sessão, descarta o que foi desfeito e atende `listar` e `ver`. |
| `resumo.py` | Transforma uma corrida gravada em um dicionário de fatos e em frases. |
| `save.py` | Encontra, decifra e lê o save. Não conhece o banco. |
| `importacao.py` | Leva as corridas do save para o banco e as associa às gravações. |
| `corridas.py` | Mostra corridas gravadas e importadas do mesmo jeito. |
| `carreiras.py` | Carreiras, perfis e a que carreira cada temporada pertence. |
| `memoria.py` | O que aconteceu na carreira antes de uma corrida. |
| `painel.py` | A carreira inteira em números, para a tela "Carreira". |
| `textos.py` | Guarda os textos que a LLM escreveu. |
| `chunks.py` | Divide os textos guardados em chunks, para a busca. |
| `busca.py` | Busca nos chunks. Por palavras, usa o FTS5 do SQLite, com o índice montado na memória a cada busca. |
| `sentido.py` | Busca por sentido, com embeddings feitos por um modelo local no Ollama. Opcional. |
| `respostas.py` | Responde perguntas com os trechos da busca e um modelo local no Ollama. Opcional. |
| `ollama.py` | Conversa com o Ollama e explica quando ele falta. |
| `mcp.py` | Servidor MCP: só o protocolo, por stdio. |
| `ferramentas.py` | O que a LLM pode consultar e preparar pelo MCP, e as descrições que ela lê para escolher. |
| `avaliacao.py` | Mede a busca com perguntas de `dados/perguntas.json`, escritas à mão. |
| `lembrancas.py` | Trechos de corridas anteriores que o jogador escolhe levar para o prompt. |
| `prompts.py` | Monta o prompt e escolhe as regras. |
| `escrita.py` | Junta do banco tudo o que o prompt leva, para a página e para o MCP. |
| `pagina.py` | Servidor local e API. |
| `estatico/` | A página compilada. Não edite: ela sai de `pagina/`. |
| `simulador.py` | Envia uma corrida inventada, para testar sem o jogo. |

`resumo.montar` e `importacao.fatos` devolvem dicionários com as mesmas chaves. Por isso
`memoria.py` e `prompts.py` não precisam saber de onde a corrida veio: o que o save não guarda chega
vazio ou como `None`.

## Banco

| Tabela | Conteúdo |
|---|---|
| `sessoes` | Uma linha por `uid` recebido, com pista, modo e ids do jogo. |
| `pacotes` | O último pacote de cada tipo, como veio do jogo. |
| `eventos`, `posicoes`, `danos`, `condicoes` | O que muda durante a sessão, com o tempo em que mudou. |
| `notas` | Texto do jogador por corrida. |
| `textos` | O que a LLM escreveu sobre a corrida, com o prompt que gerou cada texto. |
| `embeddings` | Cache dos chunks em números, por modelo. Pode ser apagado. |
| `carreiras`, `perfis`, `temporadas` | Carreiras e a quem pertence cada temporada. |
| `importacoes`, `importadas` | Carreiras e corridas vindas do save. |

- `desfeito` marca linhas apagadas por flashback. Elas continuam no banco, mas não contam.
- A chave das notas e dos textos é o `uid` do primeiro trecho da sessão ou, em corridas só importadas,
  `save:<id>`. Importar de novo não muda o `id`, e por isso as notas sobrevivem.
- O prompt de um texto é o que foi copiado na página, não o que está na tela ao colar a resposta. Fica
  vazio quando não se sabe qual foi. Ele é guardado porque as regras e o banco mudam.
- Os chunks não ficam no banco. `chunks.py` os refaz a partir do texto guardado, que continua como foi
  colado, então mudar a divisão não exige converter nada.
- O prompt diz como escrever as falas da entrevista, porque a divisão depende disso: o negrito marca a pergunta. Uma resposta
  com o nome do piloto em negrito também é reconhecida, já que a LLM nem sempre segue o formato.
- A busca híbrida soma `1 / (60 + posição)` de cada busca (RRF). As notas não entram porque BM25 e cosseno
  têm escalas diferentes.
- A reação dos jornalistas aparece no chunk, mas fica fora do embedding: ela já puxa o assunto seguinte. Tirá-la
  melhorou a busca nas perguntas de teste; deixar só a resposta piorou.
- As respostas usam só os 3 primeiros trechos da busca híbrida: com 5, o acerto foi o mesmo nas perguntas de
  teste, e a resposta demorou mais.
- Se a pergunta cita uma pista ou "a última corrida", `respostas.py` procura só nela e manda os
  fatos gravados, todas as entrevistas e os 4 melhores trechos do resto. Os textos não contam tudo o que o jogo
  gravou, e escolher também entre as entrevistas mudava a resposta conforme o jeito de perguntar. Fatos e
  entrevistas vão sempre na mesma ordem, para o Ollama reaproveitar a leitura na pergunta seguinte.
- Na página, corridas gravadas têm número positivo e as só importadas, negativo.
- O banco usa o modo WAL, para a página abrir enquanto o gravador escreve.

## Telemetria

O que a especificação não deixa claro e foi observado jogando:

- **Retomar uma corrida muda o `uid`**, mas mantém o `sessao_id`. `consulta.trechos` junta as partes,
  e `linhas_validas` descarta o que foi refeito.
- **Flashback** manda o evento `FLBK` com o tempo para onde a sessão voltou. Tudo o que veio depois
  desse tempo é marcado como desfeito.
- **Batida no muro não gera evento.** `COLL` só existe entre carros; no muro, aparece só a mudança
  nos danos.
- **O jogo não diz o que causou um dano.** Ele chega separado do `COLL`, nas corridas conferidas quase sempre em até
  1,4 s. Por isso `resumo.py` liga ao toque o que piorou no carro do rival em até 2 s. O que ele já tinha vira o "antes",
  e se ele também tocou em outro carro logo antes do dano, a causa aparece como incerta.
- **Sessões simuladas não enviam telemetria.** Só o save tem o resultado delas.
- **Em fim de semana com sprint**, a sessão 15 é a sprint e a 16, a corrida. Nos outros, a 15 é a
  corrida.
- **O número do carro do jogador pode mudar** entre sessões do mesmo fim de semana.
- **O piloto criado pelo jogador** chega com o id 255.

## Save

O formato foi documentado pelo
[Swofty Launcher](https://github.com/Swofty-Developments/SwoftyLauncher/blob/main/docs/reference/save-format.md);
o código daqui foi escrito do zero, com base nessa documentação e na consulta ao código deles. Em resumo:

1. O arquivo é cifrado com AES-256-CBC e autenticado com HMAC-SHA256. A autenticação é conferida antes
   de decifrar. A chave não está no projeto: `save.py` a lê de `dados/chave-do-save.txt`, que o git
   ignora. Sem ela, só a importação para de funcionar. Os testes usam uma chave inventada.
2. Dentro há um quadro zstd, e dentro dele uma árvore de dicionários ("bags") e listas com tipos.
3. A carreira aberta por último fica solta na árvore. As outras ficam compactadas em seus slots. O
   slot da aberta também pode ter uma cópia, mas uma corrida atrasada; por isso vale a solta.

A biblioteca padrão não tem AES, então `save.py` traz o seu, só para decifrar. O zstd vem do Python
3.14 ou, antes dele, do comando `zstd`.

### Dentro da carreira

Esta parte foi descoberta comparando o save com corridas gravadas e com as telas do jogo:

| Campo | Significado |
|---|---|
| `random_seed` | Número sorteado ao criar a carreira. É o `temporada_id` da primeira temporada na telemetria. |
| `type_flag` do slot | 1 é uma cópia que o jogo faz antes da corrida; ela é ignorada. |
| `session_list[].id` | Os mesmos tipos de sessão da telemetria. |
| `completion` | 2 é sessão concluída. |
| `skip_state` | 0 jogada, 1 sem participação do jogador, 2 simulada. |
| `entrants` | 3 números por piloto. No primeiro, os 16 bits baixos são o piloto e os 16 seguintes, a equipe. |
| `results_list` | Na ordem de `entrants`, não de chegada. Bits 0 a 4: posição menos 1. Bits 5 a 9: ordem pela volta mais rápida. Do bit 10 em diante: situação, em que 0 é ter terminado. |
| `race_starting_grids` | `race` é o grid da sessão 15 e `race_2`, o da 16. |

O grid pode ser diferente do resultado da classificação por causa de punições. O motivo delas não
é lido hoje.

**Conferência.** `save.py` refaz o campeonato somando as corridas e compara com a classificação que o
jogo guarda no slot. Se não bater, a página avisa.

**Ids da telemetria.** Eles partem do `random_seed`: `temporada_id` soma 10000 por temporada e
`fim_de_semana_id` soma 100 por etapa. Assim, uma corrida gravada entra sozinha na carreira, na
temporada e na etapa certas. Isso foi visto na primeira temporada de uma carreira e na terceira de
outra. Se um id não seguir a regra, a página pergunta a que carreira a corrida pertence.

## Importar e associar

- Uma corrida gravada e uma do save são a mesma quando têm a mesma pista, o mesmo tipo e os pilotos
  na mesma ordem de chegada. Datas não servem: não foi encontrada no save a de cada corrida.
- Em uma corrida que está nos dois, valem os fatos da gravação. O save só completa o fim de semana e
  a explicação do grid.
- Uma corrida gravada que não está no save, mas é anterior a uma que está, foi **refeita**: o jogador
  voltou a um save antigo. Ela continua na lista, mas sai da memória.
- Importar nunca apaga corridas, nem as que sumiram do save.
- Ao abrir, a página reimporta as carreiras que já vieram do save (`importacao.atualizar`). Ficam para o
  botão as que nunca foram importadas e aquelas em que os pontos não batem. Sem o save por perto, a
  página abre com o que já tem.

## Memória e prompts

A memória de uma corrida só conhece o que veio **antes** dela, para que a matéria de uma corrida antiga
não conte o futuro. Pelo mesmo motivo, o prompt de uma sprint não mostra a corrida principal do fim de
semana, e "A história até aqui" só entra na corrida mais recente.

Várias regras do prompt nasceram de erros vistos em textos gerados. Antes de tirar uma, vale saber o
que ela evita:

| Regra | O que a LLM fazia |
|---|---|
| Contato só quando está em "Incidentes" | Transformava disputa por posição em batida. |
| A sprint não define o grid da corrida | Explicava a largada pelo resultado da sprint. |
| O motivo de largada desconhecido não se inventa | Criava uma causa para largar em último. |
| Personagens também não citam passado nem clima | Jornalistas e fãs mencionavam episódios que não existiram. |
| Gravidade do dano em palavras | Repetia porcentagens e termos do jogo. |

As regras mudam com a corrida: só entram as que fazem sentido para aqueles fatos.

## Página

O servidor só escuta em `127.0.0.1`, recusa pedidos com outro `Host` e só aceita JSON nos envios. Isso
impede que outro site aberto no navegador use a página por trás. As notas são salvas enquanto se
digita, e o prompt é refeito junto.

A interface fica em `pagina/`, em React com Vite, e `npm run build` a compila para
`f1roleplay/estatico/`. Os nomes dos arquivos são fixos, sem hash, para o git não acumular um arquivo
novo a cada mudança; o servidor já pede para o navegador não guardar nada. A fonte vai junto, então a
página funciona sem internet.

| Arquivo | Papel |
|---|---|
| `App.jsx` | Carreira escolhida, corrida aberta e diálogos. Toda troca salva antes as notas pendentes. |
| `useNotas.js` | Salva as notas sozinho, sempre na corrida em que foram escritas. |
| `Lista.jsx` | Corridas por temporada, que também servem de calendário. |
| `Corrida.jsx`, `Escrever.jsx` | As duas abas de uma corrida: os fatos e o prompt. |
| `Carreira.jsx`, `Grafico.jsx` | A temporada inteira, a partir de `painel.py`. |

A tela "Carreira" conta a história até hoje, e por isso não usa `memoria.py`, que para antes de cada
corrida. O calendário vem do `track_stat_id` de cada fim de semana do save. Carreiras importadas antes de
ele ser lido só mostram quantas etapas faltam, até a próxima importação.

## MCP

`python3 -m f1roleplay mcp` é aberto pelo aplicativo da LLM, que escreve um pedido JSON-RPC por linha na entrada e lê as
respostas na saída. O modelo decide o que chamar: diferente de `respostas.py`, que busca uma vez antes de perguntar, ele
pode consultar várias vezes.

- **Feito à mão, sem o SDK oficial.** São poucas mensagens, e o projeto só usa a biblioteca padrão. Em troca, mudanças
  no protocolo são por nossa conta. Ele está só em `mcp.py`: trocar pelo SDK não mexe nas ferramentas.
- **Duas gerações do protocolo.** Até a versão 2025-11-25, o cliente se apresenta com `initialize`; desde a 2026-07-28,
  cada pedido traz a versão em `_meta`. O servidor atende às duas, porque os clientes mudam em ritmos diferentes.
- **Dois tipos de erro.** Pedido malformado volta como erro do protocolo. O que a LLM pode corrigir, como uma temporada que
  não existe, volta como resultado com `isError` e diz o que é aceito. Erros internos vão para o stderr, sem detalhes na
  resposta, porque poderiam levar caminhos do computador.
- **Só leitura pelo SQLite** (`mode=ro`), não por cuidado no código. A busca por sentido grava um cache, então a tabela
  `embeddings` ganha uma cópia temporária, que some com a conexão.
- **Uma carreira por servidor**, escolhida ao abrir, para a LLM não misturar duas.
- **As descrições e os avisos são parte do prompt.** As respostas dizem o que falta: corridas sem telemetria, trechos que
  podem não responder e danos dos rivais que só aparecem depois de um toque com o jogador. O último nasceu de um erro: a
  frase dizia só "sem dano", e a LLM a usou para desmentir uma matéria que falava, com razão, da asa quebrada do rival.
  Hoje cada incidente diz o dano de cada carro, mas um rival ainda pode ter danos que não estão ali.
- **`preparar_texto` devolve o prompt da página.** Os dois passam por `escrita.montar`, para não divergirem. Só as regras
  mudam: na página, a LLM não pode citar corridas que não estejam no prompt; no MCP, pode citar também o que as
  ferramentas devolverem.
- **É uma ferramenta, não um "prompt" do MCP.** Os prompts do protocolo são escolhidos pelo usuário em um menu; a ferramenta
  é chamada pela LLM, e basta pedir o texto na conversa.
- **Consultar e escrever têm instruções separadas.** Para responder, a LLM não pode inventar nada; para escrever, precisa
  criar falas e bastidores. Uma regra só para os dois casos seria contraditória.
- **`antes_da_corrida` evita contar o futuro.** As consultas cortam a lista antes de buscar e de somar o campeonato, pela ordem
  da carreira: os números das corridas não seguem essa ordem. O servidor não sabe se a LLM está escrevendo ou respondendo,
  então é ela que manda o parâmetro. As regras de `preparar_texto` dizem qual usar, mas nada obriga.
- **Guardar continua na página.** Só entra na história o texto que o jogador aprovou.

## Testes

`py -m unittest` roda tudo sem o jogo. `simulador.py` cria corridas no formato da telemetria, e
`tests/fabrica_de_save.py` monta um save falso, compactado e cifrado, para não depender do save de
ninguém.

## Quando o jogo mudar

- **Telemetria:** o gravador avisa quando o formato ou o tamanho de um pacote é diferente do esperado.
  Os formatos estão em `pacotes.py`.
- **Save:** a página avisa que o formato não é o conhecido. Comece por `save.abrir`, que cuida da cifra,
  e depois por `save.ler_bag`, que falha se surgir um tipo novo.
- **Pilotos, equipes ou pistas novas:** aparecem como código, por exemplo "desconhecido (99)", até entrarem em `ids.py`.
