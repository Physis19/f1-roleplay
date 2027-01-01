"""As ferramentas que a LLM pode chamar pelo MCP. Todas só leem, e sempre a mesma carreira.

A LLM decide o que chamar pelas descrições: elas também são parte do prompt.
"""

from . import busca, corridas, escrita, painel, resumo
from .prompts import FORMATOS, IDIOMAS, TONS

INSTRUCOES = """Dá acesso à carreira de um piloto em um universo fictício, jogado no F1 25. Quando o usuário diz "eu", \
é esse piloto.

Sempre:
- Use só o que as ferramentas devolvem. Não use o que você sabe sobre a Fórmula 1 real: aqui os resultados são outros.
- Há fatos e textos. Os fatos vêm do jogo. Os textos são matérias, entrevistas e posts escritos no universo: \
contam a versão de personagens, que podem errar ou exagerar. Se discordarem, valem os fatos.

Para responder a uma pergunta:
- Ao usar um texto, diga de quem é a versão.
- Uma pergunta pode precisar de mais de uma ferramenta. Nem tudo o que houve na pista virou texto.
- Se nenhuma ferramenta traz a resposta, diga que não sabe. Não deduza nem invente.

Para escrever uma matéria, entrevista ou posts sobre uma corrida:
- Comece por preparar_texto e siga a tarefa e as regras que ela devolve.
- Aqui você cria: falas, opiniões, emoções e bastidores podem ser inventados. Resultados e acontecimentos da pista, \
não."""


class Recusa(ValueError):
    """A chamada não pode ser atendida. A mensagem é escrita para a LLM."""


def _posicoes(corrida):
    partes = [f"largou em P{corrida['largada']}" if corrida["largada"] else "largada desconhecida",
              f"chegou em P{corrida['chegada']}" if corrida["terminou"]
              else f"não terminou (classificado em P{corrida['chegada']})",
              f"{corrida['pontos']} ponto" + ("" if corrida["pontos"] == 1 else "s")]
    return ", ".join(partes)


def _temporada(titulo, t):
    linhas = [f"## {titulo}", f"Piloto: {t['piloto']}. Equipe: {', '.join(t['equipes'])}."]
    if t["etapas"]:
        linhas.append(f"A temporada tem {t['etapas']} etapas.")
    if t["campeonato"]:
        contadas = len(t["campeonato_corridas"])
        linhas.append(f"Campeonato depois de {contadas} de {len(t['corridas'])} corridas desta lista: " + ", ".join(
            f"{i}º {p['piloto']} ({p['pontos']})" for i, p in enumerate(t["campeonato"], 1)))
    for c in t["corridas"]:
        onde = f"etapa {c['etapa']}, {c['pista']}" if c["etapa"] else c["pista"]
        linhas.append(f"- Corrida {c['id']}: {onde}{', sprint' if c['sprint'] else ''}: {_posicoes(c)}"
                      + ("" if c["gravada"] else " [só o resultado]"))
    return "\n".join(linhas)


def _validas(banco, carreira, antes_da_corrida=None):
    """As corridas que fazem parte da história, na ordem dela. Os números não servem para ordenar."""
    validas = [c for c in corridas.da_carreira(banco, carreira) if not c["refeita"]]
    if antes_da_corrida is None:
        return validas
    return validas[:validas.index(_achar(validas, antes_da_corrida))]


def _achar(validas, numero):
    corrida = next((c for c in validas if c["numero"] == numero), None)
    if not corrida:
        raise Recusa(f"Não há a corrida {numero} nesta carreira. Veja os números em listar_corridas.")
    return corrida


def listar_corridas(banco, carreira, temporada=None, antes_da_corrida=None):
    partes, numeros = [], []
    for i, t in enumerate(painel.montar(banco, carreira, _validas(banco, carreira, antes_da_corrida))["temporadas"], 1):
        # Sem o save, não dá para saber o número da temporada: vale a ordem em que foi gravada.
        numero = t["numero"] or i
        numeros.append(numero)
        if temporada in (None, numero):
            partes.append(_temporada(f"Temporada {numero}" if t["numero"] else f"{i}ª temporada gravada", t))
    if not numeros:
        return "A carreira ainda não tem corridas." if antes_da_corrida is None else "Não há corridas antes dessa."
    if not partes:
        raise Recusa(f"Não há a temporada {temporada}. As que existem: {', '.join(map(str, numeros))}.")
    return "\n\n".join(partes)


