from eco_native import *
from rkllm_binding import RKLLMTokenInput


class Draft(Native):
    def cb(self, ptr, ctx, state):
        if state == LLMCallState.RKLLM_RUN_ERROR:
            self.error = True
        if state == LLMCallState.RKLLM_RUN_NORMAL and ptr:
            if self.plain:
                self.out.append(int(ptr.contents.token_id))
                return 1
            a = ptr.contents.logits
            if (
                a.logits
                and 0 < a.num_tokens <= 600
                and 151600 <= a.vocab_size <= 152500
            ):
                y = np.ctypeslib.as_array(a.logits, shape=(a.num_tokens, a.vocab_size))
                scores = y[-(1 if self.prefill else a.num_tokens) :]
                winners = scores.argmax(axis=1)
                if not np.isfinite(scores[np.arange(len(winners)), winners]).all():
                    self.error = True
                    return 1
                self.out.extend(winners.tolist())
                return 1
        return 0

    def verify(self, x, first=False):
        self.out = []
        self.error = False
        self.prefill = first
        i = RKLLMInput()
        i.role = b"user"
        if first:
            i.input_type = RKLLMInputType.RKLLM_INPUT_EMBED
            i.embed_input = RKLLMEmbedInput(
                x.ctypes.data_as(ctypes.POINTER(ctypes.c_float)), len(x)
            )
        else:
            i.input_type = RKLLMInputType.RKLLM_INPUT_TOKEN
            ids = (ctypes.c_int32 * len(x))(*x)
            i.token_input = RKLLMTokenInput(ids, len(x))
        p = RKLLMInferParam()
        self.plain = (first and bool(os.getenv("FAST_PREFILL"))) or (
            not first and len(x) == 1 and bool(os.getenv("FAST_STEP"))
        )
        p.mode = (
            RKLLMInferMode.RKLLM_INFER_GENERATE
            if self.plain
            else RKLLMInferMode.RKLLM_INFER_GET_LOGITS
        )
        p.keep_history = 0
        self.runtime.run(i, p)
        if not self.out or self.error:
            raise ArithmeticError("no predictions")
        return self.out


if __name__ == "__main__":
    a = Draft("moss-native.rkllm", 10)
    try:
        x = prompt("short.f32")
        for z in (x, [58, 15, 13], [15, 15, 60]):
            print(
                "step", a.verify(z, z is x), a.runtime.get_kv_cache_size(1), flush=True
            )
    finally:
        a.close()
