"""Junta do banco tudo o que um prompt leva. A página e o MCP usam este módulo, para não divergirem."""

from . import carreiras, corridas, importacao, lembrancas, memoria, prompts


def notas(banco, corrida):
    linha = banco.execute("SELECT texto FROM notas WHERE uid=?", (corrida["uid"],)).fetchone()
    return linha["texto"] if linha else ""


def campeonato(banco, corrida):
    return importacao.campeonato(banco, corrida["importada"]) if corrida["importada"] else []


def montar(banco, numero, opcoes, anotado, com_memoria=True, trechos=(), com_ferramentas=False):
    """{"prompt", "ditos", "trechos"}: o prompt, o que já foi dito antes da corrida e, disso, o que foi escolhido.

    `anotado` são as notas, `trechos`, os ids escolhidos, e `com_ferramentas` diz que a LLM pode consultar a carreira.
    """
    corrida = corridas.buscar(banco, numero)
    carreira = corridas.carreira(banco, corrida)
    perfil = carreiras.perfil(banco, carreira) if carreira else {}
    historico, pontos, ditos, escolhidos = None, [], [], []
    if carreira and com_memoria:
        pontos = campeonato(banco, corrida)
        historico = memoria.montar(banco, numero, carreira)
        # A trajetória é de hoje: numa corrida antiga, ela contaria o futuro.
        historico["trajetoria"] = perfil["trajetoria"] if historico["mais_recente"] else ""
        ditos = lembrancas.anteriores(banco, numero, carreira)
        escolhidos = lembrancas.escolhidas(ditos, trechos)
    return {"ditos": ditos, "trechos": escolhidos, "prompt": prompts.montar(
        corridas.fatos(banco, corrida), anotado, perfil, opcoes, historico, pontos, escolhidos,
        consultar_antes_de=numero if com_ferramentas else None)}
