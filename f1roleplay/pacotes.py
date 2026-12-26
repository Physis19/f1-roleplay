"""Leitura dos pacotes UDP do F1 25 (formato 2025).

Referência: https://github.com/MacManley/f1-25-udp
Tudo é little endian e sem preenchimento entre os campos. Só estão aqui os
pacotes que interessam ao roleplay; os demais são descartados pelo gravador.
"""

import struct
from collections import namedtuple

FORMATO = 2025
MAX_CARROS = 22

SESSAO = 1
VOLTAS = 2
EVENTO = 3
PARTICIPANTES = 4
CLASSIFICACAO = 8
DANOS = 10
HISTORICO = 11

# Tamanho total de cada pacote, em bytes, conforme a especificação.
TAMANHOS = {
    SESSAO: 753,
    VOLTAS: 1285,
    EVENTO: 45,
    PARTICIPANTES: 1284,
    CLASSIFICACAO: 1042,
    DANOS: 1041,
    HISTORICO: 1460,
}


class Estrutura:
    """Um struct com campos nomeados. Campos começados por "_" são ignorados."""

    def __init__(self, nome, campos):
        self._struct = struct.Struct("<" + "".join(formato for _, formato in campos))
        self._nomes = [n for n, formato in campos if not formato.endswith("x")]
        self._tupla = namedtuple(nome, self._nomes)
        self.tamanho = self._struct.size

    def ler(self, dados, inicio=0):
        return self._tupla(*self._struct.unpack_from(dados, inicio))

    def montar(self, **valores):
        """Usado pelo simulador; campos omitidos viram zero."""
        return self._struct.pack(*(valores.get(n, 0) for n in self._nomes))


CABECALHO = Estrutura("Cabecalho", [
    ("formato", "H"), ("ano", "B"), ("versao_maior", "B"), ("versao_menor", "B"),
    ("versao_pacote", "B"), ("tipo", "B"), ("sessao_uid", "Q"), ("tempo", "f"),
    ("quadro", "I"), ("quadro_geral", "I"), ("jogador", "B"), ("jogador2", "B"),
])

DADOS_SESSAO = Estrutura("Sessao", [
    ("clima", "B"), ("temp_pista", "b"), ("temp_ar", "b"), ("total_voltas", "B"),
    ("tamanho_pista", "H"), ("tipo", "B"), ("pista", "b"), ("formula", "B"),
    ("tempo_restante", "H"), ("duracao", "H"),
    # limite no pit, pausa, espectador, carro assistido, SLI Pro, 21 zonas de fiscais
    ("_1", "111x"),
    ("safety_car", "B"), ("online", "B"),
    # previsão do tempo: quantidade, 64 amostras e precisão
    ("_2", "514x"),
    ("dificuldade_ia", "B"),
    ("temporada_id", "I"), ("fim_de_semana_id", "I"), ("sessao_id", "I"),
    # estratégia de pit e assistências
    ("_3", "12x"),
    ("modo", "B"), ("regras", "B"), ("hora_do_dia", "I"), ("duracao_corrida", "B"),
    ("_4", "4x"),
    ("qtd_safety_car", "B"), ("qtd_safety_car_virtual", "B"), ("qtd_bandeira_vermelha", "B"),
    # regras e configurações da sessão
    ("_5", "24x"),
    ("qtd_sessoes", "B"), ("estrutura", "12s"),  # tipos das sessões do fim de semana
    ("_6", "8x"),
])

VOLTA_CARRO = Estrutura("VoltaCarro", [
    ("ultima_volta_ms", "I"), ("volta_atual_ms", "I"),
    ("s1_ms", "H"), ("s1_min", "B"), ("s2_ms", "H"), ("s2_min", "B"),
    ("frente_ms", "H"), ("frente_min", "B"), ("lider_ms", "H"), ("lider_min", "B"),
    ("distancia_volta", "f"), ("distancia_total", "f"), ("delta_safety_car", "f"),
    ("posicao", "B"), ("volta", "B"), ("pit", "B"), ("paradas", "B"), ("setor", "B"),
    ("volta_invalida", "B"), ("punicao_s", "B"), ("avisos", "B"), ("avisos_corte", "B"),
    ("drive_through", "B"), ("stop_go", "B"), ("grid", "B"), ("status_piloto", "B"),
    ("status", "B"),
    ("_pit", "6x"), ("speed_trap", "f"), ("speed_trap_volta", "B"),
])

PARTICIPANTE = Estrutura("Participante", [
    ("ia", "B"), ("piloto_id", "B"), ("rede_id", "B"), ("equipe_id", "B"), ("my_team", "B"),
    ("numero", "B"), ("nacionalidade", "B"), ("nome", "32s"),
    ("_resto", "18x"),
])

RESULTADO = Estrutura("Resultado", [
    ("posicao", "B"), ("voltas", "B"), ("grid", "B"), ("pontos", "B"), ("paradas", "B"),
    # "motivo" não segue a tabela da referência: no jogo, quem termina vem com 3
    # (que seria "dano terminal"). Não use até entender os valores reais.
    ("status", "B"), ("motivo", "B"), ("melhor_volta_ms", "I"), ("tempo_total_s", "d"),
    ("punicao_s", "B"), ("punicoes", "B"), ("stints", "B"),
    ("pneus_reais", "8s"), ("pneus_visuais", "8s"), ("pneus_volta_final", "8s"),
])

