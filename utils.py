#!/usr/bin/env python3
"""
Utility functions and helper classes for Rails upgrade automation
"""

import os
import re
import json
import subprocess
import time
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any
from datetime import datetime
import logging
import requests

logger = logging.getLogger(__name__)


class RailsVersionParser:
    """Parse and compare Rails versions"""
    
    @staticmethod
    def parse_version(version_string: str) -> Tuple[int, int, int]:
        """Parse a version string into major, minor, patch components"""
        # Remove any operators like ~>, >=, etc.
        clean_version = re.sub(r'^[~><=\s]+', '', version_string)
        parts = clean_version.split('.')
        
        try:
            major = int(parts[0]) if len(parts) > 0 else 0
            minor = int(parts[1]) if len(parts) > 1 else 0
            patch = int(parts[2]) if len(parts) > 2 else 0
            return (major, minor, patch)
        except (ValueError, IndexError):
            logger.warning(f"Could not parse version: {version_string}")
            return (0, 0, 0)
    
    @staticmethod
    def compare_versions(version1: str, version2: str) -> int:
        """
        Compare two version strings
        Returns: -1 if version1 < version2, 0 if equal, 1 if version1 > version2
        """
        v1 = RailsVersionParser.parse_version(version1)
        v2 = RailsVersionParser.parse_version(version2)
        
        if v1 < v2:
            return -1
        elif v1 > v2:
            return 1
        else:
            return 0
    
    @staticmethod
    def is_major_upgrade(old_version: str, new_version: str) -> bool:
        """Check if this is a major version upgrade"""
        old = RailsVersionParser.parse_version(old_version)
        new = RailsVersionParser.parse_version(new_version)
        return new[0] > old[0]


class GemfileAnalyzer:
    """Analyze Gemfile and Gemfile.lock for dependencies"""
    
    def __init__(self, repo_path: Path):
        self.repo_path = repo_path
        self.gemfile_path = repo_path / "Gemfile"
        self.gemfile_lock_path = repo_path / "Gemfile.lock"
    
    def get_current_rails_version(self) -> Optional[str]:
        """Extract current Rails version from Gemfile or Gemfile.lock"""
        # Try Gemfile first
        if self.gemfile_path.exists():
            with open(self.gemfile_path, 'r') as f:
                content = f.read()
                
            # Look for Rails gem declaration with version
            match = re.search(r"gem\s+['\"]rails['\"]\s*,\s*['\"]([^'\"]+)['\"]", content)
            if match:
                return match.group(1)
        
        # Try Gemfile.lock
        if self.gemfile_lock_path.exists():
            with open(self.gemfile_lock_path, 'r') as f:
                content = f.read()
                
            # Look for rails version in specs section
            match = re.search(r"^\s*rails\s+\(([^\)]+)\)", content, re.MULTILINE)
            if match:
                return match.group(1)
        
        return None
    
    def get_ruby_version(self) -> Optional[str]:
        """Get Ruby version from .ruby-version or Gemfile"""
        # Check .ruby-version file
        ruby_version_file = self.repo_path / ".ruby-version"
        if ruby_version_file.exists():
            with open(ruby_version_file, 'r') as f:
                return f.read().strip()
        
        # Check Gemfile for ruby declaration
        if self.gemfile_path.exists():
            with open(self.gemfile_path, 'r') as f:
                content = f.read()
                
            match = re.search(r"ruby\s+['\"]([^'\"]+)['\"]", content)
            if match:
                return match.group(1)
        
        return None
    
    def analyze_gem_groups(self) -> Dict[str, List[str]]:
        """Analyze gem groups in Gemfile"""
        groups = {
            'default': [],
            'development': [],
            'test': [],
            'production': []
        }
        
        if not self.gemfile_path.exists():
            return groups
        
        with open(self.gemfile_path, 'r') as f:
            content = f.read()
        
        # Find gems in groups
        group_pattern = r"group\s+:(\w+)(?:\s*,\s*:(\w+))*\s+do(.*?)end"
        for match in re.finditer(group_pattern, content, re.DOTALL):
            group_names = [match.group(1)]
            if match.group(2):
                group_names.append(match.group(2))
            
            group_content = match.group(3)
            gems = re.findall(r"gem\s+['\"]([^'\"]+)['\"]", group_content)
            
            for group_name in group_names:
                if group_name in groups:
                    groups[group_name].extend(gems)
        
        # Find default gems (not in any group)
        # Remove all group blocks first
        content_no_groups = re.sub(group_pattern, '', content, flags=re.DOTALL)
        default_gems = re.findall(r"gem\s+['\"]([^'\"]+)['\"]", content_no_groups)
        groups['default'] = default_gems
        
        return groups


