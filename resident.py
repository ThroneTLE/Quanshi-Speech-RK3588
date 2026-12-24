"""Resident benchmark for transcribe.cpp 0.4.2. Use --transcribe for explicit transcript output."""
import argparse
import json
import time
import wave


def infer_batch(session, data, size, group=True):
    order=sorted(range(len(data)),key=lambda i:len(data[i])) if group and size>1 else list(range(len(data)))
    out=[None]*len(data)
    opts=dict(timestamps="segment",diarize="on",vocabulary=None)
    for start in range(0,len(order),size):
        ids=order[start:start+size]
        clips=[data[i] for i in ids]
        results=session.run_batch(clips,**opts) if len(ids)>1 else [session.run(clips[0],**opts)]
        for i,result in zip(ids,results,strict=True):
            out[i]=tuple((v.t0_ms,v.t1_ms,v.speaker_id,v.text) for v in result.segments)
    return out


def main():
    import numpy as np
    import transcribe_cpp as tc
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--model",required=True)
    p.add_argument("--backend",required=True,choices=["cpu","cuda","vulkan"])
    p.add_argument("--threads",type=int,default=4)
    p.add_argument("--repeat",type=int,default=3)
    p.add_argument("--batch",type=int,default=1)
    p.add_argument("--verify",action="store_true")
    p.add_argument("--fifo",action="store_true",help="keep input order when forming batches")
    p.add_argument("--transcribe",action="store_true")
    p.add_argument("files",nargs="+")
    args=p.parse_args()
    if min(args.threads,args.repeat,args.batch)<1:
        p.error("threads, batch and repeat must be positive")
    data=[]
    for name in args.files:
        with wave.open(name) as w:
            n=w.getnframes()
            if (w.getnchannels(),w.getsampwidth(),w.getframerate())!=(1,2,16000) or not 0<n<=480000:
                p.error("expected 0-30 s mono 16 kHz PCM16 WAV")
            x=np.frombuffer(w.readframes(n),"<i2").astype("f")/32768
            if len(x)!=n:
                p.error("truncated input")
            data.append(x)
    seconds=sum(map(len,data))/16000
    t=time.perf_counter()
    with tc.Model(args.model,backend=args.backend) as model, model.session(n_threads=args.threads) as session:
        load=time.perf_counter()-t
        device=model.device.kind.lower()
        if device!=args.backend:
            raise RuntimeError(f"requested {args.backend}, got {device}")
        def infer(size):
            return infer_batch(session, data, size, not args.fifo)
        if args.transcribe:
            print(json.dumps(infer(args.batch),ensure_ascii=False))
            return
        t=time.perf_counter()
        infer(args.batch)
        warm=time.perf_counter()-t
        baseline=None
        changed=empty=0
        elapsed=[]
        for _ in range(args.repeat):
            t=time.perf_counter()
            outputs=infer(args.batch)
            elapsed.append(time.perf_counter()-t)
            if baseline is None:
                baseline=outputs
            changed+=sum(a!=b for a,b in zip(outputs,baseline))
            empty+=sum(not any(v[-1].strip() for v in rows) for rows in outputs)
        reference=infer(1) if args.verify else None
        def words(rows):
            return "".join(row[-1] for row in rows)
        print(json.dumps(dict(batch=args.batch,fifo=args.fifo,
            segment_diff=None if reference is None else sum(a!=b for a,b in zip(reference,baseline)),
            text_diff=None if reference is None else sum(words(a)!=words(b) for a,b in zip(reference,baseline)),
            mode="resident",device=device,threads=args.threads,clips=len(data),
            audio_s_per_round=seconds,load_s=load,warmup_s=warm,wall_s=elapsed,
            aggregate_speed=seconds*args.repeat/sum(elapsed),slowest_round_speed=seconds/max(elapsed),
            changed_vs_first=changed,empty_outputs=empty),indent=2))


if __name__=="__main__":
    main()

