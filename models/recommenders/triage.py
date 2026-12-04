"""Transparent signal triage suggestions; outputs are for human review."""
from __future__ import annotations

import argparse
import json
import math
import random
from datetime import date
from pathlib import Path

import duckdb

ROOT=Path(__file__).resolve().parents[2]


def _ndcg(relevance: list[int], k: int) -> float:
    dcg=sum((2**rel-1)/math.log2(i+2) for i,rel in enumerate(relevance[:k]))
    ideal=sorted(relevance,reverse=True)[:k]
    idcg=sum((2**rel-1)/math.log2(i+2) for i,rel in enumerate(ideal))
    return dcg/idcg if idcg else 0.0


def train(database: Path, as_of: date, seed: int, k: int=5) -> dict:
    with duckdb.connect(str(database)) as db:
        facts=db.execute(f"""SELECT v.drug,v.event,v.a,v.prr,v.ror_ci_lower,v.unstable,
            t.signal_id IS NOT NULL AS is_truth,
            COALESCE(AVG(CASE WHEN a.aeser THEN 1.0 ELSE 0.0 END),0) AS serious_share
            FROM v_disproportionality(DATE '{as_of.isoformat()}') v
            LEFT JOIN truth_signal t ON t.arm=v.drug AND t.aedecod=v.event
            LEFT JOIN ae a ON a.aedecod=v.event
            WHERE v.source='synthetic'
            GROUP BY v.drug,v.event,v.a,v.prr,v.ror_ci_lower,v.unstable,t.signal_id""").fetchall()
        if not facts:
            raise ValueError("No synthetic signal facts are available for triage.")
        # Component weights are intentionally simple and visible to reviewers.
        ranked=[]
        for drug,event,count,prr,lower,unstable,is_truth,serious in facts:
            evidence=max(float(lower or 0),0)
            seriousness=float(serious or 0)
            volume=math.log1p(int(count))
            score=evidence + 2.0*seriousness + 0.25*volume
            explanation={"suggestion":"Review this signal next","evidence_lower_ror_ci":evidence,
                "serious_case_share":seriousness,"log_case_count":volume,
                "weights":{"evidence":1.0,"seriousness":2.0,"volume":0.25},
                "unstable":bool(unstable),"label":"Suggestion for human review"}
            ranked.append({"drug":drug,"event":event,"a":count,"prr":float(prr or 0),
                "truth":bool(is_truth),"score":score,"explanation":explanation})
        ranked.sort(key=lambda row:(-row["score"],row["drug"],row["event"]))
        truth={row["event"] for row in ranked if row["truth"]}
        relevant=[int(row["event"] in truth) for row in ranked]
        ndcg=_ndcg(relevant,k)
        precision=sum(relevant[:k])/max(min(k,len(relevant)),1)
        # A seeded random baseline and a transparent PRR-only baseline.
        rng=random.Random(seed)
        shuffled=ranked.copy(); rng.shuffle(shuffled)
        random_rel=[int(row["truth"]) for row in shuffled]
        prr_sorted=sorted(ranked,key=lambda row:(-row["prr"],row["drug"],row["event"]))
        prr_rel=[int(row["truth"]) for row in prr_sorted]
        metrics={"precision_at_k":precision,"ndcg_at_k":ndcg,"k":k,
            "random_precision_at_k":sum(random_rel[:k])/max(min(k,len(random_rel)),1),
            "random_ndcg_at_k":_ndcg(random_rel,k),
            "prr_precision_at_k":sum(prr_rel[:k])/max(min(k,len(prr_rel)),1),
            "prr_ndcg_at_k":_ndcg(prr_rel,k),"seed":seed}
        model_id=f"rec-triage-{seed}-{as_of.isoformat()}"
        db.execute("DELETE FROM rec_triage WHERE model_id=?",[model_id])
        db.executemany("""INSERT INTO rec_triage(model_id,model_version,trained_through,seed,metrics_json,
            drug,event,rank,priority_score,explanation_json) VALUES (?,?,?,?,?,?,?,?,?,?)""",
            [(model_id,"transparent-1",as_of,seed,json.dumps(metrics,sort_keys=True),row["drug"],row["event"],i+1,
              row["score"],json.dumps(row["explanation"],sort_keys=True)) for i,row in enumerate(ranked)])
    return {"model_id":model_id,"trained_through":as_of.isoformat(),"metrics":metrics,"suggestions":len(ranked)}


def main() -> None:
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database",type=Path,default=ROOT/"data"/"signalforge.duckdb")
    parser.add_argument("--as-of",type=date.fromisoformat,default=date.today())
    parser.add_argument("--seed",type=int,default=42)
    parser.add_argument("--k",type=int,default=5)
    args=parser.parse_args(); print(json.dumps(train(args.database,args.as_of,args.seed,args.k)))


if __name__=="__main__": main()

