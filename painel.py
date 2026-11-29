"""Painel local para acompanhar a grade de ensembles ED4AC e o CBA.

Uso:  python painel.py [--port 8765]   e abra http://127.0.0.1:8765

Só lê arquivos (pastas geradas, configuracoes.csv e o banco SQLite em modo somente leitura).
Não altera nada e não depende de pacotes fora da biblioteca padrão.
"""
import argparse
import csv
import json
import sqlite3
import statistics
import time
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import legenda as lg
from legenda import descrever

EXP = Path(__file__).resolve().parent
RESULTADOS = EXP / "resultados"
DB = RESULTADOS / "cba_grade.db"
MANIFESTO = RESULTADOS / "configuracoes.csv"
NOTEBOOK = EXP / "01_grade_ensembles.ipynb"
DESTINO = Path(r"C:\Repositórios\marca-packages\marca-datasets\marca_datasets\data\keel\processed\ensemble_grade\balanced")
DB_INDIVIDUAIS = next((Path(r"C:\Repositórios\MARCA REPOSITÓRIO\Ensemble-Jupyter-develop") / "results")
                      .glob("*via-keel-balanced-cba-10k*/artifacts/marca-results.db"), None)
N_BASES, N_FOLDS = 24, 10


def ler_manifesto():
    if not MANIFESTO.is_file():
        return {}
    with MANIFESTO.open(encoding="utf-8") as f:
        return {r["config"]: r for r in csv.DictReader(f)}


def ler_banco(caminho):
    if caminho is None or not Path(caminho).is_file():
        return [], []
    con = sqlite3.connect(f"{Path(caminho).as_uri()}?mode=ro", uri=True, timeout=5)
    try:
        exps = con.execute("SELECT id, dataset, status, created_at, finished_at FROM experiments").fetchall()
        folds = con.execute("SELECT experiment_id, fold, f1, size, created_at FROM fold_results").fetchall()
    finally:
        con.close()
    return exps, folds


def utc(texto):
    return datetime.strptime(texto, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc).timestamp()


_cache_ref = {}


def referencias():
    """F1 e regras médios dos melhores individuais, para contexto (lidos uma vez)."""
    if _cache_ref or DB_INDIVIDUAIS is None:
        return _cache_ref
    exps, folds = ler_banco(DB_INDIVIDUAIS)
    nome = {i: d for i, d, *_ in exps}
    por_par = {}
    for eid, _, f1, size, _ in folds:
        por_par.setdefault(nome[eid], []).append((f1, size))
    bases = {p.stem for p in (DESTINO / next(iter(sorted(p.name for p in DESTINO.iterdir())), "")).glob("*.npz")} \
        if DESTINO.is_dir() and any(DESTINO.iterdir()) else set()
    por_metodo = {}
    for par, vals in por_par.items():
        metodo, base = par.split("/", 1)
        if base in bases:
            por_metodo.setdefault(metodo, []).append((statistics.mean(v[0] for v in vals),
                                                      statistics.mean(v[1] for v in vals)))
    for metodo, vals in por_metodo.items():
        if len(vals) == len(bases):
            _cache_ref[metodo] = {"F1": statistics.mean(v[0] for v in vals), "Regras": statistics.mean(v[1] for v in vals)}
    return _cache_ref


