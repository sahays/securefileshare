"""Command-line interface for SecureFileShare."""

import datetime
import sys
from pathlib import Path
from typing import Optional

import click
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.json import JSON

from .config import ConfigManager, Config, parse_duration, parse_size
from .gcs import GCSClient


console = Console(width=None, legacy_windows=False)


def get_gcs_client(config_manager: ConfigManager) -> GCSClient:
    """Get configured GCS client."""
    try:
        config = config_manager.get_config()
        return GCSClient(
            project_id=config.project_id,
            bucket_name=config.bucket_name
        )
    except ValueError as e:
        console.print(f"[red]Configuration error: {e}[/red]")
        console.print("\n[yellow]Run 'gcloud auth application-default login' then 'secshare config set --project-id PROJECT --bucket BUCKET'[/yellow]")
        sys.exit(1)


@click.group()
@click.version_option()
def cli():
    """SecureFileShare - Secure file sharing via Google Cloud Storage with expiring URLs."""
    pass


@cli.group()
def config():
    """Manage configuration settings."""
    pass


@config.command("set")
@click.option("--project-id", help="Google Cloud project ID")
@click.option("--bucket", "--bucket-name", help="GCS bucket name")
@click.option("--default-expiry", help="Default expiration time (e.g., 1h, 30m, 2d)")
@click.option("--max-upload-size", help="Maximum upload size (e.g., 100MB, 1GB)")
def config_set(project_id, bucket, default_expiry, max_upload_size):
    """Set configuration values."""
    config_manager = ConfigManager()
    
    # Get current config or create empty dict
    try:
        current_config = config_manager.get_config().model_dump()
    except ValueError:
        # No existing config, start with defaults
        current_config = {
            "project_id": "",
            "bucket_name": "",
            "default_expiry": "1h",
            "max_upload_size": "100MB"
        }
    
    # Update with provided values
    updates = {}
    if project_id:
        updates["project_id"] = project_id
    if bucket:
        updates["bucket_name"] = bucket
    if default_expiry:
        # Validate expiry format
        try:
            parse_duration(default_expiry)
            updates["default_expiry"] = default_expiry
        except ValueError as e:
            console.print(f"[red]Invalid expiry format: {e}[/red]")
            sys.exit(1)
    if max_upload_size:
        # Validate size format
        try:
            parse_size(max_upload_size)
            updates["max_upload_size"] = max_upload_size
        except ValueError as e:
            console.print(f"[red]Invalid size format: {e}[/red]")
            sys.exit(1)
    
    if not updates:
        console.print("[yellow]No configuration values provided[/yellow]")
        return
    
    try:
        config_manager.update_config(**updates)
        console.print("[green]Configuration updated successfully[/green]")
        
        # Show updated config
        config_info = config_manager.show_config()
        table = Table(title="Updated Configuration")
        table.add_column("Setting", style="cyan")
        table.add_column("Value", style="white")
        
        for key, value in config_info["configuration"].items():
            table.add_row(key.replace("_", " ").title(), str(value))
        
        console.print(table)
        
    except ValueError as e:
        console.print(f"[red]Configuration error: {e}[/red]")
        sys.exit(1)


@config.command("show")
def config_show():
    """Show current configuration."""
    config_manager = ConfigManager()
    config_info = config_manager.show_config()
    
    if "error" in config_info:
        console.print(f"[red]Configuration error: {config_info['error']}[/red]")
        console.print(f"[yellow]Config file: {config_info['config_file_path']}[/yellow]")
        return
    
    # Show configuration table
    table = Table(title="Current Configuration")
    table.add_column("Setting", style="cyan")
    table.add_column("Value", style="white")
    
    for key, value in config_info["configuration"].items():
        table.add_row(key.replace("_", " ").title(), str(value))
    
    console.print(table)
    
    # Show sources
    if config_info["sources"]:
        console.print("\n[dim]Configuration sources:[/dim]")
        for source, details in config_info["sources"].items():
            if isinstance(details, list):
                console.print(f"  • {source}: {', '.join(details)}")
            else:
                console.print(f"  • {source}: {details}")


@config.command("test")
def config_test():
    """Test the current configuration."""
    config_manager = ConfigManager()
    
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console
    ) as progress:
        task = progress.add_task("Testing configuration...", total=None)
        
        try:
            gcs_client = get_gcs_client(config_manager)
            result = gcs_client.test_connection()
            progress.remove_task(task)
            
            if result["success"]:
                console.print("[green]✓ Configuration test successful[/green]")
                
                table = Table(title="Connection Details")
                table.add_column("Property", style="cyan")
                table.add_column("Value", style="white")
                
                for key, value in result.items():
                    if key != "success":
                        table.add_row(key.replace("_", " ").title(), str(value))
                
                console.print(table)
            else:
                console.print(f"[red]✗ Configuration test failed: {result['error']}[/red]")
                sys.exit(1)
                
        except Exception as e:
            progress.remove_task(task)
            console.print(f"[red]✗ Configuration test failed: {e}[/red]")
            sys.exit(1)


