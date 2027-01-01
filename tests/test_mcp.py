import io
import json
import sqlite3
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

from f1roleplay import banco, carreiras, corridas, ferramentas, mcp, ollama, sentido

from .test_lembrancas import ComTextos
from .test_memoria import EU, ComCarreira
from .test_save import ComSave

META = {"io.modelcontextprotocol/protocolVersion": mcp.ATUAL, "io.modelcontextprotocol/clientCapabilities": {}}


def pedido(metodo, _numero=1, **parametros):
    return {"jsonrpc": "2.0", "id": _numero, "method": metodo, "params": parametros}


class ComServidor(ComCarreira):
    def setUp(self):
        super().setUp()
        self.correr(3, 5)
        self.servidor = mcp.Servidor(self.banco, self.carreira(1))

    def resultado(self, metodo, **parametros):
        resposta = self.servidor.atender(pedido(metodo, **parametros))
        self.assertNotIn("error", resposta)
        return resposta["result"]

    def erro(self, metodo, **parametros):
        return self.servidor.atender(pedido(metodo, **parametros))["error"]


class TestProtocoloComApresentacao(ComServidor):
    """Até 2025-11-25."""

    def apresentar(self, versao="2025-11-25"):
        return self.resultado("initialize", protocolVersion=versao, capabilities={}, clientInfo={"name": "teste"})

    def test_conversa(self):
        inicio = self.apresentar()
        self.assertEqual((inicio["protocolVersion"], inicio["capabilities"]), ("2025-11-25", {"tools": {}}))
        self.assertIsNone(self.servidor.atender({"jsonrpc": "2.0", "method": "notifications/initialized"}))
        self.assertEqual(self.resultado("ping"), {})
        self.assertEqual(list(self.resultado("tools/list")), ["tools"])
        saida = self.resultado("tools/call", name="listar_corridas", arguments={})
        self.assertFalse(saida["isError"])
        self.assertIn("chegou em P3", saida["content"][0]["text"])

    def test_versao(self):
        self.assertEqual(self.apresentar("2024-11-05")["protocolVersion"], "2024-11-05")
        self.assertEqual(self.apresentar("1999-01-01")["protocolVersion"], "2025-11-25")


class TestProtocoloAtual(ComServidor):
    """Desde 2026-07-28."""

    def test_conversa(self):
        sobre = self.resultado("server/discover", _meta=META)
        self.assertEqual((sobre["supportedVersions"], sobre["resultType"]), ([mcp.ATUAL], "complete"))
        lista = self.resultado("tools/list", _meta=META)
        self.assertLessEqual({"tools", "ttlMs", "cacheScope", "resultType"}, set(lista))
        saida = self.resultado("tools/call", _meta=META, name="listar_corridas")
        self.assertEqual((saida["isError"], saida["resultType"]), (False, "complete"))

    def test_recusa_outra_versao(self):
        erro = self.erro("tools/list", _meta={**META, "io.modelcontextprotocol/protocolVersion": "1900-01-01"})
        self.assertEqual((erro["code"], erro["data"]), (-32022, {"supported": [mcp.ATUAL], "requested": "1900-01-01"}))

    def test_exige_a_versao_sem_apresentacao(self):
        self.assertEqual(self.erro("tools/list")["code"], mcp.PARAMETROS_INVALIDOS)


class TestErros(ComServidor):
    def test_do_protocolo(self):
        self.assertEqual(self.erro("nao/existe", _meta=META)["code"], mcp.SEM_METODO)
        self.assertEqual(self.erro("tools/call", _meta=META, name="apagar")["code"], mcp.PARAMETROS_INVALIDOS)
        self.assertEqual(self.servidor.atender([])["error"]["code"], mcp.PEDIDO_INVALIDO)

    def test_a_llm_le_o_que_errou(self):
        for argumentos, motivo in (({"temporada": "um"}, "inteiro"), ({"temporada": True}, "inteiro"),
                                   ({"ano": 1}, "desconhecido"),
                                   ({"temporada": 9}, "As que existem: 1"), ([1], "objeto")):
            with self.subTest(argumentos):
                saida = self.resultado("tools/call", _meta=META, name="listar_corridas", arguments=argumentos)
                self.assertTrue(saida["isError"])
                self.assertIn(motivo, saida["content"][0]["text"])

    def test_erro_interno_nao_mostra_detalhes(self):
        with mock.patch.object(ferramentas, "chamar", side_effect=OSError("/pasta/secreta")), \
                mock.patch("sys.stderr", io.StringIO()) as registro:
            erro = self.erro("tools/call", _meta=META, name="listar_corridas")
        self.assertEqual(erro["code"], mcp.ERRO_INTERNO)
        self.assertNotIn("secreta", json.dumps(erro))
        self.assertIn("secreta", registro.getvalue())


