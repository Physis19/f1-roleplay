"""Transforma uma corrida gravada em fatos para contar uma história.

`montar` devolve um dicionário só com fatos, sem interpretação; `texto` escreve
esse dicionário. O que foi desfeito por flashback fica de fora.
"""

from . import pacotes as p
from .consulta import linhas_validas, nome_da_sessao, pacote, tempo, trechos
from .ids import (CARREIRAS, CLASSIFICATORIAS, CLASSIFICATORIAS_SPRINT, CLIMAS, CORRIDAS, EQUIPES, INFRACOES,
                  PARTES, PISTAS, PNEUS, PUNICOES, SAFETY_CAR, STATUS, TIPOS_SESSAO, nome)

TERMINOU = 3
DURACAO_COMPLETA = 7
DISPUTA_S = 90      # trocas de posição com o mesmo rival dentro disso são uma disputa só
MESMO_LANCE_S = 2   # toque e danos dentro disso são o mesmo incidente; nas corridas conferidas, vêm em até 1,4 s
DANO_MINIMO = 5     # em %; abaixo disso, sem toque, é desgaste ou zebra
CLIMA_MINIMO_S = 5  # ao retomar uma corrida, o jogo oscila o clima por instantes


class SemResumo(Exception):
    """A sessão não existe, não é corrida ou não tem resultado final."""


class _Corrida:
    def __init__(self, banco, numero):
        sessao = banco.execute("SELECT * FROM sessoes WHERE id=? AND tipo IS NOT NULL",
                               (numero,)).fetchone()
        if not sessao:
            raise SemResumo(f"Não existe a sessão {numero}.")
        if sessao["tipo"] not in CORRIDAS:
            raise SemResumo(f"A sessão {numero} não é uma corrida. Escolha uma corrida ou sprint.")
        self.banco = banco
        self.grupo = trechos(banco, sessao)
        self.sessao = self.grupo[-1]
        self.uid = self.sessao["uid"]
        self.eu = self.sessao["jogador"]
        final = pacote(banco, self.uid, p.CLASSIFICACAO)
        participantes = pacote(banco, self.uid, p.PARTICIPANTES)
        if not final or not participantes:
            raise SemResumo(f"A sessão {numero} não tem resultado final gravado.")
        self.resultados = p.ler_classificacao(final)
        self.participantes = p.ler_participantes(participantes)
        self.dados = p.ler_sessao(pacote(banco, self.uid, p.SESSAO))
        self.posicoes = linhas_validas(banco, self.grupo, "posicoes")
        self.minhas = [l for l in self.posicoes if l["carro"] == self.eu]
        self.eventos = [(l["tempo"], *p.ler_evento(l["dados"]))
                        for l in linhas_validas(banco, self.grupo, "eventos")]
        self.pits = self._intervalos_de_pit()
        self.danos = {}  # carro -> linhas
        for l in linhas_validas(banco, self.grupo, "danos"):
            self.danos.setdefault(l["carro"], []).append(l)

    def piloto(self, carro):
        return self.participantes[carro].nome.title() if carro < p.MAX_CARROS else "?"

    def volta(self, instante):
        return max((l["volta"] for l in self.minhas if l["tempo"] <= instante), default=1)

    def _intervalos_de_pit(self):
        """carro -> [(entrada, saída, volta da entrada)]"""
        pits, abertos = {}, {}
        for l in self.posicoes:
            carro = l["carro"]
            if l["pit"] and carro not in abertos:
                abertos[carro] = (l["tempo"], l["volta"])
            elif not l["pit"] and carro in abertos:
                inicio, volta = abertos.pop(carro)
                pits.setdefault(carro, []).append((inicio, l["tempo"], volta))
        for carro, (inicio, volta) in abertos.items():
            pits.setdefault(carro, []).append((inicio, float("inf"), volta))
        return pits

    def no_pit(self, carro, instante):
        # As posições são lidas a cada segundo, então a entrada pode ter sido um pouco antes.
        return any(inicio - 1 <= instante < fim for inicio, fim, _ in self.pits.get(carro, []))


