import os, sys, ctypes, time, json, re
import numpy as np
from pathlib import Path as P

root = P(os.environ["RKLLM_HOME"]).resolve()
sys.path.insert(0, str(root))
from rkllm_binding import (
    RKLLMRuntime,
    RKLLMInput,
    RKLLMInputType,
    RKLLMEmbedInput,
    RKLLMInferParam,
    RKLLMInferMode,
    LLMCallState,
)


def read(f):
    return np.fromfile(f, dtype="<f4").reshape(-1, 1024)


def prompt(f):
    z = read(f)
    digits = read("digits.f32")
    blocks = [read("pre.f32")]
    cur = 0
    for sec in range(5, int(len(z) / 12.5) + 1, 5):
        pos = (sec // 5) * 62
        blocks.extend([z[cur:pos], digits[[int(k) for k in str(sec)]]])
        cur = pos
    blocks.extend([z[cur:], read("post.f32")])
    x = np.ascontiguousarray(np.concatenate(blocks))
    assert np.isfinite(x).all()
    return x


class Native:
    def __init__(self, model, budget):
        self.runtime = r = RKLLMRuntime(str(root / "librkllmrt.so"))
        p = r.create_default_param()
        p.model_path = os.fsencode(P(model).resolve())
        p.top_k = 1
        p.max_new_tokens = budget
        p.max_context_len = 2048
        p.skip_special_token = False
        p.repeat_penalty = 1.0
        p.frequency_penalty = 0.0
        p.presence_penalty = 0.0
        p.is_async = False
        if os.getenv("LITTLE"):
            p.extend_param.enabled_cpus_mask = 15
            p.extend_param.enabled_cpus_num = 4
        if os.getenv("SPLIT"):
            p.extend_param.enabled_cpus_mask = 128
            p.extend_param.enabled_cpus_num = 1
        if os.getenv("NMASK"):
            mask = int(os.environ["NMASK"], 0)
            assert 0 < mask < 256 and mask.bit_count() >= 3
            p.extend_param.enabled_cpus_mask = mask
            p.extend_param.enabled_cpus_num = mask.bit_count()
        p.extend_param.base_domain_id = int(os.getenv("DOM", "0"))
        self.parts = []
        self.ids = []
        self.error = False
        t = time.monotonic()
        r.init(p, self.cb)
        r.set_chat_template(system_prompt="", prompt_prefix="", prompt_postfix="")
        print("loaded", time.monotonic() - t, flush=True)

    def cb(self, ptr, ctx, state):
        if state == LLMCallState.RKLLM_RUN_ERROR:
            self.error = True
        if state == LLMCallState.RKLLM_RUN_NORMAL and ptr:
            v = ptr.contents
            if v.text:
                self.parts.append(v.text)
            self.ids.append(v.token_id)
        return 0

    def run(self, x):
        self.parts = []
        self.ids = []
        self.error = False
        i = RKLLMInput()
        i.role = b"user"
        i.input_type = RKLLMInputType.RKLLM_INPUT_EMBED
        i.embed_input = RKLLMEmbedInput(
            x.ctypes.data_as(ctypes.POINTER(ctypes.c_float)), len(x)
        )
        p = RKLLMInferParam()
        p.mode = RKLLMInferMode.RKLLM_INFER_GENERATE
        p.keep_history = 0
        t = time.monotonic()
        self.runtime.run(i, p)
        dt = time.monotonic() - t
        assert not self.error
        return dict(
            time=dt,
            text=b"".join(self.parts).decode("utf8", "replace"),
            ids=self.ids,
            frames=len(x),
        )

    def close(self):
        self.runtime.destroy()


if __name__ == "__main__":
    m = Native(os.getenv("MODEL", "moss-native.rkllm"), int(sys.argv[1]))
    try:
        for name in sys.argv[2:]:
            r = m.run(prompt(name + ".f32"))
            r["name"] = name
            print(
                name,
                r["frames"],
                round(r["time"], 3),
                len(r["ids"]),
                r["text"][:250],
                flush=True,
            )
            with open(os.getenv("RESULT", "native.jsonl"), "a") as f:
                f.write(json.dumps(r) + "\n")
    finally:
        m.close()
