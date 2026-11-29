# Experimentos ED4AC: grade de ensembles + CBA

Esta pasta gera e avalia as configurações do ensemble de discretizadores (ED4AC, Cap. 4 da qualificação) com o classificador associativo CBA. Ela fica **fora dos repositórios** do MARCA e do colega. Desde 29/11/2026 ela é o repositório privado `hmlima/experimentos-ed4ac`, que o pipeline `hmlima/ed4ac-pipeline` baixa. Os arquivos grandes ficam fora do git: `cba_grade.db`, `resultados/cortes/` e `resultados_v1_sem_cadd/`. A conferência fold a fold usa o `resultados/grade_folds.csv`, exportado do `cba_grade.db`.

Última atualização: 28/11/2026 (v2: S0 e S1 com o CADD).

## Estrutura

```text
experimentos_ed4ac/
├── README.md                    ← este arquivo
├── 01_grade_ensembles.ipynb     ← gera as configurações, valida e roda o CBA
├── 02_avaliacao_grade.ipynb     ← avalia a grade: efeito dos fatores, Pareto, testes, fase 1
├── 03_selecao_sem_vies.ipynb    ← escolhe a configuração deixando uma base de fora (sem viés de escolha)
├── resumo_ed4ac.html            ← resumo visual (regras, exemplo da Seç. 4.2, impacto, métricas, resultados);
│                                  publicado em https://claude.ai/artifact/8DS1M7H1j4yWu1q593g4sj
├── legenda.py                   ← traduz ens_<S>_<T>_<A>_<C>_<R> no que cada parte significa (usado por todos)
├── painel.py                    ← painel ao vivo (python painel.py → http://127.0.0.1:8765)
└── resultados/
    ├── configuracoes.csv        ← manifesto: uma linha por configuração (ver dicionário)
    ├── cortes/<config>/<base>.npz  ← pontos de corte finais do consenso, por fold
    ├── cba_grade.db             ← banco SQLite do CBA (experiments + fold_results); fora do git (122 MB)
    ├── grade_folds.csv          ← F1 e regras de cada fold, exportados do cba_grade.db (versionado)
    ├── cba_grade.log            ← saída do marca-exp run
    ├── resumo_configuracoes.csv ← F1 e regras médios por configuração (24 bases)
    ├── fase1_grupos.csv         ← fase 1: um ensemble por grupo × melhor membro
    └── avaliacao/               ← saídas do 02: visao_geral, efeito_fatores(_pares), fronteira_pareto,
                                   melhores_vs_membros, fase1_grupos_vs_membros, complexidade (.csv) e gráficos (.png)
```

## Versões

| Versão | Data | O que muda | Onde está |
|---|---|---|---|
| **v2 (atual)** | 28/11/2026 | S0 e S1 **incluem o CADD**: S0 com 21 métodos e S1 com 10. S2, G1 e G2–G8 não mudam. | `resultados/` e `ensemble_grade/balanced/` |
| v1 | 28/11/2026 | S0 e S1 **sem o CADD**: S0 com 20 métodos e S1 com 9 | `resultados_v1_sem_cadd/` (cópia completa, com banco, cortes e avaliações) e `ensemble_grade_v1_sem_cadd/balanced/` (bases de S0 e S1) |

Na v2, só as configurações de S0 e S1 foram geradas e rodadas de novo. As de S2, G1 e G2–G8 são idênticas às da v1 e foram reaproveitadas.

As **bases discretizadas** que o CBA lê ficam no clone local do `marca-datasets`, num grupo próprio, fora do git (`.git/info/exclude`):

```text
C:\Repositórios\marca-packages\marca-datasets\marca_datasets\data\keel\processed\ensemble_grade\balanced\<config>\<base>.npz
```

## Fluxo