def montar(banco, numero):
    c = _Corrida(banco, numero)
    eu = c.resultados[c.eu]
    classificados = sorted(((carro, r) for carro, r in enumerate(c.resultados) if r.posicao),
                           key=lambda item: item[1].posicao)
    return {
        "sessao": nome_da_sessao(banco, c.sessao),
        "pista": nome(PISTAS, c.sessao["pista"]),
        "data": c.grupo[0]["inicio"],
        "carreira": c.sessao["modo"] in CARREIRAS,
        "gravada": True,
        "voltas_previstas": c.dados.total_voltas,
        "encurtada": c.dados.duracao_corrida != DURACAO_COMPLETA,
        "piloto": c.piloto(c.eu),
        "equipe": nome(EQUIPES, c.participantes[c.eu].equipe_id),
        "fim_de_semana": _fim_de_semana(c),
        "classificacao_gravada": any(_resultado_em(c, s, s["jogador"])
                                     for _, s in _classificatorias(c)),
        "mudanca_no_grid": None,
        "pulou_a_classificacao": False,  # só o save sabe; veja importacao.completar
        "resultado": {
            "largada": eu.grid,
            "chegada": eu.posicao,
            "situacao": nome(STATUS, eu.status),
            "pontos": eu.pontos,
            "paradas": eu.paradas,
            "punicao_s": eu.punicao_s,
            "melhor_volta": tempo(eu.melhor_volta_ms),
        },
        "podio": [c.piloto(carro) for carro, _ in classificados[:3]],
        "diferencas": _diferencas(c, classificados),
        "volta_mais_rapida": _volta_mais_rapida(c, classificados),
        "voltas": _voltas(c),
        "disputas": _disputas(c),
        "posicoes_perdidas_no_pit": _perdidas_no_pit(c),
        "incidentes": _incidentes(c),
        "consertos": _consertos(c),
        "danos_no_fim": _danos_no_fim(c),
        "punicoes": _punicoes(c),
        "companheiro": _companheiro(c),
        "abandonos": [c.piloto(carro) for carro, r in classificados
                      if r.status != TERMINOU and carro != c.eu],
        "clima": _clima(c),
        "safety_car": _safety_car(c),
    }


def _sessoes_do_fim_de_semana(c):
    """tipo -> última sessão gravada desse tipo no fim de semana."""
    if not c.sessao["fim_de_semana_id"]:
        return {c.sessao["tipo"]: c.sessao}
    return {s["tipo"]: s for s in c.banco.execute(
        "SELECT * FROM sessoes WHERE temporada_id=? AND fim_de_semana_id=? AND tipo IS NOT NULL "
        "ORDER BY id", (c.sessao["temporada_id"], c.sessao["fim_de_semana_id"]))}


def _resultado_em(c, sessao, carro):
    final = pacote(c.banco, sessao["uid"], p.CLASSIFICACAO)
    resultados = p.ler_classificacao(final) if final else []
    return resultados[carro] if carro < len(resultados) and resultados[carro].posicao else None


def _fim_de_semana(c):
    gravadas = _sessoes_do_fim_de_semana(c)
    sprint = 16 in c.dados.estrutura[:c.dados.qtd_sessoes]
    linhas = []
    estrutura = list(c.dados.estrutura[:c.dados.qtd_sessoes])
    if c.sessao["tipo"] in estrutura:  # a sprint não pode saber o que vem depois dela
        estrutura = estrutura[:estrutura.index(c.sessao["tipo"]) + 1]
    for tipo in estrutura:
        titulo = {15: "Sprint", 16: "Corrida"}.get(tipo) if sprint else None
        sessao = gravadas.get(tipo)
        # O carro do jogador muda de número entre as sessões.
        r = _resultado_em(c, sessao, sessao["jogador"]) if sessao else None
        linhas.append({
            "sessao": titulo or nome(TIPOS_SESSAO, tipo),
            "gravada": r is not None,
            "pulada": False,
            "posicao": r.posicao if r else None,
            "melhor_volta": tempo(r.melhor_volta_ms) if r else None,
        })
    return linhas


