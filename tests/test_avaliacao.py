import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from f1roleplay import avaliacao, sentido, textos

from .test_pagina import ComCorrida

LISTA = [{"texto": "Ana discorda\nda equipe."}, {"texto": "A equipe venceu."}]


def pergunta(texto, *certos):
    return {"tipo": "teste", "pergunta": texto, "certos": list(certos)}


class TestMedir(unittest.TestCase):
    def test_posicao_do_primeiro_certo(self):
        perguntas = [pergunta("a", "discorda da equipe"), pergunta("b", "venceu", "discorda"), pergunta("c")]
        medidas = avaliacao.medir(LISTA, perguntas, lambda lista, _: lista[::-1])
        self.assertEqual([posicao for _, posicao in medidas], [2, 1])
        self.assertEqual(avaliacao.medir(LISTA, perguntas[:1], lambda *_: [])[0][1], None)

    def test_avisa_quando_a_frase_nao_existe(self):
        with self.assertRaisesRegex(ValueError, "perdeu"):
            avaliacao.medir(LISTA, [pergunta("a", "perdeu")], lambda lista, _: lista)


class TestRelatorio(ComCorrida):
    def test_conta_por_tipo_e_separa_as_sem_resposta(self):
        uid = self.banco.execute("SELECT uid FROM sessoes WHERE id=2").fetchone()["uid"]
        textos.guardar(self.banco, uid, "materia", "A chuva decidiu.\n\nO pneu acabou.")
        with tempfile.TemporaryDirectory() as pasta:
            arquivo = Path(pasta) / "perguntas.json"
            arquivo.write_text(json.dumps([pergunta("Teve chuva?", "chuva decidiu"), pergunta("desgaste", "pneu acabou"),
                                           pergunta("Qual o salário?")]), encoding="utf-8")
            with mock.patch.object(sentido, "ENDERECO", "http://127.0.0.1:9"):
                texto = avaliacao.relatorio(self.banco, arquivo)
            self.assertIn("Sem \"sentido\"", texto)
            self.assertRegex(texto, r"  1  Teve chuva\?")
            self.assertRegex(texto, r"  -  desgaste")
            self.assertRegex(texto, r"todas +palavras +1/2")
            self.assertRegex(texto, r"    -  Qual o salário")
            arquivo.write_text('[{"pergunta": "a"}]')
            with self.assertRaises(ValueError):
                avaliacao.relatorio(self.banco, arquivo)


if __name__ == "__main__":
    unittest.main()
