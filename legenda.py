"""Legenda única das configurações do ED4AC: traduz `ens_<S>_<T>_<A>_<C>_<R>` no que cada parte significa.

Usada pelos notebooks (01, 02, 03), pelo manifesto `resultados/configuracoes.csv` e pelo painel.

Exemplo:
    >>> from legenda import descrever
    >>> descrever("ens_S2_T1_A0_C2_R1", "khiops, cacc, modified_chi2")["descricao"]
    'S2: o melhor dos 3 primeiros grupos [khiops, cacc, modified_chi2] · T1: tolerância 2,5% · A0: sem apoio mínimo · C2: consenso pela mediana · R1: refina intervalos < 5% do treino'
"""

SELECAO = {
    "S0": "todos os métodos do agrupamento",
    "S1": "o melhor de cada grupo",
    "S2": "o melhor dos 3 primeiros grupos",
    **{f"G{k}": f"membros do grupo G{k}" for k in range(1, 11)},
}

TOLERANCIA = {
    "T1": "tolerância 2,5%",
    "T2": "tolerância 5%",
    "T3": "tolerância 10%",
}
TOLERANCIA_LONGA = {
    "T1": "um corte entra no grupo se estiver a até 0,025 (2,5% da faixa do atributo) da mediana do grupo",
    "T2": "um corte entra no grupo se estiver a até 0,05 (5% da faixa do atributo) da mediana do grupo",
    "T3": "um corte entra no grupo se estiver a até 0,10 (10% da faixa do atributo) da mediana do grupo",
}

APOIO = {
    "A0": "sem apoio mínimo",
    "A1": "apoio ≥ 25% dos métodos",
    "A2": "apoio ≥ 50% dos métodos",
}
APOIO_LONGO = {
    "A0": "todo grupo de cortes vale, mesmo proposto por um único método",
    "A1": "um grupo de cortes só vale se ao menos 25% dos métodos do ensemble tiverem corte nele",
    "A2": "um grupo de cortes só vale se ao menos 50% dos métodos do ensemble tiverem corte nele",
}

CONSENSO = {
    "C1": "consenso pela média",
    "C2": "consenso pela mediana",
}
CONSENSO_LONGO = {
    "C1": "o corte final de cada grupo é a média: primeiro dentro de cada método, depois entre os métodos",
    "C2": "o corte final de cada grupo é a mediana: primeiro dentro de cada método, depois entre os métodos",
}

REFINAMENTO = {
    "R0": "sem refinamento",
    "R1": "refina intervalos < 5% do treino",
}
REFINAMENTO_LONGO = {
    "R0": "os cortes do consenso são usados como estão",
    "R1": "intervalos com menos de 5% das instâncias de treino são fundidos ao vizinho de menor entropia",
}

SELECAO_LONGA = {
    "S0": "todos os discretizadores do agrupamento votam (q = 21, com o CADD)",
    "S1": "um representante por grupo: o de maior F1 em cada um dos 10 grupos (q = 10)",
    "S2": "só o melhor de cada um dos 3 grupos de maior F1: Khiops, CACC e Modified Chi2 (q = 3)",
    "G1": "os 3 membros do grupo de maior F1: FUSINTER, Khiops e MODL (q = 3)",
}

# Nível de referência = configuração padrão (a do ensemble_G1 do colega, com seleção S0).
REFERENCIA = {"S": "S0", "T": "T2", "A": "A0", "C": "C2", "R": "R0"}

# O que cada regra faz no consenso e o que se espera dela (antes de ver os resultados).
EFEITO_ESPERADO = {
    "S": "Define quais discretizadores votam. Mais métodos (S0) trazem mais cortes candidatos e mais ruído; "
         "poucos métodos diversos (S2) tendem a um consenso mais limpo.",
    "T": "Define a largura do agrupamento dos cortes. Uma tolerância maior junta cortes mais distantes: forma menos grupos "
         "e gera menos cortes, intervalos e regras. O risco é apagar fronteiras úteis e perder F1.",
    "A": "Define quantos métodos precisam concordar para um grupo de cortes valer. Exigir mais descarta os cortes com "
         "pouco consenso e reduz cortes e regras. O risco é descartar fronteiras corretas vistas por poucos métodos. "
         "Com q = 3, A1 equivale a A0, porque 25% de 3 métodos é 1 método.",
    "C": "Define como se calcula o corte final de cada grupo. A mediana resiste a cortes extremos; a média se desloca "
         "com eles. Muda a posição do corte, não a quantidade.",
    "R": "Funde, depois do consenso, intervalos com poucas instâncias. Remove intervalos esparsos, que geram itens raros "
         "e regras frágeis: tende a reduzir regras e pode ajudar o F1 por evitar sobreajuste.",
}

FATORES = {
    "S": ("Seleção", SELECAO),
    "T": ("Tolerância", TOLERANCIA),
    "A": ("Apoio", APOIO),
    "C": ("Consenso", CONSENSO),
    "R": ("Refinamento", REFINAMENTO),
}


def partes(config: str) -> dict:
    """'ens_S2_T1_A0_C2_R1' -> {'S': 'S2', 'T': 'T1', 'A': 'A0', 'C': 'C2', 'R': 'R1'}."""
    s, t, a, c, r = config.removeprefix("ens_").split("_")
    return {"S": s, "T": t, "A": a, "C": c, "R": r}


def descrever(config: str, metodos: str | None = None) -> dict:
    """Colunas legíveis de uma configuração. `metodos` é a lista de métodos do ensemble (texto)."""
    p = partes(config)
    selecao = SELECAO.get(p["S"], p["S"]) + (f" [{metodos}]" if metodos else "")
    return {
        "selecao_descricao": selecao,
        "tolerancia_descricao": TOLERANCIA[p["T"]],
        "apoio_descricao": APOIO[p["A"]],
        "consenso_descricao": CONSENSO[p["C"]],
        "refinamento_descricao": REFINAMENTO[p["R"]],
        "descricao": " · ".join([f"{p['S']}: {selecao}", f"{p['T']}: {TOLERANCIA[p['T']]}", f"{p['A']}: {APOIO[p['A']]}",
                                 f"{p['C']}: {CONSENSO[p['C']]}", f"{p['R']}: {REFINAMENTO[p['R']]}"]),
    }


def tabela_legenda():
    """Tabela (lista de dicts) com todos os níveis, para exibir nos notebooks."""
    longas = {"T": TOLERANCIA_LONGA, "A": APOIO_LONGO, "C": CONSENSO_LONGO, "R": REFINAMENTO_LONGO}
    linhas = []
    for f, (nome, niveis) in FATORES.items():
        for nivel, curta in niveis.items():
            if f == "S" and nivel.startswith("G") and nivel not in {"G1", "G2", "G3", "G4", "G5", "G6", "G8"}:
                continue
            linhas.append({"fator": f"{f} ({nome})", "nível": nivel, "significado": curta,
                           "detalhe": longas.get(f, {}).get(nivel, "")})
    return linhas
