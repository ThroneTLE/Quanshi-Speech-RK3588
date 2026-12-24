# RK3588 实验环境

## ARM 与特征通路

基线为 [transcribe.cpp 0.4.2](https://github.com/handy-computer/transcribe.cpp/tree/275cd50d2c4104c204009a197ac091b9687668e5)。在匹配版本的源代码根目录执行，确保 ggml 已检出。使用干净工作树，成功后再应用。

```sh
git apply --check "$LAB/rk3588/features.patch"
git apply "$LAB/rk3588/features.patch"
cd ggml
git apply --check -p2 "$LAB/rk3588/ecoG.patch"
git apply -p2 "$LAB/rk3588/ecoG.patch"
```

LAB 是本仓库的绝对路径。若 ggml 不是子模块而是普通目录，可在上级对 ecoG.patch 使用默认 -p1。features.patch 对指定上游文件、ecoG.patch 对实验所用 GGML 源码包通过了独立应用检查。Linux AArch64 使用支持 dotprod 的核心，实验编译选项为 `-mtune=cortex-a76 -march=armv8.2-a+dotprod+fp16`。按上游构建说明编译共享库，保持 Python 绑定、CPU 后端和 GGML ABI 一致。不要覆盖系统库。先对照未修改的库核对转写、分段、说话人和耗时。MOSS_STOCK 仅绕过其中的特化矩阵路径，无法恢复所有改动。

特征补丁使用 READ_FEAT 和 WRITE_FEAT 环境变量。在专用进程中指向自己创建的 memfd，禁止将外部输入直接用作路径。输出 1024 维 float32，每 1280 个采样点一个向上取整的特征帧。写成功后通过 Aborted 提前返回，队列会检查字节数。仅用于单段不超过 30 秒的实验。不要将这两个变量设为系统全局变量。

## 解码与异构执行

1. 量化脚本需要自行准备本地 Hugging Face 格式的纯解码器 mossq/、匹配 tokenizer 及校准文件 cal.json。使用兼容的 RKLLM Toolkit、torch 和 transformers，先执行 `python convert.py check`，再运行 `python convert.py`。目标为 W8A8、三 NPU 核、2048 上下文。核调度由厂商运行时执行，NMASK 仅管理 CPU 辅助线程。
2. 使用独占测试板。旧驱动出现过超时，勿在正在录音的生产设备上试跑。Linux 运行时需 numpy、兼容的 rkllm_binding.py 适配器与 librkllmrt.so，放在 RKLLM_HOME 下。接口见 eco_native.py 和 eco_draft2.py。MOSS_HOME 包含 MOSS-Transcribe-Diarize-Q8_0.gguf。工作目录的上级需有 tbind/transcribe_cpp 和 ecoG/libtranscribe.so 及配套库。
3. 工作目录需要自行提供 moss-native.rkllm、pre.f32、post.f32、digits.f32。后三项来自同一解码器的提示前缀、后缀和按 0 到 9 排列的数字嵌入，每行 1024 个小端 float32。每条录音放一个同名追加 .tokens.json 的纯文本 token ID 数组，如 sample.wav.tokens.json。必须用 MOSS 的 tokenizer 编码草稿，不添加特殊 token。音频为单声道 16 kHz PCM16。
4. 确认板子空闲且已配置上述环境后，可用以下命令。NPU_ISOLATED 是操作员确认标志，不会自动隔离设备。

```sh
NPU_ISOLATED=1 TILE_ROWS=48 TILE_COLS=16 MQ_SPIN=128 NMASK=224 FAST_PREFILL=1 SPAN=12 ENC_THREADS=4 python "$LAB/rk3588/native/eco_queue.py" cpu-native 2 sample.wav
```

录音特征、文件名、token 和文本都可能包含隐私。原始队列日志仅限本机检查。对齐候选失败时仅回滚未确认位置。低接受率、缓存异常和过短草稿会触发整段 Q8 复核。公开版输入适配尚未实机验证。仓库不提供模型提取、厂商绑定或完整板级安装环境。

## 实验开关与验收边界

- dynamic-experimental.patch 在保留完整 Mel 归一化的前提下，按有效长度加尾部帧数并向上对齐至 64 帧，减少编码图的填充。仅限单独 CPU 实验。在干净 transcribe.cpp 上应用，默认不设置 MOSS_TAIL_FRAMES。100 和 800 分别保留约 1 秒和 8 秒额外上下文，3000 等同于完整窗口。短句实测有语义反转及说话人数量变化，不能据此替换正式编码器。NPU 队列禁止用缩短后的特征做精度回退。
- FENCE_PREFILL=1 让编码端等待当前解码预填充完成，再开始下一段，后续解码仍可重叠。默认关闭。请在同一批次和频率下对比墙钟、回退、带宽和延迟，尚无硬件提速结论。
- 新保护规则要求至少 3 个候选位置且达到 MIN_ACCEPT（默认 0.75），同时检查终止符、候选范围、回调与 KV 状态。模型返回空预测或无效分数时执行保护路径。接受率不代表识别准确率。既往性能数据早于这些调整。

## Short-turn veto

SHORT_GUARD=1 requires tokenizers and the matching tokenizer.json in the working directory. It adds conservative checks for changed polarity, numbers, signs, units, model identifiers, invalid turn timing and speaker changes. Consecutive non-overlapping turns from S01 are allowed. It cannot detect a shared error, verify a name or prove semantic equivalence. The generic queue still requires full-context features. The dynamic-window tests above used a separate isolated runner with full re-encoding on CPU fallback.

The 100-frame polarity reversal was rejected in a targeted replay. On the six 250-frame adaptive candidates previously accepted, no additional vetoes were triggered after distinguishing lexical compounds from negative commands and allowing same-speaker segmentation. This is a regression check on development examples, not independent validation.

## Isolated short-utterance runner

short_trial.py is the separate test path. Apply features.patch and dynamic-experimental.patch to the original transcribe.cpp tree before building. Use the ARM patch and matching backend as above. Set PYTHONPATH to the binding directory, TRANSCRIBE_LIBRARY to the built libtranscribe.so and LD_LIBRARY_PATH to the library directory. Provide MOSS_HOME, RKLLM_HOME, the local model, embedding files and tokenizer.json. Use an isolated test board and a trusted CPU-only draft server on a Unix socket. Send a little-endian uint32 sample count followed by mono PCM16. The response is a little-endian uint32 byte count followed by UTF-8 text.

```sh
NPU_ISOLATED=1 FAST_PREFILL=1 NMASK=224 MQ_SPIN=128 TILE_ROWS=48 TILE_COLS=16 python "$LAB/rk3588/native/short_trial.py" --socket /path/to/draft.sock --audit sample.wav
```

The draft starts concurrently with encoding. On rejection, discard the short features and rerun full context from PCM. total_s includes this recheck. On a pass, --audit runs an additional full Q8 comparison outside total_s. An exact match concerns text only. Model load, endpoint detection, database and UI delays are excluded. Output contains aggregate metrics per clip. Native libraries may log sensitive tokens on stderr, so keep all logs private.

A board smoke test on two synthetic examples with the experimental libraries exercised both outcomes. A 3.12 s clip took 2.790 s with an exact text match, and a 3.504 s clip was rejected at 4.454 s and finished full rechecking at 23.306 s. No production writes.
