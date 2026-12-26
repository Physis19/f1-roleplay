"""Nomes para os códigos numéricos enviados pelo jogo."""

TIPOS_SESSAO = {
    0: "Desconhecida", 1: "Treino 1", 2: "Treino 2", 3: "Treino 3", 4: "Treino curto",
    5: "Q1", 6: "Q2", 7: "Q3", 8: "Classificação curta", 9: "Classificação de volta única",
    10: "Sprint Shootout 1", 11: "Sprint Shootout 2", 12: "Sprint Shootout 3",
    13: "Sprint Shootout curto", 14: "Sprint Shootout de volta única",
    15: "Corrida", 16: "Corrida 2", 17: "Corrida 3", 18: "Contra o relógio",
}
CORRIDAS = {15, 16, 17}

MODOS = {
    4: "Grand Prix", 5: "Contra o relógio", 6: "Tela dividida", 7: "Online personalizado",
    15: "Evento semanal online", 17: "Braking Point", 27: "My Team", 28: "Carreira de piloto",
    29: "Carreira online", 30: "Carreira desafio", 75: "História APXGP", 127: "Benchmark",
}

CARREIRAS = {27, 28, 29, 30}

PISTAS = {
    0: "Melbourne", 2: "Xangai", 3: "Bahrein", 4: "Catalunha", 5: "Mônaco", 6: "Montreal",
    7: "Silverstone", 9: "Hungaroring", 10: "Spa", 11: "Monza", 12: "Singapura", 13: "Suzuka",
    14: "Abu Dhabi", 15: "Austin", 16: "Interlagos", 17: "Áustria", 19: "México", 20: "Baku",
    26: "Zandvoort", 27: "Ímola", 29: "Jeddah", 30: "Miami", 31: "Las Vegas", 32: "Losail",
    39: "Silverstone (invertido)", 40: "Áustria (invertido)", 41: "Zandvoort (invertido)",
}

# Só o sobrenome, como o jogo manda na telemetria.
PILOTOS = {
    0: "Sainz", 2: "Ricciardo", 3: "Alonso", 4: "Massa", 7: "Hamilton", 9: "Verstappen",
    10: "Hulkenberg", 11: "Magnussen", 14: "Pérez", 15: "Bottas", 17: "Ocon", 19: "Stroll",
    20: "Barnes", 21: "Giles", 22: "Murray", 23: "Roth", 24: "Correia", 25: "Levasseur",
    26: "Schiffer", 27: "Forest", 28: "Letourneau", 29: "Saari", 30: "Atiyeh", 31: "Calabresi",
    32: "Izumi", 33: "Clarke", 34: "Kaufmann", 35: "Laursen", 36: "Nieves", 38: "Michalski",
    39: "Moreno", 40: "Coppens", 41: "Visser", 50: "Russell", 54: "Norris", 58: "Leclerc",
    59: "Gasly", 62: "Albon", 70: "Nair", 71: "Tremblay", 77: "Senna", 80: "Zhou", 83: "Correa",
    90: "Schumacher", 94: "Tsunoda", 102: "Jackson", 109: "Button", 110: "Coulthard",
    112: "Piastri", 113: "Lawson", 116: "Verschoor", 123: "Fittipaldi", 125: "Webber",
    126: "Villeneuve", 127: "Mayer", 132: "Sargeant", 136: "Doohan", 137: "Cordeel",
    138: "Hauger", 145: "Maloney", 146: "Martins", 147: "Bearman", 148: "Crawford", 149: "Hadjar",
    152: "Stanek", 153: "Maini", 156: "Leigh", 157: "Tonizza", 158: "Opmeer", 159: "Blakeley",
    160: "Aron", 161: "Bortoleto", 162: "Colapinto", 163: "Barnard", 164: "Dürksen",
    165: "Antonelli", 166: "Miyata", 167: "Villagómez", 168: "O’Sullivan", 169: "Marti",
    170: "Hayes", 171: "Pearce", 172: "Voisin", 173: "Zagazeta", 174: "Tsolov", 175: "Tramnitz",
    185: "Cortez",
}

NACIONALIDADES = {
    1: "Americana", 2: "Argentina", 3: "Australiana", 4: "Austríaca", 5: "Azerbaijana",
    6: "Bareinita", 7: "Belga", 8: "Boliviana", 9: "Brasileira", 10: "Britânica", 11: "Búlgara",
    12: "Camaronesa", 13: "Canadense", 14: "Chilena", 15: "Chinesa", 16: "Colombiana",
    17: "Costarriquenha", 18: "Croata", 19: "Cipriota", 20: "Tcheca", 21: "Dinamarquesa",
    22: "Holandesa", 23: "Equatoriana", 24: "Inglesa", 25: "Emiradense", 26: "Estoniana",
    27: "Finlandesa", 28: "Francesa", 29: "Alemã", 30: "Ganesa", 31: "Grega",
    32: "Guatemalteca", 33: "Hondurenha", 34: "Honconguesa", 35: "Húngara", 36: "Islandesa",
    37: "Indiana", 38: "Indonésia", 39: "Irlandesa", 40: "Israelense", 41: "Italiana",
    42: "Jamaicana", 43: "Japonesa", 44: "Jordaniana", 45: "Kuwaitiana", 46: "Letã",
    47: "Libanesa", 48: "Lituana", 49: "Luxemburguesa", 50: "Malaia", 51: "Maltesa",
    52: "Mexicana", 53: "Monegasca", 54: "Neozelandesa", 55: "Nicaraguense",
    56: "Norte-irlandesa", 57: "Norueguesa", 58: "Omanense", 59: "Paquistanesa",
    60: "Panamenha", 61: "Paraguaia", 62: "Peruana", 63: "Polonesa", 64: "Portuguesa",
    65: "Catariana", 66: "Romena", 67: "Russa", 68: "Salvadorenha", 69: "Saudita",
    70: "Escocesa", 71: "Sérvia", 72: "Singapurense", 73: "Eslovaca", 74: "Eslovena",
    75: "Sul-coreana", 76: "Sul-africana", 77: "Espanhola", 78: "Sueca", 79: "Suíça",
    80: "Tailandesa", 81: "Turca", 82: "Uruguaia", 83: "Ucraniana", 84: "Venezuelana",
    85: "Barbadiana", 86: "Galesa", 87: "Vietnamita", 88: "Argelina", 89: "Bósnia",
    90: "Filipina",
}

