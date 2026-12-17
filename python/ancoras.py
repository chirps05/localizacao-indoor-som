# Âncoras: pontos conhecidos da sala, medidos com trena, para validar o sistema.
# Sistema da sala: x a partir da parede de B e C, y a partir da parede da frente (lado do C),
# z do chão até o microfone.
#
# Convenção das medidas no laboratório:
#   - barras das lâmpadas numeradas a partir da do A: barra 1 = x 6,11 (A), barra 2 = x 4,37,
#     barra 3 = x 2,46, barra 4 = x 0,86 (B e C);
#   - distância "da transversal" parte de y = 8,28; "da ponta da frente" parte de y = 0,46;
#   - topo da barra = furos (2,877 m) + 2 cm; microfone = topo - offset medido - 49 cm do apoio.

Z_TOPO_BARRA = 2.877 + 0.02
APOIO = 0.49

ancoras = {
    "1": {"posicao": [4.37 + 0.05, 8.28 - 2.86, Z_TOPO_BARRA - 0.05 - APOIO],
          "obs": "barra 2 (x 4,37), 286 cm da transversal, 5 cm para o lado do A, 5 cm abaixo do topo"},
    "2": {"posicao": [2.46 + 0.06, 0.46 + 2.19, Z_TOPO_BARRA - 0.035 - APOIO],
          "obs": "barra 3 (x 2,46), 219 cm da ponta da frente, 6 cm para o lado do A, 3,5 cm abaixo do topo"},
    "3": {"posicao": [0.86 + 0.06, 8.28 - 2.86, Z_TOPO_BARRA - 0.03 - APOIO],
          "obs": "barra 4 (x 0,86), 286 cm da transversal, 6 cm para o lado do A, 3 cm abaixo do topo"},
    "4": {"posicao": [2.435, 4.37, 2.31],
          "obs": "pendente no meio da sala: barra 3, 391 cm da transversal, 57 cm abaixo dos furos"},
}

if __name__ == "__main__":
    for nome, a in ancoras.items():
        print("âncora %s: x=%.3f y=%.3f z=%.3f | %s" % (nome, *a["posicao"], a["obs"]))
