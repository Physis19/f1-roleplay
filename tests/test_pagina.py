import json
import re
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest import mock

from f1roleplay import banco, ollama, pacotes as p, prompts, resumo, simulador
from f1roleplay.carreiras import TABELAS_DA_SESSAO
from f1roleplay.gravador import Gravador
from f1roleplay.pagina import Servidor


class ComCorrida(unittest.TestCase):
    def setUp(self):
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.caminho = Path(pasta.name) / "teste.db"
        self.banco = banco.abrir(self.caminho)
        self.addCleanup(self.banco.close)
        gravador = Gravador(self.banco, lambda _: None)
        for dados in simulador.roteiro():
            gravador.receber(dados)
        gravador.gravar()


class TestPrompts(ComCorrida):
    def montar(self, notas="", perfil=None, **opcoes):
        self.fatos = resumo.montar(self.banco, 2)
        return prompts.montar(self.fatos, notas, perfil, {"formato": "materia", **opcoes})

    def test_perfil_e_opcional(self):
        texto = self.montar()
        self.assertNotIn("## Piloto", texto)
        self.assertNotIn("## Notas", texto)
        self.assertIn("Fale de Jogador sempre em terceira pessoa", texto)

    def test_nome_do_perfil_substitui_o_do_jogo(self):
        texto = self.montar(perfil={"nome": "Ana Prado", "historia": " "})
        self.assertNotIn("Jogador", texto)
        self.assertIn("Pódio: Piloto 1, Ana Prado, Piloto 2", texto)
        self.assertNotIn("História", texto)

    def test_perfil_nao_vale_fora_da_carreira(self):
        fatos = {**resumo.montar(self.banco, 2), "carreira": False}
        self.assertNotIn("Ana", prompts.montar(fatos, "", {"nome": "Ana"}, {"formato": "redes"}))

    def test_veiculo(self):
        self.assertIn("inventado por você", self.montar())
        self.assertIn("\"Gazeta do Paddock\"", self.montar(veiculo="Gazeta do Paddock"))

    def test_entrevista_e_idioma(self):
        self.assertIn("espere minha resposta", self.montar(formato="entrevista", idioma="en"))
        completa = self.montar(formato="entrevista", entrevista="completa", idioma="en")
        self.assertIn("entrevista completa", completa)
        self.assertIn("**Nome Sobrenome — Veículo:**", completa)
        self.assertIn("a entrevista inteira em uma só mensagem", self.montar(formato="entrevista"))
        self.assertIn("Escreva em inglês.", completa)

    def test_danos_vao_em_palavras(self):
        texto = self.montar()
        self.assertIn("asa dianteira direita (dano moderado)", texto)
        self.assertIn("Jogador consertou asa dianteira direita", texto)
        self.assertNotIn("%", texto)
        self.assertNotIn("causa incerta", texto)

    def test_so_corrida_encurtada_pede_para_ignorar_a_duracao(self):
        self.assertIn("encurtada", self.montar())
        self.assertNotIn("encurtada", prompts.montar({**self.fatos, "encurtada": False},
                                                     opcoes={"formato": "materia"}))

    def test_contato_so_com_incidente(self):
        self.assertIn("Só descreva contato", self.montar())

    def test_motivo_do_grid(self):
        self.assertNotIn("motivo da posição de largada", self.montar())
        self.assertNotIn("resultado da sprint", self.montar())
        self.banco.execute("DELETE FROM pacotes WHERE uid=(SELECT uid FROM sessoes WHERE id=1)")
        self.assertIn("motivo da posição de largada", self.montar())
        sprint = {"sessao": "Sprint", "gravada": False, "pulada": False}
        fatos = {**self.fatos, "fim_de_semana": [sprint, *self.fatos["fim_de_semana"]]}
        materia = {"formato": "materia"}
        self.assertIn("resultado da sprint", prompts.montar(fatos, opcoes=materia))
        self.assertNotIn("resultado da sprint",
                         prompts.montar({**fatos, "sessao": "Sprint"}, opcoes=materia))

    def test_tratamento(self):
        self.assertIn("evite palavras que marquem gênero", self.montar())
        texto = self.montar(perfil={"tratamento": "feminino"})
        self.assertIn("Trate Jogador no feminino", texto)
        self.assertNotIn("evite palavras", texto)

    def test_formato_desconhecido(self):
        with self.assertRaises(ValueError):
            self.montar(formato="poema")


