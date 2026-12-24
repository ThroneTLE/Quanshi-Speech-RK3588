# 贡献与跨设备评测

请用独立分支提交小范围改动和对照结果。只提交汇总数据，不上传私人录音、逐字稿、密钥、权重、设备序列号或未经授权的库。

## RTX 5070 Laptop

建议分支 perf/rtx5070-laptop。安装同一版本 transcribe.cpp 的 Python 绑定及支持 CUDA 的运行库，配置 TRANSCRIBE_LIBRARY 并准备本地 Q8_0 模型。用相同音频对比 CPU 与 CUDA。记录笔记本供电方式、实际显存、功率限制、驱动、后端和线程数。检查是否真的选择了目标设备。

```sh
python resident.py --backend cpu --model model.gguf --repeat 3 a.wav b.wav
python resident.py --backend cuda --model model.gguf --repeat 3 a.wav b.wav
```

此脚本需要 numpy 和 transcribe_cpp，预载音频、单独计加载与首段预热，再测常驻推理。确认输出不是空文本。重复结果一致也不能证明识别正确。

## Redmi 手机

建议分支 perf/redmi-android。先确认实际型号、SoC、系统版本、可用内存、ABI 和可用后端。先测 ARM64 CPU，再单独验证 Vulkan 或平台加速后端。不要直接应用绑定 RK3588 核心编号和 Linux 环境的补丁。手机尚未实测。

在能运行 Python 的本机环境，可用下列通用计时器包装自己的本地命令。替换 your-asr 和参数，保留 {wav} 占位。只运行可信程序。每个进程必须等待推理真正完成并以退出码表示成功。

```sh
python bench.py --wav a.wav --wav b.wav --repeat 3 -- your-asr --input "{wav}"
```

每片单独启动的耗时包含进程和模型加载，与常驻结果分开报告。Android 原生程序也可自行按相同口径计时。

## 提交内容

- 说明硬件、系统、后端、构建版本、模型量化、线程和电源模式。短句、长段、混合队列分开测。每组固定切片，至少三轮。
- 报告有效音频秒、总墙钟秒、总音频秒除以总墙钟秒、最慢轮、峰值内存、温度和回退次数。没有功率计时不用占用率推算节电比例。
- 对照人工复核的语义，单列人名、数字、否定、漏句和技术含义变化。同音且不改变语义的写法另计。结果中不附实际谈话。
- 提交前执行 `python -B -m unittest -v`。优化实现与基线用同一组输入，说明未运行的设备测试。
