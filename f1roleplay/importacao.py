"""Traz para o banco as corridas de uma carreira do save.

Uma corrida importada tem o resultado dos 20 pilotos, mas não o que aconteceu na
pista. Se ela também foi gravada, a gravação continua valendo e o save completa.
Na página, as importadas têm número negativo e as gravadas, positivo.
"""

import json

from . import carreiras, save
from . import pacotes as p
from .consulta import nome_da_sessao, pacote, sessoes, trechos
from .ids import (CARREIRAS, CLASSIFICATORIAS, CLASSIFICATORIAS_SPRINT, CORRIDAS, EQUIPES,
                  NACIONALIDADES, PILOTOS, PISTAS, STATUS, TIPOS_SESSAO, nome)

JOGADOR = "jogador"
TREINOS = {1, 2, 3, 4}
# Os ids da telemetria partem da semente da carreira e crescem de forma regular.
PASSO_DA_TEMPORADA, PASSO_DA_ETAPA = 10_000, 100
TEMPORADAS_DO_JOGO = 10
TERMINOU, NAO_TERMINOU = STATUS[3], STATUS[4]


# --- Importar

def _gravadas(banco):
    """{(pista, sprint, pilotos na ordem de chegada): sessão} das corridas de carreira gravadas."""
    achadas = {}
    for s in sessoes(banco):
        final, participantes = (pacote(banco, s["uid"], tipo)
                                for tipo in (p.CLASSIFICACAO, p.PARTICIPANTES))
        if s["modo"] not in CARREIRAS or s["tipo"] not in CORRIDAS or not final or not participantes:
            continue
        pilotos = p.ler_participantes(participantes)
        ordem = sorted((r.posicao, JOGADOR if carro == s["jogador"] else pilotos[carro].piloto_id)
                       for carro, r in enumerate(p.ler_classificacao(final)) if r.posicao)
        achadas[s["pista"], nome_da_sessao(banco, s) == "Sprint",
                tuple(piloto for _, piloto in ordem)] = s
    return achadas


def _gravacao_de(corrida, jogador, gravadas):
    """A ordem de chegada dos 20 pilotos identifica a corrida sem depender de datas."""
    ordem = tuple(JOGADOR if linha[0] == jogador else linha[0]
                  for linha in corrida["dados"]["classificacao"])
    return gravadas.get((corrida["pista"], corrida["sprint"], ordem))


def _ids_das_temporadas(semente):
    return {semente + n * PASSO_DA_TEMPORADA for n in range(TEMPORADAS_DO_JOGO)}


def momento_da_gravacao(banco, sessao):
    """(temporada, etapa), a partir de 0, de uma corrida que ainda não veio do save; ou None."""
    linha = banco.execute("SELECT semente FROM importacoes JOIN temporadas USING (carreira_id) "
                          "WHERE temporada_id=?", (sessao["temporada_id"],)).fetchone()
    if not linha or sessao["temporada_id"] not in _ids_das_temporadas(linha["semente"]):
        return None
    etapa, resto = divmod(sessao["fim_de_semana_id"] - sessao["temporada_id"], PASSO_DA_ETAPA)
    if resto or not 0 <= etapa < PASSO_DA_TEMPORADA // PASSO_DA_ETAPA:
        return None
    return (sessao["temporada_id"] - linha["semente"]) // PASSO_DA_TEMPORADA, etapa


def _dona(banco, semente, casadas):
    """Carreira que já tem esta do save, ou None se ela ainda não foi importada nem gravada."""
    linha = banco.execute("SELECT carreira_id FROM importacoes WHERE semente=?", (semente,)).fetchone()
    if linha:
        return linha["carreira_id"]
    donas = {carreiras.da_temporada(banco, t) for t in
             _ids_das_temporadas(semente) | {s["temporada_id"] for s in casadas}}
    donas.discard(None)
    if len(donas) > 1:
        raise ValueError("As corridas gravadas desta carreira estão em mais de uma carreira aqui. "
                         "Em \"Editar carreira\", solte as que estão no lugar errado.")
    return donas.pop() if donas else None


