"""Monta os prompts de roleplay a partir dos fatos, das notas e do perfil."""

from .resumo import secoes

IDIOMAS = {"pt": "português do Brasil", "en": "inglês"}

TONS = {
    "neutro": "jornalístico e equilibrado",
    "analitico": "analítico, explicando o que decidiu a corrida",
    "critico": "crítico e exigente com o piloto",
    "empolgado": "empolgado, de quem torce pelo piloto",
    "sensacionalista": "sensacionalista, com manchete chamativa",
}

FORMATOS = {"materia", "entrevista", "redes"}

PERFIL = {
    "nome": "Nome", "tratamento": "Tratamento", "nacionalidade": "Nacionalidade", "personalidade": "Personalidade",
    "historia": "História",
}


def _materia(piloto, opcoes):
    veiculo = opcoes.get("veiculo", "").strip()
    onde = (f"para o veículo \"{veiculo}\"" if veiculo
            else "para um veículo de imprensa inventado por você; dê um nome a ele")
    return [
        f"Escreva uma matéria sobre a corrida {onde}.",
        f"Tom: {TONS.get(opcoes.get('tom'), TONS['neutro'])}.",
        f"Fale de {piloto} sempre em terceira pessoa, como personagem da história.",
        "Inclua manchete, linha fina e de 4 a 6 parágrafos.",
        "Escolha os dois ou três fatos mais marcantes e construa o texto em torno deles, "
        "em vez de listar tudo.",
    ]


# chunks.py separa as perguntas por este formato: ao mudar um, confira o outro.
_PERGUNTA = ("Comece cada pergunta com o nome, o sobrenome e o veículo do jornalista em negrito, assim: "
             "**Nome Sobrenome — Veículo:** pergunta.")


def _resposta(piloto):
    return (f"Comece cada resposta com um travessão (—), sem o nome de {piloto} e sem negrito. Escreva gestos e reações "
            "em itálico, em um parágrafo só deles. Deixe uma linha em branco entre os parágrafos.")


def _entrevista(piloto, opcoes):
    if opcoes.get("entrevista") == "completa":
        return [
            f"Escreva a entrevista completa de {piloto} depois da corrida, com perguntas e respostas.",
            "Faça de 6 a 8 perguntas, de jornalistas inventados de veículos diferentes, e inclua "
            "pelo menos uma incômoda, sem avisar no texto qual é.",
            f"As respostas são de {piloto}, em primeira pessoa e coerentes com o perfil e as notas.",
            "Descreva brevemente, em terceira pessoa, reações e gestos quando ajudar a cena.",
            _PERGUNTA,
            _resposta(piloto),
        ]
    return [
        f"Conduza a entrevista de {piloto} depois da corrida. Você faz o papel dos jornalistas, "
        f"inventados e de veículos diferentes, e eu respondo como {piloto}.",
        "Faça uma pergunta por vez e espere minha resposta antes de continuar.",
        "Reaja ao que eu disser: insista se eu fugir do assunto e aproveite contradições.",
        "Faça de 6 a 8 perguntas, com pelo menos uma incômoda, sem avisar qual é, e depois encerre.",
        _PERGUNTA,
        "Depois da última resposta, mande a entrevista inteira em uma só mensagem, para eu copiar de uma vez: a cena "
        "de abertura, todas as perguntas, as minhas respostas e as reações, na ordem. Não escreva mais nada nessa "
        "mensagem além da entrevista e do resumo.",
        "Nela, copie as minhas respostas palavra por palavra: não corrija, não resuma e não complete. "
        + _resposta(piloto),
        f"Termine essa mensagem com um resumo curto da entrevista, em terceira pessoa, com as frases mais "
        f"fortes de {piloto}, sob o título \"### Resumo da entrevista\".",
        "Comece agora, apresentando a cena em uma frase e fazendo a primeira pergunta.",
    ]


def _redes(piloto, opcoes):
    return [
        "Escreva publicações de redes sociais sobre a corrida:",
        f"- 1 publicação de {piloto}, em primeira pessoa;",
        "- 1 publicação da equipe;",
        "- 6 a 8 comentários de fãs inventados, com nomes de usuário, misturando apoio, críticas, "
        "piadas e discussões entre eles;",
        "- 1 publicação de um perfil de notícias inventado.",
        "Use a linguagem típica de rede social, com textos curtos.",
    ]


