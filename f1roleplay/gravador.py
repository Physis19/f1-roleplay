"""Escuta a telemetria do F1 25 e grava o que interessa."""

import socket
import time

from . import pacotes as p
from .ids import MODOS, PISTAS, TIPOS_SESSAO, nome

PORTA_PADRAO = 20777
INTERVALO_GRAVACAO = 2.0  # segundos entre gravações em disco
INTERVALO_POSICOES = 1.0  # segundos de jogo entre leituras das posições

EVENTOS_IGNORADOS = {"BUTN", "STLG"}  # botões do volante e luzes de largada


class Gravador:
    """Recebe pacotes e guarda no banco. Não conhece a rede, só os bytes."""

    def __init__(self, banco, avisar=print):
        self.banco = banco
        self.avisar = avisar
        self.recebidos = 0
        self._pendentes = {}     # (uid, tipo, carro) -> pacote ainda não gravado
        self._avisos = set()
        self._classificadas = set()
        self._uid = None
        self._trocar_sessao(None)

    def _trocar_sessao(self, uid):
        self._uid = uid
        self._corpos = {}        # (tipo, carro) -> último conteúdo, para não regravar igual
        self._anunciada = False
        self._limpar_memoria()

    def _limpar_memoria(self):
        self._estado = {}        # carro -> (posição, volta, pit, status)
        self._danos = {}         # carro -> último dano gravado
        self._condicao = None
        self._ultima_leitura = None

    def _avisar_uma_vez(self, chave, texto):
        if chave not in self._avisos:
            self._avisos.add(chave)
            self.avisar(texto)

    def receber(self, dados):
        if len(dados) < p.CABECALHO.tamanho:
            return
        cab = p.CABECALHO.ler(dados)
        if cab.formato != p.FORMATO:
            self._avisar_uma_vez(
                ("formato", cab.formato),
                f"AVISO: o jogo está enviando o formato {cab.formato}, que ainda não é "
                f"suportado. Mude o formato do UDP para {p.FORMATO} nas opções de telemetria.")
            return
        self.recebidos += 1
        esperado = p.TAMANHOS.get(cab.tipo)
        if esperado is None or cab.sessao_uid == 0:
            return
        if len(dados) != esperado:
            self._avisar_uma_vez(
                ("tamanho", cab.tipo),
                f"AVISO: pacote do tipo {cab.tipo} com {len(dados)} bytes (esperava "
                f"{esperado}). Ele foi ignorado; o jogo pode ter mudado o formato.")
            return

        uid = f"{cab.sessao_uid:016x}"
        if uid != self._uid:
            self._trocar_sessao(uid)
            self.banco.execute("INSERT OR IGNORE INTO sessoes (uid, jogador) VALUES (?, ?)",
                               (uid, cab.jogador))

        if cab.tipo == p.SESSAO:
            self._sessao(cab, dados)
        elif cab.tipo == p.VOLTAS:
            self._voltas(cab, dados)
        elif cab.tipo == p.DANOS:
            self._danos_dos_carros(cab, dados)
        elif cab.tipo == p.EVENTO:
            self._evento(cab, dados)
        elif cab.tipo == p.HISTORICO:
            self._guardar(p.HISTORICO, dados[p.CABECALHO.tamanho], dados)
        else:
            self._guardar(cab.tipo, -1, dados)
            if cab.tipo == p.CLASSIFICACAO:
                self._classificacao(cab, dados)

    def _guardar(self, tipo, carro, dados):
        corpo = dados[p.CABECALHO.tamanho:]
        if self._corpos.get((tipo, carro)) != corpo:
            self._corpos[tipo, carro] = corpo
            self._pendentes[self._uid, tipo, carro] = dados

    def _sessao(self, cab, dados):
        self._guardar(p.SESSAO, -1, dados)
        s = p.ler_sessao(dados)
        if not self._anunciada:
            self._anunciada = True
            self.banco.execute(
                "UPDATE sessoes SET jogador=?, tipo=?, pista=?, modo=?, temporada_id=?, "
                "fim_de_semana_id=?, sessao_id=? WHERE uid=?",
                (cab.jogador, s.tipo, s.pista, s.modo, s.temporada_id, s.fim_de_semana_id,
                 s.sessao_id, self._uid))
            self.avisar(f"Gravando: {nome(TIPOS_SESSAO, s.tipo)} em {nome(PISTAS, s.pista)} "
                        f"({nome(MODOS, s.modo)})")
        condicao = (s.clima, s.safety_car)
        if condicao != self._condicao:
            self._condicao = condicao
            self.banco.execute(
                "INSERT INTO condicoes (uid, tempo, clima, safety_car, temp_pista, temp_ar) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (self._uid, cab.tempo, *condicao, s.temp_pista, s.temp_ar))

    def _voltas(self, cab, dados):
        # abs(): depois de um flashback o tempo da sessão anda para trás.
        if (self._ultima_leitura is not None
                and abs(cab.tempo - self._ultima_leitura) < INTERVALO_POSICOES):
            return
        self._ultima_leitura = cab.tempo
        for carro, v in enumerate(p.ler_voltas(dados)):
            estado = (v.posicao, v.volta, v.pit, v.status)
            if v.status < 2 or self._estado.get(carro) == estado:
                continue
            self._estado[carro] = estado
            self.banco.execute(
                "INSERT INTO posicoes (uid, tempo, carro, posicao, volta, pit, status) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)", (self._uid, cab.tempo, carro, *estado))

    def _danos_dos_carros(self, cab, dados):
        self._guardar(p.DANOS, -1, dados)  # guarda também o desgaste final dos pneus
        for carro, d in enumerate(p.ler_danos(dados)):
            dano = tuple(d[4:])  # sem o desgaste dos pneus, que muda o tempo todo
            if self._danos.get(carro) == dano:
                continue
            self._danos[carro] = dano
            self.banco.execute(
                f"INSERT INTO danos (uid, tempo, carro, {', '.join(d._fields[4:])}) "
                f"VALUES (?, ?, ?{', ?' * len(dano)})", (self._uid, cab.tempo, carro, *dano))

    def _evento(self, cab, dados):
        codigo, detalhes = p.ler_evento(dados)
        if codigo in EVENTOS_IGNORADOS:
            return
        if codigo == "FLBK":
            for tabela in ("eventos", "posicoes", "condicoes", "danos"):
                self.banco.execute(
                    f"UPDATE {tabela} SET desfeito = 1 WHERE uid = ? AND tempo > ?",
                    (self._uid, detalhes.tempo))
            self._limpar_memoria()
        self.banco.execute("INSERT INTO eventos (uid, tempo, codigo, dados) VALUES (?, ?, ?, ?)",
                           (self._uid, detalhes.tempo if codigo == "FLBK" else cab.tempo,
                            codigo, dados))

    def _classificacao(self, cab, dados):
        # O jogo repete este pacote a cada 5 s na tela de resultados.
        if self._uid in self._classificadas:
            return
        self._classificadas.add(self._uid)
        self.gravar()
        carros = p.ler_classificacao(dados)
        posicao = f"P{carros[cab.jogador].posicao}" if cab.jogador < len(carros) else "?"
        self.avisar(f"Resultado final salvo. Você terminou em {posicao}.")

    def gravar(self):
        self.banco.executemany(
            "INSERT OR REPLACE INTO pacotes (uid, tipo, carro, dados) VALUES (?, ?, ?, ?)",
            [(*chave, dados) for chave, dados in self._pendentes.items()])
        self._pendentes.clear()
        self.banco.commit()


def escutar(banco, porta=PORTA_PADRAO, endereco="127.0.0.1", avisar=print):
    """Grava até o usuário apertar Ctrl+C."""
    gravador = Gravador(banco, avisar)
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as conexao:
        # Folga para não perder pacotes enquanto o disco está ocupado.
        conexao.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 4 * 1024 * 1024)
        conexao.bind((endereco, porta))
        # No Windows, o Ctrl+C só é atendido quando a espera termina.
        conexao.settimeout(0.5)
        avisar(f"Escutando em {endereco}:{porta}. Aperte Ctrl+C para encerrar.")
        ultima_gravacao = time.monotonic()
        conectado = False
        try:
            while True:
                try:
                    gravador.receber(conexao.recv(4096))
                except socket.timeout:
                    pass
                if gravador.recebidos and not conectado:
                    conectado = True
                    avisar("Conectado ao jogo.")
                agora = time.monotonic()
                if agora - ultima_gravacao >= INTERVALO_GRAVACAO:
                    gravador.gravar()
                    ultima_gravacao = agora
        except KeyboardInterrupt:
            pass
        finally:
            gravador.gravar()
    avisar("Gravação encerrada. Tudo foi salvo.")
    if not gravador.recebidos:
        avisar("Nenhum pacote do jogo chegou. Confira se o UDP está ligado e se a porta é a mesma.")
