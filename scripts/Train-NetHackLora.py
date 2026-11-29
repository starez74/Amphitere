#!/usr/bin/env python3
"""Experimental Qwen3-0.6B LoRA fine-tuning from manually reviewed NetHack examples.

Requires explicit CUDA-capable Python environment with torch, transformers,
peft, accelerate. Does not download any model, alter the deployed GGUF,
or publish checkpoints. Training is blocked below 10 reviewed examples.
"""
import argparse,json
from pathlib import Path

def main():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument("--base",required=True,type=Path,help="LOCAL Transformers Qwen3-0.6B directory (not GGUF)")
 p.add_argument("--train",required=True,type=Path)
 p.add_argument("--output",required=True,type=Path)
 p.add_argument("--max-steps",type=int,default=50)
 p.add_argument("--max-length",type=int,default=512)
 a=p.parse_args()
 if not (a.base/"config.json").is_file():p.error("Missing local Transformers model config.json")
 if not a.train.is_file():p.error("Missing reviewed train.jsonl")
 if a.output.resolve()==a.base.resolve():p.error("Output must be separate from base checkpoint")
 if a.max_steps<1 or a.max_length<128:p.error("Invalid training limits")
 try:
  import torch
  from transformers import AutoTokenizer,AutoModelForCausalLM,Trainer,TrainingArguments,default_data_collator
  from peft import LoraConfig,TaskType,get_peft_model
 except ImportError as exc:p.error(f"Missing optional dependencies: {exc}")
 if not torch.cuda.is_available():p.error("CUDA unavailable: this experiment needs an NVIDIA GPU")
 rows=[json.loads(line) for line in a.train.read_text(encoding="utf-8").splitlines() if line.strip()]
 if len(rows)<10:p.error("Need at least 10 reviewed training cases")
 tokenizer=AutoTokenizer.from_pretrained(str(a.base),local_files_only=True)
 if tokenizer.pad_token is None:tokenizer.pad_token=tokenizer.eos_token
 model=AutoModelForCausalLM.from_pretrained(str(a.base),local_files_only=True,
  torch_dtype=torch.float16,device_map="auto")
 model.config.use_cache=False
 model.gradient_checkpointing_enable()
 model=get_peft_model(model,LoraConfig(r=8,lora_alpha=16,lora_dropout=0.05,
  target_modules=["q_proj","v_proj"],task_type=TaskType.CAUSAL_LM,bias="none"))
 class Examples(torch.utils.data.Dataset):
  def __len__(self):return len(rows)
  def __getitem__(self,i):
   messages=rows[i]["messages"]
   prefix=tokenizer.apply_chat_template(messages[:-1],tokenize=False,
     add_generation_prompt=True,enable_thinking=False)
   full=prefix+messages[-1]["content"]+tokenizer.eos_token
   tok=tokenizer(full,add_special_tokens=False,return_tensors="pt",
     padding="max_length",truncation=True,max_length=a.max_length)
   prefix_len=len(tokenizer(prefix,add_special_tokens=False)["input_ids"])
   ids=tok["input_ids"].squeeze(0)
   mask=tok["attention_mask"].squeeze(0)
   labels=ids.clone()
   labels[:min(prefix_len,len(labels))]=-100
   labels[mask==0]=-100
   if not (labels!=-100).any():raise ValueError(f"Answer truncated: {rows[i]['id']}")
   return {"input_ids":ids,"attention_mask":mask,"labels":labels}
 training=TrainingArguments(output_dir=str(a.output),max_steps=a.max_steps,
  per_device_train_batch_size=1,gradient_accumulation_steps=8,
  learning_rate=1e-4,fp16=True,logging_steps=5,save_strategy="no",
  report_to="none",remove_unused_columns=False)
 trainer=Trainer(model=model,args=training,train_dataset=Examples(),
  data_collator=default_data_collator)
 trainer.train()
 a.output.mkdir(parents=True,exist_ok=True)
 model.save_pretrained(str(a.output))
 tokenizer.save_pretrained(str(a.output))
 print("LoRA adapter saved; NOT ready for Android. Evaluate held-out answers first.")
if __name__=="__main__":main()
