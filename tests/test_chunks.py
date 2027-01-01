import unittest

from f1roleplay import chunks, corridas, simulador, textos
from f1roleplay.gravador import Gravador

from .test_pagina import ComCorrida

MATERIA = """**Rádio Pista**

# Prado surpreende

**Piloto sai de décimo segundo e chega em sexto.**

A largada foi boa.
Muito boa.

---

**A equipe** acertou a estratégia."""

COMPLETA = """*Ana entra na sala.*

**1. Helena Duarte — *Rádio Pista***
**Você esperava esse resultado?**

*Ela ri.*
— Não. Quer saber? Nem perto.

**2. Pietro Sala — *Gazzetta***

**E o Bellini?**

— Ele quebrou.

*O assessor encerra.*

### Resumo da entrevista

Ana foi direta."""

CONVERSA = """Response: Ana chega à zona mista, ainda
de capacete.
Helena Duarte — Rádio Pista: Ana, você esperava
esse resultado?
(Aguardando sua resposta como Ana Prado.)User prompt: Não, nem perto
Response: Ela ri. O próximo se aproxima.Pietro Sala — Gazzetta del Box: E o Bellini?
(Aguardando sua última resposta como Ana Prado para encerrarmos a entrevista.)
User prompt: Ele quebrou
Response: O assessor encerra a coletiva.
Resumo da entrevista
Ana foi direta nas respostas e não quis falar mal
de ninguém.
Depois, saiu rindo."""

COLADA = """Ana chega à zona mista.

Helena Duarte — Rádio Pista:
Ana, você esperava esse resultado?

(Aguardando sua resposta como Ana Prado.)
Não, nem perto

Foi um dia bom

Ela ri. O próximo se aproxima.

Pietro Sala — Gazzetta del Box:
E o Bellini?

(Aguardando sua resposta como Ana Prado.)

Ele quebrou

*A frase *"Ele quebrou"* cala a sala.*

*O assessor chama Rita Melo.*

**Rita Melo — *Volta Rápida*:**
E agora?

*(Aguardando sua última resposta como Ana Prado para encerrarmos a entrevista.)*

Férias

---

### Resumo da entrevista

Ana foi direta.

Depois, saiu rindo."""

REDES = """### 📱 Publicação de Ana Prado

**Ana Prado** `@anaprado`
P6!

Obrigada, equipe.

---

### 💬 Comentários dos Fãs

* **@fa_da_ana**
Que corrida!
* **@corneteiro**
Sorte.
↳ **@fa_da_ana**
@corneteiro Sorte nada."""


