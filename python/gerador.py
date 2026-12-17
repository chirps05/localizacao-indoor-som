import numpy as np
from scipy.signal import windows

from config import *

# Gera o chirp LFM de cada tweeter e o quadro de um ciclo, que a placa toca em laço.


def chirp_de(tweeter, fs=taxa_amostragem):
    """Chirp de subida na banda do tweeter, com janela de Tukey e amplitude 1.
    É o sinal tocado (vezes volume e ganho) e também a referência da correlação."""
    f0, f1 = tweeter["banda"]
    t = np.arange(int(round(duracao_chirp * fs))) / fs
    k = (f1 - f0) / duracao_chirp                        # inclinação da rampa, Hz/s
    s = np.cos(2 * np.pi * (f0 * t + k * t ** 2 / 2))
    return s * windows.tukey(len(t), alfa_tukey)


def montar_quadro():
    """Um ciclo (amostras x canais): os três chirps juntos no início, cada um no seu canal,
    depois silêncio até completar 0,3 s."""
    q = np.zeros((duracao_ciclo_amostras, canais_saida))
    for tw in tweeters:
        chirp = chirp_de(tw) * volume * tw["ganho"]
        q[:len(chirp), tw["canal"]] = np.clip(chirp, -1.0, 1.0)
    return q


quadro = montar_quadro()
