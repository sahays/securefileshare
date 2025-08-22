# SecureFileShare

A secure CLI tool for sharing files via Google Cloud Storage with expiring URLs. Share your files or accept uploads with
time-limited, cryptographically signed URLs.

## Features

- **Secure File Sharing**: Generate expiring download URLs for your GCS objects
- **Upload Acceptance**: Create time-limited upload URLs for others to send files to your bucket
- **Expiring URLs**: Configurable expiration times from 1 minute to 7 days
- **Rich CLI Interface**: Progress bars, colored output, and intuitive commands
- **Security First**: IAM-based access control, signed URLs, and audit logging
- **QR Code Support**: Generate QR codes for easy mobile sharing
- **File Integrity**: Automatic checksum verification for uploads/downloads

## Installation

```bash
pip install securefileshare
```

## Quick Start

### 1. Authenticate with Google Cloud

```bash
# Authenticate with your Google Cloud account
gcloud auth application-default login

# Set your project and bucket
secshare config set --project-id my-project --bucket my-secure-bucket
```

### 2. Share Existing Files

```bash
# Share a single file with 1-hour expiration
secshare share document.pdf --expires 1h

# Share multiple files with custom expiration
secshare share *.jpg --expires 24h

# Share a folder recursively
secshare share photos/ --expires 2d --recursive
```

### 3. Accept File Uploads

```bash
# Generate upload URL for a specific filename
secshare accept-upload --filename report.pdf --expires 30m

# Accept uploads to a folder with size limit
secshare accept-upload --prefix "uploads/" --expires 1h --max-size 100MB
```

## Commands

### Configuration

```bash
# Set configuration
secshare config set --project-id PROJECT_ID --bucket BUCKET_NAME

# View current configuration
secshare config show

# Test configuration
secshare config test
```

### Sharing Files (Download URLs)

```bash
# Basic file sharing
secshare share FILE [FILES...] [OPTIONS]

# Options:
--expires DURATION     # Expiration time (1m, 30m, 1h, 24h, 7d)
--recursive, -r         # Include subdirectories
```

### Upload URLs

```bash
# Generate upload URLs
secshare accept-upload [OPTIONS]

# Options:
--filename NAME         # Specific filename for upload
--prefix PATH           # Upload to specific folder
--expires DURATION      # URL expiration time
--max-size SIZE         # Maximum upload size (10MB, 1GB, etc.)
--content-type TYPE     # Restrict file type (image/*, application/pdf)
--show-curl             # Display curl command for upload

# Example: Generate upload URL with curl command
secshare accept-upload --prefix "documents/" --expires 2h --max-size 100MB --show-curl
```

### File Management

```bash
# Upload files directly
secshare upload FILE [FILES...] --path "folder/"

# List bucket contents
secshare list [--prefix PATH]

# Download files
secshare download OBJECT_NAME [--output PATH]
```


## Configuration

### Setup with Service Account Impersonation (Recommended)

For organizations with security policies that prevent service account key creation, use impersonation:

```bash
# 1. Create a service account
gcloud iam service-accounts create secshare-service-account \
  --display-name="Secure File Share Service Account"

# 2. Grant necessary permissions to the service account
gcloud projects add-iam-policy-binding YOUR_PROJECT_ID \
  --member="serviceAccount:secshare-service-account@YOUR_PROJECT_ID.iam.gserviceaccount.com" \
  --role="roles/storage.objectAdmin"

gcloud projects add-iam-policy-binding YOUR_PROJECT_ID \
  --member="serviceAccount:secshare-service-account@YOUR_PROJECT_ID.iam.gserviceaccount.com" \
  --role="roles/iam.serviceAccountTokenCreator"

# 3. Grant yourself permission to impersonate the service account
gcloud iam service-accounts add-iam-policy-binding secshare-service-account@YOUR_PROJECT_ID.iam.gserviceaccount.com \
  --member="user:your-email@domain.com" \
  --role="roles/iam.serviceAccountTokenCreator"

# 4. Authenticate with impersonation
gcloud auth application-default login --impersonate-service-account=secshare-service-account@YOUR_PROJECT_ID.iam.gserviceaccount.com

# 5. Set your project and bucket
secshare config set --project-id YOUR_PROJECT_ID --bucket YOUR_BUCKET_NAME

# 6. Test the configuration
secshare config test
```

**Important**: After making IAM changes or executing the gcloud commands above, you must re-authenticate for the impersonation to work properly:

```bash
gcloud auth application-default login --impersonate-service-account=secshare-service-account@YOUR_PROJECT_ID.iam.gserviceaccount.com
```