def _distancia(a, b):
    """Diferença de b para a, já com as punições."""
    if a.status != TERMINOU or b.status != TERMINOU:
        return None
    if a.voltas != b.voltas:
        n = abs(a.voltas - b.voltas)
        return f"{n} volta" + ("s" if n > 1 else "")
    segundos = abs((b.tempo_total_s + b.punicao_s) - (a.tempo_total_s + a.punicao_s))
    return f"{segundos:.3f} s".replace(".", ",")


def _diferencas(c, classificados):
    eu = c.resultados[c.eu]
    por_posicao = {r.posicao: (carro, r) for carro, r in classificados}
    linhas = []
    for rotulo, posicao in (("vencedor", 1), ("à frente", eu.posicao - 1),
                            ("atrás", eu.posicao + 1)):
        if posicao == eu.posicao or posicao not in por_posicao:
            continue
        if rotulo == "à frente" and posicao == 1:
            continue  # já está como vencedor
        carro, r = por_posicao[posicao]
        distancia = _distancia(r, eu)
        if distancia:
            linhas.append({"quem": rotulo, "piloto": c.piloto(carro), "posicao": posicao,
                           "distancia": distancia})
    return linhas


def _volta_mais_rapida(c, classificados):
    com_tempo = [(r.melhor_volta_ms, carro) for carro, r in classificados if r.melhor_volta_ms]
    if not com_tempo:
        return None
    ms, carro = min(com_tempo)
    return {"piloto": c.piloto(carro), "tempo": tempo(ms), "minha": carro == c.eu}


def _voltas(c):
    dados = pacote(c.banco, c.uid, p.HISTORICO, c.eu)
    if not dados:
        return []
    _, voltas = p.ler_historico(dados)
    stints = p.ler_stints(dados)
    entradas = [volta for _, _, volta in c.pits.get(c.eu, [])]
    if len(entradas) == len(stints) - 1:
        fins = entradas
    else:
        # Sem uma parada por troca (ex.: bandeira vermelha), usa o que o jogo informa,
        # que nas corridas conferidas vem uma volta antes da entrada no pit.
        fins = [s.volta_final + 1 for s in stints[:-1]]
    linhas = []
    for numero, v in enumerate(voltas, 1):
        if not v.tempo_ms:
            continue
        # Posição logo depois de cruzar a linha; na última volta, a do resultado.
        depois = next((l["posicao"] for l in c.minhas if l["volta"] == numero + 1), None)
        stint = sum(fim < numero for fim in fins)
        linhas.append({
            "volta": numero,
            "tempo": tempo(v.tempo_ms),
            "posicao": depois if depois is not None else c.resultados[c.eu].posicao,
            "pneu": nome(PNEUS, stints[stint].pneu) if stint < len(stints) else "?",
            "pit": numero in entradas,
        })
    return linhas


def _ultrapassagens(c):
    """(instante, rival, eu passei?, alguém estava no pit?)"""
    for t, codigo, e in c.eventos:
        if codigo == "OVTK" and c.eu in (e.carro, e.ultrapassado):
            passei = e.carro == c.eu
            rival = e.ultrapassado if passei else e.carro
            yield t, rival, passei, c.no_pit(c.eu, t) or c.no_pit(rival, t)


def _disputas(c):
    abertas, todas = {}, []
    for t, rival, passei, pit in _ultrapassagens(c):
        if pit:
            continue
        disputa = abertas.get(rival)
        if not disputa or t - disputa["_fim"] > DISPUTA_S:
            disputa = {"rival": c.piloto(rival), "volta_inicial": c.volta(t), "trocas": 0}
            abertas[rival] = disputa
            todas.append(disputa)
        disputa.update(trocas=disputa["trocas"] + 1, volta_final=c.volta(t), levei_a_melhor=passei,
                       _fim=t)
    for disputa in todas:
        del disputa["_fim"]
    return todas