class ComPagina(ComCorrida):
    def setUp(self):
        super().setUp()
        self.servidor = Servidor(self.caminho, porta=0)
        self.addCleanup(self.servidor.server_close)
        threading.Thread(target=self.servidor.serve_forever, daemon=True).start()
        self.addCleanup(self.servidor.shutdown)

    def pedir(self, caminho, corpo=None, **cabecalhos):
        pedido = urllib.request.Request(
            f"http://127.0.0.1:{self.servidor.server_address[1]}{caminho}",
            None if corpo is None else json.dumps(corpo).encode(),
            {"Content-Type": "application/json", **cabecalhos})
        with urllib.request.urlopen(pedido) as resposta:
            return resposta.read().decode()

    def erro(self, *args, **cabecalhos):
        with self.assertRaises(urllib.error.HTTPError) as contexto:
            self.pedir(*args, **cabecalhos)
        contexto.exception.close()
        return contexto.exception.code


class TestPagina(ComPagina):
    def test_abre_a_pagina_e_lista_so_corridas(self):
        self.assertIn("F1 Roleplay", self.pedir("/"))
        corridas = json.loads(self.pedir("/api/corridas"))
        self.assertEqual([(c["id"], c["largada"], c["chegada"]) for c in corridas], [(2, 5, 2)])

    def test_serve_so_os_arquivos_compilados(self):
        for nome in re.findall(r'(?:src|href)="/([^"]+)"', self.pedir("/")):
            self.assertTrue(self.pedir("/" + nome))
        for caminho in ("/pagina.py", "/../pagina.py", "/estatico/pagina.js", "/%2e%2e/pagina.py"):
            self.assertEqual(self.erro(caminho), 404)

    def test_corrida_traz_as_voltas(self):
        corrida = json.loads(self.pedir("/api/corridas/2"))
        self.assertTrue(corrida["terminou"])
        self.assertEqual([v["volta"] for v in corrida["voltas"]], [1, 2, 3, 4, 5])

    def test_painel_de_carreira_so_gravada(self):
        temporada, = json.loads(self.pedir(f"/api/carreiras/{self.criar()}/painel"))["temporadas"]
        self.assertEqual((temporada["numero"], temporada["etapas"], temporada["campeonato"]), (None, None, []))
        self.assertEqual([(c["id"], c["largada"], c["chegada"]) for c in temporada["corridas"]], [(2, 5, 2)])
        self.assertEqual(self.erro("/api/carreiras/99/painel"), 404)

    def test_notas_continuam_depois_de_retomar_a_corrida(self):
        self.pedir("/api/corridas/2/notas", {"texto": "O engenheiro errou."})
        r = simulador._Sessao(99, 15)
        r.tempo = 210.0
        ordem = list(range(20))
        gravador = Gravador(self.banco, lambda _: None)
        for dados in (r.sessao(), r.participantes(), r.voltas(ordem, 3),
                      r.classificacao(ordem, ordem, 5)):
            gravador.receber(dados)
        gravador.gravar()
        corrida, = json.loads(self.pedir("/api/corridas"))
        self.assertNotEqual(corrida["id"], 2)
        self.assertTrue(corrida["tem_notas"])
        self.assertEqual(json.loads(self.pedir(f"/api/corridas/{corrida['id']}"))["notas"],
                         "O engenheiro errou.")

    def criar(self, titulo="Laura", temporada=1001, **perfil):
        return json.loads(self.pedir("/api/carreiras", {
            "titulo": titulo, "temporada": temporada, **perfil}))["id"]

    def corridas(self):
        return json.loads(self.pedir("/api/corridas"))

    def prompt(self, numero=2, **opcoes):
        return json.loads(self.pedir(f"/api/corridas/{numero}/prompt",
                                     {"formato": "redes", **opcoes}))["prompt"]

    def outra_temporada(self, temporada=5001):
        """Grava uma corrida de outra temporada e devolve o número dela."""
        r = simulador._Sessao(500, 15)
        corpo = p.DADOS_SESSAO.montar(tipo=15, pista=5, modo=28, temporada_id=temporada,
                                      fim_de_semana_id=temporada, sessao_id=temporada + 9,
                                      qtd_sessoes=1, estrutura=bytes([15]))
        ordem = list(range(20))
        gravador = Gravador(self.banco, lambda _: None)
        for dados in (r._pacote(p.SESSAO, corpo), r.participantes(), r.voltas(ordem, 1),
                      r.classificacao(ordem, ordem, 1)):
            gravador.receber(dados)
        gravador.gravar()
        return self.corridas()[0]["id"]

    def test_temporada_nova_espera_a_escolha_do_jogador(self):
        corrida, = self.corridas()
        self.assertEqual((corrida["carreira"], corrida["temporada"]), (None, 1001))
        carreira = self.criar()
        corrida, = self.corridas()
        self.assertEqual((corrida["carreira"], corrida["temporada"]), (carreira, 1001))

    def test_cada_carreira_usa_o_seu_perfil(self):
        outra = self.outra_temporada()
        self.criar(nome="Laura Roberta", personalidade="Passional")
        self.criar("Principal", 5001, nome="Ana Prado")
        self.assertIn("Passional", self.prompt(notas="Choveu no fim."))
        self.assertIn("Choveu no fim.", self.prompt(notas="Choveu no fim."))
        self.assertIn("Ana Prado", self.prompt(outra))
        self.assertNotIn("Laura", self.prompt(outra))

    def test_carreira_continua_em_outra_temporada(self):
        self.outra_temporada()
        carreira = self.criar()
        self.pedir(f"/api/carreiras/{carreira}/temporadas", {"temporada": 5001})
        self.assertEqual({c["carreira"] for c in self.corridas()}, {carreira})

    def test_corrigir_a_carreira_de_uma_temporada(self):
        errada, certa = self.criar(), self.criar("Principal", None, nome="Ana Prado")
        self.pedir("/api/corridas/2/notas", {"texto": "Fica."})
        self.assertEqual(self.erro(f"/api/carreiras/{certa}/soltar", {"temporada": 1001}), 404)
        self.pedir(f"/api/carreiras/{errada}/soltar", {"temporada": 1001})
        corrida, = self.corridas()
        self.assertEqual((corrida["carreira"], corrida["tem_notas"]), (None, True))
        self.pedir(f"/api/carreiras/{certa}/temporadas", {"temporada": 1001})
        self.assertIn("Ana Prado", self.prompt())

    def test_editar_e_arquivar(self):
        carreira = self.criar(nome="Laura")
        self.pedir(f"/api/carreiras/{carreira}", {"titulo": "Teste", "nome": "Lia"})
        self.pedir(f"/api/carreiras/{carreira}/arquivar", {"arquivada": True})
        c = json.loads(self.pedir(f"/api/carreiras/{carreira}"))
        self.assertEqual((c["nome"], c["arquivada"], c["perfil"]["nome"]), ("Teste", True, "Lia"))
        self.assertEqual(len(self.corridas()), 1)

    def test_apagar_remove_so_a_carreira_confirmada(self):
        outra = self.outra_temporada()
        carreira, mantida = self.criar(), self.criar("Principal", 5001, nome="Ana")
        self.pedir("/api/corridas/2/notas", {"texto": "Teste"})
        self.pedir("/api/corridas/2/textos", {"formato": "redes", "texto": "Post"})
        caminho = f"/api/carreiras/{carreira}/apagar"
        self.assertEqual(self.erro(caminho, {"confirmacao": "Principal"}), 400)
        self.assertEqual(len(self.corridas()), 2)

        self.pedir(caminho, {"confirmacao": "Laura"})
        self.assertEqual([(c["id"], c["carreira"]) for c in self.corridas()], [(outra, mantida)])
        self.assertIn("Ana", self.prompt(outra))
        uid = f"{500:016x}"
        for tabela in ("sessoes", *TABELAS_DA_SESSAO):
            uids = {l["uid"] for l in self.banco.execute(f"SELECT uid FROM {tabela}")}
            self.assertLessEqual(uids, {uid}, tabela)
        self.assertEqual(self.erro(f"/api/carreiras/{carreira}"), 404)

    def test_guarda_os_textos_da_llm(self):
        caminho = "/api/corridas/2/textos"
        self.pedir(caminho, {"formato": "materia", "texto": " Que corrida!\n", "prompt": "## Tarefa"})
        novo, antigo = json.loads(self.pedir(caminho, {"formato": "redes", "texto": "Post"}))
        self.assertEqual([(t["formato"], t["texto"], t["tem_prompt"]) for t in (novo, antigo)],
                         [("redes", "Post", 0), ("materia", "Que corrida!", 1)])
        self.assertEqual(self.banco.execute("SELECT prompt FROM textos WHERE id=?", (antigo["id"],)).fetchone()[0],
                         "## Tarefa")
        self.assertEqual(json.loads(self.pedir("/api/corridas/2"))["textos"], [novo, antigo])
        for errado in ({"formato": "poema", "texto": "a"}, {"formato": "redes", "texto": " \n"},
                       {"formato": "redes", "texto": 5}):
            self.assertEqual(self.erro(caminho, errado), 400)
        self.assertEqual(json.loads(self.pedir(f"{caminho}/{novo['id']}/apagar", {})), [antigo])

    def test_busca_so_nos_textos_da_carreira(self):
        carreira = self.criar()
        troca = mock.patch.object(ollama, "pedir", side_effect=ollama.SemOllama("Ollama desligado."))
        troca.start()
        self.addCleanup(troca.stop)
        self.pedir("/api/corridas/2/textos", {"formato": "redes", "texto": "Que chuva!"})
        busca = {"pergunta": "chuva", "formato": "", "carreira": carreira}
        saida = json.loads(self.pedir("/api/busca", busca))
        self.assertIn("só por palavras", saida["aviso"])
        achado, = saida["trechos"]
        self.assertEqual((achado["corrida"], achado["formato"]), (2, "redes"))
        self.assertIn("\x02chuva\x03", achado["marcado"])
        for outra in ({"carreira": None}, {"formato": "materia"}, {"pergunta": "sol"}):
            self.assertEqual(json.loads(self.pedir("/api/busca", {**busca, **outra}))["trechos"], [])
        for errado in ({"formato": "poema"}, {"pergunta": " ?"}, {"carreira": "1"}):
            self.assertEqual(self.erro("/api/busca", {**busca, **errado}), 400)

    def test_recusa_pedidos_errados(self):
        self.assertEqual(self.erro("/api/corridas/99"), 404)
        self.assertEqual(self.erro("/../banco.py"), 404)
        self.assertEqual(self.erro("/api/corridas/2/prompt", {"formato": "poema"}), 400)
        self.assertEqual(self.erro("/api/corridas/2/notas", {"texto": 5}), 400)
        self.assertEqual(self.erro("/api/carreiras", {"titulo": "  "}), 400)
        self.assertEqual(self.erro("/api/carreiras", {"titulo": "A", "temporada": "1"}), 400)
        self.assertEqual(self.erro("/api/carreiras", {"titulo": "A", "temporada": 7}), 404)
        self.assertEqual(json.loads(self.pedir("/api/carreiras")), [])

    def test_recusa_outros_sites(self):
        self.assertEqual(self.erro("/api/corridas", Host="site-malicioso.com"), 403)
        self.assertEqual(self.erro("/api/carreiras", {}, **{"Content-Type": "text/plain"}), 415)


if __name__ == "__main__":
    unittest.main()
