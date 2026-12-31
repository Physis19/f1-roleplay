import unittest
from unittest import mock

from f1roleplay import chunks, corridas, lembrancas, ollama, pagina, sentido, textos

from .test_memoria import ComCarreira

ENTREVISTA = """**1. Helena Duarte — *Rádio Pista***
**Você fechou a porta para o Verstappen?**

— Foi dentro das regras.

**2. Pietro Sala — *Gazzetta***
**E a estratégia da equipe?**

— Eu discordei da parada.

### Resumo da entrevista

Ana não se arrepende da briga com o Verstappen."""


class ComTextos(ComCarreira):
    def guardar(self, numero, texto, formato="entrevista"):
        textos.guardar(self.banco, corridas.buscar(self.banco, numero)["uid"], formato, texto)


class TestLembrancas(ComTextos):
    def setUp(self):
        super().setUp()
        troca = mock.patch.object(sentido, "_embeddings", side_effect=ollama.SemOllama("Ollama desligado."))
        troca.start()
        self.addCleanup(troca.stop)

    def tres_corridas(self):
        antes, meio, depois = self.correr(3, 3), self.correr(4, 5), self.correr(5, 7)
        carreira = self.carreira(1)
        self.guardar(antes, ENTREVISTA)
        self.guardar(meio, "Sobre Verstappen, nesta corrida.", "materia")
        self.guardar(depois, "Verstappen, no futuro.", "materia")
        return meio, lembrancas.anteriores(self.banco, meio, carreira)

    def pedir(self, numero, **corpo):
        return pagina.gerar_prompt(self.banco, {"formato": "entrevista", **corpo}, numero)

    def test_so_o_que_veio_antes(self):
        meio, lista = self.tres_corridas()
        self.assertEqual(len(lista), 3)
        self.assertNotIn(meio, {c["corrida"] for c in lista})
        self.assertFalse(any("futuro" in c["texto"] for c in lista))

    def test_corrida_refeita_nao_conta(self):
        with mock.patch.object(corridas, "na_carreira", return_value=(
                [{"numero": 1, "refeita": True}, {"numero": 2, "refeita": False}], 1)):
            self.guardar(self.correr(3, 3), ENTREVISTA)
            self.assertEqual(lembrancas.anteriores(self.banco, 2, 1), [])

    def test_pilotos_citados_nas_notas_e_em_entrevistas(self):
        _, lista = self.tres_corridas()
        self.assertEqual(lembrancas.pilotos(lista, "Briguei com o VERSTAPPEN e o Norris"), ["Verstappen"])
        self.assertEqual(lembrancas.pilotos(lista, "Verstappenista"), [])

    def test_busca_por_piloto_dispensa_o_resumo_repetido(self):
        _, lista = self.tres_corridas()
        achado, = lembrancas.buscar(self.banco, lista, "", "Verstappen", "Passei o Verstappen.\nChoveu.")["trechos"]
        self.assertEqual(achado["parte"], chunks.ENTREVISTA)
        self.assertIn("dentro das regras", achado["texto"])

    def test_o_resumo_vale_sem_a_entrevista(self):
        antes, depois = self.correr(3, 3), self.correr(4, 5)
        carreira = self.carreira(1)
        self.guardar(antes, "### Resumo da entrevista\n\nAna falou do Verstappen.")
        lista = lembrancas.anteriores(self.banco, depois, carreira)
        self.assertEqual(lembrancas.pilotos(lista, "Verstappen"), ["Verstappen"])

    def test_sem_ollama_busca_por_palavras_e_avisa(self):
        meio, _ = self.tres_corridas()
        resposta = pagina.buscar_lembrancas(self.banco, {"pergunta": "estratégia"}, meio)
        self.assertIn("discordei", resposta["trechos"][0]["texto"])
        self.assertIn("só por palavras", resposta["aviso"])

    def test_so_o_escolhido_entra_no_prompt(self):
        meio, lista = self.tres_corridas()
        sem = self.pedir(meio, notas="Verstappen")
        self.assertTrue(sem["tem_textos"])
        self.assertEqual((sem["pilotos"], sem["trechos"]), (["Verstappen"], []))
        self.assertNotIn("O que já foi dito", sem["prompt"])
        com = self.pedir(meio, trechos=[lista[1]["id"], "não existe mais"])
        self.assertEqual([t["id"] for t in com["trechos"]], [lista[1]["id"]])
        self.assertIn("## O que já foi dito\n### ", com["prompt"])
        self.assertIn("— Eu discordei da parada.", com["prompt"])
        self.assertNotIn("dentro das regras", com["prompt"])

    def test_sem_memoria_nao_leva_trechos(self):
        meio, lista = self.tres_corridas()
        resposta = self.pedir(meio, trechos=[lista[0]["id"]], memoria="nao")
        self.assertFalse(resposta["tem_textos"])
        self.assertNotIn("O que já foi dito", resposta["prompt"])

    def test_recusa_pedidos_errados(self):
        meio, _ = self.tres_corridas()
        for errado in ("a", [1], ["a"] * 6):
            with self.assertRaises(ValueError):
                self.pedir(meio, trechos=errado)
        with self.assertRaises(ValueError):
            pagina.buscar_lembrancas(self.banco, {"pergunta": " "}, meio)
        fora = self.correr(3, 3, temporada=9)
        with self.assertRaises(ValueError):
            pagina.buscar_lembrancas(self.banco, {"pergunta": "a"}, fora)


if __name__ == "__main__":
    unittest.main()
