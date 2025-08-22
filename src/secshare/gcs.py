"""Google Cloud Storage operations for secure file sharing."""

import datetime
import shlex
from pathlib import Path
from typing import Dict, Optional, Any, List
from urllib.parse import urlencode

from google.cloud import storage
from google.cloud.storage import Blob
from google.auth.exceptions import DefaultCredentialsError


class GCSClient:
    """Google Cloud Storage client for secure file operations."""

    def __init__(self, project_id: str, bucket_name: str):
        """Initialize GCS client using Application Default Credentials.

        Args:
            project_id: Google Cloud project ID
            bucket_name: GCS bucket name
        """
        self.project_id = project_id
        self.bucket_name = bucket_name

        try:
            self.client = storage.Client(project=project_id)
            self.bucket = self.client.bucket(bucket_name)

        except DefaultCredentialsError as e:
            raise ValueError(
                "Failed to authenticate with Google Cloud Storage. "
                "Please run 'gcloud auth application-default login' first."
            ) from e
        except Exception as e:
            raise ValueError(f"Failed to initialize GCS client: {e}") from e

    def generate_upload_url(
        self,
        object_name: Optional[str] = None,
        expires_in: datetime.timedelta = None,
        max_size_bytes: Optional[int] = None,
        content_type: Optional[str] = None,
        success_redirect: Optional[str] = None,
        prefix: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Generate a presigned URL for uploading a file to GCS.

        Args:
            object_name: Specific name/path for the object in the bucket (optional)
            expires_in: How long the URL should be valid
            max_size_bytes: Maximum file size allowed (optional)
            content_type: Required content type (optional)
            success_redirect: URL to redirect to after successful upload
            prefix: Allow uploads to any key starting with this prefix (optional)

        Returns:
            Dictionary containing upload URL and form fields
        """
        expiration = datetime.datetime.utcnow() + expires_in

        conditions = []
        fields = {}

        # Handle prefix-based or specific object uploads
        if prefix and not object_name:
            # For prefix uploads, use starts-with condition
            conditions.append(["starts-with", "$key", prefix])
            key_policy = f"Use any filename starting with '{prefix}'"
        elif object_name:
            # For specific object uploads, set the exact key
            fields["key"] = object_name
            key_policy = object_name
        else:
            raise ValueError("Either object_name or prefix must be specified")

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
                conditions=conditions, expiration=expiration
            )

            # Clean any newlines from base64-encoded policy fields immediately
            cleaned_policy = {}
            for key, value in policy.items():
                key = key.replace("\n", "")
                if isinstance(value, str):
                    cleaned_policy[key] = value.replace("\n", "").replace("\r", "")
                else:
                    cleaned_policy[key] = value

            upload_url = f"https://storage.googleapis.com/{self.bucket_name}"

            return {
                "upload_url": upload_url,
                "object_name": object_name or key_policy,
                "prefix": prefix,
                "fields": {**fields, **cleaned_policy},
                "expires_at": expiration.isoformat(),
                "curl_command": self._generate_curl_command(
                    upload_url, prefix or object_name, {**fields, **cleaned_policy}
                ),
                "html_form": self._generate_html_form(
                    upload_url, prefix or object_name, {**fields, **cleaned_policy}
                ),
            }

        except Exception as e:
            raise ValueError(f"Failed to generate upload URL: {e}") from e

    def generate_download_url(
        self,
        object_name: str,
        expires_in: datetime.timedelta,
        disposition: str = "attachment",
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
                raise ValueError(
                    f"Object '{object_name}' not found in bucket '{self.bucket_name}'"
                )

            # Refresh blob metadata
            blob.reload()

            expiration = datetime.datetime.utcnow() + expires_in

            download_url = blob.generate_signed_url(
                version="v4",
                expiration=expiration,
                method="GET",
                response_disposition=f'{disposition}; filename="{Path(object_name).name}"',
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
                "etag": blob.etag,
            }

        except Exception as e:
            raise ValueError(f"Failed to generate download URL: {e}") from e

    def list_objects(
        self, prefix: Optional[str] = None, max_results: int = 100
    ) -> List[Dict[str, Any]]:
        """List objects in the bucket.

        Args:
            prefix: Filter objects by prefix
            max_results: Maximum number of results

        Returns:
            List of object metadata dictionaries
        """
        try:
            blobs = self.client.list_blobs(
                self.bucket, prefix=prefix, max_results=max_results
            )

            objects = []
            for blob in blobs:
                objects.append(
                    {
                        "name": blob.name,
                        "size_bytes": blob.size,
                        "content_type": blob.content_type,
                        "created": (
                            blob.time_created.isoformat() if blob.time_created else None
                        ),
                        "updated": blob.updated.isoformat() if blob.updated else None,
                        "md5_hash": blob.md5_hash,
                        "etag": blob.etag,
                    }
                )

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
                "created": blob.time_created.isoformat() if blob.time_created else None,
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
                    "error": f"Bucket '{self.bucket_name}' does not exist or is not accessible",
                }

            # Test permissions by listing objects (limited)
            list(self.client.list_blobs(self.bucket, max_results=1))

            return {
                "success": True,
                "project_id": self.project_id,
                "bucket_name": self.bucket_name,
                "bucket_location": self.bucket.location,
                "bucket_storage_class": self.bucket.storage_class,
            }

        except Exception as e:
            return {"success": False, "error": str(e)}

    def _generate_curl_command(
        self, upload_url: str, object_name_or_prefix: str, fields: Dict[str, str]
    ) -> str:
        """Generate a curl command for uploading via the presigned URL."""
        form_fields = []
        
        # Add all form fields
        for key, value in fields.items():
            # Fields should already be cleaned, but ensure no newlines and spaces
            clean_value = str(value).replace("\n", "").replace("\r", "").strip()
            form_fields.append(f'--form "{key}={clean_value}"')

        # Only add key if not already in fields (for specific object uploads)
        if "key" not in fields:
            if object_name_or_prefix.endswith("/"):
                form_fields.append(f'--form "key={object_name_or_prefix}YOUR_FILENAME"')
            else:
                form_fields.append(f'--form "key={object_name_or_prefix}"')

        form_fields.append('--form "file=@/path/to/your/file"')
        
        # Generate as single line to avoid any wrapping issues
        form_fields_str = ' '.join(form_fields)
        return f'curl {form_fields_str} "{upload_url}"'

    def _generate_html_form(
        self, upload_url: str, object_name_or_prefix: str, fields: Dict[str, str]
    ) -> str:
        """Generate an HTML form for uploading via the presigned URL."""
        hidden_fields = []
        for key, value in fields.items():
            hidden_fields.append(
                f'  <input type="hidden" name="{key}" value="{value}">'
            )

        # Only add key field if not already in fields (for specific object uploads)
        key_input = ""
        if "key" not in fields:
            if object_name_or_prefix.endswith("/"):
                key_input = f'  <input type="text" name="key" placeholder="Enter filename" required pattern="{object_name_or_prefix}.*">'
            else:
                hidden_fields.append(
                    f'  <input type="hidden" name="key" value="{object_name_or_prefix}">'
                )

        form_html = f"""
<form action="{upload_url}" method="post" enctype="multipart/form-data">
{chr(10).join(hidden_fields)}
{key_input}
  <input type="file" name="file" required>
  <input type="submit" value="Upload">
</form>"""

        return form_html.strip()
