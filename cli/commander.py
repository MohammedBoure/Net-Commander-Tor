import requests
import cmd
import sys
import time
import os
import json

class Colors:
    HEADER = '\033[95m'
    BLUE = '\033[94m'
    CYAN = '\033[96m'
    GREEN = '\033[92m'
    YELLOW = '\033[93m'
    MAGENTA = '\033[95m'
    RED = '\033[91m'
    WARNING = '\033[93m'
    FAIL = '\033[91m'
    ENDC = '\033[0m'

SERVER_URL = 'http://127.0.0.1:46759' 
current_target = None
current_shell = "cmd"
remote_cwd = "?"
active_clients = {}
client_map = {} 

class NetCommanderShell(cmd.Cmd):
    intro = f'''
{Colors.HEADER}    Net-Commander COMMANDER v1.0.0 (Live Overview)
    Type "help" to see commands.
    Commands: list, use [id/all], info [full], overview, upload, download{Colors.ENDC}
'''
    prompt = f'{Colors.BLUE}(Net-Commander){Colors.ENDC} > '

    def preloop(self):
        if not os.path.exists("downloads"): os.makedirs("downloads")
        self.do_list("")

    def update_prompt(self):
        if current_target:
            sh_icon = "PS" if current_shell == 'powershell' else "CMD"
            t_name = f"{Colors.FAIL}ALL-CLIENTS{Colors.BLUE}" if current_target == "ALL" else current_target
            cwd_display = "(*)" if current_target == "ALL" else remote_cwd
            self.prompt = f'{Colors.BLUE}({t_name}/{sh_icon}) {Colors.WARNING}{cwd_display}{Colors.ENDC} > '
        else:
            self.prompt = f'{Colors.BLUE}(Net-Commander){Colors.ENDC} > '

    def _get_online_clients(self):
        try:
            resp = requests.get(f"{SERVER_URL}/api/clients", timeout=2)
            if resp.status_code == 200:
                data = resp.json()
                return {k: v for k, v in data.items() if v.get('status') == 'online'}
        except: 
            return {}
        return {}

    def do_list(self, arg):
        """List online clients with IDs"""
        global active_clients, client_map
        client_map = {}
        active_clients = self._get_online_clients()
        
        print(f"\n{Colors.HEADER}--- Online Clients ---{Colors.ENDC}")
        if not active_clients: 
            print("No clients online.")
        
        for idx, (name, info) in enumerate(active_clients.items(), 1):
            str_idx = str(idx)
            client_map[str_idx] = name
            print(f" [{Colors.WARNING}{str_idx}{Colors.ENDC}] -> {Colors.GREEN}{name}{Colors.ENDC} [{info.get('ip')}]")
        print(f" [{Colors.FAIL}*{Colors.ENDC}] -> {Colors.FAIL}ALL CLIENTS (Broadcast Mode){Colors.ENDC}\n")

    def do_use(self, arg):
        """Target client: use <id>, use <name>, or 'use all'"""
        global current_target
        
        if arg.lower() in ['all', '*', '0']:
            current_target = "ALL"
            print(f"{Colors.FAIL}[!] BROADCAST MODE ACTIVATED.{Colors.ENDC}")
            self.update_prompt()
            return

        target_name = arg
        if arg in client_map: target_name = client_map[arg]

        active_clients = self._get_online_clients()
        if target_name in active_clients:
            current_target = target_name
            self.update_prompt()
            self.send_command_to_target("cd .", silent=True)
        else: 
            print(f"{Colors.FAIL}[!] Client not found.{Colors.ENDC}")

    def do_shell(self, arg):
        """Switch shell: shell ps | shell cmd"""
        global current_shell
        if arg in ['ps', 'powershell']: 
            current_shell = 'powershell'
        else: 
            current_shell = 'cmd'
        print(f"[*] Switched to {current_shell}")
        self.update_prompt()

    def do_info(self, arg):
        """Get detailed system info. Usage: info | info full"""
        if not current_target: 
            return print("[!] Select target first.")
        
        cmd_str = "#info full" if "full" in arg else "#info"
        timeout = 60 if "full" in arg else 15

        if current_target == "ALL":
            clients = self._get_online_clients()
            print(f"{Colors.WARNING}[*] Broadcasting {cmd_str} to {len(clients)} devices...{Colors.ENDC}")
            for name in clients:
                self.send_command_to_target(cmd_str, target_override=name, timeout=timeout)
            print(f"\n{Colors.GREEN}[+] Batch info execution finished.{Colors.ENDC}")
        else:
            self.send_command_to_target(cmd_str, timeout=timeout)

    def do_overview(self, arg):
        """Improved Net-Commander overview with aligned ASCII frame and ANSI color support."""
        import json, time, re

        # Fixed box width
        BOX_WIDTH = 70

        def pad(colored_text):
            """
            Pads text inside the box frame while ignoring ANSI color codes
            when calculating display length.
            """
            # Strip ANSI escape codes for length calculation
            plain = re.sub(r'\x1b\[[0-9;]*m', '', colored_text)
            spaces = BOX_WIDTH - len(plain) - 2  # 2 for borders
            return f"║ {colored_text}{' ' * spaces}║"

        clients = self._get_online_clients()
        if not clients:
            return print(f"{Colors.FAIL}[!] No clients online.{Colors.ENDC}")

        print(f"{Colors.CYAN}[*] Gathering Net-Commander intel from {len(clients)} nodes (Live Update)...{Colors.ENDC}")

        total_threads = total_freq = total_cpu_load = 0.0
        total_ram = used_ram = free_ram = total_storage = 0
        total_down = total_up = 0.0
        responded = 0

        for name in clients.keys():
            try:
                output = self.send_command_to_target(
                    "#stats_json", timeout=10, silent=True,
                    return_output=True, target_override=name
                )
                if not output:
                    continue

                data = json.loads(output.strip())
                if data.get("type") == "json_stats":
                    total_threads += data.get("cpu_count", 0)
                    total_freq += data.get("cpu_freq", 0)
                    total_cpu_load += data.get("cpu_load", 0)

                    total_ram += data.get("ram_total", 0)
                    used_ram += data.get("ram_used", 0)
                    free_ram += data.get("ram_free", 0)
                    total_storage += data.get("disk_total", 0)

                    total_down += data.get("net_down", 0)
                    total_up += data.get("net_up", 0)

                    responded += 1
                    print(f"{Colors.GREEN}[+] {name} responded! ({responded}/{len(clients)}){Colors.ENDC}")

            except:
                continue

            time.sleep(0.2)

        if responded == 0:
            return print(f"{Colors.FAIL}[!] No response from any client.{Colors.ENDC}")

        # Calculate averages and formatted values
        avg_freq = round(total_freq / responded, 0)
        avg_cpu_load = round(total_cpu_load / responded, 1)

        total_ram_gb = round(total_ram / (1024 ** 3), 2)
        used_ram_gb = round(used_ram / (1024 ** 3), 2)
        free_ram_gb = round(free_ram / (1024 ** 3), 2)
        total_storage_tb = round(total_storage / (1024 ** 4), 2)

        # Print frame
        print("\n" + "═" * BOX_WIDTH)
        print(f"{Colors.HEADER}╔" + "═" * (BOX_WIDTH - 1) + "╗" + f"{Colors.ENDC}")

        print(pad(f"{Colors.CYAN}Responded Nodes     : {responded}/{len(clients)}{Colors.ENDC}"))
        print(pad(f"{Colors.YELLOW}CPU Power           : {total_threads} Threads | {avg_freq} MHz | {avg_cpu_load}% Load{Colors.ENDC}"))
        print(pad(f"{Colors.GREEN}Global RAM          : {used_ram_gb}/{total_ram_gb} GB (Free: {free_ram_gb} GB){Colors.ENDC}"))
        print(pad(f"{Colors.MAGENTA}Total Storage       : {total_storage_tb} TB{Colors.ENDC}"))

        print("╠" + "═" * (BOX_WIDTH - 1) + "╣")

        print(pad(f"{Colors.CYAN}Bandwidth Pool (Live){Colors.ENDC}"))
        print(pad(f"⬇ Total Download    : {total_down:.1f} Mbps"))
        print(pad(f"⬆ Total Upload      : {total_up:.1f} Mbps"))

        print(f"{Colors.HEADER}╚" + "═" * (BOX_WIDTH - 1) + "╝" + f"{Colors.ENDC}")

        print(f"\n{Colors.CYAN}Collection complete. Net-Commander is ready for action! 🔥{Colors.ENDC}\n")


    def do_upload(self, arg):
        """Upload file to target: upload <local_path>"""
        if not current_target or current_target == "ALL":
            return print(f"{Colors.FAIL}[!] Cannot upload to ALL clients or no target selected.{Colors.ENDC}")

        if not arg:
            return print(f"{Colors.FAIL}[!] Usage: upload <local_file_path>{Colors.ENDC}")

        local_path = arg.strip().strip('"\'')
        if not os.path.exists(local_path):
            return print(f"{Colors.FAIL}[!] Local file not found: {local_path}{Colors.ENDC}")

        filename = os.path.basename(local_path)
        print(f"{Colors.YELLOW}[*] Uploading {filename} to {current_target}...{Colors.ENDC}")

        try:
            with open(local_path, 'rb') as f:
                files = {'file': (filename, f)}
                r = requests.post(f"{SERVER_URL}/upload", files=files, timeout=60)
            if r.status_code == 200:
                print(f"{Colors.GREEN}[+] Upload successful: {filename}{Colors.ENDC}")
                self.send_command_to_target(f"#download {filename}", silent=True)
            else:
                print(f"{Colors.FAIL}[!] Upload failed: {r.text}{Colors.ENDC}")
        except Exception as e:
            print(f"{Colors.FAIL}[!] Upload error: {e}{Colors.ENDC}")

    def do_download(self, arg):
        """Download file from target: download <remote_filename> [local_name]"""
        if not current_target or current_target == "ALL":
            return print(f"{Colors.FAIL}[!] Cannot download from ALL clients.{Colors.ENDC}")

        if not arg:
            return print(f"{Colors.FAIL}[!] Usage: download <remote_file> [local_name]{Colors.ENDC}")

        parts = arg.strip().split()
        remote_file = parts[0]
        local_name = parts[1] if len(parts) > 1 else os.path.basename(remote_file)

        print(f"{Colors.YELLOW}[*] Requesting {remote_file} from {current_target}...{Colors.ENDC}")
        output = self.send_command_to_target(f"#upload {remote_file}", return_output=True, timeout=30)

        if output and "Upload complete" in output:
            save_path = os.path.join("downloads", local_name)
            try:
                r = requests.get(f"{SERVER_URL}/download/{remote_file}", timeout=60)
                if r.status_code == 200:
                    with open(save_path, 'wb') as f:
                        f.write(r.content)
                    print(f"{Colors.GREEN}[+] Downloaded: {save_path}{Colors.ENDC}")
                else:
                    print(f"{Colors.FAIL}[!] Download failed from server.{Colors.ENDC}")
            except Exception as e:
                print(f"{Colors.FAIL}[!] Save error: {e}{Colors.ENDC}")
        else:
            print(f"{Colors.FAIL}[!] File not found or upload failed on target.{Colors.ENDC}")

    def default(self, line):
        if not current_target: return print("[!] Use 'use <name>' first.")
        if line == 'exit': sys.exit()
        if current_target == "ALL":
            clients = self._get_online_clients()
            print(f"{Colors.WARNING}[*] Broadcasting to {len(clients)} devices...{Colors.ENDC}")
            for name in clients:
                self.send_command_to_target(line, target_override=name, timeout=5)
            print(f"\n{Colors.GREEN}[+] Batch execution finished.{Colors.ENDC}")
        else:
            self.send_command_to_target(line)

    def send_command_to_target(self, cmd, timeout=15, silent=False, return_output=False, target_override=None):
        global remote_cwd
        target = target_override if target_override else current_target
        try:
            requests.post(f"{SERVER_URL}/api/exec", json={"target": target, "cmd": cmd, "shell": current_shell})
            if not silent: print(f"[*] Waiting for {target}...")
            
            for _ in range(int(timeout * 2)): 
                res = requests.get(f"{SERVER_URL}/api/get_output/{target}")
                data = res.json()
                if data.get('status') == 'ready':
                    result = data.get('data', {})
                    output = result.get('output', '')
                    if not target_override: remote_cwd = result.get('cwd', '?')
                    if not silent and output.strip() != "[Done] (No output)":
                        print(f"\n--- {target} Output ---\n{Colors.GREEN}{output}{Colors.ENDC}")
                    if not target_override: self.update_prompt()
                    if return_output: return output
                    return
                time.sleep(0.5)
            if not silent: print(f"{Colors.FAIL}[!] Timeout.{Colors.ENDC}")
        except Exception as e: 
            print(f"Error: {e}")

if __name__ == '__main__':
    try: 
        NetCommanderShell().cmdloop()
    except KeyboardInterrupt: 
        pass