DANO_CARRO = Estrutura("DanoCarro", [
    ("desgaste_te", "f"), ("desgaste_td", "f"), ("desgaste_de", "f"), ("desgaste_dd", "f"),
    # dano dos pneus, dos freios e bolhas nos pneus
    ("_1", "12x"),
    ("asa_dianteira_esq", "B"), ("asa_dianteira_dir", "B"), ("asa_traseira", "B"),
    ("assoalho", "B"), ("difusor", "B"), ("lateral", "B"),
    ("falha_drs", "B"), ("falha_ers", "B"), ("cambio", "B"), ("motor", "B"),
    # desgaste dos componentes do motor
    ("_2", "6x"),
    ("motor_estourado", "B"), ("motor_travado", "B"),
])

HISTORICO_CARRO = Estrutura("HistoricoCarro", [
    ("carro", "B"), ("voltas", "B"), ("stints", "B"), ("melhor_volta", "B"),
    ("melhor_s1", "B"), ("melhor_s2", "B"), ("melhor_s3", "B"),
])

VOLTA_HISTORICO = Estrutura("VoltaHistorico", [
    ("tempo_ms", "I"), ("s1_ms", "H"), ("s1_min", "B"), ("s2_ms", "H"), ("s2_min", "B"),
    ("s3_ms", "H"), ("s3_min", "B"), ("validade", "B"),
])

STINT = Estrutura("Stint", [("volta_final", "B"), ("pneu_real", "B"), ("pneu", "B")])

# Detalhes por código de evento. Eventos fora daqui não têm detalhes úteis.
EVENTOS = {
    "FTLP": Estrutura("VoltaRapida", [("carro", "B"), ("tempo_s", "f")]),
    "RTMT": Estrutura("Abandono", [("carro", "B"), ("motivo", "B")]),
    "RCWN": Estrutura("Vencedor", [("carro", "B")]),
    "PENA": Estrutura("Punicao", [
        ("tipo", "B"), ("infracao", "B"), ("carro", "B"), ("outro_carro", "B"),
        ("tempo_s", "B"), ("volta", "B"), ("posicoes_ganhas", "B"),
    ]),
    "SPTP": Estrutura("SpeedTrap", [("carro", "B"), ("velocidade", "f")]),
    "FLBK": Estrutura("Flashback", [("quadro", "I"), ("tempo", "f")]),
    "OVTK": Estrutura("Ultrapassagem", [("carro", "B"), ("ultrapassado", "B")]),
    "SCAR": Estrutura("SafetyCar", [("tipo", "B"), ("acao", "B")]),
    "COLL": Estrutura("Colisao", [("carro", "B"), ("outro_carro", "B")]),
}

_CORPO = CABECALHO.tamanho


def ler_sessao(dados):
    return DADOS_SESSAO.ler(dados, _CORPO)


def _ler_carros(estrutura, dados, inicio, quantidade=MAX_CARROS):
    return [estrutura.ler(dados, inicio + i * estrutura.tamanho)
            for i in range(min(quantidade, MAX_CARROS))]


def ler_voltas(dados):
    return _ler_carros(VOLTA_CARRO, dados, _CORPO)


def ler_participantes(dados):
    """Lista indexada pelo carro, com o nome já convertido para texto."""
    return [p._replace(nome=p.nome.split(b"\0")[0].decode("utf-8", "replace"))
            for p in _ler_carros(PARTICIPANTE, dados, _CORPO + 1)]


def ler_classificacao(dados):
    """Lista indexada pelo carro (não pela posição de chegada)."""
    return _ler_carros(RESULTADO, dados, _CORPO + 1, dados[_CORPO])


def ler_danos(dados):
    return _ler_carros(DANO_CARRO, dados, _CORPO)


def ler_historico(dados):
    """Devolve (resumo do carro, lista de voltas)."""
    resumo = HISTORICO_CARRO.ler(dados, _CORPO)
    inicio = _CORPO + HISTORICO_CARRO.tamanho
    voltas = [VOLTA_HISTORICO.ler(dados, inicio + i * VOLTA_HISTORICO.tamanho)
              for i in range(min(resumo.voltas, 100))]
    return resumo, voltas


def ler_stints(dados):
    """Trocas de pneu do carro. A última tem volta_final 255."""
    resumo = HISTORICO_CARRO.ler(dados, _CORPO)
    inicio = _CORPO + HISTORICO_CARRO.tamanho + 100 * VOLTA_HISTORICO.tamanho
    return [STINT.ler(dados, inicio + i * STINT.tamanho) for i in range(min(resumo.stints, 8))]


def ler_evento(dados):
    """Devolve (código, detalhes ou None)."""
    codigo = dados[_CORPO:_CORPO + 4].decode("ascii", "replace")
    estrutura = EVENTOS.get(codigo)
    return codigo, estrutura.ler(dados, _CORPO + 4) if estrutura else None