def _casar(banco, carreira):
    gravadas = _gravadas(banco)
    return [_gravacao_de(c, carreira["jogador"], gravadas) for c in carreira["corridas"]]


def disponiveis(banco, caminho=None):
    """Carreiras do save, com o que já foi importado de cada uma."""
    lista = []
    for c in save.carreiras(caminho):
        try:
            dona = _dona(banco, c["semente"], [s for s in _casar(banco, c) if s])
        except ValueError:
            dona = None  # a explicação aparece ao importar
        ja = banco.execute("SELECT COUNT(*) FROM importadas WHERE carreira_id=?", (dona,)).fetchone()[0]
        campeonato = save.tabela([x for x in c["corridas"] if x["temporada"] == len(c["temporadas"]) - 1])
        posicao, total = _na_tabela(campeonato, c["jogador"])
        lista.append({"semente": c["semente"], "nome": c["nome"], "piloto": c["piloto"].title(),
                      "temporada": len(c["temporadas"]), "corridas": len(c["corridas"]),
                      "novas": max(0, len(c["corridas"]) - ja), "posicao": posicao, "pontos": total,
                      "conferida": c["conferida"], "carreira": dona})
    return lista


def importar(banco, semente, caminho=None):
    """Importa ou atualiza a carreira. Devolve {"id", "novas", "conferida"}."""
    c = next((c for c in save.carreiras(caminho) if c["semente"] == semente), None)
    if not c:
        raise carreiras.NaoExiste("Essa carreira não está mais no save.")
    casadas = _casar(banco, c)
    dona = _dona(banco, semente, [s for s in casadas if s])
    if dona is None:
        dona = carreiras.criar(banco, c["nome"].strip()[:carreiras.NOME_MAXIMO] or "Carreira importada",
                               {"nome": c["piloto"].title()})
    outra = banco.execute("SELECT semente FROM importacoes WHERE carreira_id=?", (dona,)).fetchone()
    if outra and outra["semente"] != semente:
        raise ValueError("As corridas gravadas desta carreira estão em uma que veio de outra do save.")
    antes = banco.execute("SELECT COUNT(*) FROM importadas WHERE carreira_id=?", (dona,)).fetchone()[0]
    perfil = carreiras.perfil(banco, dona)
    with banco:
        # Só preenche o que está em branco: o perfil é do jogador.
        if c["nacionalidade"] in NACIONALIDADES and not perfil["nacionalidade"].strip():
            banco.execute("INSERT OR REPLACE INTO perfis (carreira_id, campo, valor) VALUES (?, ?, ?)",
                          (dona, "nacionalidade", NACIONALIDADES[c["nacionalidade"]]))
        banco.execute("INSERT OR REPLACE INTO importacoes (carreira_id, semente, dados) VALUES (?, ?, ?)",
                      (dona, semente, json.dumps({campo: c[campo] for campo in
                                                  ("jogador", "piloto", "temporadas")})))
        # O id não muda ao atualizar, porque as notas dependem dele.
        banco.executemany(
            "INSERT INTO importadas (carreira_id, temporada, etapa, sprint, pista, uid, dados) "
            "VALUES (?, ?, ?, ?, ?, ?, ?) ON CONFLICT (carreira_id, temporada, etapa, sprint) "
            "DO UPDATE SET pista=excluded.pista, uid=excluded.uid, dados=excluded.dados",
            [(dona, x["temporada"], x["etapa"], x["sprint"], x["pista"],
              trechos(banco, s)[0]["uid"] if s else None, json.dumps(x["dados"]))
             for x, s in zip(c["corridas"], casadas)])
        # As próximas corridas gravadas desta carreira entram nela sem perguntar.
        banco.executemany("INSERT OR IGNORE INTO temporadas (temporada_id, carreira_id) VALUES (?, ?)",
                          [(t, dona) for t in _ids_das_temporadas(semente)
                           | {s["temporada_id"] for s in casadas if s}])
        depois = banco.execute("SELECT COUNT(*) FROM importadas WHERE carreira_id=?", (dona,)).fetchone()[0]
    return {"id": dona, "novas": depois - antes, "conferida": c["conferida"]}


