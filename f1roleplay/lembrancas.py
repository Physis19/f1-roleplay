"""Trechos de corridas anteriores que o jogador pode levar para o prompt.

Nada entra sozinho: buscar pelas notas inteiras trazia corridas parecidas, e não a história que
interessa. A página sugere os pilotos citados nas notas, e o jogador escolhe.
"""

import hashlib
import re
import unicodedata

from . import busca, chunks, corridas, sentido
from .ids import PILOTOS

SUGESTOES = 5
MAXIMO_NO_PROMPT = 5


def _simples(texto):
    return unicodedata.normalize("NFD", texto).encode("ascii", "ignore").decode().lower()


def _cita(texto, piloto):
    return re.search(rf"\b{re.escape(_simples(piloto).split()[-1])}\b", _simples(texto))


def anteriores(banco, numero, carreira):
    """Chunks das corridas antes desta: um texto sobre ela não pode saber o que veio depois."""
    todas, indice = corridas.na_carreira(banco, numero, carreira)
    antes = {c["numero"] for c in todas[:indice] if not c["refeita"]}
    return [{**c, "id": hashlib.sha256(c["texto"].encode()).hexdigest()[:16]}
            for c in chunks.todos(banco) if c["corrida"] in antes]


def _entrevistas(lista):
    """O resumo repete a entrevista: só vale onde ela não foi guardada."""
    completas = {c["corrida"] for c in lista if c["parte"] == chunks.ENTREVISTA}
    return [c for c in lista if c["parte"] == chunks.ENTREVISTA
            or c["parte"] == chunks.RESUMO and c["corrida"] not in completas]


def pilotos(lista, notas):
    """Citados nas notas e em alguma entrevista anterior."""
    entrevistas = _entrevistas(lista)
    return [p for p in dict.fromkeys(PILOTOS.values())
            if _cita(notas, p) and any(_cita(c["essencial"], p) for c in entrevistas)]


def _resumido(chunk):
    return {campo: chunk[campo] for campo in ("id", "corrida", "onde", "parte")} | {
        "texto": chunk["essencial"].split("\n\n", 1)[1]}


def buscar(banco, lista, pergunta, piloto="", notas=""):
    """{"trechos": [...], "aviso"}. Com `piloto`, só entrevistas que o citam, e a pergunta pode
    ficar vazia: valem os parágrafos das notas que falam dele."""
    if piloto:
        lista = [c for c in _entrevistas(lista) if _cita(c["essencial"], piloto)]
        pergunta = pergunta or " ".join(p for p in notas.split("\n") if _cita(p, piloto)) or piloto
    aviso = ""
    try:
        achados = busca.hibrida(banco, lista, pergunta, SUGESTOES)
    except sentido.SemOllama as erro:
        achados = busca.por_palavras(lista, pergunta, SUGESTOES)
        aviso = f"{erro} Por enquanto, a busca é só por palavras."
    return {"trechos": [_resumido(c) for c in achados], "aviso": aviso}


def escolhidas(lista, ids):
    """Os trechos escolhidos, na ordem das corridas. Um que não existe mais é ignorado."""
    if len(ids) > MAXIMO_NO_PROMPT:
        raise ValueError(f"Escolha até {MAXIMO_NO_PROMPT} trechos.")
    achados = {c["id"]: _resumido(c) for c in lista if c["id"] in ids}
    return list(achados.values())
