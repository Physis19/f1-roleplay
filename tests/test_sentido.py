import tempfile
import unittest
from pathlib import Path
from unittest import mock

from f1roleplay import banco, busca, ollama, sentido

CHUNKS = [{"texto": t} for t in ("Ana discorda da equipe.", "A chuva decidiu.", "O pneu acabou.")]
ASSUNTOS = ("discord", "chuva", "pneu")


class TestPorSentido(unittest.TestCase):
    def setUp(self):
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.banco = banco.abrir(Path(pasta.name) / "teste.db")
        self.addCleanup(self.banco.close)
        self.pedidos = []

        def embeddings(textos, _modelo):
            self.pedidos += textos
            return [[1.0 + 9 * (a in t.lower()) for a in ASSUNTOS] for t in textos]
        troca = mock.patch.object(sentido, "_embeddings", embeddings)
        troca.start()
        self.addCleanup(troca.stop)

    def test_ordena_pela_semelhanca(self):
        achados = sentido.por_sentido(self.banco, CHUNKS, "já discordou?", limite=2)
        self.assertEqual([c["texto"] for c in achados][0], CHUNKS[0]["texto"])
        self.assertEqual(len(achados), 2)
        self.assertAlmostEqual(achados[0]["nota"], 1, places=2)
        self.assertGreater(achados[0]["nota"], achados[1]["nota"])

    def test_usa_os_prefixos_do_modelo(self):
        sentido.por_sentido(self.banco, CHUNKS[:1], "chuva?")
        self.assertEqual(self.pedidos, ["search_document: Ana discorda da equipe.", "search_query: chuva?"])

    def test_so_calcula_o_que_e_novo(self):
        sentido.por_sentido(self.banco, CHUNKS[:2], "a")
        self.pedidos.clear()
        sentido.por_sentido(self.banco, CHUNKS, "b")
        self.assertEqual(self.pedidos, ["search_document: O pneu acabou.", "search_query: b"])
        self.pedidos.clear()
        sentido.por_sentido(self.banco, CHUNKS[:1], "c", modelo="outro")
        self.assertEqual(self.pedidos, ["Ana discorda da equipe.", "c"])

    def test_sem_textos_ou_sem_pergunta(self):
        self.assertEqual(sentido.por_sentido(self.banco, [], "a"), [])
        with self.assertRaises(ValueError):
            sentido.por_sentido(self.banco, CHUNKS, " ")

    def test_modo_da_busca(self):
        self.assertEqual(busca.MODOS["sentido"](self.banco, CHUNKS, "pneu")[0]["texto"], CHUNKS[2]["texto"])

    def test_hibrida_soma_as_posicoes(self):
        repetidos = [*CHUNKS, CHUNKS[1]]
        achados = busca.hibrida(self.banco, repetidos, "chuva")
        self.assertEqual(achados[0]["texto"], CHUNKS[1]["texto"])
        self.assertEqual(achados[0]["posicoes"], {"palavras": 1, "sentido": 1})
        self.assertIn(busca.ABRE, achados[0]["marcado"])
        self.assertEqual(len(achados), 3)  # o repetido aparece uma vez
        self.assertEqual(set(achados[1]["posicoes"]), {"sentido"})


class TestSemOllama(unittest.TestCase):
    def test_explica_que_ele_esta_desligado(self):
        with mock.patch.object(ollama, "ENDERECO", "http://127.0.0.1:9"):
            with self.assertRaisesRegex(ollama.SemOllama, "ligado"):
                sentido._embeddings(["a"], sentido.MODELO)


if __name__ == "__main__":
    unittest.main()
