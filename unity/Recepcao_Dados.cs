using System;
using System.Net;
using System.Net.Sockets;
using System.Text;
using System.Threading;
using UnityEngine;

// Recebe do Python {"x":..,"y":..,"z":..,"residuo":..} em METROS, no sistema da sala:
//   origem num canto do chão, x ao longo da parede da frente, y para dentro da sala, z para cima.
// Leva esse ponto para dentro do Gaussian Splat com um mapeamento afim 3D, calculado
// a partir de pontos de referência: no mínimo 4, e não todos no mesmo plano.
//
// Uso: anexe a um GameObject vazio, arraste a bolinha em "marcador" e preencha "referencias".
public class Recepcao_Dados : MonoBehaviour
{
    [Serializable]
    public class PontoReferencia
    {
        public string nome;
        [Tooltip("Posição medida na sala real, em metros: x e y no chão, z é a altura")]
        public Vector3 posicaoSala;
        [Tooltip("Objeto vazio colocado no mesmo ponto, dentro do splat")]
        public Transform noSplat;
    }

    [Header("Rede")]
    public int porta = 5005;

    [Header("Objeto a mover")]
    public Transform marcador;

    [Header("Pontos de referência sala -> splat (mínimo 4, fora de um mesmo plano)")]
    public PontoReferencia[] referencias;

    [Header("Altura")]
    [Tooltip("Ligado: ignora o z medido e usa a altura fixa abaixo")]
    public bool usarAlturaFixa = false;
    public float alturaFixaSala = 1.2f;          // metros

    [Header("Suavização e sinal perdido")]
    [Tooltip("Segundos que a bolinha leva para chegar perto do alvo. 0,3 a 0,5 fica natural ao andar")]
    public float tempoSuavizacao = 0.35f;
    public float velocidadeMaxima = 3f;          // m/s na sala; evita a bolinha disparar num pulo
    public float tempoSemSinal = 1f;             // segundos sem mensagem até ficar cinza
    public Color corComSinal = Color.green;
    public Color corSemSinal = Color.gray;

    [Serializable]
    class Msg { public float x; public float y; public float z; public float residuo; }

    UdpClient udp;
    Thread th;
    volatile bool rodando = false;

    readonly object trava = new object();       // protege as variáveis divididas com a thread
    Vector3 ultimaPosicaoSala;
    int mensagensRecebidas = 0;

    int mensagensVistas = 0;
    float instanteUltimaMensagem = -999f;

    Matrix4x4 salaParaSplat = Matrix4x4.identity;
    bool mapeamentoPronto = false;
    Renderer rendMarcador;
    Vector3 velocidadeMarcador = Vector3.zero;   // estado interno do SmoothDamp
    float escalaSplat = 1f;                      // unidades do splat por metro


    void Start()
    {
        CalcularMapeamento();
        if (marcador != null) rendMarcador = marcador.GetComponent<Renderer>();

        udp = new UdpClient(porta);
        rodando = true;
        th = new Thread(Escutar) { IsBackground = true };
        th.Start();
        Debug.Log($"Recepcao_Dados: escutando UDP na porta {porta}");
    }

    // Thread separada: fica esperando mensagens do Python sem travar o Unity.
    void Escutar()
    {
        var ep = new IPEndPoint(IPAddress.Any, porta);
        while (rodando)
        {
            try
            {
                byte[] dados = udp.Receive(ref ep);
                Msg m = JsonUtility.FromJson<Msg>(Encoding.UTF8.GetString(dados));
                lock (trava)
                {
                    ultimaPosicaoSala = new Vector3(m.x, m.y, m.z);
                    mensagensRecebidas++;
                }
            }
            catch (Exception)
            {
                if (!rodando) break;                 // socket fechado ao sair do Play
            }
        }
    }

    // Ajuste por mínimos quadrados: splat = M * [x y z 1] para cada eixo do splat.
    [ContextMenu("Recalcular mapeamento")]
    void CalcularMapeamento()
    {
        mapeamentoPronto = false;
        Matrix4x4 ata = Matrix4x4.zero;
        Vector4 atbX = Vector4.zero, atbY = Vector4.zero, atbZ = Vector4.zero;
        int validos = 0;

        foreach (var r in referencias)
        {
            if (r == null || r.noSplat == null) continue;
            Vector4 h = new Vector4(r.posicaoSala.x, r.posicaoSala.y, r.posicaoSala.z, 1f);
            Vector3 s = r.noSplat.position;
            for (int i = 0; i < 4; i++)
                for (int j = 0; j < 4; j++)
                    ata[i, j] += h[i] * h[j];
            atbX += h * s.x;
            atbY += h * s.y;
            atbZ += h * s.z;
            validos++;
        }

        if (validos < 4)
        {
            Debug.LogError($"Recepcao_Dados: preciso de pelo menos 4 referências, tenho {validos}.");
            return;
        }
        float escalaDiagonal = Mathf.Abs(ata[0, 0] * ata[1, 1] * ata[2, 2] * ata[3, 3]);
        if (escalaDiagonal == 0f || Mathf.Abs(ata.determinant) < 1e-6f * escalaDiagonal)
        {
            Debug.LogError("Recepcao_Dados: as referências estão todas no mesmo plano. " +
                           "Use pelo menos uma em outra altura ou em outra parede.");
            return;
        }

        Matrix4x4 inversa = ata.inverse;
        salaParaSplat = Matrix4x4.identity;
        salaParaSplat.SetRow(0, inversa * atbX);
        salaParaSplat.SetRow(1, inversa * atbY);
        salaParaSplat.SetRow(2, inversa * atbZ);
        salaParaSplat.SetRow(3, new Vector4(0f, 0f, 0f, 1f));
        mapeamentoPronto = true;

        float escala = Mathf.Pow(Mathf.Abs(salaParaSplat.determinant), 1f / 3f);
        escalaSplat = escala;
        Debug.Log($"Recepcao_Dados: mapeamento pronto com {validos} pontos. " +
                  $"1 m na sala = {escala:F3} unidades no splat.");
        foreach (var r in referencias)
        {
            if (r == null || r.noSplat == null) continue;
            Vector3 previsto = salaParaSplat.MultiplyPoint3x4(r.posicaoSala);
            float erroMetros = Vector3.Distance(previsto, r.noSplat.position) / escala;
            Debug.Log($"   {r.nome}: erro do ajuste {erroMetros * 100f:F1} cm");
        }
    }

    void Update()
    {
        if (marcador == null || !mapeamentoPronto) return;

        Vector3 p;
        int recebidas;
        lock (trava)
        {
            p = ultimaPosicaoSala;
            recebidas = mensagensRecebidas;
        }

        if (recebidas != mensagensVistas)
        {
            mensagensVistas = recebidas;
            instanteUltimaMensagem = Time.time;
        }
        bool comSinal = Time.time - instanteUltimaMensagem < tempoSemSinal;
        if (rendMarcador != null)
            rendMarcador.material.color = comSinal ? corComSinal : corSemSinal;

        if (recebidas == 0) return;
        if (usarAlturaFixa) p.z = alturaFixaSala;

        Vector3 alvo = salaParaSplat.MultiplyPoint3x4(p);
        marcador.position = Vector3.SmoothDamp(marcador.position, alvo, ref velocidadeMarcador,
                                               tempoSuavizacao, velocidadeMaxima * escalaSplat);
    }

    void OnDestroy()
    {
        rodando = false;
        try { udp?.Close(); } catch { }
    }
}
