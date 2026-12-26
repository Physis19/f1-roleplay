"""Mostra no terminal o que foi gravado, para conferir com a tela do jogo."""

from collections import Counter

from . import pacotes as p
from .ids import CORRIDAS, EQUIPES, MODOS, PARTES, PISTAS, STATUS, TIPOS_SESSAO, nome


def pacote(banco, uid, tipo, carro=-1):
    linha = banco.execute("SELECT dados FROM pacotes WHERE uid=? AND tipo=? AND carro=?",
                          (uid, tipo, carro)).fetchone()
    return linha["dados"] if linha else None


def tempo(ms):
    if not ms:
        return "-"
    minutos, resto = divmod(int(ms), 60_000)
    return f"{minutos}:{resto / 1000:06.3f}"


def trechos(banco, sessao):
    """Sessões gravadas que são a mesma sessão do jogo, da mais antiga para a mais nova.

    Ao salvar, sair e continuar (ou reiniciar), o jogo cria outro uid, mas mantém
    o sessao_id.
    """
    if not sessao["sessao_id"]:
        return [sessao]
    return banco.execute(
        "SELECT * FROM sessoes WHERE temporada_id=? AND fim_de_semana_id=? AND sessao_id=? "
        "AND tipo=? ORDER BY id",
        (sessao["temporada_id"], sessao["fim_de_semana_id"], sessao["sessao_id"],
         sessao["tipo"])).fetchall()


def linhas_validas(banco, grupo, tabela):
    """Linhas da tabela que contam para a história, em ordem.

    Fica de fora o que foi desfeito por flashback, o que veio depois do ponto em
    que a sessão foi retomada e os avisos antigos que o jogo reenvia ao retomar.
    """
    partes = []
    fim = float("inf")
    for trecho in reversed(grupo):
        inicio = banco.execute("SELECT MIN(tempo) FROM posicoes WHERE uid=?",
                               (trecho["uid"],)).fetchone()[0]
        if inicio is None:
            continue
        partes.append(banco.execute(
            f"SELECT * FROM {tabela} WHERE uid=? AND NOT desfeito AND tempo>=? AND tempo<? "
            "ORDER BY id", (trecho["uid"], inicio, fim)).fetchall())
        fim = min(fim, inicio)
    return [linha for parte in reversed(partes) for linha in parte]


def nome_da_sessao(banco, sessao):
    """Em fim de semana com sprint, a "Corrida" é a sprint e a "Corrida 2" é o GP."""
    dados = pacote(banco, sessao["uid"], p.SESSAO)
    if dados and sessao["tipo"] in CORRIDAS:
        s = p.ler_sessao(dados)
        if 16 in s.estrutura[:s.qtd_sessoes]:
            return {15: "Sprint", 16: "Corrida"}.get(s.tipo, nome(TIPOS_SESSAO, s.tipo))
    return nome(TIPOS_SESSAO, sessao["tipo"])


def sessoes(banco):
    """Uma linha por sessão do jogo: o último trecho de cada uma."""
    todas = banco.execute("SELECT * FROM sessoes WHERE tipo IS NOT NULL ORDER BY id").fetchall()
    return [s for s in todas if trechos(banco, s)[-1]["id"] == s["id"]]


def listar(banco):
    gravadas = sessoes(banco)
    if not gravadas:
        return "Nenhuma sessão gravada ainda."
    linhas = [f"{'Nº':>3}  {'Início':<19}  {'Sessão':<30}  {'Pista':<16}  {'Modo':<20}  "
              f"{'Temporada':<11}  {'Fim de semana':<13}  Resultado"]
    for s in gravadas:
        final = pacote(banco, s["uid"], p.CLASSIFICACAO)
        linhas.append(
            f"{s['id']:>3}  {trechos(banco, s)[0]['inicio']:<19}  "
            f"{nome_da_sessao(banco, s):<30}  {nome(PISTAS, s['pista']):<16}  "
            f"{nome(MODOS, s['modo']):<20}  {s['temporada_id'] or '-':<11}  "
            f"{s['fim_de_semana_id'] or '-':<13}  {'completo' if final else 'incompleto'}")
    return "\n".join(linhas)


