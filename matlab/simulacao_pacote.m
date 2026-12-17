clc, clear all, close all

taxa_amostragem = 48000; %Taxa de amostragem
quantidade_turnos = 1;   % os três tweeters tocam juntos, em bandas diferentes: um turno só

%__________CHIRPS________%

% Uma banda para cada tweeter (sem sobreposição), entre 5 e 11 kHz, onde o piezo rende.
% Na placa: A = canal 5 (REAR), B = canal 0 (FRONT L), C = canal 1 (FRONT R).
f0_chirp = [9000  5000  7000]; % Frequência inicial de A, B, C
f1_chirp = [11000 7000  9000]; % Frequência final de A, B, C
duracao_chirp = 0.05; %Duracao em segundos
amostras_chirp = duracao_chirp * taxa_amostragem; %quantos amostras dura um chirp
alfa_tukey = 0.1; % fração do chirp nas rampas de entrada e saída (evita o estalo)
%________________________________________________________%




%__________TURNOS________%

folga_segundos = 0.25; % silêncio depois do chirp: o eco (medido ~130 ms) morre antes do próximo
folga_amostras = taxa_amostragem *folga_segundos;
duracao_turno_segundos = duracao_chirp + folga_segundos;
duracao_turno_amostras = taxa_amostragem * duracao_turno_segundos;
duracao_ciclo_segundos = quantidade_turnos * duracao_turno_segundos;
duracao_ciclo_amostras = quantidade_turnos * duracao_turno_amostras;
%________________________________________________________%





%__________GERADOR________%

n = 0:amostras_chirp-1; % Criando um vetor com a quantidade de amostras de chirp
t = n / taxa_amostragem; %  definindo o instante de cada amostra
janela = tukeywin(amostras_chirp, alfa_tukey)'; % janela de Tukey
chirps = zeros(3, amostras_chirp);
for i = 1:3
    k = (f1_chirp(i) - f0_chirp(i)) / duracao_chirp; % inclinação da reta do chirp
    chirps(i, :) = janela .* cos(2*pi*(f0_chirp(i)*t + (k*t.^2)/2)); % chirp de subida na banda de cada um
end
%________________________________________________________%





%_____________PACOTE DA MENSAGEM COM CHIRP _______________%
pacote = zeros(duracao_ciclo_amostras, 3);
pacote(1:amostras_chirp, 1) = chirps(1, :); % A
pacote(1:amostras_chirp, 2) = chirps(2, :); % B
pacote(1:amostras_chirp, 3) = chirps(3, :); % C
%________________________________________________________%


%__________CANAL RUIDOSO________%
rng(0);                                   % semente: o ruído sai igual a cada execução
snr_db = 0;                               % comece em 0 dB
recebido = sum(pacote, 2);
potencia_sinal = mean(chirps(1, :).^2);
potencia_ruido = potencia_sinal / 10^(snr_db/10);
ruido = sqrt(potencia_ruido) * randn(size(recebido));
recebido = recebido + ruido;
%________________________________________________________%










%_____________PLOT DO PACOTE NO TEMPO _______________%
tempo = (0:duracao_ciclo_amostras-1) / taxa_amostragem;
nomes = {'A (9 a 11 kHz)', 'B (5 a 7 kHz)', 'C (7 a 9 kHz)'};

figure;
for canal = 1:3
    subplot(3, 1, canal);
    plot(tempo, pacote(:, canal));
    title(nomes{canal});
    ylabel('Amplitude');
    xlim([0 tempo(end)]);
end
xlabel('Tempo (s)');
%____________________________________________________%

%_____________ESPECTROGRAMA DO PACOTE _______________%
figure;
for canal = 1:3
    subplot(3, 1, canal);
    spectrogram(pacote(:, canal), 256, 230, 256, taxa_amostragem, 'yaxis');
    title(nomes{canal});
    ylim([3 13]);
end
%____________________________________________________%


%_____________PLOT DO SINAL RECEBIDO _______________%
figure;

subplot(2, 1, 1);
plot(tempo, recebido);
hold on;
plot(tempo, sum(pacote, 2));          % o sinal limpo por cima, para comparar
hold off;
title(['Sinal recebido com SNR = ' num2str(snr_db) ' dB']);
xlabel('Tempo (s)');
ylabel('Amplitude');
legend('Com ruído', 'Sem ruído');
xlim([0 tempo(end)]);

subplot(2, 1, 2);
spectrogram(recebido, 256, 230, 256, taxa_amostragem, 'yaxis');
title('Espectrograma do sinal recebido');
ylim([3 13]);
%____________________________________________________%


