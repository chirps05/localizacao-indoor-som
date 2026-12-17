import threading

import numpy as np
import pyqtgraph as pg
import sounddevice as sd
from pyqtgraph.Qt import QtCore, QtWidgets
from scipy.signal import spectrogram, find_peaks

from config import *
from ancoras import ancoras
from gerador import quadro
from tdoa import referencias, diferencas, posicao_por_diferencas, _envoltoria, _primeiro_pico_em, janela_m
from entrada_audio import abrir_entrada, achar_saida
from envio_unity import enviar_posicao

# LOCALIZAÇÃO INDOOR POR SOM — programa principal.
#
# A placa USB toca em laço um ciclo de 0,3 s em que os três tweeters (A, B, C) emitem chirps
# LFM ao mesmo tempo, cada um na sua faixa. O microfone sem fio recebe; a correlação com cada
# chirp dá o instante de chegada de cada um; as DIFERENÇAS de chegada (B−A, C−A) dão a posição
# (x, y) por mínimos quadrados, com altura fixa. Como só diferenças entram, o atraso do
# microfone sem fio não importa. Um filtro de Kalman alisa a trajetória, e a posição vai para
# o Unity (UDP) e para o mapa da sala, na mesma janela.
#
#   python localizacao_indoor_som.py

##______AJUSTES______##
segundos_analisados = 1.0        # trecho usado em cada cálculo (3 ciclos de 0,3 s)
intervalo_ms = 150               # de quanto em quanto tempo calcula; o Kalman alisa entre um e outro

fs = taxa_amostragem
refs = referencias(fs)

##______ÁUDIO______##
# Anel de 4 s: o callback do microfone escreve, o cálculo lê o último segundo.
tamanho = int(4 * fs)
anel = np.zeros(tamanho)
pos = [0]
trava = threading.Lock()


def callback_entrada(indata, frames, tempo, status):
    with trava:
        idx = (pos[0] + np.arange(frames)) % tamanho
        anel[idx] = indata[:, 0]
        pos[0] = (pos[0] + frames) % tamanho


def ultimos(n):
    with trava:
        idx = (pos[0] - n + np.arange(n)) % tamanho
        return anel[idx].copy()


fluxo, entrada = abrir_entrada(microfone_nome, fs, callback_entrada)
nome_microfone = sd.query_devices(entrada, "input")["name"].strip()
print("microfone: [%d] %s a %d Hz" % (entrada, nome_microfone, fs))
saida = achar_saida(saida_nome)
print("saída: %s" % sd.query_devices(saida, "output")["name"].strip())
sd.play(quadro, samplerate=fs, device=saida, loop=True)

##______JANELA______##
app = pg.mkQApp("Localização indoor por som")
janela = QtWidgets.QWidget()
janela.setWindowTitle("Localização indoor por som — microfone: %s" % nome_microfone)
janela.resize(1400, 650)
layout = QtWidgets.QVBoxLayout(janela)
graficos = pg.GraphicsLayoutWidget()
layout.addWidget(graficos)

