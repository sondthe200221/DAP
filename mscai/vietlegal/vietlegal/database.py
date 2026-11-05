"""PostgreSQL authoritative store; no local corpus files at serving time."""
import os
from contextlib import contextmanager
import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

SCHEMA = '''
CREATE TABLE IF NOT EXISTS vl_releases (
 id text PRIMARY KEY, config jsonb NOT NULL, manifest jsonb NOT NULL,
 state text NOT NULL DEFAULT 'staging', created_at timestamptz NOT NULL DEFAULT now());
CREATE TABLE IF NOT EXISTS vl_records (
 release_id text REFERENCES vl_releases(id), id text, ordinal integer NOT NULL,
 body jsonb NOT NULL, PRIMARY KEY(release_id,id));
CREATE INDEX IF NOT EXISTS vl_record_order ON vl_records(release_id,ordinal);
CREATE TABLE IF NOT EXISTS vl_assets (
 release_id text REFERENCES vl_releases(id), name text, content bytea NOT NULL,
 sha256 text NOT NULL, PRIMARY KEY(release_id,name));
CREATE TABLE IF NOT EXISTS vl_users (
 id uuid PRIMARY KEY, username text UNIQUE NOT NULL, password_hash text NOT NULL,
 role text NOT NULL CHECK(role IN ('user','admin')), created_at timestamptz DEFAULT now());
CREATE TABLE IF NOT EXISTS vl_sessions (
 token_hash text PRIMARY KEY, user_id uuid REFERENCES vl_users(id),
 expires_at timestamptz NOT NULL);
CREATE TABLE IF NOT EXISTS vl_conversations (
 id uuid PRIMARY KEY, user_id uuid REFERENCES vl_users(id), title text NOT NULL,
 memory jsonb NOT NULL DEFAULT '{}', revision integer NOT NULL DEFAULT 0,
 created_at timestamptz DEFAULT now(), updated_at timestamptz DEFAULT now());
CREATE TABLE IF NOT EXISTS vl_messages (
 id uuid PRIMARY KEY, conversation_id uuid REFERENCES vl_conversations(id) ON DELETE CASCADE,
 role text NOT NULL, content text NOT NULL, detail jsonb NOT NULL DEFAULT '{}',
 created_at timestamptz NOT NULL DEFAULT clock_timestamp());
CREATE INDEX IF NOT EXISTS vl_message_order ON vl_messages(conversation_id,created_at,id);
CREATE TABLE IF NOT EXISTS vl_uploads (
 id uuid PRIMARY KEY, user_id uuid REFERENCES vl_users(id),
 conversation_id uuid REFERENCES vl_conversations(id), scope text NOT NULL CHECK(scope IN ('private','shared')),
 filename text NOT NULL, object_key text NOT NULL, sha256 text NOT NULL,
 state text NOT NULL DEFAULT 'queued', metadata jsonb NOT NULL DEFAULT '{}',
 error text, attempts integer NOT NULL DEFAULT 0, lease_until timestamptz,
 created_at timestamptz DEFAULT now(), updated_at timestamptz DEFAULT now());
CREATE TABLE IF NOT EXISTS vl_upload_chunks (
 upload_id uuid REFERENCES vl_uploads(id) ON DELETE CASCADE, ordinal integer,
 text text NOT NULL, start_offset integer NOT NULL, end_offset integer NOT NULL,
 PRIMARY KEY(upload_id,ordinal));
ALTER TABLE vl_uploads ADD COLUMN IF NOT EXISTS lease_token uuid;
ALTER TABLE vl_upload_chunks ADD COLUMN IF NOT EXISTS chunk_hash text;
ALTER TABLE vl_upload_chunks ADD COLUMN IF NOT EXISTS index_fingerprint text;
CREATE INDEX IF NOT EXISTS vl_upload_chunk_cache ON vl_upload_chunks(chunk_hash,index_fingerprint);
CREATE UNIQUE INDEX IF NOT EXISTS vl_upload_artifact_unique
 ON vl_uploads(user_id,scope,sha256,conversation_id) NULLS NOT DISTINCT WHERE state<>'deleted';
CREATE TABLE IF NOT EXISTS vl_index_profiles (
 collection_name text PRIMARY KEY,fingerprint text NOT NULL,recipe jsonb NOT NULL,
 created_at timestamptz NOT NULL DEFAULT now());
CREATE TABLE IF NOT EXISTS vl_events (
 id bigserial PRIMARY KEY, user_id uuid, action text NOT NULL,
 detail jsonb NOT NULL, created_at timestamptz DEFAULT now());
CREATE TABLE IF NOT EXISTS vl_rate_limits (
 key text PRIMARY KEY, window_start timestamptz NOT NULL, attempts integer NOT NULL);
'''

@contextmanager
def connect():
    dsn = os.environ.get('VIETLEGAL_DATABASE_URL')
    if not dsn:
        raise RuntimeError('VIETLEGAL_DATABASE_URL is required')
    with psycopg.connect(dsn, row_factory=dict_row, connect_timeout=10) as db:
        yield db

def schema_lock(db):
    db.execute("SELECT pg_advisory_xact_lock(hashtextextended('vietlegal.schema',0))")

def secure_tables(db):
    # Supabase exposes public tables through PostgREST. Only the trusted backend
    # DB owner may access these tables; application sessions are not Supabase JWTs.
    schema_lock(db)
    db.execute("""DO $$ DECLARE t record; r text; BEGIN
      FOR t IN SELECT n.nspname AS schemaname,c.relname AS tablename,c.relrowsecurity
               FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
               WHERE n.nspname=current_schema() AND c.relkind='r' AND starts_with(c.relname,'vl_')
               ORDER BY c.relname LOOP
        IF NOT t.relrowsecurity THEN
          EXECUTE format('ALTER TABLE %I.%I ENABLE ROW LEVEL SECURITY',t.schemaname,t.tablename);
        END IF;
        EXECUTE format('REVOKE ALL ON TABLE %I.%I FROM PUBLIC',t.schemaname,t.tablename);
        FOREACH r IN ARRAY ARRAY['anon','authenticated'] LOOP
          IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname=r) THEN
            EXECUTE format('REVOKE ALL ON TABLE %I.%I FROM %I',t.schemaname,t.tablename,r);
          END IF;
        END LOOP;
      END LOOP;
    END $$""")

def initialize():
    with connect() as db:
        schema_lock(db)
        db.execute(SCHEMA)
        secure_tables(db)

def audit(user_id, action, detail):
    with connect() as db:
        db.execute('INSERT INTO vl_events(user_id,action,detail) VALUES (%s,%s,%s)',
                   (user_id,action,Jsonb(detail)))

def load_release(config):
    release_id = config['data']['release_id']
    with connect() as db:
        release = db.execute('SELECT * FROM vl_releases WHERE id=%s AND state=%s',
                             (release_id,'active')).fetchone()
        if not release: raise ValueError('Data release is absent or not activated')
        records = [r['body'] for r in db.execute(
            'SELECT body FROM vl_records WHERE release_id=%s ORDER BY ordinal',(release_id,))]
    if len(records) != release['manifest']['records']:
        raise ValueError('Database record count mismatch')
    merged = {**release['config'], **config}
    merged['data'] = {**release['config']['data'], **config['data']}
    merged['data_quality'] = release['config'].get('data_quality',{})
    merged['retrieval'] = config['retrieval']
    return records, merged, release['manifest']
