import tempfile
import unittest
from pathlib import Path

from f1roleplay import banco, consulta, pacotes as p, simulador
from f1roleplay.gravador import Gravador


class TestPacotes(unittest.TestCase):
    def test_tamanhos_batem_com_a_especificacao(self):
        cab = p.CABECALHO.tamanho
        self.assertEqual(cab, 29)
        self.assertEqual(cab + p.DADOS_SESSAO.tamanho, p.TAMANHOS[p.SESSAO])
        self.assertEqual(cab + 22 * p.VOLTA_CARRO.tamanho + 2, p.TAMANHOS[p.VOLTAS])
        self.assertEqual(cab + 1 + 22 * p.PARTICIPANTE.tamanho, p.TAMANHOS[p.PARTICIPANTES])
        self.assertEqual(cab + 1 + 22 * p.RESULTADO.tamanho, p.TAMANHOS[p.CLASSIFICACAO])
        self.assertEqual(cab + 22 * p.DANO_CARRO.tamanho, p.TAMANHOS[p.DANOS])
        self.assertEqual(cab + p.HISTORICO_CARRO.tamanho + 100 * p.VOLTA_HISTORICO.tamanho + 8 * 3,
                         p.TAMANHOS[p.HISTORICO])


class TestGravador(unittest.TestCase):
    def setUp(self):
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.banco = banco.abrir(Path(pasta.name) / "teste.db")
        self.addCleanup(self.banco.close)
        self.avisos = []
        self.gravador = Gravador(self.banco, self.avisos.append)

    def correr(self):
        for dados in simulador.roteiro():
            self.gravador.receber(dados)
        self.gravador.gravar()

    def valores(self, sql):
        return [tuple(linha) for linha in self.banco.execute(sql)]

    def test_classificacao_e_corrida_ficam_no_mesmo_fim_de_semana(self):
        self.correr()
        self.assertEqual(self.valores("SELECT tipo, pista, modo, fim_de_semana_id FROM sessoes"),
                         [(8, 16, 28, 2001), (15, 16, 28, 2001)])

    def test_resultado_final(self):
        self.correr()
        q, r = (p.ler_classificacao(consulta.pacote(self.banco, uid, p.CLASSIFICACAO))
                for (uid,) in self.valores("SELECT uid FROM sessoes ORDER BY id"))
        self.assertEqual(q[simulador.JOGADOR].posicao, 5)
        jogador = r[simulador.JOGADOR]
        self.assertEqual((jogador.grid, jogador.posicao, jogador.pontos), (5, 2, 18))
        self.assertEqual(self.avisos.count("Resultado final salvo. Você terminou em P2."), 1)

    def test_flashback_desfaz_o_que_foi_apagado(self):
        self.correr()
        self.assertEqual(self.valores("SELECT desfeito FROM eventos WHERE codigo = 'COLL'"), [(1,)])
        self.assertEqual(self.valores("SELECT desfeito FROM eventos WHERE codigo = 'OVTK'"),
                         [(0,), (0,)])
        self.assertEqual(
            self.valores("SELECT volta, posicao FROM posicoes WHERE NOT desfeito AND carro = 19 "
                         f"AND uid = '{simulador.UID_CORRIDA:016x}' ORDER BY id"),
            [(1, 5), (2, 4), (3, 4), (3, 4), (5, 2)])

    def test_historico_de_todos_os_carros(self):
        self.correr()
        dados = consulta.pacote(self.banco, f"{simulador.UID_CORRIDA:016x}", p.HISTORICO, 3)
        resumo, voltas = p.ler_historico(dados)
        self.assertEqual((resumo.carro, len(voltas), voltas[0].tempo_ms), (3, 5, 71300))

    def diario(self):
        sessao = self.banco.execute("SELECT * FROM sessoes WHERE tipo = 15").fetchone()
        return consulta.diario_do_carro(self.banco, consulta.trechos(self.banco, sessao),
                                        simulador.JOGADOR)

    def test_corrida_retomada_continua_a_mesma_historia(self):
        self.correr()
        antes = self.diario()
        # Volta a um save feito aos 210 s: o jogo cria outro uid, com o mesmo sessao_id.
        r = simulador._Sessao(99, 15)
        ordem = list(range(20))
        self.gravador.receber(r.evento("PENA", tipo=5, carro=19))  # aviso antigo reenviado
        self.gravador.receber(r.evento("FLBK", tempo=0.0))
        r.tempo = 210.0
        for dados in (r.sessao(), r.participantes(), r.voltas(ordem, 3),
                      simulador._danos(r, asa_dianteira_dir=35)):
            self.gravador.receber(dados)
        r.tempo = 400.0
        self.gravador.receber(r.classificacao(ordem, ordem, 5))
        self.gravador.gravar()

        self.assertEqual(self.diario(), antes[:1])  # o pit aos 220 s não aconteceu mais
        lista = consulta.listar(self.banco)
        self.assertEqual(lista.count("Corrida"), 1)
        self.assertNotIn("incompleto", lista)
        texto = consulta.ver(self.banco, 2)  # o número antigo leva ao trecho mais novo
        self.assertRegex(texto, r">>  20  JOGADOR")
        self.assertIn("1 flashbacks", texto)
        self.assertNotIn("punições", texto)

    def test_nome_da_sprint(self):
        s = simulador._Sessao(50, 15)
        corpo = p.DADOS_SESSAO.montar(tipo=15, estrutura=bytes([1, 14, 15, 9, 16]), qtd_sessoes=5,
                                      pista=2, modo=28)
        self.gravador.receber(s._pacote(p.SESSAO, corpo))
        self.gravador.gravar()
        self.assertIn("Sprint", consulta.listar(self.banco))

    def test_batida_no_muro_e_pit_aparecem_no_diario(self):
        self.correr()
        self.assertEqual(self.diario(), [
            "volta 3 (200 s): dano: asa dianteira direita 0% → 35%",
            "volta 3 (220 s): entrou no pit",
            "volta 3 (225 s): dano: asa dianteira direita 35% → 0%",
        ])

    def test_consulta_mostra_o_jogador(self):
        self.correr()
        self.assertIn("Corrida", consulta.listar(self.banco))
        linha = next(l for l in consulta.ver(self.banco, 2).splitlines() if l.startswith(">>"))
        self.assertIn("JOGADOR", linha)

    def test_formato_errado_avisa_uma_vez_e_nao_grava(self):
        for _ in range(3):
            self.gravador.receber(p.CABECALHO.montar(formato=2026, tipo=1, sessao_uid=1))
        self.assertEqual(len(self.avisos), 1)
        self.assertEqual(self.valores("SELECT * FROM sessoes"), [])

    def test_pacotes_estranhos_nao_derrubam(self):
        self.gravador.receber(b"")
        self.gravador.receber(b"lixo" * 20)
        self.gravador.receber(p.CABECALHO.montar(formato=2025, tipo=8, sessao_uid=1))  # curto
        self.assertEqual(self.valores("SELECT * FROM sessoes"), [])


if __name__ == "__main__":
    unittest.main()
