# Intel Core Ultra 5 225H 本地转写

在仓库根目录运行。Ubuntu 24.04 需要 git、curl、CMake、C++ 编译器、libvulkan-dev、Mesa Intel Vulkan 驱动和 FFmpeg。首次运行 intel/setup，后续可离线转写。依赖和模型保存在 .local，不随 Git 提交。

```bash
./intel/setup
./intel/transcribe "录音.m4a"
./intel/transcribe a.mp3 b.wav
./intel/bench
```

单文件显示时间和说话人，批量模式复用模型，只显示正文。输入先转成临时 16 kHz 单声道 WAV，按整批长度预留磁盘空间。长录音请检查截断提示。使用上游 transcribe.cpp 的 Vulkan 后端和 MOSS Q8_0。编译针对本机 CPU，换机器需重建。可通过 QUANSHI_THREADS 调整辅助线程。

本机 zh-short.wav 11 秒，计时含 CLI 启动与加载，不含 FFmpeg。首次 Vulkan 4 线程 9.531 秒，随后 2 线程 4.636、5.343 秒，8 线程 4.774、5.375 秒，4 线程 5.146 秒。CPU 8 线程 10.799 秒。文本相同，线程差异小，默认使用 2 个辅助线程。短样本无法推断长录音速度或准确率。

## 短录音快速模式

使用 `./intel/transcribe --fast 录音.m4a`。以下为同一轮交替测量的 CLI 耗时（秒），含加载，不含转码。不同轮次的系统负载会影响绝对耗时。

| 样本 | 普通 | 快速 |
|---|---:|---:|
| zh-short | 6.446 | 4.330 |
| jfk | 9.690 | 7.573 |
| fleurs-zh | 6.856 | 4.766 |
| zh-short 复测 | 6.872 | 4.276 |

这三段样本正文相同，时间戳最大差异 0.03 秒。没有验证多说话人准确率。使用 `./intel/compare` 可复测包含转码的端到端时间。
