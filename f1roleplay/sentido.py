"""Busca por sentido: compara os embeddings da pergunta e dos chunks.

O modelo roda no Ollama, um programa à parte e opcional. O resto do projeto funciona sem ele.
"""

import hashlib
import json
import urllib.error
import urllib.request
from array import array
from operator import mul

ENDERECO = "http://127.0.0.1:11434"
MODELO = "nomic-embed-text-v2-moe"
# O que cada modelo espera antes da pergunta e antes do chunk. Sem isso, a busca piora sem avisar.
PREFIXOS = {
    "nomic-embed-text-v2-moe": ("search_query: ", "search_document: "),
    "nomic-embed-text": ("search_query: ", "search_document: "),
    "qwen3-embedding:0.6b": (
        "Instruct: Given a web search query, retrieve relevant passages that answer the query\nQuery:", ""),
}
POR_VEZ = 16
# Um proxy configurado no sistema não pode receber os textos.
_abrir = urllib.request.build_opener(urllib.request.ProxyHandler({})).open


class SemOllama(ValueError):
    pass


def _embeddings(textos, modelo):
    pedido = urllib.request.Request(
        f"{ENDERECO}/api/embed", json.dumps({"model": modelo, "input": textos}).encode(),
        {"Content-Type": "application/json"})
    try:
        with _abrir(pedido, timeout=120) as resposta:
            return json.load(resposta)["embeddings"]
    except urllib.error.HTTPError as erro:
        if erro.code == 404:
            raise SemOllama(f"O modelo não está no Ollama. Baixe com: ollama pull {modelo}") from None
        raise SemOllama(f"O Ollama respondeu com o erro {erro.code}.") from None
    except OSError:
        raise SemOllama("A busca por sentido precisa do Ollama ligado.") from None


def _chave(texto):
    return hashlib.sha256(texto.encode()).hexdigest()


def _dos_chunks(banco, lista, modelo):
    """O embedding de cada chunk. Só calcula os que ainda não estão no banco."""
    textos = [c.get("essencial", c["texto"]) for c in lista]
    prontos = {l["chunk"]: array("f", l["vetor"]) for l in banco.execute(
        "SELECT chunk, vetor FROM embeddings WHERE modelo=?", (modelo,))}
    faltam = list({_chave(t): t for t in textos if _chave(t) not in prontos}.items())
    prefixo = PREFIXOS.get(modelo, ("", ""))[1]
    for i in range(0, len(faltam), POR_VEZ):
        parte = faltam[i:i + POR_VEZ]
        novos = {chave: array("f", vetor) for (chave, _), vetor in zip(
            parte, _embeddings([prefixo + texto for _, texto in parte], modelo))}
        with banco:
            banco.executemany("INSERT OR REPLACE INTO embeddings (modelo, chunk, vetor) VALUES (?, ?, ?)",
                              [(modelo, chave, vetor.tobytes()) for chave, vetor in novos.items()])
        prontos.update(novos)
    return [prontos[_chave(t)] for t in textos]


def _semelhanca(a, b):
    """Cosseno do ângulo entre os dois: 1 é o mesmo sentido, e perto de 0, nenhuma relação."""
    return sum(map(mul, a, b)) / (sum(map(mul, a, a)) * sum(map(mul, b, b))) ** .5


def por_sentido(banco, lista, pergunta, limite=10, modelo=MODELO):
    """Os chunks mais parecidos com a pergunta. Sempre devolve algum, mesmo que nenhum responda."""
    if not pergunta.strip():
        raise ValueError("Escreva o que você quer encontrar.")
    if not lista:
        return []
    vetores = _dos_chunks(banco, lista, modelo)
    alvo, = _embeddings([PREFIXOS.get(modelo, ("", ""))[0] + pergunta], modelo)
    notas = [_semelhanca(alvo, v) for v in vetores]
    ordem = sorted(range(len(lista)), key=lambda i: -notas[i])[:limite]
    return [{**lista[i], "nota": round(notas[i], 3), "marcado": lista[i]["texto"]} for i in ordem]
