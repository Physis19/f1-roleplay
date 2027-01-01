import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from f1roleplay import (banco, carreiras, corridas, ferramentas, importacao, memoria, pagina, painel, resumo, save,
                        simulador)
from f1roleplay import pacotes as p
from f1roleplay.gravador import Gravador
from tests import fabrica_de_save as fabrica
from tests.fabrica_de_save import EU

EQUIPES = {EU: 3, 62: 3, 9: 2, 54: 8}


def ordem(*pilotos):
    return list(pilotos)


def etapa(pista, chegada, grid=None, pulou=False, abandonos=()):
    grid = grid or chegada
    return fabrica.fim_de_semana(pista, [
        fabrica.sessao(1, grid, EQUIPES, pulada=True),
        fabrica.sessao(9, grid, EQUIPES, pulada=pulou),
        fabrica.sessao(15, chegada, EQUIPES, abandonos=abandonos)], grid)


SPRINT = fabrica.fim_de_semana(2, [
    fabrica.sessao(14, ordem(54, EU, 9, 62), EQUIPES), fabrica.sessao(15, ordem(EU, 54, 9, 62), EQUIPES),
    fabrica.sessao(9, ordem(9, 54, 62, EU), EQUIPES), fabrica.sessao(16, ordem(9, EU, 54, 62), EQUIPES)],
    ordem(54, EU, 9, 62), ordem(9, 54, 62, EU))
VAZIA = fabrica.fim_de_semana(5, [], [])

# Temporada 1: Ana vence as duas. Temporada 2: sprint, corrida e etapas por disputar.
PRINCIPAL_ETAPAS = [
    [etapa(0, ordem(EU, 9, 54, 62)), etapa(2, ordem(EU, 54, 62, 9), ordem(9, 54, 62, EU), pulou=True)],
    [etapa(0, ordem(9, 54, 62, EU), abandonos=(EU,)), SPRINT, VAZIA]]
PRINCIPAL = fabrica.carreira(700, PRINCIPAL_ETAPAS)
PLACAR = [(9, 25 + 6 + 25), (54, 18 + 7 + 15), (62, 15 + 5 + 12), (EU, 12 + 8 + 18)]


class ComSave(unittest.TestCase):
    def setUp(self):
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.arquivo = Path(pasta.name) / save.ARQUIVO_STEAM
        self.chave = Path(pasta.name) / "chave.txt"
        self.chave.write_text(fabrica.CHAVE.hex() + "\n")
        troca = mock.patch.object(save, "ARQUIVO_DA_CHAVE", self.chave)
        troca.start()
        self.addCleanup(troca.stop)
        self.banco = banco.abrir(Path(pasta.name) / "teste.db")
        self.addCleanup(self.banco.close)
        self.salvar([fabrica.slot(2, "Principal", 1, PLACAR, self.compactada(PRINCIPAL))])

    def compactada(self, carreira):
        return fabrica.compactar(fabrica.bag({"gm_driver_career_25": carreira}))

    def salvar(self, slots, aberta=None):
        self.arquivo.write_bytes(fabrica.cifrar(fabrica.arvore(slots, aberta)))
        save._lido = (None, None)  # o relógio do disco pode não distinguir dois saves seguidos

    def importar(self, semente=700):
        return importacao.importar(self.banco, semente, self.arquivo)


