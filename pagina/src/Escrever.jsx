import { useEffect, useRef, useState } from "react";
import { api } from "./api.js";
import { Secoes } from "./Corrida.jsx";
import Dobra from "./Dobra.jsx";
import Lembrancas, { trechosSalvos } from "./Lembrancas.jsx";
import Textos, { lembrarCopiado } from "./Textos.jsx";
import { chegada, FORMATOS, posicao } from "./texto.js";

const PADRAO = { formato: "materia", veiculo: "", tom: "neutro", entrevista: "perguntas", idioma: "pt", memoria: "sim" };
const ESCOLHAS = {
  tom: [["neutro", "Neutro"], ["analitico", "Analítico"], ["critico", "Crítico"], ["empolgado", "Empolgado"],
    ["sensacionalista", "Sensacionalista"]],
  entrevista: [["perguntas", "Eu respondo"], ["completa", "A LLM escreve tudo"]],
  idioma: [["pt", "Português"], ["en", "Inglês"]],
  memoria: [["sim", "Usar"], ["nao", "Só esta corrida"]],
};
const ESTADOS = { salvando: "Salvando…", salvo: "Salvo", erro: "Não foi salvo" };

function opcoesSalvas() {
  const opcoes = { ...PADRAO };
  try {
    const salvas = JSON.parse(localStorage.getItem("opcoes") || "{}");
    for (const campo of Object.keys(PADRAO)) {
      const validas = campo === "formato" ? FORMATOS : ESCOLHAS[campo];
      if (typeof salvas[campo] === "string" && (!validas || validas.some(([v]) => v === salvas[campo])))
        opcoes[campo] = salvas[campo];
    }
  } catch { /* opções antigas inválidas: fica o padrão */ }
  return opcoes;
}

export default function Escrever({ corrida, notas, carreira, avisar, aoMudarTextos }) {
  const [opcoes, setOpcoes] = useState(opcoesSalvas);
  const [prompt, setPrompt] = useState("");
  const [ditos, setDitos] = useState(null); // { tem_textos, pilotos, trechos }
  const [trechos, setTrechos] = useState({ corrida: corrida.id, ids: trechosSalvos(corrida.id) });
  const [copia, setCopia] = useState("");
  const pedido = useRef(0); // para descartar respostas atrasadas
  const digitadas = useRef(notas.texto);
  const areaPrompt = useRef(null);

  async function gerar() {
    const numero = ++pedido.current;
    const ids = trechos.corrida === corrida.id ? trechos.ids : trechosSalvos(corrida.id);
    const { prompt: novo, ...resto } = await api(`corridas/${corrida.id}/prompt`,
      { ...opcoes, notas: notas.texto, trechos: ids });
    if (numero === pedido.current) {
      setPrompt(novo);
      setDitos(resto);
    }
    return novo;
  }

  // Digitando, espera um pouco; ao trocar uma opção ou a corrida, refaz na hora.
  useEffect(() => {
    setCopia("");
    const espera = setTimeout(() => gerar().catch(avisar), digitadas.current === notas.texto ? 0 : 300);
    digitadas.current = notas.texto;
    return () => { clearTimeout(espera); pedido.current++; };
  }, [corrida, carreira, opcoes, notas.texto, trechos]);

  function mudar(campo, valor) {
    const novas = { ...opcoes, [campo]: valor };
    localStorage.setItem("opcoes", JSON.stringify(novas));
    setOpcoes(novas);
  }

  async function copiar() {
    let texto;
    try {
      texto = await gerar(); // garante as últimas notas no texto copiado
    } catch (erro) { return avisar(erro); }
    let copiou = true;
    try {
      await navigator.clipboard.writeText(texto);
    } catch {
      areaPrompt.current.value = texto;
      areaPrompt.current.select();
      copiou = document.execCommand("copy"); // método antigo, para navegador que bloqueia o novo
    }
    lembrarCopiado(corrida.id, opcoes.formato, texto);
    setCopia(copiou ? "Copiado" : "Não deu para copiar. O texto está selecionado: use Ctrl+C.");
  }

  const escolha = (campo, nome) => (
    <label className="campo">{nome}
      <select value={opcoes[campo]} onChange={(e) => mudar(campo, e.target.value)}>
        {ESCOLHAS[campo].map(([valor, rotulo]) => <option key={valor} value={valor}>{rotulo}</option>)}
      </select></label>);

  return (
    <div className="colunas escrever entra">
      <section aria-label="Escrever">
        <Dobra titulo="Fatos da corrida" resumo={`Largou em ${posicao(corrida.largada)}, `
          + (corrida.terminou ? `chegou em ${chegada(corrida)}` : "não terminou")}>
          <Secoes secoes={corrida.secoes.filter(([titulo]) => titulo !== "Volta a volta")} />
        </Dobra>
        <div>
          <div className="cabeca"><label htmlFor="notas">Suas notas</label>
            <span role="status" className={notas.estado === "erro" ? "erro" : ""}>{ESTADOS[notas.estado]}</span></div>
          <textarea id="notas" rows="7" value={notas.texto} onChange={(e) => notas.escrever(e.target.value)}
            placeholder="O que os números não contam: clima na equipe, rivalidades, como foi a batida." />
        </div>
        <div className="formatos" role="group" aria-label="Formato">
          {FORMATOS.map(([valor, nome]) => (
            <button key={valor} aria-pressed={opcoes.formato === valor} onClick={() => mudar("formato", valor)}>
              {nome}</button>))}
        </div>
        <div className="opcoes">
          {opcoes.formato === "materia" && <>
            <label className="campo">Veículo
              <input value={opcoes.veiculo} onChange={(e) => mudar("veiculo", e.target.value)}
                placeholder="A LLM inventa um" autoComplete="off" /></label>
            {escolha("tom", "Tom")}</>}
          {opcoes.formato === "entrevista" && escolha("entrevista", "Quem responde")}
          {escolha("idioma", "Idioma")}
          {carreira && escolha("memoria", "Memória da carreira")}
        </div>
        {ditos?.tem_textos && <Lembrancas key={corrida.id} corrida={corrida.id} notas={notas.texto} ditos={ditos}
          aoMudar={(ids) => setTrechos({ corrida: corrida.id, ids })} />}
      </section>
      <section aria-label="Prompt">
        <button className="principal grande" onClick={copiar}>Copiar prompt</button>
        <span role="status" className="copia">{copia}</span>
        <label className="campo">Prompt gerado
          <textarea ref={areaPrompt} readOnly rows="12" value={prompt}
            onCopy={(e) => lembrarCopiado(corrida.id, opcoes.formato, e.target.value)} /></label>
        <Textos key={corrida.id} corrida={corrida} formatoAtual={opcoes.formato} aoMudar={aoMudarTextos} />
      </section>
    </div>
  );
}
