"""Corridas gravadas e importadas do save, vistas do mesmo jeito.

O número de uma corrida gravada é o da sessão; o de uma importada é negativo.
"""

from . import carreiras, importacao, resumo
from . import pacotes as p
from .consulta import pacote, sessoes, trechos
from .ids import CARREIRAS, CORRIDAS, STATUS

_prontos = {}  # resumos de corridas terminadas, que não mudam mais


def _resumo(banco, sessao):
    """resumo.montar, guardado: o prompt é refeito a cada tecla digitada nas notas."""
    arquivo = banco.execute("PRAGMA database_list").fetchone()["file"]
    chave = (arquivo, sessao["uid"], len(trechos(banco, sessao)),
             pacote(banco, sessao["uid"], p.CLASSIFICACAO))
    if chave not in _prontos:
        _prontos[chave] = resumo.montar(banco, sessao["id"])
    return _prontos[chave]


def _corrida(banco, sessao, importada):
    primeiro = trechos(banco, sessao)[0] if sessao else None
    if importada:
        momento = importada["temporada"], importada["etapa"]
    else:
        momento = importacao.momento_da_gravacao(banco, sessao)
    return {"numero": sessao["id"] if sessao else -importada["id"],
            "sessao": sessao, "importada": importada, "momento": momento,
            "primeiro": primeiro["id"] if primeiro else None,
            "uid": primeiro["uid"] if primeiro else importacao.uid_das_notas(importada)}


def terminadas(banco):
    """Sessões de corrida gravadas até a tela de resultados."""
    return [s for s in sessoes(banco) if s["tipo"] in CORRIDAS
            and pacote(banco, s["uid"], p.CLASSIFICACAO) and pacote(banco, s["uid"], p.PARTICIPANTES)]


def buscar(banco, numero):
    if numero < 0:
        return _corrida(banco, None, importacao.buscar(banco, numero))
    sessao = banco.execute("SELECT * FROM sessoes WHERE id=?", (numero,)).fetchone()
    if not sessao:
        raise resumo.SemResumo(f"Não existe a sessão {numero}.")
    return _corrida(banco, sessao, importacao.da_gravacao(banco, sessao))


def carreira(banco, corrida):
    """Id da carreira da corrida; None fora do modo carreira ou sem escolha feita."""
    if corrida["importada"]:
        return corrida["importada"]["carreira_id"]
    sessao = corrida["sessao"]
    return carreiras.da_temporada(banco, sessao["temporada_id"]) if sessao["modo"] in CARREIRAS else None


def fatos(banco, corrida):
    importada = corrida["importada"]
    gravados = _resumo(banco, corrida["sessao"]) if corrida["sessao"] else None
    if not importada:
        return gravados
    de_onde = importacao.origem(banco, importada["carreira_id"])
    return (importacao.completar(gravados, importada, de_onde) if gravados
            else importacao.fatos(importada, de_onde))


def terminou(fatos_):
    return fatos_["resultado"]["situacao"] == STATUS[resumo.TERMINOU]


def da_carreira(banco, numero):
    """Corridas da carreira, na ordem em que foram disputadas.

    Cada uma ganha "temporada", que só serve para comparar com as outras, e
    "refeita": se o save tem corridas mais novas e não tem aquela, o jogador voltou
    a um save anterior e ela não faz mais parte da história.
    """
    temporadas = {l["temporada_id"] for l in banco.execute(
        "SELECT temporada_id FROM temporadas WHERE carreira_id=?", (numero,))}
    gravadas = sorted((_corrida(banco, s, None) for s in terminadas(banco)
                       if s["temporada_id"] in temporadas and s["modo"] in CARREIRAS),
                      key=lambda c: c["primeiro"])
    de_onde = importacao.origem(banco, numero)
    if not de_onde:
        return [{**c, "temporada": c["sessao"]["temporada_id"], "refeita": False} for c in gravadas]

    por_uid = {c["uid"]: c for c in gravadas}
    ordem = []
    for importada in importacao.da_carreira(banco, numero):
        gravada = por_uid.pop(importada["uid"], None)
        ordem.append({**(_corrida(banco, gravada["sessao"], importada) if gravada
                         else _corrida(banco, None, importada)),
                      "temporada": importada["temporada"], "refeita": False})
    # Sem saber pelo id: se a última temporada do save acabou, o que veio depois é da próxima.
    ultima = len(de_onde["temporadas"]) - 1
    seguinte = ultima + de_onde["temporadas"][ultima]["completa"]
    for c in por_uid.values():
        depois = next((i for i, x in enumerate(ordem)
                       if x["importada"] and x["primeiro"] and x["primeiro"] > c["primeiro"]), None)
        if c["momento"]:
            temporada = c["momento"][0]
        else:
            temporada = seguinte if depois is None else ordem[depois]["temporada"]
        nova = {**c, "refeita": depois is not None, "temporada": temporada}
        ordem.insert(len(ordem) if depois is None else depois, nova)
    return ordem


def na_carreira(banco, numero, carreira):
    """(corridas da carreira, posição da corrida `numero` entre elas)."""
    todas = da_carreira(banco, carreira)
    uid = buscar(banco, numero)["uid"]
    return todas, next(i for i, c in enumerate(todas) if c["uid"] == uid)
