"""Divide os textos guardados em chunks: a menor parte que ainda faz sentido sozinha.

Na matéria é um parágrafo; na entrevista, a pergunta com a resposta; nas redes, uma
publicação ou um comentário com as réplicas. Nada é gravado: os chunks saem do texto
guardado a cada uso, e mudar a divisão não exige converter o banco.
"""

import re

from . import carreiras, corridas
from .consulta import trechos
from .ids import PISTAS, nome

# O modelo de embeddings ignora o que passa de 512 tokens, e o contexto também ocupa espaço.
TAMANHO_MAXIMO = 1600

ENTREVISTA = "Entrevista"
RESUMO = "Resumo da entrevista"
_REACAO = "\x01"  # separa a resposta da cena que vem depois dela
# Conversa exportada: "Response:" é a LLM, no papel dos jornalistas, e "User prompt:", o jogador.
_FALA = re.compile(r"(Response|User prompt):")
_ESPERA = re.compile(r"\(Aguardando sua [^)]*\)")
# Ponto, só em inicial ("J. Costa"): o fim da frase anterior não é parte do nome.
_NOME = r"[A-ZÀ-Ý](?:\.|[\w'’-]+)(?: [A-ZÀ-Ý](?:\.|[\w'’-]+))+"
_JORNALISTA = re.compile(rf"{_NOME} — [^:.?!]{{2,40}}: ")


def _limpar(texto):
    """Tira a formatação do Markdown, que não ajuda a buscar."""
    linhas = (re.sub(r"\*+|`", "", re.sub(r"^\s*(#+|\*|-) ", "", l)).strip() for l in texto.split("\n"))
    return "\n".join(l for l in linhas if l)


def _blocos(texto):
    return [b.strip() for b in re.split(r"\n\s*\n", texto) if b.strip() and b.strip() != "---"]


def _paragrafos(texto):
    """Desfaz a quebra de linha do PDF. O parágrafo acaba em uma linha curta com ponto final."""
    linhas = [l.strip() for l in texto.strip().split("\n")]
    largura = max(map(len, linhas))
    paragrafos, atual = [], []
    for linha in linhas:
        atual.append(linha)
        if re.search(r"[.!?][\"”]?$", linha) and len(linha) < largura * 0.85:
            paragrafos.append(" ".join(atual))
            atual = []
    return paragrafos + ([" ".join(atual)] if atual else [])


def _caber(texto):
    """Corta entre frases o que passa do tamanho máximo."""
    partes = [""]
    for frase in re.split(r"(?<=[.!?…\n])\s+|\n", texto):
        if partes[-1] and len(partes[-1]) + len(frase) >= TAMANHO_MAXIMO:
            partes.append("")
        partes[-1] += (" " if partes[-1] else "") + frase
    return partes if len(texto) > TAMANHO_MAXIMO else [texto]


def _materia(texto, _piloto):
    """O primeiro chunk junta veículo, manchete e linha fina."""
    blocos = _blocos(texto)
    abertura = 0
    while abertura < len(blocos) and re.match(r"#|\*\*[^\n]*\*\*$", blocos[abertura]):
        abertura += 1
    return [("Matéria", b) for b in ["\n".join(blocos[:abertura]), *blocos[abertura:]] if b]


def _exportada(texto):
    """Falas e resumo da conversa exportada em PDF."""
    texto, _, resumo = re.sub(_ESPERA, "", texto).partition(f"\n{RESUMO}\n")
    _, *falas = _FALA.split(texto)
    return falas, _paragrafos(resumo) if resumo.strip() else []


def _colada(texto):
    """Falas e resumo da conversa copiada do chat, que não diz quem fala.

    A resposta do jogador vem depois de "(Aguardando sua resposta…)". O último bloco antes da próxima
    pergunta é a cena da LLM, e também os anteriores a ele que estiverem em itálico.
    """
    texto, _, resumo = re.sub(rf"(?m)^(?:#+ )?{RESUMO}\s*$", "\0", texto).partition("\0")
    abertura, *partes = re.split(rf"\*?{_ESPERA.pattern}\*?", texto)
    falas = ["Response", abertura]
    for parte in partes:
        blocos = _blocos(parte)
        pergunta = next((i for i, b in enumerate(blocos) if _JORNALISTA.match(" ".join(_limpar(b).split()))),
                        len(blocos))
        cena = max(pergunta - 1, min(pergunta, 1))
        while cena > 1 and blocos[cena - 1].startswith("*"):
            cena -= 1
        falas += ["User prompt", "\n".join(blocos[:cena]), "Response", "\n".join(blocos[cena:])]
    return [_limpar(f) for f in falas], _blocos(resumo)


