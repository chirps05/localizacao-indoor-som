import json
import socket

from config import *

soquete = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)    # UDP: manda e não espera resposta


def enviar_posicao(posicao, residuo):
    """Manda a posição (metros, sistema da sala) para o Unity em JSON."""
    mensagem = {
        "x": float(posicao[0]),
        "y": float(posicao[1]),
        "z": float(posicao[2]),
        "residuo": float(residuo),
    }
    soquete.sendto(json.dumps(mensagem).encode("utf-8"), (ip_unity, porta_unity))