class TestDividir(unittest.TestCase):
    def test_materia_por_paragrafo_com_a_abertura_junta(self):
        self.assertEqual(chunks.dividir("materia", MATERIA), [
            ("Matéria", "Rádio Pista\nPrado surpreende\nPiloto sai de décimo segundo e chega em sexto."),
            ("Matéria", "A largada foi boa.\nMuito boa."),
            ("Matéria", "A equipe acertou a estratégia.")])

    def test_entrevista_completa_junta_pergunta_e_resposta(self):
        primeira, segunda, resumo = chunks.dividir("entrevista", COMPLETA)
        self.assertEqual(primeira, ("Entrevista", "Ana entra na sala.\n1. Helena Duarte — Rádio Pista\n"
                                    "Você esperava esse resultado?\nEla ri.\n— Não. Quer saber? Nem perto."))
        self.assertEqual(segunda, ("Entrevista", "2. Pietro Sala — Gazzetta\nE o Bellini?\n— Ele quebrou.\n"
                                   "O assessor encerra."))
        self.assertEqual(resumo, (chunks.RESUMO, "Ana foi direta."))

    def test_conversa_exportada_vira_uma_troca_por_chunk(self):
        self.assertEqual(chunks.dividir("entrevista", CONVERSA, "Ana Prado"), [
            ("Entrevista", "Ana chega à zona mista, ainda de capacete.\n"
             "Helena Duarte — Rádio Pista: Ana, você esperava esse resultado?\n"
             "Ana Prado: Não, nem perto\nEla ri. O próximo se aproxima."),
            ("Entrevista", "Pietro Sala — Gazzetta del Box: E o Bellini?\nAna Prado: Ele quebrou\n"
             "O assessor encerra a coletiva."),
            (chunks.RESUMO, "Ana foi direta nas respostas e não quis falar mal de ninguém."),
            (chunks.RESUMO, "Depois, saiu rindo.")])

    def test_conversa_colada_do_chat_nao_diz_quem_fala(self):
        self.assertEqual(chunks.dividir("entrevista", COLADA, "Ana Prado"), [
            ("Entrevista", "Ana chega à zona mista.\nHelena Duarte — Rádio Pista: Ana, você esperava esse resultado?\n"
             "Ana Prado: Não, nem perto Foi um dia bom\nEla ri. O próximo se aproxima."),
            ("Entrevista", "Pietro Sala — Gazzetta del Box: E o Bellini?\nAna Prado: Ele quebrou\n"
             "A frase \"Ele quebrou\" cala a sala. O assessor chama Rita Melo."),
            ("Entrevista", "Rita Melo — Volta Rápida: E agora?\nAna Prado: Férias"),
            (chunks.RESUMO, "Ana foi direta."), (chunks.RESUMO, "Depois, saiu rindo.")])

    def test_separa_a_reacao_do_essencial(self):
        for texto, resposta, reacao in ((COMPLETA, "— Ele quebrou.", "encerra."), (CONVERSA, "Ana Prado: Ele quebrou", "coletiva.")):
            _, (_, inteiro, essencial), *_ = chunks._dividir("entrevista", texto, "Ana Prado")
            self.assertTrue(essencial.endswith(resposta), essencial)
            self.assertTrue(inteiro.startswith(essencial) and inteiro.endswith(reacao), inteiro)
        primeira, *_ = chunks._dividir("entrevista", COMPLETA, "")
        self.assertIn("Ela ri.", primeira[2])  # antes da resposta, a cena fica

    def test_so_o_resumo_dispensa_a_cena_final(self):
        texto = "*O assessor encerra.*\n\n---\n\n### Resumo da entrevista\n\nAna foi direta."
        self.assertEqual(chunks.dividir("entrevista", texto), [(chunks.RESUMO, "Ana foi direta.")])

    def test_redes_deixa_a_replica_com_o_comentario(self):
        self.assertEqual(chunks.dividir("redes", REDES), [
            ("Publicação de Ana Prado", "Ana Prado @anaprado\nP6!\nObrigada, equipe."),
            ("Comentários dos Fãs", "@fa_da_ana\nQue corrida!"),
            ("Comentários dos Fãs", "@corneteiro\nSorte.\n↳ @fa_da_ana\n@corneteiro Sorte nada.")])

    def test_texto_sem_formato_conhecido_nao_se_perde(self):
        for formato in ("materia", "entrevista", "redes"):
            self.assertEqual([c for _, c in chunks.dividir(formato, "Um texto solto.")], ["Um texto solto."])

    def test_corta_entre_frases_o_que_e_grande_demais(self):
        frase = "Uma frase qualquer. "
        partes = [c for _, c in chunks.dividir("materia", frase * 200)]
        self.assertGreater(len(partes), 1)
        self.assertTrue(all(len(c) <= chunks.TAMANHO_MAXIMO and c.endswith(".") for c in partes))
        self.assertEqual(" ".join(partes), (frase * 200).strip())


