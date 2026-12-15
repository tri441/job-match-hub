"""Per-query ranking metrics. Unjudged items are non-relevant; zero denominators yield 0."""
import math
THRESHOLD = 2

def dcg(grades, k=10):
    return sum((2**g-1)/math.log2(i+2) for i,g in enumerate(grades[:k]))

def ndcg_at_k(ranking, labels, k=10):
    ideal=dcg(sorted(labels.values(), reverse=True), k)
    return dcg([labels.get(j,0) for j in ranking],k)/ideal if ideal else 0.0

def precision_at_k(ranking, labels, k=10):
    if k<=0: raise ValueError('k must be positive')
    return sum(labels.get(j,0)>=THRESHOLD for j in ranking[:k])/k

def recall_at_k(ranking, labels, k=10):
    if k<=0: raise ValueError('k must be positive')
    relevant=sum(g>=THRESHOLD for g in labels.values())
    return sum(labels.get(j,0)>=THRESHOLD for j in ranking[:k])/relevant if relevant else 0.0