def _retrato(banco, carreira):
    """Tudo o que veio do save para a carreira, para saber se algo mudou."""
    return [[tuple(l) for l in banco.execute(f"SELECT * FROM {tabela} WHERE carreira_id=? ORDER BY 1", (carreira,))]
            for tabela in ("importacoes", "importadas")]


def atualizar(banco, caminho=None):
    """Reimporta só as carreiras que o jogador já importou. Devolve os ids das que mudaram."""
    minhas = {l["semente"]: l["carreira_id"] for l in banco.execute("SELECT * FROM importacoes")}
    if not minhas:
        return []
    mudaram = []
    for c in save.carreiras(caminho):
        # Se os pontos não batem, a importação fica para o jogador, que vê o aviso.
        if c["semente"] not in minhas or not c["conferida"]:
            continue
        carreira = minhas[c["semente"]]
        antes = _retrato(banco, carreira)
        try:
            importar(banco, c["semente"], caminho)
        except ValueError:
            continue  # a explicação aparece ao importar pelo botão
        if _retrato(banco, carreira) != antes:
            mudaram.append(carreira)
    return mudaram


# --- Consultar

def _abrir(linha):
    return {**dict(linha), "sprint": bool(linha["sprint"]), "dados": json.loads(linha["dados"])}


def da_carreira(banco, carreira):
    """Corridas importadas, na ordem em que foram disputadas."""
    return [_abrir(l) for l in banco.execute(
        "SELECT * FROM importadas WHERE carreira_id=? ORDER BY temporada, etapa, sprint DESC", (carreira,))]


def buscar(banco, numero):
    linha = banco.execute("SELECT * FROM importadas WHERE id=?", (-numero,)).fetchone()
    if not linha:
        raise carreiras.NaoExiste("Essa corrida não existe mais.")
    return _abrir(linha)


def da_gravacao(banco, sessao):
    """A corrida do save que corresponde à gravada, ou None."""
    linha = banco.execute("SELECT * FROM importadas WHERE uid=?",
                          (trechos(banco, sessao)[0]["uid"],)).fetchone()
    return _abrir(linha) if linha else None


def origem(banco, carreira):
    """{"jogador", "piloto", "temporadas"} da carreira importada, ou None."""
    linha = banco.execute("SELECT dados FROM importacoes WHERE carreira_id=?", (carreira,)).fetchone()
    return json.loads(linha["dados"]) if linha else None


def uid_das_notas(corrida):
    return corrida["uid"] or f"save:{corrida['id']}"


def nome_do_piloto(piloto, de_onde):
    if piloto == de_onde["jogador"]:
        return de_onde["piloto"].title() or "Jogador"
    return PILOTOS.get(piloto, f"Piloto {piloto}")


def linha_do_jogador(corrida, jogador):
    """(equipe, largada, chegada, terminou, pontos)"""
    return next(linha[1:] for linha in corrida["dados"]["classificacao"] if linha[0] == jogador)


def _na_tabela(tabela, jogador):
    return next(((i, total) for i, (piloto, total) in enumerate(tabela, 1) if piloto == jogador), (0, 0))


def _frase(tabela, de_onde):
    """Posição do jogador e distância para o líder, ou para o segundo se ele lidera."""
    posicao, total = _na_tabela(tabela, de_onde["jogador"])
    frase = f"P{posicao}, com {total} {'ponto' if total == 1 else 'pontos'}"
    if len(tabela) < 2 or not posicao:
        return frase
    outro, pontos = tabela[1 if posicao == 1 else 0]
    distancia = abs(total - pontos)
    if not distancia:
        return f"{frase}, empate em pontos com {nome_do_piloto(outro, de_onde)}"
    return (f"{frase}, {distancia} {'à frente' if posicao == 1 else 'atrás'} de "
            f"{nome_do_piloto(outro, de_onde)}" + (" (líder)" if posicao > 1 else ""))