class TestListarCorridas(ComSave):
    def test_resultados_e_campeonato(self):
        carreira = self.importar()["id"]
        texto = ferramentas.chamar(self.banco, carreira, "listar_corridas", {"temporada": 2.0})
        self.assertNotIn("Temporada 1", texto)
        self.assertIn("etapa 1, Melbourne: largou em P4, não terminou (classificado em P4), 12 pontos [só o resultado]",
                      texto)
        self.assertIn("etapa 2, Xangai, sprint: largou em P2, chegou em P1, 8 pontos", texto)
        self.assertRegex(texto, r"Campeonato depois de 3 de 3 corridas desta lista: 1º .+ \(56\), 2º .+ \(40\)")
        todas = ferramentas.chamar(self.banco, carreira, "listar_corridas", {})
        self.assertLess(todas.index("Temporada 1"), todas.index("Temporada 2"))

    def test_carreira_vazia(self):
        carreira = carreiras.criar(self.banco, "Nova", {})
        self.assertIn("ainda não tem corridas", ferramentas.chamar(self.banco, carreira, "listar_corridas", {}))


    def test_sem_telemetria_avisa_que_nao_sabe(self):
        carreira = self.importar()["id"]
        corrida = ferramentas.chamar(self.banco, carreira, "ver_corrida", {"numero": -1})
        self.assertIn("Corrida -1: Melbourne, temporada 1, etapa 1", corrida)
        self.assertIn("Sem telemetria", corrida)
        disputas = ferramentas.chamar(self.banco, carreira, "disputas_com", {"piloto": "Leclerc"})
        self.assertIn("Nenhuma disputa", disputas)
        self.assertIn("só o resultado é conhecido", disputas)


class TestConsultas(ComTextos):
    def setUp(self):
        super().setUp()
        troca = mock.patch.object(sentido, "_embeddings", side_effect=ollama.SemOllama("Ollama desligado."))
        self.embeddings = troca.start()
        self.addCleanup(troca.stop)

    def passar(self, tempo, rival, passei=True):
        quem, outro = (EU, rival) if passei else (rival, EU)
        return tempo, "OVTK", {"carro": quem, "ultrapassado": outro}

    def toque(self, tempo, rival):
        return tempo, "COLL", {"carro": EU, "outro_carro": rival}

    def chamar(self, nome, **argumentos):
        return ferramentas.chamar(self.banco, self.numero, nome, argumentos)

    def rival(self):
        fatos = corridas.fatos(self.banco, corridas.buscar(self.banco, self.primeira))
        return fatos["disputas"][0]["rival"]

    def duas(self):
        self.primeira = self.correr(3, 5, eventos=[self.passar(10, 2), self.passar(20, 2, False), self.passar(30, 2),
                                                   self.passar(40, 4)])
        self.segunda = self.correr(4, 7, eventos=[self.passar(10, 2, False), self.toque(50, 2), self.toque(70, 4)])
        self.numero = self.carreira(1)

    def test_ver_corrida(self):
        self.duas()
        texto = self.chamar("ver_corrida", numero=self.primeira)
        self.assertIn("Mônaco", texto)
        self.assertIn("3 trocas de posição, terminou à frente", texto)
        self.assertNotIn("Sem telemetria", texto)
        with self.assertRaisesRegex(ferramentas.Recusa, "listar_corridas"):
            self.chamar("ver_corrida", numero=99)
        with self.assertRaisesRegex(ferramentas.Recusa, "Falta"):
            self.chamar("ver_corrida")

    def test_disputas_em_toda_a_carreira(self):
        self.duas()
        rival = self.rival()
        texto = self.chamar("disputas_com", piloto=rival.upper())
        self.assertIn("Houve em 2.", texto)
        self.assertLess(texto.index("Mônaco"), texto.index("Silverstone"))
        for frase in (f"Disputa com {rival}", f"Foi passado por {rival}", f"Toque com {rival}"):
            self.assertIn(frase, texto)
        self.assertEqual(texto.count("Toque com"), 1)
        self.assertEqual(texto.count("Passou "), 0)
        # Só a segunda corrida teve toque.
        self.assertEqual(texto.count("vale só para aquele carro"), 1)
        self.assertIn(f"Toque com {rival}. Nenhum dos carros teve dano nesse toque", texto)

    def test_nome_do_piloto(self):
        for pedido_, igual in (("Max Verstappen", True), ("VERSTAPPEN", True), ("Hülkenberg", False), ("", False)):
            self.assertEqual(ferramentas._mesmo_piloto("Verstappen", pedido_), igual, pedido_)
        self.assertTrue(ferramentas._mesmo_piloto("Hulkenberg", "Nico Hülkenberg"))

    def test_sem_disputa_diz_com_quem_houve(self):
        self.duas()
        texto = self.chamar("disputas_com", piloto="Ninguém")
        self.assertIn("Nenhuma disputa", texto)
        self.assertIn(self.rival(), texto)

    def test_busca_so_por_palavras(self):
        self.duas()
        self.guardar(self.primeira, "O motor novo chega em junho.", "materia")
        self.guardar(self.segunda, "Choveu muito.", "materia")
        texto = self.chamar("buscar_nos_textos", pergunta="motor novo")
        self.assertIn(f"[1] materia, corrida {self.primeira} | Mônaco", texto)
        self.assertIn("versões de personagens", texto)
        self.assertIn("sinônimos", texto)
        self.assertNotIn("Choveu", texto)
        self.assertIn("Nenhum trecho", self.chamar("buscar_nos_textos", pergunta="salário"))
        with self.assertRaisesRegex(ferramentas.Recusa, "Formato"):
            self.chamar("buscar_nos_textos", pergunta="motor", formato="livro")

    def test_busca_sem_corrida_refeita(self):
        self.duas()
        self.guardar(self.primeira, "O motor quebrou.", "materia")
        todas = [{**c, "refeita": c["numero"] == self.primeira} for c in corridas.da_carreira(self.banco, self.numero)]
        with mock.patch.object(corridas, "da_carreira", return_value=todas):
            self.assertIn("Nenhum trecho", self.chamar("buscar_nos_textos", pergunta="motor"))
            with self.assertRaises(ferramentas.Recusa):
                self.chamar("ver_corrida", numero=self.primeira)
            self.assertIn("Houve em 1.", self.chamar("disputas_com", piloto=self.rival()))

    def test_busca_por_sentido_nao_grava_no_banco(self):
        self.duas()
        self.guardar(self.primeira, "O motor novo chega em junho.", "materia")
        self.embeddings.side_effect = lambda textos, _modelo: [[1.0, 2.0] for _ in textos]
        leitura = banco.abrir_para_leitura(self.banco.execute("PRAGMA database_list").fetchone()["file"])
        self.addCleanup(leitura.close)
        for _ in range(2):
            self.assertIn("junho", ferramentas.chamar(leitura, self.numero, "buscar_nos_textos", {"pergunta": "peças"}))
        # Um chunk e duas perguntas: na segunda vez, o chunk já estava calculado.
        self.assertEqual(self.embeddings.call_count, 3)
        self.assertEqual(self.banco.execute("SELECT COUNT(*) FROM embeddings").fetchone()[0], 0)


