import requests
import cmd
import sys
import time
import os
import json
import shutil
import threading
import re

# ==========================================
# CONFIGURATION & CONSTANTS
# ==========================================
class Config:
    SERVER_URL = 'http://127.0.0.1:46759'
    # [IMPORTANT] Must match the AUTH_TOKEN in your server.py
    AUTH_TOKEN = "MY_SECRET_PASSWORD_123"
    GROUPS_FILE = "groups.json"
    DOWNLOADS_DIR = "downloads"

class Colors:
    HEADER = '\033[95m'
    BLUE = '\033[94m'
    CYAN = '\033[96m'
    GREEN = '\033[92m'
    YELLOW = '\033[93m'
    MAGENTA = '\033[95m'
    FAIL = '\033[91m'
    WARNING = '\033[93m'
    ENDC = '\033[0m'
    BOLD = '\033[1m'

# ==========================================
# CLASS: SERVER API HANDLER
# Handles all network communications and Authentication
# ==========================================
class ServerAPI:
    def __init__(self, url, token):
        self.url = url
        self.headers = {'X-Auth-Token': token}

    def get_online_clients(self):
        """Fetches list of online clients with Auth headers."""
        try:
            resp = requests.get(f"{self.url}/api/clients", headers=self.headers, timeout=3)
            if resp.status_code == 200:
                data = resp.json()
                return {k: v for k, v in data.items() if v.get('status') == 'online'}
            elif resp.status_code == 401:
                print(f"{Colors.FAIL}[!] Auth Failed. Check AUTH_TOKEN.{Colors.ENDC}")
        except Exception:
            pass
        return {}

    def send_command(self, target, cmd, shell):
        """Sends a command execution request."""
        try:
            payload = {"target": target, "cmd": cmd, "shell": shell}
            requests.post(f"{self.url}/api/exec", json=payload, headers=self.headers, timeout=10)
            return True
        except Exception as e:
            print(f"{Colors.FAIL}[!] Error sending command: {e}{Colors.ENDC}")
            return False

    def get_command_output(self, target):
        """Retrieves the output of the last command."""
        try:
            res = requests.get(f"{self.url}/api/get_output/{target}", headers=self.headers, timeout=5)
            return res.json()
        except:
            return {}

    def upload_file(self, filename, file_obj):
        """Uploads a file to the server."""
        try:
            files = {'file': (filename, file_obj)}
            r = requests.post(f"{self.url}/upload", files=files, headers=self.headers, timeout=120)
            return r.status_code, r.text
        except Exception as e:
            return 500, str(e)

    def download_file(self, remote_filename, save_path):
        """Downloads a file from the server to local disk."""
        try:
            r = requests.get(f"{self.url}/download/{remote_filename}", headers=self.headers, stream=True, timeout=60)
            if r.status_code == 200:
                with open(save_path, 'wb') as f:
                    for chunk in r.iter_content(chunk_size=8192):
                        f.write(chunk)
                return True
        except:
            pass
        return False

# ==========================================
# CLASS: GROUP MANAGER
# Handles loading, saving, and managing client groups
# ==========================================
class GroupManager:
    def __init__(self, filepath):
        self.filepath = filepath
        self.groups = self._load_groups()

    def _load_groups(self):
        if os.path.exists(self.filepath):
            try:
                with open(self.filepath, 'r') as f:
                    return json.load(f)
            except: pass
        return {}

    def save_groups(self):
        with open(self.filepath, 'w') as f:
            json.dump(self.groups, f, indent=4)

    def create(self, name):
        if name in self.groups: return False
        self.groups[name] = []
        self.save_groups()
        return True

    def add_member(self, group_name, client_id):
        if group_name not in self.groups: return False
        if client_id not in self.groups[group_name]:
            self.groups[group_name].append(client_id)
            self.save_groups()
        return True

    def delete(self, name):
        if name in self.groups:
            del self.groups[name]
            self.save_groups()
            return True

    def get_members(self, group_name):
        return self.groups.get(group_name, [])

