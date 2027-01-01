import unittest

from f1roleplay import busca

CHUNKS = [{"texto": t} for t in (
    "Monte Cinza | Entrevista\n\nAna Prado: Eu discordo da estratégia da equipe.",
    "Monte Cinza | Matéria\n\nA equipe acertou, e a equipe comemorou.",
    "Porto Velino | Entrevista\n\nAna Prado: O pneu acabou, a equipe viu.",
)]


class TestPorPalavras(unittest.TestCase):
    def achar(self, pergunta, **opcoes):
        return [CHUNKS.index({"texto": c["texto"]}) for c in busca.por_palavras(CHUNKS, pergunta, **opcoes)]

    def test_a_palavra_rara_vale_mais(self):
        self.assertEqual(self.achar("equipe e pneu")[0], 2)
        self.assertEqual(self.achar("equipe", limite=1), [1])

    def test_ignora_acento_maiuscula_e_palavras_vazias(self):
        self.assertEqual(self.achar("ESTRATEGIA"), [0])
        self.assertEqual(self.achar("o que é o pneu?"), [2])

    def test_so_acha_a_palavra_exata(self):
        self.assertEqual(self.achar("discordou"), [])

    def test_o_contexto_tambem_conta(self):
        self.assertEqual(self.achar("Velino"), [2])

    def test_marca_o_que_encontrou(self):
        achado, = busca.por_palavras(CHUNKS, "pneu")
        self.assertIn(f"O {busca.ABRE}pneu{busca.FECHA} acabou", achado["marcado"])

    def test_pontuacao_nao_vira_comando_da_busca(self):
        self.assertEqual(self.achar('"pneu" AND (NOT* -texto:'), [2])
        for vazia in ("", " ?! "):
            with self.assertRaises(ValueError):
                busca.por_palavras(CHUNKS, vazia)


if __name__ == "__main__":
    unittest.main()