| Etapa | Onde | Saída |
|---|---|---|
| Discretizadores individuais (KEEL), 31 métodos | `marca-datasets` (já pronto e validado) | `processed/via_keel/cut_points/balanced/` |
| CBA dos individuais (linha de base) | rodada do colega, 28/11/2026 | `Ensemble-Jupyter-develop/results/*via-keel-balanced-cba-10k*/artifacts/marca-results.db` |
| Agrupamento dos discretizadores (seleção) | `clustering_discretization` | `agrupados_f1.json` (10 grupos) |
| **Consenso (ensemble)** | `01_grade_ensembles.ipynb`, seções 2–4 | `ensemble_grade/balanced/<config>/` e `resultados/cortes/` |
| **CBA dos ensembles** | `01_grade_ensembles.ipynb`, seção 5 | `resultados/cba_grade.db` |
| **Avaliação** | `02_avaliacao_grade.ipynb` | `resultados/avaliacao/` |

## Convenção de nomes

`ens_<S>_<T>_<A>_<C>_<R>`, por exemplo `ens_S2_T1_A0_C2_R1`:

> **S2:** o melhor dos 3 primeiros grupos [khiops, cacc, modified_chi2] · **T1:** tolerância 2,5% · **A0:** sem apoio mínimo · **C2:** consenso pela mediana · **R1:** refina intervalos com menos de 5% do treino

Essa tradução vem do `legenda.py` e aparece:
- no manifesto `configuracoes.csv`, nas colunas `descricao`, `selecao_descricao`, `tolerancia_descricao`, `apoio_descricao`, `consenso_descricao` e `refinamento_descricao`;
- nas tabelas dos notebooks 02 e 03;
- no painel: na dica ao passar o mouse e no ranking.

Para traduzir um nome no Python: `from legenda import descrever; descrever("ens_S2_T1_A0_C2_R1")`.

| Campo | Significado | Níveis |
|---|---|---|
| **S** | seleção dos métodos | **S0**: os 21 do agrupamento, com CADD · **S1**: o melhor de cada grupo, G1 a G10 (10 métodos; G10 = CADD) · **S2**: o melhor dos 3 primeiros grupos · **G1 a G8**: os membros de um grupo |
| **T** | tolerância do agrupamento dos cortes (Eq. 4.2) | T1 = 0,025 · T2 = 0,05 · T3 = 0,10 (escala normalizada pelo treino, distância à mediana corrente) |
| **A** | apoio mínimo do grupo de cortes (Eq. 4.3) | A0 = sem · A1 = 25% · A2 = 50% dos métodos do ensemble |
| **C** | consenso em dois níveis (Eqs. 4.4–4.5) | C1 = média · C2 = mediana |
| **R** | refinamento (Eqs. 4.6–4.8) | R0 = sem · R1 = funde intervalos com menos de 5% do treino (menor entropia) |

O "melhor" de um grupo é o membro de maior F1 médio nas 24 bases.

## O que foi rodado

| Parte | Seleções | Configurações | Distintas* |
|---|---|---|---|
| Grade completa | S0, S1, S2, G1 × 3 T × 3 A × 2 C × 2 R | 144 | 120 |
| Fase 1 (grupos) | G2, G3, G4, G5, G6, G8, só T2 · A0 · C2 · R0 (a configuração do `ensemble_G1`) | 6 | 6 |

*Configurações com **exatamente os mesmos cortes** em todas as bases e folds são detectadas pelo hash dos cortes (`hash_cortes`). Só a primeira de cada hash roda no CBA; as outras herdam o resultado (coluna `equivalente_a`). Exemplo: com q = 3 métodos, um apoio de 25% exige 1 método, então A1 equivale a A0 em G1 e S2.

G7 (Zeta), G9 (Extended Chi2) e G10 (CADD) têm um só método e não formam ensemble.

Todas as configurações usam as **24 bases** do agrupamento e os **mesmos 10 folds** estratificados dos individuais (`raw_splits`, semente 1306).

## Decisões de implementação

As decisões abaixo estavam em aberto na qualificação e foram fixadas para esta rodada. Elas precisam constar no Cap. 4/5.

