import numpy as np
from scipy.optimize import least_squares
from scipy.signal import correlate, find_peaks, hilbert

from config import *
from gerador import chirp_de

# Localização por diferença de tempo de chegada (TDOA).
# Os três chirps saem juntos e são gravados pelo mesmo microfone, com o mesmo relógio, então
# o atraso desconhecido do microfone sem fio (Wi-Fi) some nas diferenças d_B - d_A e d_C - d_A.
# Duas diferenças, duas incógnitas (x, y); a altura do microfone é fixa.

limiar_relativo = 0.25        # pico de A precisa ter pelo menos esta fração do maior pico
janela_m = 10.0               # metros: quanto B ou C podem se afastar da chegada de A
fracao_minima = 0.1           # B ou C abaixo desta fração do pico de A no ciclo: ciclo descartado
tolerancia_ciclos = 0.25      # metros: ciclos que diferem mais que isso entre si não são o mesmo ponto
recuo_m = 3.0                 # metros: quanto antes do pico mais forte o som direto pode estar


def referencias(fs):
    """Chirp de referência de cada tweeter, na taxa do microfone."""
    return {t["nome"]: chirp_de(t, fs) for t in tweeters}


def _envoltoria(x, ref):
    """Filtro casado (correlação com o chirp) e envoltória pela transformada de Hilbert."""
    return np.abs(hilbert(correlate(x, ref, mode="valid")))


def _primeiro_pico_em(env, centro, meia_largura, fs):
    """Pico do som direto numa janela: acha o pico mais forte e, até recuo_m antes dele,
    o primeiro pico que passe de limiar_pico x esse máximo (o direto chega antes da
    reflexão mais forte, mas nunca muito antes). Ruído longe do pico não engana."""
    a, b = max(int(centro - meia_largura), 0), min(int(centro + meia_largura), len(env))
    if b <= a:
        return None, 0.0
    m = a + int(np.argmax(env[a:b]))                      # o mais forte da janela
    recuo = int(recuo_m / velocidade_do_som * fs)
    a2 = max(m - recuo, a)
    trecho = env[a2:m + 1]
    limiar = limiar_pico * env[m]
    primeiro = int(np.argmax(trecho > limiar))
    largura = max(int(busca_topo_amostras * fs / taxa_amostragem), 1)
    topo = primeiro + int(np.argmax(trecho[primeiro:primeiro + largura]))
    return a2 + topo, trecho[topo]


def _abc():
    por_nome = {t["nome"]: t for t in tweeters}
    return por_nome["A"], por_nome["B"], por_nome["C"]


def diferencas(x, fs, refs=None):
    """Devolve (d_B - d_A, d_C - d_A, ciclos_usados, espalhamentos) em metros, ou None."""
    A, B, C = _abc()
    refs = refs if refs is not None else referencias(fs)
    ciclo = duracao_ciclo_segundos * fs
    meia = janela_m / velocidade_do_som * fs

    env_A = _envoltoria(x, refs["A"])
    env_B = _envoltoria(x, refs["B"])
    env_C = _envoltoria(x, refs["C"])
    if env_A.max() <= 0:
        return None
    picos, _ = find_peaks(env_A, height=limiar_relativo * env_A.max(), distance=int(0.8 * ciclo))

    # deriva do relógio do celular: o espaço entre dois A seguidos deveria ser exatamente um ciclo
    escala = 1.0
    if len(picos) >= 2:
        espacos = np.diff(picos)
        bons = espacos[np.abs(espacos - ciclo) < 0.1 * ciclo]
        if len(bons):
            escala = float(np.median(bons)) / ciclo

    difs_B, difs_C = [], []
    for p in picos:
        pA, vA = _primeiro_pico_em(env_A, p, meia, fs)
        pB, vB = _primeiro_pico_em(env_B, pA, meia, fs)
        pC, vC = _primeiro_pico_em(env_C, pA, meia, fs)
        if pB is None or pC is None or vB < fracao_minima * vA or vC < fracao_minima * vA:
            continue
        difs_B.append((pB - pA) / (fs * escala) * velocidade_do_som)
        difs_C.append((pC - pA) / (fs * escala) * velocidade_do_som)

    if not difs_B:
        return None

    # ciclos fisicamente impossíveis fora (a diferença nunca passa da distância entre os tweeters)
    pA_, pB_, pC_ = (np.array(t["posicao"]) for t in (A, B, C))
    max_B = float(np.linalg.norm(pA_ - pB_)) + 0.3
    max_C = float(np.linalg.norm(pA_ - pC_)) + 0.3
    pares = [(b, c) for b, c in zip(difs_B, difs_C) if abs(b) <= max_B and abs(c) <= max_C]
    if not pares:
        return None

    # fica com o maior grupo de ciclos que concordam entre si (dentro de tolerancia_ciclos)
    melhor = []
    for b0, c0 in pares:
        grupo = [(b, c) for b, c in pares if abs(b - b0) <= tolerancia_ciclos and abs(c - c0) <= tolerancia_ciclos]
        if len(grupo) > len(melhor):
            melhor = grupo
    if len(melhor) < 2 and len(pares) >= 2:
        return None                                       # nenhum par de ciclos concorda: lixo
    bs = np.array([b for b, _ in melhor])
    cs = np.array([c for _, c in melhor])
    return (float(np.median(bs)), float(np.median(cs)), len(melhor),
            (float(np.std(bs)), float(np.std(cs))))


def posicao_por_diferencas(dB_dA, dC_dA, z0, chute=None):
    """x e y (altura z0 fixa) que batem com as diferenças, por mínimos quadrados.
    Devolve (posicao, sobra_m): sobra é o maior resíduo, em metros."""
    A, B, C = _abc()
    pA, pB, pC = (np.array(t["posicao"], dtype=float) for t in (A, B, C))
    Lx, Ly = sala_dimensoes[0], sala_dimensoes[1]

    def residuos(p):
        ponto = np.array([p[0], p[1], z0])
        return [np.linalg.norm(ponto - pB) - np.linalg.norm(ponto - pA) - dB_dA,
                np.linalg.norm(ponto - pC) - np.linalg.norm(ponto - pA) - dC_dA]

    # vários pontos de partida: as hipérboles podem ter mais de um cruzamento
    chutes = [[Lx / 2, Ly / 2], [Lx / 4, Ly / 4], [3 * Lx / 4, Ly / 4], [Lx / 4, 3 * Ly / 4], [3 * Lx / 4, 3 * Ly / 4]]
    if chute is not None:
        chutes.insert(0, [float(chute[0]), float(chute[1])])
    melhor = None
    for c in chutes:
        c = np.clip(c, [0.01, 0.01], [Lx - 0.01, Ly - 0.01])
        r = least_squares(residuos, c, bounds=([0, 0], [Lx, Ly]))
        if melhor is None or r.cost < melhor.cost:
            melhor = r
    return np.array([melhor.x[0], melhor.x[1], z0]), float(np.abs(melhor.fun).max())
