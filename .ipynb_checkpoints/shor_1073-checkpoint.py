import gc
import math
import time
import numpy as np
from fractions import Fraction
from qiskit import QuantumCircuit
from qiskit.circuit.library import UnitaryGate, QFTGate
from qiskit.quantum_info import Statevector

def fast_controlled_modular_gate(a, exp, N, n_qubits):
    """Cria a porta controlada de exponenciação modular sem checagem pesada."""
    dim = 2**n_qubits
    full_dim = 2 * dim
    C_matrix = np.eye(full_dim, dtype=complex)
    
    a_exp = pow(a, exp, N)
    for x in range(dim):
        idx_in = (x << 1) | 1
        C_matrix[idx_in, idx_in] = 0.0
        
        if x < N:
            new_x = (a_exp * x) % N
            idx_out = (new_x << 1) | 1
            C_matrix[idx_out, idx_in] = 1.0
        else:
            C_matrix[idx_in, idx_in] = 1.0
            
    # check_input=False evita a multiplicação U†U que estoura a RAM em 4096x4096
    return UnitaryGate(C_matrix, label=f"C-{a}^{exp} mod {N}", check_input=False)

def main():
    inicio = time.perf_counter()
    
    N = 1073
    a = 75
    n_job = math.ceil(math.log2(N))  # 11 qubits (matrizes 4096x4096)
    n_counts = 4                     # 4 qubits (suficiente para r=4, economiza RAM)
    
    print(f"=== Teste Extremo: N = {N}, a = {a} ===")
    print(f"Alocando {n_counts} qubits de contagem + {n_job} de trabalho = {n_counts + n_job} qubits totais...")

    # 1. Montagem do Circuito
    shor = QuantumCircuit(n_counts + n_job)
    shor.x(n_counts)
    shor.h(range(n_counts))
    
    for q in range(n_counts):
        gate_mod = fast_controlled_modular_gate(a, 2**q, N, n_job)
        shor.append(gate_mod, [q] + [i + n_counts for i in range(n_job)])
        # Libera referências temporárias a cada iteração
        del gate_mod
        gc.collect()
        
    qft_inv = QFTGate(n_counts).inverse()
    shor.append(qft_inv, range(n_counts))
    
    t_montagem = time.perf_counter()
    print(f"Circuito montado em {t_montagem - inicio:.2f} s. Iniciando simulação Statevector...")

    # 2. Simulação direta na RAM (sem transpile)
    estado_final = Statevector.from_instruction(shor)
    counts = estado_final.sample_counts(shots=100, qargs=list(range(n_counts)))
    
    # Libera a memória pesada antes do pós-processamento
    del shor, estado_final
    gc.collect()
    
    t_simulacao = time.perf_counter()
    print(f"Simulação concluída em {t_simulacao - t_montagem:.2f} s!\n")

    # 3. Análise dos Picos e Extração dos Fatores
    print(f"Análise dos picos medidos para N = {N}, a = {a}:")
    fatores = set()
    
    for estado_binario, vezes in sorted(counts.items()):
        decimal = int(estado_binario, 2)
        fase = decimal / (2 ** n_counts)
        fracao = Fraction(fase).limit_denominator(N)
        r = fracao.denominator
        print(f"Binário: {estado_binario} | Decimal: {decimal:2d} | Fase: {fase:.4f} | Fração: {str(fracao):4s} (r={r}) | Contagens: {vezes}")
        
        if r > 0 and r % 2 == 0:
            x = pow(a, r // 2, N)
            if x != N - 1:
                for f in (math.gcd(x - 1, N), math.gcd(x + 1, N)):
                    if f not in (1, N):
                        fatores.add(f)
                        fatores.add(N // f)
                        
    print(f"\nFatores primos encontrados para {N}: {sorted(fatores)}")
    print(f"Tempo total de execução: {time.perf_counter() - inicio:.2f} s")

if __name__ == "__main__":
    main()
