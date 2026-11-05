"""Create idempotent cloud demo accounts; passwords are generated/stored only locally."""
import argparse
import json
import os
from pathlib import Path
import secrets
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts.configure_cloud_free import validate

if __name__=='__main__':
    root=Path(__file__).resolve().parents[1]
    p=argparse.ArgumentParser()
    p.add_argument('--private-config',type=Path,default=root/'data/runtime/cloud-private/cloud-config.json')
    a=p.parse_args();values=json.loads(a.private_config.read_text(encoding='utf-8'))
    validate(values)
    if not values.get('VIETLEGAL_DATABASE_URL'):raise SystemExit('Cloud database missing')
    os.environ['VIETLEGAL_DATABASE_URL']=values['VIETLEGAL_DATABASE_URL']
    from vietlegal.database import connect
    from vietlegal.identity import create_user,password_matches
    file=root/'data/runtime/cloud-private/demo-accounts.json'
    saved=json.loads(file.read_text(encoding='utf-8')) if file.exists() else {}
    for username,role in [('demo-admin','admin'),('demo-user','user')]:
        with connect() as db:
            existing=db.execute('SELECT password_hash,role FROM vl_users WHERE username=%s',(username,)).fetchone()
        if existing:
            if (existing['role']!=role or username not in saved or
                not password_matches(saved[username]['password'],existing['password_hash'])):
                raise SystemExit('Existing account cannot be overwritten; choose credentials privately')
            continue
        # Persist before insert so a connection interruption does not lose the generated secret.
        if username not in saved:saved[username]={'username':username,'password':secrets.token_urlsafe(24),'role':role}
        file.write_text(json.dumps(saved,indent=2),encoding='utf-8')
        create_user(username,saved[username]['password'],role)
    print(json.dumps({'created_or_verified':['demo-admin','demo-user'],'credentials_file':str(file),
                      'passwords_printed':False,'local_accounts_unchanged':True}))
