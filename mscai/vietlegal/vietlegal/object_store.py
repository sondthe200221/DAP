"""Persistent original files: S3 in deployment, isolated local store for development."""
import os
from pathlib import Path

class ObjectStore:
    def __init__(self):
        self.bucket=os.environ.get('VIETLEGAL_S3_BUCKET')
        self.root=Path(os.environ.get('VIETLEGAL_OBJECT_ROOT','data/objects')).resolve()
        if self.bucket:
            import boto3
            from botocore.config import Config
            self.s3=boto3.client('s3',endpoint_url=os.environ.get('VIETLEGAL_S3_ENDPOINT'),
                region_name=os.environ.get('VIETLEGAL_S3_REGION','us-east-1'),
                aws_access_key_id=os.environ.get('VIETLEGAL_S3_ACCESS_KEY'),
                aws_secret_access_key=os.environ.get('VIETLEGAL_S3_SECRET_KEY'),
                config=Config(signature_version='s3v4',s3={'addressing_style':'path'},
                    request_checksum_calculation='when_required',response_checksum_validation='when_required',
                    connect_timeout=10,read_timeout=60,retries={'max_attempts':2,'mode':'standard'}))
    def path(self,key):
        p=(self.root/key).resolve()
        if not p.is_relative_to(self.root):raise ValueError('Invalid object key')
        return p
    def put(self,key,data):
        if self.bucket:self.s3.put_object(Bucket=self.bucket,Key=key,Body=data)
        else:
            p=self.path(key);p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
    def get(self,key):
        return self.s3.get_object(Bucket=self.bucket,Key=key)['Body'].read() if self.bucket else self.path(key).read_bytes()
    def delete(self,key):
        if self.bucket:self.s3.delete_object(Bucket=self.bucket,Key=key)
        else:self.path(key).unlink(missing_ok=True)