def campeonato(banco, corrida):
    """Frases sobre o campeonato antes e depois da corrida."""
    de_onde = origem(banco, corrida["carreira_id"])
    da_temporada = [c for c in da_carreira(banco, corrida["carreira_id"])
                    if c["temporada"] == corrida["temporada"]]
    indice = next(i for i, c in enumerate(da_temporada) if c["id"] == corrida["id"])
    etapas = de_onde["temporadas"][corrida["temporada"]]["etapas"]
    frases = [f"Temporada {corrida['temporada'] + 1}, etapa {corrida['etapa'] + 1} de {etapas}"]
    if indice:
        frases.append("Antes desta corrida: " + _frase(save.tabela(da_temporada[:indice]), de_onde))
    depois = save.tabela(da_temporada[:indice + 1])
    frases.append("Depois desta corrida: " + _frase(depois, de_onde))
    if corrida["etapa"] == etapas - 1 and not corrida["sprint"]:
        frases.append(f"Fim da temporada: título de {nome_do_piloto(depois[0][0], de_onde)}")
    return frases


def temporadas_anteriores(banco, carreira, ate):
    """Uma frase por temporada antes da de índice `ate`."""
    de_onde = origem(banco, carreira)
    jogador = de_onde["jogador"]
    todas = da_carreira(banco, carreira)
    frases = []
    for n in range(ate):
        corridas = [c for c in todas if c["temporada"] == n]
        minhas = [linha_do_jogador(c, jogador) for c in corridas if not c["sprint"]]
        if not minhas:
            continue
        tabela = save.tabela(corridas)
        posicao, total = _na_tabela(tabela, jogador)
        equipes = list(dict.fromkeys(nome(EQUIPES, m[0]) for m in minhas))
        partes = [("título conquistado" if posicao == 1 else f"P{posicao} no campeonato"), f"{total} pontos"]
        for rotulo, limite in (("vitória", 1), ("pódio", 3)):
            vezes = sum(m[2] <= limite for m in minhas)
            if vezes:
                partes.append(f"{vezes} {rotulo}{'s' if vezes > 1 else ''}")
        if posicao != 1:
            partes.append(f"título de {nome_do_piloto(tabela[0][0], de_onde)}")
        frases.append(f"Temporada {n + 1} ({' e '.join(equipes)}): " + ", ".join(partes))
    return frases


# --- Fatos

def _classificatorias(corrida):
    tipos = CLASSIFICATORIAS_SPRINT if corrida["sprint"] else CLASSIFICATORIAS
    return [s for s in reversed(corrida["dados"]["sessoes"]) if s["tipo"] in tipos]


def _fim_de_semana(corrida, jogador):
    tem_sprint = any(s["tipo"] == 15 for s in corrida["dados"]["sessoes"])
    linhas = []
    for s in corrida["dados"]["sessoes"]:
        participou = not s["pulada"] and jogador in s["ordem"]
        # Quem cai no Q1 não aparece no Q2: não é ausência. E faltar a um treino é
        # comum demais no jogo para virar assunto.
        if not participou and (not s["pulada"] or s["tipo"] in TREINOS):
            continue
        linhas.append({
            "sessao": "Sprint" if tem_sprint and s["tipo"] == 15 else nome(TIPOS_SESSAO, s["tipo"]),
            "gravada": participou, "pulada": s["pulada"],
            "posicao": s["ordem"].index(jogador) + 1 if participou else None, "melhor_volta": None})
    return linhas


def pulou_a_classificacao(corrida):
    sessoes_ = _classificatorias(corrida)
    return bool(sessoes_) and all(s["pulada"] for s in sessoes_)