def impacto(manifesto, por_par, status_par, bases):
    """Impacto medido de cada nível de cada fator (só a grade completa; equivalentes herdam da canônica)."""
    def por_base(cfg):
        par_base = {}
        canon = manifesto[cfg]["equivalente_a"]
        for b in bases:
            vals = por_par.get(f"{canon}/{b}", [])
            if len(vals) >= N_FOLDS and status_par.get(f"{canon}/{b}") == "finished":
                par_base[b] = (statistics.mean(v[1] for v in vals), statistics.mean(v[2] for v in vals))
        return par_base

    linhas = [r for r in manifesto.values() if r.get("parte", "grade completa") == "grade completa"]
    dados = []
    for r in linhas:
        pb = por_base(r["config"])
        if len(pb) == len(bases):
            dados.append((r, pb))
    total_por_nivel = {}
    for r in linhas:
        for f in "STACR":
            total_por_nivel[(f, r[f])] = total_por_nivel.get((f, r[f]), 0) + 1
    saida = []
    for f, (nome_f, niveis) in lg.FATORES.items():
        presentes = [n for n in niveis if total_por_nivel.get((f, n))]
        if not presentes:
            continue
        ref = lg.REFERENCIA[f]
        media_base = {}
        for n in presentes:
            sel = [(r, pb) for r, pb in dados if r[f] == n]
            media_base[n] = ({b: statistics.mean(pb[b][0] for _, pb in sel) for b in bases},
                             {b: statistics.mean(pb[b][1] for _, pb in sel) for b in bases},
                             len(sel), [float(r["cortes_por_atributo"]) for r, _ in sel if r.get("cortes_por_atributo")]) if sel else None
        niveis_out = []
        for n in presentes:
            longo = {"S": lg.SELECAO_LONGA, "T": lg.TOLERANCIA_LONGA, "A": lg.APOIO_LONGO,
                     "C": lg.CONSENSO_LONGO, "R": lg.REFINAMENTO_LONGO}[f].get(n, "")
            item = {"nivel": n, "curto": niveis[n], "longo": longo, "referencia": n == ref,
                    "configs": total_por_nivel[(f, n)], "concluidas": 0}
            mb = media_base.get(n)
            if mb:
                f1b, regb, k, cortes = mb
                item.update({"concluidas": k, "F1": statistics.mean(f1b.values()), "Regras": statistics.mean(regb.values()),
                             "cortes": statistics.mean(cortes) if cortes else None})
                rb = media_base.get(ref)
                if rb and n != ref:
                    d = [f1b[b] - rb[0][b] for b in bases]
                    item.update({"dF1": statistics.mean(d), "bases_melhor": sum(x > 1e-3 for x in d),
                                 "bases_pior": sum(x < -1e-3 for x in d),
                                 "dRegras": statistics.mean(regb[b] - rb[1][b] for b in bases),
                                 "dRegras_pct": 100 * (statistics.mean(regb.values()) / statistics.mean(rb[1].values()) - 1),
                                 "bases_menos_regras": sum(regb[b] < rb[1][b] for b in bases)})
            niveis_out.append(item)
        saida.append({"fator": f, "nome": nome_f, "esperado": lg.EFEITO_ESPERADO[f], "referencia": ref,
                      "niveis": niveis_out})
    return {"fatores": saida, "configs_usadas": len(dados), "configs_total": len(linhas)}


