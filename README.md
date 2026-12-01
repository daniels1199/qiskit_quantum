# Algoritmo de Shor em Qiskit: Estudo de Escala, Otimização de Memória e Benchmarks em Hardware Limitado

Este repositório apresenta uma implementação completa, didática e otimizada do **Algoritmo de Shor** para fatoração de números inteiros utilizando **Python** e **Qiskit**. 

Mais do que demonstrar a matemática da computação quântica, este projeto documenta o **processo de engenharia de desempenho** necessário para escalar simulações de matrizes unitárias densas (`UnitaryGate`) em um ambiente com recursos restritos (**Intel Core i3, 8 GB RAM + 4 GB Swap, Arch Linux**), elevando o limite prático de fatoração de `N = 15` até **`N = 2047` (`23 × 89`)** em **6,36 segundos**.

---

## 🧠 Fundamentos Matemáticos Implementados

O Algoritmo de Shor reduz o problema da fatoração de um número composto $N$ ao problema de **encontrar o período multiplicativo $r$** da função modular:

$$f(x) = a^x \pmod{N}$$

onde $1 < a < N$ é um inteiro coprimo de $N$ ($\text{mdc}(a, N) = 1$).

1. **Superposição e Exponenciação Modular Controlada:** Cria-se uma superposição uniforme no registrador de contagem ($n_{\text{counts}}$ qubits) para avaliar $a^x \pmod N$ simultaneamente no registrador de trabalho ($n_{\text{job}} = \lceil \log_2(N) \rceil$ qubits).
2. **Transformada Quântica de Fourier Inversa ($QFT^\dagger$):** Aplica-se a $QFT^\dagger$ no registrador de contagem para extrair as fases $\phi \approx \frac{s}{r}$ através de interferência construtiva.
3. **Pós-processamento Clássico (Frações Contínuas):** Utiliza o algoritmo de frações contínuas (`fractions.Fraction.limit_denominator(N)`) para recuperar o denominador $r$ a partir das fases medidas. Com $r$ par e $a^{r/2} \not\equiv -1 \pmod N$, os fatores são extraídos via:

$$p, q = \text{mdc}\left(a^{r/2} \pm 1, N\right)$$

---

## 🚀 Engenharia de Otimização (Superando o Gargalo Exponencial)

Em simuladores clássicos, construir portas de exponenciação modular via matrizes unitárias explícitas esbarra rapidamente em dois muros: **tempo de decomposição de portas** e **estouro de memória RAM (OOM)**. Foram aplicadas 5 otimizações críticas para viabilizar circuitos de até **20 qubits** e matrizes de **4096 × 4096**:

1. **Construção Direta de Matrizes Controladas (`fast_controlled_modular_gate`):**
   * *Problema:* Chamar `UnitaryGate(U).control()` dispara algoritmos pesados de síntese (decomposição de Shannon/CSD) que levam minutos para matrizes $\ge 256 \times 256$.
   * *Solução:* Montagem direta da matriz controlada de dimensão $2^{n+1} \times 2^{n+1}$ como permutação identidade nos estados ímpares (padrão *little-endian* do Qiskit).
2. **Desativação de Validação Redundante (`check_input=False`):**
   * *Problema:* Por padrão, o Qiskit multiplica $U^\dagger U$ a cada instância de `UnitaryGate` para validar a unitariedade, duplicando/triplicando o pico de alocação de memória.
   * *Solução:* Como a permutação modular é garantidamente bijetora, `check_input=False` elimina centenas de megabytes de alocação temporária por porta.
3. **Simulação Direta via `Statevector` (Bypass de Transpilação):**
   * *Problema:* O fluxo `transpile()` + `AerSimulator()` adiciona sobrecarga de compilação e cópias de circuito.
   * *Solução:* Uso de `Statevector.from_instruction()` seguido de `.sample_counts()`, reduzindo o tempo de execução de `N = 1007` de **53,1 s para 6,94 s** (aceleração de **7,6x**).
4. **Gerenciamento Explícito de Memória (`del` + `gc.collect()`):**
   * Liberação forçada das referências de matrizes densas a cada iteração do loop de construção e antes do pós-processamento clássico, mantendo o pico de RAM de circuitos de 11 qubits abaixo de **1,5 GB** no `htop`.
