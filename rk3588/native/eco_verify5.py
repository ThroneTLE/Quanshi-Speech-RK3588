import time


def generate(a, z, known, limit=384, span=7):
    a.runtime.clear_kv_cache(False)
    start = time.monotonic()
    item = int(a.verify(z, True)[0])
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
            for g in known[cursor : cursor + span - 1]:
                guess.append(g)
                if g == 1773:
                    guess.append(58)
                    break
        guess = guess[: min(limit - len(out), span)]
        if past + len(guess) >= 2048:
            raise ArithmeticError("context limit")
        preds = a.verify(guess)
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
