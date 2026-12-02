import gc
import math
import time
import resource
from fractions import Fraction
import numpy as np
from qiskit import QuantumCircuit
from qiskit.circuit.library import QFTGate
from qiskit.quantum_info import Statevector

def obter_pico_ram_mb() -> float:
    """
    Retorna o pico máximo de memória RAM física (RSS) usada pelo processo em MB (Linux).
    """
    uso_kb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return uso_kb / 1024.0

def gerar_base_periodo_4(p: int, q: int) -> tuple[int, int]:
    """
    Gera N = p * q e encontra uma base 'a' com período multiplicativo exato r = 4.
    Requer que (p - 1) ou (q - 1) seja divisível por 4.
    """
    N = p * q
    if (p - 1) % 4 == 0:
        g = 2
        while pow(g, (p - 1) // 2, p) == 1:
            g += 1
        a_p = pow(g, (p - 1) // 4, p)
        a_q = q - 1  # equivalente a -1 mod q (ordem 2)
    elif (q - 1) % 4 == 0:
        g = 2
        while pow(g, (q - 1) // 2, q) == 1:
            g += 1
        a_q = pow(g, (q - 1) // 4, q)
        a_p = p - 1
    else:
        raise ValueError("Pelo menos um dos primos precisa satisfazer primo % 4 == 1.")

    # Combina as raízes modulares via Teorema Chinês do Resto
    a = (a_p * q * pow(q, -1, p) + a_q * p * pow(p, -1, q)) % N
    return N, a

def mostrar_analise_picos(contagens: dict[str, int], n_counts: int, N: int, shots: int = 1024) -> None:
    """
    Exibe uma tabela detalhada dos picos de interferência construtiva da QFT†
    e a conversão via frações contínuas.
    """
    print("\n--- Análise Espectral dos Picos Capturados (QFT†) ---")
    print(f"{'Estado':<10} | {'Dec':<5} | {'Shots':<6} | {'Prob.':<7} | {'Fase (φ)':<10} | {'Fração (s/r)':<13} | {'Candidato r'}")
    print("-" * 78)

    medicoes_ordenadas = sorted(contagens.items(), key=lambda item: item[1], reverse=True)

    for bitstring, qtd in medicoes_ordenadas[:6]:  # Mostra até os 6 maiores picos
        val_dec = int(bitstring, 2)
        prob = (qtd / shots) * 100
        fase = val_dec / (1 << n_counts)
        fracao = Fraction(fase).limit_denominator(N)
        r_cand = fracao.denominator

        print(
            f"|{bitstring}⟩   | {val_dec:<5} | {qtd:<6} | {prob:>5.1f}%  | "
            f"{fase:<10.4f} | {str(fracao):<13} | r = {r_cand}"
        )
    print("-" * 78)

def aplicar_multiplicacao_modular_controlada(
    sv: Statevector, j: int, a_pot: int, N: int, n_counts: int
) -> Statevector:
    """
    Evolui o Statevector aplicando |x, y> -> |x, (a_pot * y) mod N>
    quando o j-ésimo qubit de contagem está em |1> (padrão little-endian).
    Consome apenas O(2^n) de memória, evitando matrizes densas O(4^n).
    """
    dim_total = len(sv.data)
    indices = np.arange(dim_total, dtype=np.int64)

    # Verifica quais estados da base têm o qubit de controle 'j' igual a 1
    ctrl_ativo = ((indices >> j) & 1) == 1

    # Extrai o valor do registrador de trabalho (bits acima de n_counts)
    y = indices >> n_counts
    valido = ctrl_ativo & (y < N)

    # Calcula os novos índices de destino para os estados válidos
    novos_indices = indices.copy()
    mascara_counts = (1 << n_counts) - 1
    y_novo = (a_pot * y[valido]) % N
    novos_indices[valido] = (y_novo << n_counts) | (indices[valido] & mascara_counts)

    # Permuta as amplitudes: a amplitude de |idx> vai para |novos_indices[idx]>
    novo_data = np.empty_like(sv.data)
    novo_data[novos_indices] = sv.data

    return Statevector(novo_data)


def executar_shor(N: int, a: int, n_counts: int = 4) -> tuple[int, int] | None:
    """
    Executa o Algoritmo de Shor otimizado para hardware clássico limitado.
    """
    inicio = time.perf_counter()

    mdc_inicial = math.gcd(a, N)
    if mdc_inicial > 1:
        print(f"[!] Fator encontrado trivialmente via MDC: {mdc_inicial}")
        return mdc_inicial, N // mdc_inicial

    n_job = math.ceil(math.log2(N))
    total_qubits = n_counts + n_job
    print(f"Iniciando Shor para N = {N} ({n_job} bits) | Base a = {a}")
    print(f"Alocando {total_qubits} qubits ({n_counts} contagem + {n_job} trabalho)...")

    # 1. Prepara a superposição inicial no registrador de contagem e |1> no trabalho
    qc_init = QuantumCircuit(total_qubits)
    qc_init.h(range(n_counts))
    qc_init.x(n_counts)

    sv = Statevector.from_instruction(qc_init)
    del qc_init

    # 2. Exponenciação Modular Controlada via permutação vetorizada de índices
    for j in range(n_counts):
        a_pot = pow(a, 1 << j, N)
        sv = aplicar_multiplicacao_modular_controlada(sv, j, a_pot, N, n_counts)
        gc.collect()

    # 3. Aplica a QFT Inversa apenas nos qubits de contagem
    qft_inv = QFTGate(n_counts).inverse()
    sv = sv.evolve(qft_inv, qargs=list(range(n_counts)))

    # 4. Amostragem enxuta nos qubits de contagem
    shots = 1024
    contagens = sv.sample_counts(shots=1024, qargs=list(range(n_counts)))

    del sv
    gc.collect()

	# Exibe a análise detalhada dos picos da QFT
    mostrar_analise_picos(contagens, n_counts, N, shots)

    # 5. Pós-processamento Clássico (Frações Contínuas)
    medicoes_ordenadas = sorted(contagens.items(), key=lambda item: item[1], reverse=True)

    for bitstring, _ in medicoes_ordenadas:
        valor_medido = int(bitstring, 2)
        if valor_medido == 0:
            continue

        fase = valor_medido / (1 << n_counts)
        fracao = Fraction(fase).limit_denominator(N)
        r = fracao.denominator

        if r % 2 == 0:
            x = pow(a, r // 2, N)
            if x != N - 1:
                fator1 = math.gcd(x - 1, N)
                fator2 = math.gcd(x + 1, N)

                for f in (fator1, fator2):
                    if 1 < f < N:
                        tempo_total = time.perf_counter() - inicio
                        pico_ram = obter_pico_ram_mb()
                        print(f"[SUCESSO] Fatores de {N}: {f} x {N // f} (Período r={r})")
                        print(f"[MÉTRICAS] Tempo: {tempo_total:.4f} s | Pico Máximo de RAM: {pico_ram:.2f} MB\n")
                        return f, N // f

    print(f"[FALHA] Não foi possível extrair fatores para N={N} com base a={a}.\n")
    return None


if __name__ == "__main__":
    pares_teste = [
        (23, 89),       # 11 bits: N = 2.047 (15 qubits totais)
        (59, 61),       # 12 bits: N = 3.599 (16 qubits totais)
        (251, 257),     # 16 bits: N = 64.507 (20 qubits totais)
        (1009, 1013),   # 20 bits: N = 1.022.117 (24 qubits totais - ~256 MB RAM)
#        (4093, 4099),   # 24 bits: N = 16.777.207 (28 qubits totais - ~4 GB RAM)
    ]

    print("=" * 60)
    print("BENCHMARK DE ESCALA - ALGORITMO DE SHOR (PERMUTAÇÃO 1D)")
    print("=" * 60 + "\n")

    N, a = gerar_base_periodo_4(pares_teste[3][0], pares_teste[3][1])
    executar_shor(N=N, a=a, n_counts=4)