def _mudanca_no_grid(corrida, jogador):
    """Frase para quando a largada não é a posição da classificação, ou None."""
    largada = linha_do_jogador(corrida, jogador)[1]
    ultima = next((s for s in _classificatorias(corrida) if jogador in s["ordem"] and not s["pulada"]), None)
    posicao = ultima["ordem"].index(jogador) + 1 if ultima else largada
    if not largada or posicao == largada:
        return None
    return (f"Classificou em P{posicao} e largou em P{largada}: "
            + ("pilotos à frente perderam posições no grid" if largada < posicao
               else "perdeu posições no grid, sem motivo conhecido"))


def _companheiro(corrida, de_onde):
    jogador = de_onde["jogador"]
    equipe, _, chegada, _, _ = linha_do_jogador(corrida, jogador)
    ele = next((l for l in corrida["dados"]["classificacao"] if l[1] == equipe and l[0] != jogador), None)
    if not ele:
        return None
    duelo = None
    for s in _classificatorias(corrida):
        if ele[0] in s["ordem"] and jogador in s["ordem"] and not s["pulada"]:
            duelo = {"sessao": nome(TIPOS_SESSAO, s["tipo"]), "meu_tempo": None, "tempo": None,
                     "minha_posicao": s["ordem"].index(jogador) + 1, "posicao": s["ordem"].index(ele[0]) + 1}
            break
    return {"piloto": nome_do_piloto(ele[0], de_onde), "largada": ele[2], "chegada": ele[3],
            "pontos": ele[5], "terminei_a_frente": chegada < ele[3], "distancia": None,
            "classificacao": duelo}


def fatos(corrida, de_onde):
    """O mesmo dicionário de resumo.montar, sem o que o save não guarda."""
    jogador = de_onde["jogador"]
    equipe, largada, chegada, terminou, pontos = linha_do_jogador(corrida, jogador)
    classificacao = corrida["dados"]["classificacao"]
    return {
        "sessao": "Sprint" if corrida["sprint"] else "Corrida",
        "pista": nome(PISTAS, corrida["pista"]),
        "data": None, "carreira": True, "gravada": False,
        "voltas_previstas": None, "encurtada": corrida["dados"]["encurtada"],
        "piloto": nome_do_piloto(jogador, de_onde), "equipe": nome(EQUIPES, equipe),
        "fim_de_semana": _fim_de_semana(corrida, jogador),
        "classificacao_gravada": True, "pulou_a_classificacao": pulou_a_classificacao(corrida),
        "resultado": {"largada": largada, "chegada": chegada, "pontos": pontos,
                      "situacao": TERMINOU if terminou else NAO_TERMINOU,
                      "paradas": None, "punicao_s": None, "melhor_volta": None},
        "mudanca_no_grid": _mudanca_no_grid(corrida, jogador),
        "podio": [nome_do_piloto(l[0], de_onde) for l in classificacao[:3]],
        "companheiro": _companheiro(corrida, de_onde),
        "abandonos": [nome_do_piloto(l[0], de_onde) for l in classificacao if not l[4] and l[0] != jogador],
        "volta_mais_rapida": None, "posicoes_perdidas_no_pit": 0, "danos_no_fim": {},
        **{campo: [] for campo in ("diferencas", "voltas", "disputas", "incidentes", "consertos",
                                   "punicoes", "clima", "safety_car")},
    }


def completar(gravados, corrida, de_onde):
    """Junta aos fatos de uma corrida gravada o que só o save sabe."""
    do_save = {s["sessao"]: s for s in _fim_de_semana(corrida, de_onde["jogador"])}
    fim_de_semana = [s if s["gravada"] else do_save.get(s["sessao"]) for s in gravados["fim_de_semana"]]
    return {**gravados,
            "fim_de_semana": [s for s in fim_de_semana if s],
            "classificacao_gravada": True,
            "mudanca_no_grid": _mudanca_no_grid(corrida, de_onde["jogador"]),
            "pulou_a_classificacao": pulou_a_classificacao(corrida)}