class DockerHelper:
    """Helper for Docker-related operations"""
    
    @staticmethod
    def has_docker_compose(repo_path: Path) -> bool:
        """Check if the repository uses Docker Compose"""
        docker_files = [
            "docker-compose.yml",
            "docker-compose.yaml",
            "compose.yml",
            "compose.yaml"
        ]
        
        for docker_file in docker_files:
            if (repo_path / docker_file).exists():
                return True
        
        return False
    
    @staticmethod
    def parse_docker_compose(repo_path: Path) -> Optional[Dict]:
        """Parse docker-compose file to understand services"""
        import yaml
        
        docker_files = [
            "docker-compose.yml",
            "docker-compose.yaml",
            "compose.yml",
            "compose.yaml"
        ]
        
        for docker_file in docker_files:
            compose_path = repo_path / docker_file
            if compose_path.exists():
                try:
                    with open(compose_path, 'r') as f:
                        return yaml.safe_load(f)
                except Exception as e:
                    logger.warning(f"Failed to parse docker-compose file: {e}")
        
        return None
    
    @staticmethod
    def get_test_service(docker_config: Dict) -> Optional[str]:
        """Identify the service used for running tests"""
        if not docker_config or 'services' not in docker_config:
            return None
        
        services = docker_config['services']
        
        # Common service names for Rails apps
        common_names = ['app', 'web', 'rails', 'backend', 'api']
        
        for name in common_names:
            if name in services:
                return name
        
        # Return first service if no common name found
        return list(services.keys())[0] if services else None


class TestRunner:
    """Enhanced test runner with multiple strategies"""
    
    def __init__(self, repo_path: Path):
        self.repo_path = repo_path
        self.docker_helper = DockerHelper()
    
    def run_with_docker_compose(self, timeout: int = 1800) -> Tuple[bool, str]:
        """Run tests using docker-compose"""
        docker_config = self.docker_helper.parse_docker_compose(self.repo_path)
        if not docker_config:
            return False, "No docker-compose configuration found"
        
        service = self.docker_helper.get_test_service(docker_config)
        if not service:
            return False, "Could not identify test service in docker-compose"
        
        try:
            # Build containers first
            logger.info("Building Docker containers...")
            subprocess.run(
                ["docker-compose", "build"],
                cwd=self.repo_path,
                capture_output=True,
                text=True,
                timeout=600
            )
            
            # Run tests
            logger.info(f"Running tests in Docker service: {service}")
            result = subprocess.run(
                ["docker-compose", "run", "--rm", service, "bundle", "exec", "rspec"],
                cwd=self.repo_path,
                capture_output=True,
                text=True,
                timeout=timeout
            )
            
            return result.returncode == 0, result.stdout + result.stderr
            
        except subprocess.TimeoutExpired:
            return False, "Docker test run timed out"
        except Exception as e:
            return False, f"Docker test run failed: {e}"
    
    def run_with_spring(self, timeout: int = 1800) -> Tuple[bool, str]:
        """Run tests using Spring preloader"""
        try:
            # Stop spring first to ensure clean state
            subprocess.run(
                ["bundle", "exec", "spring", "stop"],
                cwd=self.repo_path,
                capture_output=True,
                text=True,
                timeout=30
            )
            
            # Run tests with spring
            result = subprocess.run(
                ["bundle", "exec", "spring", "rspec"],
                cwd=self.repo_path,
                capture_output=True,
                text=True,
                timeout=timeout
            )
            
            return result.returncode == 0, result.stdout + result.stderr
            
        except Exception as e:
            logger.warning(f"Spring test run failed: {e}")
            return False, str(e)
    
    def run_parallel_tests(self, timeout: int = 1800) -> Tuple[bool, str]:
        """Run tests in parallel if parallel_tests gem is available"""
        try:
            result = subprocess.run(
                ["bundle", "exec", "parallel_rspec"],
                cwd=self.repo_path,
                capture_output=True,
                text=True,
                timeout=timeout
            )
            
            return result.returncode == 0, result.stdout + result.stderr
            
        except Exception as e:
            logger.warning(f"Parallel test run failed: {e}")
            return False, str(e)


