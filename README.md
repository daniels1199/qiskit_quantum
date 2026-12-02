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

Em simuladores clássicos, escalar circuitos de exponenciação modular esbarra rapidamente em dois muros: **tempo de decomposição/multiplicação** e **estouro de memória RAM (OOM)**. O projeto evoluiu em duas fases de engenharia:

### Fase 1: Otimizações Matriciais (`UnitaryGate` — Até 20 Qubits / Matrizes 4096 × 4096)
Na primeira versão, foram aplicadas 5 otimizações críticas para viabilizar simulações matriciais até `N = 2047` (11 bits):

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

### Fase 2: Permutação Vetorizada 1D (Rompendo a Barreira de 12 Bits até 24 Qubits)
Para superar o limite quadrático $O(4^n)$ das matrizes densas e escalar até **20 bits (`N = 1022117`)**, foram implementadas 3 melhorias estruturais na Versão 2:

6. **Eliminação Total de Matrizes Unitárias ($O(4^n) \to O(2^n)$):**
   * *Problema:* Mesmo otimizadas, matrizes densas de 12 bits ($8192 \times 8192$) consomem ~1,07 GB cada e causam `Killed (OOM)` ao ultrapassar os 12 GB (RAM + Swap).
   * *Solução:* Substituição completa do `UnitaryGate` pela aplicação direta da permutação modular sobre o vetor de estado 1D, reduzindo o consumo de memória de `N = 2047` de **~5,3 GB para 99,59 MB**.
7. **Indexação e Remapeamento Vetorizado via NumPy:**
   * *Problema:* Laços em Python puro sobre milhões de amplitudes são proibitivamente lentos.
   * *Solução:* Uso de operações bitwise e indexação avançada vetorizada (`NumPy`) para permutar apenas os subespaços onde o qubit de controle está ativo (`1`), alcançando **56,8x de speedup** em `N = 2047` (`0,1113 s`) e viabilizando **24 qubits ($2^{24} = 16.777.216$ amplitudes)** com apenas **1,13 GB de RAM**.
8. **Análise Espectral Automatizada dos Picos ($QFT^\dagger$):**
   * Extração direta das amplitudes de maior probabilidade após a $QFT^\dagger$, exibindo estados da base, contagem de *shots*, fases ($\phi$), frações contínuas ($s/r$) e candidatos a período ($r$) em tempo real.

---


## 📊 Benchmarks e Limites Empíricos de Hardware

* **Ambiente de Teste:** Intel Core i3 | 8 GB RAM Física + 4 GB Swap | Arch Linux (ambiente terminal enxuto sem sobrecarga de navegador).

### Versão 1: Simulação Matricial (`UnitaryGate` — Até 11 Bits)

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
| **`2047`** | **`[23, 89]`** | **`390`** | `4` | **`15` (`4 + 11`)** | **4096 × 4096** | **`6,32 s`** | **Teto V1 (~5,3 GB RAM)** *[2¹¹ - 1]* |
| **`3599`** | `[59, 61]` | `539` | `4` | `16` (`4 + 12`) | 8192 × 8192 | `Killed (OOM)` | Muro físico V1 (> 12 GB RAM+Swap) |

---

### Versão 2: Permutação Vetorizada 1D (11 a 20 Bits)

Substituindo a alocação de matrizes unitárias densas $O(4^n)$ pela aplicação direta da permutação modular sobre o vetor de estado unidimensional $O(2^n)$, a **Versão 2** quebrou o muro físico de 12 bits e escalou a fatoração até **20 bits (`N = 1022117`)**:

| Número (`N`) | Bits ($n_{\text{job}}$) | Fatores Primos | Base (`a`) | Período ($r$) | Qubits (`Contagem + Trabalho`) | Tempo Real (`Wall time`) | Pico de RAM | Comparativo / Status |
| :--- | :---: | :--- | :---: | :---: | :--- | :---: | :---: | :--- |
| **`2047`** | **11** | `[23, 89]` | `390` | `4` | `15` (`4 + 11`) | **`0,1113 s`** | **`99,59 MB`** | **56,8x mais rápido** que a V1 (`6,32 s`) |
| **`3599`** | **12** | `[59, 61]` | `3244` | `2` | `16` (`4 + 12`) | **`0,1340 s`** | **`102,88 MB`** | Supera o antigo `Killed (OOM)` da V1 |
| **`64507`** | **16** | `[251, 257]` | `32880` | `4` | `20` (`4 + 16`) | **`0,6855 s`** | **`174,84 MB`** | Fatoração sub-segundo em 20 qubits |
| **`1022117`** | **20** | **`[1013, 1009]`** | **`630085`** | `2` | **`24` (`4 + 20`)** | **`30,2768 s`** | **`1131,38 MB`** | **Novo Limite Máximo Atingido** |

---

### Conclusão sobre a Barreira Exponencial e o Novo Limite Máximo
Os benchmarks demonstram o impacto decisivo da escolha da estrutura de dados na simulação de circuitos quânticos:

* **O Muro Matricial (V1 — Até 11 bits):** Na abordagem tradicional com `UnitaryGate`, o limite físico do hardware foi atingido em **`N = 2047`** (matrizes de 4096 × 4096 com pico de **~5,3 GB de RAM**). A partir de 12 bits (`N = 3599`), matrizes de 8192 × 8192 ultrapassavam os 12 GB disponíveis (8 GB RAM + 4 GB Swap), causando `Killed (OOM)`.
* **O Salto Vetorizado 1D (V2 — Novo Limite em 20 bits / `N = 1022117`):** Ao explorar a natureza bijetora da exponenciação modular diretamente no vetor de estado 1D, a complexidade espacial caiu de $O(4^n)$ para $O(2^n)$. O mesmo `N = 2047` passou a rodar em **0,1113 s** usando **99,59 MB**, e o novo teto alcançado saltou para **`N = 1022117` (`1013 × 1009`)**, manipulando um espaço de estados de **24 qubits ($2^{24} = 16.777.216$ amplitudes)** em **30,28 segundos** com apenas **1,13 GB de RAM**.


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
