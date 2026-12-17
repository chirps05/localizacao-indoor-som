using UnityEngine;

// Câmera que acompanha a bolinha.
// Fica sempre do lado da bolinha que aponta para o meio da sala, um pouco acima,
// e olha para ela. Assim a câmera não sai pela parede e a bolinha fica no centro da tela.
public class Seguir : MonoBehaviour
{
    public Transform alvo;

    [Header("Enquadramento")]
    public Vector3 centroSala;             // meio da sala, em coordenadas do Unity
    public float afastamento = 2.8f;       // distância horizontal até a bolinha
    public float altura = 1.1f;            // quanto a câmera fica acima da bolinha
    public float suavidade = 0.35f;        // segundos; maior = movimento mais lento
    public float giro = 2f;                // velocidade com que a câmera troca de lado

    Vector3 velocidade;
    Vector3 direcao = Vector3.back;

    void LateUpdate()
    {
        if (alvo == null) return;

        Vector3 paraCentro = centroSala - alvo.position;
        paraCentro.y = 0f;
        if (paraCentro.magnitude > 0.6f)
        {
            direcao = Vector3.Slerp(direcao, paraCentro.normalized, Time.deltaTime * giro);
            direcao.y = 0f;
            if (direcao.sqrMagnitude < 1e-6f) direcao = paraCentro.normalized;
            direcao.Normalize();
        }

        Vector3 desejada = alvo.position + direcao * afastamento + Vector3.up * altura;
        transform.position = Vector3.SmoothDamp(transform.position, desejada, ref velocidade, suavidade);

        Vector3 olhar = alvo.position - transform.position;
        if (olhar.sqrMagnitude > 1e-4f)
            transform.rotation = Quaternion.Slerp(transform.rotation, Quaternion.LookRotation(olhar, Vector3.up), Time.deltaTime * 8f);
    }
}