# espectrograma do microfone (coluna da esquerda, em cima)
grafico = graficos.addPlot(row=0, col=0, title="Espectrograma do microfone (últimos %.1f s)" % segundos_analisados)
grafico.setLabel("bottom", "Tempo (s)")
grafico.setLabel("left", "Frequência (Hz)")
bandas = [t["banda"] for t in tweeters]
faixa = (max(min(b[0] for b in bandas) - 3000, 0), min(max(b[1] for b in bandas) + 3000, fs // 2))
grafico.setXRange(-segundos_analisados, 0)
grafico.setYRange(*faixa)
imagem = pg.ImageItem()
grafico.addItem(imagem)
imagem.setLookupTable(pg.colormap.get("viridis").getLookupTable())
retangulo = QtCore.QRectF(-segundos_analisados, faixa[0], segundos_analisados, faixa[1] - faixa[0])

# correlação de cada chirp no último ciclo (coluna da esquerda, embaixo)
grafico_corr = graficos.addPlot(row=1, col=0, title="Correlação do último ciclo (0 = pico do A; traços = picos escolhidos)")
grafico_corr.setLabel("bottom", "Distância relativa ao A (m)")
grafico_corr.setLabel("left", "Correlação (norm.)")
grafico_corr.setYRange(0, 1.05)
grafico_corr.addLegend(offset=(-10, 10))
cores_corr = {"A": "#3987e5", "B": "#eb6834", "C": "#1baf7a"}
curvas_corr = {n: grafico_corr.plot(pen=pg.mkPen(c, width=1.5), name=n) for n, c in cores_corr.items()}
marcas_corr = {}
for n, c in cores_corr.items():
    marca = pg.InfiniteLine(angle=90, pen=pg.mkPen(c, width=1, style=QtCore.Qt.PenStyle.DashLine))
    grafico_corr.addItem(marca)
    marcas_corr[n] = marca

# mapa da sala vista de cima (coluna da direita, ocupa as duas linhas)
mapa = graficos.addPlot(row=0, col=1, rowspan=2, title="Sala vista de cima")
mapa.setLabel("bottom", "x (m)")
mapa.setLabel("left", "y (m)")
mapa.setAspectLocked(True)
Lx, Ly = sala_dimensoes[0], sala_dimensoes[1]
mapa.plot([0, Lx, Lx, 0, 0], [0, 0, Ly, Ly, 0], pen=pg.mkPen("#9aa0a6", width=2))
mapa.setXRange(-0.5, Lx + 0.5)
mapa.setYRange(-0.5, Ly + 0.5)


def rotulo(texto_rotulo, x, y, cor):
    item = pg.TextItem(texto_rotulo, color=cor, anchor=(0.5, 1.4))
    item.setPos(x, y)
    mapa.addItem(item)


for tw in tweeters:                                     # tweeters: triângulos amarelos
    x, y = tw["posicao"][0], tw["posicao"][1]
    mapa.plot([x], [y], pen=None, symbol="t", symbolSize=16, symbolBrush="#f3d25b")
    rotulo(tw["nome"], x, y, "#f3d25b")
for nome, a in ancoras.items():                         # âncoras: X laranja
    x, y = a["posicao"][0], a["posicao"][1]
    mapa.plot([x], [y], pen=None, symbol="x", symbolSize=16, symbolBrush="#f5923e")
    rotulo("âncora " + nome, x, y, "#f5923e")
bolinha = mapa.plot([], [], pen=None, symbol="o", symbolSize=20, symbolBrush="#2ecc71")   # microfone

graficos.ci.layout.setColumnStretchFactor(0, 3)
graficos.ci.layout.setColumnStretchFactor(1, 2)

forca = {"A": 0.0, "B": 0.0, "C": 0.0}


def texto_forca():
    return "   |   picos A %.0f  B %.0f  C %.0f dB" % (forca["A"], forca["B"], forca["C"])


def mostrar_correlacoes(x):
    """Desenha as três correlações em volta do último A achado, em metros relativos a ele."""
    envs = {n: _envoltoria(x, refs[n]) for n in ("A", "B", "C")}
    ciclo = int(duracao_ciclo_segundos * fs)
    picos, _ = find_peaks(envs["A"], height=0.25 * envs["A"].max(), distance=int(0.8 * ciclo))
    if len(picos) == 0:
        return
    p = int(picos[-1])
    meia = janela_m / velocidade_do_som * fs
    pA, _ = _primeiro_pico_em(envs["A"], p, meia, fs)
    a, b = max(int(pA - meia), 0), min(int(pA + meia), len(envs["A"]))
    eixo = (np.arange(a, b) - pA) / fs * velocidade_do_som
    for n in ("A", "B", "C"):
        trecho = envs[n][a:b]
        curvas_corr[n].setData(eixo, trecho / (trecho.max() + 1e-12))
        pos_n, _ = _primeiro_pico_em(envs[n], pA, meia, fs)
        marcas_corr[n].setValue((pos_n - pA) / fs * velocidade_do_som if pos_n is not None else 0)
        forca[n] = 20 * np.log10(trecho.max() / (np.median(envs[n]) + 1e-12))   # pico sobre o fundo


texto = QtWidgets.QLabel("esperando...")
texto.setStyleSheet("font-size: 18px;")
texto.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
layout.addWidget(texto)

anterior = [None]
recusas = [0]
candidato = [None]           # última medida recusada por pulo: se a próxima concordar, o pulo é real

##______FILTRO DE KALMAN (2D, velocidade constante)______##
usar_kalman = True
ruido_medida_m = 0.12        # incerteza típica de uma medida boa, em metros
aceleracao_m_s2 = 0.3        # quanto a pessoa muda de velocidade; maior = acompanha mais rápido, suaviza menos


class Kalman2D:
    """Estado [x, y, vx, vy]. Prevê a cada passo e corrige quando chega medida."""

    def __init__(self):
        self.x = None
        self.P = None

    def prever(self, dt, freio=1.0):
        """freio < 1 reduz a velocidade: usado quando não chega medida, para não ficar à deriva."""
        if self.x is None:
            return
        F = np.array([[1, 0, dt, 0], [0, 1, 0, dt], [0, 0, freio, 0], [0, 0, 0, freio]], dtype=float)
        q = aceleracao_m_s2 ** 2
        G = np.array([[dt ** 2 / 2, 0], [0, dt ** 2 / 2], [dt, 0], [0, dt]])
        self.x = F @ self.x
        self.P = F @ self.P @ F.T + G @ G.T * q

    def reiniciar(self, z, r=ruido_medida_m):
        """Pulo confirmado: recomeça no lugar novo, parado."""
        z = np.asarray(z, dtype=float)[:2]
        self.x = np.array([z[0], z[1], 0.0, 0.0])
        self.P = np.diag([r ** 2, r ** 2, 1.0, 1.0])

    def corrigir(self, z, r=ruido_medida_m):
        z = np.asarray(z, dtype=float)[:2]
        if self.x is None:
            self.reiniciar(z, r)
            return self.x[:2]
        H = np.array([[1, 0, 0, 0], [0, 1, 0, 0]], dtype=float)
        R = np.eye(2) * r ** 2
        S = H @ self.P @ H.T + R
        K = self.P @ H.T @ np.linalg.inv(S)
        self.x = self.x + K @ (z - H @ self.x)
        self.P = (np.eye(4) - K @ H) @ self.P
        return self.x[:2]

    def posicao(self):
        return None if self.x is None else self.x[:2]


kalman = Kalman2D()


def publicar(p, sobra=0.0):
    """Manda a posição para o Unity e move a bolinha verde no mapa."""
    if enviar_unity:
        enviar_posicao(p, sobra)
    bolinha.setData([p[0]], [p[1]])


def publicar_previsao():
    """Sem medida boa neste passo: publica a previsão do Kalman, freando, para não ficar à deriva."""
    if not usar_kalman or kalman.posicao() is None:
        return
    kalman.prever(0.0, freio=0.9)   # o passo no tempo já foi dado em atualizar(); aqui só freia aos poucos
    xy = kalman.posicao()
    publicar(np.array([xy[0], xy[1], altura_microfone]))


def atualizar():
    x = ultimos(int(segundos_analisados * fs))
    nivel = float(np.abs(x).max())
    f, t, S = spectrogram(x, fs=fs, nperseg=256, noverlap=192)
    linhas = (f >= faixa[0]) & (f <= faixa[1])
    imagem.setImage(10 * np.log10(S[linhas].T + 1e-20), autoLevels=False, levels=(-140, -60))
    imagem.setRect(retangulo)

    aviso = "  SATUROU: abaixe o volume no config ou no app do microfone" if nivel > 0.9 else ""
    mostrar_correlacoes(x)
    if usar_kalman:
        kalman.prever(intervalo_ms / 1000.0)
    r = diferencas(x, fs, refs)
    if r is None or r[2] < 2:
        texto.setText("sem chirps suficientes | nível %.2f%s" % (nivel, aviso))
        publicar_previsao()
        return
    dB_dA, dC_dA, ciclos, (eB, eC) = r
    posicao, sobra = posicao_por_diferencas(dB_dA, dC_dA, altura_microfone, anterior[0])
    if sobra > 0.3 or max(eB, eC) > 0.3:
        texto.setText("medida recusada (sobra %.0f cm, espalhamento %.0f/%.0f cm) | nível %.2f%s%s" % (
            sobra * 100, eB * 100, eC * 100, nivel, aviso, texto_forca()))
        publicar_previsao()
        return
    if anterior[0] is not None and np.linalg.norm(posicao[:2] - anterior[0][:2]) > salto_maximo:
        pulo_confirmado = candidato[0] is not None and np.linalg.norm(posicao[:2] - candidato[0][:2]) < 0.3
        recusas[0] += 1
        if not pulo_confirmado and recusas[0] <= recusas_maximas:
            candidato[0] = posicao
            texto.setText("medida recusada (pulo de %.1f m; se repetir, aceita) | nível %.2f%s" % (
                np.linalg.norm(posicao[:2] - anterior[0][:2]), nivel, aviso))
            publicar_previsao()
            return
        if usar_kalman:
            kalman.reiniciar(posicao)                      # pulo real: recomeça no lugar novo
    recusas[0] = 0
    candidato[0] = None
    anterior[0] = posicao
    if usar_kalman:
        xy = kalman.corrigir(posicao, max(ruido_medida_m, eB, eC))   # medida espalhada pesa menos
        posicao = np.array([xy[0], xy[1], altura_microfone])
    publicar(posicao, sobra)
    texto.setText("x = %.2f m   y = %.2f m   |   %d ciclos   ±%.0f / %.0f cm   sobra %.0f cm   |   nível %.2f%s%s" % (
        posicao[0], posicao[1], ciclos, eB * 100, eC * 100, sobra * 100, nivel, aviso, texto_forca()))
    print("x=%.2f y=%.2f | %d ciclos | dB-dA %+.2f dC-dA %+.2f m | ±%.0f/%.0f cm | sobra %.0f cm" % (
        posicao[0], posicao[1], ciclos, dB_dA, dC_dA, eB * 100, eC * 100, sobra * 100))


timer = QtCore.QTimer()
timer.timeout.connect(atualizar)
timer.start(intervalo_ms)
janela.show()
try:
    pg.exec()
finally:
    sd.stop()
    fluxo.stop()
    fluxo.close()
