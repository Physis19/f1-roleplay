"""Envia uma classificação e uma corrida inventadas, para testar sem o jogo."""

import socket
import time

from . import pacotes as p

JOGADOR = 19
CARROS = 20
PILOTOS = [f"PILOTO {i + 1}" for i in range(CARROS - 1)] + ["JOGADOR"]
UID_CLASSIFICACAO = 0xF000000000000001  # acima do limite do INTEGER do SQLite, de propósito
UID_CORRIDA = 0xF000000000000002


class _Sessao:
    def __init__(self, uid, tipo):
        self.uid, self.tipo, self.tempo = uid, tipo, 0.0

    def _pacote(self, tipo, corpo):
        dados = p.CABECALHO.montar(formato=p.FORMATO, ano=25, tipo=tipo, sessao_uid=self.uid,
                                   tempo=self.tempo, jogador=JOGADOR, jogador2=255) + corpo
        return dados.ljust(p.TAMANHOS.get(tipo, len(dados)), b"\0")

    def sessao(self, clima=0, safety_car=0):
        return self._pacote(p.SESSAO, p.DADOS_SESSAO.montar(
            clima=clima, temp_pista=35, temp_ar=24, total_voltas=5, tipo=self.tipo, pista=16,
            modo=28, qtd_sessoes=2, estrutura=bytes([8, 15]), safety_car=safety_car, temporada_id=1001, fim_de_semana_id=2001,
            sessao_id=3000 + self.tipo))

    def participantes(self):
        return self._pacote(p.PARTICIPANTES, bytes([CARROS]) + b"".join(
            p.PARTICIPANTE.montar(ia=i != JOGADOR, piloto_id=i if i != JOGADOR else 255,
                                  equipe_id=i // 2, numero=i + 1,
                                  nome=piloto.encode()) for i, piloto in enumerate(PILOTOS)))

    def voltas(self, ordem, volta):
        return self._pacote(p.VOLTAS, b"".join(
            p.VOLTA_CARRO.montar(posicao=ordem.index(i) + 1, volta=volta, status=2)
            for i in range(CARROS)))

    def evento(self, codigo, **detalhes):
        corpo = p.EVENTOS[codigo].montar(**detalhes) if detalhes else b""
        return self._pacote(p.EVENTO, codigo.encode() + corpo)

    def historico(self, carro, voltas):
        resumo = p.HISTORICO_CARRO.montar(carro=carro, voltas=voltas, stints=2, melhor_volta=1)
        tempos = b"".join(p.VOLTA_HISTORICO.montar(tempo_ms=71000 + carro * 100 + v, validade=15)
                          for v in range(voltas))
        stints = (p.STINT.montar(volta_final=2, pneu_real=18, pneu=16)
                  + p.STINT.montar(volta_final=255, pneu_real=19, pneu=17))
        return self._pacote(p.HISTORICO, resumo
                            + tempos.ljust(100 * p.VOLTA_HISTORICO.tamanho, b"\0") + stints)

    def classificacao(self, ordem, grid, voltas):
        pontos = [25, 18, 15, 12, 10, 8, 6, 4, 2, 1] + [0] * 10
        corrida = self.tipo == 15
        return self._pacote(p.CLASSIFICACAO, bytes([CARROS]) + b"".join(
            p.RESULTADO.montar(
                posicao=ordem.index(i) + 1, grid=grid.index(i) + 1, voltas=voltas,
                pontos=pontos[ordem.index(i)] if corrida else 0, paradas=int(corrida),
                status=7 if corrida and i == ordem[-1] else 3,
                motivo=8 if corrida and i == ordem[-1] else 2,
                melhor_volta_ms=71000 + i * 100, tempo_total_s=365.0 + ordem.index(i),
                pneus_reais=b"", pneus_visuais=b"", pneus_volta_final=b"") for i in range(CARROS)))


def _danos(sessao, **do_jogador):
    return sessao._pacote(p.DANOS, b"".join(
        p.DANO_CARRO.montar(**(do_jogador if i == JOGADOR else {})) for i in range(CARROS)))


def _subir(ordem, posicao):
    nova = [c for c in ordem if c != JOGADOR]
    nova.insert(posicao - 1, JOGADOR)
    return nova


def roteiro():
    """Classificação em P5; corrida em P2, com um flashback na volta 3."""
    grid = _subir(list(range(CARROS)), 5)

    q = _Sessao(UID_CLASSIFICACAO, 8)
    yield q.evento("SSTA")
    yield q.sessao()
    yield q.participantes()
    q.tempo = 90.0
    yield q.voltas(grid, 1)
    yield q.classificacao(grid, grid, 3)

    r = _Sessao(UID_CORRIDA, 15)
    yield r.evento("SSTA")
    yield r.sessao()
    yield r.participantes()
    r.tempo = 1.0
    yield r.voltas(grid, 1)
    r.tempo = 1.2  # menos de 1 s depois: não deve ser lido
    yield r.voltas(_subir(grid, 9), 1)
    r.tempo = 80.0
    yield r.evento("OVTK", carro=JOGADOR, ultrapassado=3)
    yield r.voltas(_subir(grid, 4), 2)

    # Batida que o jogador desfaz com um flashback para o instante 150.
    r.tempo = 160.0
    yield r.evento("COLL", carro=JOGADOR, outro_carro=2)
    yield r.voltas(_subir(grid, 15), 3)
    yield _danos(r, asa_traseira=80)
    yield r.evento("FLBK", tempo=150.0)
    r.tempo = 151.0
    yield r.voltas(_subir(grid, 4), 3)

    yield _danos(r)

    # Toque no muro: só aparece nos danos, sem evento de colisão. O pit conserta.
    r.tempo = 200.0
    yield _danos(r, asa_dianteira_dir=35)
    r.tempo = 220.0
    yield r._pacote(p.VOLTAS, b"".join(
        p.VOLTA_CARRO.montar(posicao=_subir(grid, 4).index(i) + 1, volta=3, status=2,
                             pit=int(i == JOGADOR)) for i in range(CARROS)))
    r.tempo = 225.0
    yield _danos(r)
    r.tempo = 230.0
    yield r.sessao(clima=3, safety_car=1)
    yield r.evento("RTMT", carro=18, motivo=8)
    final = _subir(grid, 2)
    r.tempo = 300.0
    yield r.evento("OVTK", carro=JOGADOR, ultrapassado=1)
    yield r.voltas(final, 5)
    yield r.evento("CHQF")
    chegada = [c for c in final if c != 18] + [18]
    yield r.classificacao(chegada, grid, 5)
    for carro in range(CARROS):
        yield r.historico(carro, 5)
    yield r.classificacao(chegada, grid, 5)


def enviar(porta, endereco="127.0.0.1"):
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as conexao:
        for dados in roteiro():
            conexao.sendto(dados, (endereco, porta))
            time.sleep(0.01)
