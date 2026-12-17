import csv
import os
import sys
import threading
import time

import numpy as np
import sounddevice as sd

from config import *
from ancoras import ancoras
from gerador import quadro
from entrada_audio import abrir_entrada, achar_saida
from tdoa import referencias, diferencas, posicao_por_diferencas

# Mede o erro do sistema nas âncoras (pontos da sala medidos com trena).
#
#   python medir_ancoras.py            -> menu: escolhe a âncora; g grava o CSV; s sai
#   python medir_ancoras.py 1 3        -> mede as âncoras 1 e 3 e grava
#
# Em cada âncora: posicione o microfone, aperte Enter e fique em silêncio por 20 s.
# Resultado em resultados/ancoras.csv.

segundos = 20.0
segundos_analisados = 2.5
arquivo = "resultados/ancoras.csv"

fs = taxa_amostragem
refs = referencias(fs)
tamanho = int(6 * fs)
anel = np.zeros(tamanho)
pos = [0]
trava = threading.Lock()


def cb(indata, frames, tempo, status):
    with trava:
        idx = (pos[0] + np.arange(frames)) % tamanho
        anel[idx] = indata[:, 0]
        pos[0] = (pos[0] + frames) % tamanho


def ultimos(n):
    with trava:
        idx = (pos[0] - n + np.arange(n)) % tamanho
        return anel[idx].copy()


fluxo, indice = abrir_entrada(microfone_nome, fs, cb)
print("microfone: [%d] %s | volume %.3f" % (indice, sd.query_devices(indice)["name"].strip(), volume))
saida = achar_saida(saida_nome)
resultados = {}


def medir_ancora(nome):
    real = np.array(ancoras[nome]["posicao"])
    print("\nÂncora %s: x=%.2f y=%.2f z=%.2f (%s)" % (nome, *real, ancoras[nome]["obs"]))
    input("Posicione o microfone lá, fique em silêncio e aperte Enter...")
    sd.play(quadro, samplerate=fs, device=saida, loop=True)
    time.sleep(segundos_analisados)
    aceitas, difs, recusadas = [], [], 0
    t0 = time.time()
    while time.time() - t0 < segundos:
        x = ultimos(int(segundos_analisados * fs))
        r = diferencas(x, fs, refs)
        if r is not None and r[2] >= 2:
            dB_dA, dC_dA, ciclos, (eB, eC) = r
            p, sobra = posicao_por_diferencas(dB_dA, dC_dA, real[2])
            if sobra <= 0.3 and max(eB, eC) <= 0.3:
                aceitas.append(p)
                difs.append((dB_dA, dC_dA))
                print("  %2d: x=%.2f y=%.2f | dB-dA %+.2f dC-dA %+.2f | %d ciclos" % (len(aceitas), p[0], p[1], dB_dA, dC_dA, ciclos))
                time.sleep(0.5)
                continue
        recusadas += 1
        time.sleep(0.5)
    sd.stop()
    if len(aceitas) < 5:
        print("  âncora %s: só %d medidas aceitas (%d recusadas). Tente de novo." % (nome, len(aceitas), recusadas))
        return
    med = np.median(np.array(aceitas), axis=0)
    dmed = np.median(np.array(difs), axis=0)
    erro = med - real
    print("  âncora %s: medido x=%.2f y=%.2f | erro x %+.0f cm, y %+.0f cm, total %.0f cm | %d aceitas, %d recusadas" % (
        nome, med[0], med[1], erro[0] * 100, erro[1] * 100, np.linalg.norm(erro[:2]) * 100, len(aceitas), recusadas))
    resultados[nome] = {"ponto": "ancora%s" % nome, "real": real, "medido": med, "difs": dmed,
                        "n": len(aceitas), "recusadas": recusadas}


def gravar():
    linhas = [resultados[k] for k in sorted(resultados)]
    if not linhas:
        print("nenhuma âncora medida ainda.")
        return
    os.makedirs(os.path.dirname(arquivo), exist_ok=True)
    with open(arquivo, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["hora", "ponto", "x_real", "y_real", "z_real", "x_medido", "y_medido", "z_medido",
                    "medidas", "descartadas", "dBA_medido_m", "dCA_medido_m"])
        for l in linhas:
            w.writerow([time.strftime("%Y-%m-%d %H:%M:%S"), l["ponto"]] + ["%.3f" % v for v in l["real"]] +
                       ["%.3f" % v for v in l["medido"]] + [l["n"], l["recusadas"], "%.4f" % l["difs"][0], "%.4f" % l["difs"][1]])
    erros = [np.linalg.norm((l["medido"] - l["real"])[:2]) * 100 for l in linhas]
    print("medidas em %s | erro médio %.0f cm, máximo %.0f cm" % (arquivo, np.mean(erros), np.max(erros)))


# se vieram âncoras na linha de comando, mede essas e grava; senão, menu
if sys.argv[1:]:
    for nome in sys.argv[1:]:
        medir_ancora(nome)
    gravar()
else:
    while True:
        feitas = ", ".join("%s (%+.0f/%+.0f cm)" % (k, (v["medido"] - v["real"])[0] * 100, (v["medido"] - v["real"])[1] * 100)
                           for k, v in sorted(resultados.items())) or "nenhuma"
        print("\nÂncoras medidas: %s" % feitas)
        escolha = input("Qual âncora medir? (%s) | g = gravar | s = sair: " % ", ".join(ancoras)).strip().lower()
        if escolha in ancoras:
            medir_ancora(escolha)
        elif escolha == "g":
            gravar()
        elif escolha == "s":
            break
        else:
            print("não entendi.")

fluxo.stop()
fluxo.close()
