"""Backup, verify, restore or compare CPU data releases without model execution."""
import argparse
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from vietlegal.data_bundle import backup,verify,restore,compare

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    commands=parser.add_subparsers(dest='command',required=True)
    p=commands.add_parser('backup');p.add_argument('--config',type=Path,default=Path('config.bm25.yaml'));p.add_argument('--output',type=Path,required=True)
    p=commands.add_parser('verify');p.add_argument('archive',type=Path);p.add_argument('--sha256')
    p=commands.add_parser('restore');p.add_argument('archive',type=Path);p.add_argument('--to',type=Path,required=True);p.add_argument('--sha256')
    p=commands.add_parser('compare');p.add_argument('--current',type=Path,required=True);p.add_argument('--candidate',type=Path,required=True)
    parser.add_argument('--report',type=Path)
    args=parser.parse_args()
    if args.command=='backup':result=backup(args.config,args.output)
    elif args.command=='verify':
        value=verify(args.archive,args.sha256);result={'verified':True,'files':len(value['files']),'base_corpus_records':value['base_corpus_records'],'legal_validity_verified':False}
    elif args.command=='restore':result=restore(args.archive,args.to,args.sha256)
    else:result=compare(args.current,args.candidate)
    text=json.dumps(result,ensure_ascii=False,indent=2)+'\n'
    if args.report:
        args.report.parent.mkdir(parents=True,exist_ok=True)
        with args.report.open('x',encoding='utf-8') as stream:stream.write(text)
    print(text)

if __name__=='__main__':main()