@cli.command("accept-upload")
@click.option("--object-name", "--filename", help="Specific object name/path for upload")
@click.option("--prefix", help="Upload to specific folder prefix")
@click.option("--expires", default=None, help="Expiration time (e.g., 30m, 1h, 2d)")
@click.option("--max-size", help="Maximum upload size (e.g., 10MB, 1GB)")
@click.option("--content-type", help="Required content type")
@click.option("--success-redirect", help="URL to redirect to after successful upload")
@click.option("--show-curl", is_flag=True, help="Show curl command")
@click.option("--show-form", is_flag=True, help="Show HTML form")
def accept_upload(object_name, prefix, expires, max_size, content_type, success_redirect, show_curl, show_form):
    """Generate URL for accepting file uploads."""
    config_manager = ConfigManager()
    gcs_client = get_gcs_client(config_manager)
    config = config_manager.get_config()
    
    # Determine upload type
    if not object_name and not prefix:
        object_name = click.prompt("Enter object name/path for the upload")
    
    # Parse expiration
    expires_str = expires or config.default_expiry
    try:
        expires_seconds = parse_duration(expires_str)
        expires_delta = datetime.timedelta(seconds=expires_seconds)
    except ValueError as e:
        console.print(f"[red]Invalid expiration time: {e}[/red]")
        sys.exit(1)
    
    # Parse max size
    max_size_bytes = None
    if max_size:
        try:
            max_size_bytes = parse_size(max_size)
        except ValueError as e:
            console.print(f"[red]Invalid size: {e}[/red]")
            sys.exit(1)
    
    try:
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console
        ) as progress:
            task = progress.add_task("Generating upload URL...", total=None)
            
            result = gcs_client.generate_upload_url(
                object_name=object_name,
                prefix=prefix,
                expires_in=expires_delta,
                max_size_bytes=max_size_bytes,
                content_type=content_type,
                success_redirect=success_redirect
            )
            progress.remove_task(task)
        
        # Display results
        console.print(Panel.fit(
            f"[green]Upload URL generated successfully[/green]\n\n"
            f"[bold]Upload URL:[/bold] {result['upload_url']}\n"
            f"[bold]Object Name:[/bold] {result['object_name']}\n"
            f"[bold]Expires At:[/bold] {result['expires_at']}\n"
            f"[bold]Max Size:[/bold] {max_size or 'No limit'}",
            title="Upload URL Generated"
        ))
        
        if show_curl:
            console.print("\n[bold]Curl Command:[/bold]")
            # Use plain print to avoid Rich truncation of very long lines
            print(result['curl_command'])
        
        if show_form:
            console.print("\n[bold]HTML Form:[/bold]")
            console.print(f"[dim]{result['html_form']}[/dim]")
            
    except ValueError as e:
        console.print(f"[red]Failed to generate upload URL: {e}[/red]")
        sys.exit(1)


@cli.command("share")
@click.argument("objects", nargs=-1, required=True)
@click.option("--expires", help="Expiration time (e.g., 30m, 1h, 2d)")
@click.option("--disposition", default="attachment", type=click.Choice(["attachment", "inline"]), 
              help="Content disposition")
