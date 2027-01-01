"""Responde perguntas sobre a carreira com os textos guardados (RAG).

A busca escolhe os trechos, e um modelo local no Ollama escreve a resposta só com eles. O modelo é
pequeno e erra: por isso os trechos vão junto com a resposta, numerados como ele os recebeu.
"""

import re

from . import busca, carreiras, chunks, corridas, lembrancas, ollama, resumo
from .ids import PISTAS, nome
from .prompts import FORMATOS

MODELO = "qwen3:4b-instruct"
TRECHOS = 3  # com 5, o acerto foi o mesmo, e a resposta demorou mais
# Se a pergunta cita uma corrida, vão os fatos dela, todas as entrevistas e os melhores do resto. Escolher também
# entre as entrevistas dependia demais do jeito de perguntar.
DO_RESTO = 4
FATOS = "Fatos gravados"
NAO_ACHOU = "Não encontrei isso nos textos."
OPCOES = {
    "temperature": 0,  # a mesma pergunta com os mesmos trechos tende à mesma resposta
    "seed": 1,
    "num_ctx": 8192,  # uma corrida inteira usa cerca de metade; o que passa é cortado sem aviso
    "num_predict": 200,
}

# "A última corrida que venci" não é a última: essa fica para a busca comum.
_ULTIMA = re.compile(r"\b(?:ultima (?:corrida|prova|etapa)|(?:corrida|prova|etapa) passada)\b(?! (?:em )?que\b)")
_FALA = re.compile(r"\b(?:disse|falei|respondi|comentei|declarei|entrevistas?)\b")


def _citadas(banco, carreira, pergunta):
    """Corridas de que a pergunta fala, da mais antiga para a mais nova. Sem nenhuma, vale a carreira inteira."""
    pergunta = busca.simples(pergunta)
    todas = [c for c in corridas.da_carreira(banco, carreira) if not c["refeita"]]
    por_pista = [c for c in todas if re.search(rf"\b{re.escape(_pista(c))}\b", pergunta)]
    return (por_pista or todas)[-1:] if _ULTIMA.search(pergunta) else por_pista


def _pista(corrida):
    # O traçado invertido tem o mesmo nome no dia a dia.
    pista = nome(PISTAS, (corrida["importada"] or corrida["sessao"])["pista"])
    return busca.simples(pista.split(" (")[0])


def _fatos(banco, corrida, contexto):
    """O que o jogo gravou, como mais um trecho. Sem o volta a volta, que é longo e quase nunca responde."""
    fatos = corridas.fatos(banco, corrida)
    linhas = [f"{titulo}: " + "; ".join(frases) + "." for titulo, frases in resumo.secoes(fatos, True)
              if titulo != "Volta a volta"]
    texto = "\n".join(linhas).replace(fatos["piloto"], contexto["piloto"] or fatos["piloto"])
    texto = f"{contexto['onde']} | {FATOS}\n\n{texto}"
    return {**contexto, "formato": "", "parte": FATOS, "texto": texto, "marcado": texto, "posicoes": {}}


def _regras(piloto):
    return f"""Você responde perguntas de {piloto}, piloto de F1 em um universo fictício, sobre a própria carreira.
Na pergunta, "eu" é {piloto}. Na resposta, chame-o de "você" e nunca escreva "eu".
Regras:
- Use só os trechos numerados. Não use o que você sabe sobre a Fórmula 1 real.
- A primeira linha de cada trecho diz de qual corrida ele é. Se a pergunta cita uma corrida, use só os trechos dela.
- Se nenhum trecho responde à pergunta, escreva apenas: {NAO_ACHOU}
- Não copie as falas. Escreva "você disse que..." só para o que {piloto} falou em uma entrevista.
- O trecho "{FATOS}" vem do jogo. Para posições, ultrapassagens, toques e tempos, ele vale mais que os outros.
- Ao contar um lance, mantenha quem fez cada coisa, como está no trecho.
- Responda em português, em uma ou duas frases curtas, com o número do trecho usado no fim, assim: [1].
- Se a opinião for de um jornalista, de um torcedor ou de outro piloto, diga de quem ela é."""


