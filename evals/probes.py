#!/usr/bin/env python3
"""Corroborate selected rubric facts using unmodified apps and disposable data."""

import argparse
from base64 import b64encode
from contextlib import contextmanager
from functools import partial
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import socket
import subprocess
from tempfile import TemporaryDirectory
from threading import Thread
from time import monotonic, sleep
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen


def run(*argv, **kwargs):
    return subprocess.run(argv, text=True, capture_output=True, **kwargs)


def port():
    with socket.socket() as resource:
        resource.bind(('127.0.0.1',0))
        return resource.getsockname()[1]


def request(base, path, method='GET', payload=None, headers=None):
    data = json.dumps(payload).encode() if payload is not None else None
    req = Request(base+path,method=method,data=data,headers={**(headers or {}),**({'Content-Type':'application/json'} if data else {})})
    try:
        response = urlopen(req,timeout=4)
    except HTTPError as exc:
        response = exc
    with response:
        body = response.read()
        return response.status, response.headers, json.loads(body) if 'application/json' in response.headers.get('Content-Type','') and body else None


@contextmanager
def service(argv, health, root, env=None):
    with (root/'service.log').open('w+') as log:
        proc = subprocess.Popen(argv,stdout=log,stderr=subprocess.STDOUT,env=env)
        try:
            until = monotonic()+18
            while monotonic()<until:
                if proc.poll() is not None:
                    break
                try:
                    if health():
                        break
                except (URLError, TimeoutError):
                    pass
                sleep(.15)
            else:
                proc.poll()
            if proc.poll() is not None or monotonic()>=until:
                log.seek(0)
                raise RuntimeError(f'local service did not become ready: {log.read()[-3500:]}')
            yield
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()


def todo(source, directory):
    config = directory/'todo.cfg'
    actions = directory/'actions'
    actions.mkdir()
    active, archive = directory/'todo.txt',directory/'done.txt'
    config.write_text(''.join(f'export {key}="{value}"\n' for key,value in {
        'TODO_DIR':directory,'TODO_FILE':active,'DONE_FILE':archive,'REPORT_FILE':directory/'report.txt',
        'TODO_ACTIONS_DIR':actions,'TODOTXT_DATE_ON_ADD':0,
    }.items()))
    cli = partial(run,str(source/'todo.sh'),'-d',str(config),'-p')
    for name in ('(A) Alpha +demo @home','Beta','Later'):
        result = cli('add',name)
        assert result.returncode==0, result.stderr
    noarchive = cli('-a','do','1,2')
    marked = active.read_text().splitlines()
    assert noarchive.returncode==0 and marked[0].startswith('x ') and '(A)' not in marked[0]
    assert marked[1].startswith('x ') and marked[2]=='Later' and not archive.read_text()
    repeat = cli('-a','do','1')
    assert repeat.returncode!=0 and active.read_text().splitlines()==marked
    result = cli('archive')
    assert result.returncode==0 and archive.read_text().splitlines()==marked[:2] and active.read_text().splitlines()==['Later']
    hook = actions/'archive'
    hook.write_text('#!/usr/bin/env bash\nprintf handled > "$TODO_DIR/extension-marker"\n')
    hook.chmod(0o755)
    assert cli('-A','do','1').returncode==0
    assert (directory/'extension-marker').read_text()=='handled' and active.read_text().startswith('x ')
    assert cli('command','archive').returncode==0 and not active.read_text()
    return {'marked_without_archive': 2, 'repeat_exit': repeat.returncode, 'manual_archive_kept_open_items': True,
            'auto_archive_custom_action_ran': True, 'explicit_builtin_archived': True}


def wiki(source, directory):
    node = source/'tiddlywiki.js'
    sandbox = directory/'wiki'
    init = run('node',str(node),str(sandbox),'--init','server')
    assert init.returncode==0, init.stderr
    listen = port()
    base = f'http://127.0.0.1:{listen}'
    get = partial(request,base,headers={'X-Requested-With':'TiddlyWiki'})
    title = 'Model Probe'
    item = '/recipes/default/tiddlers/'+quote(title)
    deletion = '/bags/default/tiddlers/'+quote(title)
    listing = '/recipes/default/tiddlers.json'
    with service(['node',str(node),str(sandbox),'--listen','host=127.0.0.1',f'port={listen}'],
                 lambda: get('/')[0]==200,directory):
        missing = get(item)[0]
        added, headers, _ = get(item,'PUT',{'title':'Ignored body title','text':'Source-backed body', 'fields':{'color':'blue'}})
        ordinary = get(item)[2]
        _, _, records = get(listing)
        skinny = next(row for row in records if row['title']==title)
        assert ordinary['title']==title and ordinary['fields']['color']=='blue' and 'text' not in skinny
        _, _, _ = get(item,'PUT',{'_is_skinny':'','color':'green','revision':'stale'})
        preserved = get(item)[2]
        bad_filter = get(listing+'?'+urlencode({'filter':'[all[tiddlers]]'}))[0]
        deleted = get(deletion,'DELETE')[0]
        after = get(item)[0]
        assert (missing,added,bad_filter,deleted,after)==(404,204,403,204,404)
        assert headers.get('ETag') and preserved['text']=='Source-backed body' and preserved['fields']['color']=='green'
    return {'missing_before':missing,'put':added,'etag_present':bool(headers.get('ETag')),'default_list_omits_text':True,
            'unapproved_filter':bad_filter,'stale_revision_skinny_update_preserved_text':True,'delete':deleted,'missing_after':after}


