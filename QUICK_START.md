# Quick Start Guide - Rails Upgrade Automation

## 🚀 Get Started in 3 Minutes

### 1. Initial Setup (One-time only)

```bash
# Clone this repository
git clone <your-repo-url>
cd rails-upgrade-automation

# Copy and configure environment variables
cp env.example .env
nano .env  # Add your GitHub token (required) and OpenAI key (optional)
```

### 2. Add Your API Keys to `.env`

**Required:**
```
GITHUB_TOKEN=ghp_xxxxxxxxxxxxxxxxxxxx  # Your GitHub Personal Access Token
```

**Optional (for better PR descriptions):**
```
GEMINI_API_KEY=xxxxxxxxxxxxxxxxxxxxxxxxx  # Your Google Gemini API Key
```

### 3. Run the Automation

**Option A: Using the interactive shell script (Recommended)**
```bash
./run_upgrade.sh
```
Then follow the prompts!

**Option B: Direct command with arguments**
```bash
./run_upgrade.sh https://github.com/yourorg/yourapp.git 7.1.0
```

**Option C: Using Python directly**
```bash
# Install dependencies first
pip install -r requirements.txt

# Run the upgrade
python rails_upgrade_automation.py https://github.com/yourorg/yourapp.git 7.1.0
```

## 📋 What Happens Next?

The tool will automatically:

1. **Clone** your repository to `/Users/parsahonarmand/clio/automations/[repo-name]`
2. **Create** a new branch for the upgrade (e.g., `rails-upgrade-7.1.0-20241215`)
3. **Update** the Rails version in Gemfile
4. **Run** `bundle update rails`
5. **AI-Analyze** your repository structure to determine the optimal test command
6. **Execute** your test suite using the intelligently-determined command
7. **AI-Analyze** test results to ensure no failures occurred
8. **Create** a pull request with AI-generated description if tests pass with no failures

## 🔍 Monitor Progress

Watch the console output or check `rails_upgrade.log` for detailed information.

## 🎯 Examples

### Basic Rails Upgrade
```bash
./run_upgrade.sh https://github.com/mycompany/api-service.git 7.1.0
```

### With Custom Branch Name
```bash
./run_upgrade.sh https://github.com/mycompany/web-app.git 7.0.8 --branch rails-7-upgrade
```

### Using SSH URL
```bash
./run_upgrade.sh git@github.com:mycompany/backend.git 7.1.0
```

## ⚠️ Important Notes

1. **First Run**: The tool will install Python dependencies automatically
2. **GitHub Token**: Must have `repo` scope for creating pull requests
3. **Gemini API**: Get your free API key at https://aistudio.google.com/app/apikey
4. **AI Enhancement**: With Gemini API key, the tool provides intelligent test command detection and result analysis
5. **Test Duration**: Large test suites may take 10-30 minutes
6. **Ruby Version**: Ensure you have the appropriate Ruby version installed

## 🆘 Troubleshooting

### Tests Failing?
- Check `rails_upgrade.log` for detailed error messages
- Ensure all database services are running
- Verify Ruby version compatibility

### Bundle Update Issues?
- Try running `gem install bundler` manually
- Check for conflicting gem dependencies

### PR Creation Failed?
- Verify your GitHub token has correct permissions
- Check if the base branch is `main` or `master`

## 📝 Need More Details?

See the full [README.md](README.md) for comprehensive documentation.