class TestBanco(ComServidor):
    def arquivo(self):
        return self.banco.execute("PRAGMA database_list").fetchone()["file"]

    def test_so_le(self):
        leitura = banco.abrir_para_leitura(self.arquivo())
        self.addCleanup(leitura.close)
        self.assertEqual(len(carreiras.listar(leitura)), 1)
        with self.assertRaisesRegex(sqlite3.OperationalError, "readonly"):
            leitura.execute("DELETE FROM carreiras")

    def test_nao_cria_o_banco(self):
        falta = Path(self.arquivo()).with_name("falta.db")
        with self.assertRaises(sqlite3.OperationalError):
            banco.abrir_para_leitura(falta)
        self.assertFalse(falta.exists())

    def test_escolhe_a_carreira(self):
        nova = carreiras.criar(self.banco, "Nova", {})
        self.assertEqual(carreiras.escolher(self.banco), nova)
        carreiras.arquivar(self.banco, nova, True)
        self.assertEqual(carreiras.escolher(self.banco), self.servidor.carreira)
        self.assertEqual(carreiras.escolher(self.banco, nova), nova)
        with self.assertRaisesRegex(carreiras.NaoExiste, rf"{nova} \(Nova\)"):
            carreiras.escolher(self.banco, 99)

    def test_pelo_comando(self):
        linhas = [json.dumps(pedido("server/discover", 1, _meta=META)), "", "{quebrado",
                  json.dumps(pedido("tools/call", 2, _meta=META, name="listar_corridas"))]
        saida = subprocess.run([sys.executable, "-m", "f1roleplay", "--banco", self.arquivo(), "mcp"],
                               input="\n".join(linhas) + "\n", capture_output=True, encoding="utf-8", timeout=30,
                               cwd=Path(__file__).parent.parent)
        respostas = [json.loads(linha) for linha in saida.stdout.splitlines()]
        self.assertEqual([r["id"] for r in respostas], [1, None, 2])
        self.assertIn("Mônaco", respostas[2]["result"]["content"][0]["text"])
        self.assertEqual((saida.returncode, saida.stderr), (0, ""))


if __name__ == "__main__":
    unittest.main()
