"""Dados fixos do cenário medieval: aldeias, senhores, nomes, tecnologias do viajante e o diário dele.

O cenário é um vale do norte da Inglaterra em 1326. As quatro aldeias começam com mil pessoas
e cada uma tem o seu senhor feudal. Só Ashford recebe o viajante.
"""
from __future__ import annotations

START_YEAR = 1326
YEARS = 50
MONTHS = YEARS * 12

MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto",
         "setembro", "outubro", "novembro", "dezembro"]


def M(year: int, month: int = 1) -> int:
    """Índice do mês na simulação (0 = janeiro de 1326)."""
    return (year - START_YEAR) * 12 + (month - 1)


def data_txt(m: int) -> str:
    return f"{MESES[m % 12]} de {START_YEAR + m // 12}"


# Mapa em tiles de 16 px
MAP_W, MAP_H = 400, 280

VILLAGES = [
    {"key": "vc", "name": "Ashford", "pop": 1000, "center": (198, 125), "plots": 800, "kind": "aldeia",
     "lord": 0.55, "fish": 0.02, "senhor": "Sir Walter Ashby",
     "desc": "Aldeia de lavradores no vale do rio, senhorio de Sir Walter Ashby, um cavaleiro velho e endividado. "
             "Aqui chega o viajante."},
    {"key": "pn", "name": "Blackmoor", "pop": 1000, "center": (335, 50), "plots": 420, "kind": "castelo",
     "lord": 1.0, "fish": 0.0, "senhor": "Barão Roderick",
     "desc": "Senhorio do Barão Roderick, com castelo na charneca e servos presos à terra."},
    {"key": "rb", "name": "Ferrybridge", "pop": 1000, "center": (107, 224), "plots": 420, "kind": "porto",
     "lord": 0.6, "fish": 0.18, "senhor": "Lady Matilda Fenwick",
     "desc": "Vila de barqueiros e pescadores na ponte do rio, governada pela viúva Lady Matilda, que cobra a portagem."},
    {"key": "ma", "name": "Highcombe", "pop": 1000, "center": (47, 58), "plots": 420, "kind": "mosteiro",
     "lord": 0.7, "fish": 0.0, "senhor": "Abade Godfrey",
     "desc": "Terras da abadia de Highcombe. O Abade Godfrey é o senhor; os monges copiam livros e cobram o dízimo."},
]
VKEYS = [v["key"] for v in VILLAGES]

# Contato de cada aldeia com Ashford (quanto as novidades chegam lá)
CONTACT = {"pn": 0.45, "rb": 1.4, "ma": 1.0}

NOMES_M = ["John", "William", "Thomas", "Richard", "Robert", "Hugh", "Walter", "Roger", "Henry", "Geoffrey",
           "Ralph", "Adam", "Simon", "Nicholas", "Peter", "Gilbert", "Stephen", "Alan", "Osbert", "Wat",
           "Martin", "Hamo", "Reginald", "Laurence", "Philip", "Edmund", "Gervase", "Miles", "Odo", "Alfred",
           "Godwin", "Bartholomew", "Jordan", "Elias", "Ivo", "Lambert"]
NOMES_F = ["Alice", "Agnes", "Joan", "Matilda", "Emma", "Isabel", "Margery", "Cecily", "Edith", "Beatrice",
           "Juliana", "Avice", "Maud", "Sybil", "Christina", "Eleanor", "Lucy", "Rose", "Felicia", "Mabel",
           "Amice", "Hawise", "Petronilla", "Idonea", "Margaret", "Katherine", "Elena", "Johanna", "Denise",
           "Alys", "Gunilda", "Edeline"]
SOBRENOMES = ["Miller", "Smith", "Carter", "Fletcher", "Thatcher", "Baker", "Webb", "Cooper", "Fisher", "Shepherd",
              "Ward", "Reeve", "Hayward", "Walker", "Turner", "Atwood", "Brook", "Hill", "Green", "Barker",
              "Tanner", "Wright", "Cook", "Hayes", "Marsh", "Fowler", "Chandler", "Mason", "Croft", "Lane",
              "Pike", "Dyer", "Hobb", "Bywater", "Underhill", "Fenn"]

# Títulos que fazem parte do nome (não viram sobrenome dos filhos)
TITULOS = ("Padre", "Barão", "Abade", "Sir", "Lady")