def estado():
    agora = time.time()
    manifesto = ler_manifesto()
    pastas = sorted(p.name for p in DESTINO.iterdir() if p.is_dir()) if DESTINO.is_dir() else []
    bases = sorted({p.stem for pasta in pastas for p in (DESTINO / pasta).glob("*.npz")})
    geradas = {p: len(list((DESTINO / p).glob("*.npz"))) for p in pastas}
    ultimo_arquivo = max((f.stat().st_mtime for p in pastas for f in (DESTINO / p).glob("*.npz")), default=0)

    exps, folds = ler_banco(DB)
    nome = {i: d for i, d, *_ in exps}
    status_par = {d: s for _, d, s, *_ in exps}
    por_par = {}
    for eid, fold, f1, size, criado in folds:
        por_par.setdefault(nome.get(eid, "?"), []).append((fold, f1, size, criado))

    # Grade configuração × base
    celulas, resumo_cfg = [], []
    for cfg in pastas:
        linhas_cfg = []
        for base in bases:
            par = f"{cfg}/{base}"
            vals = por_par.get(par, [])
            st = "concluído" if len(vals) >= N_FOLDS and status_par.get(par) == "finished" else (
                "rodando" if par in status_par else ("pendente" if geradas[cfg] == len(bases) else "gerando"))
            f1 = statistics.mean(v[1] for v in vals) if vals else None
            reg = statistics.mean(v[2] for v in vals) if vals else None
            celulas.append({"config": cfg, "base": base, "estado": st, "folds": len(vals), "F1": f1, "Regras": reg})
            linhas_cfg.append((st, f1, reg))
        feitos = [x for x in linhas_cfg if x[0] == "concluído"]
        m = manifesto.get(cfg, {})
        desc = descrever(cfg, m.get("metodos"))["descricao"]
        for c_ in celulas[-len(bases):]:
            c_["descricao"] = desc
        resumo_cfg.append({"descricao": desc,
            "config": cfg, "S": cfg.split("_")[1], "q": m.get("q"), "metodos": m.get("metodos"),
            "bases_concluidas": len(feitos), "completa": len(feitos) == len(bases),
            "F1": statistics.mean(x[1] for x in feitos) if len(feitos) == len(bases) else None,
            "Regras": statistics.mean(x[2] for x in feitos) if len(feitos) == len(bases) else None,
            "parte": m.get("parte", "grade completa" if cfg.split("_")[1] in {"S0", "S1", "S2", "G1"} else "fase 1 (grupos)"),
        })

    total_pares = len(pastas) * len(bases)
    concluidos = sum(1 for c in celulas if c["estado"] == "concluído")
    rodando = [c for c in celulas if c["estado"] == "rodando"]
    tempos = sorted(utc(v[3]) for vals in por_par.values() for v in vals if v[3])
    janela = [t for t in tempos if t >= agora - 600]
    taxa = len(janela) / 600 if len(janela) > 5 else None          # folds por segundo nos últimos 10 min
    restante_folds = total_pares * N_FOLDS - len(folds)
    eta = restante_folds / taxa if taxa else None
    lock = DB.with_name(DB.name + ".lock").exists()
    gerando = agora - ultimo_arquivo < 120 if ultimo_arquivo else False
    ultimo_fold = tempos[-1] if tempos else None
    if lock or (ultimo_fold and agora - ultimo_fold < 120):
        etapa = "CBA em execução"
    elif gerando:
        etapa = "Gerando ensembles"
    elif total_pares and concluidos == total_pares:
        etapa = "Concluído"
    else:
        etapa = "Parado ou aguardando"

    recentes = sorted(((max(utc(v[3]) for v in vals), par) for par, vals in por_par.items()
                       if status_par.get(par) == "finished"), reverse=True)[:12]
    partes = {}
    for r in resumo_cfg:
        p = partes.setdefault(r["S"], {"S": r["S"], "configs": 0, "concluidas": 0, "pares": 0, "pares_concluidos": 0})
        p["configs"] += 1
        p["concluidas"] += r["completa"]
        p["pares"] += len(bases)
        p["pares_concluidos"] += r["bases_concluidas"]

    return {
        "agora": datetime.now().strftime("%d/%m/%Y %H:%M:%S"),
        "etapa": etapa,
        "bases": bases,
        "configs": len(pastas),
        "configs_manifesto": len(manifesto),
        "equivalentes": sum(1 for r in manifesto.values() if r["config"] != r["equivalente_a"]),
        "pares_total": total_pares, "pares_concluidos": concluidos, "pares_rodando": len(rodando),
        "folds_gravados": len(folds), "folds_total": total_pares * N_FOLDS,
        "taxa_folds_min": taxa * 60 if taxa else None, "eta_min": eta / 60 if eta else None,
        "rodando": rodando[:20],
        "recentes": [{"par": p, "ha_s": agora - t} for t, p in recentes],
        "celulas": celulas,
        "selecoes": sorted(partes.values(), key=lambda p: (p["S"][0] != "S", p["S"])),
        "ranking": sorted([r for r in resumo_cfg if r["completa"]], key=lambda r: -r["F1"])[:15],
        "referencias": {k: v for k, v in sorted(referencias().items(), key=lambda kv: -kv[1]["F1"])[:5]},
        "impacto": impacto(manifesto, por_par, status_par, bases),
        "notebook_modificado": datetime.fromtimestamp(NOTEBOOK.stat().st_mtime).strftime("%d/%m %H:%M")
        if NOTEBOOK.is_file() else None,
    }


