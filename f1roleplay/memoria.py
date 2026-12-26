"""O que aconteceu na carreira antes de uma corrida.

Só entram corridas gravadas ou importadas e anteriores à escolhida: a matéria de uma corrida
antiga não pode saber o que veio depois.
"""

from collections import Counter

from . import corridas as cs
from . import importacao

ULTIMAS_CORRIDAS = 8
ULTIMAS_NOTAS = 5
TAMANHO_DA_NOTA = 600
RIVAIS = 3


def _plural(n, singular, plural):
    return f"{n} {singular if n == 1 else plural}"


def _titulo(fatos):
    return f"{fatos['sessao']} em {fatos['pista']}"


def _linha(fatos):
    r = fatos["resultado"]
    largada = f"largou em P{r['largada']}, " if r["largada"] else ""
    linha = f"{_titulo(fatos)}: {largada}chegou em P{r['chegada']}, " \
            + _plural(r["pontos"], "ponto", "pontos")
    return linha + ("" if cs.terminou(fatos) else f" ({r['situacao']})")


def _principal(fatos):
    """Vitórias, pódios e sequências só contam a corrida principal, não a sprint."""
    return fatos["sessao"] != "Sprint"


def _balanco(corridas):
    principais = [f for f in corridas if _principal(f)]
    posicoes = [f["resultado"]["chegada"] for f in principais if cs.terminou(f)]
    sprints = len(corridas) - len(principais)
    disputadas = [_plural(n, nome, nome + "s")
                  for n, nome in ((len(principais), "corrida"), (sprints, "sprint")) if n]
    partes = [" e ".join(disputadas),
              _plural(sum(f["resultado"]["pontos"] for f in corridas), "ponto", "pontos")]
    if posicoes:
        partes.append(f"melhor resultado P{min(posicoes)}")
        for nome, limite in (("vitória", 1), ("pódio", 3)):
            total = sum(posicao <= limite for posicao in posicoes)
            if total:
                partes.append(_plural(total, nome, nome + "s"))
    abandonos = len(principais) - len(posicoes)
    if abandonos:
        partes.append(f"{abandonos} sem terminar")
    return ", ".join(partes)


_MARCAS = [
    # (nome da sequência, primeira vez, condição)
    ("vencendo", "Primeira vitória", lambda f: cs.terminou(f) and f["resultado"]["chegada"] == 1),
    ("no pódio", "Primeiro pódio", lambda f: cs.terminou(f) and f["resultado"]["chegada"] <= 3),
    ("pontuando", "Primeiros pontos", lambda f: f["resultado"]["pontos"] > 0),
    ("sem pontuar", None, lambda f: f["resultado"]["pontos"] == 0),
    ("sem terminar", None, lambda f: not cs.terminou(f)),
]


def _momento(anteriores, atual, completa):
    """Sequências e primeiras vezes, já contando a corrida atual."""
    if not _principal(atual):
        return []
    principais = [f for f in anteriores if _principal(f)] + [atual]
    linhas = []
    maior = 0
    for nome, primeira, vale in _MARCAS:
        seguidas = 0
        for fatos in reversed(principais):
            if not vale(fatos):
                break
            seguidas += 1
        # Três vitórias seguidas também são três pódios seguidos: basta a marca mais forte.
        if 2 <= seguidas == maior and primeira:
            continue
        maior = max(maior, seguidas)
        if seguidas >= 2:
            linhas.append(f"{seguidas} corridas seguidas {nome}")
        elif seguidas and primeira and len(principais) > 1 and not any(map(vale, principais[:-1])):
            linhas.append(f"{primeira} " + ("na carreira" if completa else "entre as corridas gravadas"))
    return linhas


def _rivais(anteriores):
    disputas, toques = Counter(), Counter()
    for fatos in anteriores:
        disputas.update({d["rival"] for d in fatos["disputas"] if d["trocas"] > 1})
        toques.update({rival for i in fatos["incidentes"] for rival in i["rivais"]})
    total = disputas + toques
    linhas = []
    for rival, vezes in sorted(total.items(), key=lambda item: (-item[1], item[0])):
        if vezes < 2:
            break
        partes = [f"{rotulo} em {_plural(contagem[rival], 'corrida', 'corridas')}"
                  for rotulo, contagem in (("disputas", disputas), ("toques", toques))
                  if contagem[rival]]
        linhas.append(f"{rival}: {' e '.join(partes)}")
    return linhas[:RIVAIS]


