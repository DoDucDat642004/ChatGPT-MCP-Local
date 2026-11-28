# ChatGPT-MCP-Local

Connect a local folder to ChatGPT on the web using OpenAI Secure MCP Tunnel. Use Terminal on macOS or Windows PowerShell on Windows. Run only the blocks for your system, in order, in the same window.

## Before you start

1. Check your ChatGPT workspace. Open the settings for apps or plugins and start adding a custom MCP server. Look for **Tunnel** under **Connection**. If it is missing, ask your workspace administrator about access before installing anything.
2. Install Python 3.12 from the Python Software Foundation. On Windows, include the Python launcher (`py`). [Python downloads](https://www.python.org/downloads/)
3. Get the folder server from the project maintainer’s repository. Select **Code → Download ZIP**, extract it, and locate the folder containing both `server.py` and `mcp_local_tools/`. This is the community project that handles file operations on your computer. [Project source on GitHub](https://github.com/DoDucDat642004/ChatGPT-MCP-Local)

The tunnel client is a separate download published by OpenAI. The installation commands below use the ZIP files listed under **Assets** for release **v0.0.21**. You can inspect the publisher, version, and filenames before running the commands. [OpenAI tunnel client release](https://github.com/openai/tunnel-client/releases/tag/v0.0.21)

## Installation



### 1. Download and extract the full tunnel client

Download the full **tunnel-client** package from [GitHub Releases](https://github.com/openai/tunnel-client/releases/tag/v0.0.21). The commands below download version 0.0.21 to a temporary directory. If the download fails, open **Assets** on the release page and select the full client for your operating system and processor architecture.

**macOS — Terminal (zsh)**

```zsh
MCP_ARCH=arm64
[[ "$(uname -m)" == x86_64 ]] && MCP_ARCH=amd64
MCP_DOWNLOAD_DIR="$(mktemp -d)"
MCP_ASSET="tunnel-client-v0.0.21-darwin-${MCP_ARCH}.zip"

curl -fL "https://github.com/openai/tunnel-client/releases/download/v0.0.21/$MCP_ASSET" \
  -o "$MCP_DOWNLOAD_DIR/$MCP_ASSET" &&
unzip -q "$MCP_DOWNLOAD_DIR/$MCP_ASSET" -d "$MCP_DOWNLOAD_DIR" &&
find "$MCP_DOWNLOAD_DIR" -type f -name 'tunnel-client' -print
```

**Windows — PowerShell**

```powershell
$mcpArch = if ($env:PROCESSOR_ARCHITECTURE -eq 'ARM64' -or $env:PROCESSOR_ARCHITEW6432 -eq 'ARM64') { 'arm64' } else { 'amd64' }
$mcpDownloadDir = Join-Path $env:TEMP ("mcp-" + [guid]::NewGuid())
New-Item -ItemType Directory -Path $mcpDownloadDir | Out-Null
$mcpAsset = "tunnel-client-v0.0.21-windows-$mcpArch.zip"
$mcpZip = Join-Path $mcpDownloadDir $mcpAsset

Invoke-WebRequest -UseBasicParsing -Uri "https://github.com/openai/tunnel-client/releases/download/v0.0.21/$mcpAsset" -OutFile $mcpZip -ErrorAction Stop
Expand-Archive -LiteralPath $mcpZip -DestinationPath $mcpDownloadDir -ErrorAction Stop
Get-ChildItem -LiteralPath $mcpDownloadDir -Recurse -File -Filter tunnel-client.exe
```



### 2. Install and verify the client

Once Step 1 displays the path to the executable, run the following commands in the same terminal window.

**macOS**

```zsh
MCP_CLIENT_FILE="$(find "$MCP_DOWNLOAD_DIR" -type f -name 'tunnel-client' -print -quit)"
mkdir -p "$HOME/.local/bin" &&
install -m 755 "$MCP_CLIENT_FILE" "$HOME/.local/bin/tunnel-client" &&
"$HOME/.local/bin/tunnel-client" --version &&
"$HOME/.local/bin/tunnel-client" help quickstart
```

**Windows**

```powershell
$mcpBinary = Get-ChildItem -LiteralPath $mcpDownloadDir -Recurse -File -Filter tunnel-client.exe | Select-Object -First 1
if (-not $mcpBinary) { throw 'Could not find tunnel-client.exe.' }

$mcpBinDir = Join-Path $env:LOCALAPPDATA 'ChatGPT-MCP-Local'
New-Item -ItemType Directory -Force -Path $mcpBinDir | Out-Null
$mcpClient = Join-Path $mcpBinDir 'tunnel-client.exe'
Copy-Item -LiteralPath $mcpBinary.FullName -Destination $mcpClient -Force
& $mcpClient --version
& $mcpClient help quickstart
```

When the client prints its version and displays the **Quickstart** help, continue to Setup.

## Setup



### Step 1. Open the server folder and install its Python packages

In the same terminal, type `cd` followed by a space. Drag the folder containing `server.py` into the window and press **Enter**. If you paste a path instead, put it in double quotes.

The commands below create a Python environment inside the server folder. They install the MCP package and the mypy type checker. [MCP on PyPI](https://pypi.org/project/mcp/) · [mypy on PyPI](https://pypi.org/project/mypy/)

**macOS**

```zsh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python server.py --help
```

**Windows**

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe server.py --help
```

Check that the help output lists `--allow` and `--typecheck-executable`. The macOS command in Step 3 also requires `--spotlight`.

### Step 2. Enter your tunnel ID and runtime API key

If a tunnel client is already running, press **Ctrl+C** to stop it. Open **Tunnels** in OpenAI Platform. Create or select a tunnel linked to your ChatGPT workspace and copy its ID. Open **API keys** and create a runtime key. Paste the key only at the hidden terminal prompt. If a key has been shared in a chat or repository, revoke it and create a new one. Creating a tunnel requires **Tunnels Read + Manage** permissions. Running the client requires **Tunnels Read + Use** permissions. [Tunnels](https://platform.openai.com/settings/organization/tunnels) · [Runtime API keys](https://platform.openai.com/settings/organization/api-keys)

**macOS** — Run one line at a time. Wait for each prompt before pasting the requested value.

```zsh
read -r 'MCP_TUNNEL_ID?Tunnel ID: '
read -rs 'CONTROL_PLANE_API_KEY?Runtime API key: '
printf '\n'
export CONTROL_PLANE_API_KEY
```

**Windows** — Enter the tunnel ID when prompted. The API key prompt hides your input.

```powershell
$mcpTunnelId = Read-Host 'Tunnel ID'
$mcpKey = Read-Host 'Runtime API key' -AsSecureString
$env:CONTROL_PLANE_API_KEY = [System.Net.NetworkCredential]::new('', $mcpKey).Password
```



### Step 3. Select a folder and start the tunnel

Stay in the directory containing `server.py` and run the commands below in the same terminal window. In the folder picker, select the project you want to share, such as `DocAgent/backend`. Select **Cancel** to skip this run. The selected folder becomes the `default` root. The `shared` root is the `MCP-Shared` folder alongside `server.py`.

**macOS — Terminal (zsh)**

```zsh
MCP_SERVER_DIR="$(pwd -P)"
MCP_PYTHON="$MCP_SERVER_DIR/.venv/bin/python"
mkdir -p "$MCP_SERVER_DIR/MCP-Shared"

if MCP_SELECTED_DIR="$(osascript -e 'POSIX path of (choose folder with prompt "Share with ChatGPT")')"; then
  "$HOME/.local/bin/tunnel-client" run \
    --control-plane.tunnel-id "$MCP_TUNNEL_ID" \
    --control-plane.api-key env:CONTROL_PLANE_API_KEY \
    --mcp.command "\"$MCP_PYTHON\" \"$MCP_SERVER_DIR/server.py\" \
      \"$MCP_SELECTED_DIR\" --spotlight \
      --allow \"shared=$MCP_SERVER_DIR/MCP-Shared\" \
      --typecheck-executable \"$MCP_PYTHON\" \
      --typecheck-arg=-I --typecheck-arg=-m --typecheck-arg=mypy --typecheck-arg=."
fi
```

**Windows — Windows PowerShell**

```powershell
$mcpClient = Join-Path $env:LOCALAPPDATA 'ChatGPT-MCP-Local\tunnel-client.exe'
$mcpServerDir = (Get-Location).Path
$mcpPython = (Resolve-Path '.\.venv\Scripts\python.exe').Path
$mcpServer = (Resolve-Path '.\server.py').Path
$mcpShared = Join-Path $mcpServerDir 'MCP-Shared'
New-Item -ItemType Directory -Force -Path $mcpShared | Out-Null

Add-Type -AssemblyName System.Windows.Forms
$picker = New-Object System.Windows.Forms.FolderBrowserDialog
$picker.Description = 'Share with ChatGPT'
try {
    if ($picker.ShowDialog() -eq [System.Windows.Forms.DialogResult]::OK) {
        $mcpArgs = @(
            $mcpPython, $mcpServer, $picker.SelectedPath,
            '--allow', "shared=$mcpShared",
            '--typecheck-executable', $mcpPython,
            '--typecheck-arg=-I', '--typecheck-arg=-m',
            '--typecheck-arg=mypy', '--typecheck-arg=.'
        )
        # Preserve paths containing spaces when the tunnel client parses the command.
        $env:MCP_COMMAND = ($mcpArgs | ForEach-Object {
            '"' + $_.Replace('\', '/') + '"'
        }) -join ' '
        & $mcpClient run --control-plane.tunnel-id $mcpTunnelId --control-plane.api-key 'env:CONTROL_PLANE_API_KEY'
    }
}
finally {
    $picker.Dispose()
    Remove-Item Env:MCP_COMMAND -ErrorAction SilentlyContinue
}
```

**Keep the terminal open** while using the plugin. On macOS, `--spotlight` also enables filename searches that can return paths outside the selected folders. Remove that flag if you only need the folder tools. The `run_typecheck` tool runs `mypy .` from the selected folder using the server’s Python interpreter. If the project has its own environment, set `--typecheck-executable` to the Python interpreter in the environment where mypy and the project dependencies are installed.

### Step 4. Test the connection in ChatGPT

For initial setup, open **Plugins → + → Add custom MCP server**, choose **Connection → Tunnel**, and select your tunnel. Create and install the plugin. If you have updated the server for an existing plugin, select **Refresh** in the tool list if that option is available. Open a new chat, select the plugin, and try these prompts.

1. **Check folder access.** “Call `list_allowed_directories`.” Verify that `default` points to the folder you selected and `shared` points to the `MCP-Shared` directory created in Step 3.
2. **Test file operations (CRUD).** “In the `shared` root, create `crud-test.txt` containing `v1` and read it back. Update its contents to `v2`, read it again, then delete only the file created in this test. If the name already exists, stop before changing anything.”
3. **Run the type checker.** “Call `run_typecheck` and report the exit code and any errors.”
4. **Test Spotlight on macOS.** “Use `find_local_files` to search for `DocAgent` by name.” Spotlight returns matching paths. File operations are limited to the shared roots.

**To switch folders**, press **Ctrl+C** and repeat **Step 3**. If you open a new terminal window, return to the directory containing `server.py` and repeat **Steps 2 and 3**.


**Video test :** https://www.youtube.com/watch?v=dw45TcG9fH8
