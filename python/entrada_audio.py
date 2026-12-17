import sounddevice as sd

# Acha a placa de som e o microfone pelo NOME, tentando os caminhos do Windows em ordem
# (WASAPI, DirectSound, MME) e 1 ou 2 canais, até um funcionar. WDM-KS fica de fora.

ordem_apis = {"WASAPI": 0, "DirectSound": 1, "MME": 2}


def _procurar(trecho, tipo, canais_minimos):
    """Índices dos dispositivos com todas as palavras de `trecho` no nome, do melhor caminho ao pior."""
    apis = sd.query_hostapis()
    palavras = trecho.lower().split()
    lista = []
    for i, d in enumerate(sd.query_devices()):
        if d[tipo] >= canais_minimos and all(p in d["name"].lower() for p in palavras):
            prio = next((v for k, v in ordem_apis.items() if k in apis[d["hostapi"]]["name"]), None)
            if prio is not None:
                lista.append((prio, i))
    return [i for _, i in sorted(lista)]


def achar_saida(trecho, canais_minimos=6):
    """Índice da saída com `trecho` no nome e canais suficientes. trecho None = saída padrão."""
    if not trecho:
        return None
    lista = _procurar(trecho, "max_output_channels", canais_minimos)
    if not lista:
        raise SystemExit("não achei saída com '%s' no nome e %d canais. Windows em 5.1? Veja: python -m sounddevice" % (trecho, canais_minimos))
    return lista[0]


def abrir_entrada(trecho, fs, callback):
    """Abre e inicia a entrada. Devolve (fluxo, índice). O callback recebe indata (frames x canais).
    trecho None = microfone padrão do Windows."""
    candidatos = _procurar(trecho, "max_input_channels", 1) if trecho else [None]
    if not candidatos:
        raise SystemExit("não achei entrada com '%s' no nome. Veja a lista com: python -m sounddevice" % trecho)
    erro = None
    for indice in candidatos:
        for canais in (1, 2):
            try:
                fluxo = sd.InputStream(samplerate=fs, channels=canais, device=indice, callback=callback)
                fluxo.start()
                if indice is None:                      # descobre o índice do padrão, só para informar
                    nome_padrao = sd.query_devices(None, "input")["name"]
                    indice = next((i for i, d in enumerate(sd.query_devices()) if d["name"] == nome_padrao), 0)
                return fluxo, indice
            except Exception as e:
                erro = e
    raise SystemExit("não consegui abrir a entrada '%s' por nenhum caminho: %s" % (trecho, erro))
