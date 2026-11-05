"""Create a private local account. No default password and no credentials in Git."""
import argparse
import getpass
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from vietlegal.settings import load_environment
from vietlegal.database import initialize
from vietlegal.identity import create_user

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('username');p.add_argument('--admin',action='store_true');a=p.parse_args()
    load_environment();initialize();password=getpass.getpass('Mat khau (it nhat 12 ky tu): ')
    if password!=getpass.getpass('Nhap lai mat khau: '):raise SystemExit('Passwords differ')
    user=create_user(a.username,password,'admin' if a.admin else 'user')
    print('Created',user['username'],user['role'])
