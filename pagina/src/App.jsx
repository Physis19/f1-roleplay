import { useEffect, useRef, useState } from "react";
import { api } from "./api.js";
import Apagar from "./Apagar.jsx";
import Buscar from "./Buscar.jsx";
import Carreira from "./Carreira.jsx";
import Corrida from "./Corrida.jsx";
import Lista from "./Lista.jsx";
import Perfil from "./Perfil.jsx";
import Save from "./Save.jsx";
import TemporadaNova from "./TemporadaNova.jsx";
import { useNotas } from "./useNotas.js";

export const AVULSAS = "avulsas";
const visaoDa = (corrida) => (corrida.carreira === null ? AVULSAS : String(corrida.carreira));
const TELAS = [["corridas", "Corridas"], ["carreira", "Carreira"], ["buscar", "Buscar"]];
const telaDoEndereco = () => TELAS.find(([id]) => location.hash === "#" + id)?.[0] || "corridas";

export default function App() {
  const [corridas, setCorridas] = useState(null);
  const [carreiras, setCarreiras] = useState([]);
  const [visao, setVisao] = useState(null); // id da carreira, como texto, ou AVULSAS
  const [painel, setPainel] = useState(null); // { visao, temporadas }
  const [corrida, setCorrida] = useState(null); // a corrida aberta, com os fatos
  const [tela, setTela] = useState(telaDoEndereco);
  const [aba, setAba] = useState("corrida");
  const [dialogo, setDialogo] = useState(null); // { tipo, ... }
  const [aviso, setAviso] = useState("");
  const pedido = useRef(0); // para descartar respostas atrasadas
  const pedidoPainel = useRef(0);
  const aberta = useRef(null); // id da corrida aberta, para quem espera uma resposta
  const avisar = (erro) => setAviso(erro ? erro.message : "");

  const notas = useNotas({
    avisar,
    aoSalvar: (id, texto) => setCorridas((lista) => lista?.map(
      (c) => (c.id === id ? { ...c, tem_notas: Boolean(texto.trim()) } : c))),
  });

  /** Relê tudo e abre a corrida `id`, se ela for da carreira, ou a mais recente. */
  async function carregar(pedida, id) {
    const [lista, todas] = await Promise.all([api("corridas"), api("carreiras")]);
    let nova = pedida;
    if (nova !== AVULSAS && !todas.some((c) => String(c.id) === nova)) {
      const ativas = todas.filter((c) => !c.arquivada).map((c) => String(c.id));
      const recente = lista.map(visaoDa).find((v) => v === AVULSAS || ativas.includes(v));
      nova = recente || ativas[0] || AVULSAS;
    }
    localStorage.setItem("visao", nova);
    setCorridas(lista);
    setCarreiras(todas);
    setVisao(nova);
    carregarPainel(nova).catch(avisar);
    const minhas = lista.filter((c) => visaoDa(c) === nova);
    const alvo = minhas.find((c) => c.id === id) || minhas[0];
    // A que estava aberta pode ser de outra carreira ou ter sido apagada.
    setCorrida((atual) => (atual?.id === alvo?.id ? atual : null));
    if (alvo) return abrir(alvo.id);
    pedido.current++; // descarta a que ainda estiver abrindo
  }

  async function carregarPainel(nova) {
    const numero = ++pedidoPainel.current;
    const temporadas = nova === AVULSAS ? [] : (await api(`carreiras/${nova}/painel`)).temporadas;
    if (numero === pedidoPainel.current) setPainel({ visao: nova, temporadas });
  }

  async function abrir(id) {
    const numero = ++pedido.current;
    await notas.salvar();
    const fatos = await api("corridas/" + id);
    if (numero !== pedido.current) return;
    avisar(null);
    aberta.current = id;
    setCorrida({ id, ...fatos });
    notas.abrir(id, fatos.notas);
  }

  async function mudarVisao(nova) {
    await notas.salvar();
    await carregar(nova, corrida?.id);
  }

  /** Traz do save o que mudou nas carreiras já importadas, sem atrapalhar quem já está usando. */
  async function atualizarDoSave() {
    let mudaram;
    try {
      ({ mudaram } = await api("save/atualizar", {}));
    } catch {
      return; // sem o save por perto, vale o que já foi importado; o botão explica o problema
    }
    if (mudaram.length) await carregar(localStorage.getItem("visao"), aberta.current);
  }

  function irPara(nova) {
    location.hash = nova === "corridas" ? "" : nova;
    setTela(nova);
  }

  useEffect(() => {
    carregar(localStorage.getItem("visao")).then(atualizarDoSave).catch(avisar);
    const mudou = () => setTela(telaDoEndereco());
    addEventListener("hashchange", mudou);
    return () => removeEventListener("hashchange", mudou);
  }, []);

  const daVisao = (corridas || []).filter((c) => visaoDa(c) === visao);
  const temporadas = painel?.visao === visao ? painel.temporadas : null;
  const carreira = carreiras.find((c) => String(c.id) === visao);
  const ativas = carreiras.filter((c) => !c.arquivada);
  const arquivadas = carreiras.filter((c) => c.arquivada);
  const opcao = (c) => <option key={c.id} value={c.id}>{c.nome}</option>;
  const fechar = () => setDialogo(null);

  return (
    <>
      <header className="topo">
        <div className="marca">F1 Roleplay</div>
        <nav aria-label="Principal">
          {TELAS.map(([id, nome]) => (
            <a key={id} href={id === "corridas" ? "#" : "#" + id} aria-current={tela === id ? "page" : undefined}>
              {nome}</a>))}
        </nav>
        <div className="acoes">
          <select aria-label="Carreira" value={visao || ""} disabled={!visao}
            onChange={(e) => mudarVisao(e.target.value).catch(avisar)}>
            {ativas.map(opcao)}
            <option value={AVULSAS}>Corridas avulsas</option>
            {arquivadas.length > 0 && <optgroup label="Arquivadas">{arquivadas.map(opcao)}</optgroup>}
          </select>
          {carreira && <button onClick={() => setDialogo({ tipo: "perfil", id: carreira.id })}>Editar carreira</button>}
          <button onClick={() => setDialogo({ tipo: "save" })}>Importar do save</button>
        </div>
      </header>
      {aviso && <p className="aviso" role="alert">{aviso}</p>}
      {corridas && <TemporadaNova corridas={corridas} carreiras={ativas}
        aoCriar={(temporada) => setDialogo({ tipo: "perfil", temporada })}
        aoLigar={(id, temporada) => api(`carreiras/${id}/temporadas`, { temporada })
          .then(() => mudarVisao(String(id))).catch(avisar)} />}

      {corridas && (tela === "carreira"
        ? <Carreira key={visao} avulsas={visao === AVULSAS} temporadas={temporadas}
            aoAbrir={(id) => { irPara("corridas"); abrir(id).catch(avisar); }} />
        : tela === "buscar" ? <Buscar key={visao} carreira={visao === AVULSAS ? null : Number(visao)}
            aoAbrir={(id) => { setAba("escrever"); irPara("corridas"); abrir(id).catch(avisar); }} />
        : (
          <div className="corridas">
            <Lista key={visao} corridas={daVisao} aberta={corrida?.id} temporadas={temporadas}
              aoAbrir={(id) => abrir(id).catch(avisar)}
              aoCriar={() => setDialogo({ tipo: "perfil", temporada: null })} />
            <main>
              {!corridas.length ? (
                <div className="vazio">
                  <h1>Nenhuma corrida ainda</h1>
                  <p>Abra o gravar.bat antes de entrar na pista. A corrida aparece aqui depois da tela de
                    resultados. Recarregue a página para atualizar a lista.</p>
                  <p>Já tem uma carreira no jogo? Use "Importar do save" para trazer as corridas dela.</p>
                </div>
              ) : !daVisao.length ? (
                <div className="vazio">
                  <h1>Nenhuma corrida aqui</h1>
                  <p>Quando você gravar uma temporada nova, a página pergunta a qual carreira ela pertence.</p>
                </div>
              ) : corrida && <Corrida corrida={corrida} notas={notas} aba={aba} aoMudarAba={setAba}
                carreira={carreira} avisar={avisar}
                aoMudarTextos={(id, textos) => setCorrida((atual) => (atual?.id === id ? { ...atual, textos } : atual))} />}
            </main>
          </div>))}

      {dialogo?.tipo === "perfil" && <Perfil alvo={dialogo} corridas={corridas} aoFechar={fechar}
        aoSalvar={(id) => { fechar(); mudarVisao(String(id)).catch(avisar); }}
        aoArquivar={(id) => { fechar(); mudarVisao(id && String(id)).catch(avisar); }}
        aoSoltar={() => mudarVisao(visao)}
        aoApagar={() => setDialogo({ tipo: "apagar", id: dialogo.id })} />}
      {dialogo?.tipo === "apagar" && <Apagar carreira={carreiras.find((c) => c.id === dialogo.id)}
        total={corridas.filter((c) => c.carreira === dialogo.id).length} antes={notas.salvar} aoFechar={fechar}
        aoApagar={() => { fechar(); mudarVisao(null).catch(avisar); }} />}
      {dialogo?.tipo === "save" && <Save carreiras={carreiras} aoFechar={fechar}
        aoImportar={async (id) => { await mudarVisao(String(id)); fechar(); }} />}
    </>
  );
}
