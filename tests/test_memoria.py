import tempfile
import unittest
from pathlib import Path

from f1roleplay import banco, carreiras, memoria, pacotes as p, pagina, simulador
from f1roleplay.gravador import Gravador

EU = simulador.JOGADOR
COMPANHEIRO = 18


class ComCarreira(unittest.TestCase):
    def setUp(self):
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.banco = banco.abrir(Path(pasta.name) / "teste.db")
        self.addCleanup(self.banco.close)
        self.gravador = Gravador(self.banco, lambda _: None)
        self.uid = 100

    def correr(self, chegada, pista, temporada=1, tipo=15, sprint=False, eventos=(), nota=""):
        """Grava uma corrida em que o jogador larga em P10 e devolve o número dela."""
        self.uid += 1
        s = simulador._Sessao(self.uid, tipo)
        grid = simulador._subir(list(range(20)), 10)
        self.gravador.receber(s._pacote(p.SESSAO, p.DADOS_SESSAO.montar(
            tipo=tipo, pista=pista, modo=28, temporada_id=temporada, fim_de_semana_id=self.uid,
            sessao_id=self.uid, qtd_sessoes=2, estrutura=bytes([15, 16] if sprint else [8, 15]))))
        self.gravador.receber(s.participantes())
        self.gravador.receber(s.voltas(grid, 1))
        for s.tempo, codigo, detalhes in eventos:
            self.gravador.receber(s.evento(codigo, **detalhes))
        self.gravador.receber(s.classificacao(simulador._subir(list(range(20)), chegada), grid, 5))
        self.gravador.gravar()
        numero = self.banco.execute("SELECT MAX(id) FROM sessoes").fetchone()[0]
        if nota:
            pagina.salvar_notas(self.banco, {"texto": nota}, numero)
        return numero

    def carreira(self, *temporadas, **perfil):
        numero = carreiras.criar(self.banco, "Teste", perfil)
        for temporada in temporadas:
            carreiras.ligar_temporada(self.banco, temporada, numero)
        return numero

    def secoes(self, numero, carreira):
        return dict(memoria.montar(self.banco, numero, carreira)["secoes"])

    def prompt(self, numero, **opcoes):
        return pagina.gerar_prompt(self.banco, {"formato": "materia", **opcoes}, numero)["prompt"]


class TestMemoria(ComCarreira):
    def test_primeira_corrida_nao_tem_memoria(self):
        numero = self.correr(11, 3)
        self.assertEqual(self.secoes(numero, self.carreira(1)), {})
        self.assertNotIn("Memória da carreira", self.prompt(numero))

    def test_so_conta_o_que_veio_antes(self):
        self.correr(11, 3)
        meio = self.correr(12, 5)
        self.correr(1, 7)
        secoes = self.secoes(meio, self.carreira(1))
        self.assertEqual(secoes["Balanço antes desta corrida"],
                         ["Nesta temporada: 1 corrida, 0 pontos, melhor resultado P11"])
        self.assertEqual(secoes["Corridas anteriores"],
                         ["Corrida em Bahrein: largou em P10, chegou em P11, 0 pontos"])
        self.assertEqual(secoes["Momento, contando esta corrida"],
                         ["2 corridas seguidas sem pontuar"])

    def test_outra_carreira_nao_entra(self):
        self.correr(1, 3, temporada=2)
        numero = self.correr(5, 5)
        carreira = self.carreira(1)
        self.carreira(2)
        self.assertEqual(self.secoes(numero, carreira), {})

    def test_separa_temporada_e_carreira(self):
        self.correr(1, 3)
        self.correr(4, 5, temporada=2)
        numero = self.correr(5, 7, temporada=2)
        self.assertEqual(self.secoes(numero, self.carreira(1, 2))["Balanço antes desta corrida"], [
            "Nesta temporada: 1 corrida, 12 pontos, melhor resultado P4",
            "Desde o início da carreira: 2 corridas, 37 pontos, melhor resultado P1, 1 vitória, "
            "1 pódio"])

    def test_momento(self):
        numeros = [self.correr(chegada, 3) for chegada in (11, 1, 1)]
        carreira = self.carreira(1)
        momento = "Momento, contando esta corrida"
        self.assertEqual(self.secoes(numeros[1], carreira)[momento], [
            "Primeira vitória entre as corridas gravadas", "Primeiro pódio entre as corridas gravadas",
            "Primeiros pontos entre as corridas gravadas"])
        self.assertEqual(self.secoes(numeros[2], carreira)[momento], ["2 corridas seguidas vencendo"])

    def test_sprint_nao_conta_como_vitoria(self):
        self.correr(1, 2, sprint=True)
        numero = self.correr(1, 2, tipo=16, sprint=True)
        secoes = self.secoes(numero, self.carreira(1))
        self.assertEqual(secoes["Balanço antes desta corrida"],
                         ["Nesta temporada: 1 sprint, 25 pontos"])
        self.assertNotIn("Momento, contando esta corrida", secoes)

    def test_rivais_e_companheiro(self):
        briga = [(10, "OVTK", {"carro": EU, "ultrapassado": 3}),
                 (12, "OVTK", {"carro": 3, "ultrapassado": EU})]
        self.correr(5, 3, eventos=briga)
        self.correr(5, 5, eventos=briga + [(20, "COLL", {"carro": EU, "outro_carro": 3})])
        secoes = self.secoes(self.correr(5, 7), self.carreira(1))
        self.assertEqual(secoes["Rivais frequentes"],
                         ["Piloto 4: disputas em 2 corridas e toques em 1 corrida"])
        self.assertEqual(secoes["Duelo com o companheiro de equipe"],
                         [f"Terminou à frente de Piloto {COMPANHEIRO + 1} em 2 de 2 corridas"])

    def test_prompt_leva_notas_antigas_e_trajetoria_so_na_mais_recente(self):
        antiga = self.correr(11, 3, nota="O engenheiro\nerrou a estratégia.")
        nova = self.correr(12, 5, nota="Nota de agora.")
        self.carreira(1, trajetoria="Prometeu um pódio.")
        texto = self.prompt(nova)
        self.assertIn("- Corrida em Bahrein: O engenheiro errou a estratégia.", texto)
        self.assertIn("Prometeu um pódio.", texto)
        self.assertNotIn("Nota de agora.", texto)  # as notas atuais vêm da tela
        self.assertNotIn("Prometeu", self.prompt(antiga))
        self.assertNotIn("Memória da carreira", self.prompt(nova, memoria="nao"))

    def test_nota_longa_e_cortada(self):
        self.correr(11, 3, nota="palavra " * 500)
        numero = self.correr(11, 5)
        (_, texto), = memoria.montar(self.banco, numero, self.carreira(1))["notas"]
        self.assertLessEqual(len(texto), memoria.TAMANHO_DA_NOTA + 1)
        self.assertTrue(texto.endswith("palavra…"))


if __name__ == "__main__":
    unittest.main()