def _conversa(falas, resumo, piloto):
    """Entrevista feita pergunta por pergunta. A cena depois da resposta fica com ela."""
    trocas, cena = [], ""
    for quem, fala in zip(falas[::2], falas[1::2]):
        fala = " ".join(fala.split())
        if quem == "User prompt":
            if not trocas:
                trocas.append([])
            trocas[-1].append(f"{piloto or 'Piloto'}: {fala}")
            continue
        achado = _JORNALISTA.search(fala)
        cena, pergunta = (fala[:achado.start()], fala[achado.start():]) if achado else (fala, "")
        if cena and trocas:
            trocas[-1] += [_REACAO, cena]
        if pergunta:
            trocas.append([pergunta] if trocas or not cena else [cena, pergunta])
    return ([(ENTREVISTA, "\n".join(t)) for t in trocas]
            + [(RESUMO, p) for p in resumo])


def _e_resposta(bloco, piloto):
    """Se o bloco começa com o nome do piloto em negrito: "**Ana Prado:** ..." é a resposta, não outra pergunta."""
    achado = re.match(r"\*\*([^*\n:]{1,60})(?::\*\*|\*\*:)", bloco)
    if not achado or not piloto:
        return False
    nome_, *veiculo = re.split(r" [—–-] | \(", achado[1].strip().lower(), maxsplit=1)
    dele, dito = piloto.lower().split(), nome_.split()
    # Só um dos nomes, como "Ana", também vale, a menos que venha com um veículo: aí é um jornalista xará.
    return dito == dele or not veiculo and bool(dito) and set(dito) <= set(dele)


def _entrevista(texto, piloto):
    if _FALA.search(texto):
        return _conversa(*_exportada(texto), piloto)
    if _ESPERA.search(texto):
        return _conversa(*_colada(texto), piloto)
    antes, _, resumo = re.sub(rf"(?m)^#+ {RESUMO}\s*$", "\0", texto).partition("\0")
    trocas, em_pergunta, perguntou = [], False, False
    for bloco in _blocos(antes):
        # O jornalista e a pergunta vêm em negrito.
        negrito = bloco.startswith("**") and not _e_resposta(bloco, piloto)
        # A cena de abertura fica com a primeira pergunta.
        if not trocas or (negrito and not em_pergunta and perguntou):
            trocas.append([])
        trocas[-1].append(bloco)
        em_pergunta, perguntou = negrito, perguntou or negrito
    for troca in trocas:
        # A cena vem em itálico. A que está antes da resposta fica: só sai o que fecha a troca.
        fim = len(troca)
        while fim > 1 and re.fullmatch(r"\*[^*].*\*", troca[fim - 1], re.S):
            fim -= 1
        if fim < len(troca):
            troca.insert(fim, _REACAO)
    # Sem nenhuma pergunta, o que vem antes do resumo é só a cena final.
    if resumo and not perguntou:
        trocas = []
    return ([(ENTREVISTA, "\n".join(t)) for t in trocas]
            + [(RESUMO, b) for b in _blocos(resumo)])


def _redes(texto, _piloto):
    partes, titulo = [], "Redes sociais"
    for bloco in _blocos(texto):
        if re.match(r"#+ [^\n]*$", bloco):
            # O emoji do começo do título não diz nada para a busca.
            titulo = re.sub(r"^\W+", "", _limpar(bloco))
        elif re.search(r"(?m)^\* \*\*@", bloco):
            partes += [(titulo, c) for c in re.split(r"\n(?=\* \*\*@)", bloco)]
        elif partes and partes[-1][0] == titulo and not bloco.startswith("**"):
            partes[-1] = titulo, f"{partes[-1][1]}\n{bloco}"
        else:
            partes.append((titulo, bloco))
    return partes


