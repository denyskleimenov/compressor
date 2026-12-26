import plistlib
from pathlib import Path
import shutil
import subprocess
import sys
import uuid

root = Path(__file__).resolve().parent
library = Path.home() / "Library"
engine = library / "Application Support/LocalCompressor"
engine.mkdir(parents=True, exist_ok=True)
subprocess.run([sys.executable, "-m", "venv", engine / "env"], check=True)
python = engine / "env/bin/python"
subprocess.run([python, "-m", "pip", "install", "-r", root / "requirements.txt"], check=True)
shutil.copy2(root / "compress.py", engine)
name = "Compress Automatically"
service = dict(NSMenuItem={"default": name}, NSMessage="runWorkflowAsService",
               NSSendFileTypes=["com.adobe.pdf", "public.image"],
               NSSendTypes=["NSFilenamesPboardType"], NSRequiredContext={"NSApplicationIdentifier": "com.apple.finder"})
params = dict(shell="/bin/zsh", inputMethod=1, source="", CheckedForUserDefaultShell=True,
              COMMAND_STRING='d="$HOME/Library/Application Support/LocalCompressor"\nexec "$d/env/bin/python" -I "$d/compress.py" --finder "$@"')
action = dict(ActionBundlePath="/System/Library/Automator/Run Shell Script.action",
              ActionName="Run Shell Script", ActionParameters=params,
              AMAccepts=dict(Container="List", Optional=True, Types=["com.apple.cocoa.string"]),
              AMProvides=dict(Container="List", Types=["com.apple.cocoa.string"]),
              AMParameterProperties={key: {} for key in params},
              AMActionVersion="2.0.3", AMApplication=["Automator"],
              BundleIdentifier="com.apple.RunShellScript", **{"Class Name": "RunShellScriptAction"},
              UUID=str(uuid.uuid4()), InputUUID=str(uuid.uuid4()), OutputUUID=str(uuid.uuid4()))
meta = dict(applicationBundleIDsByPath={"/System/Library/CoreServices/Finder.app": "com.apple.finder"},
            applicationPaths=["/System/Library/CoreServices/Finder.app"],
            workflowTypeIdentifier="com.apple.Automator.servicesMenu", presentationMode=11,
            useAutomaticInputType=False)
for prefix in ("", "service"):
    for key, value in dict(inputTypeIdentifier="com.apple.Automator.fileSystemObject",
                           outputTypeIdentifier="com.apple.Automator.nothing", processesInput=False).items():
        meta[prefix + key[0].upper() + key[1:] if prefix else key] = value
workflow = dict(AMDocumentVersion="2", actions=[dict(action=action, isViewVisible=1)],
                connectors={}, workflowMetaData=meta)
command = params["COMMAND_STRING"]
for title, flag, icon in [
    (name, "", "NSSmartBadgeTemplate"),
    ("Compress to Size…", "--ask", "NSFullScreenExitTemplate"),
]:
    service["NSIconName"] = icon
    meta["systemImageName"] = icon
    folder = library / "Services" / (title + ".workflow") / "Contents"
    folder.mkdir(parents=True, exist_ok=True)
    service["NSMenuItem"]["default"] = title
    params["COMMAND_STRING"] = command.replace('--finder "$@"', f'--finder {flag} "$@"')
    for filename, content in [("Info.plist", dict(NSServices=[service])), ("document.wflow", workflow)]:
        (folder / filename).write_bytes(plistlib.dumps(content))

old = library / "Services/Compress to 3 MB.workflow"
if old.exists() and b"Application Support/LocalCompressor" in (old / "Contents/document.wflow").read_bytes():
    old.rename(engine / ("previous-" + uuid.uuid4().hex + ".workflow"))
subprocess.run(["/System/Library/CoreServices/pbs", "-update"], check=True)
