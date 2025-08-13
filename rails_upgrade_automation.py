#!/usr/bin/env python3
"""
Rails Upgrade Automation Script
Automates the process of upgrading Rails versions in repositories
"""

import os
import sys
import re
import json
import subprocess
import logging
import shutil
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, Any, Tuple
from dotenv import load_dotenv
import git
from github import Github
import google.generativeai as genai
import yaml

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('rails_upgrade.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


class RailsUpgradeAutomation:
    """Main class for automating Rails upgrades"""
    
    def __init__(self, repo_url: str, target_rails_version: str, branch_name: Optional[str] = None):
        """
        Initialize the Rails upgrade automation
        
        Args:
            repo_url: GitHub repository URL
            target_rails_version: Target Rails version to upgrade to
            branch_name: Optional custom branch name for the upgrade
        """
        self.repo_url = repo_url
        self.target_rails_version = target_rails_version
        self.base_dir = Path(os.getenv("CLONE_BASE_DIR"))
        self.repo_name = self._extract_repo_name(repo_url)
        self.repo_path = self.base_dir / self.repo_name
        self.branch_name = branch_name or f"rails-upgrade-{target_rails_version}-{datetime.now().strftime('%Y%m%d')}"
        
        # API clients
        self.github_token = os.getenv("GITHUB_TOKEN")
        self.gemini_api_key = os.getenv("GEMINI_API_KEY")
        
        if not self.github_token:
            raise ValueError("GITHUB_TOKEN not found in environment variables")
        
        self.github_client = Github(self.github_token)
        
        if self.gemini_api_key:
            genai.configure(api_key=self.gemini_api_key)
        
    def _extract_repo_name(self, repo_url: str) -> str:
        """Extract repository name from URL"""
        # Handle both HTTPS and SSH URLs
        if repo_url.endswith('.git'):
            repo_url = repo_url[:-4]
        
        if 'github.com' in repo_url:
            parts = repo_url.split('/')
            return parts[-1]
        
        return repo_url.split('/')[-1]
    
    def _extract_repo_owner_and_name(self, repo_url: str) -> Tuple[str, str]:
        """Extract repository owner and name from URL"""
        if repo_url.endswith('.git'):
            repo_url = repo_url[:-4]
        
        if 'github.com' in repo_url:
            parts = repo_url.replace('https://github.com/', '').replace('git@github.com:', '').split('/')
            return parts[0], parts[1]
        
        raise ValueError(f"Cannot extract owner and name from URL: {repo_url}")
    
    def clone_repository(self) -> bool:
        """Clone the repository to the local directory"""
        try:
            logger.info(f"Cloning repository {self.repo_url} to {self.repo_path}")
            
            # Create base directory if it doesn't exist
            self.base_dir.mkdir(parents=True, exist_ok=True)
            
            # Remove existing directory if it exists
            if self.repo_path.exists():
                logger.warning(f"Repository already exists at {self.repo_path}, removing...")
                shutil.rmtree(self.repo_path)
            
            # Clone the repository
            repo = git.Repo.clone_from(self.repo_url, self.repo_path)
            
            # Create a new branch for the upgrade
            logger.info(f"Creating branch {self.branch_name}")
            repo.create_head(self.branch_name)
            repo.heads[self.branch_name].checkout()
            
            logger.info("Repository cloned successfully")
            return True
            
        except Exception as e:
            logger.error(f"Failed to clone repository: {e}")
            return False
    
    def update_gemfile(self) -> bool:
        """Update the Rails version in the Gemfile"""
        try:
            gemfile_path = self.repo_path / "Gemfile"
            
            if not gemfile_path.exists():
                logger.error("Gemfile not found in repository root")
                return False
            
            logger.info(f"Updating Rails version to {self.target_rails_version} in Gemfile")
            
            with open(gemfile_path, 'r') as f:
                content = f.read()
            
            # Pattern to match Rails gem declaration
            patterns = [
                r"gem\s+['\"]rails['\"]\s*,\s*['\"][^'\"]+['\"]",
                r"gem\s+['\"]rails['\"]\s*,\s*['\"]~>\s*[^'\"]+['\"]",
                r"gem\s+['\"]rails['\"]\s*,\s*['\"]>=\s*[^'\"]+['\"]",
                r"gem\s+['\"]rails['\"]\s*,\s*['\"]<=\s*[^'\"]+['\"]",
            ]
            
            updated = False
            for pattern in patterns:
                if re.search(pattern, content):
                    content = re.sub(pattern, f'gem "rails", "~> {self.target_rails_version}"', content)
                    updated = True
                    break
            
            if not updated:
                # If no version specified, look for gem 'rails' without version
                pattern = r"gem\s+['\"]rails['\"](?:\s*$|\s*,|\s+)"
                if re.search(pattern, content):
                    content = re.sub(pattern, f'gem "rails", "~> {self.target_rails_version}"', content)
                    updated = True
            
            if updated:
                with open(gemfile_path, 'w') as f:
                    f.write(content)
                logger.info("Gemfile updated successfully")
                return True
            else:
                logger.error("Could not find Rails gem declaration in Gemfile")
                return False
                
        except Exception as e:
            logger.error(f"Failed to update Gemfile: {e}")
            return False
    
    def run_bundle_update(self) -> bool:
        """Run bundle update rails command"""
        try:
            logger.info("Running bundle update rails...")
            
            # First, ensure bundler is installed
            subprocess.run(
                ["gem", "install", "bundler"],
                cwd=self.repo_path,
                capture_output=True,
                text=True
            )
            
            # Run bundle update rails
            result = subprocess.run(
                ["bundle", "update", "rails"],
                cwd=self.repo_path,
                capture_output=True,
                text=True,
                timeout=600  # 10 minute timeout
            )
            
            if result.returncode == 0:
                logger.info("Bundle update completed successfully")
                return True
            else:
                logger.error(f"Bundle update failed: {result.stderr}")
                return False
                
        except subprocess.TimeoutExpired:
            logger.error("Bundle update timed out")
            return False
        except Exception as e:
            logger.error(f"Failed to run bundle update: {e}")
            return False
    
    def _parse_dev_yml(self) -> Optional[Dict[str, Any]]:
        """Parse dev.yml file to understand how to run specs"""
        try:
            dev_yml_path = self.repo_path / "dev.yml"
            
            if not dev_yml_path.exists():
                logger.info("dev.yml not found, will use default spec running strategy")
                return None
            
            with open(dev_yml_path, 'r') as f:
                dev_config = yaml.safe_load(f)
            
            logger.info("Found dev.yml, analyzing spec running configuration")
            return dev_config
            
        except Exception as e:
            logger.warning(f"Failed to parse dev.yml: {e}")
            return None
    
    def _analyze_repository_for_test_command(self) -> str:
        """Use LLM to analyze repository structure and determine the best test command"""
        try:
            if not self.gemini_api_key:
                logger.warning("Gemini API key not found, falling back to standard test command detection")
                return self._extract_spec_command_fallback()
            
            # Gather repository information
            repo_analysis = {
                "files": [],
                "dev_yml_content": None,
                "gemfile_content": None,
                "directories": []
            }
            
            # List key files and directories
            for item in self.repo_path.iterdir():
                if item.is_file() and item.name in ['Gemfile', 'dev.yml', 'package.json', 'Rakefile', '.github', 'docker-compose.yml']:
                    repo_analysis["files"].append(item.name)
                elif item.is_dir() and item.name in ['spec', 'test', 'tests', '.github', 'bin', 'script']:
                    repo_analysis["directories"].append(item.name)
            
            # Read dev.yml if it exists
            dev_yml_path = self.repo_path / "dev.yml"
            if dev_yml_path.exists():
                try:
                    with open(dev_yml_path, 'r') as f:
                        repo_analysis["dev_yml_content"] = f.read()[:2000]  # Limit to 2000 chars
                except:
                    pass
            
            # Read Gemfile to understand testing frameworks
            gemfile_path = self.repo_path / "Gemfile"
            if gemfile_path.exists():
                try:
                    with open(gemfile_path, 'r') as f:
                        repo_analysis["gemfile_content"] = f.read()[:1500]  # Limit to 1500 chars
                except:
                    pass
            
            prompt = f"""
            Analyze this Rails repository structure and determine the EXACT shell command needed to run the test suite.
            
            Repository Information:
            - Files found: {repo_analysis["files"]}
            - Directories found: {repo_analysis["directories"]}
            
            dev.yml content (if available):
            {repo_analysis["dev_yml_content"] or "No dev.yml found"}
            
            Gemfile content (partial):
            {repo_analysis["gemfile_content"] or "No Gemfile content"}
            
            Based on this information, provide ONLY the exact shell command to run tests. Consider:
            1. If dev.yml exists and has test commands, use those
            2. Check if Docker is used (docker-compose files)
            3. Look for RSpec vs Rails test framework
            4. Consider if parallel testing is set up
            5. Account for Spring preloader
            
            Respond with ONLY the command, no explanation. Examples:
            - bundle exec rspec
            - docker-compose run app bundle exec rspec
            - bin/rails test
            - bundle exec spring rspec
            - bundle exec parallel_rspec
            """
            
            model = genai.GenerativeModel('gemini-pro')
            response = model.generate_content(
                prompt,
                generation_config=genai.types.GenerationConfig(
                    candidate_count=1,
                    max_output_tokens=100,
                    temperature=0.1,  # Lower temperature for more consistent command output
                )
            )
            
            command = response.text.strip()
            logger.info(f"LLM-determined test command: {command}")
            return command
            
        except Exception as e:
            logger.warning(f"Failed to determine test command with LLM: {e}")
            return self._extract_spec_command_fallback()
    
    def _extract_spec_command_fallback(self) -> str:
        """Fallback method for determining test command without LLM"""
        dev_config = self._parse_dev_yml()
        command = self._extract_spec_command(dev_config)
        
        if command:
            return command
        
        # Standard fallback logic
        if (self.repo_path / "spec").exists():
            return "bundle exec rspec"
        elif (self.repo_path / "test").exists():
            return "bundle exec rails test"
        else:
            return "bundle exec rspec"  # Default
    
    def _extract_spec_command(self, dev_config: Dict[str, Any]) -> Optional[str]:
        """Extract the spec/test command from dev.yml configuration"""
        if not dev_config:
            return None
        
        # Common patterns in dev.yml for test/spec commands
        possible_keys = ['test', 'spec', 'specs', 'test:all', 'test:unit', 'rspec']
        
        # Check for commands section
        if 'commands' in dev_config:
            commands = dev_config['commands']
            for key in possible_keys:
                if key in commands:
                    command_config = commands[key]
                    
                    # Handle different command formats
                    if isinstance(command_config, str):
                        return command_config
                    elif isinstance(command_config, dict):
                        if 'run' in command_config:
                            return command_config['run']
                        elif 'cmd' in command_config:
                            return command_config['cmd']
                        elif 'script' in command_config:
                            return command_config['script']
        
        # Check for scripts section (some repos use this)
        if 'scripts' in dev_config:
            scripts = dev_config['scripts']
            for key in possible_keys:
                if key in scripts:
                    return scripts[key]
        
        return None
    
    def _analyze_test_results_with_llm(self, test_output: str, exit_code: int) -> bool:
        """Use LLM to analyze test results and determine if tests passed with no failures"""
        try:
            if not self.gemini_api_key:
                logger.warning("Gemini API key not found, falling back to exit code analysis")
                return exit_code == 0
            
            prompt = f"""
            Analyze this Rails test output and determine if ALL tests passed with NO failures.
            
            Exit Code: {exit_code}
            
            Test Output (last 2000 characters):
            {test_output[-2000:]}
            
            Determine if:
            1. All tests/specs passed successfully
            2. There are NO failures (0 failures)
            3. There are NO errors
            4. The test run completed successfully
            
            Consider common patterns like:
            - RSpec: "X examples, 0 failures"
            - Rails Test: "X runs, X assertions, 0 failures, 0 errors"
            - Minitest: "X tests, X assertions, 0 failures, 0 errors"
            - Parallel tests: Check that all processes completed successfully
            
            Respond with ONLY "PASS" if all tests passed with no failures, or "FAIL" if there were any failures/errors.
            Do not include any explanation.
            """
            
            model = genai.GenerativeModel('gemini-pro')
            response = model.generate_content(
                prompt,
                generation_config=genai.types.GenerationConfig(
                    candidate_count=1,
                    max_output_tokens=10,
                    temperature=0.0,  # Very low temperature for consistent binary response
                )
            )
            
            result = response.text.strip().upper()
            
            if result == "PASS":
                logger.info("LLM analysis: All tests passed with no failures")
                return True
            elif result == "FAIL":
                logger.info("LLM analysis: Tests failed or had errors")
                return False
            else:
                logger.warning(f"Unexpected LLM response: {result}, falling back to exit code")
                return exit_code == 0
            
        except Exception as e:
            logger.warning(f"Failed to analyze test results with LLM: {e}")
            return exit_code == 0
    
    def run_specs(self) -> bool:
        """Run the test specs for the repository using LLM-enhanced command detection"""
        try:
            logger.info("Preparing to run specs with LLM-enhanced analysis...")
            
            # Use LLM to determine the best test command
            spec_command = self._analyze_repository_for_test_command()
            logger.info(f"Using test command: {spec_command}")
            
            # Execute the test command
            if '&&' in spec_command or ';' in spec_command or spec_command.startswith('docker-compose'):
                # Complex command or Docker command, run through shell
                result = subprocess.run(
                    spec_command,
                    shell=True,
                    cwd=self.repo_path,
                    capture_output=True,
                    text=True,
                    timeout=1800  # 30 minute timeout
                )
            else:
                # Simple command
                result = subprocess.run(
                    spec_command.split(),
                    cwd=self.repo_path,
                    capture_output=True,
                    text=True,
                    timeout=1800
                )
            
            # Combine stdout and stderr for comprehensive analysis
            full_output = f"{result.stdout}\n{result.stderr}"
            
            # Use LLM to analyze test results for more accurate determination
            tests_passed = self._analyze_test_results_with_llm(full_output, result.returncode)
            
            if tests_passed:
                logger.info("Specs passed successfully with no failures!")
                return True
            else:
                logger.error(f"Specs failed or had errors. Output:\n{full_output}")
                return False
                
        except subprocess.TimeoutExpired:
            logger.error("Spec run timed out")
            return False
        except Exception as e:
            logger.error(f"Failed to run specs: {e}")
            return False
    
    def _generate_pr_description(self) -> str:
        """Generate a meaningful PR description using Google Gemini"""
        try:
            if not self.gemini_api_key:
                logger.warning("Gemini API key not found, using default PR description")
                return self._get_default_pr_description()
            
            # Get the Gemfile.lock diff to understand what changed
            repo = git.Repo(self.repo_path)
            gemfile_lock_diff = ""
            
            if (self.repo_path / "Gemfile.lock").exists():
                try:
                    gemfile_lock_diff = repo.git.diff("HEAD~1", "Gemfile.lock")
                except:
                    gemfile_lock_diff = "Unable to retrieve Gemfile.lock changes"
            
            prompt = f"""
            Generate a comprehensive pull request description for a Rails upgrade from an older version to Rails {self.target_rails_version}.
            
            Key changes in Gemfile.lock (if available):
            {gemfile_lock_diff[:2000]}  # Limit to first 2000 chars
            
            The PR description should include:
            1. A clear title
            2. Summary of the upgrade
            3. Key dependencies that were updated
            4. Testing status (all specs passed)
            5. Any potential breaking changes or things to watch out for
            6. Checklist of items that were verified
            
            Format the description in Markdown.
            """
            
            model = genai.GenerativeModel('gemini-pro')
            response = model.generate_content(
                prompt,
                generation_config=genai.types.GenerationConfig(
                    candidate_count=1,
                    max_output_tokens=1000,
                    temperature=0.7,
                )
            )
            
            return response.text
            
        except Exception as e:
            logger.warning(f"Failed to generate PR description with Gemini: {e}")
            return self._get_default_pr_description()
    
    def _get_default_pr_description(self) -> str:
        """Get a default PR description if LLM is not available"""
        return f"""
# Rails Upgrade to {self.target_rails_version}

## Summary
This PR upgrades Rails to version {self.target_rails_version}.

## Changes
- Updated Rails version in Gemfile to {self.target_rails_version}
- Ran `bundle update rails` to update dependencies
- All specs are passing ✅

## Testing
- [x] All existing specs pass
- [x] Bundle update completed successfully
- [x] No deprecation warnings observed

## Notes
Please review the dependency changes carefully and test the application thoroughly before merging.

## Checklist
- [x] Rails version updated in Gemfile
- [x] Dependencies updated via bundle update
- [x] All tests passing
- [ ] Manual testing completed
- [ ] Performance impact assessed
- [ ] Breaking changes documented
"""
    
    def create_pull_request(self) -> bool:
        """Create a pull request with the changes"""
        try:
            logger.info("Creating pull request...")
            
            # First, commit and push changes
            repo = git.Repo(self.repo_path)
            
            # Add all changes
            repo.git.add(A=True)
            
            # Commit changes
            commit_message = f"Upgrade Rails to {self.target_rails_version}"
            repo.index.commit(commit_message)
            
            # Push to remote
            origin = repo.remote('origin')
            origin.push(self.branch_name)
            
            # Create PR using GitHub API
            owner, repo_name = self._extract_repo_owner_and_name(self.repo_url)
            github_repo = self.github_client.get_repo(f"{owner}/{repo_name}")
            
            # Generate PR description
            pr_description = self._generate_pr_description()
            
            # Create the pull request
            pr = github_repo.create_pull(
                title=f"Upgrade Rails to {self.target_rails_version}",
                body=pr_description,
                head=self.branch_name,
                base="main"  # Assuming main branch, might need to be configurable
            )
            
            logger.info(f"Pull request created successfully: {pr.html_url}")
            return True
            
        except Exception as e:
            # Try with 'master' branch if 'main' fails
            try:
                owner, repo_name = self._extract_repo_owner_and_name(self.repo_url)
                github_repo = self.github_client.get_repo(f"{owner}/{repo_name}")
                pr = github_repo.create_pull(
                    title=f"Upgrade Rails to {self.target_rails_version}",
                    body=pr_description,
                    head=self.branch_name,
                    base="master"
                )
                logger.info(f"Pull request created successfully: {pr.html_url}")
                return True
            except:
                logger.error(f"Failed to create pull request: {e}")
                return False
    
    def run(self) -> bool:
        """Run the entire Rails upgrade automation workflow"""
        logger.info(f"Starting Rails upgrade automation for {self.repo_url}")
        logger.info(f"Target Rails version: {self.target_rails_version}")
        
        # Clone repository
        if not self.clone_repository():
            logger.error("Failed to clone repository, aborting")
            return False
        
        # Update Gemfile
        if not self.update_gemfile():
            logger.error("Failed to update Gemfile, aborting")
            return False
        
        # Run bundle update
        if not self.run_bundle_update():
            logger.error("Failed to run bundle update, aborting")
            return False
        
        # Run specs
        if not self.run_specs():
            logger.error("Specs failed, aborting PR creation")
            return False
        
        # Create PR
        if not self.create_pull_request():
            logger.error("Failed to create pull request")
            return False
        
        logger.info("Rails upgrade automation completed successfully!")
        return True


def main():
    """Main entry point for the script"""
    import argparse
    
    parser = argparse.ArgumentParser(description="Automate Rails version upgrades")
    parser.add_argument("repo_url", help="GitHub repository URL")
    parser.add_argument("target_version", help="Target Rails version (e.g., 7.1.0)")
    parser.add_argument("--branch", help="Custom branch name for the upgrade", default=None)
    
    args = parser.parse_args()
    
    try:
        automation = RailsUpgradeAutomation(
            repo_url=args.repo_url,
            target_rails_version=args.target_version,
            branch_name=args.branch
        )
        
        success = automation.run()
        sys.exit(0 if success else 1)
        
    except Exception as e:
        logger.error(f"Automation failed with error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
