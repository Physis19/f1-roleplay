import tempfile
import unittest
from pathlib import Path

from f1roleplay import banco, resumo, simulador
from f1roleplay.gravador import Gravador

EU = simulador.JOGADOR


class TestResumo(unittest.TestCase):
    def setUp(self):
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.banco = banco.abrir(Path(pasta.name) / "teste.db")
        self.addCleanup(self.banco.close)
        self.gravador = Gravador(self.banco, lambda _: None)

    def receber(self, *pacotes):
        for dados in pacotes:
            self.gravador.receber(dados)
        self.gravador.gravar()

    def corrida_simulada(self):
        self.receber(*simulador.roteiro())
        return resumo.montar(self.banco, 2)

    def corrida_curta(self, lances):
        """Corrida de uma volta com os lances dados: (tempo, função que monta o pacote)."""
        r = simulador._Sessao(70, 15)
        ordem = list(range(20))
        self.receber(r.sessao(), r.participantes(), r.voltas(ordem, 1))
        for r.tempo, montar in lances:
            self.receber(montar(r))
        self.receber(r.classificacao(ordem, ordem, 1))
        return resumo.montar(self.banco, 1)

    def test_resultado(self):
        r = self.corrida_simulada()
        self.assertEqual((r["resultado"]["largada"], r["resultado"]["chegada"]), (5, 2))
        self.assertEqual(r["podio"], ["Piloto 1", "Jogador", "Piloto 2"])
        self.assertEqual([(d["quem"], d["distancia"]) for d in r["diferencas"]],
                         [("vencedor", "1,000 s"), ("atrás", "1,000 s")])
        self.assertEqual(r["volta_mais_rapida"]["piloto"], "Piloto 1")

    def test_fim_de_semana_e_companheiro(self):
        r = self.corrida_simulada()
        self.assertEqual([(s["sessao"], s["posicao"]) for s in r["fim_de_semana"]],
                         [("Classificação curta", 5), ("Corrida", 2)])
        comp = r["companheiro"]
        self.assertEqual((comp["piloto"], comp["terminei_a_frente"]), ("Piloto 19", True))
        self.assertIsNone(comp["distancia"])  # ele abandonou
        self.assertEqual(comp["classificacao"]["minha_posicao"], 5)
        self.assertEqual(r["abandonos"], ["Piloto 19"])

    def test_pneu_muda_depois_do_pit(self):
        voltas = self.corrida_simulada()["voltas"]
        self.assertEqual([v["pneu"] for v in voltas],
                         ["macio", "macio", "macio", "médio", "médio"])
        self.assertEqual([v["volta"] for v in voltas if v["pit"]], [3])

    def test_incidentes_ignoram_flashback_e_acham_o_muro(self):
        r = self.corrida_simulada()
        self.assertEqual(r["incidentes"], [
            {"volta": 3, "rivais": [], "danos": {"asa dianteira direita": (0, 35)}}])
        self.assertEqual(r["consertos"], [
            {"volta": 3, "partes": {"asa dianteira direita": (35, 0)}}])
        self.assertEqual(r["danos_no_fim"], {})

    def test_condicoes(self):
        r = self.corrida_simulada()
        self.assertEqual(r["clima"][-1]["clima"], "chuva fraca")
        self.assertEqual([x["tipo"] for x in r["safety_car"]], ["safety car"])

    def test_trocas_seguidas_viram_uma_disputa(self):
        def passa(carro, ultrapassado):
            return lambda s: s.evento("OVTK", carro=carro, ultrapassado=ultrapassado)
        r = self.corrida_curta([(10, passa(EU, 3)), (12, passa(3, EU)), (20, passa(EU, 3)),
                                (25, passa(1, 2)), (200, passa(3, EU))])
        self.assertEqual([(d["rival"], d["trocas"], d["levei_a_melhor"]) for d in r["disputas"]],
                         [("Piloto 4", 3, True), ("Piloto 4", 1, False)])

    def test_toque_e_dano_juntos_sao_um_incidente(self):
        r = self.corrida_curta([
            (10, lambda s: s.evento("COLL", carro=2, outro_carro=EU)),
            (10.1, lambda s: simulador._danos(s, asa_dianteira_esq=20)),
            (50, lambda s: simulador._danos(s, asa_dianteira_esq=20, assoalho=2))])  # zebra
        self.assertEqual(r["incidentes"], [
            {"volta": 1, "rivais": ["Piloto 3"], "danos": {"asa dianteira esquerda": (0, 20)}}])

    def test_texto(self):
        escrito = resumo.texto(self.corrida_simulada())
        self.assertIn("Largou em P5 e chegou em P2 (3 posições a mais)", escrito)
        self.assertNotIn("None", escrito)

    def test_so_aceita_corrida_com_resultado(self):
        self.corrida_simulada()
        for numero in (1, 99):
            with self.assertRaises(resumo.SemResumo):
                resumo.montar(self.banco, numero)


if __name__ == "__main__":
    unittest.main()
