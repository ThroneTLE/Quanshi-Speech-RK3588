# Quanshi Speech · Intel 核显离线转写

为 Core Ultra 5 225H 和 Mesa Intel Vulkan 驱动配置的 MOSS 中英双语转写工具。使用 Q8_0 权重，支持说话人标记和分段时间戳。音频在本机处理。

首次部署请查看 [安装要求和测试数据](intel/README.md)。已部署的机器可直接执行转写命令。

```bash
./intel/setup
./intel/transcribe "会议.m4a"
./intel/transcribe --fast "语音留言.mp3"
./intel/transcribe a.wav b.wav
./intel/transcribe --resident
./intel/transcribe --json a.wav b.wav
```

普通模式保留上游完整的 30 秒编码窗口。快速模式在梅尔特征归一化后，按实际长度保留至少 2.5 秒尾部填充并向上对齐到 64 帧，最多保留原窗口长度。它只缩短末尾不满 30 秒的窗口，主要适用于短语音。注意力计算的输入发生变化，可能影响文本、说话人和时间戳。重要录音建议使用普通模式。

运行 `./intel/compare` 对比两种模式，也可传入自己的文件。运行 `./intel/bench` 比较线程数和 CPU 基线。运行 `python3 -B -m unittest` 检查辅助工具。

推理引擎基于 [transcribe.cpp](https://github.com/handy-computer/transcribe.cpp)，固定版本见 intel/setup。补丁位于 intel 目录。上游许可见 licenses 目录，模型许可为 Apache-2.0。

[中文人工标注评测](intel/zh-results.md)记录了完整窗口与可选的 `--guarded` 模式对照。默认继续使用完整窗口。
