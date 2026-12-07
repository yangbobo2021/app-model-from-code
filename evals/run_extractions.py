#!/usr/bin/env python3
"""Run the extraction skill in fresh worktrees with no rubric or prior answers."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / 'skills/extract-app-model'
COMMAND = ['codex','exec','--ephemeral','--ignore-user-config','--ignore-rules','--skip-git-repo-check',
           '--disable','apps','--disable','plugins','-c','sandbox_workspace_write.network_access=false',
           '-c','web_search="disabled"','--model','gpt-6.2-sol','-c','model_reasoning_effort="low"',
           '--sandbox','workspace-write','--json','-']


def inventory(tree):
    return {p.relative_to(tree).as_posix(): sha256(p.read_bytes()).hexdigest()
            for p in tree.rglob('*') if p.is_file() and not p.is_symlink()}


def export(repository, revision, destination):
    destination.mkdir()
    with subprocess.Popen(['git','-C',str(repository),'archive',revision],stdout=subprocess.PIPE) as git:
        with tarfile.open(fileobj=git.stdout,mode='r|') as archive:
            archive.extractall(destination, filter='data')
    if git.returncode:
        raise RuntimeError(f'git archive failed for {repository}')


def materialize(case, checkout, destination):
    if 'distribution' not in case:
        export(checkout, case['revision'], destination)
        return
    tarball = checkout.with_suffix('.tgz')
    expected = case['distribution']['sha256']
    if sha256(tarball.read_bytes()).hexdigest() != expected:
        raise ValueError('distribution checksum did not match case manifest')
    with TemporaryDirectory(prefix='app-model-distribution-') as work:
        with tarfile.open(tarball) as archive:
            archive.extractall(work, filter='data')
        shutil.move(str(Path(work)/'package'), str(destination))


def extract(case, checkout, result):
    result.mkdir()
    with TemporaryDirectory(prefix='app-model-eval-') as folder:
        job = Path(folder)
        materialize(case,checkout,job/'source')
        before = inventory(job/'source')
        shutil.copytree(SKILL,job/'extract-app-model',ignore=shutil.ignore_patterns('__pycache__'))
        prompt = (f"{case['prompt']}\n\nUse the skill at extract-app-model/SKILL.md and the application in source/. "
                  f"The source snapshot is {case['revision']}. Write your artifacts under app-model/. "
                  "Use only supplied files and local tools. Keep source/ and the skill unchanged. Do not deploy anything.")
        (result/'benchmark-prompt.txt').write_text(prompt,encoding='utf-8')
        started = datetime.now(timezone.utc).isoformat()
        with (result/'events.jsonl').open('w') as events, (result/'stderr.log').open('w') as errors:
            try:
                status = subprocess.run(COMMAND,cwd=job,input=prompt,text=True,stdout=events,stderr=errors,timeout=540).returncode
            except subprocess.TimeoutExpired:
                status = 124
        if inventory(job/'source') != before:
            raise RuntimeError('Source tree was modified')
        candidate = job/'app-model/app-model.json'
        stats = {'started':started,'ended':datetime.now(timezone.utc).isoformat(),'exit':status,
                 'source_files':len(before),'source_inventory_sha256':sha256(json.dumps(before,sort_keys=True).encode()).hexdigest()}
        if candidate.is_file():
            shutil.copyfile(candidate,result/candidate.name)
            checked = subprocess.run([sys.executable,str(SKILL/'scripts/check_model.py'),str(candidate),
                                      '--source',str(job/'source'),'--markdown',str(result/'APP-MODEL.md')],capture_output=True,text=True)
            stats.update(checker=checked.returncode, checker_result=json.loads(checked.stdout) if checked.returncode==0 else checked.stderr)
        else:
            stats.update(checker=1,checker_result='missing app-model.json')
        (result/'run.json').write_text(json.dumps(stats,indent=2)+'\n',encoding='utf-8')
        print(result.name,status,stats['checker'],stats['checker_result'],flush=True)
        return result.name,stats['checker']


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out',type=Path)
    parser.add_argument('sources',type=Path)
    parser.add_argument('cases',nargs='+')
    parser.add_argument('--repeats',type=int,default=1)
    args = parser.parse_args()
    catalog = json.loads((ROOT/'evals/cases.json').read_text(encoding='utf-8'))
    args.out.mkdir(parents=True)
    freeze = {'skill':inventory(SKILL),'cases_sha256':sha256((ROOT/'evals/cases.json').read_bytes()).hexdigest(),
              'command':COMMAND, 'cli':subprocess.check_output(['codex','--version'],text=True).strip()}
    (args.out/'frozen.json').write_text(json.dumps(freeze,indent=2)+'\n',encoding='utf-8')
    jobs = [(catalog[name],args.sources/name,args.out/f'{name}-{repeat}') for name in args.cases for repeat in range(1,args.repeats+1)]
    with ThreadPoolExecutor(max_workers=min(4,len(jobs))) as workers:
        statuses = list(workers.map(lambda params: extract(*params), jobs))
    (args.out/'completed.json').write_text(json.dumps(statuses,indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    main()
