"""Evaluate the supplemental challenge without changing the official benchmark."""
import argparse
import json
import os
from threading import local
from pathlib import Path
from kb import benchmark, config, graph_rag, llm
from kb.crawl import load_pages


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--faceted", action="store_true", help="also measure faceted GraphRAG")
    args = parser.parse_args()
    assert os.getenv("OPENAI_BASE_URL","").rstrip("/") == "https://openrouter.ai/api/v1" and config.MODEL_STRONG.startswith("deepseek/")
    qs = json.loads(Path("data/questions_challenge.json").read_text(encoding="utf-8"))
    pages = {p["slug"] for p in load_pages()}
    assert len({q["id"] for q in qs}) == len(qs) == 8 and all(set(q["gold_pages"]) <= pages for q in qs)
    systems = benchmark._systems()
    selected = ("flat", "graph", "hybrid")
    if args.faceted:
        systems["graph_faceted"] = graph_rag.faceted_answer
        selected += ("graph_faceted",)
    path = Path("out/deepseek-challenge.jsonl")
    chat_original = llm.chat
    budget = local()
    def chat(prompt, system="You are a helpful assistant.", tier="strong", max_tokens=1024, **kw):
        return chat_original(prompt, system=system, tier=tier, max_tokens=max(getattr(budget,'tokens',1800),max_tokens), **kw)
    llm.chat = chat
    def run(job):
        system, q = job
        row = benchmark.run_one(system, systems[system], q)
        if not row["answer"].strip() or row["reason"] == "No reason provided.":
            budget.tokens = 4096
            try:
                row = benchmark.run_one(system, systems[system], q)
            finally:
                budget.tokens = 1800
        return row
    rows = [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines()] if path.exists() else []
    done = {(r["system"],r["id"]) for r in rows}
    with path.open("a",encoding="utf-8") as f:
        for row in llm.imap(run, [(s,q) for s in selected for q in qs if (s,q["id"]) not in done]):
            if row["error"] or not row["answer"].strip() or row["reason"] == "No reason provided.":
                raise RuntimeError(f"Invalid model output for {row['system']} {row['id']}")
            rows.append(row)
            f.write(json.dumps(row)+"\n")
            f.flush()
            print(row["system"],row["id"],row["score"],flush=True)
    assert len({(r["system"], r["id"]) for r in rows if r["system"] in selected}) == len(selected) * len(qs)
    scores = {s:sum(r["score"] for r in rows if r["system"]==s)/len(qs) for s in selected}
    print(scores, {s:(scores[s]-scores["flat"])*100 for s in selected[1:]})


if __name__ == "__main__":
    main()