| Ponto | Escolha | Observação |
|---|---|---|
| Denominador do apoio (Eq. 4.3) | `q` = **todos os métodos do ensemble** | O `ensemble.py` do colega usa só os métodos que cortaram o atributo. Isso só afeta A1 e A2. |
| Fronteira | um valor igual ao corte vai para a **direita** (`searchsorted(..., side="right")`) | Igual à KEEL e às linhas de base. A Eq. 4.9 (fechada à direita) precisa de ajuste no texto. |
| Colunas sem corte | **removidas** quando constantes no treino | Como no pipeline da KEEL. |
| Refinamento | funde primeiro o menor intervalo; em empate de entropia, prefere a esquerda | Mesma regra do `ensemble.py`. |
| Colunas não discretizadas | numéricas com até 10 valores distintos passam com os valores originais | Como no `ensemble_G1`; são categorias válidas para o CBA. |
| Colunas nominais | ignoradas no consenso | A família Chi2 as lista com cortes vazios (`crx`, `saheart`). |
| CADD | **dentro da seleção (v2)**, como está | A validação dos cortes o considerou degenerado (corte no mínimo do treino, 69% de atributos colapsados). Ele entra assim mesmo e será melhorado depois. A v1, sem o CADD, está arquivada (ver "Versões"). |

## Validações feitas (notebook, seção 3)

- **Reprodução do `ensemble_G1`:** com as escolhas do colega, os cortes e as bases são **idênticos bit a bit** aos publicados (24 bases, todos os folds).
- **Comparação com o `ClusterCortes` original:** 17.856 casos, cobrindo T1–T3, A0–A2, C1–C2 e R0–R1 em 6 bases, 2 seleções e 2 folds, com **0 divergências**.
- **Checagem das bases geradas:** 10 folds por base; treino e teste com as mesmas colunas e linhas do split original; valores finitos e não negativos; nenhuma coluna constante no treino.
- **CBA:** o notebook confere que todos os pares têm os 10 folds no banco.

## Dicionário de dados

**`configuracoes.csv`**

| Coluna | Conteúdo |
|---|---|
| `config` | nome da configuração |
| `S`, `T`, `A`, `C`, `R` | níveis dos fatores |
| `q` | número de métodos no ensemble |
| `metodos` | métodos do ensemble |
| `parte` | `grade completa` ou `fase 1 (grupos)` |
| `hash_cortes` | hash de todos os cortes (bases × folds × atributos) |
| `equivalente_a` | configuração canônica com os mesmos cortes; é ela que tem resultado no banco |
| `cortes_por_atributo` | média de cortes por atributo (Eq. 5.2) |

**`cba_grade.db`** (mesmo esquema dos bancos do MARCA)
- **`experiments`:** `dataset` = `<config>/<base>`, mais `status`.
- **`fold_results`:** `experiment_id`, `fold`, `f1` (F1-macro), `size` (regras após a poda), `time`.

O banco **não guarda as regras**, então o tamanho do antecedente (Eq. 5.3) não sai daqui.

## Procedência

Pipeline do CBA: `cba_marca_apriori_10k`:
- MarcaApriori com suporte inicial 0,5, confiança 0, até 10 mil regras e antecedente de até 5 itens;
- CBARank, M1Prune e OrdinalClassifier.

O pipeline é o mesmo das linhas de base. Ele roda com `marca-exp run` em modo local a partir de `C:\Repositórios\marca-packages`.

| Repositório | Branch | Commit |
|---|---|---|
| marca | main | `f97310c` |
| marca-presets | exp/discretizations | `a26bca1` |
| marca-datasets | develop/hannah | `fbea1ee` |
| marca-experiments | study/via-keel-balanced-cba-10k | `6db86ad` + correção local no `_worker.py` |
| marca-rules | main | `3ce3296` |
| marca-workflow | main | `480238e` |

Alterações locais nesses clones, nenhuma commitada (o push está bloqueado):
- **`marca-experiments/src/marca_experiments/_worker.py`:** grava o arquivo de configuração em bytes. No Windows, o `write_text` convertia as quebras de linha e o `validate` acusava hash diferente. A correção não afeta os resultados.
- **`marca/uv.lock` e `marca-presets/*.egg-info`:** gerados pelo `uv` ao montar o ambiente.

