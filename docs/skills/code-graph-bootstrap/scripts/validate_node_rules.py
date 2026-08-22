#!/usr/bin/env python3
"""Validate AI-executable Node Definition Rules emitted by Bootstrap setting_up."""
from __future__ import annotations
import argparse, json, re, sys
from pathlib import Path

SHA = re.compile(r"^[0-9a-fA-F]{40}$")
RULE_ID = re.compile(r"^[a-z0-9][a-z0-9._-]*$")
KINDS = {"Contract", "Trigger", "Behavior", "Data", "State", "Integration"}
REQUIRED = {"Contract":{"contract_kind","protocol","operation"}, "Trigger":{"trigger_kind"}, "Behavior":{"declaring_type","parameter_types","return_type"}, "Data":{"data_kind"}, "State":{"state_kind","values"}, "Integration":{"integration_kind","protocol"}}

def main() -> int:
    parser=argparse.ArgumentParser(); parser.add_argument('--rules-file',required=True,type=Path); args=parser.parse_args()
    try: doc=json.loads(args.rules_file.read_text(encoding='utf-8-sig'))
    except (OSError,json.JSONDecodeError) as exc: print(f'ERROR: Cannot read rules file: {exc}',file=sys.stderr); return 1
    errors=[]
    if doc.get('schema_version')!='2.0': errors.append("schema_version must be '2.0'")
    if not SHA.fullmatch(str(doc.get('target_commit',''))): errors.append('target_commit must be a 40-character SHA')
    if doc.get('analysis_mode')!='ai_file_analysis': errors.append('analysis_mode must be ai_file_analysis')
    rules=doc.get('rules')
    if not isinstance(rules,list) or not rules: errors.append('rules must be a non-empty array'); rules=[]
    seen=set()
    for index, rule in enumerate(rules):
        prefix=f'rules[{index}]'
        if not isinstance(rule,dict): errors.append(prefix+' must be an object'); continue
        rid=rule.get('rule_id')
        if not isinstance(rid,str) or not RULE_ID.fullmatch(rid) or rid in seen: errors.append(prefix+'.rule_id must be unique and stable')
        seen.add(rid)
        for field in ('language','candidate_object','sub_kind','uncertainty_policy'):
            if not isinstance(rule.get(field),str) or not rule[field].strip(): errors.append(prefix+'.'+field+' must be a non-empty string')
        if rule.get('status')!='confirmed' or not isinstance(rule.get('enabled'),bool): errors.append(prefix+' must have confirmed status and boolean enabled')
        kind=rule.get('kind')
        if kind not in KINDS: errors.append(prefix+'.kind is invalid'); continue
        for field in ('create_when','do_not_create_when'):
            if not isinstance(rule.get(field),list) or not rule[field] or not all(isinstance(v,str) and v.strip() for v in rule[field]): errors.append(prefix+'.'+field+' must be a non-empty string array')
        facts=rule.get('required_facts')
        if not isinstance(facts,dict) or not REQUIRED[kind] <= set(facts): errors.append(prefix+'.required_facts lacks fields required by '+kind)
        if rule.get('uncertainty_policy')!='unresolved': errors.append(prefix+'.uncertainty_policy must be unresolved')
        if not isinstance(rule.get('evidence'),list) or not rule['evidence']: errors.append(prefix+'.evidence must be non-empty')
    if errors:
        print('\n'.join('ERROR: '+e for e in errors),file=sys.stderr); return 1
    print(f'Node definition rule validation passed: {args.rules_file}'); return 0
if __name__=='__main__': raise SystemExit(main())