### Alternative Setup with Application Default Credentials

For development environments without org policies:

```bash
# Authenticate with your Google Cloud account
gcloud auth application-default login

# Make sure you're not impersonating any service account
gcloud config unset auth/impersonate_service_account

# Set your project and bucket
secshare config set --project-id YOUR_PROJECT_ID --bucket YOUR_BUCKET_NAME

# Test the configuration
secshare config test
```

### Prerequisites

1. Install gcloud CLI
2. Have a Google Cloud project with billing enabled
3. Enable the Cloud Storage API
4. Create a GCS bucket
5. Ensure your user account has Storage Object Admin permissions on the bucket (or use service account impersonation)

### Required IAM Permissions

For service account impersonation, the service account needs:

- `storage.objects.create`
- `storage.objects.delete`
- `storage.objects.get`
- `storage.objects.list`
- `storage.buckets.get`
- `iam.serviceAccounts.signBlob` (for generating signed URLs)

For direct user access, your user account needs the same permissions on the bucket:

```bash
# Grant yourself Storage Object Admin on the bucket
gsutil iam ch user:your-email@domain.com:objectAdmin gs://your-bucket-name
```

### Environment Variables

```bash
export SECSHARE_PROJECT_ID=my-project
export SECSHARE_BUCKET=my-bucket
export SECSHARE_DEFAULT_EXPIRY=1h
```

## Security Features

### Access Control

- IAM-based bucket permissions
- Signed URLs with cryptographic verification

### Data Protection

- Client-side file integrity verification
- Audit logging of all operations

### URL Security

- Configurable expiration times

## Examples

### Share a presentation with colleagues

```bash
secshare share presentation.pptx --expires 2h
```

### Accept contract uploads from clients

```bash
secshare accept-upload --prefix "contracts/" --expires 24h --max-size 50MB --content-type "application/pdf"
```

### Share vacation photos with family

```bash
secshare share vacation-photos/ --recursive --expires 7d
```

## Dependencies

### Core Dependencies

- `google-cloud-storage` - Google Cloud Storage client
- `click` - Command-line interface framework
- `rich` - Rich terminal output and progress bars
- `pydantic` - Configuration validation
- `cryptography` - Additional security utilities


## Development

### Setup Development Environment

```bash
git clone https://github.com/yourusername/securefileshare.git
cd securefileshare
pip install -e ".[dev]"
pre-commit install
```

### Running Tests

```bash
pytest
```

### Code Quality

```bash
black src/
mypy src/
ruff check src/
```

## Security Considerations

- Use minimal IAM permissions for your user account
- Monitor bucket access logs for unusual activity
- Set appropriate expiration times for shared URLs
- Regularly review and rotate your authentication tokens
- Enable audit logging on your GCS bucket

## Roadmap

The following features are planned for future releases:

### Enhanced Security Features
- **IP address restrictions**: Restrict access to specific IP addresses (`--ip-restrict`)
- **Password protection**: Add password protection to shared URLs (`--password`)
- **Client-side encryption**: Optional client-side file encryption
- **Secure credential storage**: Integration with system keyring

### Advanced Sharing Features
- **QR code generation**: Generate QR codes for easy mobile sharing (`--qr`)
- **URL shortening**: Generate shortened URLs for easier sharing (`--short-url`)
- **Email notifications**: Notify users when files are uploaded (`--notify`)

### Share Management
- **Share tracking**: List and manage active shares (`secshare list-shares`)
- **Share revocation**: Revoke access to existing shares (`secshare revoke-share`)
- **Automated cleanup**: Clean up expired shares (`secshare cleanup`)
- **Rate limiting**: Prevent abuse with URL generation rate limits

### Additional Features
- **Audit logging**: Enhanced logging of all operations
- **Automated cleanup**: Schedule-based cleanup of expired URLs
- **Share analytics**: Track download/upload statistics

## Troubleshooting

### Common Issues

**Authentication Error**

```bash
# Re-authenticate and test
gcloud auth application-default login
gcloud config unset auth/impersonate_service_account
secshare config test
```

**Permission Denied**

```bash
# Check service account permissions
gsutil iam get gs://your-bucket
```


## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes with tests
4. Run the test suite
5. Submit a pull request

## License

MIT License - see LICENSE file for details

## Support

- Documentation: [docs link]
- Issues: [GitHub Issues](https://github.com/yourusername/securefileshare/issues)
- Security Issues: security@yourdomain.com

## Changelog

See [CHANGELOG.md](CHANGELOG.md) for version history and updates.