def _perdidas_no_pit(c):
    return sum(1 for t, _, passei, _ in _ultrapassagens(c) if not passei and c.no_pit(c.eu, t))


def _mudancas_de_dano(c, carro):
    """(instante, {parte: (antes, depois)}) das partes que mudaram."""
    antes = dict.fromkeys(PARTES, 0)
    for l in c.danos.get(carro, []):
        mudou = {parte: (antes[parte], l[parte]) for parte in PARTES if l[parte] != antes[parte]}
        antes = {parte: l[parte] for parte in PARTES}
        if mudou:
            yield l["tempo"], mudou


def _pioras(c, carro):
    """(instante, {parte: (antes, depois)}) das partes que pioraram."""
    for t, mudou in _mudancas_de_dano(c, carro):
        pioras = {parte: v for parte, v in mudou.items() if v[1] > v[0]}
        if pioras:
            yield t, pioras


def _somar(danos, pioras):
    """Junta as pioras aos danos, mantendo o valor de antes da primeira."""
    for parte, (antes, depois) in pioras.items():
        danos[parte] = (danos.get(parte, (antes,))[0], depois)


def _com_nomes(danos):
    return {PARTES[parte]: v for parte, v in danos.items()}


def _dano_do_rival(c, carro, toques):
    """O que piorou no carro do rival logo depois dos toques dele com o jogador neste incidente."""
    outros_toques = [(t, e.outro_carro if e.carro == carro else e.carro) for t, codigo, e in c.eventos
                     if codigo == "COLL" and carro in (e.carro, e.outro_carro)
                     and c.eu not in (e.carro, e.outro_carro)]
    danos, outros = {}, []
    for t, pioras in _pioras(c, carro):
        if not any(0 <= t - toque <= MESMO_LANCE_S for toque in toques):
            continue
        _somar(danos, pioras)
        for toque, outro in outros_toques:
            if 0 <= t - toque <= MESMO_LANCE_S and c.piloto(outro) not in outros:
                outros.append(c.piloto(outro))
    # Com `tambem_tocou`, o dano pode ter vindo desses outros carros: o jogo não diz a causa.
    return {"piloto": c.piloto(carro), "danos": _com_nomes(danos), "tambem_tocou": outros}


def _incidentes(c):
    lances = []  # cada um: instante, último instante, toques de cada rival e danos do jogador

    def lance(t):
        if lances and t - lances[-1]["fim"] <= MESMO_LANCE_S:
            lances[-1]["fim"] = t
        else:
            lances.append({"t": t, "fim": t, "toques": {}, "danos": {}})
        return lances[-1]

    acontecimentos = [(t, "toque", e.outro_carro if e.carro == c.eu else e.carro)
                      for t, codigo, e in c.eventos
                      if codigo == "COLL" and c.eu in (e.carro, e.outro_carro)]
    acontecimentos += [(t, "dano", pioras) for t, pioras in _pioras(c, c.eu)]
    for t, tipo, valor in sorted(acontecimentos, key=lambda item: item[0]):
        atual = lance(t)
        if tipo == "toque":
            atual["toques"].setdefault(valor, []).append(t)
        else:
            _somar(atual["danos"], valor)
    return [{"volta": c.volta(l["t"]), "rivais": [c.piloto(carro) for carro in l["toques"]],
             "danos": _com_nomes(l["danos"]),
             "danos_dos_rivais": [_dano_do_rival(c, carro, toques) for carro, toques in l["toques"].items()]}
            for l in lances
            if l["toques"] or sum(d - a for a, d in l["danos"].values()) >= DANO_MINIMO]


def _consertos(c):
    linhas = []
    for t, mudou in _mudancas_de_dano(c, c.eu):
        melhoras = {PARTES[parte]: v for parte, v in mudou.items() if v[1] < v[0]}
        if melhoras:
            linhas.append({"volta": c.volta(t), "partes": melhoras})
    return linhas