# Ofícios: código -> nome
JOBS = {
    "lavrador": "lavrador(a)", "pastor": "pastor(a)", "pescador": "pescador(a)", "ferreiro": "ferreiro",
    "carpinteiro": "carpinteiro", "tecelao": "tecelã(o)", "oleiro": "oleiro(a)", "moleiro": "moleiro",
    "padre": "padre", "monge": "monge", "soldado": "soldado", "nobre": "nobre", "mercador": "mercador(a)",
    "curandeiro": "curandeira(o)", "saboeiro": "saboeiro(a)", "vidreiro": "oculista", "mestre": "mestre-escola",
    "impressor": "impressor(a)", "enfermeiro": "enfermeira(o)", "medico": "médica(o)", "engenheiro": "engenheira(o)",
    "pedreiro": "pedreiro", "viajante": "viajante do tempo",
}

# Tecnologias que o viajante reproduz. m = mês em que Ashford adota.
# efeitos: farm (colheita), health (mortalidade adulta), child (mortalidade <5 anos), birth (morte no parto),
#          plague (peste), craft (valor do artesanato), trade (comércio), defense (defesa), lit (alfabetização),
#          store (perda de comida e efeito da fome), spread (velocidade com que as ideias se espalham)
# produto: o que a aldeia passa a produzir (usado no balanço de cada década)
TECHS = [
    {"key": "agua", "nome": "Água fervida e soro caseiro", "m": M(1326, 6),
     "texto": "Daniel ensina a ferver a água do rio e a dar às crianças com diarreia uma mistura de água, sal e mel. "
              "Os anciãos riem. As mães, não: no fim do verão, menos crianças são enterradas.",
     "ef": {"child": 0.74, "health": 0.96}, "vida": "Água fervida antes de beber; soro de sal e mel para as crianças.",
     "dif": 0.9, "produto": "soro caseiro"},
    {"key": "rotacao", "nome": "Rotação de quatro campos", "m": M(1327, 3),
     "texto": "Em vez de deixar um campo descansando, Daniel propõe alternar trigo, nabo, cevada e trevo. "
              "O gado come o nabo no inverno e o estrume volta para a terra.",
     "ef": {"farm": 1.32}, "vida": "Nabo e trevo no inverno: o gado não precisa mais ser abatido antes da neve.",
     "dif": 1.0, "produto": "nabo e trevo de forragem"},
    {"key": "arado", "nome": "Arado de aiveca e coalheira de cavalo", "m": M(1327, 9),
     "texto": "Com o ferreiro Bennet, Daniel desenha uma coalheira acolchoada para o cavalo puxar sem se enforcar "
              "e um arado que vira a terra. Um homem e um cavalo passam a lavrar o que antes pedia quatro bois.",
     "ef": {"farm": 1.14}, "vida": "Cavalos de tração no lugar dos bois.", "dif": 1.0, "produto": "arados de aiveca"},
    {"key": "sabao", "nome": "Sabão e lavar as mãos", "m": M(1328, 4),
     "texto": "Cinza de lenha, água e gordura viram sabão. Daniel convence a curandeira Agnes a lavar as mãos "
              "antes de cada parto. Ela não entende o porquê, mas vê as mães sobreviverem.",
     "ef": {"health": 0.88, "birth": 0.45, "child": 0.88, "plague": 0.9, "craft": 1.05}, "predio": "saboaria",
     "jobs": ["saboeiro"], "vida": "Sabão em casa e mãos lavadas antes de comer e de partejar.", "dif": 0.8,
     "produto": "sabão"},
    {"key": "latrinas", "nome": "Latrinas longe do poço", "m": M(1328, 8),
     "texto": "Cavam-se latrinas longe do poço e o lixo passa a ser enterrado fora da aldeia. "
              "As febres de verão diminuem e ninguém sabe dizer exatamente por quê, menos Daniel.",
     "ef": {"health": 0.93, "child": 0.9}, "vida": "Latrinas cavadas longe da água.", "dif": 0.6},
    {"key": "carrinho", "nome": "Carrinho de mão e roldanas", "m": M(1328, 11),
     "texto": "Uma roda, duas varas e uma caixa: o carrinho de mão. Com roldanas, dois homens erguem a viga que "
              "antes pedia oito. Bennet acha tão simples que fica ofendido por ninguém ter pensado nisso antes.",
     "ef": {"farm": 1.03, "craft": 1.05}, "vida": "Carrinhos de mão levando estrume, pedra e trigo.", "dif": 1.0,
     "produto": "carrinhos de mão e roldanas"},
    {"key": "adubo", "nome": "Cal, cinza e adubo verde", "m": M(1329, 3),
     "texto": "Daniel queima calcário para corrigir a terra azeda, espalha cinza e enterra o trevo ainda verde. "
              "Os campos do lado norte, que nunca deram nada, dão trigo.",
     "ef": {"farm": 1.08}, "vida": "Montes de cal e de estrume curtido na beira dos campos.", "dif": 0.9},
    {"key": "engrenagens", "nome": "Moinho d'água com engrenagens", "m": M(1330, 2),
     "texto": "O velho moinho ganha rodas dentadas de carvalho. Agora a força do rio mói o grão, serra tábuas "
              "e bate o pano. Braços que moíam à mão ficam livres para outros ofícios.",
     "ef": {"farm": 1.07, "craft": 1.12}, "predio": "serraria", "jobs": ["moleiro", "carpinteiro"],
     "vida": "O moinho serra madeira: casas com tábuas, mesas e camas de verdade.", "dif": 0.9,
     "produto": "tábuas serradas"},
    {"key": "escola", "nome": "Escola de letras e números", "m": M(1331, 3),
     "texto": "Daniel abre uma escola no celeiro velho que Sir Walter cedeu. Ensina os números de zero a nove, contas "
              "de dividir e as letras. O Padre Anselm acha um perigo camponeses lerem. Eleanor, de 17 anos, aprende tudo primeiro.",
     "ef": {"lit": 1.0}, "predio": "escola", "jobs": ["mestre"],
     "vida": "As crianças vão à escola pela manhã e ao campo à tarde.", "dif": 0.5},
    {"key": "leite", "nome": "Leite fervido e queijo curado", "m": M(1331, 7),
     "texto": "Leite fervido antes de ir para as crianças, e o que sobra vira queijo curado em cave fria. "
              "Os bebês desmamados param de morrer de diarreia de verão.",
     "ef": {"child": 0.92, "store": 0.95}, "vida": "Queijos curados pendurados na despensa.", "dif": 0.9,
     "produto": "queijo curado"},
    {"key": "contabilidade", "nome": "Contas, pesos e medidas", "m": M(1331, 10),
     "texto": "Partidas dobradas, uma balança aferida e uma vara de medida igual para todos. "
              "Os mercadores de Ferrybridge descobrem que em Ashford ninguém é enganado no peso.",
     "ef": {"trade": 1.3, "craft": 1.05}, "jobs": ["mercador"], "vida": "Feira com pesos e medidas iguais para todos.",
     "dif": 1.0},
    {"key": "oculos", "nome": "Lentes e óculos", "m": M(1332, 5),
     "texto": "Areia, cinza e muito fogo: o vidro sai turvo, depois claro. Polidas, as lentes viram óculos. "
              "O tecelão de 60 anos, quase cego, volta a trabalhar.",
     "ef": {"craft": 1.14, "trade": 1.05}, "predio": "vidraria", "jobs": ["vidreiro"],
     "vida": "Velhos de óculos continuam no ofício.", "dif": 0.7, "produto": "óculos e vidro claro"},
    {"key": "colmeia", "nome": "Colmeias de quadros", "m": M(1332, 8),
     "texto": "Caixas de madeira com quadros que se tiram sem matar o enxame. O mel triplica, e a cera vira "
              "velas que não fazem fumaça preta como o sebo.",
     "ef": {"craft": 1.04, "store": 0.96}, "vida": "Mel na mesa e velas de cera à noite.", "dif": 0.9,
     "produto": "mel e velas de cera"},
    {"key": "roca", "nome": "Roda de fiar e tear de pedal", "m": M(1333, 3),
     "texto": "A roda de fiar e o tear de pedal multiplicam o pano. Ashford passa a vender tecido "
              "em Ferrybridge, e o dinheiro começa a circular.",
     "ef": {"craft": 1.3, "trade": 1.1}, "predio": "tecelagem", "jobs": ["tecelao"],
     "vida": "Roupas de linho e lã fina; mais de uma muda por pessoa.", "dif": 1.0, "produto": "tecido fino"},
    {"key": "palicada", "nome": "Paliçada e vigias", "m": M(1333, 10),
     "texto": "Os cavaleiros do Barão Roderick rondam a aldeia, de olho nos celeiros cheios. "
              "Daniel desenha uma paliçada de troncos com torres de vigia, e Sir Walter paga a madeira.",
     "ef": {"defense": 1.5}, "vida": "Vigias na paliçada à noite.", "dif": 0.4},
    {"key": "vacina", "nome": "Vacina da varíola", "m": M(1335, 4),
     "texto": "Daniel encontra numa vaca as bolhas da varíola bovina. Com uma agulha, passa o pus para o braço "
              "das crianças. É o seu maior risco: se uma morrer, ele morre junto. Nenhuma morre.",
     "ef": {"pox": 1.0}, "vida": "Toda criança tem a marquinha da vacina no braço.", "dif": 0.7, "produto": "vacina"},
    {"key": "tijolos", "nome": "Forno de tijolos e telhas", "m": M(1336, 9),
     "texto": "Um forno de barro alto queima tijolos e telhas vermelhas. As casas de palha, que pegavam fogo "
              "e escondiam ratos, vão sendo trocadas por casas de alvenaria com chaminé.",
     "ef": {"health": 0.95, "plague": 0.85, "craft": 1.05, "houses": 1.0}, "predio": "olaria",
     "jobs": ["oleiro", "pedreiro"], "vida": "Casas de tijolo, telha vermelha e chaminé: fumaça fora de casa.",
     "dif": 0.9, "produto": "tijolos e telhas"},
    {"key": "papel", "nome": "Papel de trapos", "m": M(1337, 8),
     "texto": "Trapos de linho apodrecidos, batidos pelo moinho, viram uma pasta que seca em folhas. "
              "O pergaminho de Highcombe custa um bezerro por livro; o papel de Ashford custa trapos velhos.",
     "ef": {"lit": 1.2, "craft": 1.04}, "jobs": ["impressor"], "vida": "Folhas de papel baratas para escrever e fazer contas.",
     "dif": 0.7, "produto": "papel de trapos"},
    {"key": "imprensa", "nome": "Prensa de tipos móveis", "m": M(1338, 5),
     "texto": "Letras de chumbo fundidas uma a uma, tinta de óleo de linhaça e uma prensa de lagar. "
              "Em um mês, Ashford imprime mais páginas do que a abadia de Highcombe copiou em dez anos.",
     "ef": {"lit": 2.0, "craft": 1.15, "spread": 2.0}, "predio": "tipografia", "jobs": ["impressor"],
     "vida": "Cartilhas e almanaques em quase toda casa.", "dif": 0.6, "produto": "livros e cartilhas impressos"},
    {"key": "alcool", "nome": "Alambique e álcool para feridas", "m": M(1339, 7),
     "texto": "Um alambique de cobre destila o vinho fraco até virar um líquido que queima. Daniel não o bebe: "
              "lava com ele as feridas e os instrumentos da parteira.",
     "ef": {"health": 0.95, "birth": 0.85}, "vida": "Um frasco de álcool em cada casa para limpar feridas.", "dif": 0.6,
     "produto": "álcool destilado"},
    {"key": "moinho_vento", "nome": "Moinho de vento", "m": M(1340, 3),
     "texto": "No alto da colina, um moinho de vento com velas de lona gira mesmo quando o rio está baixo.",
     "ef": {"farm": 1.05, "craft": 1.05}, "predio": "moinho_vento", "jobs": ["moleiro"],
     "vida": "Pão de farinha fina todos os dias.", "dif": 1.0},
    {"key": "aco", "nome": "Aço e alto-forno", "m": M(1340, 9),
     "texto": "Bennet e Daniel erguem um forno alto com fole movido pelo moinho. Sai ferro fundido e, refinado, aço. "
              "Foices, pregos, serras e arados duram anos em vez de meses.",
     "ef": {"farm": 1.1, "craft": 1.2, "defense": 1.3}, "predio": "forja_alta", "jobs": ["ferreiro"],
     "vida": "Ferramentas de aço em todas as casas.", "dif": 0.5, "produto": "ferramentas de aço"},
    {"key": "conservas", "nome": "Conservas em jarros e defumação", "m": M(1341, 2),
     "texto": "Jarros de barro vidrado, fervidos e lacrados com cera, guardam legumes por um ano. Peixe e carne "
              "vão para o fumeiro. Pela primeira vez, a fome de fim de inverno tem remédio.",
     "ef": {"store": 0.75, "farm": 1.03}, "vida": "Despensas com jarros lacrados e carne defumada.", "dif": 0.8,
     "produto": "conservas e defumados"},
    {"key": "hospital", "nome": "Hospital e enfermeiras", "m": M(1342, 4),
     "texto": "Agnes abre um hospital com camas separadas, panos fervidos e janelas abertas. "
              "Treina vinte mulheres como enfermeiras. Doentes de outras aldeias começam a chegar.",
     "ef": {"health": 0.88, "child": 0.9, "birth": 0.7, "plague": 0.9}, "predio": "hospital",
     "jobs": ["enfermeiro", "curandeiro"], "vida": "Doente vai ao hospital, não ao benzedor.", "dif": 0.5},
    {"key": "bomba", "nome": "Bomba d'água e chafariz", "m": M(1343, 3),
     "texto": "Uma bomba de pistão, feita com cano de chumbo e couro, leva água limpa do poço fundo "
              "a um chafariz na praça. Acabam as filas no rio.",
     "ef": {"health": 0.94, "child": 0.92}, "vida": "Água limpa no chafariz da praça.", "dif": 0.6},
    {"key": "polvora", "nome": "Pólvora", "m": M(1344, 6),
     "texto": "Sitiado, Daniel faz o que jurou não fazer: salitre do estrume, enxofre e carvão. "
              "Três canos de ferro amarrados com aros de aço trovejam sobre o acampamento inimigo.",
     "ef": {"defense": 2.4}, "predio": "bateria", "vida": "Os canhões da muralha só disparam em festa.",
     "dif": 0.0, "segredo": M(1361, 1), "produto": "pólvora e canhões"},
    {"key": "relogio", "nome": "Relógio mecânico da praça", "m": M(1345, 2),
     "texto": "Um peso, uma roda de escape e um sino: o relógio da praça bate as horas. O trabalho, a escola "
              "e a feira passam a ter hora marcada. Os velhos dizem que agora até o tempo tem dono.",
     "ef": {"craft": 1.05, "trade": 1.05}, "vida": "O sino do relógio marca as horas do dia.", "dif": 0.6,
     "produto": "relógios mecânicos"},
    {"key": "muralha", "nome": "Muralha de pedra", "m": M(1345, 8),
     "texto": "Depois do cerco, a paliçada vira muralha de pedra e cal, com torres e portões.",
     "ef": {"defense": 1.5}, "vida": "Muralha de pedra com portões fechados à noite.", "dif": 0.5},
    {"key": "ratos", "nome": "Guerra aos ratos", "m": M(1346, 3),
     "texto": "Daniel sabe o que vem em 1348. Manda erguer celeiros de pedra, queimar a palha velha, "
              "criar gatos em cada casa e lavar a roupa com água fervente. Chamam-no de louco dos ratos.",
     "ef": {"plague": 0.45, "health": 0.97, "store": 0.9}, "predio": "celeiro",
     "vida": "Gatos em toda casa; grãos em celeiros de pedra.", "dif": 0.2},
    {"key": "quarentena", "nome": "Quarentena e lazareto", "m": M(1347, 10),
     "texto": "Quem chega de fora espera quarenta dias num lazareto de tendas, fora da muralha. "
              "Mercadores reclamam. Daniel não cede.",
     "ef": {"plague": 0.42}, "predio": "lazareto", "vida": "Quem vem de longe passa pela quarentena.", "dif": 0.0,
     "segredo": M(1350, 1)},
    {"key": "pararaios", "nome": "Para-raios e brigada de incêndio", "m": M(1349, 6),
     "texto": "Uma vara de ferro no alto da igreja, ligada à terra por um cabo, e baldes de couro em cada rua. "
              "Quando o raio cai na torre e nada pega fogo, o novo padre declara milagre. Daniel não discute.",
     "ef": {"health": 0.98}, "vida": "Baldes de couro pendurados em cada esquina.", "dif": 0.5},
    {"key": "luneta", "nome": "Luneta", "m": M(1350, 10),
     "texto": "Duas lentes num tubo de couro. Os vigias da muralha veem cavaleiros a duas léguas, e os barqueiros "
              "leem os sinais da margem oposta. Daniel aponta para a Lua uma única vez, e esconde o que viu.",
     "ef": {"defense": 1.1, "trade": 1.04}, "vida": "Vigias com luneta nas torres.", "dif": 0.5, "produto": "lunetas"},
    {"key": "penicilina", "nome": "Extrato de bolor (penicilina rudimentar)", "m": M(1352, 2),
     "texto": "Depois de anos testando bolores de pão e de melão, Clara e o pai obtêm um caldo que mata "
              "a infecção em feridas. Não é a penicilina de 2026, mas salva pernas e mães.",
     "ef": {"health": 0.9, "birth": 0.72, "child": 0.92}, "vida": "Feridas tratadas com caldo de bolor.", "dif": 0.4,
     "produto": "remédio de bolor"},
    {"key": "foral", "nome": "Carta de burgo e conselho eleito", "m": M(1353, 3),
     "texto": "Endividado, o jovem Sir Edmund, filho de Sir Walter, vende aos moradores a carta de burgo. Ashford vira "
              "vila livre e, pela primeira vez, os moradores elegem um conselho. Daniel recusa ser juiz: diz que o futuro "
              "não deve mandar no presente.",
     "ef": {"trade": 1.2, "defense": 1.1, "attract": 1.5}, "vida": "Conselho eleito por todos os chefes de família.",
     "dif": 0.0},
    {"key": "canal", "nome": "Canais de irrigação", "m": M(1354, 5),
     "texto": "Comportas, valas niveladas com mangueira de água e um mapa do terreno. Os campos secos do leste "
              "passam a dar duas colheitas.", "ef": {"farm": 1.12}, "vida": "Horta irrigada o ano inteiro.", "dif": 0.8},
    {"key": "vidro_janela", "nome": "Vidro de janela e estufas", "m": M(1355, 9),
     "texto": "O vidro, agora em placas, fecha janelas e cobre estufas. Couve e alface no meio do inverno, "
              "e casas claras sem o frio entrando.",
     "ef": {"farm": 1.04, "health": 0.98}, "vida": "Janelas de vidro: luz dentro de casa no inverno.", "dif": 0.6,
     "produto": "vidro de janela"},
    {"key": "bussola", "nome": "Bússola, mapas e carroças de eixo móvel", "m": M(1356, 4),
     "texto": "Agulha magnetizada, mapas em escala e carroças que fazem curva. As caravanas de Ashford "
              "chegam ao porto de York em quatro dias.", "ef": {"trade": 1.4},
     "vida": "Mercadorias de longe: sal, peixe seco, especiarias.", "dif": 0.9, "produto": "bússolas e mapas"},
    {"key": "universidade", "nome": "Escola de medicina e engenharia", "m": M(1360, 9),
     "texto": "Clara, já médica, e Thomas, engenheiro, abrem uma escola de medicina e engenharia. "
              "Estudantes chegam de Oxford, da Escócia e de Flandres.",
     "ef": {"health": 0.93, "birth": 0.8, "lit": 1.5, "craft": 1.1, "spread": 1.5},
     "predio": "universidade", "jobs": ["medico", "engenheiro"], "vida": "Os filhos dos lavradores podem estudar para médico.",
     "dif": 0.3},
    {"key": "vapor", "nome": "Máquina a vapor de bombear", "m": M(1365, 6),
     "texto": "Um cilindro de bronze, um pistão e uma caldeira: a primeira máquina a vapor do mundo bombeia água "
              "das minas e dos canais, mais de três séculos antes do tempo.",
     "ef": {"farm": 1.06, "craft": 1.25}, "predio": "maquina_vapor", "jobs": ["engenheiro"],
     "vida": "O apito da máquina marca o começo do trabalho.", "dif": 0.2, "produto": "máquinas a vapor"},
    {"key": "livro", "nome": "O Livro do Amanhã", "m": M(1368, 4),
     "texto": "Daniel termina o Livro do Amanhã: tudo o que lembra de medicina, agricultura, física e química, "
              "em mil páginas impressas. As receitas de armas, ele queima antes de imprimir.",
     "ef": {"spread": 2.0, "lit": 1.2}, "vida": "O Livro do Amanhã é lido em voz alta nas noites de inverno.", "dif": 0.7},
]
TECH_BY_KEY = {t["key"]: t for t in TECHS}

