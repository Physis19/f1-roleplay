import tempfile
import unittest
from pathlib import Path

from f1roleplay import banco, pacotes as p, prompts, resumo, simulador
from f1roleplay.gravador import Gravador

EU = simulador.JOGADOR
ASA_ESQ, ASA_DIR = "asa dianteira esquerda", "asa dianteira direita"


def toque(carro, outro):
    return lambda s: s.evento("COLL", carro=carro, outro_carro=outro)


def danos(por_carro):
    """Os danos de todos os carros: quem não está em `por_carro` vem sem nenhum."""
    return lambda s: s._pacote(p.DANOS, b"".join(
        p.DANO_CARRO.montar(**por_carro.get(i, {})) for i in range(simulador.CARROS)))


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
            {"volta": 3, "rivais": [], "danos": {"asa dianteira direita": (0, 35)}, "danos_dos_rivais": []}])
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
            {"volta": 1, "rivais": ["Piloto 3"], "danos": {"asa dianteira esquerda": (0, 20)},
             "danos_dos_rivais": [{"piloto": "Piloto 3", "danos": {}, "tambem_tocou": []}]}])

    def dos_rivais(self, lances):
        """[(piloto, danos, outros carros em que tocou)] de cada incidente."""
        return [[tuple(rival.values()) for rival in i["danos_dos_rivais"]]
                for i in self.corrida_curta(lances)["incidentes"]]

    def test_dano_do_rival_nao_e_o_do_jogador(self):
        r = self.corrida_curta([(10, toque(EU, 2)), (10.3, danos({2: {"asa_dianteira_dir": 100}}))])
        self.assertEqual(r["incidentes"], [
            {"volta": 1, "rivais": ["Piloto 3"], "danos": {},
             "danos_dos_rivais": [{"piloto": "Piloto 3", "danos": {ASA_DIR: (0, 100)}, "tambem_tocou": []}]}])
        self.assertIn("Volta 1: Toque com Piloto 3. Carro de Jogador: sem dano nesse toque. "
                      "Carro de Piloto 3: asa dianteira direita 0% → 100%", resumo.texto(r))
        self.assertEqual((r["consertos"], r["danos_no_fim"]), ([], {}))

    def test_dano_que_o_rival_ja_tinha(self):
        antes, depois = {2: {"asa_dianteira_esq": 20}}, {2: {"asa_dianteira_esq": 80}}
        r = self.corrida_curta([(5, danos(antes)), (10, toque(EU, 2)), (30, toque(EU, 2)), (30.3, danos(depois))])
        primeiro, segundo = (i["danos_dos_rivais"][0]["danos"] for i in r["incidentes"])
        self.assertEqual((primeiro, segundo), ({}, {ASA_ESQ: (20, 80)}))
        frases = dict(resumo.secoes(r, True))["Incidentes"]
        self.assertEqual(frases[0], "Volta 1: Toque com Piloto 3. Nenhum dos carros teve dano nesse toque")
        self.assertIn("asa dianteira esquerda (dano muito grave; antes, dano moderado)", frases[1])

    def test_dano_do_rival_muito_depois_nao_e_do_toque(self):
        self.assertEqual(self.dos_rivais([(10, toque(EU, 2)), (13, danos({2: {"assoalho": 30}}))]),
                         [[("Piloto 3", {}, [])]])

    def test_toque_com_varios_carros(self):
        self.assertEqual(self.dos_rivais([
            (10, toque(EU, 2)), (10.2, danos({2: {"asa_dianteira_esq": 10}})), (10.5, toque(4, EU)),
            (10.8, danos({2: {"asa_dianteira_esq": 25}, 4: {"asa_dianteira_dir": 50}, 7: {"assoalho": 90}}))]),
            [[("Piloto 3", {ASA_ESQ: (0, 25)}, []), ("Piloto 5", {ASA_DIR: (0, 50)}, [])]])

    def test_rival_que_tambem_toca_em_outro_tem_causa_incerta(self):
        for outro in (9.5, 10.5):  # antes ou depois do toque com o jogador
            with self.subTest(outro=outro):
                self.setUp()
                lances = sorted([(10, toque(EU, 2)), (outro, toque(2, 6))], key=lambda l: l[0])
                r = self.corrida_curta([*lances, (10.8, danos({2: {"asa_dianteira_esq": 10}}))])
                self.assertEqual(r["incidentes"][0]["danos_dos_rivais"],
                                 [{"piloto": "Piloto 3", "danos": {ASA_ESQ: (0, 10)}, "tambem_tocou": ["Piloto 7"]}])
                self.assertIn("causa incerta: Piloto 3 também tocou em Piloto 7", resumo.texto(r))
                self.assertIn("não afirme qual dos toques", prompts.montar(r, opcoes={"formato": "materia"}))

    def test_outro_toque_depois_do_dano_nao_e_a_causa(self):
        self.assertEqual(self.dos_rivais([
            (10, toque(EU, 2)), (10.3, danos({2: {"asa_dianteira_esq": 10}})), (10.9, toque(2, 6))]),
            [[("Piloto 3", {ASA_ESQ: (0, 10)}, [])]])

    def test_flashback_desfaz_o_dano_do_rival(self):
        quebrada = danos({2: {"asa_dianteira_esq": 90}})
        self.assertEqual(self.dos_rivais([
            (1, danos({})), (10, toque(EU, 2)), (10.3, quebrada), (12, lambda s: s.evento("FLBK", tempo=8.0)),
            (8.1, danos({})), (10, toque(EU, 2)), (10.3, danos({2: {"asa_dianteira_esq": 12}}))]),
            [[("Piloto 3", {ASA_ESQ: (0, 12)}, [])]])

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
