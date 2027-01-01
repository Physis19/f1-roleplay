import argparse
import sqlite3
import sys

from . import (avaliacao, banco, busca, carreiras, chunks, consulta, gravador, mcp, pagina, resumo,
               simulador)


def main():
    for saida in (sys.stdout, sys.stderr):
        if hasattr(saida, "reconfigure"):
            saida.reconfigure(encoding="utf-8", errors="replace")

    parser = argparse.ArgumentParser(prog="f1roleplay", description="Telemetria do F1 25 para roleplay")
    parser.add_argument("--banco", default=banco.CAMINHO_PADRAO, help="arquivo do banco de dados")
    comandos = parser.add_subparsers(dest="comando", required=True)
    gravar = comandos.add_parser("gravar", help="grava enquanto você joga")
    gravar.add_argument("--porta", type=int, default=gravador.PORTA_PADRAO)
    gravar.add_argument("--endereco", default="127.0.0.1",
                        help="use 0.0.0.0 para receber de outro computador")
    comandos.add_parser("listar", help="lista as sessões gravadas")
    ver = comandos.add_parser("ver", help="mostra o resultado de uma sessão")
    ver.add_argument("numero", type=int)
    resumir = comandos.add_parser("resumo", help="mostra os fatos de uma corrida")
    resumir.add_argument("numero", type=int)
    dividir = comandos.add_parser("chunks", help="mostra como os textos guardados são divididos")
    dividir.add_argument("numero", type=int, nargs="?", help="a corrida; sem ela, mostra o total de cada uma")
    procurar = comandos.add_parser("buscar", help="busca nos textos guardados")
    procurar.add_argument("--modo", choices=busca.MODOS, default="palavras")
    procurar.add_argument("pergunta", nargs="+")
    avaliar = comandos.add_parser("avaliar", help="mede a busca com perguntas de resposta conhecida")
    avaliar.add_argument("perguntas", nargs="?", default=avaliacao.PERGUNTAS_PADRAO, help="arquivo JSON")
    abrir = comandos.add_parser("pagina", help="abre a página de notas e prompts")
    abrir.add_argument("--porta", type=int, default=pagina.PORTA_PADRAO)
    abrir.add_argument("--sem-navegador", action="store_true", help="não abre o navegador")
    abrir.add_argument("--save", help="arquivo do save, se ele não estiver na pasta padrão")
    conectar = comandos.add_parser("mcp", help="deixa uma LLM consultar a carreira; quem abre é o cliente MCP")
    conectar.add_argument("--carreira", type=int, help="id da carreira; sem ele, a mais nova")
    simular = comandos.add_parser("simular", help="envia uma corrida inventada, para testar")
    simular.add_argument("--porta", type=int, default=gravador.PORTA_PADRAO)
    args = parser.parse_args()

    if args.comando == "simular":
        simulador.enviar(args.porta)
        return
    if args.comando == "pagina":
        try:
            pagina.servir(args.banco, args.porta, not args.sem_navegador, args.save)
        except OSError as erro:
            sys.exit(f"Não foi possível abrir a página na porta {args.porta}: {erro}\n"
                     "Ela já está aberta em outra janela?")
        return
    if args.comando == "mcp":
        try:
            conexao = banco.abrir_para_leitura(args.banco)
            mcp.servir(conexao, carreiras.escolher(conexao, args.carreira))
        except sqlite3.Error as erro:
            sys.exit(f"Não consegui ler o banco: {erro}. Ele existe e já foi aberto pela página?")
        except carreiras.NaoExiste as erro:
            sys.exit(str(erro))
        except KeyboardInterrupt:
            pass
        return
    conexao = banco.abrir(args.banco)
    try:
        if args.comando == "gravar":
            try:
                gravador.escutar(conexao, args.porta, args.endereco)
            except OSError as erro:
                sys.exit(f"Não foi possível escutar na porta {args.porta}: {erro}\n"
                         "O gravador já está aberto, ou outro programa usa essa porta?")
        elif args.comando == "listar":
            print(consulta.listar(conexao))
        elif args.comando == "chunks":
            print(chunks.listar(conexao, args.numero))
        elif args.comando == "buscar":
            try:
                print(busca.listar(conexao, " ".join(args.pergunta), args.modo))
            except ValueError as erro:
                sys.exit(str(erro))
        elif args.comando == "avaliar":
            try:
                print(avaliacao.relatorio(conexao, args.perguntas))
            except (OSError, ValueError) as erro:
                sys.exit(str(erro))
        elif args.comando == "resumo":
            try:
                print(resumo.texto(resumo.montar(conexao, args.numero)))
            except resumo.SemResumo as erro:
                sys.exit(str(erro))
        else:
            print(consulta.ver(conexao, args.numero))
    finally:
        conexao.close()


if __name__ == "__main__":
    main()
