# Configuração do sistema: chirps, tweeters, placa de som, localização e Unity.
# Distâncias em metros, no sistema da sala: origem num canto do chão, x ao longo da parede
# dos tweeters B e C, y para o fundo da sala, z para cima.


##______CHIRPS______##
taxa_amostragem = 48000        # Hz
duracao_chirp = 0.05           # s (2400 amostras)
alfa_tukey = 0.1               # fração do chirp nas rampas de entrada e saída (evita o estalo)
# Silêncio depois dos chirps, para o eco da sala morrer antes do ciclo seguinte
# (medido na sala: o eco cai abaixo de 10% do pico em ~130 ms na faixa de 8 a 11 kHz).
folga_segundos = 0.25
duracao_ciclo_segundos = duracao_chirp + folga_segundos       # 0,3 s
duracao_ciclo_amostras = int(round(taxa_amostragem * duracao_ciclo_segundos))


##______TWEETERS______##
sala_dimensoes = [6.88, 8.67, 3.675]     # largura x, profundidade y, altura z

# Os três tocam ao mesmo tempo, cada um na sua faixa de 2 kHz (FDMA): a correlação com o
# chirp de cada um separa os três sinais. As faixas ficam entre 5 e 11 kHz porque o tweeter
# piezo rende pouco abaixo de 5 kHz. O A está na saída REAR da placa, cerca de 15 dB mais
# fraca: fica com a faixa mais alta, onde o piezo rende mais, e com ganho 3.
# canal: 0 = FRONT L, 1 = FRONT R, 5 = REAR (placa USB 5.1). volume * ganho <= 1.
tweeters = [
    {"nome": "A", "posicao": [6.11, 8.28, 2.82], "banda": (9000, 11000), "canal": 5, "ganho": 3.0},
    {"nome": "B", "posicao": [0.86, 8.28, 2.82], "banda": (5000, 7000),  "canal": 0, "ganho": 3.0},
    {"nome": "C", "posicao": [0.86, 0.46, 2.82], "banda": (7000, 9000),  "canal": 1, "ganho": 1.0},
]


##_______FISICA______##
temperatura = 20.0                                   # °C, medir no dia
velocidade_do_som = 331.3 + 0.606 * temperatura     # m/s


##_______PLACA E MICROFONE______##
# Dispositivos procurados pelo NOME (palavras que aparecem nele; lista: python -m sounddevice).
saida_nome = "Alto-falantes USB Sound"   # placa USB configurada em 5.1 no Windows
microfone_nome = "WO Mic"                # celular com fone de ouvido, pelo app WO Mic (Wi-Fi)
canais_saida = 6
volume = 0.06        # amplitude do chirp antes do ganho. Volume do Windows fixo em 76.


##_____DETECÇÃO DO PICO____##
limiar_pico = 0.5              # o caminho direto é o primeiro pico acima de 50% do maior
busca_topo_amostras = 24       # depois de passar o limiar, procura o topo nestas amostras


##_____LOCALIZAÇÃO____##
altura_microfone = 1.30        # m, altura fixa do microfone: o sistema calcula só x e y
salto_maximo = 0.5             # m; pulo maior que isso de uma medida para a outra é recusado
recusas_maximas = 5            # depois de tantas recusas seguidas, aceita a posição nova


##_______UNITY______##
enviar_unity = True
ip_unity = "127.0.0.1"         # mesmo computador; outro PC: o IP dele na rede
porta_unity = 5005