VIDA_BASE = [
    "Casa de troncos e palha, um só cômodo, chão de terra; dormem todos juntos perto do fogo.",
    "Pão escuro de centeio, caldo de couve, raramente carne.",
    "Trabalho do nascer ao pôr do sol; o senhor fica com parte da colheita.",
    "Quase ninguém sabe ler; as notícias chegam pelo padre e pelos mercadores.",
]

# Diário do viajante (entradas fixas; as que dependem do resultado da simulação ficam em sim.py)
DIARIO = [
    (M(1326, 4), "Dia 1, ou o que seja. Eu estava fotografando as ruínas de um castelo no norte da Inglaterra, "
                 "veio uma tempestade e acordei num campo de centeio. O celular diz 20 de dezembro de 2026. "
                 "As pessoas aqui dizem que estamos no ano do Senhor de 1326."),
    (M(1326, 4), "Me prenderam no celeiro. Acham que sou espião escocês ou coisa do demônio por causa do zíper da jaqueta. "
                 "Falo inglês desde criança e entendo um terço do que dizem: é um inglês antigo, cheio de palavras que "
                 "só vi em Chaucer."),
    (M(1326, 5), "A curandeira, Agnes, convenceu o padre a me soltar. Tem 27 anos, olhos de quem não perde nada. "
                 "Uma menina da vizinhança está morrendo de diarreia. Eu sei o que fazer com isso."),
    (M(1326, 6), "Sir Walter, o senhor daqui, quis o meu celular para o tesouro dele. Dei, em troca da liberdade. "
                 "Ele olha para a tela apagada como quem olha para uma relíquia. Eu olho para ele como quem olha para um credor."),
    (M(1326, 7), "A bateria do celular acabou hoje, no cofre de Sir Walter. Morreram junto as fotos da minha mãe, da Marina, "
                 "do apartamento em São Paulo. Vou escrever tudo o que lembro num caderno antes que eu esqueça o futuro também."),
    (M(1326, 11), "Tentei voltar ao campo onde acordei em toda noite de tempestade. Nada. Acho que não existe volta."),
    (M(1327, 3), "Decidi: se vou viver aqui, vou fazer esta gente viver melhor. Começo pelo que mata mais: fome e água suja."),
    (M(1328, 2), "Sonhei com café. Acordei chorando. Agnes fingiu que não viu e me deu um caldo quente."),
    (M(1328, 10), "Sir Walter percebeu que a colheita dobrou e quis dobrar a parte dele. Mostrei as contas: se ele levar menos, "
                  "a aldeia planta mais e ele ganha mais no fim. Ele não entendeu, mas confiou. Gosto dele, apesar de tudo."),
    (M(1329, 5), "Casei com Agnes na porta da igreja, como se faz aqui. O Padre Anselm resmungou o sermão inteiro. "
                 "Eu, que nunca quis casar em 2026, casei em 1329."),
    (M(1330, 8), "Nasceu Clara. Lavei as mãos três vezes antes de segurá-la. Agnes riu de mim e depois lavou as dela."),
    (M(1331, 3), "Primeira aula. Vinte e três crianças e uma moça, Eleanor, que faz perguntas que os estagiários da minha "
                 "firma não faziam. Escrevi o zero no quadro e um velho saiu da sala dizendo que aquilo era o nada do diabo."),
    (M(1332, 1), "Faz seis anos. Ainda calculo a data no calendário de lá. Hoje a Marina faria 40 anos, "
                 "ou fará, daqui a 666 anos. Não sei mais conjugar a minha vida."),
    (M(1333, 6), "Nasceu Thomas. Gritou mais alto que o martelo do Bennet."),
    (M(1335, 4), "Hoje vacinei 140 crianças com pus de vaca. Se uma morrer, me queimam. Não dormi."),
    (M(1335, 6), "Nenhuma morreu. Uma mãe beijou minha mão na praça. Eu não sabia onde enfiar a cara."),
    (M(1337, 2), "Nasceu Arthur, o caçula. Agnes diz que ele tem o meu nariz do futuro."),
    (M(1338, 5), "Imprimimos a primeira página: o Pai-Nosso, para agradar o padre, e a tabuada, para agradar a mim."),
    (M(1340, 9), "O aço saiu bom. Bennet chorou. Eu também, mas de medo: sei o que o aço vira nas mãos erradas."),
    (M(1341, 7), "Arthur morreu de febre, quatro anos. Uma infecção que em 2026 se cura com um comprimido. "
                 "Eu sei a fórmula da penicilina e não sei fazê-la. De que serve saber o futuro?"),
    (M(1341, 9), "Prometi a Agnes, no túmulo do nosso filho, que vou achar o bolor certo. Nem que leve dez anos."),
    (M(1341, 12), "Morreu o Padre Anselm. No fim, pediu um dos meus óculos para ler a Bíblia impressa. Fizemos as pazes."),
    (M(1346, 3), "Faltam dois anos para a Peste Negra. Ninguém aqui sabe disso. Eu sei. É a pior coisa de saber o futuro: "
                 "saber exatamente quando vai doer."),
    (M(1348, 4), "Chegou. Um barqueiro de Ferrybridge com íngua no pescoço. Fechei os portões. Me odeiam. Que odeiem vivos."),
    (M(1348, 8), "Agnes foi a Ferrybridge cuidar dos doentes. Eu implorei. Ela disse: 'Tu ensinaste a lavar as mãos; "
                 "eu ensino a não deixar ninguém morrer sozinho'."),
    (M(1348, 9), "Agnes morreu. Enterrei-a com luvas, como ela pediria. Não sei escrever mais nada hoje."),
    (M(1350, 5), "Clara tem 19 anos e já opera melhor que eu. Thomas constrói moinhos de cabeça. Agnes estaria orgulhosa."),
    (M(1352, 2), "O caldo de bolor funcionou numa perna gangrenada. Onze anos depois do Arthur. Fui ao túmulo contar a ele."),
    (M(1353, 3), "Me ofereceram ser juiz da vila. Recusei. Já mudei demais este mundo; mandar nele seria demais."),
    (M(1356, 1), "Trinta anos aqui. Já vivi mais tempo em 1300 do que no século XXI. Às vezes sonho em inglês antigo."),
    (M(1360, 9), "Clara deu a aula inaugural da escola de medicina. Falou de micróbios como quem fala de vizinhos. "
                 "Os alunos acham que fui eu quem inventou os micróbios."),
    (M(1365, 6), "A máquina a vapor funcionou. Trezentos e cinquenta anos antes de Newcomen. Tenho medo do que vem "
                 "depois dela: fábricas, carvão, guerras maiores. Será que eu adiantei o melhor ou o pior?"),
    (M(1368, 4), "Terminei o Livro do Amanhã. Queimei as páginas sobre pólvora melhor, sobre canhões, sobre química de "
                 "guerra. Que descubram sozinhos, e tarde."),
    (M(1370, 3), "Estou velho, com 78 anos. Os joelhos doem quando chove, como doíam no meu avô. Peço para me levarem "
                 "ao campo onde acordei. Ainda espero a tempestade. Não espero mais voltar."),
    (M(1371, 9), "Última página. Fui feliz aqui. Tive Agnes, Clara, Thomas e Arthur. Não voltei para 2026, mas talvez "
                 "2026 chegue mais cedo, e melhor. Apaguem a lamparina, que eu vou dormir."),
]

# Personagens com papel na história: (chave, aldeia, nome, sexo, idade em 1326, ofício)
PERSONAGENS = [
    ("ines", "vc", "Agnes Miller", "F", 27, "curandeiro"),
    ("anselmo", "vc", "Padre Anselm", "M", 52, "padre"),
    ("bento", "vc", "Bennet Smith", "M", 38, "ferreiro"),
    ("leonor", "vc", "Eleanor Hayes", "F", 12, "lavrador"),
    ("walter", "vc", "Sir Walter Ashby", "M", 50, "nobre"),
    ("rodrigo", "pn", "Barão Roderick", "M", 38, "nobre"),
    ("matilda", "rb", "Lady Matilda Fenwick", "F", 41, "nobre"),
    ("goncalo", "ma", "Abade Godfrey", "M", 45, "monge"),
    ("vasco", "rb", "Hugh Boatwright", "M", 34, "mercador"),
]
