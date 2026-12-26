// Rastros de luz do cabeçalho. O sorteio tem semente fixa, para o desenho ser sempre o mesmo.
let semente = 7;
const sorteio = () => (semente = (semente * 16807) % 2147483647) / 2147483647;
const entre = (a, b) => a + sorteio() * (b - a);
const um = (lista) => lista[Math.floor(sorteio() * lista.length)];
const LINHAS = Array.from({ length: 46 }, (_, i) => {
  const k = i / 45;
  const [a, b, c] = [640 - k * 150 + entre(-14, 14), 500 - k * 330 + entre(-10, 10), 250 - k * 190 + entre(-8, 8)]
    .map(Math.round);
  return {
    d: `M-40 ${a}C380 ${a - 10} 620 ${b + 90} 860 ${b}S1200 ${c} 1340 ${c - 30}`,
    stroke: um(["#2f6bff", "#5f93ff", "#a9c6ff", "#ffffff", "#2f6bff", "#ff4b3e"]),
    strokeWidth: um([0.8, 1, 1.4, 2, 3.2]), opacity: entre(0.25, 0.85).toFixed(2),
  };
});

export default function Rastros({ alto }) {
  return (
    <svg className={alto ? "rastros alto" : "rastros"} aria-hidden="true" preserveAspectRatio="xMaxYMid slice"
      viewBox={alto ? "0 0 1280 660" : "360 40 920 420"}>
      <g fill="none">{LINHAS.map((linha, i) => <path key={i} {...linha} />)}</g>
    </svg>
  );
}