def _titulo(corrida, fatos):
    onde = fatos["pista"] + (", sprint" if fatos["sessao"] == "Sprint" else "")
    if corrida["momento"]:
        onde += f", temporada {corrida['momento'][0] + 1}, etapa {corrida['momento'][1] + 1}"
    return f"Corrida {corrida['numero']}: {onde}"


def _secoes(fatos):
    texto = "\n".join(f"{titulo}:\n" + "\n".join(f"- {frase}" for frase in frases)
                      for titulo, frases in resumo.secoes(fatos, True))
    if fatos["incidentes"]:
        # Sem isso, a LLM pode usar o que não aparece aqui para desmentir um texto.
        texto += (f"\n(Cada \"Carro de\" vale só para aquele carro. Dos outros pilotos, só aparece o dano logo depois de "
                  f"um toque com {fatos['piloto']}: eles podem ter tido outros.)")
    return texto


def ver_corrida(banco, carreira, numero, antes_da_corrida=None):
    corrida = _achar(_validas(banco, carreira), numero)
    if numero not in {c["numero"] for c in _validas(banco, carreira, antes_da_corrida)}:
        raise Recusa(f"A corrida {numero} não veio antes da {antes_da_corrida}: o texto não pode usar o que houve nela.")
    fatos = corridas.fatos(banco, corrida)
    linhas = [f"## {_titulo(corrida, fatos)}", f"Piloto: {fatos['piloto']}. Equipe: {fatos['equipe']}."]
    if not fatos["gravada"]:
        linhas.append("Sem telemetria: só o resultado é conhecido. Não se sabe se houve disputas, toques, punições, "
                      "paradas ou chuva.")
    return "\n".join([*linhas, _secoes(fatos)])


def _mesmo_piloto(a, b):
    """O jogo só usa o sobrenome, e a LLM pode mandar o nome inteiro."""
    a, b = set(busca.simples(a).split()), set(busca.simples(b).split())
    return bool(a and b) and (a <= b or b <= a)


def disputas_com(banco, carreira, piloto, antes_da_corrida=None):
    todas = [(c, corridas.fatos(banco, c)) for c in _validas(banco, carreira, antes_da_corrida)]
    gravadas = [(c, f) for c, f in todas if f["gravada"]]
    partes, rivais = [], set()
    for corrida, fatos in gravadas:
        rivais |= {d["rival"] for d in fatos["disputas"]} | {r for i in fatos["incidentes"] for r in i["rivais"]}
        so_dele = {"disputas": [d for d in fatos["disputas"] if _mesmo_piloto(d["rival"], piloto)],
                   "incidentes": [i for i in fatos["incidentes"]
                                  if any(_mesmo_piloto(r, piloto) for r in i["rivais"])],
                   "punicoes": [x for x in fatos["punicoes"] if x["rival"] and _mesmo_piloto(x["rival"], piloto)]}
        if any(so_dele.values()):
            # O resto fica vazio, para as frases serem só sobre esse piloto.
            vazio = {"fim_de_semana": [], "voltas": [], "posicoes_perdidas_no_pit": 0, "consertos": [],
                     "danos_no_fim": {}, "companheiro": None, "clima": [], "safety_car": [], "abandonos": []}
            partes.append(f"## {_titulo(corrida, fatos)}\n{_secoes({**fatos, **vazio, **so_dele})}")
    sem = len(todas) - len(gravadas)
    alcance = f"Procurei nas {len(gravadas)} corridas com telemetria." + (
        f" Das outras {sem}, só o resultado é conhecido: não se sabe se houve disputas." if sem else "")
    if not partes:
        return (f"Nenhuma disputa ou toque gravado com {piloto}. {alcance} Pilotos com quem houve: "
                f"{', '.join(sorted(rivais)) or 'nenhum'}.")
    eu = gravadas[-1][1]["piloto"]
    return "\n\n".join([f"Houve em {len(partes)}. {alcance} \"Passou\" e \"foi passado\" se referem a {eu}.", *partes])