5. **Medição Enxuta e Fatoração Complementar:**
   * Medição restrita apenas aos qubits de contagem (`n_counts`) e extração imediata do fator complementar via `N // f` sempre que um divisor par do período (como $r = 2$) é encontrado.

---

## 📊 Benchmarks e Limites Empíricos de Hardware

* **Ambiente de Teste:** Intel Core i3 | 8 GB RAM Física + 4 GB Swap | Arch Linux (ambiente terminal enxuto sem sobrecarga de navegador).

| Número (`N`) | Fatores Primos | Base (`a`) | Período Real ($r$) | Qubits (`Contagem + Trabalho`) | Dimensão da Matriz | Tempo Real (`Wall time`) | Ambiente / Método |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **`15`** | `[3, 5]` | `2` | `4` | `8` (`4 + 4`) | 32 × 32 | `< 0,5 s` | Jupyter (`AerSimulator`) |
| **`21`** | `[3, 7]` | `2` | `6` | `15` (`10 + 5`) | 64 × 64 | `~1,0 s` | Jupyter (`AerSimulator`) |
| **`33`** | `[3, 11]` | `5` | `10` | `16` (`10 + 6`) | 128 × 128 | `~1,5 s` | Jupyter (`AerSimulator`) |
| **`77`** | `[7, 11]` | `10` | `6` | `17` (`10 + 7`) | 256 × 256 | `~2,0 s` | Jupyter (`AerSimulator`) |
| **`143`** | `[11, 13]` | `21` | `4` | `14` (`6 + 8`) | 512 × 512 | `< 1,0 s` | Jupyter (`fast_controlled`) |
| **`899`** | `[29, 31]` | `438` | `140` *(div. 4)* | `20` (`10 + 10`) | 2048 × 2048 | `53,1 s` | Jupyter (`AerSimulator`) |
| **`1007`** | `[19, 53]` | `666` | `4` | `20` (`10 + 10`) | 2048 × 2048 | `6,94 s` | Jupyter (`Statevector`) |
| **`1073`** | `[29, 37]` | `75` | `4` | `15` (`4 + 11`) | 4096 × 4096 | `3,88 s` | Terminal Arch (`Statevector`) |
| **`2033`** | **`[19, 107]`** | **`213`** | `36` *(div. 2)* | **`15` (`4 + 11`)** | **4096 × 4096** | **`4,61 s`** | Terminal Arch (`Statevector`) |
| **`2047`** | **`[23, 89]`** | **`390`** | `4` | **`15` (`4 + 11`)** | **4096 × 4096** | **`6,32 s`** | **Terminal Arch - Teto Absoluto!** *[2¹¹ - 1]* |
| **`3599`** | `[59, 61]` | `539` | `4` | `16` (`4 + 12`) | 8192 × 8192 | `Killed (OOM)` | Muro físico (> 12 GB RAM+Swap) |

### Conclusão sobre a Barreira Exponencial
Os testes demonstram empiricamente a fronteira física da simulação matricial:

* **Até 11 bits ($N \le 2047$):** Matrizes de 4096 × 4096 (~256 MB cada) operam com pico de **66,4% da memória física (~5,3 GB de RAM)** registrados no `htop` durante a execução de `N = 2047` no terminal Linux.

* **A partir de 12 bits ($N \ge 2049$):** O salto para matrizes de 8192 × 8192 (~1,07 GB cada) somado aos buffers internos de multiplicação do `Statevector` ultrapassa os 12 GB disponíveis (8 GB RAM + 4 GB Swap), ilustrando por que circuitos aritméticos nativos (*QFT Adders*) e hardware quântico real são indispensáveis em escalas maiores.

---

## 💻 Como Executar

### Pré-requisitos
```bash
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### Exemplo de Execução Enxuta (`shor_optim.py`)
```bash
python shor_optim.py
```

---

## 🛠️ Tecnologias Utilizadas
* **Python 3.14**
* **Qiskit & Qiskit Aer** (`QuantumCircuit`, `UnitaryGate`, `QFTGate`, `Statevector`)
* **NumPy** (Manipulação matricial e aritmética modular)
* **Matplotlib** (Visualização de histogramas de medição quântica)