class NotificationService:
    """Send notifications about upgrade status"""
    
    def __init__(self):
        self.slack_webhook = os.getenv("SLACK_WEBHOOK_URL")
    
    def send_slack_notification(self, message: str, status: str = "info"):
        """Send notification to Slack"""
        if not self.slack_webhook:
            return
        
        color_map = {
            "success": "good",
            "error": "danger",
            "warning": "warning",
            "info": "#36a64f"
        }
        
        payload = {
            "attachments": [{
                "color": color_map.get(status, "#36a64f"),
                "text": message,
                "footer": "Rails Upgrade Automation",
                "ts": int(time.time())
            }]
        }
        
        try:
            response = requests.post(self.slack_webhook, json=payload)
            response.raise_for_status()
        except Exception as e:
            logger.warning(f"Failed to send Slack notification: {e}")
    
    def notify_upgrade_started(self, repo_name: str, target_version: str):
        """Notify that an upgrade has started"""
        message = f"🚀 Started Rails upgrade for *{repo_name}* to version *{target_version}*"
        self.send_slack_notification(message, "info")
    
    def notify_upgrade_success(self, repo_name: str, target_version: str, pr_url: str):
        """Notify that an upgrade completed successfully"""
        message = f"✅ Successfully upgraded *{repo_name}* to Rails *{target_version}*\nPR: {pr_url}"
        self.send_slack_notification(message, "success")
    
    def notify_upgrade_failed(self, repo_name: str, target_version: str, error: str):
        """Notify that an upgrade failed"""
        message = f"❌ Failed to upgrade *{repo_name}* to Rails *{target_version}*\nError: {error}"
        self.send_slack_notification(message, "error")