_TAREFAS = {"materia": _materia, "entrevista": _entrevista, "redes": _redes}


def _memoria(historico):
    """Seção com o que veio antes da corrida, ou None se não há nada."""
    partes = [f"### {titulo}\n" + "\n".join(f"- {item}" for item in itens)
              for titulo, itens in historico["secoes"]]
    if historico["notas"]:
        partes.append("### Notas do jogador em corridas anteriores\n" + "\n".join(
            f"- {titulo}: {' '.join(texto.split())}" for titulo, texto in historico["notas"]))
    if historico.get("trajetoria", "").strip():
        partes.append("### A história até aqui, escrita pelo jogador\n"
                      + historico["trajetoria"].strip())
    return "## Memória da carreira\n" + "\n\n".join(partes) if partes else None


def montar(fatos, notas="", perfil=None, opcoes=None, historico=None, campeonato=(), trechos=(),
           consultar_antes_de=None):
    """`fatos` vem de resumo.montar, `historico`, de memoria.montar e `trechos`, de lembrancas.escolhidas.
    `consultar_antes_de` é o número da corrida, quando a LLM tem as ferramentas do MCP para buscar o que veio antes.

    Levanta ValueError se o formato não existe.
    """
    opcoes = opcoes or {}
    if opcoes.get("formato") not in FORMATOS:
        raise ValueError("Formato desconhecido.")
    # Fora da carreira, o jogador corre como um piloto da F1, então o perfil não vale.
    perfil = {campo: valor.strip() for campo, valor in (perfil or {}).items()
              if campo in PERFIL and valor.strip()} if fatos["carreira"] else {}
    piloto = perfil.get("nome") or fatos["piloto"]

    partes = [
        "Você vai criar material de ficção para um roleplay baseado no jogo F1 25.",
        "## Tarefa\n" + "\n".join(_TAREFAS[opcoes["formato"]](piloto, opcoes))
        + f"\nEscreva em {IDIOMAS.get(opcoes.get('idioma'), IDIOMAS['pt'])}.",
    ]
    if perfil:
        partes.append("## Piloto\n" + "\n".join(
            f"- {rotulo}: {perfil[campo]}" for campo, rotulo in PERFIL.items() if campo in perfil))

    memoria = _memoria(historico) if historico else None
    if memoria:
        partes.append(memoria)
    if trechos:
        partes.append("## O que já foi dito\n" + "\n\n".join(
            f"### {t['onde']} | {t['parte']}\n{t['texto']}" for t in trechos))

    voltas = f", {fatos['voltas_previstas']} voltas" if fatos["voltas_previstas"] else ""
    corrida = [f"{fatos['sessao']} em {fatos['pista']}{voltas}.",
               f"Piloto do roleplay: {piloto}, da equipe {fatos['equipe']}."]
    for titulo, itens in secoes(fatos, danos_em_palavras=True) + (
            [("Campeonato", campeonato)] if campeonato else []):
        corrida.append(f"\n### {titulo}\n" + "\n".join(f"- {item}" for item in itens))
    # O nome que vem do jogo costuma sair cortado ou diferente do que está no perfil.
    partes.append("## Fatos da corrida\n" + "\n".join(corrida).replace(fatos["piloto"], piloto))

    if notas.strip():
        partes.append("## Notas do jogador\n" + notas.strip())

    consulta = consultar_antes_de is not None
    regras = [
        "Os fatos acima são exatos. Não mude nem invente resultados, posições, tempos, voltas, "
        "ultrapassagens ou batidas.",
        "Você pode criar opiniões, falas, emoções e bastidores que combinem com os fatos.",
        "Não afirme que algo é estreia, primeira vez, sequência ou recorde, nem cite corridas "
        "anteriores, a menos que esteja nos fatos, no perfil, na memória"
        + (", em \"O que já foi dito\"" if trechos else "")
        + (", nas notas ou no que as ferramentas devolverem." if consulta else " ou nas notas."),
        "Isso também vale para o que jornalistas, fãs e outros personagens dizem: eles podem exagerar "
        "na opinião, mas não citar episódios passados, de nenhum piloto, nem clima, calor ou horário "
        "que não estejam aqui" + (" ou no que as ferramentas devolverem." if consulta else "."),
        "Escreva como quem viu a corrida de fora: use poucos números, prefira descrever a citar "
        "tempos exatos e não use dados que só o jogo mostraria.",
        "A gravidade dos danos é só uma referência: em vez de repetir \"dano moderado\", descreva "
        "com suas palavras o estado do carro e o efeito na corrida.",
        "\"Sem gravação\" quer dizer que não há dados daquela sessão; não comente o resultado dela.",
        "\"Dano sem toque em outro carro\" não tem causa conhecida; não invente uma, a menos que "
        "as notas digam.",
        "Só descreva contato entre carros quando ele estiver em \"Incidentes\". Disputa ou troca de "
        "posição não é batida: não use expressões como \"trocou tinta\" para ela.",
    ]
    if any(rival["tambem_tocou"] for i in fatos["incidentes"] for rival in i["danos_dos_rivais"]):
        regras.append("Em dano com \"causa incerta\", não afirme qual dos toques o causou.")
    if fatos["sessao"] != "Sprint" and any(s["sessao"] == "Sprint" for s in fatos["fim_de_semana"]):
        regras.append("O resultado da sprint não define o grid da corrida principal. Não ligue um ao outro.")
    if not fatos["gravada"]:
        regras.append("Desta corrida só se conhece o resultado. Não invente ultrapassagens, batidas, "
                      "paradas, clima nem o motivo de um abandono, a menos que estejam nas notas; "
                      "construa o texto com o resultado, o campeonato e o contexto.")
    if fatos["pulou_a_classificacao"]:
        regras.append(f"{piloto} não participou da classificação, e isso explica a posição de largada. "
                      "O motivo da ausência é desconhecido: não invente um, a menos que esteja nas "
                      "notas ou na história.")
    elif fatos["resultado"]["largada"] and not fatos["classificacao_gravada"]:
        regras.append("A classificação não foi gravada, então o motivo da posição de largada é "
                      "desconhecido. Não invente um, a menos que esteja nas notas ou na história.")
    if memoria:
        regras.append("O texto é sobre esta corrida. Use a memória da carreira só como contexto, em "
                      "uma ou duas referências naturais, sem recontar o passado.")
        if not historico["completa"]:
            regras.append("A memória só conta as corridas gravadas. Não apresente os pontos somados "
                          "como a pontuação oficial do campeonato.")
    if trechos:
        regras.append("\"O que já foi dito\" traz trechos de textos sobre corridas anteriores. São falas e "
                      "opiniões de personagens: se algum contradisser os fatos, valem os fatos.")
        regras.append("Use esses trechos como lembrança, em uma ou duas referências naturais: alguém pode "
                      f"cobrar uma fala antiga, e {piloto} pode mantê-la ou mudar de ideia. Entre aspas, "
                      "só cite o que está escrito ali. Não recrie a cena antiga nem repita as perguntas dela.")
    if consulta:
        regras += [
            f"Ao usar as outras ferramentas para este texto, mande sempre antes_da_corrida={consultar_antes_de}: quem "
            "fala aqui não sabe o que veio depois.",
            "Antes de começar, procure em buscar_nos_textos algo que valha lembrar: o melhor é uma posição que "
            f"{piloto} tomou sobre algo que se repete nesta corrida. Use uma ou duas lembranças, não mais. Se nada "
            "servir, escreva sem.",
            "Os textos guardados trazem falas e opiniões de personagens: se algum contradisser os fatos, valem os "
            f"fatos. Alguém pode cobrar uma fala antiga, e {piloto} pode mantê-la ou mudar de ideia. Entre aspas, só "
            "cite o que a ferramenta devolveu. Não recrie a cena antiga nem repita as perguntas dela.",
        ]
    if fatos["encurtada"]:
        regras.append("A corrida foi encurtada no jogo. Não comente a duração nem o total de voltas; "
                      "trate-a como uma corrida normal.")
    if notas.strip():
        regras.insert(1, "As notas do jogador fazem parte da história: use-as para dar contexto "
                         "e direção ao texto.")
    if perfil.get("tratamento"):
        regras.append(f"Trate {piloto} no {perfil['tratamento']}, mesmo que as notas usem outra forma.")
    elif fatos["carreira"]:
        regras.append(f"Se o perfil e as notas não indicarem como tratar {piloto}, evite palavras "
                      "que marquem gênero.")
    partes.append("## Regras\n" + "\n".join(f"- {regra}" for regra in regras))
    return "\n\n".join(partes) + "\n"
