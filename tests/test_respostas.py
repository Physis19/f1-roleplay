import json
import unittest
from unittest import mock

from f1roleplay import busca, chunks, ollama, respostas, sentido

from .test_lembrancas import ENTREVISTA, ComTextos
from .test_pagina import ComPagina

MATERIA = "Ana venceu na chuva.\n\nO pneu acabou.\n\nA equipe errou o box."


class TestResponder(ComPagina):
    def setUp(self):
        super().setUp()
        self.pedidos = []
        self.resposta = "Você venceu na chuva [1]."

        def pedir(caminho, corpo, _para_que, limite=0):
            self.pedidos.append((caminho, corpo))
            if caminho == "embed":
                return {"embeddings": [[1.0, 2.0] for _ in corpo["input"]]}
            return {"message": {"content": self.resposta}}
        troca = mock.patch.object(ollama, "pedir", pedir)
        troca.start()
        self.addCleanup(troca.stop)

    def perguntar(self, **outros):
        return json.loads(self.pedir("/api/resposta", {
            "pergunta": "quem venceu na chuva?", "formato": "", "carreira": None, **outros}))

    def test_o_modelo_recebe_os_trechos_que_a_pagina_mostra(self):
        self.pedir("/api/corridas/2/textos", {"formato": "materia", "texto": MATERIA})
        saida = self.perguntar()
        self.assertEqual((saida["resposta"], saida["citados"]), (self.resposta, [1]))
        regras, conversa = [m["content"] for m in self.pedidos[-1][1]["messages"]]
        self.assertEqual(saida["prompt"], f"{regras}\n\n{conversa}")
        for i, trecho in enumerate(saida["trechos"], 1):
            self.assertIn(f"[{i}] {trecho['texto']}", conversa)
        self.assertNotIn(busca.ABRE, conversa)
        self.assertTrue(conversa.endswith("Pergunta: quem venceu na chuva?"))

    def test_sem_textos_nao_chama_o_modelo(self):
        self.assertEqual(self.perguntar(),
                         {"resposta": respostas.NAO_ACHOU, "citados": [], "trechos": [], "onde": "", "prompt": ""})
        self.assertEqual(self.pedidos, [])

    def test_recusa_pergunta_vazia(self):
        self.pedir("/api/corridas/2/textos", {"formato": "materia", "texto": MATERIA})
        self.assertEqual(self.erro("/api/resposta", {"pergunta": " ", "carreira": None}), 400)

    def test_so_marca_trechos_que_existem(self):
        self.assertEqual(respostas._citados("Sim [2, 1]. Não [7] [0] [2].", 3), [1, 2])


class TestCorridaCitada(ComTextos):
    def setUp(self):
        super().setUp()
        self.primeira, self.segunda = self.correr(3, 5), self.correr(4, 7)  # Mônaco e Silverstone
        self.numero = self.carreira(1)
        self.guardar(self.primeira,
                     "Ana venceu.\n\nO box errou.\n\nChoveu.\n\nA briga foi longa.", "materia")
        self.guardar(self.primeira, ENTREVISTA)
        self.guardar(self.segunda, "Outra briga.", "materia")

        def embeddings(textos, _modelo):
            return [[1.0, 2.0] for _ in textos]
        for troca in (mock.patch.object(sentido, "_embeddings", embeddings),
                      mock.patch.object(ollama, "pedir", return_value={"message": {"content": "Sim [1]."}})):
            troca.start()
            self.addCleanup(troca.stop)

    def perguntar(self, pergunta):
        return respostas.responder(self.banco, self.numero, pergunta)

    def de_onde(self, pergunta):
        return {c["corrida"] for c in self.perguntar(pergunta)["trechos"]}

    def test_procura_so_na_pista_citada(self):
        self.assertEqual(self.de_onde("Como foi a briga em monaco?"), {self.primeira})
        self.assertEqual(self.perguntar("Como foi a briga em Mônaco?")["onde"], "Mônaco")
        self.assertIn("Mônaco", ollama.pedir.call_args[0][1]["messages"][1]["content"].rsplit("Pergunta:")[1])

    def test_ultima_corrida(self):
        self.assertEqual(self.de_onde("Como foi a briga na última corrida?"), {self.segunda})
        self.assertEqual(self.de_onde("Como foi a briga na corrida passada?"), {self.segunda})
        self.assertEqual(self.de_onde("E a briga na última corrida em Mônaco?"), {self.primeira})
        # Não é a última de todas: procura na carreira inteira.
        self.assertEqual(self.perguntar("Qual foi a última corrida que venci?")["onde"], "")

    def test_sem_textos_responde_com_os_fatos(self):
        bahrein = self.correr(5, 3)
        for pergunta in ("Como foi a última corrida?", "Como foi no Bahrein?"):
            fatos, = self.perguntar(pergunta)["trechos"]
            self.assertEqual((fatos["corrida"], fatos["parte"]), (bahrein, respostas.FATOS))
            self.assertIn("chegou em P5", fatos["texto"])
        ollama.pedir.reset_mock()
        self.assertIn("Não há textos guardados de Bahrein", self.perguntar("O que eu disse no Bahrein?")["resposta"])
        ollama.pedir.assert_not_called()

    def test_pista_fora_da_carreira_procura_em_tudo(self):
        self.assertEqual(self.perguntar("Como foi a briga em Monza?")["onde"], "")

    def test_uma_corrida_leva_fatos_e_todas_as_entrevistas(self):
        trechos = self.perguntar("Como foi a briga em Mônaco?")["trechos"]
        self.assertEqual([c["parte"] for c in trechos],
                         [respostas.FATOS, chunks.ENTREVISTA, chunks.ENTREVISTA] + ["Matéria"] * respostas.DO_RESTO)
        self.assertNotIn("Volta a volta", trechos[0]["texto"])

    def test_varias_corridas_levam_os_fatos_e_os_melhores_trechos(self):
        trechos = self.perguntar("Fui melhor em Mônaco ou em Silverstone?")["trechos"]
        self.assertEqual([c["corrida"] for c in trechos[:2]], [self.primeira, self.segunda])
        self.assertEqual(len(trechos), 2 + respostas.DO_RESTO)

    def test_com_formato_so_vai_o_formato(self):
        saida = respostas.responder(self.banco, self.numero, "Como foi a briga em Mônaco?", "materia")
        self.assertEqual({c["formato"] for c in saida["trechos"]}, {"materia"})


if __name__ == "__main__":
    unittest.main()
