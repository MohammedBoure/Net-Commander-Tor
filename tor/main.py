import os
import shutil
import subprocess
import sys
import time
import logging
from logging.handlers import RotatingFileHandler

# ================= Configuration =================
SERVICE_NAME = "Tor"
INSTALL_DIR = r"C:\Tor_Service"
EXECUTABLE_NAME = "tor.exe"
NSSM_SUBDIR = "nssm"
NSSM_EXE = "nssm.exe"
LOCAL_APP_PORT = 46759

# Internal Paths
TORRC_PATH = os.path.join(INSTALL_DIR, "torrc")
HIDDEN_SERVICE_DIR = os.path.join(INSTALL_DIR, "hidden_service")
NSSM_INSTALL_PATH = os.path.join(INSTALL_DIR, NSSM_SUBDIR, NSSM_EXE)

# ================= Logging Setup =================
LOG_FILENAME = os.path.join(os.path.dirname(os.path.abspath(__file__)), "installer.log")
logger = logging.getLogger("installer")
logger.setLevel(logging.DEBUG)

fh = RotatingFileHandler(LOG_FILENAME, maxBytes=5*1024*1024, backupCount=3, encoding="utf-8")
fh.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
logger.addHandler(fh)

ch = logging.StreamHandler(sys.stdout)
ch.setLevel(logging.INFO)
ch.setFormatter(logging.Formatter("%(message)s"))
logger.addHandler(ch)

# ================= Admin Privileges =================
def is_admin():
    try:
        import ctypes
        return ctypes.windll.shell32.IsUserAnAdmin() != 0
    except:
        return False

def relaunch_as_admin():
    try:
        import ctypes
        ctypes.windll.shell32.ShellExecuteW(None, "runas", sys.executable, f'"{sys.argv[0]}"', None, 1)
        sys.exit(0)
    except Exception as e:
        logger.error(f"Failed to elevate: {e}")
        input("Press Enter to exit...")
        sys.exit(1)

if not is_admin():
    print("Requesting Administrator privileges...")
    relaunch_as_admin()

# ================= Utils =================
def run_cmd(cmd, description):
    try:
        logger.info(f"... {description}")
        use_shell = isinstance(cmd, str)
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, shell=use_shell)
        return True
    except subprocess.CalledProcessError as e:
        logger.error(f"Failed: {description} | {e.stderr.decode().strip() if e.stderr else e}")
        return False

def service_exists(name):
    try:
        res = subprocess.run(["sc", "query", name], capture_output=True, text=True)
        return "1060" not in res.stdout
    except:
        return False

# ================= Tor Config =================
def generate_torrc():
    logger.info("Generating torrc...")
    data_dir = os.path.join(INSTALL_DIR, "Data")
    config = f"""
DataDirectory {data_dir}
SocksPort 9050

HiddenServiceDir {HIDDEN_SERVICE_DIR}
HiddenServicePort 80 127.0.0.1:{LOCAL_APP_PORT}
HiddenServiceVersion 3

ControlPort 9051
CookieAuthentication 1
"""
    try:
        with open(TORRC_PATH, "w", encoding="utf-8") as f:
            f.write(config.strip() + "\n")
        return True
    except Exception as e:
        logger.error(f"torrc write failed: {e}")
        return False

def get_onion_hostname():
    hostname_file = os.path.join(HIDDEN_SERVICE_DIR, "hostname")
    print("   Generating onion address", end="")
    for _ in range(60):
        if os.path.exists(hostname_file):
            try:
                with open(hostname_file, "r", encoding="utf-8") as f:
                    addr = f.read().strip()
                    if addr.endswith(".onion"):
                        print(" OK!")
                        return addr
            except: pass
        time.sleep(1)
        print(".", end="", flush=True)
    print("\n   Warning: Still generating (normal on first run)")
    return None

