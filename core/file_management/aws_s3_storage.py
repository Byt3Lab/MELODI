from __future__ import annotations

from typing import Union, List, Dict, Any

from .storage_interface import StorageInterface, StorageFile

try:
    import boto3
    from botocore.exceptions import ClientError
except ImportError:
    boto3 = None

class S3Storage(StorageInterface):
    """
    Implementation of storage on AWS S3.
    """
    def __init__(self, aws_access_key_id, aws_secret_access_key, bucket_name, region_name=None, endpoint_url=None):
        if not boto3:
            raise ImportError("boto3 is required for S3 storage.")
        
        client_kwargs = {
            'aws_access_key_id': aws_access_key_id,
            'aws_secret_access_key': aws_secret_access_key,
            'region_name': region_name,
        }
        if endpoint_url:
            client_kwargs['endpoint_url'] = endpoint_url

        self.s3 = boto3.client('s3', **client_kwargs)
        self.bucket_name = bucket_name
        self.endpoint_url = endpoint_url

    def get_public_url(self, filename: str, path_dir: Union[str, List[str]] = "") -> str:
        key = self._get_safe_path(filename, path_dir)
        return f"https://{self.bucket_name}.s3.amazonaws.com/{key}"

    async def save(self, file, filename: str, path_dir: Union[str, List[str]] = "", access_rights: str = "rw", visibility: str = "private") -> StorageFile:
        import mimetypes
        key = self._get_safe_path(filename, path_dir)
        
        # Determine ACL
        acl = 'public-read' if visibility == 'public' else 'private'
        
        try:
            # Check if file is a file-like object or bytes
            if hasattr(file, 'read'):
                file.seek(0)
                data = file.read()
            else:
                data = file

            self.s3.put_object(
                Bucket=self.bucket_name,
                Key=key,
                Body=data,
                ACL=acl,
                Metadata={
                    'access_rights': access_rights,
                    'created_at': self._now()
                }
            )
            
            file_size = len(data) if isinstance(data, bytes) else 0
            mime_type = getattr(file, "content_type", None) or mimetypes.guess_type(filename)[0] or "application/octet-stream"
            dir_str = path_dir if isinstance(path_dir, str) else "/".join([p for p in path_dir if p])

            metadata = {
                "filename": filename,
                "path": key,
                "created_at": self._now(),
                "modified_at": self._now(),
                "access_rights": access_rights,
                "visibility": visibility,
                "size": file_size,
                "mime_type": mime_type,
                "backend": "s3",
                "url": f"https://{self.bucket_name}.s3.amazonaws.com/{key}"
            }

            from .storage_interface import StorageFile
            return StorageFile(
                filename=filename,
                path_dir=dir_str,
                file_size=file_size,
                mime_type=mime_type,
                storage_backend="s3",
                width=None,
                height=None,
                metadata=metadata
            )
        except ClientError as e:
            print(f"S3 Error: {e}")
            raise e

    def read(self, filename: str, path_dir: Union[str, List[str]] = "") -> bytes:
        key = self._get_safe_path(filename, path_dir)
        try:
            response = self.s3.get_object(Bucket=self.bucket_name, Key=key)
            return response['Body'].read()
        except ClientError as e:
            raise FileNotFoundError(f"S3 File {key} not found: {e}")

    def get_metadata(self, filename: str, path_dir: Union[str, List[str]] = "") -> Dict[str, Any]:
        key = self._get_safe_path(filename, path_dir)
        try:
            response = self.s3.head_object(Bucket=self.bucket_name, Key=key)
            return {
                "filename": filename,
                "path": key,
                "modified_at": response.get('LastModified').isoformat() if response.get('LastModified') else None,
                "size": response.get('ContentLength'),
                "content_type": response.get('ContentType'),
                "backend": "s3",
                "custom_metadata": response.get('Metadata', {})
            }
        except ClientError as e:
            raise FileNotFoundError(f"S3 Metadata for {key} not found: {e}")

    def update(self, filename: str, new_file, path_dir: Union[str, List[str]] = "") -> bool:
        # S3 update is essentially an overwrite
        result = self.save(new_file, filename, path_dir)
        return bool(result)

    def delete(self, filename: str, path_dir: Union[str, List[str]] = "") -> bool:
        key = self._get_safe_path(filename, path_dir)
        try:
            self.s3.delete_object(Bucket=self.bucket_name, Key=key)
            return True
        except ClientError:
            return False
