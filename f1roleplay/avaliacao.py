"""Mede uma busca com perguntas de que já se sabe a resposta.

As perguntas ficam em um JSON escrito à mão:
[{"tipo": "fãs", "pergunta": "...", "certos": ["frase que só aparece no chunk certo", ...]}]
Basta achar um dos certos. Sem nenhum, a resposta não está nos textos: a pergunta não entra na conta.
"""

import json

from . import banco as bd
from . import busca, chunks, sentido

PERGUNTAS_PADRAO = bd.CAMINHO_PADRAO.parent / "perguntas.json"
CORTES = (1, 3, 5, 10)


def ler(caminho):
    with open(caminho, encoding="utf-8") as arquivo:
        perguntas = json.load(arquivo)
    if not all(isinstance(p, dict) and {"tipo", "pergunta", "certos"} <= p.keys() for p in perguntas):
        raise ValueError("Cada pergunta precisa de \"tipo\", \"pergunta\" e \"certos\".")
    return perguntas


def _corrido(texto):
    return " ".join(texto.split())


def _certo(chunk, pergunta):
    return any(_corrido(frase) in _corrido(chunk["texto"]) for frase in pergunta["certos"])


def medir(lista, perguntas, buscar):
    """Posição do primeiro chunk certo de cada pergunta com resposta, ou None se ele não veio.

    `buscar(lista, pergunta)` devolve os chunks do melhor para o pior.
    """
    for p in perguntas:
        for frase in p["certos"]:
            if not any(_corrido(frase) in _corrido(c["texto"]) for c in lista):
                raise ValueError(f"Nenhum chunk tem a frase \"{frase}\".")
    return [(p, next((i for i, c in enumerate(buscar(lista, p["pergunta"]), 1) if _certo(c, p)), None))
            for p in perguntas if p["certos"]]


def relatorio(banco, caminho=PERGUNTAS_PADRAO):
    lista, perguntas = chunks.todos(banco), ler(caminho)
    medidas, avisos = {}, []
    for modo, buscar in busca.MODOS.items():
        try:
            medidas[modo] = medir(lista, perguntas, lambda l, p, buscar=buscar: buscar(banco, l, p))
        except sentido.SemOllama as erro:
            avisos.append(f"Sem \"{modo}\": {erro}")
    colunas = "".join(f"{modo:>10}" for modo in medidas)
    linhas = [*avisos, f"Posição do primeiro chunk certo ({busca.LIMITE} por busca):", colunas]
    for juntas in zip(*medidas.values()):
        p = juntas[0][0]
        linhas.append("".join(f"{posicao or '-':>10}" for _, posicao in juntas) + f"  {p['pergunta']} ({p['tipo']})")
    linhas.append("\nPerguntas com um chunk certo entre os primeiros:")
    linhas.append(f"{'':<28}" + "".join(f"{corte:>8}" for corte in CORTES))
    com_resposta = [p for p in perguntas if p["certos"]]
    for tipo in [*dict.fromkeys(p["tipo"] for p in com_resposta), None]:
        for modo, medida in medidas.items():
            posicoes = [posicao for p, posicao in medida if tipo in (None, p["tipo"])]
            linhas.append(f"{tipo or 'todas':<18}{modo:<10}" + "".join(
                f"{f'{sum(bool(x) and x <= corte for x in posicoes)}/{len(posicoes)}':>8}" for corte in CORTES))
    sem = [p["pergunta"] for p in perguntas if not p["certos"]]
    if sem:
        linhas += ["\nSem resposta nos textos, com a nota do primeiro resultado:", colunas]
        for pergunta in sem:
            primeiros = [busca.MODOS[modo](banco, lista, pergunta)[:1] for modo in medidas]
            linhas.append("".join(f"{c[0]['nota'] if c else '-':>10}" for c in primeiros) + f"  {pergunta}")
    return "\n".join(linhas)
