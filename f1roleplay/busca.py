"""Busca nos textos guardados, por palavras, por sentido (sentido.py) ou pelas duas juntas.

Por palavras, a ordem vem do BM25: vale mais a palavra rara entre os chunks e a que se repete em um chunk
curto. Só encontra a palavra exata, sem contar acentos e maiúsculas: "discordou" não acha "discordo".
"""

import re
import sqlite3
import unicodedata

from . import chunks, ollama, sentido
from .prompts import FORMATOS

LIMITE = 10
# Quanto maior, menos vale estar no topo de uma lista só. 60 é o valor usual.
SUAVIZACAO = 60
# Marcam as palavras encontradas. Não aparecem em textos colados.
ABRE, FECHA = "\x02", "\x03"

# Aparecem em quase toda pergunta e não dizem do que ela trata.
VAZIAS = set("""a o as os um uma uns umas e ou de do da dos das em no na nos nas ao aos à às por pelo pela pelos pelas
para pra pro com sem que qual quais quem quando quanto quantos quantas onde como porque porquê se foi é era
ser está estava são eu ele ela eles elas você meu minha seu sua dele dela me te isso esse essa este esta já mais
sobre""".split())


def simples(texto):
    """Sem acentos e em minúsculas, para comparar nomes."""
    return unicodedata.normalize("NFD", texto).encode("ascii", "ignore").decode().lower()


def _palavras(pergunta):
    todas = list(dict.fromkeys(re.findall(r"\w+", pergunta.lower())))
    return [p for p in todas if p not in VAZIAS] or todas


def por_palavras(lista, pergunta, limite=LIMITE):
    """Os chunks de `lista` com alguma palavra da pergunta, do melhor para o pior.

    Cada um ganha "nota", que só serve para comparar resultados da mesma busca, e
    "marcado", o texto com ABRE e FECHA em volta do que foi encontrado.
    """
    palavras = _palavras(pergunta)
    if not palavras:
        raise ValueError("Escreva o que você quer encontrar.")
    indice = sqlite3.connect(":memory:")
    try:
        indice.execute("CREATE VIRTUAL TABLE chunks USING fts5(texto, tokenize='unicode61 remove_diacritics 2')")
        indice.executemany("INSERT INTO chunks (rowid, texto) VALUES (?, ?)",
                           ((i, c["texto"]) for i, c in enumerate(lista)))
        achados = indice.execute(
            "SELECT rowid, -rank, highlight(chunks, 0, ?, ?) FROM chunks WHERE chunks MATCH ? "
            "ORDER BY rank, rowid LIMIT ?",
            (ABRE, FECHA, " OR ".join(f'"{p}"' for p in palavras), limite)).fetchall()
    finally:
        indice.close()
    return [{**lista[i], "nota": round(nota, 2), "marcado": marcado} for i, nota, marcado in achados]


def hibrida(banco, lista, pergunta, limite=LIMITE):
    """Junta as duas buscas pela posição (RRF), porque as notas delas não são comparáveis.

    Cada um ganha "posicoes", com o lugar em cada busca. Chunks iguais viram um só.
    """
    achados = {}
    for modo, lado in (("palavras", por_palavras(lista, pergunta, len(lista))),
                       ("sentido", sentido.por_sentido(banco, lista, pergunta, len(lista)))):
        for posicao, chunk in enumerate(lado, 1):
            # O primeiro a chegar é o da busca por palavras, que marca o que encontrou.
            achado = achados.setdefault(chunk["texto"], {**chunk, "nota": 0, "posicoes": {}})
            if modo not in achado["posicoes"]:
                achado["posicoes"][modo] = posicao
                achado["nota"] += 1 / (SUAVIZACAO + posicao)
    melhores = sorted(achados.values(), key=lambda c: -c["nota"])[:limite]
    return [{**c, "nota": round(c["nota"], 4)} for c in melhores]


# modo -> buscar(banco, chunks, pergunta), do melhor para o pior
MODOS = {
    "palavras": lambda banco, lista, pergunta: por_palavras(lista, pergunta),
    "sentido": lambda banco, lista, pergunta: sentido.por_sentido(banco, lista, pergunta, LIMITE),
    "hibrida": hibrida,
}


def melhor(banco, lista, pergunta, limite=LIMITE):
    """{"trechos", "aviso"}: as duas buscas juntas ou, sem o Ollama, só por palavras, com um aviso."""
    try:
        return {"trechos": hibrida(banco, lista, pergunta, limite), "aviso": ""}
    except ollama.SemOllama as erro:
        return {"trechos": por_palavras(lista, pergunta, limite),
                "aviso": f"{erro} Por enquanto, a busca é só por palavras."}


def na_carreira(banco, carreira, pergunta, formato="", numeros=None):
    """`carreira` None busca nas corridas avulsas, `formato` vazio, em todos, e `numeros` limita as corridas."""
    if formato and formato not in FORMATOS:
        raise ValueError("Formato desconhecido.")
    return melhor(banco, [c for c in chunks.todos(banco) if c["carreira"] == carreira
                          and formato in ("", c["formato"]) and (numeros is None or c["corrida"] in numeros)], pergunta)


def listar(banco, pergunta, modo="palavras"):
    """Para testar no terminal, em todas as carreiras."""
    achados = MODOS[modo](banco, chunks.todos(banco), pergunta)
    return "\n\n".join(
        f"[{i}] nota {c['nota']}, corrida {c['corrida']}\n"
        + c["marcado"].replace(ABRE, "[").replace(FECHA, "]")
        for i, c in enumerate(achados, 1)) or "Nada encontrado."