# ==========================================
# MAIN CLASS: COMMAND SHELL
# ==========================================
class NetCommanderShell(cmd.Cmd):
    intro = f'''
{Colors.HEADER}    Net-Commander PRO v4.5 (Refactored & Secure)
    Type "help" to see commands.
    Commands: list, use, group, overview, upload, download, info{Colors.ENDC}
'''
    prompt = f'{Colors.BLUE}(Net-Commander){Colors.ENDC} > '

    def __init__(self):
        super().__init__()
        self.api = ServerAPI(Config.SERVER_URL, Config.AUTH_TOKEN)
        self.groups_mgr = GroupManager(Config.GROUPS_FILE)
        
        # State
        self.current_target = None
        self.current_group = None
        self.current_shell = "cmd"
        self.remote_cwd = "?"
        self.client_map = {}
        self.active_clients = {}

        if not os.path.exists(Config.DOWNLOADS_DIR):
            os.makedirs(Config.DOWNLOADS_DIR)

    def preloop(self):
        self.do_list("")

    # --- Prompt Handling ---
    def update_prompt(self):
        if self.current_target == "ALL":
            t_name = f"{Colors.FAIL}BROADCAST (ALL){Colors.ENDC}"
            cwd_display = "(*)"
        elif self.current_group:
            t_name = f"{Colors.MAGENTA}GROUP:{self.current_group}{Colors.ENDC}"
            cwd_display = "(Batch)"
        elif self.current_target:
            t_name = f"{Colors.GREEN}{self.current_target}{Colors.ENDC}"
            cwd_display = self.remote_cwd
        else:
            self.prompt = f'{Colors.BLUE}(Net-Commander){Colors.ENDC} > '
            return

        sh_icon = "PS" if self.current_shell == 'powershell' else "CMD"
        self.prompt = f'{Colors.BLUE}({t_name}/{sh_icon}) {Colors.WARNING}{cwd_display}{Colors.ENDC} > '

    # --- Core Commands ---
    def do_list(self, arg):
        """List online clients and groups."""
        self.client_map = {}
        self.active_clients = self.api.get_online_clients()
        
        print(f"\n{Colors.HEADER}--- Online Clients ---{Colors.ENDC}")
        if not self.active_clients: 
            print("No clients online.")
        
        for idx, (name, info) in enumerate(self.active_clients.items(), 1):
            str_idx = str(idx)
            self.client_map[str_idx] = name
            print(f" [{Colors.WARNING}{str_idx}{Colors.ENDC}] -> {Colors.GREEN}{name}{Colors.ENDC} [{info.get('ip')}]")
        
        print(f"\n{Colors.HEADER}--- Groups ---{Colors.ENDC}")
        if not self.groups_mgr.groups:
            print("No groups created.")
        else:
            for gname, members in self.groups_mgr.groups.items():
                print(f" * {Colors.MAGENTA}{gname}{Colors.ENDC}: {len(members)} members")
        print("")

    def do_use(self, arg):
        """Select target: use <id>, use <name>, use group <name>, use all"""
        args = arg.split()
        if not args: return print("Usage: use <id/name/all/group ...>")
        
        target_arg = args[0].lower()
        self.current_target = None
        self.current_group = None

        if target_arg in ['all', '*', '0']:
            self.current_target = "ALL"
            print(f"{Colors.FAIL}[!] BROADCAST MODE ACTIVATED.{Colors.ENDC}")
        
        elif target_arg == "group":
            if len(args) < 2: return print("Specify group name.")
            gname = args[1]
            if gname in self.groups_mgr.groups:
                self.current_group = gname
                print(f"{Colors.MAGENTA}[*] Targeted Group: {gname}{Colors.ENDC}")
            else:
                return print("Group not found.")
        else:
            # Resolve ID to Name
            real_name = args[0]
            if args[0] in self.client_map:
                real_name = self.client_map[args[0]]
            
            # Check if online
            self.active_clients = self.api.get_online_clients() # Refresh
            if real_name in self.active_clients:
                self.current_target = real_name
                # Try to get CWD silently to update prompt
                self._send_command_logic("cd .", silent=True, timeout=5)
            else:
                return print(f"{Colors.FAIL}[!] Client not found or offline.{Colors.ENDC}")

        self.update_prompt()

    def do_group(self, arg):
        """Manage groups: group create <name>, group add <name> <target>, list"""
        args = arg.split()
        if not args: return print("Usage: group [create|add|delete|list]")
        
        action = args[0]
        if action == "create" and len(args) >= 2:
            if self.groups_mgr.create(args[1]):
                print(f"Group {args[1]} created.")
            else:
                print("Group exists.")
        
        elif action == "add" and len(args) >= 3:
            gname, target = args[1], args[2]
            # Resolve ID if used
            if target in self.client_map: target = self.client_map[target]
            
            if self.groups_mgr.add_member(gname, target):
                print(f"Added {target} to {gname}")
            else:
                print("Failed (Group not found or already member).")
        
        elif action == "delete" and len(args) >= 2:
            self.groups_mgr.delete(args[1])
            print("Group deleted.")
            
        elif action == "list":
            print(json.dumps(self.groups_mgr.groups, indent=2))

    def do_shell(self, arg):
        """Switch shell type: shell ps | shell cmd"""
        if arg.lower() in ['ps', 'powershell']:
            self.current_shell = 'powershell'
        else:
            self.current_shell = 'cmd'
        print(f"[*] Shell switched to: {self.current_shell}")
        self.update_prompt()

    # --- Advanced Features ---
    def do_upload(self, arg):
        """Smart Upload: upload <local_path>. Zips folders automatically."""
        if not (self.current_target or self.current_group):
            return print("[!] Select target first.")
        
        if not arg: return print("Usage: upload <path>")
        local_path = arg.strip().strip('"\'')
        
        if not os.path.exists(local_path):
            return print("[!] Local file/folder not found.")

        # Handle Folder Zipping
        final_path = local_path
        is_folder = os.path.isdir(local_path)
        if is_folder:
            print(f"{Colors.YELLOW}[*] Compressing folder...{Colors.ENDC}")
            shutil.make_archive(local_path, 'zip', local_path)
            final_path = local_path + ".zip"

        filename = os.path.basename(final_path)
        print(f"{Colors.YELLOW}[*] Uploading {filename}...{Colors.ENDC}")

        try:
            with open(final_path, 'rb') as f:
                code, resp_text = self.api.upload_file(filename, f)
            
            if code == 200:
                print(f"{Colors.GREEN}[+] Uploaded to Server.{Colors.ENDC}")
                # Send download command to client(s)
                cmd = f"#download {filename}"
                self.default(cmd) # Routes via default to handle groups/broadcast
                
                if is_folder: os.remove(final_path) # Cleanup zip
            else:
                print(f"{Colors.FAIL}[!] Server Error: {resp_text}{Colors.ENDC}")
        except Exception as e:
            print(f"Error: {e}")

    def do_download(self, arg):
        """Download file: download <remote_path>"""
        if not self.current_target or self.current_target == "ALL" or self.current_group:
            return print("[!] Download works only on SINGLE target.")

        remote_file = arg.strip()
        print(f"{Colors.YELLOW}[*] Requesting {remote_file} from client...{Colors.ENDC}")
        
        # 1. Ask client to upload to server
        output = self._send_command_logic(f"#upload {remote_file}", return_output=True, timeout=60)
        
        if output and "Uploaded" in output:
            # 2. Download from server to admin machine
            # Try possible names (raw, basename, or zip)
            possible_names = [remote_file, os.path.basename(remote_file), os.path.basename(remote_file) + ".zip"]
            
            for fname in possible_names:
                save_path = os.path.join(Config.DOWNLOADS_DIR, fname)
                if self.api.download_file(fname, save_path):
                    print(f"{Colors.GREEN}[+] Successfully saved to {save_path}{Colors.ENDC}")
                    return
            
            print(f"{Colors.FAIL}[!] Client uploaded, but Server download failed.{Colors.ENDC}")
        else:
            print(f"{Colors.FAIL}[!] Client failed to upload (File not found?).{Colors.ENDC}")

    def do_overview(self, arg):
        """Parallel System Overview (Threading)"""
        clients = self.api.get_online_clients()
        if not clients: return print("No clients.")

        print(f"{Colors.CYAN}[*] Gathering Stats (Parallel Mode)... Wait ~30s{Colors.ENDC}")
        
        results = {}
        lock = threading.Lock()
        threads = []

        def worker(client_id):
            # Send stats command
            self.api.send_command(client_id, "#stats_json", self.current_shell)
            
            # Poll for result (Wait max 60s for slow connections/speedtest)
            start_t = time.time()
            while time.time() - start_t < 60:
                time.sleep(1)
                res = self.api.get_command_output(client_id)
                if res.get('status') == 'ready':
                    try:
                        data = json.loads(res['data']['output'])
                        with lock: results[client_id] = data
                        print(f"{Colors.GREEN}[+] Data from {client_id}{Colors.ENDC}")
                    except: pass
                    return
        
        # Start threads
        for cid in clients:
            t = threading.Thread(target=worker, args=(cid,), daemon=True)
            threads.append(t)
            t.start()
        
        # Join threads
        for t in threads: t.join(65)

        # Show Table
        self._print_overview_table(results, len(clients))

    def _print_overview_table(self, results, total_clients):
        responded = len(results)
        if responded == 0: return print("No response.")
        
        # Aggregations
        total_down = sum(d.get('net_down', 0) for d in results.values())
        total_up = sum(d.get('net_up', 0) for d in results.values())
        avg_cpu = sum(d.get('cpu_load', 0) for d in results.values()) / responded
        
        total_ram = sum(d.get('ram_total', 0) for d in results.values())
        used_ram = sum(d.get('ram_used', 0) for d in results.values())
        
        # Convert to GB
        ram_u_gb = round(used_ram / (1024**3), 2)
        ram_t_gb = round(total_ram / (1024**3), 2)

        print("\n" + "═" * 70)
        print(f"{Colors.HEADER}╔{'═'*68}╗{Colors.ENDC}")
        print(f"║ Nodes: {responded}/{total_clients} | CPU Avg Load: {avg_cpu:.1f}% {' '*30}║")
        print(f"║ RAM Pool: {ram_u_gb} GB / {ram_t_gb} GB {' '*35}║")
        print(f"╠{'═'*68}╣")
        print(f"║ {Colors.CYAN}Bandwidth (Live){Colors.ENDC}{' '*53}║")
        print(f"║ ⬇ Down: {total_down:.1f} Mbps {' '*50}║")
        print(f"║ ⬆ Up  : {total_up:.1f} Mbps {' '*52}║")
        print(f"{Colors.HEADER}╚{'═'*68}╝{Colors.ENDC}\n")

    # --- Default Execution & Routing ---
    def default(self, line):
        if line == 'exit': sys.exit()
        if not (self.current_target or self.current_group):
            return print("[!] Select target first.")

        if self.current_group:
            self._execute_group(line)
        elif self.current_target == "ALL":
            self._execute_broadcast(line)
        else:
            self._send_command_logic(line)

    def _execute_group(self, cmd):
        members = self.groups_mgr.get_members(self.current_group)
        print(f"{Colors.WARNING}[*] Group {self.current_group} ({len(members)} devices)...{Colors.ENDC}")
        for m in members:
            self._send_command_logic(cmd, target_override=m, silent=True, timeout=5)
        print("[+] Group command sent.")

    def _execute_broadcast(self, cmd):
        clients = self.api.get_online_clients()
        print(f"{Colors.WARNING}[*] Broadcasting to {len(clients)} devices...{Colors.ENDC}")
        for c in clients:
            self._send_command_logic(cmd, target_override=c, silent=True, timeout=5)
        print("[+] Broadcast sent.")

    def _send_command_logic(self, cmd, timeout=30, silent=False, return_output=False, target_override=None):
        target = target_override if target_override else self.current_target
        
        # Adjust timeout for heavy commands
        if any(x in str(cmd).lower() for x in ["info", "stats", "speedtest"]):
            timeout = 90
        
        if not self.api.send_command(target, cmd, self.current_shell):
            return None

        if not silent: print(f"[*] Waiting for {target}...")

        # Poll Loop
        for _ in range(int(timeout * 2)):
            time.sleep(0.5)
            data = self.api.get_command_output(target)
            
            if data.get('status') == 'ready':
                result = data.get('data', {})
                output = result.get('output', '')
                
                # Update CWD if it's the main target
                if not target_override:
                    self.remote_cwd = result.get('cwd', '?')
                    self.update_prompt()

                if not silent and output.strip() != "[Done] (No output)":
                    print(f"\n--- {target} Output ---\n{Colors.GREEN}{output}{Colors.ENDC}\n")
                
                if return_output: return output
                return
        
        if not silent: print(f"{Colors.FAIL}[!] Timeout ({timeout}s).{Colors.ENDC}")
        return None

# ==========================================
# MAIN ENTRY POINT
# ==========================================
if __name__ == '__main__':
    try:
        NetCommanderShell().cmdloop()
    except KeyboardInterrupt:
        print("\nExiting...")