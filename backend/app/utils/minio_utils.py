def upload_file_to_minio(
    bucket_name: str, object_name: str, file_path: str, content_type: str
) -> None:
    """
    Upload a file to MinIO.

     Args:
        bucket_name (str): Target bucket name in MinIO.
        object_name (str): Object key (path/filename) to store in the bucket.
        file_path (str): Local filesystem path to the source file.
        content_type (str): MIME type to set on the uploaded object.

    Raises:
        Exception: Re-raises any MinIO client exception so callers can handle it.
    """
    try:
        # Ensure the destination bucket exists; create it if it does not
        if not minio_client.bucket_exists(bucket_name):
            minio_client.make_bucket(bucket_name)

        # Upload the file from disk to MinIO under the given object key
        minio_client.fput_object(
            bucket_name,
            object_name,
            file_path,
            content_type=content_type,
        )

    except Exception as e:
        # Log the error and propagate it to the caller
        print(f"Error uploading to MinIO: {str(e)}")
        raise 