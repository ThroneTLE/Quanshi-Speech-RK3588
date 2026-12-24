import os,sys,json,time,pathlib
from pathlib import Path as P
os.environ.update(HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1",CUDA_VISIBLE_DEVICES="",HF_DATASETS_OFFLINE="1")
import torch
print(torch.__version__,flush=True)
from transformers import AutoConfig, AutoTokenizer, AutoModelForCausalLM
from rkllm.api import RKLLM
print("RKLLM API OK",flush=True)
if sys.argv[-1]=="probe": quit()
if not P("mossq/model.safetensors").is_file(): raise FileNotFoundError("Missing prepared MOSS decoder in mossq/")
if not __debug__: raise RuntimeError("Run without -O")
p=str(P("mossq").resolve())
tok=AutoTokenizer.from_pretrained(p,local_files_only=True)
print(len(tok),tok.eos_token_id,tok.encode("[0.13][S01]"),flush=True)
assert tok.eos_token_id==151645
if sys.argv[-1]=='check':quit()
if P("moss-native.rkllm").exists(): raise FileExistsError("moss-native.rkllm")
llm=RKLLM()
def verify(r):print("ret",r,flush=True);assert r==0
verify(llm.load_huggingface(model=p,model_lora=None,device="cpu",dtype="float16",custom_config=None,load_weight=True))
print("loaded",flush=True)
verify(llm.build(do_quantization=True,optimization_level=1,quantized_dtype="W8A8",quantized_algorithm="normal",target_platform="RK3588",num_npu_core=3,extra_qparams=None,dataset="./cal.json",hybrid_rate=0,max_context=2048))
print("built",flush=True)
verify(llm.export_rkllm("./moss-native.rkllm"))
print("DONE",flush=True)
