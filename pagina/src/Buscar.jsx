import { useState } from "react";
import { api } from "./api.js";
import { FORMATOS, plural } from "./texto.js";

/** O servidor marca com \x02 e \x03 as palavras encontradas. */
const marcar = (texto) => texto.split("\x02").flatMap((pedaco, i) => {
  if (!i) return [pedaco];
  const [achada, resto] = pedaco.split("\x03");
  return [<mark key={i}>{achada}</mark>, resto];
});

function nota({ nota: valor, posicoes }, modo) {
  if (modo === "hibrida") {
    return [["palavras", "por palavras"], ["sentido", "por sentido"]].filter(([lado]) => posicoes[lado])
      .map(([lado, nome]) => `${posicoes[lado]}º ${nome}`).join(", ");
  }
  return `${modo === "sentido" ? "semelhança" : "nota"} ${String(valor).replace(".", ",")}`;
}

let ultima = {}; // para a busca continuar na tela depois de abrir uma corrida e voltar

export default function Buscar({ carreira, aoAbrir }) {
  const antes = ultima.carreira === carreira ? ultima : {};
  const [pergunta, setPergunta] = useState(antes.pergunta || "");
  const [formato, setFormato] = useState(antes.formato || "");
  const [modo, setModo] = useState(localStorage.getItem("busca") || "palavras");
  const [achados, setAchados] = useState(antes.achados || null);
  const [ocupado, setOcupado] = useState(false);
  const [erro, setErro] = useState("");

  async function buscar(e) {
    e.preventDefault();
    setOcupado(true);
    setErro("");
    setAchados(null);
    try {
      const novos = await api("busca", { carreira, pergunta, formato, modo });
      ultima = { carreira, pergunta, formato, achados: { modo, lista: novos } };
      setAchados(ultima.achados);
    } catch (falha) {
      setErro(falha.message);
    } finally { setOcupado(false); }
  }

  return (
    <main className="buscar">
      <h1>Buscar nos textos</h1>
      <form role="search" onSubmit={buscar}>
        <input type="search" aria-label="O que buscar" value={pergunta} onChange={(e) => setPergunta(e.target.value)}
          placeholder="Ex.: toque com Verstappen em Jeddah" />
        <select aria-label="Modo de busca" value={modo} onChange={(e) => {
          setModo(e.target.value);
          localStorage.setItem("busca", e.target.value);
        }}>
          <option value="palavras">Por palavras</option>
          <option value="sentido">Por sentido</option>
          <option value="hibrida">As duas juntas</option>
        </select>
        <select aria-label="Formato" value={formato} onChange={(e) => setFormato(e.target.value)}>
          <option value="">Todos os formatos</option>
          {FORMATOS.map(([valor, nome]) => <option key={valor} value={valor}>{nome}</option>)}
        </select>
        <button className="principal" disabled={ocupado || !pergunta.trim()}>{ocupado ? "Buscando…" : "Buscar"}</button>
      </form>
      {erro && <p className="erro" role="alert">{erro}</p>}
      <p className="suave" role="status">{achados && (achados.lista.length
        ? plural(achados.lista.length, "trecho encontrado", "trechos encontrados") + ", do mais ao menos relevante"
        : achados.modo === "palavras" ? "Nada encontrado. Esta busca só acha palavras iguais; tente outras ou busque por sentido."
          : "Nenhum texto guardado para buscar.")}</p>
      <ol>
        {achados?.lista.map((c, i) => {
          const [titulo, texto] = c.marcado.split(/\n\n([^]*)/);
          return (
            <li key={i}>
              <h2>{marcar(titulo)}</h2>
              <div className="guardado">{marcar(texto)}</div>
              <p><button className="link" onClick={() => aoAbrir(c.corrida)}>Abrir a corrida</button>
                <small>{nota(c, achados.modo)}</small></p>
            </li>);
        })}
      </ol>
    </main>
  );
}