class TestSave(ComSave):
    def test_cifra_com_o_exemplo_oficial(self):
        # FIPS 197, apêndice C.3.
        self.assertEqual(save._decifrar(bytes(range(32)), bytes(16), bytes.fromhex(
            "8ea2b7ca516745bfeafc49904b496089")).hex(), "00112233445566778899aabbccddeeff")

    def test_le_a_carreira(self):
        c, = save.carreiras(self.arquivo)
        self.assertEqual((c["semente"], c["nome"], c["piloto"], c["conferida"]),
                         (700, "Principal", "ANA PRADO", True))
        self.assertEqual(c["temporadas"], [
            {"etapas": 2, "pistas": [0, 2], "completa": True},
            {"etapas": 3, "pistas": [0, 2, 5], "completa": False}])
        self.assertEqual([(x["temporada"], x["etapa"], x["sprint"]) for x in c["corridas"]],
                         [(0, 0, False), (0, 1, False), (1, 0, False), (1, 1, True), (1, 1, False)])
        # O grid da sprint e o da corrida são diferentes.
        self.assertEqual([importacao.linha_do_jogador(x, EU) for x in c["corridas"][2:]],
                         [[3, 4, 4, False, 12], [3, 2, 1, True, 8], [3, 4, 2, True, 18]])

    def test_carreira_aberta_fica_fora_do_slot(self):
        self.salvar([fabrica.slot(2, "Aberta", 1, PLACAR), fabrica.slot(3, "replay", 1, PLACAR, copia=True)],
                    (2, PRINCIPAL))
        self.assertEqual([c["nome"] for c in save.carreiras(self.arquivo)], ["Aberta"])

    def test_carreira_aberta_pode_estar_a_frente_do_slot(self):
        antes = fabrica.carreira(700, [PRINCIPAL_ETAPAS[0], [PRINCIPAL_ETAPAS[1][0], VAZIA, VAZIA]])
        for aberta in (PRINCIPAL, {}):
            self.salvar([fabrica.slot(2, "Aberta", 1, PLACAR, self.compactada(antes))], (2, aberta))
            c, = save.carreiras(self.arquivo)
            self.assertEqual((len(c["corridas"]), c["conferida"]), (5, True) if aberta else (3, False))
        # A carreira solta pode ser outra: aí vale o slot.
        self.salvar([fabrica.slot(2, "Aberta", 1, PLACAR, self.compactada(PRINCIPAL))],
                    (2, fabrica.carreira(900, PRINCIPAL_ETAPAS)))
        self.assertEqual([c["semente"] for c in save.carreiras(self.arquivo)], [700])

    def test_vale_o_slot_mais_novo_da_mesma_carreira(self):
        dados = self.compactada(PRINCIPAL)
        self.salvar([fabrica.slot(5, "Nova", 1, PLACAR, dados), fabrica.slot(4, "Velha", 1, PLACAR, dados)])
        self.assertEqual([c["nome"] for c in save.carreiras(self.arquivo)], ["Nova"])

    def test_avisa_quando_os_pontos_nao_batem(self):
        self.salvar([fabrica.slot(2, "Principal", 1, [(9, 99)], self.compactada(PRINCIPAL))])
        self.assertFalse(save.carreiras(self.arquivo)[0]["conferida"])

    def test_recusa_arquivo_que_nao_conhece(self):
        certo = self.arquivo.read_bytes()
        for errado in (b"", b"x" * 100, certo[:-16], certo[:-1] + bytes([certo[-1] ^ 1]),
                       fabrica.cifrar({"outra": 1})):
            self.arquivo.write_bytes(errado)
            save._lido = (None, None)
            with self.assertRaises(save.SaveIlegivel):
                save.carreiras(self.arquivo)
        with self.assertRaises(save.SaveIlegivel):
            save.carreiras(self.arquivo.with_name("nenhum"))

    def test_explica_o_problema_com_a_chave(self):
        self.chave.write_text(fabrica.CHAVE.hex().upper(), encoding="utf-8-sig")  # como o Bloco de Notas salva
        self.assertEqual(len(save.carreiras(self.arquivo)), 1)
        for texto, aviso in ((None, "falta o arquivo"), ("", "64 dígitos"), ("xyz", "64 dígitos"),
                             ("ab" * 16, "64 dígitos"), ("00" * 32, "não abre este save")):
            self.chave.unlink(missing_ok=True)
            if texto is not None:
                self.chave.write_text(texto)
            save._lido = (None, None)
            with self.assertRaisesRegex(save.SaveIlegivel, aviso):
                save.carreiras(self.arquivo)

    def test_nao_altera_o_save(self):
        antes = (self.arquivo.read_bytes(), os.stat(self.arquivo).st_mtime_ns)
        self.importar()
        self.assertEqual((self.arquivo.read_bytes(), os.stat(self.arquivo).st_mtime_ns), antes)


