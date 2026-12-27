"""Provider-neutral, offline token cost ledger using exact decimal arithmetic."""
from __future__ import annotations
import argparse
import csv
from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import json
from pathlib import Path
import sys

MILLION=Decimal(1000000)
class DataError(ValueError): pass

def rate(value,field):
    if isinstance(value,bool): raise DataError(f"invalid rate: {field}")
    try: d=Decimal(str(value))
    except (InvalidOperation,ValueError): raise DataError(f"invalid rate: {field}") from None
    if not d.is_finite() or d<0: raise DataError(f"invalid rate: {field}")
    return d

def load_rates(path):
    with Path(path).open(encoding="utf-8") as f: data=json.load(f,parse_float=Decimal)
    if not isinstance(data,dict) or not data: raise DataError("rates must be a nonempty model mapping")
    rates={}
    for model,row in data.items():
        if not model.strip() or not isinstance(row,dict) or not {"input","output"}<=row.keys():
            raise DataError("each model needs input and output rates per million tokens")
        inp=rate(row["input"],"input")
        rates[model]=(inp,rate(row["output"],"output"),rate(row.get("cached_input",inp),"cached_input"))
    return rates

def integer(row,key,default=None):
    value=row.get(key,default)
    if type(value) is not int or value<0: raise DataError(f"{key} must be a nonnegative integer")
    return value

def parse_record(row):
    if not isinstance(row,dict): raise DataError("record must be a JSON object")
    model=row.get("model")
    if not isinstance(model,str) or not model.strip(): raise DataError("model must be a nonempty string")
    project=row.get("project","unassigned")
    if not isinstance(project,str) or not project.strip(): raise DataError("project must be a nonempty string")
    day=row.get("date")
    try:
        if not isinstance(day,str):raise ValueError
        parsed=date.fromisoformat(day)
        if parsed.isoformat()!=day:raise ValueError
    except ValueError: raise DataError("date must be YYYY-MM-DD") from None
    inp=integer(row,"input_tokens");out=integer(row,"output_tokens");cached=integer(row,"cached_input_tokens",0)
    if cached>inp:raise DataError("cached_input_tokens must be included in input_tokens")
    return {"model":model,"project":project,"date":day,"input_tokens":inp,"output_tokens":out,"cached_input_tokens":cached}

def records(path):
    with Path(path).open(encoding="utf-8") as f:
        for lineno,line in enumerate(f,1):
            if not line.strip():continue
            try:yield parse_record(json.loads(line))
            except (json.JSONDecodeError,DataError) as exc:raise DataError(f"line {lineno}: {exc}") from None

def estimate(row,rates):
    if row["model"] not in rates:return None
    a,b,c=rates[row["model"]]
    return ((row["input_tokens"]-row["cached_input_tokens"])*a+row["output_tokens"]*b+row["cached_input_tokens"]*c)/MILLION

def money(x):return str(x.quantize(Decimal("0.000001"),rounding=ROUND_HALF_UP))

def summarize(rows,rates,group_by="model",start=None,end=None):
    groups={};models=set();total={"records":0,"input_tokens":0,"output_tokens":0,"cached_input_tokens":0,"unpriced_records":0,"cost":Decimal(0)}
    for r in rows:
        if (start and r["date"]<start) or (end and r["date"]>end):continue
        key=r[group_by]; group=groups.setdefault(key,{"records":0,"input_tokens":0,"output_tokens":0,"cached_input_tokens":0,"unpriced_records":0,"cost":Decimal(0)})
        cost=estimate(r,rates)
        if cost is None:models.add(r["model"])
        for target in (group,total):
            target["records"]+=1
            for field in ("input_tokens","output_tokens","cached_input_tokens"):target[field]+=r[field]
            if cost is None: target["unpriced_records"]+=1
            else:target["cost"]+=cost
    def output(r):
        return {**{k:v for k,v in r.items() if k!="cost"},"known_cost_usd":money(r["cost"])}
    return {"group_by":group_by,"currency":"USD","groups":[{"key":k,**output(v)} for k,v in sorted(groups.items())],
            "total":output(total),"unpriced_models":sorted(models)}

def day_type(v):
    try:
        d=date.fromisoformat(v)
        if d.isoformat()!=v:raise ValueError
        return v
    except ValueError:raise argparse.ArgumentTypeError("use YYYY-MM-DD") from None

def main(argv=None):
    p=argparse.ArgumentParser(description="Estimate local LLM usage cost from JSONL and your own USD rates.")
    p.add_argument("usage",help="JSONL usage records");p.add_argument("--rates",required=True)
    p.add_argument("--group-by",choices=["model","project","date"],default="model")
    p.add_argument("--from",dest="start",type=day_type);p.add_argument("--to",dest="end",type=day_type)
    p.add_argument("--format",choices=["text","json","csv"],default="text")
    p.add_argument("--strict",action="store_true",help="Exit 1 when any model has no rate")
    a=p.parse_args(argv)
    if a.start and a.end and a.start>a.end:p.error("--from must not exceed --to")
    try: report=summarize(records(a.usage),load_rates(a.rates),a.group_by,a.start,a.end)
    except (OSError,DataError,ValueError,ArithmeticError) as exc:
        print(f"llm-cost-ledger: {exc}",file=sys.stderr);return 2
    if a.format=="json":print(json.dumps(report,indent=2))
    elif a.format=="csv":
        fields=["key","records","input_tokens","output_tokens","cached_input_tokens","unpriced_records","known_cost_usd"]
        writer=csv.DictWriter(sys.stdout,fieldnames=fields,lineterminator="\n");writer.writeheader()
        # Spreadsheet formula injection protection for external labels.
        for row in report["groups"]:
            safe=dict(row); v=safe["key"]
            if v.lstrip().startswith(("=","+","-","@")) or v.startswith(("\t","\r")):safe["key"]="'"+v
            writer.writerow(safe)
    else:
        for row in report["groups"]:
            print(f"{row['key']}: {row['records']} calls, {row['input_tokens']} in, {row['output_tokens']} out, USD {row['known_cost_usd']} known cost")
        t=report["total"]; print(f"Known total: USD {t['known_cost_usd']} | unpriced records: {t['unpriced_records']}")
        if report["unpriced_models"]:print("Unpriced models: "+", ".join(report["unpriced_models"]))
    return int(bool(a.strict and report["unpriced_models"]))
