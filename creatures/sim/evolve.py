"""Genetic algorithm: evolve creatures that walk forward (+x).

Usage: .venv/bin/python sim/evolve.py --gens 300 --pop 96 --seed 7 --out out/run_seed7.json
Saves, for every generation, the best genome and the fitness statistics, so the
video can show any generation honestly (gen 1 is truly random).
"""
from __future__ import annotations

import argparse
import json
import random
import time
from multiprocessing import Pool

from creature import crossover, mutate, random_genome, robust_fitness


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gens", type=int, default=300)
    ap.add_argument("--pop", type=int, default=96)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--elite", type=int, default=6)
    ap.add_argument("--out", default="out/run.json")
    a = ap.parse_args()
    random.seed(a.seed)

    pop = [random_genome() for _ in range(a.pop)]
    history = {"seed": a.seed, "pop": a.pop, "generations": []}
    with Pool() as pool:
        for gen in range(1, a.gens + 1):
            t0 = time.time()
            fit = pool.map(robust_fitness, pop)
            ranked = sorted(zip(fit, range(len(pop))), reverse=True)
            best_f, best_i = ranked[0]
            history["generations"].append({
                "gen": gen, "best": best_f, "median": sorted(fit)[len(fit) // 2],
                "genome": pop[best_i],
                # keep the whole first generation: the "chaos" opening shot uses it
                **({"all": pop, "all_fit": fit} if gen == 1 else {}),
            })
            print(f"gen {gen:4d}  best {best_f:6.2f} m  median {history['generations'][-1]['median']:6.2f} m"
                  f"  legs {len(pop[best_i]['legs'])}  ({time.time() - t0:.1f}s)", flush=True)

            def pick():   # tournament of 4
                return pop[max(random.sample(range(len(pop)), 4), key=lambda i: fit[i])]

            nxt = [pop[i] for _, i in ranked[:a.elite]]
            while len(nxt) < a.pop:
                child = crossover(pick(), pick()) if random.random() < 0.3 else pick()
                nxt.append(mutate(child))
            pop = nxt
            if gen % 25 == 0 or gen == a.gens:
                with open(a.out, "w") as f:
                    json.dump(history, f)


if __name__ == "__main__":
    main()
