from minio import Minio
from app.config import settings
import io
import os

# Initialize a global MinIO client
# Uses credentials and endpoint from settings
minio_client = Minio(
    settings.MINIO_ENDPOINT,  # e.g. 'localhost:9000'
    access_key=settings.MINIO_ACCESS_KEY,
    secret_key=settings.MINIO_SECRET_KEY,
    secure=False  # set True if TLS/SSL is enabled
)

# Return the global MinIO client
def get_minio_client():
    return minio_client

# Create a bucket if it does not already exist
def create_bucket(bucket_name):
    if not minio_client.bucket_exists(bucket_name):
        minio_client.make_bucket(bucket_name)

# Test connection by creating a bucket, uploading and verifying a small file
def test_minio_connection():
    bucket_name = "test-bucket"
    create_bucket(bucket_name)

     # Upload test object
    test_content = b"Hello MinIO!"
    object_name = "test.txt"
    minio_client = get_minio_client()
    minio_client.put_object(
        bucket_name,
        object_name,
        data=io.BytesIO(test_content),
        length=len(test_content),
        content_type="text/plain"
    )
    # Verify that object exists
    found = minio_client.stat_object(bucket_name, object_name)
    return {
        "bucket": bucket_name,
        "object": object_name,
        "size": found.size
    }

import os, io
from typing import Optional, Union, BinaryIO

# Ensure bucket exists and return client (reuse if provided)
def create_bucket(bucket_name: str, *, minio_client=None):
    # reuse the same client
    if minio_client is None:
        minio_client = get_minio_client()
    if not minio_client.bucket_exists(bucket_name):
        minio_client.make_bucket(bucket_name)
    return minio_client

# Upload data or file to MinIO
def upload_to_minio(
    bucket_name: str,
    object_name: str,
    *,
    data: Optional[Union[bytes, bytearray, BinaryIO, io.BytesIO]] = None,
    file_path: Optional[str] = None,
    content_type: str = "application/octet-stream",
    minio_client=None,
    length: Optional[int] = None,  # required if passing streaming object
):
    """
    Upload either from in-memory bytes/file-like (preferred in CI) or from a file path.
    Exactly one of (data, file_path) must be provided.
    """
    mc = minio_client or get_minio_client()
    create_bucket(bucket_name, minio_client=mc)

    # Ensure exactly one input source
    if (data is None) == (file_path is None):
        raise ValueError("Provide exactly one of 'data' or 'file_path'.")
   
    # Upload from file path
    if file_path is not None:
        with open(file_path, "rb") as f:
            size = os.path.getsize(file_path)
            mc.put_object(bucket_name, object_name, data=f, length=size, content_type=content_type)
        return object_name

    # data path: normalize to something with a known length
    if isinstance(data, (bytes, bytearray)):
        buf = bytes(data)
        mc.put_object(bucket_name, object_name, data=io.BytesIO(buf), length=len(buf), content_type=content_type)
        return object_name

    # Upload from file-like (stream)
    if hasattr(data, "read"):
        if length is None:
            # read into memory to determine length (fine for screenshots)
            buf = data.read()
            mc.put_object(bucket_name, object_name, data=io.BytesIO(buf), length=len(buf), content_type=content_type)
        else:
            mc.put_object(bucket_name, object_name, data=data, length=length, content_type=content_type)
        return object_name

    raise TypeError("data must be bytes-like or a file-like object.")

# Download object from MinIO and return as decoded UTF-8 string        
def download_file_from_minio(bucket_name, object_name):
    minio_client = get_minio_client()
    response = minio_client.get_object(bucket_name, object_name)
    data = response.read()
    response.close()
    return data.decode("utf-8")