class UpgradeRecommendations:
    """Provide recommendations for Rails upgrades"""
    
    @staticmethod
    def get_upgrade_path(current_version: str, target_version: str) -> List[str]:
        """Recommend intermediate versions for large upgrades"""
        current = RailsVersionParser.parse_version(current_version)
        target = RailsVersionParser.parse_version(target_version)
        
        path = []
        
        # Define major version milestones
        milestones = [
            (5, 0, 0), (5, 1, 0), (5, 2, 0),
            (6, 0, 0), (6, 1, 0),
            (7, 0, 0), (7, 1, 0)
        ]
        
        for milestone in milestones:
            if current < milestone <= target:
                path.append(f"{milestone[0]}.{milestone[1]}.{milestone[2]}")
        
        # Always add the target version
        if not path or path[-1] != f"{target[0]}.{target[1]}.{target[2]}":
            path.append(f"{target[0]}.{target[1]}.{target[2]}")
        
        return path
    
    @staticmethod
    def check_ruby_compatibility(rails_version: str) -> str:
        """Get recommended Ruby version for a Rails version"""
        version = RailsVersionParser.parse_version(rails_version)
        major, minor, _ = version
        
        # Rails to Ruby version compatibility matrix
        compatibility = {
            (7, 1): "3.0.0",
            (7, 0): "2.7.0",
            (6, 1): "2.5.0",
            (6, 0): "2.5.0",
            (5, 2): "2.4.0",
            (5, 1): "2.4.0",
            (5, 0): "2.2.2"
        }
        
        ruby_version = compatibility.get((major, minor), "3.0.0")
        return ruby_version
    
    @staticmethod
    def get_breaking_changes(old_version: str, new_version: str) -> List[str]:
        """List potential breaking changes between versions"""
        old = RailsVersionParser.parse_version(old_version)
        new = RailsVersionParser.parse_version(new_version)
        
        changes = []
        
        # Rails 5 to 6
        if old[0] == 5 and new[0] >= 6:
            changes.extend([
                "Webpacker is now the default JavaScript compiler",
                "Action Cable testing improvements",
                "Multi-database support",
                "Zeitwerk is the new code loader"
            ])
        
        # Rails 6 to 7
        if old[0] == 6 and new[0] >= 7:
            changes.extend([
                "Node.js 12.0.0+ required",
                "Webpacker removed in favor of importmap-rails",
                "Spring removed from default Gemfile",
                "Turbo and Stimulus included by default",
                "Encrypted attributes in Active Record"
            ])
        
        # Rails 7.0 to 7.1
        if old[:2] == (7, 0) and new[:2] >= (7, 1):
            changes.extend([
                "Dockerfile support for production deployments",
                "Async queries in Active Record",
                "Composite primary keys support",
                "Built-in authentication generator"
            ])
        
        return changes


class RubyVersionManager:
    """Manage Ruby versions for the upgrade"""
    
    @staticmethod
    def get_current_ruby_version() -> Optional[str]:
        """Get the currently active Ruby version"""
        try:
            result = subprocess.run(
                ["ruby", "--version"],
                capture_output=True,
                text=True
            )
            
            if result.returncode == 0:
                # Parse version from output like "ruby 3.0.0p0 (2020-12-25 revision 95aff21468) [x86_64-darwin20]"
                match = re.search(r"ruby (\d+\.\d+\.\d+)", result.stdout)
                if match:
                    return match.group(1)
        except Exception as e:
            logger.warning(f"Failed to get Ruby version: {e}")
        
        return None
    
    @staticmethod
    def switch_ruby_version(version: str) -> bool:
        """Switch to a specific Ruby version using rbenv or rvm"""
        # Try rbenv first
        try:
            result = subprocess.run(
                ["rbenv", "local", version],
                capture_output=True,
                text=True
            )
            
            if result.returncode == 0:
                logger.info(f"Switched to Ruby {version} using rbenv")
                return True
        except FileNotFoundError:
            pass
        
        # Try rvm
        try:
            result = subprocess.run(
                ["rvm", "use", version],
                capture_output=True,
                text=True,
                shell=True
            )
            
            if result.returncode == 0:
                logger.info(f"Switched to Ruby {version} using rvm")
                return True
        except FileNotFoundError:
            pass
        
        logger.warning(f"Could not switch to Ruby {version}")
        return False


if __name__ == "__main__":
    # Quick test of utilities
    print("Rails Upgrade Utilities Module")
    print("=" * 50)
    
    # Test version parser
    parser = RailsVersionParser()
    print(f"Parse '~> 7.1.0': {parser.parse_version('~> 7.1.0')}")
    print(f"Compare '6.1.0' vs '7.0.0': {parser.compare_versions('6.1.0', '7.0.0')}")
    
    # Test upgrade recommendations
    recommendations = UpgradeRecommendations()
    path = recommendations.get_upgrade_path("5.2.0", "7.1.0")
    print(f"Upgrade path from 5.2.0 to 7.1.0: {path}")
    
    ruby_version = recommendations.check_ruby_compatibility("7.1.0")
    print(f"Recommended Ruby version for Rails 7.1.0: {ruby_version}")