def buscar_nos_textos(banco, carreira, pergunta, formato="", antes_da_corrida=None):
    numeros = {c["numero"] for c in _validas(banco, carreira, antes_da_corrida)}
    try:
        achado = busca.na_carreira(banco, carreira, pergunta, formato, numeros)
    except ValueError as erro:
        raise Recusa(str(erro)) from None
    trechos = achado["trechos"]
    if not trechos:
        return "Nenhum trecho encontrado. Tente outras palavras ou veja os fatos com ver_corrida."
    aviso = "São os trechos mais parecidos com a pergunta, e podem não responder a ela. Contam versões de personagens."
    if achado["aviso"]:
        aviso += " Agora a busca só acha palavras iguais: se faltar algo, tente sinônimos."
    return "\n\n".join([aviso, *(f"[{i}] {c['formato']}, corrida {c['corrida']} | {c['texto']}"
                                 for i, c in enumerate(trechos, 1))])


def preparar_texto(banco, carreira, numero, **opcoes):
    corrida = _achar(_validas(banco, carreira), numero)
    notas = escrita.notas(banco, corrida)
    # Sem lembretes no texto: o usuário copia a mensagem inteira.
    avisos = ["(Você não guarda o texto, e não precisa falar disso: é o usuário que vai colar na página o que quiser "
              "guardar. Por isso, a mensagem com o texto pronto só pode ter o texto.)"]
    if not notas.strip():
        avisos.insert(0, "(O jogador ainda não escreveu notas desta corrida. Antes de começar, diga isso a ele e "
                         "pergunte se quer seguir sem elas.)")
    return "\n".join(avisos) + "\n\n" + escrita.montar(banco, numero, opcoes, notas, com_ferramentas=True)["prompt"]


_ANTES = {"antes_da_corrida": {
    "type": "integer",
    "description": "Número de uma corrida: só vale o que veio antes dela. Use ao escrever um texto sobre essa corrida, "
                   "para ele não contar o futuro. Para responder a perguntas, não mande."}}

