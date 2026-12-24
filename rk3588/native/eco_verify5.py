import time


def generate(a, z, known, limit=384, span=7, prefilled=None, adaptive=False):
    if not 1 <= span <= 32:
        raise ValueError("span")
    if len(z) >= 2048:
        raise ArithmeticError("context limit")
    a.runtime.clear_kv_cache(False)
    start = time.monotonic()
    first = a.verify(z, True)
    if not first or not 0 <= int(first[0]) < 151645:
        raise ArithmeticError("empty or invalid initial token")
    item = int(first[0])
    if prefilled is not None:
        prefilled.set()
    out = [item]
    cursor = 0
    prefill = time.monotonic() - start
    past = a.runtime.get_kv_cache_size(1)[0]
    if past != len(z):
        raise ArithmeticError("bad prompt cache")
    guesses = accepted = steps = rollback = 0
    while len(out) < limit and item != 151645:
        guess = [item]
        idx = -1
        best = 0
        meta = False
        for j in range(cursor, min(cursor + 14, len(known))):
            if known[j] != item:
                continue
            common = 1
            while (
                common < 6
                and common <= j
                and common < len(out)
                and known[j - common] == out[-1 - common]
            ):
                common += 1
            if common > best:
                best = common
                idx = j
        if item == 60 and (len(out) < 4 or out[-4] != 42474):
            guess += [42474, 15]
            meta = True
        elif item == 42474:
            guess.append(15)
            meta = True
        elif len(out) >= 3 and out[-3] == 42474 and 15 <= item <= 24:
            guess.append(60)
            meta = True
        elif item == 1773:
            guess.append(58)
            meta = True
            if idx >= 0:
                cursor = idx + 1
        elif idx >= 0 and item > 100:
            cursor = idx + 1
            # One matching token is a weak anchor. Grow only on longer matches.
            width = min(span, 1 + best) if adaptive else span
            for g in known[cursor : cursor + width - 1]:
                guess.append(g)
                if g == 1773:
                    guess.append(58)
                    break
        guess = guess[: min(limit - len(out), span)]
        if past + len(guess) >= 2048:
            raise ArithmeticError("context limit")
        preds = a.verify(guess)
        if any(not 0 <= int(token) <= 151645 for token in preds):
            raise ArithmeticError("invalid token")
        if len(preds) != len(guess):
            raise ArithmeticError("partial logit callback")
        steps += 1
        guesses += len(guess) - 1
        for j, v in enumerate(preds):
            item = int(v)
            out.append(item)
            if item == 151645 or j + 1 == len(guess) or guess[j + 1] != item:
                break
            accepted += 1
            if not meta:
                cursor = min(len(known), idx + j + 1)
        if j + 1 < len(guess):
            a.runtime.clear_kv_cache(False, [past + j + 1], [past + len(guess)])
            rollback += 1
        past += j + 1
        if a.runtime.get_kv_cache_size(1)[0] != past:
            raise ArithmeticError("unexpected KV size")
        if steps > 12 and guesses >= 18 and accepted < 0.55 * guesses:
            raise ArithmeticError("draft rejected")
    if out[-1] != 151645:
        raise ArithmeticError("generation limit")
    return dict(
        prefill=prefill,
        time=time.monotonic() - start,
        ids=out,
        steps=steps,
        accepted=accepted,
        guesses=guesses,
        rollback=rollback,
    )

def rejection(a, min_accept=0.75):
    """Acceptance is evidence about the draft, not calibrated ASR confidence."""
    if not 0 <= min_accept <= 1:
        raise ValueError("min_accept")
    ids = a["ids"]
    if len(ids)<2 or ids[-1]!=151645 or 151645 in ids[:-1]:
        return "invalid_eos"
    if not 0 <= a["accepted"] <= a["guesses"] or a["guesses"]<3:
        return "insufficient_evidence"
    if a["accepted"] < min_accept*a["guesses"]:
        return "low_accept"
    return ""