def _companheiro(anteriores, atual):
    if not atual["companheiro"]:
        return []
    nome = atual["companheiro"]["piloto"]
    juntos = [f["companheiro"] for f in anteriores
              if f["companheiro"] and f["companheiro"]["piloto"] == nome]
    if not juntos:
        return []
    a_frente = sum(c["terminei_a_frente"] for c in juntos)
    linhas = [f"Terminou à frente de {nome} em {a_frente} de "
              + _plural(len(juntos), "corrida", "corridas")]
    duelos = [c["classificacao"] for c in juntos if c["classificacao"]]
    if duelos:
        a_frente = sum(d["minha_posicao"] < d["posicao"] for d in duelos)
        linhas.append(f"Classificou à frente de {nome} em {a_frente} de "
                      + _plural(len(duelos), "vez", "vezes"))
    return linhas


def _nesta_pista(anteriores, atual):
    """O que já aconteceu nesta pista em outras temporadas."""
    return [f"{prefixo}{_linha(f)}" for prefixo, f in anteriores
            if (f["pista"], f["sessao"]) == (atual["pista"], atual["sessao"])]


def montar(banco, numero, carreira):
    """Histórico da carreira antes da corrida `numero`.

    Devolve {"secoes": [(título, [frases])], "notas": [(título, texto)],
    "mais_recente": bool, "completa": bool}. "completa" quer dizer que nenhuma
    corrida ficou de fora, então os pontos somados são os do campeonato.
    """
    todas = cs.da_carreira(banco, carreira)
    uid = cs.buscar(banco, numero)["uid"]
    indice = next(i for i, c in enumerate(todas) if c["uid"] == uid)
    escolhida = todas[indice]
    antes = [c for c in todas[:indice] if not c["refeita"]]
    completa = bool(antes) and all(c["importada"] for c in antes)
    vazia = {"secoes": [], "notas": [], "completa": completa,
             "mais_recente": all(c["refeita"] for c in todas[indice + 1:])}
    if not antes:
        return vazia

    atual = cs.fatos(banco, escolhida)
    anteriores = [cs.fatos(banco, c) for c in antes]
    temporada = [f for f, c in zip(anteriores, antes) if c["temporada"] == escolhida["temporada"]]
    balanco = []
    if temporada:
        balanco.append(f"Nesta temporada: {_balanco(temporada)}")
    if len(temporada) < len(anteriores):
        balanco.append(f"Desde o início da carreira: {_balanco(anteriores)}")

    # Só com o save dá para dizer o número da temporada.
    importada = importacao.origem(banco, carreira) is not None
    rotulados = [(f"Temporada {c['temporada'] + 1}, " if importada
                  and c["temporada"] != escolhida["temporada"] else "", f)
                 for f, c in zip(anteriores, antes)]
    passadas = importacao.temporadas_anteriores(banco, carreira, escolhida["temporada"]) if importada else []

    notas = []
    for (prefixo, fatos), c in zip(rotulados, antes):
        linha = banco.execute("SELECT texto FROM notas WHERE uid=?", (c["uid"],)).fetchone()
        texto = linha["texto"].strip() if linha else ""
        if len(texto) > TAMANHO_DA_NOTA:
            texto = texto[:TAMANHO_DA_NOTA].rsplit(None, 1)[0] + "…"
        if texto:
            notas.append((prefixo + _titulo(fatos), texto))

    secoes = [("Temporadas anteriores", passadas),
              ("Balanço antes desta corrida", balanco),
              ("Corridas anteriores", [prefixo + _linha(f) for prefixo, f in rotulados[-ULTIMAS_CORRIDAS:]]),
              ("Nesta pista", _nesta_pista([x for x in rotulados if x[0]], atual)),
              ("Momento, contando esta corrida", _momento(anteriores, atual, completa)),
              ("Rivais frequentes", _rivais(anteriores)),
              ("Duelo com o companheiro de equipe", _companheiro(anteriores, atual))]
    return {**vazia, "secoes": [(titulo, itens) for titulo, itens in secoes if itens],
            "notas": notas[-ULTIMAS_NOTAS:]}