# ================= Install Process =================
def install_process():
    print("\n" + "="*60)
    print("     TOR HIDDEN SERVICE INSTALLER (v3 + Auto-Start)")
    print("="*60)

    src_dir = os.path.dirname(os.path.abspath(__file__))

    # Kill old Tor
    os.system("taskkill /F /IM tor.exe >nul 2>&1")

    # Clean old install
    if os.path.exists(INSTALL_DIR) or service_exists(SERVICE_NAME):
        print("Removing previous installation...")
        remove_process(silent=True)

    # Copy files
    print(f"Copying files to {INSTALL_DIR} ...")
    try:
        shutil.copytree(src_dir, INSTALL_DIR,
                        ignore=shutil.ignore_patterns('installer.log*', '__pycache__', '.git', '*.pyc'),
                        dirs_exist_ok=True)
    except Exception as e:
        print(f"Copy failed: {e}")
        input("\nPress Enter to exit...")
        return

    if not generate_torrc():
        input("\nPress Enter to exit...")
        return

    if not os.path.exists(NSSM_INSTALL_PATH):
        print(f"Error: {NSSM_EXE} not found in 'nssm' folder!")
        input("\nPress Enter to exit...")
        return

    tor_exe = os.path.join(INSTALL_DIR, EXECUTABLE_NAME)

    # NSSM commands
    cmds = [
        ([NSSM_INSTALL_PATH, "install", SERVICE_NAME, tor_exe], "Installing service"),
        ([NSSM_INSTALL_PATH, "set", SERVICE_NAME, "AppDirectory", INSTALL_DIR], "Setting directory"),
        ([NSSM_INSTALL_PATH, "set", SERVICE_NAME, "AppParameters", f'-f "{TORRC_PATH}"'], "Setting config"),
        ([NSSM_INSTALL_PATH, "set", SERVICE_NAME, "AppStdout", os.path.join(INSTALL_DIR, "tor.log")], "Log output"),
        ([NSSM_INSTALL_PATH, "set", SERVICE_NAME, "AppStderr", os.path.join(INSTALL_DIR, "tor.log")], "Log errors"),
        ([NSSM_INSTALL_PATH, "set", SERVICE_NAME, "Start", "SERVICE_AUTO_START"], "Auto-start"),
    ]

    for cmd, desc in cmds:
        if not run_cmd(cmd, desc):
            input("\nPress Enter to exit...")
            return

    print("Starting Tor service...")
    run_cmd(["net", "start", SERVICE_NAME], "Starting service")

    onion = get_onion_hostname()

    # Final screen - Window stays open until Enter
    print("\n" + "="*70)
    print("               INSTALLATION COMPLETED SUCCESSFULLY!")
    print("="*70)
    if onion:
        print("YOUR ONION ADDRESS:")
        print(f"    {onion}")
        print("\nPaste in win_client.py:")
        print(f'    SERVER_ONION = "{onion}"')
    else:
        print("Tor running - address will appear soon in:")
        print(f"    {os.path.join(HIDDEN_SERVICE_DIR, 'hostname')}")

    print("\nService starts automatically on boot.")
    print("Your C2 is now LIVE over Tor!")
    print("="*70)
    input("\nPress Enter to close this window...")

# ================= Remove Process =================
def remove_process(silent=False):
    if not silent:
        print("Removing Tor service and files...")
    os.system("taskkill /F /IM tor.exe >nul 2>&1")
    if service_exists(SERVICE_NAME):
        run_cmd(["net", "stop", SERVICE_NAME], "Stopping service")
        time.sleep(2)
        nssm = NSSM_INSTALL_PATH if os.path.exists(NSSM_INSTALL_PATH) else "nssm.exe"
        run_cmd([nssm, "remove", SERVICE_NAME, "confirm"], "Removing service")
    if os.path.exists(INSTALL_DIR):
        for _ in range(10):
            try:
                shutil.rmtree(INSTALL_DIR)
                break
            except:
                time.sleep(1)

# ================= Main =================
def main():
    os.system('cls' if os.name == 'nt' else 'clear')
    print("="*60)
    print("        TOR HIDDEN SERVICE + C2 AUTOMATOR")
    print("="*60)
    print("1. Install & Generate Onion Address")
    print("2. Uninstall Everything")
    print("3. Exit")
    print("-"*60)
    choice = input("Choose [1-3]: ").strip()

    if choice == "1":
        install_process()
    elif choice == "2":
        remove_process()
        input("\nUninstall complete. Press Enter to exit...")
    elif choice == "3":
        pass
    else:
        print("Invalid choice!")
        input("\nPress Enter to exit...")

if __name__ == "__main__":
    main()