from collections import Counter


def solution(participant, completion):
    leftover = Counter(participant) - Counter(completion)
    return next(iter(leftover))