_DIVISOES = {"materia": _materia, "entrevista": _entrevista, "redes": _redes}


def _dividir(formato, texto, piloto):
    """(parte, chunk, essencial) de cada chunk."""
    for parte, bruto in _DIVISOES[formato](texto.replace("\r\n", "\n"), piloto):
        essencial, _, reacao = _limpar(bruto).partition(f"\n{_REACAO}\n")
        inteiro = f"{essencial}\n{reacao}" if reacao else essencial
        pedacos = [p for p in _caber(inteiro) if p]
        for pedaco in pedacos:
            yield parte, pedaco, essencial if len(pedacos) == 1 else pedaco


def dividir(formato, texto, piloto=""):
    """[(parte, chunk)], em ordem. `piloto` é o nome de quem responde na entrevista."""
    return [(parte, chunk) for parte, chunk, _ in _dividir(formato, texto, piloto)]


def _corrida(banco, uid):
    if uid.startswith("save:"):
        return corridas.buscar(banco, -int(uid[5:]))
    # O uid é o do primeiro trecho, e o número da corrida, o do último: ela pode ter sido retomada.
    sessao = banco.execute("SELECT * FROM sessoes WHERE uid=?", (uid,)).fetchone()
    return corridas.buscar(banco, trechos(banco, sessao)[-1]["id"])


def contexto(banco, uid):
    """De que corrida um texto fala, pelo `uid` com que ele foi guardado."""
    corrida = _corrida(banco, uid)
    importada, sessao = corrida["importada"], corrida["sessao"]
    carreira = corridas.carreira(banco, corrida)
    piloto = carreiras.perfil(banco, carreira)["nome"].strip() if carreira else ""
    onde = nome(PISTAS, (importada or sessao)["pista"])
    if importada and importada["sprint"]:
        onde += ", sprint"
    if corrida["momento"]:
        onde += f", temporada {corrida['momento'][0] + 1}"
    return {"corrida": corrida["numero"], "carreira": carreira, "onde": onde, "piloto": piloto}


def todos(banco):
    """Os chunks de todos os textos guardados, com a corrida e a parte de onde vieram.

    "texto" começa pelo contexto, porque sozinho o chunk não diz de que corrida fala.
    "essencial" é o mesmo sem a reação à resposta, que já puxa o assunto seguinte e atrapalha
    a busca por sentido.
    """
    contextos, saida = {}, []
    for t in banco.execute("SELECT id, uid, formato, texto FROM textos ORDER BY id"):
        if t["uid"] not in contextos:
            contextos[t["uid"]] = contexto(banco, t["uid"])
        de_onde = contextos[t["uid"]]
        saida += [{**de_onde, "texto_id": t["id"], "formato": t["formato"], "parte": parte,
                   "texto": f"{de_onde['onde']} | {parte}\n\n{chunk}",
                   "essencial": f"{de_onde['onde']} | {parte}\n\n{essencial}"}
                  for parte, chunk, essencial in _dividir(t["formato"], t["texto"], de_onde["piloto"])]
    return saida


def listar(banco, corrida=None):
    """Para conferir a divisão no terminal."""
    escolhidos = [c for c in todos(banco) if corrida in (None, c["corrida"])]
    if not escolhidos:
        return "Nenhum texto guardado" + (" nessa corrida." if corrida is not None else ".")
    if corrida is None:
        linhas, vistas = [], {}
        for c in escolhidos:
            vistas.setdefault((c["corrida"], c["onde"]), {}).setdefault(c["formato"], []).append(c)
        for (numero, onde), formatos in vistas.items():
            linhas.append(f"{numero:>5}  {onde}: " + ", ".join(
                f"{len(lista)} de {formato}" for formato, lista in formatos.items()))
        return "\n".join(linhas + [f"\n{len(escolhidos)} chunks. Para ler os de uma corrida: chunks NÚMERO"])
    return "\n\n".join(f"--- {i} (texto {c['texto_id']}, {len(c['texto'])} caracteres)\n{c['texto']}"
                       for i, c in enumerate(escolhidos, 1))