def mensagens(piloto, trechos, pergunta, onde=""):
    numerados = "\n\n".join(f"[{i}] {c['texto']}" for i, c in enumerate(trechos, 1))
    sobre = f"\n(A pergunta é sobre: {onde}.)" if onde else ""
    return [{"role": "system", "content": _regras(piloto)},
            {"role": "user", "content": f"Trechos:\n\n{numerados}\n\nPergunta: {pergunta}{sobre}"}]


def _citados(resposta, total):
    """Números dos trechos que a resposta cita: "[1]", "[1, 3]". Os que não existem ficam de fora."""
    numeros = {int(n) for grupo in re.findall(r"\[([\d, ]+)\]", resposta) for n in re.findall(r"\d+", grupo)}
    return sorted(n for n in numeros if n <= total and n > 0)


def _escolher(banco, carreira, pergunta, formato):
    """(trechos, as corridas em que procurou ou "")."""
    lista = [c for c in chunks.todos(banco) if c["carreira"] == carreira and formato in ("", c["formato"])]
    citadas = _citadas(banco, carreira, pergunta) if carreira else []
    com_textos = {c["corrida"] for c in lista}
    # Uma pista volta a cada temporada: valem as corridas com textos ou, sem nenhuma, a mais nova.
    citadas = [c for c in citadas if c["numero"] in com_textos] or ([] if formato else citadas[-1:])
    if not citadas:
        return busca.hibrida(banco, lista, pergunta, TRECHOS) if lista else [], ""
    contextos = {c["numero"]: chunks.contexto(banco, c["uid"]) for c in citadas}
    trechos = [] if formato else [_fatos(banco, c, contextos[c["numero"]]) for c in citadas]
    resto = [c for c in lista if c["corrida"] in contextos]
    if len(citadas) == 1:  # as de várias corridas não cabem
        # Sempre na mesma ordem: o Ollama reaproveita a leitura na próxima pergunta sobre a corrida.
        faladas = lembrancas.entrevistas(resto)
        # Sem a reação dos jornalistas, que só alonga a leitura.
        trechos += [{**c, "texto": c["essencial"], "marcado": c["essencial"], "posicoes": {}} for c in faladas]
        resto = [c for c in resto if c["formato"] != "entrevista"]
    if resto:
        trechos += busca.hibrida(banco, resto, pergunta, DO_RESTO)
    return trechos, " e ".join(dict.fromkeys(c["onde"] for c in contextos.values()))


def responder(banco, carreira, pergunta, formato=""):
    """{"resposta", "citados", "trechos", "onde", "prompt"}, com os trechos na ordem em que o modelo os recebeu.

    "prompt" é tudo o que ele leu, para comparar com outra LLM.
    """
    if not pergunta.strip():
        raise ValueError("Escreva a pergunta.")
    if formato and formato not in FORMATOS:
        raise ValueError("Formato desconhecido.")
    trechos, onde = _escolher(banco, carreira, pergunta, formato)
    resposta, prompt = NAO_ACHOU, ""
    if trechos and all(c["parte"] == FATOS for c in trechos) and _FALA.search(busca.simples(pergunta)):
        # O modelo contava os fatos como se fossem falas.
        resposta = f"Não há textos guardados de {onde}, só os fatos da corrida."
    elif trechos:
        piloto = (carreiras.perfil(banco, carreira)["nome"].strip() if carreira else "") or "o piloto"
        conversa = mensagens(piloto, trechos, pergunta, onde)
        prompt = "\n\n".join(m["content"] for m in conversa)
        resposta = ollama.pedir("chat", {
            "model": MODELO, "messages": conversa, "stream": False, "options": OPCOES,
        }, "A resposta", limite=300)["message"]["content"].strip()
    return {"resposta": resposta, "citados": _citados(resposta, len(trechos)), "trechos": trechos, "onde": onde,
            "prompt": prompt}