# nome -> (função, título, descrição, parâmetros, quais são obrigatórios)
TODAS = {
    "listar_corridas": (
        listar_corridas, "Corridas e resultados",
        "Lista as corridas da carreira, da mais antiga para a mais nova, com largada, chegada e pontos do piloto, e a "
        "classificação do campeonato. Use para perguntas sobre resultados: última corrida, vitórias, pódios, melhor "
        "ou pior corrida. Para a melhor corrida, compare chegada, posições ganhas e pontos, e diga o critério usado. "
        "São fatos do jogo. \"[só o resultado]\" marca corridas sem telemetria: o que houve na pista não foi gravado.",
        {"temporada": {"type": "integer", "description": "Número da temporada, a partir de 1. Sem ele, vêm todas."},
         **_ANTES},
        []),
    "ver_corrida": (
        ver_corrida, "Fatos de uma corrida",
        "Mostra o que o jogo gravou de uma corrida: fim de semana, resultado, volta a volta, disputas na pista com cada "
        "piloto, toques com o dano em cada carro, punições, companheiro de equipe e clima. Use quando a pergunta é sobre uma corrida. "
        "São fatos do jogo e valem mais que os textos. O número vem de listar_corridas; uma pista se repete a cada "
        "temporada, então, sem a temporada na pergunta, prefira a mais nova e diga qual usou.",
        {"numero": {"type": "integer", "description": "O número da corrida em listar_corridas. Pode ser negativo."},
         **_ANTES},
        ["numero"]),
    "disputas_com": (
        disputas_com, "Disputas com um piloto",
        "Reúne todas as disputas por posição, ultrapassagens e toques com um piloto, em toda a carreira. Use para "
        "brigas e rivalidades com alguém. São fatos do jogo. Para saber o que foi dito sobre elas, use também "
        "buscar_nos_textos.",
        {"piloto": {"type": "string", "description": "Sobrenome do outro piloto, como Leclerc."}, **_ANTES},
        ["piloto"]),
    "buscar_nos_textos": (
        buscar_nos_textos, "Busca nos textos",
        "Procura em matérias, entrevistas e posts do universo. Use para o que foi dito, opiniões, bastidores, equipe, "
        "contrato e planos. São versões de personagens, não fatos: para posições, ultrapassagens e toques, use as "
        "outras ferramentas. Sempre traz os trechos mais parecidos, mesmo que nenhum responda: se for o caso, diga que "
        "não sabe.",
        {"pergunta": {"type": "string", "description": "O assunto, com as palavras que devem aparecer no texto."},
         "formato": {"type": "string", "enum": sorted(FORMATOS), "description": "Sem ele, busca em todos."},
         **_ANTES},
        ["pergunta"]),
    "preparar_texto": (
        preparar_texto, "Preparar um texto",
        "Entrega tudo o que é preciso para escrever uma matéria, uma entrevista ou posts sobre uma corrida: a tarefa, o "
        "perfil do piloto, as notas do jogador, os fatos, a memória da carreira e as regras. Use sempre que o usuário "
        "pedir um desses textos, antes de escrever, e siga o que ela devolve. Não serve para responder a perguntas. Os "
        "fatos da corrida já vêm: não precisa de ver_corrida para ela. Só mande as opções que o usuário pediu.",
        {"numero": {"type": "integer", "description": "O número da corrida em listar_corridas. Pode ser negativo."},
         "formato": {"type": "string", "enum": sorted(FORMATOS), "description": "\"redes\" são posts e comentários."},
         "entrevista": {"type": "string", "enum": ["perguntas", "completa"],
                        "description": "Só para entrevista. \"perguntas\", o padrão: você pergunta e o usuário responde "
                                       "como o piloto. \"completa\": você escreve também as respostas."},
         "tom": {"type": "string", "enum": list(TONS), "description": "Só para matéria. O padrão é neutro."},
         "veiculo": {"type": "string", "description": "Só para matéria: o nome do veículo. Sem ele, invente um."},
         "idioma": {"type": "string", "enum": list(IDIOMAS), "description": "O padrão é pt."}},
        ["numero", "formato"]),
}


def descrever():
    """As ferramentas no formato do MCP."""
    return [{"name": nome, "title": titulo, "description": descricao,
             "inputSchema": {"type": "object", "properties": parametros, "required": obrigatorios,
                             "additionalProperties": False},
             "annotations": {"readOnlyHint": True, "openWorldHint": False}}
            for nome, (_, titulo, descricao, parametros, obrigatorios) in TODAS.items()]


def _conferir(argumentos, parametros, obrigatorios):
    """Os argumentos prontos para a função. A LLM nem sempre segue o esquema."""
    if not isinstance(argumentos, dict):
        raise Recusa("Os argumentos precisam ser um objeto.")
    sobram = [a for a in argumentos if a not in parametros]
    if sobram:
        raise Recusa(f"Parâmetro desconhecido: {', '.join(sobram)}. Os aceitos: {', '.join(parametros) or 'nenhum'}.")
    prontos = {}
    for nome, valor in argumentos.items():
        if valor is None:
            continue
        if parametros[nome]["type"] == "integer":
            if isinstance(valor, float) and valor.is_integer():
                valor = int(valor)  # alguns clientes mandam 2.0
            if not isinstance(valor, int) or isinstance(valor, bool):
                raise Recusa(f"{nome} precisa ser um número inteiro.")
        elif not isinstance(valor, str) or not valor.strip():
            raise Recusa(f"{nome} precisa ser um texto.")
        elif valor not in parametros[nome].get("enum", [valor]):
            raise Recusa(f"{nome} precisa ser um destes: {', '.join(parametros[nome]['enum'])}.")
        prontos[nome] = valor
    faltam = [nome for nome in obrigatorios if nome not in prontos]
    if faltam:
        raise Recusa(f"Falta o parâmetro: {', '.join(faltam)}.")
    return prontos


def chamar(banco, carreira, nome, argumentos):
    """O texto que a LLM vai ler."""
    funcao, _, _, parametros, obrigatorios = TODAS[nome]
    return funcao(banco, carreira, **_conferir(argumentos, parametros, obrigatorios))