def diario_do_carro(banco, grupo, carro):
    """Entradas no pit e mudanças nos danos, em ordem."""
    acontecimentos = []
    pit = 0
    posicoes = [l for l in linhas_validas(banco, grupo, "posicoes") if l["carro"] == carro]
    for linha in posicoes:
        if linha["pit"] and not pit and linha["tempo"] > 0:
            acontecimentos.append((linha["tempo"], "entrou no pit"))
        pit = linha["pit"]
    antes = dict.fromkeys(PARTES, 0)
    for linha in linhas_validas(banco, grupo, "danos"):
        if linha["carro"] != carro:
            continue
        mudancas = [f"{PARTES[parte]} {antes[parte]}% → {linha[parte]}%"
                    for parte in PARTES if linha[parte] != antes[parte]]
        antes = {parte: linha[parte] for parte in PARTES}
        if mudancas:
            acontecimentos.append((linha["tempo"], "dano: " + ", ".join(mudancas)))
    acontecimentos.sort(key=lambda item: item[0])

    def volta(instante):
        return max((l["volta"] for l in posicoes if l["tempo"] <= instante), default="?")
    return [f"volta {volta(t)} ({t:.0f} s): {texto}" for t, texto in acontecimentos]


def ver(banco, numero):
    s = banco.execute("SELECT * FROM sessoes WHERE id=?", (numero,)).fetchone()
    if not s:
        return f"Não existe a sessão {numero}."
    grupo = trechos(banco, s)
    s = grupo[-1]
    linhas = [f"{nome_da_sessao(banco, s)} em {nome(PISTAS, s['pista'])} "
              f"({nome(MODOS, s['modo'])}), {grupo[0]['inicio']}", ""]
    final = pacote(banco, s["uid"], p.CLASSIFICACAO)
    if not final:
        return "\n".join(linhas + ["O resultado final não foi gravado: a sessão foi abandonada "
                                   "ou o gravador foi fechado antes da tela de resultados."])
    participantes = pacote(banco, s["uid"], p.PARTICIPANTES)
    participantes = p.ler_participantes(participantes) if participantes else None
    corrida = s["tipo"] in CORRIDAS

    linhas.append(f"   {'Pos':>3}  {'Piloto':<20} {'Equipe':<22} {'Melhor volta':>12}" + (
        f" {'Grid':>4} {'Voltas':>6} {'Paradas':>7} {'Punição':>7} {'Pontos':>6}  Situação"
        if corrida else ""))
    resultados = [(carro, r) for carro, r in enumerate(p.ler_classificacao(final)) if r.posicao]
    for carro, r in sorted(resultados, key=lambda item: item[1].posicao):
        piloto = participantes[carro].nome if participantes else f"Carro {carro}"
        equipe = nome(EQUIPES, participantes[carro].equipe_id) if participantes else "?"
        linha = (f"{'>>' if carro == s['jogador'] else '  '} {r.posicao:>3}  {piloto:<20} "
                 f"{equipe:<22} {tempo(r.melhor_volta_ms):>12}")
        if corrida:
            linha += (f" {r.grid:>4} {r.voltas:>6} {r.paradas:>7} {f'{r.punicao_s}s':>7} "
                      f"{r.pontos:>6}  {nome(STATUS, r.status)}")
        linhas.append(linha)

    contagem = Counter(l["codigo"] for l in linhas_validas(banco, grupo, "eventos"))
    rotulos = {"OVTK": "ultrapassagens", "COLL": "colisões", "PENA": "avisos e punições",
               "RTMT": "abandonos", "FLBK": "flashbacks"}
    resumo = [f"{contagem[codigo]} {rotulo}" for codigo, rotulo in rotulos.items()
              if contagem[codigo]]
    if resumo:
        linhas += ["", "Eventos: " + ", ".join(resumo)]
    diario = diario_do_carro(banco, grupo, s["jogador"])
    if diario:
        linhas += ["", "Seu carro:"] + [f"  {linha}" for linha in diario]
    return "\n".join(linhas)
