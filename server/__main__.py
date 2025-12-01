# server/__main__.py
from .server_core import C2Server

if __name__ == '__main__':
    try:
        server = C2Server()
        server.run()
    except KeyboardInterrupt:
        print("\n[!] Server stopping...")