def _danos_no_fim(c):
    ultimo = {}
    for _, mudou in _mudancas_de_dano(c, c.eu):
        ultimo.update({parte: depois for parte, (_, depois) in mudou.items()})
    return {PARTES[parte]: valor for parte, valor in ultimo.items() if valor}


def _punicoes(c):
    linhas = []
    for t, codigo, e in c.eventos:
        if codigo != "PENA" or e.carro != c.eu:
            continue
        linhas.append({
            "volta": e.volta,
            "tipo": nome(PUNICOES, e.tipo),
            "motivo": nome(INFRACOES, e.infracao),
            "segundos": e.tempo_s if e.tipo == 4 and e.tempo_s != 255 else None,
            "rival": c.piloto(e.outro_carro) if e.outro_carro < p.MAX_CARROS else None,
        })
    return linhas


def _companheiro(c):
    equipe = c.participantes[c.eu].equipe_id
    carro = next((i for i, r in enumerate(c.resultados)
                  if r.posicao and i != c.eu and c.participantes[i].equipe_id == equipe), None)
    if carro is None:
        return None
    ele, eu = c.resultados[carro], c.resultados[c.eu]
    frente, tras = (eu, ele) if eu.posicao < ele.posicao else (ele, eu)
    return {
        "piloto": c.piloto(carro),
        "largada": ele.grid,
        "chegada": ele.posicao,
        "pontos": ele.pontos,
        "terminei_a_frente": eu.posicao < ele.posicao,
        "distancia": _distancia(frente, tras),
        "classificacao": _duelo_na_classificacao(c, c.participantes[carro].nome),
    }


def _classificatorias(c):
    """Sessões gravadas que definem o grid desta corrida, da última para a primeira."""
    sprint = c.sessao["tipo"] == 15 and 16 in c.dados.estrutura[:c.dados.qtd_sessoes]
    tipos = CLASSIFICATORIAS_SPRINT if sprint else CLASSIFICATORIAS
    gravadas = _sessoes_do_fim_de_semana(c)
    return [(tipo, gravadas[tipo]) for tipo in sorted(tipos & set(gravadas), reverse=True)]


def _duelo_na_classificacao(c, companheiro):
    """Última sessão classificatória da corrida em que os dois participaram."""
    for tipo, sessao in _classificatorias(c):
        dados = pacote(c.banco, sessao["uid"], p.PARTICIPANTES)
        if not dados:
            continue
        # O número do carro muda entre as sessões, então a busca é pelo nome.
        carro = next((i for i, piloto in enumerate(p.ler_participantes(dados))
                      if piloto.nome == companheiro), None)
        ele = _resultado_em(c, sessao, carro) if carro is not None else None
        eu = _resultado_em(c, sessao, sessao["jogador"])
        if eu and ele:
            return {"sessao": nome(TIPOS_SESSAO, tipo), "minha_posicao": eu.posicao,
                    "meu_tempo": tempo(eu.melhor_volta_ms), "posicao": ele.posicao,
                    "tempo": tempo(ele.melhor_volta_ms)}
    return None


def _periodos(c, coluna, minimo):
    """Valores seguidos da coluna, sem repetir nem contar os que duram menos que o mínimo."""
    linhas = linhas_validas(c.banco, c.grupo, "condicoes")
    periodos = []
    for i, l in enumerate(linhas):
        fim = next((x["tempo"] for x in linhas[i + 1:] if x[coluna] != l[coluna]), float("inf"))
        if fim - l["tempo"] < minimo or (periodos and periodos[-1][1] == l[coluna]):
            continue
        periodos.append((l["tempo"], l[coluna]))
    return periodos


def _clima(c):
    return [{"volta": c.volta(t), "clima": nome(CLIMAS, valor)}
            for t, valor in _periodos(c, "clima", CLIMA_MINIMO_S)]


