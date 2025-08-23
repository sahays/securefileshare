"""Configuration management for SecureFileShare."""

import os
import json
from pathlib import Path
from typing import Optional, Dict, Any
from pydantic import BaseModel, Field, field_validator, model_validator, ConfigDict


class Config(BaseModel):
    """Configuration model for SecureFileShare."""
    
    project_id: str = Field(..., description="Google Cloud project ID")
    bucket_name: str = Field(..., description="GCS bucket name")
    default_expiry: str = Field("1h", description="Default expiration time for URLs")
    max_upload_size: str = Field("100MB", description="Maximum upload size")
    
    model_config = ConfigDict(
        env_prefix="SECSHARE_",
        case_sensitive=False
    )
    
    @model_validator(mode='after')
    def validate_expiry_format(self):
        """Validate expiry format."""
        v = self.default_expiry
        if not v or not isinstance(v, str):
            raise ValueError("Expiry must be a string")
        
        # Simple validation - will be parsed later
        valid_suffixes = ['m', 'h', 'd']
        if not any(v.endswith(suffix) for suffix in valid_suffixes):
            raise ValueError("Expiry must end with 'm', 'h', or 'd'")
        
        return self
    


class ConfigManager:
    """Manage configuration for SecureFileShare."""
    
    def __init__(self):
        self.config_dir = Path.home() / ".secshare"
        self.config_file = self.config_dir / "config.json"
        self._config: Optional[Config] = None
    
    def get_config(self) -> Config:
        """Get current configuration."""
        if self._config is None:
            self._config = self.load_config()
        return self._config
    
    def load_config(self) -> Config:
        """Load configuration from file and environment."""
        config_data = {}
        
        # Check for project root config and copy if needed
        self._check_project_config()
        
        # Load from file if exists
        if self.config_file.exists():
            try:
                with open(self.config_file, 'r') as f:
                    config_data = json.load(f)
            except (json.JSONDecodeError, IOError) as e:
                raise ValueError(f"Failed to load config file: {e}")
        
        # Override with environment variables
        env_config = {
            'project_id': os.getenv('SECSHARE_PROJECT_ID'),
            'bucket_name': os.getenv('SECSHARE_BUCKET_NAME') or os.getenv('SECSHARE_BUCKET'),
            'default_expiry': os.getenv('SECSHARE_DEFAULT_EXPIRY'),
            'max_upload_size': os.getenv('SECSHARE_MAX_UPLOAD_SIZE'),
        }
        
        # Remove None values
        env_config = {k: v for k, v in env_config.items() if v is not None}
        
        # Merge configurations (env takes precedence)
        final_config = {**config_data, **env_config}
        
        try:
            return Config(**final_config)
        except Exception as e:
            raise ValueError(f"Invalid configuration: {e}")
    
    def _check_project_config(self) -> None:
        """Check for config.json in project root and copy to user config if user config doesn't exist."""
        if self.config_file.exists():
            return  # User config already exists, don't override
        
        # Look for config.json in current working directory and parent directories
        current_dir = Path.cwd()
        for parent in [current_dir] + list(current_dir.parents):
            project_config = parent / "config.json"
            if project_config.exists():
                try:
                    # Create config directory if it doesn't exist
                    self.config_dir.mkdir(parents=True, exist_ok=True)
                    
                    # Copy project config to user config
                    with open(project_config, 'r') as src:
                        config_data = json.load(src)
                    
                    with open(self.config_file, 'w') as dst:
                        json.dump(config_data, dst, indent=2)
                    
                    print(f"Copied configuration from {project_config} to {self.config_file}")
                    break
                    
                except (json.JSONDecodeError, IOError) as e:
                    print(f"Warning: Failed to copy config from {project_config}: {e}")
                    continue
    
    def save_config(self, config: Config) -> None:
        """Save configuration to file."""
        self.config_dir.mkdir(exist_ok=True)
        
        config_dict = config.model_dump()
        
        try:
            with open(self.config_file, 'w') as f:
                json.dump(config_dict, f, indent=2)
            
            # Set restrictive permissions
            self.config_file.chmod(0o600)
            self._config = config
            
        except IOError as e:
            raise ValueError(f"Failed to save config file: {e}")
    
    def update_config(self, **kwargs) -> Config:
        """Update configuration with new values."""
        try:
            current_config = self.get_config()
            updated_data = current_config.model_dump()
        except ValueError:
            # No existing config, start with minimal defaults
            updated_data = {
                "project_id": "",
                "bucket_name": "",
                "default_expiry": "1h",
                "max_upload_size": "100MB"
            }
        
        updated_data.update(kwargs)
        
        new_config = Config(**updated_data)
        self.save_config(new_config)
        return new_config
    
    def config_exists(self) -> bool:
        """Check if configuration exists."""
        try:
            self.get_config()
            return True
        except ValueError:
            return False
    
    def show_config(self) -> Dict[str, Any]:
        """Show current configuration (sanitized)."""
        try:
            config = self.get_config()
            config_dict = config.model_dump()
            
            
            # Add source information
            sources = {}
            if self.config_file.exists():
                sources['config_file'] = str(self.config_file)
            
            env_vars = [
                'SECSHARE_PROJECT_ID',
                'SECSHARE_BUCKET_NAME', 
                'SECSHARE_BUCKET',
                'SECSHARE_DEFAULT_EXPIRY',
                'SECSHARE_MAX_UPLOAD_SIZE'
            ]
            
            active_env_vars = [var for var in env_vars if os.getenv(var)]
            if active_env_vars:
                sources['environment_variables'] = active_env_vars
            
            return {
                'configuration': config_dict,
                'sources': sources,
                'config_file_path': str(self.config_file)
            }
            
        except ValueError as e:
            return {
                'error': str(e),
                'config_file_path': str(self.config_file)
            }
    
    def clear_config(self) -> None:
        """Clear configuration file."""
        if self.config_file.exists():
            self.config_file.unlink()
        self._config = None


def parse_duration(duration_str: str) -> int:
    """Parse duration string to seconds.
    
    Args:
        duration_str: Duration string like '30m', '1h', '2d'
        
    Returns:
        Duration in seconds
    """
    if not duration_str:
        raise ValueError("Duration string cannot be empty")
    
    duration_str = duration_str.strip().lower()
    
    if duration_str[-1] == 'm':
        return int(duration_str[:-1]) * 60
    elif duration_str[-1] == 'h':
        return int(duration_str[:-1]) * 3600
    elif duration_str[-1] == 'd':
        return int(duration_str[:-1]) * 86400
    else:
        raise ValueError("Duration must end with 'm' (minutes), 'h' (hours), or 'd' (days)")


def parse_size(size_str: str) -> int:
    """Parse size string to bytes.
    
    Args:
        size_str: Size string like '10MB', '1GB', '500KB'
        
    Returns:
        Size in bytes
    """
    if not size_str:
        raise ValueError("Size string cannot be empty")
    
    size_str = size_str.strip().upper()
    
    # Extract number and unit
    if size_str.endswith('KB'):
        return int(size_str[:-2]) * 1024
    elif size_str.endswith('MB'):
        return int(size_str[:-2]) * 1024 * 1024
    elif size_str.endswith('GB'):
        return int(size_str[:-2]) * 1024 * 1024 * 1024
    elif size_str.endswith('B'):
        return int(size_str[:-1])
    else:
        # Assume bytes if no unit
        return int(size_str)