PAGINA = r"""<!doctype html>
<html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Painel ED4AC</title>
<style>
:root{--bg:#f6f6f4;--surface:#fcfcfb;--line:#e4e3df;--ink:#0b0b0b;--ink2:#52514e;--muted:#8a8984;
--done-lo:#cfe0f7;--done-hi:#1d5fb0;--run:#eb6834;--pend:#ecebe7;--gen:#f6e7c2;--accent:#2a78d6}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){--bg:#121211;--surface:#1a1a19;--line:#2e2e2c;
--ink:#f0efec;--ink2:#c3c2b7;--muted:#8d8c86;--done-lo:#23395a;--done-hi:#5aa0f0;--run:#d95926;--pend:#262624;--gen:#4a3d1c;--accent:#3987e5}}
:root[data-theme="dark"]{--bg:#121211;--surface:#1a1a19;--line:#2e2e2c;--ink:#f0efec;--ink2:#c3c2b7;--muted:#8d8c86;
--done-lo:#23395a;--done-hi:#5aa0f0;--run:#d95926;--pend:#262624;--gen:#4a3d1c;--accent:#3987e5}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:14px/1.45 system-ui,-apple-system,"Segoe UI",sans-serif}
main{max-width:1280px;margin:0 auto;padding:20px 16px 40px}
header{display:flex;flex-wrap:wrap;align-items:baseline;gap:8px 16px;margin-bottom:16px}
h1{font-size:20px;margin:0}h2{font-size:15px;margin:0 0 10px}.sub{color:var(--ink2);font-size:13px}
.etapa{display:inline-flex;align-items:center;gap:8px;padding:4px 10px;border:1px solid var(--line);border-radius:999px;background:var(--surface);font-weight:600}
.dot{width:9px;height:9px;border-radius:50%;background:var(--muted)}.dot.on{background:var(--run);animation:p 1.2s infinite}.dot.ok{background:var(--accent)}
@keyframes p{50%{opacity:.35}}
.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px;margin-bottom:16px}
.card{background:var(--surface);border:1px solid var(--line);border-radius:10px;padding:14px}
.tile .v{font-size:26px;font-weight:650;font-variant-numeric:tabular-nums}.tile .l{color:var(--ink2);font-size:12.5px}
.bar{height:8px;background:var(--pend);border-radius:4px;overflow:hidden;margin-top:8px}.bar>i{display:block;height:100%;background:var(--accent);border-radius:4px}
.grid2{display:grid;grid-template-columns:2fr 1fr;gap:12px;margin-bottom:12px}@media(max-width:900px){.grid2{grid-template-columns:1fr}}
table{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums;font-size:13px}
th,td{text-align:left;padding:6px 8px;border-bottom:1px solid var(--line)}th{color:var(--ink2);font-weight:600}
td.n,th.n{text-align:right}
.sel{display:grid;grid-template-columns:52px 1fr 92px;gap:8px;align-items:center;margin:6px 0;font-size:13px}
.heat{overflow-x:auto}.hm{display:grid;gap:2px;font-size:11px}.hm .c{height:12px;border-radius:2px;background:var(--pend)}
.hm .lab{color:var(--ink2);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;padding-right:6px;line-height:12px}
.hm .head{writing-mode:vertical-rl;transform:rotate(180deg);color:var(--ink2);height:92px;font-size:11px}
.legend{display:flex;flex-wrap:wrap;gap:14px;align-items:center;color:var(--ink2);font-size:12.5px;margin:8px 0 4px}
.sw{display:inline-block;width:12px;height:12px;border-radius:2px;vertical-align:-2px;margin-right:5px}
.grad{width:90px;height:10px;border-radius:2px;background:linear-gradient(90deg,var(--done-lo),var(--done-hi));display:inline-block;vertical-align:-1px;margin:0 5px}
.imp{display:grid;grid-template-columns:1fr;gap:12px}.imp td:nth-child(2){min-width:340px}.como{background:var(--bg);border:1px solid var(--line);border-radius:8px;padding:10px 12px;font-size:12.5px;color:var(--ink2);margin-bottom:12px}.como b{color:var(--ink)}.como ol{margin:6px 0 0 18px;padding:0}.como li{margin:3px 0}
.imp .f{border:1px solid var(--line);border-radius:8px;padding:12px}.imp h3{margin:0 0 4px;font-size:14px}
.imp p{margin:0 0 8px;color:var(--ink2);font-size:12.5px}.imp td,.imp th{padding:5px 6px;font-size:12.5px;vertical-align:top}
.imp .ref{color:var(--muted);font-size:11.5px}.imp .lg{color:var(--muted);font-size:11.5px;display:block}
.imp td.n,.imp th.n{white-space:nowrap}.up{font-weight:600}.dn{font-weight:600}
#tip{position:fixed;pointer-events:none;background:var(--surface);color:var(--ink);border:1px solid var(--line);border-radius:8px;padding:8px 10px;font-size:12.5px;box-shadow:0 4px 16px rgba(0,0,0,.12);display:none;z-index:9}
.muted{color:var(--muted)}ul.plain{list-style:none;margin:0;padding:0;font-size:13px}ul.plain li{padding:3px 0;border-bottom:1px solid var(--line)}
</style></head><body><main>
<header><h1>Painel ED4AC: grade de ensembles + CBA</h1><span class="etapa"><span id="dot" class="dot"></span><span id="etapa">…</span></span>
<span class="sub" id="atual"></span></header>
<section class="tiles" id="tiles"></section>
<section class="grid2">
 <div class="card"><h2>Progresso por seleção</h2><div id="selecoes"></div></div>
 <div class="card"><h2>Rodando agora</h2><ul class="plain" id="rodando"></ul><h2 style="margin-top:14px">Concluídos por último</h2><ul class="plain" id="recentes"></ul></div>
</section>
<section class="card" style="margin-bottom:12px"><h2>Configuração × base</h2>
<div class="legend"><span><span class="sw" style="background:var(--pend)"></span>pendente</span><span><span class="sw" style="background:var(--gen)"></span>gerando</span>
<span><span class="sw" style="background:var(--run)"></span>rodando</span><span>concluído: F1 baixo<span class="grad"></span>F1 alto</span>
<span class="muted">Passe o mouse numa célula para ver os detalhes.</span></div>
<div class="heat"><div class="hm" id="hm"></div></div></section>
<section class="card" style="margin-bottom:12px"><h2>Impacto de cada regra do ensemble</h2>
<p class="sub" id="imp-sub" style="margin:0 0 10px"></p>
<div class="como"><b>Como cada linha é calculada.</b> Nenhuma regra é rodada isolada: cada configuração é uma combinação completa (S, T, A, C e R) que passou pelo CBA. Exemplo com a linha <b>T1</b>:
<ol>
<li><b>F1 de uma configuração</b> (por exemplo <code>ens_S2_T1_A0_C2_R1</code>): o CBA roda nos 10 folds de cada base; faz-se a média dos folds em cada base e depois a média das 24 bases. <b>Regras</b> é calculado igual, com o número de regras depois da poda.</li>
<li><b>F1 da linha T1</b>: média de <b>todas</b> as configurações que têm T1. São 48: 4 S × 3 A × 2 C × 2 R, ou seja, todas as combinações dos outros fatores.</li>
<li><b>ΔF1</b>: em cada base, (média das configurações com T1) − (média das configurações com o nível de referência, T2), e depois a média das 24 bases. Como a grade é completa, cada configuração com T1 tem a sua "gêmea" com T2, igual em S, A, C e R. O Δ é o efeito médio de trocar <b>só</b> a tolerância, mantendo o resto igual. "Melhora em X, piora em Y" conta as bases (diferenças menores que 0,001 contam como empate).</li>
<li><b>Δ regras</b>: variação % da média de regras em relação à referência. "Menos em k/24" conta as bases em que o nível teve menos regras.</li>
<li><b>Cortes/atrib.</b>: média de cortes por atributo (Eq. 5.2) nas configurações desse nível.</li>
</ol>Isso é o <b>efeito principal</b> de cada regra, ou seja, a média sobre todos os contextos. Se o efeito muda conforme o contexto (interação, por exemplo R1 ajudar mais com T1 do que com T3), isso aparece nos mapas do notebook 02, seção 3.2.</div>
<div class="imp" id="impacto"></div></section>
<section class="grid2">
 <div class="card"><h2>Melhores configurações concluídas (F1 médio nas 24 bases)</h2><table id="ranking"></table></div>
 <div class="card"><h2>Referência: melhores individuais</h2><table id="refs"></table></div>
</section>
<div id="tip"></div>
<script>
const fmt=(v,d=4)=>v==null?'—':v.toLocaleString('pt-BR',{minimumFractionDigits:d,maximumFractionDigits:d});
const pct=(a,b)=>b?Math.round(100*a/b):0;
function cor(f1,lo,hi){const s=getComputedStyle(document.documentElement);const a=s.getPropertyValue('--done-lo').trim(),b=s.getPropertyValue('--done-hi').trim();
 const t=hi>lo?Math.min(1,Math.max(0,(f1-lo)/(hi-lo))):1;const h=x=>[1,3,5].map(i=>parseInt(x.slice(i,i+2),16));const A=h(a),B=h(b);
 return `rgb(${A.map((v,i)=>Math.round(v+(B[i]-v)*t)).join(',')})`}
const tip=document.getElementById('tip');
function render(d){
 document.getElementById('etapa').textContent=d.etapa;
 document.getElementById('dot').className='dot '+(d.etapa.includes('execução')||d.etapa.includes('Gerando')?'on':(d.etapa==='Concluído'?'ok':''));
 document.getElementById('atual').textContent=`atualizado ${d.agora} · ${d.bases.length} bases · notebook salvo ${d.notebook_modificado??'—'}`;
 const T=[['Configurações geradas',`${d.configs}`,`${d.equivalentes} equivalentes no manifesto (herdam o resultado)`],
  ['Pares concluídos (CBA)',`${d.pares_concluidos.toLocaleString('pt-BR')} / ${d.pares_total.toLocaleString('pt-BR')}`,null,pct(d.pares_concluidos,d.pares_total)],
  ['Folds gravados',`${d.folds_gravados.toLocaleString('pt-BR')}`,`de ${d.folds_total.toLocaleString('pt-BR')}`,pct(d.folds_gravados,d.folds_total)],
  ['Ritmo',d.taxa_folds_min?`${fmt(d.taxa_folds_min,0)} folds/min`:'—','últimos 10 minutos'],
  ['Tempo restante',d.eta_min?(d.eta_min<1?'< 1 min':`~${fmt(d.eta_min,0)} min`):'—','estimativa pelo ritmo atual']];
 document.getElementById('tiles').innerHTML=T.map(([l,v,s,p])=>`<div class="card tile"><div class="l">${l}</div><div class="v">${v}</div>${s?`<div class="l">${s}</div>`:''}${p!=null?`<div class="bar"><i style="width:${p}%"></i></div>`:''}</div>`).join('');
 document.getElementById('selecoes').innerHTML=d.selecoes.map(s=>`<div class="sel"><b>${s.S}</b><div class="bar" style="margin:0"><i style="width:${pct(s.pares_concluidos,s.pares)}%"></i></div><span class="muted">${s.concluidas}/${s.configs} configs</span></div>`).join('');
 document.getElementById('rodando').innerHTML=d.rodando.length?d.rodando.map(c=>`<li>${c.config} · <b>${c.base}</b> <span class="muted">(${c.folds}/10 folds)</span></li>`).join(''):'<li class="muted">nada no momento</li>';
 document.getElementById('recentes').innerHTML=d.recentes.length?d.recentes.map(r=>`<li>${r.par} <span class="muted">há ${r.ha_s<60?Math.round(r.ha_s)+' s':Math.round(r.ha_s/60)+' min'}</span></li>`).join(''):'<li class="muted">—</li>';
 const f1s=d.celulas.filter(c=>c.F1!=null&&c.estado==='concluído').map(c=>c.F1);const lo=Math.min(...f1s,1),hi=Math.max(...f1s,0);
 const cfgs=[...new Set(d.celulas.map(c=>c.config))];const hm=document.getElementById('hm');
 hm.style.gridTemplateColumns=`180px repeat(${d.bases.length},minmax(14px,1fr))`;
 let h='<div></div>'+d.bases.map(b=>`<div class="head">${b}</div>`).join('');const idx={};d.celulas.forEach(c=>idx[c.config+'|'+c.base]=c);
 cfgs.forEach(cfg=>{h+=`<div class="lab" title="${cfg}">${cfg.replace('ens_','')}</div>`;d.bases.forEach(b=>{const c=idx[cfg+'|'+b];
  const bg=c.estado==='concluído'?cor(c.F1,lo,hi):(c.estado==='rodando'?'var(--run)':(c.estado==='gerando'?'var(--gen)':'var(--pend)'));
  h+=`<div class="c" style="background:${bg}" data-k="${cfg}|${b}"></div>`})});
 hm.innerHTML=h;hm.onmousemove=e=>{const k=e.target.dataset.k;if(!k){tip.style.display='none';return}const c=idx[k];
  tip.innerHTML=`<b>${c.config}</b><br><span class="muted">${(c.descricao||'').replaceAll(' · ','<br>')}</span><br>${c.base} · ${c.estado} (${c.folds}/10 folds)<br>F1 ${fmt(c.F1)} · regras ${fmt(c.Regras,1)}`;
  tip.style.display='block';tip.style.left=Math.min(e.clientX+14,innerWidth-260)+'px';tip.style.top=(e.clientY+14)+'px'};
 hm.onmouseleave=()=>tip.style.display='none';
 document.getElementById('ranking').innerHTML='<tr><th>#</th><th>Configuração</th><th>O que é</th><th class="n">q</th><th class="n">F1</th><th class="n">Regras</th></tr>'+
  (d.ranking.length?d.ranking.map((r,i)=>`<tr><td>${i+1}</td><td>${r.config}</td><td class="muted" style="font-size:12px">${r.descricao}</td><td class="n">${r.q??'—'}</td><td class="n">${fmt(r.F1)}</td><td class="n">${fmt(r.Regras,1)}</td></tr>`).join(''):'<tr><td colspan="6" class="muted">nenhuma configuração com as 24 bases concluídas ainda</td></tr>');
 if(d.impacto)renderImpacto(d.impacto);
 document.getElementById('refs').innerHTML='<tr><th>Método</th><th class="n">F1</th><th class="n">Regras</th></tr>'+Object.entries(d.referencias).map(([m,v])=>`<tr><td>${m}</td><td class="n">${fmt(v.F1)}</td><td class="n">${fmt(v.Regras,1)}</td></tr>`).join('');
}
function renderImpacto(im){
 const n4=v=>v==null?'—':fmt(v), sgn=(v,d=4)=>v==null?'':(v>0?'+':'')+fmt(v,d);
 document.getElementById('imp-sub').textContent=`Média nas 24 bases das configurações da grade completa (S0, S1, S2, G1) já concluídas: ${im.configs_usadas} de ${im.configs_total}. `+
  `Δ = diferença pareada por base contra o nível de referência (o da configuração padrão). Na coluna de regras, ▼ significa menos regras (modelo menor).`;
 document.getElementById('impacto').innerHTML=im.fatores.map(f=>`<div class="f"><h3>${f.fator} · ${f.nome}</h3><p>${f.esperado}</p>
 <table><tr><th>Nível</th><th>O que faz</th><th class="n">F1</th><th class="n">ΔF1</th><th class="n">Regras</th><th class="n">Δ regras</th><th class="n">Cortes/atrib.</th></tr>
 ${f.niveis.map(n=>`<tr><td><b>${n.nivel}</b>${n.referencia?'<span class="ref"><br>referência</span>':''}</td>
  <td>${n.curto}<span class="lg">${n.longo}</span>${n.concluidas<n.configs?`<span class="lg">${n.concluidas}/${n.configs} configs concluídas</span>`:''}</td>
  <td class="n">${n4(n.F1)}</td>
  <td class="n">${n.dF1==null?'—':(Math.abs(n.dF1)<5e-5?'<span>≈ 0</span>':`<span class="${n.dF1>=0?'up':'dn'}">${n.dF1>=0?'▲':'▼'} ${sgn(n.dF1)}</span>`)+`<br><span class="lg">melhora em ${n.bases_melhor}, piora em ${n.bases_pior}</span>`}</td>
  <td class="n">${n.Regras==null?'—':fmt(n.Regras,0)}</td>
  <td class="n">${n.dRegras==null?'—':`<span>${n.dRegras<=0?'▼':'▲'} ${sgn(n.dRegras_pct,0)}%</span><br><span class="lg">menos em ${n.bases_menos_regras}/24</span>`}</td>
  <td class="n">${n.cortes==null?'—':fmt(n.cortes,1)}</td></tr>`).join('')}</table></div>`).join('');
}
async function tick(){try{const r=await fetch('/api/estado');render(await r.json())}catch(e){document.getElementById('etapa').textContent='painel sem resposta'}}
tick();setInterval(tick,5000);
</script></main></body></html>"""


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path.startswith("/api/estado"):
            corpo, tipo = json.dumps(estado(), default=float).encode(), "application/json; charset=utf-8"
        elif self.path in ("/", "/index.html"):
            corpo, tipo = PAGINA.encode(), "text/html; charset=utf-8"
        else:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", tipo)
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(corpo)

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8765)
    porta = ap.parse_args().port
    print(f"Painel em http://127.0.0.1:{porta}", flush=True)
    ThreadingHTTPServer(("127.0.0.1", porta), Handler).serve_forever()