def _safety_car(c):
    return [{"volta": c.volta(t), "tipo": SAFETY_CAR[valor]}
            for t, valor in _periodos(c, "safety_car", 0) if valor in SAFETY_CAR]


def _gravidade(porcentagem):
    for limite, palavra in ((15, "leve"), (40, "moderado"), (70, "grave")):
        if porcentagem < limite:
            return f"dano {palavra}"
    return "dano muito grave"


def _em_palavras(antes, depois):
    """A gravidade do dano, sem esconder o que o carro já tinha antes."""
    agora = _gravidade(depois)
    if not antes:
        return agora
    return f"{agora}, pior que antes" if _gravidade(antes) == agora else f"{agora}; antes, {_gravidade(antes)}"


def _partes(danos):
    return ", ".join(f"{parte} {antes}% → {depois}%" for parte, (antes, depois) in danos.items())


def _plural(n, singular, plural):
    return f"{n} {singular if n == 1 else plural}"


def texto(r):
    """Escreve os fatos em linhas curtas."""
    linhas = [f"{r['sessao']} em {r['pista']}, {r['data']}",
              f"{r['piloto']}, {r['equipe']}"]
    for titulo, itens in secoes(r):
        linhas.extend(["", titulo] + [f"  - {item}" for item in itens])
    return "\n".join(linhas)