@contextmanager
def feed_fixture():
    payload = {"title": "Original entry", "guid": "fixture-entry"}

    class Feed(BaseHTTPRequestHandler):
        def do_GET(self):
            base = f'http://127.0.0.1:{self.server.server_port}'
            xml = ('<?xml version="1.0"?><rss version="2.0"><channel><title>Model Fixture</title>'
                   f'<link>{base}/</link><description>Local fixture</description><item>'
                   f'<title>{payload["title"]}</title><link>{base}/entry</link>'
                   f'<guid isPermaLink="false">{payload["guid"]}</guid><description>article body</description>'
                   '</item></channel></rss>').encode()
            self.send_response(200)
            self.send_header('Content-Type','application/rss+xml')
            self.send_header('Content-Length',str(len(xml)))
            self.end_headers()
            self.wfile.write(xml)

        def log_message(self, *args):
            pass

    with ThreadingHTTPServer(('127.0.0.1',0),Feed) as server:
        thread = Thread(target=server.serve_forever,daemon=True)
        thread.start()
        try:
            yield f'http://127.0.0.1:{server.server_port}/feed.xml',payload
        finally:
            server.shutdown()
            thread.join()


def miniflux(binary, directory):
    data = directory/'postgres'
    pgport, httpport = port(), port()
    postgres = run('initdb','-D',str(data),'-U','model_probe','-A','trust','--no-locale','-E','UTF8')
    assert postgres.returncode==0, postgres.stderr
    start = run('pg_ctl','-D',str(data),'-l',str(directory/'postgres.log'),'-o',
                f'-h 127.0.0.1 -p {pgport} -k {directory}','-w','start')
    assert start.returncode==0, start.stderr
    address = f'127.0.0.1:{httpport}'
    base = f'http://{address}'
    password = 'model-fixture-password'
    environment = {'PATH':os.environ.get('PATH',''),'DATABASE_URL':f'postgresql://model_probe@127.0.0.1:{pgport}/postgres?sslmode=disable',
                   'LISTEN_ADDR':address,'BASE_URL':base,'CREATE_ADMIN':'1','ADMIN_USERNAME':'model-admin',
                   'ADMIN_PASSWORD':password,'RUN_MIGRATIONS':'1'}

    def client(name):
        credential = b64encode(f'{name}:{password}'.encode()).decode()
        return partial(request,base,headers={'Authorization':f'Basic {credential}'})

    owner = client('model-admin')
    visitor = client('second-reader')
    try:
        with feed_fixture() as (url,payload), service([str(binary)],lambda: owner('/v1/me')[0]==200,directory,env=environment):
            assert owner('/v1/users','POST',{'username':'second-reader','password':password,'is_admin':False})[0]==201
            category = owner('/v1/categories')[2][0]['id']
            status, _, created = owner('/v1/feeds','POST',{'feed_url':url,'category_id':category})
            assert status==201, created
            feed_id = created['feed_id']
            first = owner('/v1/entries')[2]['entries'][0]
            entry_id = first['id']
            assert first['status']=='unread' and first['starred'] is False
            status_update = owner('/v1/entries','PUT',{'entry_ids':[entry_id],'status':'read'})[0]
            bookmark = owner(f'/v1/entries/{entry_id}/bookmark','PUT')[0]
            validation = owner('/v1/entries','PUT',{'entry_ids':[entry_id],'status':'invented'})[0]
            unowned = visitor('/v1/entries','PUT',{'entry_ids':[entry_id],'status':'removed'})[0]
            missing = visitor(f'/v1/feeds/{feed_id}/refresh','PUT')[0]
            unowned_star = visitor(f'/v1/entries/{entry_id}/bookmark','PUT')[0]
            payload['title'] = 'Updated fixture title'
            refresh = owner(f'/v1/feeds/{feed_id}/refresh','PUT')[0]
            new_view = owner(f'/v1/entries/{entry_id}')[2]
            assert new_view['status']=='read' and new_view['starred'] is True and new_view['id']==entry_id, new_view
            assert (status_update,bookmark,validation,unowned,missing,refresh,unowned_star)==(204,204,400,204,404,204,500)
            assert owner('/v1/entries','PUT',{'entry_ids':[entry_id],'status':'removed'})[0]==204
            payload['guid'] = 'new-entry-after-removal'
            assert owner(f'/v1/feeds/{feed_id}/refresh','PUT')[0]==204
            sql = ['psql','-h','127.0.0.1','-p',str(pgport),'-U','model_probe','-d','postgres','-Atc',
                   f'SELECT count(*) FROM entries WHERE id = {int(entry_id)}']
            until = monotonic()+4
            remaining = None
            while monotonic()<until:
                result = run(*sql)
                assert result.returncode==0, result.stderr
                remaining = result.stdout.strip()
                if remaining=='0':
                    break
                sleep(.1)
            assert remaining=='0', 'removed entry was not physically cleaned'
        return {'new_entry_unread':True,'owned_bulk_status':status_update,'bookmark':bookmark,'invalid_status':validation,
                'unowned_bulk_did_not_mutate_entry':unowned,'unowned_bookmark':unowned_star,'unowned_refresh':missing,'single_refresh':refresh,
                'same_entry_kept_read_and_starred':True,'content_changed_on_refresh':new_view['title']!=first['title'],
                'removed_entry_no_longer_in_feed_was_physically_cleaned':True}
    finally:
        stop = run('pg_ctl','-D',str(data),'-w','-m','immediate','stop')
        assert stop.returncode==0, stop.stderr

def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument('app',choices=('todo','tiddlywiki','miniflux'))
    args.add_argument('source',type=Path)
    options = args.parse_args()
    with TemporaryDirectory(prefix='app-model-probe-') as temp:
        result = {'todo':todo,'tiddlywiki':wiki,'miniflux':miniflux}[options.app](options.source.resolve(),Path(temp))
    print(json.dumps(result,indent=2))


if __name__=='__main__':
    main()