@click.option("--show-curl", is_flag=True, help="Show curl commands for download")
def share(objects, expires, disposition, show_curl):
    """Generate download URLs for existing objects."""
    config_manager = ConfigManager()
    gcs_client = get_gcs_client(config_manager)
    config = config_manager.get_config()
    
    # Parse expiration
    expires_str = expires or config.default_expiry
    try:
        expires_seconds = parse_duration(expires_str)
        expires_delta = datetime.timedelta(seconds=expires_seconds)
    except ValueError as e:
        console.print(f"[red]Invalid expiration time: {e}[/red]")
        sys.exit(1)
    
    try:
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console
        ) as progress:
            
            results = []
            for obj in objects:
                task = progress.add_task(f"Generating URL for {obj}...", total=None)
                
                try:
                    result = gcs_client.generate_download_url(
                        object_name=obj,
                        expires_in=expires_delta,
                        disposition=disposition
                    )
                    results.append(result)
                except ValueError as e:
                    console.print(f"[red]Failed to generate URL for {obj}: {e}[/red]")
                finally:
                    progress.remove_task(task)
        
        if not results:
            console.print("[red]No URLs generated[/red]")
            sys.exit(1)
        
        # Display results
        if len(results) == 1:
            result = results[0]
            console.print(Panel.fit(
                f"[green]Download URL generated successfully[/green]\n\n"
                f"[bold]Download URL:[/bold] {result['download_url']}\n"
                f"[bold]Object:[/bold] {result['object_name']}\n"
                f"[bold]Size:[/bold] {result['size_bytes']} bytes\n"
                f"[bold]Content Type:[/bold] {result['content_type']}\n"
                f"[bold]Expires At:[/bold] {result['expires_at']}",
                title="Download URL Generated"
            ))
            
            # Show curl command if requested
            if show_curl:
                filename = result['object_name'].split('/')[-1]  # Get filename from path
                print(f"\nCurl command:\ncurl -o \"{filename}\" \"{result['download_url']}\"")
        else:
            table = Table(title="Generated Download URLs")
            table.add_column("Object", style="cyan")
            table.add_column("Size", style="white")
            table.add_column("URL", style="blue", max_width=50)
            table.add_column("Expires", style="dim")
            
            for result in results:
                table.add_row(
                    result['object_name'],
                    f"{result['size_bytes']} bytes",
                    result['download_url'],
                    result['expires_at']
                )
            
            console.print(table)
            
        # Show curl commands if requested
        if show_curl:
            if len(results) == 1:
                print(f"\nCurl command:\ncurl -O \"{results[0]['download_url']}\"")
            else:
                print("\nCurl commands:")
                for i, result in enumerate(results, 1):
                    filename = result['object_name'].split('/')[-1]  # Get filename from path
                    print(f"# Download {result['object_name']}")
                    print(f"curl -o \"{filename}\" \"{result['download_url']}\"")
                    if i < len(results):
                        print()
            
    except Exception as e:
        console.print(f"[red]Failed to generate download URLs: {e}[/red]")
        sys.exit(1)


@cli.command("list")
@click.option("--prefix", help="Filter objects by prefix")
@click.option("--max-results", default=100, help="Maximum number of results")
def list_objects(prefix, max_results):
    """List objects in the bucket."""
    config_manager = ConfigManager()
    gcs_client = get_gcs_client(config_manager)
    
    try:
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console
        ) as progress:
            task = progress.add_task("Listing objects...", total=None)
            
            objects = gcs_client.list_objects(prefix=prefix, max_results=max_results)
            progress.remove_task(task)
        
        if not objects:
            console.print("[yellow]No objects found[/yellow]")
            return
        
        table = Table(title="Bucket Objects")
        table.add_column("Name", style="cyan")
        table.add_column("Size", style="white")
        table.add_column("Content Type", style="blue")
        table.add_column("Modified", style="dim")
        
        for obj in objects:
            table.add_row(
                obj['name'],
                f"{obj['size_bytes']} bytes" if obj['size_bytes'] else "0 bytes",
                obj['content_type'] or "unknown",
                obj['updated'][:19] if obj['updated'] else "unknown"
            )
        
        console.print(table)
        
    except Exception as e:
        console.print(f"[red]Failed to list objects: {e}[/red]")
        sys.exit(1)


@cli.command("upload")
@click.argument("files", nargs=-1, required=True)
@click.option("--prefix", "--path", help="Upload to specific folder prefix")
def upload(files, prefix):
    """Upload files directly to the bucket."""
    config_manager = ConfigManager()
    gcs_client = get_gcs_client(config_manager)
    
    try:
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console
        ) as progress:
            
            results = []
            for file_path in files:
                local_path = Path(file_path)
                if not local_path.exists():
                    console.print(f"[red]File not found: {file_path}[/red]")
                    continue
                
                object_name = local_path.name
                if prefix:
                    object_name = f"{prefix.rstrip('/')}/{object_name}"
                
                task = progress.add_task(f"Uploading {local_path.name}...", total=None)
                
                try:
                    result = gcs_client.upload_file(str(local_path), object_name)
                    results.append(result)
                except ValueError as e:
                    console.print(f"[red]Failed to upload {file_path}: {e}[/red]")
                finally:
                    progress.remove_task(task)
        
        if not results:
            console.print("[red]No files uploaded[/red]")
            sys.exit(1)
        
        # Display results
        table = Table(title="Upload Results")
        table.add_column("Object", style="cyan")
        table.add_column("Size", style="white")
        table.add_column("Content Type", style="blue")
        table.add_column("Status", style="green")
        
        for result in results:
            table.add_row(
                result['object_name'],
                f"{result['size_bytes']} bytes",
                result['content_type'] or "unknown",
                "✓ Uploaded"
            )
        
        console.print(table)
        
    except Exception as e:
        console.print(f"[red]Failed to upload files: {e}[/red]")
        sys.exit(1)


def main():
    """Main CLI entry point."""
    try:
        cli()
    except KeyboardInterrupt:
        console.print("\n[yellow]Operation cancelled[/yellow]")
        sys.exit(130)
    except Exception as e:
        console.print(f"[red]Unexpected error: {e}[/red]")
        sys.exit(1)


if __name__ == "__main__":
    main()