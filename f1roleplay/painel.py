"""A carreira vista por inteiro: temporadas, campeonato, companheiro e rivais.

Aqui vale a história até hoje. O que alimenta o prompt, e não pode contar o futuro,
está em memoria.py.
"""

from collections import Counter

from . import corridas as cs
from . import importacao, save
from .ids import PISTAS, nome


def _linha(corrida, fatos):
    r = fatos["resultado"]
    return {
        "id": corrida["numero"], "pista": fatos["pista"], "sprint": fatos["sessao"] == "Sprint",
        "etapa": corrida["momento"][1] + 1 if corrida["momento"] else None,
        "largada": r["largada"], "chegada": r["chegada"], "pontos": r["pontos"],
        "terminou": cs.terminou(fatos), "gravada": fatos["gravada"],
    }


def _duelo(todos):
    """Placar contra o companheiro mais recente: [meu, dele] em corridas e classificações."""
    juntos = [f["companheiro"] for f in todos if f["companheiro"]]
    if not juntos:
        return None
    piloto = juntos[-1]["piloto"]
    juntos = [c for c in juntos if c["piloto"] == piloto]
    duelos = [c["classificacao"] for c in juntos if c["classificacao"]]
    corridas = sum(c["terminei_a_frente"] for c in juntos)
    classificacoes = sum(d["minha_posicao"] < d["posicao"] for d in duelos)
    return {"piloto": piloto, "corridas": [corridas, len(juntos) - corridas],
            "classificacoes": [classificacoes, len(duelos) - classificacoes]}


def _rivais(todos):
    """Em quantas corridas houve disputa ou toque com cada piloto. Só as gravadas contam isso."""
    disputas, toques = Counter(), Counter()
    for fatos in todos:
        disputas.update({d["rival"] for d in fatos["disputas"] if d["trocas"] > 1})
        toques.update({rival for i in fatos["incidentes"] for rival in i["rivais"]})
    ordem = sorted((disputas + toques).items(), key=lambda item: (-item[1], item[0]))
    return [{"piloto": rival, "disputas": disputas[rival], "toques": toques[rival]}
            for rival, _ in ordem]


def _campeonato(importadas, de_onde):
    """Pontos de cada piloto depois de cada corrida, na ordem atual do campeonato."""
    parciais = [dict(save.tabela(importadas[:n + 1])) for n in range(len(importadas))]
    return [{"piloto": importacao.nome_do_piloto(piloto, de_onde), "eu": piloto == de_onde["jogador"],
             "pontos": pontos, "evolucao": [parcial.get(piloto, 0) for parcial in parciais]}
            for piloto, pontos in save.tabela(importadas)]


def montar(banco, carreira, lista=None):
    """Temporadas da carreira, da primeira à mais recente. Corridas refeitas ficam de fora.

    `lista` limita a algumas corridas de corridas.da_carreira, e o campeonato só conta essas.
    """
    de_onde = importacao.origem(banco, carreira)
    grupos = {}
    for corrida in cs.da_carreira(banco, carreira) if lista is None else lista:
        if not corrida["refeita"]:
            grupos.setdefault(corrida["temporada"], []).append((corrida, cs.fatos(banco, corrida)))
    temporadas = []
    for chave, itens in grupos.items():
        # Sem o save, a temporada só tem o id do jogo: não dá para saber o número dela.
        do_save = (de_onde["temporadas"][chave] if de_onde and chave < len(de_onde["temporadas"])
                   else {})
        importadas = [c["importada"] for c, _ in itens if c["importada"]]
        todos = [f for _, f in itens]
        temporadas.append({
            "numero": chave + 1 if de_onde else None,
            "etapas": do_save.get("etapas"),
            "calendario": [nome(PISTAS, pista) for pista in do_save.get("pistas") or []],
            "piloto": todos[-1]["piloto"],
            "equipes": list(dict.fromkeys(f["equipe"] for f in todos)),
            "corridas": [_linha(c, f) for c, f in itens],
            "campeonato": _campeonato(importadas, de_onde) if importadas else [],
            # Uma corrida só gravada ainda não entra no campeonato: falta importar de novo.
            "campeonato_corridas": [c["numero"] for c, _ in itens if c["importada"]],
            "companheiro": _duelo(todos),
            "rivais": _rivais(todos),
        })
    return {"temporadas": temporadas}