## Como retomar ou repetir

- **Notebook:** reexecutar o `01_grade_ensembles.ipynb` é seguro. A geração pula as bases já gravadas e o CBA pula os pares já concluídos.
- **Novas configurações:** acrescentar níveis em `TOLERANCIAS`, `APOIOS`, `CONSENSOS` ou `REFINAMENTOS`, ou uma nova seleção em `SELECOES`, e reexecutar.
- **Painel:**

```powershell
python "C:\Repositórios\MARCA REPOSITÓRIO\experimentos_ed4ac\painel.py"
```

- **Jupyter:** use Python 3.13, porque o NumPy não carrega com o Python 3.14 desta máquina:

```powershell
uv run --no-project --python 3.13 --with jupyterlab --with pandas --with numpy jupyter lab
```

## Resultados (v2, com o CADD, 28/11/2026)

Os números vêm do `02_avaliacao_grade.ipynb` e do `03_selecao_sem_vies.ipynb`. Entre parênteses, quando difere, o valor da v1 (sem o CADD).

**Efeito dos fatores** (grade completa: 144 configurações; teste pareado por base, N = 24; Holm nas comparações par a par):

| Fator | F1 | Regras |
|---|---|---|
| **T** (tolerância) | T3 piora: −0,023 em relação a T2 (Holm p < 0,001; piora em 19 das 24 bases); T1 ≈ T2 | T3 reduz bastante (−46 em relação a T2); T1 aumenta (+11) |
| **A** (apoio) | A2 tende a piorar (−0,011; Holm p = 0,14); A1 ≈ A0 | A2 reduz (−36); A1 reduz pouco (−5); ambos com p < 0,001 |
| **R** (refinamento) | R1 tende a melhorar (+0,003; p = 0,16; melhora em 17 das 24 bases) | R1 reduz (−11; p = 0,056) |
| **S** (seleção) | S2 é a melhor em média (+0,011 em relação a S0; Holm p = 0,22) | S0 tem menos regras que S2 (Holm p = 0,006) |
| **C** (consenso) | sem efeito (média ≈ mediana) | sem efeito |

**Efeito do CADD:**
- **S1:** com o CADD, passa a ter 10 métodos e melhora. A melhor configuração vai de 0,7245 para **0,7268**.
- **S0:** com 21 métodos, a média da grade cai um pouco (0,6992 contra 0,7011) e o número de regras também (138 contra 142).
- **Demais:** S2, G1 e G2–G8 não usam o CADD e ficaram idênticos à v1. Os hashes dos cortes foram conferidos.

**Melhores configurações** (otimistas, porque foram escolhidas nas mesmas bases):

| Configuração | O que é | F1 | Regras | × Khiops (0,7121 / 211 regras) |
|---|---|---|---|---|
| `ens_S1_T1_A1_C2_R1` | o melhor de cada um dos 10 grupos · tolerância 2,5% · apoio ≥ 25% · mediana · refina | **0,7268** | 168 | ΔF1 +0,0147; V/E/D 13/3/8; −20% de regras |
| `ens_S2_T1_A0_C2_R1` | Khiops, CACC e Modified Chi2 · 2,5% · sem apoio mínimo · mediana · refina | 0,7246 | 161 | ΔF1 +0,0125; V/E/D 18/0/6; Holm p = 0,48; −24% |
| `ens_G1_T2_A0_C2_R1` | FUSINTER, Khiops e MODL · 5% · sem apoio mínimo · mediana · refina | 0,7196 | 159 | ΔF1 +0,0075; V/E/D 18/0/6; Holm p = 0,16; −25% |