def secoes(r, danos_em_palavras=False):
    """Os fatos em frases curtas: [(título, [frases])].

    Com `danos_em_palavras`, os danos saem como alguém de fora do carro os veria,
    sem a porcentagem que só o jogo conhece.
    """
    prontas = []

    def secao(titulo, itens):
        if itens:
            prontas.append((titulo, itens))

    secao("Fim de semana", [
        f"{s['sessao']}: não participou" if s["pulada"]
        else f"{s['sessao']}: sem gravação" if not s["gravada"]
        else f"{s['sessao']}: P{s['posicao']}"
        + (f", melhor volta {s['melhor_volta']}" if s["melhor_volta"] else "")
        for s in r["fim_de_semana"]])

    res = r["resultado"]
    itens = []
    saldo = res["largada"] - res["chegada"]
    # Quem larga do pit pode vir com grid 0.
    if res["largada"]:
        mudanca = ("mesma posição" if not saldo else
                   _plural(abs(saldo), "posição", "posições") + (" a mais" if saldo > 0 else " a menos"))
        itens.append(f"Largou em P{res['largada']} e chegou em P{res['chegada']} ({mudanca})")
    else:
        itens.append(f"Chegou em P{res['chegada']}")
    if res["situacao"] != STATUS[TERMINOU]:
        itens.append(f"Situação: {res['situacao']}")
    itens.append(_plural(res["pontos"], "ponto", "pontos"))
    for d in r["diferencas"]:
        rotulo = {"vencedor": "Para o vencedor", "à frente": "Para quem chegou à frente",
                  "atrás": "Para quem chegou atrás"}[d["quem"]]
        itens.append(f"{rotulo}, {d['piloto']} (P{d['posicao']}): {d['distancia']}")
    itens.append("Pódio: " + ", ".join(r["podio"]))
    rapida = r["volta_mais_rapida"]
    if rapida:
        itens.append(f"Volta mais rápida: {rapida['tempo']}, de {rapida['piloto']}")
    if r["mudanca_no_grid"]:
        itens.append(r["mudanca_no_grid"])
    if res["melhor_volta"]:
        itens.append(f"Melhor volta de {r['piloto']}: {res['melhor_volta']}")
    secao("Resultado", itens)

    secao("Volta a volta", [
        f"Volta {v['volta']}: P{v['posicao']}, {v['tempo']}, pneu {v['pneu']}"
        + (", entrou no pit" if v["pit"] else "") for v in r["voltas"]])

    itens = []
    for d in r["disputas"]:
        voltas = (f"volta {d['volta_inicial']}" if d["volta_inicial"] == d["volta_final"]
                  else f"voltas {d['volta_inicial']} a {d['volta_final']}")
        if d["trocas"] == 1:
            itens.append(f"{'Passou' if d['levei_a_melhor'] else 'Foi passado por'} "
                         f"{d['rival']} ({voltas})")
        else:
            itens.append(f"Disputa com {d['rival']} ({voltas}): {d['trocas']} trocas de posição, "
                         f"terminou {'à frente' if d['levei_a_melhor'] else 'atrás'}")
    if r["posicoes_perdidas_no_pit"]:
        itens.append(f"Perdeu {_plural(r['posicoes_perdidas_no_pit'], 'posição', 'posições')} no pit")
    secao("Disputas na pista", itens)

    def danos(piloto, partes):
        # "Nesse toque" porque o carro pode já ter dano de antes.
        if not partes:
            descricao = "sem dano nesse toque"
        elif danos_em_palavras:
            descricao = ", ".join(f"{parte} ({_em_palavras(*v)})" for parte, v in partes.items())
        else:
            descricao = _partes(partes)
        return f"Carro de {piloto}: {descricao}"

    itens = []
    for i in r["incidentes"]:
        lance = ("Toque com " + " e ".join(i["rivais"]) if i["rivais"]
                 else "Dano sem toque em outro carro")
        if not i["danos"] and not any(rival["danos"] for rival in i["danos_dos_rivais"]):
            itens.append(f"Volta {i['volta']}: {lance}. Nenhum dos carros teve dano nesse toque")
            continue
        frases = [f"Volta {i['volta']}: {lance}", danos(r["piloto"], i["danos"])]
        for rival in i["danos_dos_rivais"]:
            frase = danos(rival["piloto"], rival["danos"])
            if rival["tambem_tocou"]:
                frase += (f", de causa incerta: {rival['piloto']} também tocou em "
                          f"{' e '.join(rival['tambem_tocou'])} quase ao mesmo tempo")
            frases.append(frase)
        itens.append(". ".join(frases))
    for x in r["consertos"]:
        feito = ", ".join(parte + (" (em parte)" if depois else "")
                          for parte, (_, depois) in x["partes"].items())
        itens.append(f"Volta {x['volta']}: {r['piloto']} consertou "
                     + (feito if danos_em_palavras else _partes(x["partes"])))
    if r["danos_no_fim"]:
        itens.append(f"{r['piloto']} terminou com dano: " + ", ".join(
            f"{parte} ({_gravidade(valor)})" if danos_em_palavras else f"{parte} {valor}%"
            for parte, valor in r["danos_no_fim"].items()))
    secao("Incidentes", itens)

    secao("Advertências e punições", [
        f"Volta {x['volta']}: {x['tipo']}" + (f" de {x['segundos']} s" if x["segundos"] else "")
        + f" por {x['motivo']}" + (f", com {x['rival']}" if x["rival"] else "")
        for x in r["punicoes"]])

    comp = r["companheiro"]
    if comp:
        itens = [f"{comp['piloto']} largou em P{comp['largada']} e chegou em P{comp['chegada']}, "
                 + _plural(comp["pontos"], "ponto", "pontos")]
        if comp["distancia"]:
            itens.append(f"{r['piloto']} terminou {'à frente' if comp['terminei_a_frente'] else 'atrás'}"
                         f" por {comp['distancia']}")
        q = comp["classificacao"]
        if q:
            meu, dele = (f" ({q[t]})" if q[t] else "" for t in ("meu_tempo", "tempo"))
            itens.append(f"{q['sessao']}: P{q['minha_posicao']}{meu} contra "
                         f"P{q['posicao']}{dele} de {comp['piloto']}")
        secao("Companheiro de equipe", itens)

    itens = [f"Volta {x['volta']}: {x['clima']}" for x in r["clima"]]
    itens += [f"Volta {x['volta']}: {x['tipo']}" for x in r["safety_car"]]
    if r["abandonos"]:
        itens.append("Abandonos: " + ", ".join(r["abandonos"]))
    secao("Condições da corrida", itens)
    return prontas
