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

### 1. Configure GCS Access

```bash
# Set up your Google Cloud project and bucket
secshare config set --project-id my-project --bucket my-secure-bucket --credentials /path/to/service-account.json

# Or use environment variables
export GOOGLE_APPLICATION_CREDENTIALS=/path/to/service-account.json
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
secshare config set --project-id PROJECT_ID --bucket BUCKET_NAME --credentials PATH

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
--qr                    # Generate QR code
--ip-restrict IP        # Restrict access to specific IP
--short-url             # Generate shortened URL
--password PASS         # Add password protection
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
--notify EMAIL          # Email notification on upload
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

### Share Management

```bash
# List active shares
secshare list-shares

# Revoke a share
secshare revoke-share SHARE_ID

# Clean up expired shares
secshare cleanup
```

## Configuration

### Service Account Setup

#### Option 1: Using gcloud CLI (Recommended)

```bash
# Set your project ID and bucket name
PROJECT_ID="your-project-id"
BUCKET_NAME="your-bucket-name"

# Create service account
gcloud iam service-accounts create secshare-service-account \
    --display-name="SecureFileShare Service Account" \
    --description="Service account for SecureFileShare CLI tool"

# Grant Storage permissions (choose appropriate role)
gcloud projects add-iam-policy-binding $PROJECT_ID \
    --member="serviceAccount:secshare-service-account@$PROJECT_ID.iam.gserviceaccount.com" \
    --role="roles/storage.objectAdmin"

# Create and download JSON key
gcloud iam service-accounts keys create ~/secshare-key.json \
    --iam-account=secshare-service-account@$PROJECT_ID.iam.gserviceaccount.com

# Configure SecureFileShare
secshare config set \
    --project-id $PROJECT_ID \
    --bucket $BUCKET_NAME \
    --credentials ~/secshare-key.json

# Test the configuration
secshare config test
```

#### Option 2: Service Account Impersonation (No JSON file)

```bash
# Use your user credentials to impersonate the service account
gcloud auth application-default login --impersonate-service-account=secshare-service-account@PROJECT_ID.iam.gserviceaccount.com

# Configure without credentials file
secshare config set --project-id PROJECT_ID --bucket BUCKET_NAME
```

#### Option 3: Manual Setup (Google Cloud Console)

1. Create a Google Cloud project
2. Enable the Cloud Storage API
3. Create a service account with Storage Admin role
4. Download the service account JSON key
5. Configure SecureFileShare with the credentials

### Required IAM Permissions

Your service account needs these permissions:

- `storage.objects.create`
- `storage.objects.delete`
- `storage.objects.get`
- `storage.objects.list`
- `storage.buckets.get`

### Environment Variables

```bash
export GOOGLE_APPLICATION_CREDENTIALS=/path/to/service-account.json
export SECSHARE_PROJECT_ID=my-project
export SECSHARE_BUCKET=my-bucket
export SECSHARE_DEFAULT_EXPIRY=1h
```

## Security Features

### Access Control

- IAM-based bucket permissions
- Signed URLs with cryptographic verification
- IP address restrictions (optional)
- Password protection (optional)

### Data Protection

- Client-side file integrity verification
- Optional client-side encryption
- Secure credential storage using system keyring
- Audit logging of all operations

### URL Security

- Configurable expiration times
- Automatic cleanup of expired URLs
- Rate limiting for URL generation
- Revocation capabilities

## Examples

### Share a presentation with colleagues

```bash
secshare share presentation.pptx --expires 2h --qr
```

### Accept contract uploads from clients

```bash
secshare accept-upload --prefix "contracts/" --expires 24h --max-size 50MB --content-type "application/pdf"
```

### Share vacation photos with family

```bash
secshare share vacation-photos/ --recursive --expires 7d --short-url
```

### Emergency document sharing with IP restriction

```bash
secshare share emergency-doc.pdf --expires 30m --ip-restrict 203.0.113.1
```

## Dependencies

### Core Dependencies

- `google-cloud-storage` - Google Cloud Storage client
- `click` - Command-line interface framework
- `rich` - Rich terminal output and progress bars
- `pydantic` - Configuration validation
- `cryptography` - Additional security utilities

### Optional Dependencies

- `qrcode[pil]` - QR code generation
- `pyshorteners` - URL shortening
- `keyring` - Secure credential storage
- `schedule` - Automated cleanup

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

- Never commit service account keys to version control
- Regularly rotate service account keys
- Use minimal IAM permissions for service accounts
- Monitor bucket access logs for unusual activity
- Set appropriate expiration times for shared URLs
- Use IP restrictions for sensitive documents

## Troubleshooting

### Common Issues

**Authentication Error**

```bash
# Verify credentials
secshare config test
gcloud auth application-default print-access-token
```

**Permission Denied**

```bash
# Check service account permissions
gsutil iam get gs://your-bucket
```

**Expired URLs**

```bash
# Clean up expired shares
secshare cleanup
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