%_____________POTÊNCIA RECEBIDA E ERRO NO TEMPO DE VOO _______________%
% Cada chirp chega atrasado d/c e atenuado 1/d (campo livre: -6 dB por dobro de distância).
% O filtro casado (correlação com o chirp) ganha tempo x banda = 0,05 s x 2 kHz = 100 (20 dB).
% O erro no instante de chegada cai com a SNR até um ponto; abaixo dele o pico escolhido já não é o certo.
c = 331.3 + 0.606 * 20;                               % m/s a 20 °C
tweeters = [6.11 8.28 2.82; 0.86 8.28 2.82; 0.86 0.46 2.82];   % A, B, C (medidos com a trena)
microfone = [2.435 4.37 2.31];                        % âncora 4 (pendente do meio da sala)
distancias = sqrt(sum((tweeters - microfone).^2, 2));  % m
atrasos_amostras = round(distancias / c * taxa_amostragem);

snr_entrada_db = -20:2:0;                             % SNR na ENTRADA do microfone, relativa ao chirp do A
repeticoes = 50;
erro_rms_cm = zeros(3, numel(snr_entrada_db));
potencia_ref = mean((chirps(1, :) / distancias(1)).^2);   % potência do A como chega ao microfone
for s = 1:numel(snr_entrada_db)
    sigma = sqrt(potencia_ref / 10^(snr_entrada_db(s)/10));
    erros2 = zeros(3, 1);
    for r = 1:repeticoes
        x = sigma * randn(duracao_ciclo_amostras, 1);
        for i = 1:3                                   % soma os três chirps, atrasados e atenuados
            ini = atrasos_amostras(i) + 1;
            x(ini:ini+amostras_chirp-1) = x(ini:ini+amostras_chirp-1) + chirps(i, :)' / distancias(i);
        end
        for i = 1:3                                   % filtro casado de cada um e pico da envoltória
            corr = conv(x, flipud(chirps(i, :)'), 'valid');
            [~, pico] = max(abs(hilbert(corr)));
            erros2(i) = erros2(i) + ((pico - 1) - atrasos_amostras(i))^2;
        end
    end
    erro_rms_cm(:, s) = sqrt(erros2 / repeticoes) / taxa_amostragem * c * 100;
end

ganho_processamento_db = 10*log10(duracao_chirp * (f1_chirp(1) - f0_chirp(1)));   % 20 dB

figure;
semilogy(snr_entrada_db, erro_rms_cm', 'o-', 'LineWidth', 1.5);
grid on;
xlabel('SNR na entrada do microfone (dB), referida ao chirp do A');
ylabel('Erro RMS da distância (cm)');
title(['Erro do tempo de voo x potência recebida  (ganho do filtro casado = ' num2str(ganho_processamento_db, '%.0f') ' dB)']);
legend('A (9-11 kHz)', 'B (5-7 kHz)', 'C (7-9 kHz)', 'Location', 'southwest');
% Na sala, com o microfone na âncora 4, o pico sobre o fundo DEPOIS do filtro casado foi
% A 19 dB, C 27 dB, B 30 dB: na curva, isso corresponde a SNR de entrada de -1, 7 e 10 dB.
%____________________________________________________%


%_____________SNR QUE CHEGA x DISTÂNCIA (balanço de enlace) _______________%
% O som se espalha em campo livre: a pressão cai com 1/d, ou seja, -6 dB a cada dobro de distância.
% Ponto de partida: o que foi MEDIDO na sala com o microfone na âncora 4, pico sobre o fundo
% depois do filtro casado (A 19 dB a 5,39 m; B 30 dB e C 27 dB a 4,25 m). Tirando o ganho do
% filtro (20 dB) fica a SNR na entrada do microfone; levando para 1 m fica a SNR de referência.
snr_medida_saida_db = [19 30 27];                                  % A, B, C (medido)
snr_medida_entrada_db = snr_medida_saida_db - ganho_processamento_db;
snr_1m_db = snr_medida_entrada_db + 20*log10(distancias');         % SNR que cada tweeter daria a 1 m
d = 1:0.1:10;
snr_d = snr_1m_db' - 20*log10(d);                                  % uma linha por tweeter
ok = find(all(erro_rms_cm < 10, 1), 1);                            % primeira SNR em que os três erram < 10 cm
if isempty(ok), limiar_db = snr_entrada_db(end); else, limiar_db = snr_entrada_db(ok); end

figure;
plot(d, snr_d, 'LineWidth', 1.5);
hold on;
plot(distancias', snr_medida_entrada_db, 'ko', 'MarkerFaceColor', 'k');
plot([d(1) d(end)], [limiar_db limiar_db], 'k--');
hold off;
grid on;
xlabel('Distância do tweeter ao microfone (m)');
ylabel('SNR na entrada do microfone (dB)');
title('Balanço de enlace: a SNR cai 6 dB a cada dobro de distância');
legend('A (9-11 kHz)', 'B (5-7 kHz)', 'C (7-9 kHz)', 'medido na âncora 4', ...
       ['limiar da simulação (' num2str(limiar_db) ' dB)'], 'Location', 'northeast');
% Onde a reta de um tweeter cruza o limiar é o alcance dele. A diagonal da sala tem 11 m, então
% acima do limiar em 10 m significa que o tweeter cobre a sala inteira.
%____________________________________________________%
