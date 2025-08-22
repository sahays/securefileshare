"""Google Cloud Storage operations for secure file sharing."""

import datetime
from pathlib import Path
from typing import Dict, Optional, Any, List
from urllib.parse import urlencode

from google.cloud import storage
from google.cloud.storage import Blob
from google.auth.exceptions import DefaultCredentialsError


class GCSClient:
    """Google Cloud Storage client for secure file operations."""
    
    def __init__(self, project_id: str, bucket_name: str, credentials_path: Optional[str] = None):
        """Initialize GCS client.
        
        Args:
            project_id: Google Cloud project ID
            bucket_name: GCS bucket name
            credentials_path: Path to service account JSON file (optional)
        """
        self.project_id = project_id
        self.bucket_name = bucket_name
        
        try:
            if credentials_path:
                self.client = storage.Client.from_service_account_json(
                    credentials_path, project=project_id
                )
            else:
                self.client = storage.Client(project=project_id)
            
            self.bucket = self.client.bucket(bucket_name)
            
        except DefaultCredentialsError as e:
            raise ValueError(
                "Failed to authenticate with Google Cloud Storage. "
                "Please provide credentials_path or set up Application Default Credentials."
            ) from e
        except Exception as e:
            raise ValueError(f"Failed to initialize GCS client: {e}") from e
    
    def generate_upload_url(
        self,
        object_name: str,
        expires_in: datetime.timedelta,
        max_size_bytes: Optional[int] = None,
        content_type: Optional[str] = None,
        success_redirect: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Generate a presigned URL for uploading a file to GCS.
        
        Args:
            object_name: Name/path for the object in the bucket
            expires_in: How long the URL should be valid
            max_size_bytes: Maximum file size allowed (optional)
            content_type: Required content type (optional)
            success_redirect: URL to redirect to after successful upload
            
        Returns:
            Dictionary containing upload URL and form fields
        """
        expiration = datetime.datetime.utcnow() + expires_in
        
        conditions = []
        fields = {}
        
        # Add content type restriction
        if content_type:
            conditions.append({"Content-Type": content_type})
            fields["Content-Type"] = content_type
        
        # Add file size limit
        if max_size_bytes:
            conditions.append(["content-length-range", 0, max_size_bytes])
        
        # Add success redirect
        if success_redirect:
            conditions.append({"success_action_redirect": success_redirect})
            fields["success_action_redirect"] = success_redirect
        
        try:
            policy = self.bucket.generate_upload_policy(
                conditions=conditions,
                expiration=expiration
            )
            
            upload_url = f"https://storage.googleapis.com/{self.bucket_name}"
            
            return {
                "upload_url": upload_url,
                "object_name": object_name,
                "fields": {**fields, **policy},
                "expires_at": expiration.isoformat(),
                "curl_command": self._generate_curl_command(upload_url, object_name, {**fields, **policy}),
                "html_form": self._generate_html_form(upload_url, object_name, {**fields, **policy})
            }
            
        except Exception as e:
            raise ValueError(f"Failed to generate upload URL: {e}") from e
    
    def generate_download_url(
        self,
        object_name: str,
        expires_in: datetime.timedelta,
        disposition: str = "attachment"
    ) -> Dict[str, Any]:
        """Generate a presigned URL for downloading a file from GCS.
        
        Args:
            object_name: Name/path of the object in the bucket
            expires_in: How long the URL should be valid
            disposition: Content disposition (attachment or inline)
            
        Returns:
            Dictionary containing download URL and metadata
        """
        try:
            blob = self.bucket.blob(object_name)
            
            # Check if object exists
            if not blob.exists():
                raise ValueError(f"Object '{object_name}' not found in bucket '{self.bucket_name}'")
            
            # Refresh blob metadata
            blob.reload()
            
            expiration = datetime.datetime.utcnow() + expires_in
            
            download_url = blob.generate_signed_url(
                version="v4",
                expiration=expiration,
                method="GET",
                response_disposition=f"{disposition}; filename=\"{Path(object_name).name}\""
            )
            
            return {
                "download_url": download_url,
                "object_name": object_name,
                "size_bytes": blob.size,
                "content_type": blob.content_type,
                "created": blob.time_created.isoformat() if blob.time_created else None,
                "updated": blob.updated.isoformat() if blob.updated else None,
                "expires_at": expiration.isoformat(),
                "md5_hash": blob.md5_hash,
                "etag": blob.etag
            }
            
        except Exception as e:
            raise ValueError(f"Failed to generate download URL: {e}") from e
    
    def list_objects(self, prefix: Optional[str] = None, max_results: int = 100) -> List[Dict[str, Any]]:
        """List objects in the bucket.
        
        Args:
            prefix: Filter objects by prefix
            max_results: Maximum number of results
            
        Returns:
            List of object metadata dictionaries
        """
        try:
            blobs = self.client.list_blobs(
                self.bucket,
                prefix=prefix,
                max_results=max_results
            )
            
            objects = []
            for blob in blobs:
                objects.append({
                    "name": blob.name,
                    "size_bytes": blob.size,
                    "content_type": blob.content_type,
                    "created": blob.time_created.isoformat() if blob.time_created else None,
                    "updated": blob.updated.isoformat() if blob.updated else None,
                    "md5_hash": blob.md5_hash,
                    "etag": blob.etag
                })
            
            return objects
            
        except Exception as e:
            raise ValueError(f"Failed to list objects: {e}") from e
    
    def upload_file(self, local_path: str, object_name: str) -> Dict[str, Any]:
        """Upload a file directly to GCS.
        
        Args:
            local_path: Path to local file
            object_name: Name/path for the object in the bucket
            
        Returns:
            Dictionary containing upload metadata
        """
        try:
            blob = self.bucket.blob(object_name)
            blob.upload_from_filename(local_path)
            blob.reload()
            
            return {
                "object_name": object_name,
                "size_bytes": blob.size,
                "content_type": blob.content_type,
                "md5_hash": blob.md5_hash,
                "etag": blob.etag,
                "created": blob.time_created.isoformat() if blob.time_created else None
            }
            
        except Exception as e:
            raise ValueError(f"Failed to upload file: {e}") from e
    
    def delete_object(self, object_name: str) -> bool:
        """Delete an object from the bucket.
        
        Args:
            object_name: Name/path of the object to delete
            
        Returns:
            True if deleted successfully
        """
        try:
            blob = self.bucket.blob(object_name)
            blob.delete()
            return True
            
        except Exception as e:
            raise ValueError(f"Failed to delete object: {e}") from e
    
    def test_connection(self) -> Dict[str, Any]:
        """Test the connection to GCS and bucket access.
        
        Returns:
            Dictionary containing connection test results
        """
        try:
            # Test bucket access
            bucket_exists = self.bucket.exists()
            if not bucket_exists:
                return {
                    "success": False,
                    "error": f"Bucket '{self.bucket_name}' does not exist or is not accessible"
                }
            
            # Test permissions by listing objects (limited)
            list(self.client.list_blobs(self.bucket, max_results=1))
            
            return {
                "success": True,
                "project_id": self.project_id,
                "bucket_name": self.bucket_name,
                "bucket_location": self.bucket.location,
                "bucket_storage_class": self.bucket.storage_class
            }
            
        except Exception as e:
            return {
                "success": False,
                "error": str(e)
            }
    
    def _generate_curl_command(self, upload_url: str, object_name: str, fields: Dict[str, str]) -> str:
        """Generate a curl command for uploading via the presigned URL."""
        form_fields = []
        for key, value in fields.items():
            form_fields.append(f'-F "{key}={value}"')
        
        form_fields.append(f'-F "key={object_name}"')
        form_fields.append('-F "file=@/path/to/your/file"')
        
        return f"curl {' '.join(form_fields)} {upload_url}"
    
    def _generate_html_form(self, upload_url: str, object_name: str, fields: Dict[str, str]) -> str:
        """Generate an HTML form for uploading via the presigned URL."""
        hidden_fields = []
        for key, value in fields.items():
            hidden_fields.append(f'  <input type="hidden" name="{key}" value="{value}">')
        
        hidden_fields.append(f'  <input type="hidden" name="key" value="{object_name}">')
        
        form_html = f"""
<form action="{upload_url}" method="post" enctype="multipart/form-data">
{chr(10).join(hidden_fields)}
  <input type="file" name="file" required>
  <input type="submit" value="Upload">
</form>"""
        
        return form_html.strip()