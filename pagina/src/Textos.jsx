import { useState } from "react";
import { api } from "./api.js";
import Dobra from "./Dobra.jsx";
import { dia, FORMATOS } from "./texto.js";

// As notas podem mudar entre copiar o prompt e voltar com a resposta: vale o que foi copiado.
const chave = (corrida) => "copiado:" + corrida;

export function lembrarCopiado(corrida, formato, prompt) {
  try {
    localStorage.setItem(chave(corrida), JSON.stringify({ formato, prompt }));
  } catch { /* sem espaço no navegador: o texto fica sem o prompt de origem */ }
}

function copiado(corrida) {
  try {
    return JSON.parse(localStorage.getItem(chave(corrida)));
  } catch { return null; }
}

function Texto({ texto, apagar }) {
  const [certeza, setCerteza] = useState(false);
  const nome = FORMATOS.find(([valor]) => valor === texto.formato)?.[1] || texto.formato;
  return (
    <Dobra titulo={`${nome}, ${dia(texto.criado)}`} resumo={texto.texto.replace(/[#*_>\s]+/g, " ").trim().slice(0, 90)}>
      <div className="guardado">{texto.texto}</div>
      <div className="acoes">
        {certeza
          ? <><button className="principal destruir" onClick={apagar}>Apagar para sempre</button>
              <button onClick={() => setCerteza(false)}>Cancelar</button></>
          : <button className="apagar" onClick={() => setCerteza(true)}>Apagar texto</button>}
      </div>
    </Dobra>);
}

/** Os textos que a LLM escreveu sobre a corrida e o campo para guardar mais um. */
export default function Textos({ corrida, formatoAtual, aoMudar }) {
  const [texto, setTexto] = useState("");
  const [escolhido, setEscolhido] = useState(null);
  const [ocupado, setOcupado] = useState(false);
  const [erro, setErro] = useState("");
  const formato = escolhido || copiado(corrida.id)?.formato || formatoAtual;

  async function enviar(caminho, corpo) {
    setOcupado(true);
    setErro("");
    try {
      aoMudar(corrida.id, await api(`corridas/${corrida.id}/textos${caminho}`, corpo));
      return true;
    } catch (falha) {
      setErro(falha.message);
      return false;
    } finally { setOcupado(false); }
  }

  async function guardar(e) {
    e.preventDefault();
    const origem = copiado(corrida.id);
    const prompt = origem?.formato === formato ? origem.prompt : "";
    if (!await enviar("", { formato, texto, prompt })) return;
    setTexto("");
    setEscolhido(null);
  }

  return (
    <div className="textos">
      <form onSubmit={guardar}>
        <div className="cabeca"><label htmlFor="resposta">Texto que a LLM escreveu</label></div>
        <textarea id="resposta" rows="5" value={texto} onChange={(e) => setTexto(e.target.value)}
          placeholder="Cole aqui a resposta para guardar nesta corrida." />
        <div className="acoes">
          <select aria-label="Formato do texto" value={formato} onChange={(e) => setEscolhido(e.target.value)}>
            {FORMATOS.map(([valor, nome]) => <option key={valor} value={valor}>{nome}</option>)}
          </select>
          <button disabled={ocupado || !texto.trim()}>Guardar texto</button>
        </div>
        {erro && <p className="erro" role="alert">{erro}</p>}
      </form>
      {corrida.textos.length > 0 && <h2>Textos guardados ({corrida.textos.length})</h2>}
      {corrida.textos.map((t) => <Texto key={t.id} texto={t} apagar={() => enviar(`/${t.id}/apagar`, {})} />)}
    </div>
  );
}