**Outros resultados:**
- **Ensembles acima do Khiops:** 59 das 150 configurações (v1: 56) têm F1 maior que o do Khiops, o melhor individual.
- **Fronteira de Pareto:** tem 16 ensembles e 5 individuais (CADD, DIBD, UCPD, Mántaras, CACC). Os individuais ocupam a região de poucas regras e F1 baixo.
- **Friedman com os ensembles escolhidos e os 21 do agrupamento:** p = 2e-13, CD = 9,2. Só 7 individuais são significativamente piores que o 1º no rank.
- **Fase 1:** cada ensemble de grupo supera cada membro em F1 médio (18 de 18 comparações), mas nenhuma diferença é significativa após Holm.

**Atenção ao número de regras.** Os −20 a −25% em relação ao Khiops vêm da **média de regras**, dominada pelas bases com muitas regras (penbased, letter, satimage). Base a base, em proporção (média geométrica das razões), a redução é pequena e inconsistente.

### Escolha sem viés (`03_selecao_sem_vies.ipynb`)

A configuração é escolhida pelo F1 médio nas outras 23 bases e avaliada na base deixada de fora (*leave-one-dataset-out*). O melhor individual é escolhido do mesmo modo.

| Estratégia (escolha sem olhar a base avaliada) | F1 sem viés | Regras | Otimismo do número "com viés" | Escolhas nas 24 rodadas |
|---|---|---|---|---|
| **ED4AC S1** (ajusta T, A, C e R) | **0,7268** (v1: 0,7245) | 168 | 0,000 | sempre `S1_T1_A1_C2_R1` |
| Padrão S1 (T2, A0, C2, R0; fixa) | 0,7193 (v1: 0,7178) | 180 | — | — |
| Padrão S2 (fixa) | 0,7176 | 173 | — | — |
| Padrão G1 (fixa) | 0,7158 | 170 | — | — |
| ED4AC S2 | 0,7132 | 176 | +0,011 | 3 configurações |
| Khiops (fixo) | 0,7121 | 211 | — | — |
| Padrão S0 (fixa) | 0,7110 (v1: 0,7092) | 177 | — | — |
| Individual escolhido sem viés | 0,7038 | 209 | +0,008 | Khiops ×23, FUSINTER ×1 |
| ED4AC G1 | 0,7043 | 173 | +0,015 | 2 configurações |
| ED4AC S0 | 0,7023 (v1: 0,7055) | 175 | +0,017 | 3 configurações |
| **ED4AC (todas as 150)** | **0,7005** (v1: 0,6873) | 163 | +0,026 (v1: +0,037) | 3 configurações (`S1_T1_A1_C2_R1` em 22 de 24) |

**O que mostra:**
- **Com o CADD, a escolha entre as 150 configurações ficou mais estável.** `S1_T1_A1_C2_R1` vence em 22 das 24 rodadas e o F1 sem viés sobe de 0,6873 para 0,7005. Mesmo assim, ele ainda fica um pouco abaixo do individual escolhido sem viés (0,7038).
- **Fixar a seleção e ajustar só T, A, C e R é estável.** Em S1, a mesma configuração é escolhida nas 24 rodadas: F1 0,7268, sem viés de escolha da configuração (o viés da definição dos grupos continua).
- **As configurações padrão fixas (T2, A0, C2, R0) de S1, S2 e G1 superam o Khiops em F1** (0,716 a 0,719 contra 0,712), com menos regras na média. Com 24 bases, as diferenças não são significativas.
- **As escolhas convergem para T1, A0 ou A1 e R1.** C é indiferente.
- **Limite:** os grupos e os melhores membros (S1, S2, G1) foram definidos com as 24 bases. Removê-lo exige refazer o agrupamento em cada rodada.

## Cuidados para a avaliação

- **Seleção e avaliação nas mesmas 24 bases.** A comparação mais limpa é ensemble × seus próprios membros.
- **Membros com desvios no código da KEEL.** FUSINTER, Khiops e MODL (G1) e outros têm desvios; ver a validação dos cortes em `marca-datasets/notebooks/validacao_cutpoints/`.
- **Muitas configurações.** Testes globais (Friedman/Nemenyi) com dezenas de configurações têm diferença crítica grande. Analisar o efeito de cada fator (S, T, A, C, R) e comparar as melhores contra os membros com correção para múltiplas comparações.