class TestImportacao(ComSave):
    def numeros(self, carreira):
        return [c["numero"] for c in corridas.da_carreira(self.banco, carreira)]

    def memoria(self, numero, carreira):
        return memoria.montar(self.banco, numero, carreira)

    def prompt(self, numero, **opcoes):
        return pagina.gerar_prompt(self.banco, {"formato": "materia", **opcoes}, numero)["prompt"]

    def test_importa_e_atualiza_sem_perder_notas(self):
        feito = self.importar()
        self.assertEqual(feito["novas"], 5)
        self.assertEqual(carreiras.ver(self.banco, feito["id"])["perfil"]["nome"], "Ana Prado")
        numeros = self.numeros(feito["id"])
        pagina.salvar_notas(self.banco, {"texto": "Festa."}, numeros[0])
        carreiras.editar(self.banco, feito["id"], "Outro nome", {"nome": "Ana"})

        mais = json.loads(json.dumps(PRINCIPAL))
        etapas = mais["containers"]["championship_F1_teste"]["containers"]["season_season_1"]["containers"]
        etapas["weekend_2"] = etapa(5, ordem(EU, 9, 54, 62))
        self.salvar([fabrica.slot(2, "Principal", 1, PLACAR, self.compactada(mais))])
        self.assertEqual(self.importar(), {"id": feito["id"], "novas": 1, "conferida": False})
        self.assertEqual(self.numeros(feito["id"])[:5], numeros)
        self.assertEqual(pagina.ver_corrida(self.banco, {}, numeros[0])["notas"], "Festa.")
        self.assertEqual(carreiras.ver(self.banco, feito["id"])["nome"], "Outro nome")

    def test_memoria_com_temporadas_e_campeonato(self):
        carreira = self.importar()["id"]
        numeros = self.numeros(carreira)
        historico = self.memoria(numeros[-1], carreira)
        secoes = dict(historico["secoes"])
        self.assertTrue(historico["completa"])
        self.assertEqual(secoes["Temporadas anteriores"],
                         ["Temporada 1 (Williams): título conquistado, 50 pontos, 2 vitórias, 2 pódios"])
        self.assertEqual(secoes["Nesta pista"],
                         ["Temporada 1, Corrida em Xangai: largou em P4, chegou em P1, 25 pontos"])
        self.assertEqual(importacao.campeonato(self.banco, importacao.buscar(self.banco, numeros[-1])), [
            "Temporada 2, etapa 2 de 3", "Antes desta corrida: P4, com 20 pontos, 11 atrás de Verstappen (líder)",
            "Depois desta corrida: P3, com 38 pontos, 18 atrás de Verstappen (líder)"])
        self.assertIn("Fim da temporada: título de Ana Prado",
                      importacao.campeonato(self.banco, importacao.buscar(self.banco, numeros[1])))

    def test_atualiza_so_o_que_ja_foi_importado(self):
        self.assertEqual(importacao.atualizar(self.banco, self.arquivo), [])
        self.assertEqual(carreiras.listar(self.banco), [])
        carreira = self.importar()["id"]
        numeros = self.numeros(carreira)
        pagina.salvar_notas(self.banco, {"texto": "Festa."}, numeros[0])
        self.assertEqual(importacao.atualizar(self.banco, self.arquivo), [])  # nada mudou

        etapas = [PRINCIPAL_ETAPAS[0], [*PRINCIPAL_ETAPAS[1][:2], etapa(5, ordem(EU, 9, 54, 62))]]
        nova = self.compactada(fabrica.carreira(700, etapas))
        self.salvar([fabrica.slot(2, "Principal", 1, PLACAR, nova)])
        self.assertEqual(importacao.atualizar(self.banco, self.arquivo), [])  # os pontos não batem
        placar = [(piloto, pontos + {EU: 25, 9: 18, 54: 15, 62: 12}[piloto]) for piloto, pontos in PLACAR]
        self.salvar([fabrica.slot(2, "Principal", 1, placar, nova)])
        self.assertEqual(importacao.atualizar(self.banco, self.arquivo), [carreira])
        self.assertEqual(self.numeros(carreira)[:-1], numeros)
        self.assertEqual(pagina.ver_corrida(self.banco, {}, numeros[0])["notas"], "Festa.")

    def test_painel(self):
        carreira = self.importar()["id"]
        primeira, segunda = pagina.ver_painel(self.banco, {}, carreira)["temporadas"]
        self.assertEqual((primeira["numero"], segunda["numero"], segunda["etapas"]), (1, 2, 3))
        self.assertEqual(segunda["calendario"], ["Melbourne", "Xangai", "Mônaco"])
        self.assertEqual([(c["etapa"], c["sprint"], c["terminou"], c["pontos"]) for c in segunda["corridas"]],
                         [(1, False, False, 12), (2, True, True, 8), (2, False, True, 18)])
        self.assertEqual([(p_["pontos"], p_["eu"]) for p_ in segunda["campeonato"]],
                         [(56, False), (40, False), (38, True), (32, False)])
        self.assertEqual(next(p_ for p_ in segunda["campeonato"] if p_["eu"])["evolucao"], [12, 20, 38])
        self.assertEqual(segunda["campeonato_corridas"], [c["id"] for c in segunda["corridas"]])
        self.assertEqual(sum(primeira["companheiro"]["corridas"]), 2)

    def test_painel_de_importacao_antiga_nao_tem_calendario(self):
        carreira = self.importar()["id"]
        dados = importacao.origem(self.banco, carreira)
        for temporada in dados["temporadas"]:
            del temporada["pistas"]
        self.banco.execute("UPDATE importacoes SET dados=?", (json.dumps(dados),))
        self.assertEqual(painel.montar(self.banco, carreira)["temporadas"][1]["calendario"], [])

    def test_prompt_de_corrida_importada(self):
        numeros = self.numeros(self.importar()["id"])
        texto = self.prompt(numeros[1])
        self.assertIn("só se conhece o resultado", texto)
        self.assertIn("Classificação de volta única: não participou", texto)
        self.assertIn("não participou da classificação, e isso explica", texto)
        self.assertNotIn("Treino", texto)
        self.assertNotIn("None", texto)
        self.assertNotIn("pontuação oficial", texto)
        self.assertNotIn("Temporada 2", texto)
        self.assertNotIn("### Campeonato", self.prompt(numeros[1], memoria="nao"))
        self.assertIn("Situação: não terminou", self.prompt(numeros[2]))

    def test_explica_grid_diferente_da_classificacao(self):
        # Ana classifica em P2 e larga em P1, porque quem fez a pole foi punido.
        dados = etapa(0, ordem(EU, 9, 54, 62), ordem(9, EU, 54, 62))
        dados["data"]["race_starting_grids"]["race"] = ordem(EU, 54, 62, 9)
        self.salvar([fabrica.slot(2, "Principal", 0, [], self.compactada(fabrica.carreira(700, [[dados]])))])
        self.assertIn("Classificou em P2 e largou em P1: pilotos à frente perderam posições no grid",
                      self.prompt(self.numeros(self.importar()["id"])[0]))

    def test_nacionalidade_so_preenche_o_que_esta_em_branco(self):
        carreira = self.importar()["id"]
        self.assertEqual(carreiras.perfil(self.banco, carreira)["nacionalidade"], "Brasileira")
        carreiras.editar(self.banco, carreira, "Principal", {"nacionalidade": "Portuguesa"})
        self.importar()
        self.assertEqual(carreiras.perfil(self.banco, carreira)["nacionalidade"], "Portuguesa")
        carreiras.editar(self.banco, carreira, "Principal", {"personalidade": "Irônica"})
        self.importar()
        perfil = carreiras.perfil(self.banco, carreira)
        self.assertEqual((perfil["nacionalidade"], perfil["personalidade"]), ("Brasileira", "Irônica"))

    def test_apagar_leva_as_importadas(self):
        carreira = self.importar()["id"]
        pagina.salvar_notas(self.banco, {"texto": "Festa."}, self.numeros(carreira)[0])
        pagina.guardar_texto(self.banco, {"formato": "redes", "texto": "Post"}, self.numeros(carreira)[0])
        carreiras.apagar(self.banco, carreira, "Principal")
        for tabela in ("importadas", "importacoes", "notas", "textos", "carreiras", "temporadas"):
            self.assertEqual(self.banco.execute(f"SELECT COUNT(*) FROM {tabela}").fetchone()[0], 0, tabela)

    def test_carreira_que_nao_esta_no_save(self):
        with self.assertRaises(carreiras.NaoExiste):
            self.importar(701)


