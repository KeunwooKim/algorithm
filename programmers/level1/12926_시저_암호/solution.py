def solution(s, n):
    result = []
    for ch in s:
        if ch == " ":
            result.append(" ")
        elif ch.isupper():
            result.append(chr((ord(ch) - ord("A") + n) % 26 + ord("A")))
        else:
            result.append(chr((ord(ch) - ord("a") + n) % 26 + ord("a")))
    return "".join(result)
