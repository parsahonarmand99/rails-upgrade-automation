# Rails Upgrade Automation Tool

An intelligent automation tool for upgrading Rails versions across repositories with minimal manual intervention. This tool clones repositories, updates Rails versions, runs tests, and creates pull requests automatically.

## Features

- 🚀 **Automated Rails Version Upgrades**: Changes Rails version in Gemfile and updates dependencies
- 🧪 **AI-Enhanced Test Execution**: Uses LLM to analyze repository structure and determine optimal test commands
- 🔍 **Intelligent Test Result Analysis**: LLM analyzes test output to accurately determine pass/fail status
- 🤖 **AI-Powered PR Descriptions**: Generates meaningful pull request descriptions using Google Gemini
- 📝 **Comprehensive Logging**: Detailed logs for debugging and audit trails
- 🔄 **Git Integration**: Handles branching, committing, and pushing automatically
- ✅ **Safety First**: Only creates PRs if all tests pass

## Prerequisites

- Python 3.8 or higher
- Ruby and Bundler installed
- Git configured with appropriate credentials
- GitHub Personal Access Token
- Google Gemini API Key (optional, for enhanced PR descriptions)

## Installation

1. **Clone this repository:**
   ```bash
   git clone <your-repo-url>
   cd rails-upgrade-automation
   ```

2. **Install Python dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Set up environment variables:**
   ```bash
   cp env.example .env
   # Edit .env and add your API keys
   ```

## Configuration

### Required Environment Variables

- `GITHUB_TOKEN`: Your GitHub Personal Access Token with `repo` scope
  - Create at: https://github.com/settings/tokens
  - Required permissions: Full control of private repositories

### Optional Environment Variables

- `GEMINI_API_KEY`: Google Gemini API key for generating PR descriptions
  - Get your key at: https://aistudio.google.com/app/apikey
  - If not provided, uses a default template for PR descriptions

## Usage

### Basic Usage

```bash
python rails_upgrade_automation.py <repo_url> <target_rails_version>
```

### Examples

```bash
# Upgrade a repository to Rails 7.1.0
python rails_upgrade_automation.py https://github.com/myorg/myapp.git 7.1.0

# With custom branch name
python rails_upgrade_automation.py https://github.com/myorg/myapp.git 7.1.0 --branch my-custom-branch
```

### Command Line Arguments

- `repo_url`: The GitHub repository URL (HTTPS or SSH)
- `target_version`: Target Rails version (e.g., "7.1.0", "7.0.8")
- `--branch`: (Optional) Custom branch name for the upgrade

## How It Works

1. **Clone Repository**: Clones the target repository to `/Users/parsahonarmand/clio/automations/[repo-name]`
2. **Create Branch**: Creates a new branch for the upgrade (e.g., `rails-upgrade-7.1.0-20241215`)
3. **Update Gemfile**: Modifies the Rails version in the Gemfile
4. **Update Dependencies**: Runs `bundle update rails` to update all dependencies
5. **AI-Enhanced Test Execution**: 
   - LLM analyzes repository structure, `dev.yml`, Gemfile, and directory layout
   - Determines the optimal test command (Docker, RSpec, Rails test, parallel tests, etc.)
   - Executes the intelligently-determined test command
6. **Intelligent Result Analysis**: LLM analyzes test output to determine if tests passed with no failures
7. **Create PR**: If tests pass with no failures, creates a pull request with:
   - AI-generated detailed description of changes
   - Test results summary
   - Dependency updates analysis

## AI-Enhanced Repository Analysis

The tool uses Google Gemini LLM to intelligently analyze repositories and determine the best approach for running tests:

### Repository Structure Analysis
- **File Detection**: Analyzes presence of `dev.yml`, `docker-compose.yml`, `Gemfile`, etc.
- **Directory Structure**: Checks for `spec/`, `test/`, `bin/`, and other relevant directories
- **Framework Detection**: Identifies RSpec vs Rails test framework usage
- **Docker Integration**: Detects containerized test environments

### Intelligent Test Command Determination
Instead of rigid pattern matching, the LLM considers:
- Project-specific configurations in `dev.yml`
- Docker Compose setups for containerized testing
- Parallel test configurations
- Spring preloader usage
- Custom test scripts and build processes

### Smart Test Result Analysis
The LLM analyzes actual test output to determine success/failure:
- Parses different test framework outputs (RSpec, Minitest, etc.)
- Identifies subtle failure patterns that exit codes might miss
- Handles parallel test result aggregation
- Recognizes flaky test scenarios

## Logging

The tool creates detailed logs in `rails_upgrade.log` with:
- Timestamp for each action
- Success/failure status
- Error messages and stack traces
- Command outputs

## Error Handling

The tool includes robust error handling for:
- Repository cloning failures
- Missing Gemfile
- Bundle update failures
- Test failures
- Network issues
- API rate limits

## Advanced Features

### Custom Base Directory

You can change the default clone directory by setting the `CLONE_BASE_DIR` environment variable in your `.env` file.

### Timeout Configuration

Adjust timeouts for long-running operations:
- `BUNDLE_UPDATE_TIMEOUT`: Default 600 seconds (10 minutes)
- `SPEC_RUN_TIMEOUT`: Default 1800 seconds (30 minutes)

### Slack Notifications

Add `SLACK_WEBHOOK_URL` to your `.env` file to receive notifications about upgrade status.

## Troubleshooting

### Common Issues

1. **Bundle update fails**: Ensure you have the correct Ruby version installed
2. **Tests timeout**: Increase `SPEC_RUN_TIMEOUT` in your `.env` file
3. **PR creation fails**: Verify your GitHub token has the correct permissions
4. **Can't find Rails in Gemfile**: The tool supports various Gemfile formats, but exotic configurations might need manual intervention

### Debug Mode

Set `LOG_LEVEL=DEBUG` in your `.env` file for verbose logging.

## Best Practices

1. **Test on a fork first**: Before running on production repositories
2. **Review PR carefully**: Automated upgrades should always be reviewed
3. **Check breaking changes**: Consult Rails upgrade guides for your version jump
4. **Incremental upgrades**: For large version jumps, consider upgrading incrementally

## Limitations

- Currently supports GitHub repositories only
- Assumes main/master as the base branch
- Requires all tests to pass before creating PR
- May need manual intervention for complex Gemfile configurations

## Contributing

Contributions are welcome! Please feel free to submit issues and pull requests.

## Security Notes

- Never commit your `.env` file
- Keep your API keys secure
- Use GitHub tokens with minimal required permissions
- Rotate tokens regularly

## License

MIT License - See LICENSE file for details

## Support

For issues or questions, please create an issue in the repository or contact your team's Rails upgrade specialists.
