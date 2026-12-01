import gc
import math
import random
import time
import numpy as np
from fractions import Fraction
from qiskit import QuantumCircuit
from qiskit.circuit.library import UnitaryGate, QFTGate
from qiskit.quantum_info import Statevector


def encontrar_a_ideal(N, max_periodo=12, aleatorio=True):
    """
    Encontra uma base 'a' coprima de N com período par e curto (r <= max_periodo),
    evitando o efeito de pente no histograma e a falha trivial x == -1 (mod N).
    """
    candidatos = list(range(2, N))
    if aleatorio:
        random.shuffle(candidatos)

    for r_alvo in range(4, max_periodo + 1, 2):
        for a in candidatos:
            if math.gcd(a, N) == 1:
                if pow(a, r_alvo, N) == 1:
                    x = pow(a, r_alvo // 2, N)
                    if x != N - 1 and 1 < math.gcd(x - 1, N) < N:
                        return a, r_alvo

    raise ValueError(f"Nenhum 'a' com período <= {max_periodo} encontrado para N={N}.")


def fast_controlled_modular_gate(a, exp, N, n_qubits):
    """
    Cria diretamente a matriz controlada da exponenciação modular (2^(n+1) x 2^(n+1)),
    evitando a decomposição pesada do método .control() e a validação U†U.
    """
    dim = 2**n_qubits
    full_dim = 2 * dim
    C_matrix = np.eye(full_dim, dtype=complex)

    a_exp = pow(a, exp, N)
    for x in range(dim):
        # Padrão little-endian do Qiskit: qubit de controle 0 corresponde aos índices ímpares
        idx_in = (x << 1) | 1
        C_matrix[idx_in, idx_in] = 0.0

        if x < N:
            new_x = (a_exp * x) % N
            idx_out = (new_x << 1) | 1
            C_matrix[idx_out, idx_in] = 1.0
        else:
            C_matrix[idx_in, idx_in] = 1.0

    return UnitaryGate(C_matrix, label=f"C-{a}^{exp} mod {N}", check_input=False)


def factorize(N, a=None, n_counts=4, shots=100, verbose=True):
    """
    Executa a fatoração de N utilizando o Algoritmo de Shor otimizado com Statevector.
    """
    inicio = time.perf_counter()

    if N % 2 == 0:
        return [2, N // 2]

    if a is None:
        a, r_esperado = encontrar_a_ideal(N)
        if verbose:
            print(f"Base selecionada automaticamente: a = {a} (período esperado r = {r_esperado})")

    n_job = math.ceil(math.log2(N))
    if verbose:
        print(f"=== Fatorando N = {N} com a = {a} ===")
        print(f"Alocando {n_counts} qubits de contagem + {n_job} de trabalho = {n_counts + n_job} qubits totais...")

    # 1. Montagem do Circuito Quântico
    shor = QuantumCircuit(n_counts + n_job)
    shor.x(n_counts)
    shor.h(range(n_counts))

    for q in range(n_counts):
        gate_mod = fast_controlled_modular_gate(a, 2**q, N, n_job)
        shor.append(gate_mod, [q] + [i + n_counts for i in range(n_job)])
        del gate_mod
        gc.collect()

    shor.append(QFTGate(n_counts).inverse(), range(n_counts))

    t_montagem = time.perf_counter()
    if verbose:
        print(f"Circuito montado em {t_montagem - inicio:.2f} s. Iniciando simulação Statevector...")

    # 2. Simulação Direta na Memória RAM (Bypass de Transpilação)
    estado_final = Statevector.from_instruction(shor)
    counts = estado_final.sample_counts(shots=shots, qargs=list(range(n_counts)))

    del shor, estado_final
    gc.collect()

    t_simulacao = time.perf_counter()
    if verbose:
        print(f"Simulação concluída em {t_simulacao - t_montagem:.2f} s!\n")
        print(f"Análise dos picos medidos para N = {N}, a = {a}:")

    # 3. Pós-processamento Clássico (Frações Contínuas)
    fatores = set()
    for estado_binario, vezes in sorted(counts.items()):
        decimal = int(estado_binario, 2)
        fase = decimal / (2**n_counts)
        fracao = Fraction(fase).limit_denominator(N)
        r = fracao.denominator

        if verbose:
            print(f"Binário: {estado_binario} | Decimal: {decimal:3d} | Fase: {fase:.4f} | Fração: {str(fracao):6s} (r={r}) | Contagens: {vezes}")

        if r > 0 and r % 2 == 0:
            x = pow(a, r // 2, N)
            if x != N - 1:
                for f in (math.gcd(x - 1, N), math.gcd(x + 1, N)):
                    if 1 < f < N:
                        fatores.add(f)
                        fatores.add(N // f)

    resultado = sorted(fatores)
    if verbose:
        print(f"\nFatores primos encontrados para {N}: {resultado}")
        print(f"Tempo total de execução: {time.perf_counter() - inicio:.2f} s")

    return resultado


if __name__ == "__main__":
    # Teste padrão no limite seguro de 11 bits de trabalho (15 qubits totais)
    factorize(N=2047, n_counts=4, shots=100, verbose=True)