class TestTodos(ComCorrida):
    def test_cada_chunk_diz_de_que_corrida_fala(self):
        self.assertEqual(chunks.listar(self.banco), "Nenhum texto guardado.")
        uid = self.banco.execute("SELECT uid FROM sessoes WHERE id=2").fetchone()["uid"]
        textos.guardar(self.banco, uid, "materia", MATERIA)
        achados = chunks.todos(self.banco)
        self.assertEqual([c["corrida"] for c in achados], [2, 2, 2])
        self.assertTrue(achados[1]["texto"].startswith(f"{achados[1]['onde']} | Matéria\n\nA largada"))
        self.assertIn("A largada", chunks.listar(self.banco, 2))
        self.assertIn("nessa corrida", chunks.listar(self.banco, 99))

    def test_corrida_retomada_usa_o_numero_da_lista(self):
        uid = self.banco.execute("SELECT uid FROM sessoes WHERE id=2").fetchone()["uid"]
        textos.guardar(self.banco, uid, "materia", MATERIA)
        r = simulador._Sessao(99, 15)
        r.tempo = 210.0
        ordem = list(range(20))
        gravador = Gravador(self.banco, lambda _: None)
        for dados in (r.sessao(), r.participantes(), r.voltas(ordem, 3), r.classificacao(ordem, ordem, 5)):
            gravador.receber(dados)
        gravador.gravar()
        corrida, = corridas.terminadas(self.banco)
        self.assertNotEqual(corrida["id"], 2)
        self.assertEqual({c["corrida"] for c in chunks.todos(self.banco)}, {corrida["id"]})


class TestNomeDoPilotoEmNegrito(unittest.TestCase):
    """A LLM às vezes escreve "**Ana Prado:**" na resposta, em vez do travessão."""

    def dividir(self, gesto="*Ela ri.*\n\n", quem="**Ana Prado:**", outro="**Pietro Sala (Gazzetta – Itália):**"):
        texto = (f"Ana chega.\n\n**Helena Duarte (Rádio Pista – Brasil):** E o carro?\n\n{gesto}{quem} Foi bem.\n\n"
                 f"{outro} E o Bellini?\n\n{gesto}{quem} Ele quebrou.\n\n*Ana acena.*")
        return [c for _, c in chunks.dividir("entrevista", texto, "Ana Prado")]

    def test_a_resposta_fica_com_a_pergunta(self):
        for gesto in ("*Ela ri.*\n\n", ""):
            for quem in ("**Ana Prado:**", "**Ana Prado**:", "**Prado:**", "**Ana Prado (Williams):**"):
                with self.subTest(gesto=gesto, quem=quem):
                    primeira, segunda = self.dividir(gesto, quem)
                    self.assertIn("E o carro?", primeira)
                    self.assertIn("Foi bem.", primeira)
                    self.assertNotIn("Bellini", primeira)
                    self.assertIn("E o Bellini?", segunda)
                    self.assertIn("Ele quebrou.", segunda)

    def test_jornalista_xara_continua_sendo_pergunta(self):
        self.assertEqual(len(self.dividir(outro="**Ana — Gazzetta:**")), 2)


class TestFormatoPedidoNoPrompt(unittest.TestCase):
    """Uma entrevista escrita como prompts.py pede precisa ser dividida certo."""

    def test_completa(self):
        texto = ("Ana chega.\n\n**Helena Duarte — Rádio Pista:** E o carro?\n\n*Ela ri.*\n\n— Foi bem.\n\n"
                 "**Pietro Sala — Gazzetta:** E o Bellini?\n\n— Ele quebrou.")
        primeira, segunda = (c for _, c in chunks.dividir("entrevista", texto, "Ana Prado"))
        self.assertTrue(primeira.endswith("— Foi bem."))
        self.assertTrue(segunda.startswith("Pietro Sala"))

    def test_por_perguntas(self):
        """A mensagem final, com a entrevista inteira."""
        texto = ("Ana chega.\n\n**Helena Duarte — Rádio Pista:** E o carro?\n\n— foi bem\n\ngostei dele\n\n"
                 "*Ela ri.*\n\n**Pietro Sala — Gazzetta:** E o Bellini?\n\n— ele quebrou\n\n"
                 "*Fim.*\n\n### Resumo da entrevista\n\nAna foi direta.")
        partes = chunks.dividir("entrevista", texto, "Ana Prado")
        self.assertEqual([p for p, _ in partes], [chunks.ENTREVISTA, chunks.ENTREVISTA, chunks.RESUMO])
        self.assertIn("— foi bem\ngostei dele", partes[0][1])
        self.assertIn("— ele quebrou", partes[1][1])


if __name__ == "__main__":
    unittest.main()