EQUIPES = {
    0: "Mercedes", 1: "Ferrari", 2: "Red Bull Racing", 3: "Williams", 4: "Aston Martin",
    5: "Alpine", 6: "RB", 7: "Haas", 8: "McLaren", 9: "Sauber", 41: "F1 genérica",
    104: "Equipe personalizada", 129: "Konnersport", 142: "APXGP '24", 154: "APXGP '25",
    155: "Konnersport '24", 158: "ART GP '24", 159: "Campos '24", 160: "Rodin Motorsport '24",
    161: "AIX Racing '24", 162: "DAMS '24", 163: "Hitech '24", 164: "MP Motorsport '24",
    165: "Prema '24", 166: "Trident '24", 167: "Van Amersfoort Racing '24", 168: "Invicta '24",
    185: "Mercedes '24", 186: "Ferrari '24", 187: "Red Bull Racing '24", 188: "Williams '24",
    189: "Aston Martin '24", 190: "Alpine '24", 191: "RB '24", 192: "Haas '24",
    193: "McLaren '24", 194: "Sauber '24",
}

STATUS = {
    0: "inválido", 1: "inativo", 2: "na pista", 3: "terminou", 4: "não terminou",
    5: "desclassificado", 6: "não classificado", 7: "abandonou",
}

CLASSIFICATORIAS = {5, 6, 7, 8, 9}
CLASSIFICATORIAS_SPRINT = {10, 11, 12, 13, 14}

PNEUS = {7: "intermediário", 8: "chuva", 16: "macio", 17: "médio", 18: "duro"}

CLIMAS = {
    0: "céu limpo", 1: "poucas nuvens", 2: "nublado", 3: "chuva fraca", 4: "chuva forte",
    5: "tempestade",
}

SAFETY_CAR = {1: "safety car", 2: "safety car virtual"}

PUNICOES = {
    0: "drive-through", 1: "stop-and-go", 2: "perda de posições no grid", 3: "lembrete de punição",
    4: "punição de tempo", 5: "advertência", 6: "desclassificação",
    7: "retirado da volta de formação", 8: "parado por tempo demais", 9: "regra de pneus",
    10: "volta anulada", 11: "volta atual e próxima anuladas", 12: "volta anulada",
    13: "volta atual e próxima anuladas", 14: "volta atual e anterior anuladas",
    15: "volta atual e anterior anuladas", 16: "abandono", 17: "bandeira preta",
}

INFRACOES = {
    0: "bloquear andando devagar", 1: "bloquear andando na contramão",
    2: "dar ré na largada", 3: "colisão forte", 4: "colisão leve",
    5: "não devolver a posição após colisão", 6: "não devolver as posições após colisão",
    7: "ganhar tempo cortando curva", 8: "ultrapassar cortando curva",
    9: "ultrapassar vários carros cortando curva", 10: "cruzar a saída do pit",
    11: "ignorar bandeira azul", 12: "ignorar bandeira amarela", 13: "ignorar drive-through",
    14: "excesso de drive-throughs", 15: "drive-through pendente",
    16: "drive-through pendente nesta volta", 17: "excesso de velocidade no pit",
    18: "ficar parado por tempo demais", 19: "ignorar a regra de pneus",
    20: "excesso de punições", 21: "várias advertências", 22: "perto da desclassificação",
    23: "regra de pneus", 24: "regra de pneus", 25: "cortar curva", 26: "sair da pista",
    27: "ganhar pouco tempo saindo da pista", 28: "ganhar tempo saindo da pista",
    29: "ganhar muito tempo saindo da pista", 30: "andar encostado no muro",
    31: "usar flashback", 32: "voltar à pista pelo menu", 33: "bloquear o pit",
    34: "queimar a largada", 35: "bater durante o safety car",
    36: "ultrapassar durante o safety car", 37: "andar rápido demais no safety car",
    38: "andar rápido demais no safety car virtual", 39: "andar devagar na volta de formação",
    40: "parar no lugar errado na volta de formação", 41: "falha mecânica", 42: "dano terminal",
    43: "ficar longe demais do safety car", 44: "bandeira preta",
    45: "não cumprir stop-and-go", 46: "não cumprir drive-through",
    47: "troca de componente do motor", 48: "troca de câmbio",
    49: "mudança em parque fechado", 50: "punição de grid da liga", 51: "punição por repetir",
    52: "ganho ilegal de tempo", 53: "parada obrigatória", 54: "atributo atribuído",
}

PARTES = {
    "asa_dianteira_esq": "asa dianteira esquerda", "asa_dianteira_dir": "asa dianteira direita",
    "asa_traseira": "asa traseira", "assoalho": "assoalho", "difusor": "difusor",
    "lateral": "lateral",
}


def nome(tabela, codigo):
    """Nome do código, ou o próprio número quando o jogo manda algo novo."""
    if codigo is None:
        return "?"
    return tabela.get(codigo, f"desconhecido ({codigo})")