class TestJuntarComGravacoes(ComSave):
    """As mesmas corridas no save e no gravador, com os 20 pilotos do simulador."""

    def setUp(self):
        super().setUp()
        self.gravador = Gravador(self.banco, lambda _: None)
        self.eu = simulador.JOGADOR
        self.ids = {}
        self.uid = 500

    def gravar(self, pista, chegada, temporada=700, estrutura=(9, 15), fim_de_semana=None):
        self.uid += 1
        s = simulador._Sessao(self.uid, 15)
        grid, ordem_ = simulador._subir(list(range(20)), 10), simulador._subir(list(range(20)), chegada)
        self.gravador.receber(s._pacote(p.SESSAO, p.DADOS_SESSAO.montar(
            tipo=15, pista=pista, modo=28, temporada_id=temporada,
            fim_de_semana_id=fim_de_semana or self.uid,
            sessao_id=self.uid, duracao_corrida=7, qtd_sessoes=len(estrutura),
            estrutura=bytes(estrutura))))
        self.gravador.receber(s.participantes())
        self.gravador.receber(s.voltas(grid, 1))
        self.gravador.receber(s.classificacao(ordem_, grid, 5))
        self.gravador.gravar()
        participantes = p.ler_participantes(self.banco.execute(
            "SELECT dados FROM pacotes WHERE tipo=? ORDER BY rowid DESC", (p.PARTICIPANTES,)).fetchone()[0])
        piloto = {i: EU if i == self.eu else participantes[i].piloto_id for i in range(20)}
        equipes = {piloto[i]: participantes[i].equipe_id for i in range(20)}
        chegada_, grid_ = [piloto[i] for i in ordem_], [piloto[i] for i in grid]
        numero = self.banco.execute("SELECT MAX(id) FROM sessoes").fetchone()[0]
        return numero, fabrica.fim_de_semana(pista, [
            fabrica.sessao(9, grid_, equipes, pulada=True), fabrica.sessao(15, chegada_, equipes)], grid_)

    def salvar_corridas(self, *etapas):
        self.salvar([fabrica.slot(2, "Principal", 0, [], self.compactada(
            fabrica.carreira(700, [[*etapas, VAZIA]])))])

    def lista(self, carreira):
        return [(c["numero"], c["temporada"], c["refeita"])
                for c in corridas.da_carreira(self.banco, carreira)]

    def test_junta_e_poe_em_ordem(self):
        primeira, no_save = self.gravar(3, 5)
        _, simulada = self.gravar(5, 7)
        self.banco.execute("DELETE FROM sessoes WHERE id>?", (primeira,))
        minha = carreiras.criar(self.banco, "Minha", {}, 700)
        pagina.salvar_notas(self.banco, {"texto": "Gravada."}, primeira)
        self.salvar_corridas(simulada, no_save)

        self.assertEqual(importacao.disponiveis(self.banco, self.arquivo)[0]["carreira"], minha)
        self.assertEqual(self.importar()["id"], minha)
        self.assertEqual(self.lista(minha), [(-1, 0, False), (primeira, 0, False)])
        corrida = pagina.ver_corrida(self.banco, {}, primeira)
        self.assertEqual((corrida["notas"], corrida["momento"], corrida["gravada"]), ("Gravada.", [1, 2], True))
        # A distância para o vencedor só existe na gravação.
        self.assertIn("Para o vencedor, Piloto 1 (P1): 4,000 s", dict(corrida["secoes"])["Resultado"])
        self.assertIn("Classificação de volta única: não participou", dict(corrida["secoes"])["Fim de semana"])
        self.assertEqual(len(pagina.listar_corridas(self.banco, {})), 2)

    def test_gravada_depois_da_importacao_entra_sozinha(self):
        _, no_save = self.gravar(3, 5)
        self.salvar_corridas(no_save)
        carreira = self.importar()["id"]
        nova, _ = self.gravar(5, 7)
        self.assertEqual(self.lista(carreira)[-1], (nova, 0, False))
        historico = memoria.montar(self.banco, nova, carreira)
        self.assertTrue(historico["completa"] and historico["mais_recente"])

    def test_temporada_seguinte_entra_sozinha(self):
        _, no_save = self.gravar(3, 5)
        self.salvar_corridas(no_save)
        carreira = self.importar()["id"]
        # Terceira temporada, quinta etapa: os ids que o jogo manda partem da semente.
        nova, _ = self.gravar(29, 7, temporada=20_700, fim_de_semana=21_100)
        self.assertEqual(self.lista(carreira)[-1], (nova, 2, False))
        na_lista = pagina.listar_corridas(self.banco, {})[0]
        self.assertEqual((na_lista["id"], na_lista["carreira"], na_lista["momento"]), (nova, carreira, [3, 5]))
        with self.assertRaises(ValueError):
            carreiras.soltar_temporada(self.banco, 20_700, carreira)
        de_outra, _ = self.gravar(5, 7, temporada=20_701)
        self.assertIsNone(corridas.carreira(self.banco, corridas.buscar(self.banco, de_outra)))

    def test_sprint_nao_mostra_o_que_vem_depois(self):
        numero, _ = self.gravar(3, 5, estrutura=(1, 14, 15, 9, 16))
        self.assertEqual([s["sessao"] for s in resumo.montar(self.banco, numero)["fim_de_semana"]][-1], "Sprint")

    def test_corrida_refeita_sai_da_memoria(self):
        velha, _ = self.gravar(3, 15)
        valeu, no_save = self.gravar(3, 5)
        self.salvar_corridas(no_save)
        carreira = self.importar()["id"]
        self.assertEqual(self.lista(carreira), [(velha, 0, True), (valeu, 0, False)])
        self.assertEqual(memoria.montar(self.banco, valeu, carreira)["secoes"], [])
        para_a_llm = ferramentas.chamar(self.banco, carreira, "listar_corridas", {})
        self.assertIn(f"Corrida {valeu}:", para_a_llm)
        self.assertNotIn(f"Corrida {velha}:", para_a_llm)

    def test_nao_solta_temporada_que_o_save_confirma(self):
        _, no_save = self.gravar(3, 5)
        self.salvar_corridas(no_save)
        carreira = self.importar()["id"]
        with self.assertRaises(ValueError):
            carreiras.soltar_temporada(self.banco, 700, carreira)


if __name__ == "__main__":
    unittest.main()
